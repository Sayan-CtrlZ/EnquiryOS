"""BGE embedding interface with deterministic CPU hashing and optional SentenceTransformer."""

import hashlib
import re
from typing import Protocol

import numpy as np

from apps.api.config import Settings

_WORD_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")


class EmbeddingProvider(Protocol):
    """Embedding gateway tracking model name, vector dimension, and call counts."""

    model_name: str
    dimension: int
    embed_calls: int
    embedded_texts: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts into unit-normalized vectors."""
        ...


class DeterministicBGEAdapter:
    """Fast CPU multilingual-friendly feature-hashed BGE-dimension embedding adapter."""

    def __init__(
        self,
        model_name: str = "BAAI/bge-m3",
        dimension: int = 1024,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self.embed_calls = 0
        self.embedded_texts = 0

    def _vectorize_one(self, text: str) -> list[float]:
        vec = np.zeros(self.dimension, dtype=np.float32)
        lowered = text.lower()
        words = _WORD_RE.findall(lowered)

        # Unigrams + bigrams + character subwords preserve exact codes & fuzzy policy phrasing
        features: list[tuple[str, float]] = []
        for idx, word in enumerate(words):
            weight = 2.2 if any(ch.isdigit() for ch in word) else 1.4
            features.append((f"w:{word}", weight))
            if idx + 1 < len(words):
                features.append((f"bg:{word}_{words[idx + 1]}", 1.8))
            if len(word) >= 4:
                for start in range(0, len(word) - 2):
                    features.append((f"cg:{word[start : start + 3]}", 0.35))

        if not features:
            features.append(("empty", 1.0))

        for feat, w in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx_val = int.from_bytes(digest[:4], "little") % self.dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx_val] += sign * w

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return [float(x) for x in vec.tolist()]

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        self.embed_calls += 1
        self.embedded_texts += len(texts)
        return [self._vectorize_one(t) for t in texts]


class LocalSentenceTransformerBGEAdapter:
    """Optional SentenceTransformer BAAI/bge-m3 adapter when rag-local extras are installed."""

    def __init__(self, model_name: str = "BAAI/bge-m3", dimension: int = 1024) -> None:
        from sentence_transformers import SentenceTransformer  # type: ignore[import-not-found]

        self.model_name = model_name
        self.dimension = dimension
        self.embed_calls = 0
        self.embedded_texts = 0
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        self.embed_calls += 1
        self.embedded_texts += len(texts)
        vectors = self._model.encode(texts, normalize_embeddings=True)
        return [[float(x) for x in row[: self.dimension]] for row in vectors.tolist()]


def build_embedder(settings: Settings) -> EmbeddingProvider:
    """Instantiate configured embedding provider (offline deterministic vs local BGE)."""
    if settings.rag_backend == "local_bge":
        try:
            return LocalSentenceTransformerBGEAdapter(
                model_name=settings.embedding_model_name,
                dimension=settings.embedding_dimension,
            )
        except Exception:
            pass
    return DeterministicBGEAdapter(
        model_name=settings.embedding_model_name,
        dimension=settings.embedding_dimension,
    )
