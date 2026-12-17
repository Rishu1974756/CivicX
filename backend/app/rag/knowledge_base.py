import logging
from pathlib import Path
from typing import List, Optional, Tuple

import chromadb
from langchain_chroma import Chroma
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
        client: Optional[chromadb.api.ClientAPI] = None,
        remote_host: str = "",
        remote_port: int = 8001,
    ) -> None:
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
        self._store = Chroma(
            client=self._client,
            collection_name=collection_name,
            embedding_function=embedding_function,
        )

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
        available = self.count_for_authority(authority_id)
        if available == 0:
            return []
        k = min(top_k, available)
        return self._store.similarity_search_with_relevance_scores(
            query=query,
            k=k,
            filter={"authority_id": authority_id},
        )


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
    """Ingest all manifest documents present under settings.KNOWLEDGE_DIR incrementally."""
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
    return total_chunks
