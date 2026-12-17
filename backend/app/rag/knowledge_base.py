import logging
import math
from pathlib import Path
from typing import Any, List, Optional, Tuple

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings

from app.core.config import Settings
from app.rag.ingestion import compute_file_sha256, load_and_split_document


logger = logging.getLogger(__name__)


class ChromaKnowledgeBase:
    """
    Persistent ChromaDB knowledge store with strict authority_id metadata isolation
    and incremental per-document updates without full rebuilds.
    """

    def __init__(
        self,
        persist_directory: str,
        embedding_function: Embeddings,
        collection_name: str = "civic_authority_docs",
        client: Optional[Any] = None,
        remote_host: str = "",
        remote_port: int = 8001,
    ) -> None:
        import chromadb

        self._persist_dir = Path(persist_directory)
        self._persist_dir.mkdir(parents=True, exist_ok=True)
        self._collection_name = collection_name
        self._embedding = embedding_function
        self._authority_counts: dict[str, int] = {}
        self._mutation_version: int = 0
        if client is not None:
            self._client = client
        elif remote_host.strip():
            self._client = chromadb.HttpClient(host=remote_host.strip(), port=remote_port)
        else:
            self._client = chromadb.PersistentClient(path=str(self._persist_dir))
        self._store = self._create_store()

    def _create_store(self):
        from langchain_chroma import Chroma

        return Chroma(
            client=self._client,
            collection_name=self._collection_name,
            embedding_function=self._embedding,
        )

    def _stamp_embedding_signature(self) -> None:
        sig = getattr(self._embedding, "embedding_signature", None)
        if not sig:
            return
        try:
            col = self._store._collection
            cur_meta = dict(getattr(col, "metadata", None) or {})
            if cur_meta.get("embedding_signature") != sig:
                cur_meta["embedding_signature"] = sig
                col.modify(metadata=cur_meta)
        except Exception:
            pass

    def check_embedding_compatibility(self, min_cosine: float = 0.85) -> Tuple[bool, str]:
        """Verify stored Chroma vectors match the active embedding model dimensions and vector space."""
        try:
            if self.count_all() == 0:
                return True, "empty"
            sample = self._store._collection.peek(limit=1)
            docs = sample.get("documents") or []
            embs = sample.get("embeddings")
            if not docs or embs is None or len(embs) == 0:
                return True, "no_sample"

            stored_vec = [float(x) for x in embs[0]]
            probe_vec = [float(x) for x in self._embedding.embed_query(str(docs[0]))]
            if len(stored_vec) != len(probe_vec):
                return False, f"dimension_mismatch:{len(stored_vec)}!={len(probe_vec)}"

            norm_s = math.sqrt(sum(v * v for v in stored_vec))
            norm_p = math.sqrt(sum(v * v for v in probe_vec))
            if norm_s == 0.0 or norm_p == 0.0:
                return False, "zero_norm_vector"
            cos = sum(a * b for a, b in zip(stored_vec, probe_vec)) / (norm_s * norm_p)

            col_meta = getattr(self._store._collection, "metadata", None) or {}
            sig = getattr(self._embedding, "embedding_signature", None)
            stored_sig = col_meta.get("embedding_signature")
            if sig and stored_sig and stored_sig != sig and cos < 0.92:
                return False, f"signature_mismatch:{stored_sig}->{sig}:cos={cos:.3f}"
            if cos < min_cosine:
                return False, f"cosine_drift:{cos:.3f}"
            return True, f"compatible:cos={cos:.4f}"
        except Exception as exc:
            logger.warning("Embedding compatibility check skipped (%s).", type(exc).__name__)
            return True, "check_skipped"

    def reset_collection(self) -> None:
        """Safely clear and recreate the Chroma collection prior to a full vector rebuild."""
        try:
            self._client.delete_collection(name=self._collection_name)
        except Exception:
            existing = self._store._collection.get(include=[])
            ids = existing.get("ids") or []
            if ids:
                self._store._collection.delete(ids=ids)
        self._store = self._create_store()
        self._authority_counts.clear()
        self._mutation_version += 1

    def count_all(self) -> int:
        return self._store._collection.count()

    def count_for_authority(self, authority_id: str) -> int:
        cached = self._authority_counts.get(authority_id)
        if cached is not None:
            return cached
        result = self._store._collection.get(where={"authority_id": authority_id}, include=[])
        cnt = len(result.get("ids") or [])
        self._authority_counts[authority_id] = cnt
        return cnt

    def has_up_to_date_document(self, authority_id: str, source_name: str, doc_hash: str) -> bool:
        existing = self._store._collection.get(
            where={"$and": [{"authority_id": authority_id}, {"source_name": source_name}]},
            include=["metadatas"],
        )
        metadatas = existing.get("metadatas") or []
        if not metadatas:
            return False
        return all((m or {}).get("doc_hash") == doc_hash for m in metadatas)

    def upsert_document_chunks(
        self,
        documents: List[Document],
        authority_id: str,
        source_name: str,
    ) -> int:
        """Replace existing chunks for (authority_id, source_name) without affecting other authorities."""
        if not documents:
            return 0
        self._store._collection.delete(
            where={"$and": [{"authority_id": authority_id}, {"source_name": source_name}]}
        )
        ids = [f"{authority_id}::{source_name}::{i}" for i in range(len(documents))]
        self._store.add_documents(documents=documents, ids=ids)
        self._stamp_embedding_signature()
        self._authority_counts.pop(authority_id, None)
        self._mutation_version += 1
        return len(documents)

    def ingest_file(
        self,
        file_path: Path,
        authority_id: str,
        authority_name: str,
        document_type: str,
        sector: str = "general",
        force: bool = False,
        repo: Optional[object] = None,
        version: str = "1.0",
        source_url: Optional[str] = None,
    ) -> int:
        doc_hash = compute_file_sha256(file_path)
        if not force and self.has_up_to_date_document(authority_id, file_path.name, doc_hash):
            return 0
        chunks = load_and_split_document(
            file_path=file_path,
            authority_id=authority_id,
            authority_name=authority_name,
            document_type=document_type,
            sector=sector,
        )
        added = self.upsert_document_chunks(chunks, authority_id=authority_id, source_name=file_path.name)
        logger.info("Ingested %d chunks from %s for authority=%s", added, file_path.name, authority_id)
        if repo is not None and hasattr(repo, "upsert_knowledge_document"):
            try:
                repo.upsert_knowledge_document(
                    {
                        "title": file_path.name,
                        "authority_id": authority_id,
                        "integration_id": authority_id,
                        "source_url": source_url or file_path.name,
                        "document_type": document_type,
                        "version": version,
                        "checksum": doc_hash,
                        "chunk_count": added,
                        "verification_status": "verified",
                    }
                )
            except Exception:
                pass
        return added

    def query_authority(
        self,
        authority_id: str,
        query: str,
        top_k: int = 4,
    ) -> List[Tuple[Document, float]]:
        """Retrieve relevant chunks strictly filtered by authority_id."""
        for attempt in range(2):
            try:
                available = self.count_for_authority(authority_id)
                if available == 0:
                    return []
                k = min(top_k, available)
                return self._store.similarity_search_with_relevance_scores(
                    query=query,
                    k=k,
                    filter={"authority_id": authority_id},
                )
            except Exception as exc:
                if attempt == 0 and (
                    type(exc).__name__ == "NotFoundError"
                    or "does not exist" in str(exc).lower()
                ):
                    self._authority_counts.clear()
                    self._store = self._create_store()
                    continue
                raise
        return []


