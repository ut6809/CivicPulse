"""Semantic similarity service using sentence-transformers all-MiniLM-L6-v2 and cached embeddings."""

import hashlib
import logging
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Generates, caches, and compares normalized text embeddings."""

    def __init__(self) -> None:
        settings = get_settings()
        self.model_name = settings.embedding_model_name
        self._memory_cache: Dict[str, List[float]] = {}
        self._model = None
        self._backend_mode = "uninitialized"
        self._load_model()

    def _load_model(self) -> None:
        settings = get_settings()
        if settings.use_lightweight_embeddings:
            self._model = None
            self._backend_mode = "offline-ngram-projection-384d"
            logger.info("Using lightweight 384-d n-gram projection embeddings (USE_LIGHTWEIGHT_EMBEDDINGS=true).")
            return

        try:
            from sentence_transformers import SentenceTransformer

            # Try local cache first to avoid slow network hangs in offline mode
            try:
                self._model = SentenceTransformer(
                    self.model_name, local_files_only=True
                )
            except Exception:
                self._model = SentenceTransformer(self.model_name)
            self._backend_mode = "sentence-transformers/all-MiniLM-L6-v2"
            logger.info("Loaded SentenceTransformer model %s", self.model_name)
        except Exception as exc:
            if not settings.allow_offline_embedding_fallback:
                raise RuntimeError(
                    f"Failed to load embedding model {self.model_name}: {exc}"
                ) from exc
            logger.warning(
                "Falling back to deterministic hashed n-gram embeddings: %s", exc
            )
            self._model = None
            self._backend_mode = "offline-ngram-projection-384d"

    @property
    def backend_mode(self) -> str:
        return self._backend_mode

    @staticmethod
    def _text_key(text: str) -> str:
        return hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()

    @staticmethod
    def _fallback_embed(text: str, dim: int = 384) -> List[float]:
        """Deterministic normalized 384-d word+char n-gram projection for offline tests."""
        vec = np.zeros(dim, dtype=np.float32)
        cleaned = " ".join(text.lower().split())
        tokens = cleaned.split()
        shingles: List[str] = list(tokens)
        for i in range(len(tokens) - 1):
            shingles.append(f"{tokens[i]}_{tokens[i + 1]}")
        for tok in tokens:
            if len(tok) >= 4:
                for j in range(len(tok) - 2):
                    shingles.append(f"c:{tok[j:j+3]}")
        for item in shingles:
            digest = hashlib.blake2b(item.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            weight = 1.5 if not item.startswith("c:") else 0.5
            vec[idx] += sign * weight
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec.tolist()

    def embed(self, text: str) -> Tuple[List[float], str]:
        """Return a normalized embedding vector and model identifier, using memory cache."""
        key = self._text_key(text)
        if key in self._memory_cache:
            return self._memory_cache[key], self._backend_mode

        if self._model is not None:
            raw = self._model.encode(
                text.strip(),
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            vector = [float(x) for x in np.asarray(raw, dtype=np.float32).tolist()]
        else:
            vector = self._fallback_embed(text)

        self._memory_cache[key] = vector
        return vector, self._backend_mode

    @staticmethod
    def cosine_similarity(vec_a: Optional[List[float]], vec_b: Optional[List[float]]) -> float:
        """Compute clamped cosine similarity in [0.0, 1.0] between two embedding vectors."""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        a = np.asarray(vec_a, dtype=np.float32)
        b = np.asarray(vec_b, dtype=np.float32)
        denom = float(np.linalg.norm(a) * np.linalg.norm(b))
        if denom == 0.0:
            return 0.0
        sim = float(np.dot(a, b) / denom)
        return max(0.0, min(1.0, sim))


@lru_cache
def get_embedding_service() -> EmbeddingService:
    """Singleton cached embedding service."""
    return EmbeddingService()
