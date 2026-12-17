import hashlib
from io import BytesIO
import math
from typing import List, Tuple

from langchain_core.embeddings import Embeddings
from PIL import Image


class DeterministicTestEmbeddings(Embeddings):
    """Lightweight deterministic 64-d character-trigram embeddings for fast offline RAG tests."""

    dim = 64

    def _embed(self, text: str) -> List[float]:
        vec = [0.0] * self.dim
        cleaned = (text or "").lower()
        if len(cleaned) < 3:
            cleaned = cleaned.ljust(3)
        for i in range(len(cleaned) - 2):
            gram = cleaned[i : i + 3].encode("utf-8")
            idx = int(hashlib.md5(gram).hexdigest(), 16) % self.dim
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        return [self._embed(t) for t in texts]

    def embed_query(self, text: str) -> List[float]:
        return self._embed(text)


def make_test_image_bytes(fmt: str = "JPEG", size: Tuple[int, int] = (64, 64)) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", size, color=(34, 139, 34))
    img.save(buf, format=fmt)
    return buf.getvalue()
