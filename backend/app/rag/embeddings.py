from functools import lru_cache
import logging
import os
from pathlib import Path
import platform
import threading
from typing import List, Optional

from langchain_core.embeddings import Embeddings

from app.core.config import PROJECT_ROOT, Settings


logger = logging.getLogger(__name__)

_DEFAULT_HF_REPO = "sentence-transformers/all-MiniLM-L6-v2"


def _normalize_model_slug(model_name: str) -> str:
    cleaned = str(model_name or _DEFAULT_HF_REPO).strip()
    if "/" in cleaned:
        return cleaned.split("/")[-1]
    return cleaned or "all-MiniLM-L6-v2"


def _hf_repo_for_model(model_name: str) -> str:
    cleaned = str(model_name or _DEFAULT_HF_REPO).strip()
    if "/" in cleaned:
        return cleaned
    return f"sentence-transformers/{cleaned}"


def _select_quantized_remote_path() -> str:
    arch = (platform.machine() or "").lower()
    if any(tok in arch for tok in ("arm64", "aarch64")):
        return "onnx/model_qint8_arm64.onnx"
    return "onnx/model_quint8_avx2.onnx"


def _download_file(url: str, dest: Path, timeout: float = 60.0) -> None:
    import requests

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_name(f".{dest.name}.tmp.{os.getpid()}")
    try:
        with requests.get(url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            with tmp_path.open("wb") as fh:
                for chunk in resp.iter_content(chunk_size=262144):
                    if chunk:
                        fh.write(chunk)
        os.replace(tmp_path, dest)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class OnnxMiniLMEmbeddings(Embeddings):
    """
    Lightweight, CPU-only ONNX Runtime embedding implementation for all-MiniLM-L6-v2.
    Replaces PyTorch + SentenceTransformers while preserving 384-d cosine vector parity
    and LangChain `Embeddings` compatibility.
    """

    dimension: int = 384

    def __init__(
        self,
        model_name: str = _DEFAULT_HF_REPO,
        cache_dir: Optional[str] = None,
        quantized: bool = False,
        batch_size: int = 8,
        max_length: int = 256,
        normalize_embeddings: bool = True,
    ) -> None:
        self.model_name = str(model_name or _DEFAULT_HF_REPO).strip()
        self.model_slug = _normalize_model_slug(self.model_name)
        self.hf_repo = _hf_repo_for_model(self.model_name)
        self.quantized = bool(quantized)
        self.batch_size = max(1, int(batch_size))
        self.max_length = max(16, int(max_length))
        self.normalize_embeddings = bool(normalize_embeddings)
        self._cache_dir = Path(cache_dir) if cache_dir else (PROJECT_ROOT / "backend" / ".model_cache")
        self._lock = threading.Lock()
        self._session = None
        self._tokenizer = None
        self._input_names: set[str] = set()

    @property
    def embedding_signature(self) -> str:
        variant = "int8" if self.quantized else "fp32"
        return f"{self.model_slug}:onnx:{variant}"

    def _candidate_model_dirs(self) -> List[Path]:
        dirs = [
            self._cache_dir / self.model_slug,
            Path.home() / ".cache" / "civicx" / "onnx_models" / self.model_slug,
        ]
        if not self.quantized:
            dirs.append(Path.home() / ".cache" / "chroma" / "onnx_models" / self.model_slug / "onnx")
        return dirs

    def _resolve_model_paths(self) -> tuple[Path, Path]:
        model_filename = "model_quantized.onnx" if self.quantized else "model.onnx"
        for candidate_dir in self._candidate_model_dirs():
            m_path = candidate_dir / model_filename
            t_path = candidate_dir / "tokenizer.json"
            if m_path.is_file() and m_path.stat().st_size > 1_000_000 and t_path.is_file() and t_path.stat().st_size > 10_000:
                return m_path, t_path

        # Download into writable cache directory cleanly
        target_dir = self._cache_dir / self.model_slug
        try:
            target_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            target_dir = Path.home() / ".cache" / "civicx" / "onnx_models" / self.model_slug
            target_dir.mkdir(parents=True, exist_ok=True)

        m_path = target_dir / model_filename
        t_path = target_dir / "tokenizer.json"
        base_url = f"https://huggingface.co/{self.hf_repo}/resolve/main"

        if not (t_path.is_file() and t_path.stat().st_size > 10_000):
            logger.info("Downloading ONNX tokenizer for %s -> %s", self.hf_repo, t_path)
            _download_file(f"{base_url}/tokenizer.json", t_path)

        if not (m_path.is_file() and m_path.stat().st_size > 1_000_000):
            remote_model = _select_quantized_remote_path() if self.quantized else "onnx/model.onnx"
            logger.info("Downloading ONNX embedding weights (%s) for %s -> %s", remote_model, self.hf_repo, m_path)
            try:
                _download_file(f"{base_url}/{remote_model}", m_path)
            except Exception:
                if self.quantized and remote_model != "onnx/model.onnx":
                    logger.warning("Quantized ONNX variant unavailable; falling back to FP32 onnx/model.onnx.")
                    _download_file(f"{base_url}/onnx/model.onnx", m_path)
                else:
                    raise

        return m_path, t_path

    def ensure_cached(self) -> tuple[Path, Path]:
        """Ensure ONNX model and tokenizer files exist locally without initializing runtime session."""
        with self._lock:
            return self._resolve_model_paths()

    def _ensure_loaded(self) -> None:
        if self._session is not None and self._tokenizer is not None:
            return
        with self._lock:
            if self._session is not None and self._tokenizer is not None:
                return
            import onnxruntime as ort
            from tokenizers import Tokenizer

            model_path, tokenizer_path = self._resolve_model_paths()
            logger.info("Loading ONNX embedding model (%s) from %s", self.embedding_signature, model_path)

            tokenizer = Tokenizer.from_file(str(tokenizer_path))
            tokenizer.enable_truncation(max_length=self.max_length)
            tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")

            so = ort.SessionOptions()
            so.log_severity_level = 3
            so.intra_op_num_threads = 1
            so.inter_op_num_threads = 1
            so.enable_cpu_mem_arena = False
            so.enable_mem_pattern = True
            so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL

            session = ort.InferenceSession(
                str(model_path),
                providers=["CPUExecutionProvider"],
                sess_options=so,
            )
            self._input_names = {inp.name for inp in session.get_inputs()}
            self._tokenizer = tokenizer
            self._session = session

    def _encode_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        self._ensure_loaded()
        import numpy as np

        results: List[List[float]] = []
        assert self._tokenizer is not None
        assert self._session is not None

        for idx in range(0, len(texts), self.batch_size):
            batch = [str(t or "") for t in texts[idx : idx + self.batch_size]]
            encoded = self._tokenizer.encode_batch(batch)
            input_ids = np.array([e.ids for e in encoded], dtype=np.int64)
            attention_mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)

            feeds = {
                "input_ids": input_ids,
                "attention_mask": attention_mask,
            }
            if "token_type_ids" in self._input_names:
                feeds["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

            last_hidden_state = self._session.run(None, feeds)[0]
            mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
            summed = np.sum(last_hidden_state * mask_expanded, axis=1)
            counts = np.clip(mask_expanded.sum(axis=1), a_min=1e-9, a_max=None)
            pooled = (summed / counts).astype(np.float32)

            if self.normalize_embeddings:
                norms = np.linalg.norm(pooled, axis=1, keepdims=True)
                norms[norms < 1e-12] = 1e-12
                pooled = (pooled / norms).astype(np.float32)

            results.extend(pooled.tolist())
        return results

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return self._encode_texts(texts)

    def embed_query(self, text: str) -> List[float]:
        encoded = self._encode_texts([text])
        return encoded[0] if encoded else [0.0] * self.dimension


@lru_cache(maxsize=2)
def _load_onnx_embeddings(model_name: str, cache_dir: str, quantized: bool) -> OnnxMiniLMEmbeddings:
    return OnnxMiniLMEmbeddings(
        model_name=model_name,
        cache_dir=cache_dir,
        quantized=quantized,
    )


def get_embedding_function(settings: Settings) -> OnnxMiniLMEmbeddings:
    """Return cached lightweight ONNX embedding function configured in Settings."""
    cache_dir = str(getattr(settings, "EMBEDDING_CACHE_DIR", "") or (PROJECT_ROOT / "backend" / ".model_cache"))
    quantized = bool(getattr(settings, "EMBEDDING_QUANTIZED", False))
    return _load_onnx_embeddings(settings.EMBEDDING_MODEL, cache_dir, quantized)


def ensure_embedding_model_cached(settings: Settings) -> tuple[Path, Path]:
    """Pre-download ONNX model files during Render build without keeping ONNX Runtime loaded."""
    cache_dir = str(getattr(settings, "EMBEDDING_CACHE_DIR", "") or (PROJECT_ROOT / "backend" / ".model_cache"))
    quantized = bool(getattr(settings, "EMBEDDING_QUANTIZED", False))
    embedder = OnnxMiniLMEmbeddings(
        model_name=settings.EMBEDDING_MODEL,
        cache_dir=cache_dir,
        quantized=quantized,
    )
    return embedder.ensure_cached()