DEFAULT_KNOWLEDGE_MANIFEST = [
    {
        "filename": "Integrate_With_Swachhata_App_V2.2.pdf",
        "authority_id": "swachhata_mohua",
        "authority_name": "Swachhata (MoHUA)",
        "document_type": "official_api_pdf",
        "sector": "sanitation",
        "source_url": "https://swachh.city/",
        "version": "2.2",
    },
    {
        "filename": "ap_cdma_citizen_guide.md",
        "authority_id": "ap_cdma_puraseva",
        "authority_name": "AP CDMA / Puraseva (Andhra Pradesh Municipalities)",
        "document_type": "portal_handoff_guide",
        "sector": "municipal",
        "state_id": "IN-AP",
        "source_url": "https://cdma.ap.gov.in/",
        "version": "1.0",
    },
    {
        "filename": "cpgrams_citizen_guide.md",
        "authority_id": "cpgrams_national",
        "authority_name": "CPGRAMS (Centralized Public Grievance Redress)",
        "document_type": "portal_handoff_guide",
        "sector": "national",
        "source_url": "https://pgportal.gov.in/",
        "version": "1.0",
    },
    {
        "filename": "digit_pgr_citizen_guide.md",
        "authority_id": "digit_pgr",
        "authority_name": "eGov DIGIT PGR (OpenAPI v2 Sandbox / Partner)",
        "document_type": "openapi_reference_guide",
        "sector": "municipal",
        "source_url": "https://docs.digit.org/platform/functional-modules/public-grievance-redressal-pgr",
        "version": "2.0",
    },
    {
        "filename": "upyog_citizen_guide.md",
        "authority_id": "niua_upyog_pgr",
        "authority_name": "NIUA UPYOG Municipal PGR",
        "document_type": "platform_reference_guide",
        "sector": "municipal",
        "source_url": "https://upyog.niua.org/",
        "version": "1.0",
    },
    {
        "filename": "nhai_highways_guide.md",
        "authority_id": "nhai_highways",
        "authority_name": "NHAI / MoRTH National Highways Grievance Desk",
        "document_type": "portal_handoff_guide",
        "sector": "roads",
        "source_url": "https://nhai.gov.in/",
        "version": "1.0",
    },
]


def seed_knowledge_base(
    kb: ChromaKnowledgeBase,
    settings: Settings,
    force: bool = False,
    repo: Optional[object] = None,
) -> int:
    """Ingest all manifest documents present under settings.KNOWLEDGE_DIR incrementally, rebuilding if vectors are incompatible."""
    if force:
        kb.reset_collection()
    else:
        compatible, reason = kb.check_embedding_compatibility()
        if not compatible:
            logger.warning("Rebuilding ChromaDB vector store due to embedding change (%s).", reason)
            kb.reset_collection()
            force = True

    knowledge_dir = Path(settings.KNOWLEDGE_DIR)
    total_chunks = 0
    for entry in DEFAULT_KNOWLEDGE_MANIFEST:
        file_path = knowledge_dir / entry["filename"]
        if not file_path.exists():
            logger.warning("Knowledge file missing (skipping): %s", file_path)
            continue
        total_chunks += kb.ingest_file(
            file_path=file_path,
            authority_id=entry["authority_id"],
            authority_name=entry["authority_name"],
            document_type=entry["document_type"],
            sector=entry["sector"],
            force=force,
            repo=repo,
            version=str(entry.get("version", "1.0")),
            source_url=entry.get("source_url"),
        )
    if total_chunks == 0:
        kb._stamp_embedding_signature()
    return total_chunks
