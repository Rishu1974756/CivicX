from functools import lru_cache
import logging

from langchain_huggingface import HuggingFaceEmbeddings

from app.core.config import Settings


logger = logging.getLogger(__name__)


@lru_cache(maxsize=2)
def _load_hf_embeddings(model_name: str) -> HuggingFaceEmbeddings:
    """Load local cached HuggingFace embeddings instantaneously, falling back to Hub only if uncached."""
    logger.info("Loading HuggingFace embedding model: %s", model_name)
    try:
        return HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu", "local_files_only": True},
            encode_kwargs={"normalize_embeddings": True},
        )
    except Exception:
        logger.info("Local HF model cache miss for %s; downloading from HuggingFace Hub.", model_name)
        return HuggingFaceEmbeddings(
            model_name=model_name,
            model_kwargs={"device": "cpu"},
            encode_kwargs={"normalize_embeddings": True},
        )


def get_embedding_function(settings: Settings) -> HuggingFaceEmbeddings:
    """Return cached HuggingFace embedding function configured in Settings."""
    return _load_hf_embeddings(settings.EMBEDDING_MODEL)
