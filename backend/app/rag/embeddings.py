"""Turn text into vectors so similar texts end up close together.

Two options, chosen with EMBEDDER in .env:
- "hashing": a simple word-based vector. No downloads, fast, used in tests. Matches on shared words.
- "fastembed": a small semantic model (bge-small, ONNX). Matches on meaning, e.g. "burst pipe" ~ "water damage".
"""
import math
import re
import zlib
from typing import Protocol

STOPWORDS = set("""a an and are as at be been by for from had has have i in is it its my of on or our
that the their there this to was we were with you your me he she they them his her not no""".split())


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vector)) or 1.0
    return [v / norm for v in vector]


class HashingEmbedder:
    def __init__(self, dims: int = 1024):
        self.dims = dims
        self.name = f"hashing-{dims}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.dims
            words = [_stem(w) for w in re.findall(r"[a-z]+", text.lower()) if w not in STOPWORDS]
            for word in words:
                vector[zlib.crc32(word.encode()) % self.dims] += 1.0
            vectors.append(_normalize([math.sqrt(v) for v in vector]))
        return vectors


class FastEmbedEmbedder:
    def __init__(self, model_name: str):
        from fastembed import TextEmbedding  # optional dependency

        self.model = TextEmbedding(model_name)
        self.name = f"fastembed-{model_name}"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_normalize([float(x) for x in v]) for v in self.model.embed(texts)]


def cosine(a: list[float], b: list[float]) -> float:
    """Both vectors are normalized, so the dot product is the cosine similarity."""
    return sum(x * y for x, y in zip(a, b))


_cached: Embedder | None = None


def get_embedder() -> Embedder:
    global _cached
    if _cached is None:
        from app.config import settings

        if settings.embedder == "fastembed":
            _cached = FastEmbedEmbedder(settings.fastembed_model)
        else:
            _cached = HashingEmbedder()
    return _cached
