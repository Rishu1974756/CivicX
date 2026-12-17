from dataclasses import dataclass
import logging
from pathlib import Path
import re
import threading
from typing import TYPE_CHECKING, Dict, List, Optional, Tuple

from app.core.config import Settings
from app.database.models import RagSourceReference

if TYPE_CHECKING:
    from app.rag.knowledge_base import ChromaKnowledgeBase


logger = logging.getLogger(__name__)

_INJECTION_PATTERNS = re.compile(
    r"(?i)(ignore\s+(all\s+)?previous\s+instructions|disregard\s+system\s+prompt|"
    r"<\s*/?\s*reference_documentation\s*>|<\s*/?\s*system\s*>|execute\s+shell|you\s+are\s+now\s+dan)"
)


def sanitize_untrusted_rag_snippet(text: str, max_len: int = 500) -> str:
    """Neutralize prompt-injection directives inside retrieved documents before LLM prompting."""
    cleaned = _INJECTION_PATTERNS.sub("[redacted-directive]", str(text or ""))
    return " ".join(cleaned.split())[:max_len]


@dataclass
class RagRetrievalResult:
    status: str  # "retrieved" | "no_documents_for_authority" | "error"
    sources: List[RagSourceReference]


class AuthorityRagRetriever:
    """Retrieves verified authority-scoped documentation chunks with source citations and caching."""

    def __init__(
        self,
        settings: Settings,
        knowledge_base: Optional["ChromaKnowledgeBase"] = None,
        auto_seed: bool = True,
    ) -> None:
        self._settings = settings
        self._kb = knowledge_base
        self._auto_seed = auto_seed
        self._seeded = False
        self._init_lock = threading.Lock()
        self._query_cache: Dict[Tuple[str, str, int, int, int], RagRetrievalResult] = {}
        self._max_cache_entries = 128

    def _get_kb(self) -> "ChromaKnowledgeBase":
        with self._init_lock:
            from app.rag.embeddings import get_embedding_function
            from app.rag.knowledge_base import ChromaKnowledgeBase, seed_knowledge_base

            if self._kb is None:
                embeddings = get_embedding_function(self._settings)
                self._kb = ChromaKnowledgeBase(
                    persist_directory=self._settings.CHROMA_PERSIST_DIR,
                    embedding_function=embeddings,
                    remote_host=getattr(self._settings, "CHROMA_SERVER_HOST", ""),
                    remote_port=getattr(self._settings, "CHROMA_SERVER_PORT", 8001),
                )
            if self._auto_seed and not self._seeded:
                seed_knowledge_base(self._kb, self._settings)
                self._seeded = True
            return self._kb

    def warmup(self) -> int:
        """Eagerly load embeddings and verify Chroma collection at startup so first /analyze is instant."""
        kb = self._get_kb()
        return kb.count_all()

    def clear_cache(self) -> None:
        with self._init_lock:
            self._query_cache.clear()
            if self._kb is not None and hasattr(self._kb, "_authority_counts"):
                self._kb._authority_counts.clear()

    def is_ready(self) -> bool:
        """Fast non-blocking readiness check without triggering model download on /health."""
        if self._kb is not None:
            try:
                return self._kb.count_all() > 0
            except Exception:
                return False
        if getattr(self._settings, "CHROMA_SERVER_HOST", "").strip():
            return True
        persist_sqlite = Path(self._settings.CHROMA_PERSIST_DIR) / "chroma.sqlite3"
        return persist_sqlite.exists()

    def retrieve_for_authority(
        self,
        authority_id: str,
        query: str,
        top_k: int = 4,
        snippet_max_len: int = 500,
    ) -> RagRetrievalResult:
        """
        Query ChromaDB strictly scoped to `authority_id` with deterministic in-memory caching.
        Returns explicit `no_documents_for_authority` if no official docs exist yet.
        """
        norm_query = " ".join(str(query or "").lower().split())[:160]
        try:
            kb = self._get_kb()
            kb_ver = int(getattr(kb, "_mutation_version", 0))
            cache_key = (authority_id, norm_query, int(top_k), int(snippet_max_len), kb_ver)
            with self._init_lock:
                cached = self._query_cache.get(cache_key)
                if cached is not None:
                    return RagRetrievalResult(status=cached.status, sources=list(cached.sources))
            matches = kb.query_authority(authority_id=authority_id, query=query, top_k=top_k)
        except Exception as exc:
            logger.warning("RAG retrieval error for authority=%s: %s", authority_id, type(exc).__name__)
            return RagRetrievalResult(status="error", sources=[])

        if not matches:
            result = RagRetrievalResult(status="no_documents_for_authority", sources=[])
            with self._init_lock:
                self._query_cache[cache_key] = result
            return result

        sources: List[RagSourceReference] = []
        for doc, score in matches:
            meta = doc.metadata or {}
            sources.append(
                RagSourceReference(
                    authority_id=str(meta.get("authority_id", authority_id)),
                    source_name=str(meta.get("source_name", "Unknown")),
                    document_type=str(meta.get("document_type", "documentation")),
                    page=meta.get("page") if isinstance(meta.get("page"), int) else None,
                    snippet=sanitize_untrusted_rag_snippet(doc.page_content, max_len=snippet_max_len),
                    score=round(float(score), 4),
                )
            )
        status = "low_relevance_only" if (sources and all((s.score is not None and s.score < 0.0) for s in sources)) else "retrieved"
        result = RagRetrievalResult(status=status, sources=sources)
        with self._init_lock:
            if len(self._query_cache) >= self._max_cache_entries:
                self._query_cache.clear()
            self._query_cache[cache_key] = result
        return result
