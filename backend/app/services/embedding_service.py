from dataclasses import dataclass
import threading
from typing import Any

import numpy as np

from app.core.config import get_settings

EXPECTED_EMBEDDING_DIM = 384

_model_lock = threading.Lock()
_model_instance: Any = None


@dataclass(frozen=True)
class EmbeddingResult:
    """Result of generating a Multilingual E5 embedding for an issue."""

    vector: list[float] | None
    dimensions: int
    status: str  # "completed" | "failed"
    error: str | None = None


def is_model_loaded() -> bool:
    """Return True if the SentenceTransformer singleton has already been loaded."""
    return _model_instance is not None


def reset_model_cache() -> None:
    """Clear the cached embedding model instance (useful for tests)."""
    global _model_instance
    with _model_lock:
        _model_instance = None


def _get_model() -> Any:
    """Lazily load and cache the SentenceTransformer model on first use."""
    global _model_instance
    if _model_instance is not None:
        return _model_instance

    with _model_lock:
        if _model_instance is None:
            # Import lazily so FastAPI startup pays zero torch/transformers overhead
            from sentence_transformers import SentenceTransformer

            settings = get_settings()
            _model_instance = SentenceTransformer(settings.E5_MODEL_NAME)
    return _model_instance


def build_issue_passage(
    *,
    title: str,
    description: str,
    category: str | None = None,
    visual_summary: str | None = None,
) -> str:
    """Format issue text with the required Multilingual E5 'passage: ' prefix."""
    parts = [part.strip() for part in (title, category, description, visual_summary) if part and part.strip()]
    joined = ". ".join(parts)
    return f"passage: {joined}"


def generate_issue_embedding(
    *,
    title: str,
    description: str,
    category: str | None = None,
    visual_summary: str | None = None,
) -> EmbeddingResult:
    """Generate a normalized 384-d E5 embedding, handling load/runtime errors gracefully."""
    passage = build_issue_passage(
        title=title,
        description=description,
        category=category,
        visual_summary=visual_summary,
    )

    try:
        model = _get_model()
        raw_vector = model.encode(passage, normalize_embeddings=True)
        vec = np.asarray(raw_vector, dtype=np.float32).reshape(-1)
    except Exception as exc:  # noqa: BLE001
        return EmbeddingResult(
            vector=None,
            dimensions=0,
            status="failed",
            error=f"Embedding generation failed: {exc}",
        )

    if vec.shape[0] != EXPECTED_EMBEDDING_DIM:
        return EmbeddingResult(
            vector=None,
            dimensions=int(vec.shape[0]),
            status="failed",
            error=(
                f"Expected {EXPECTED_EMBEDDING_DIM}-d embedding for PostgreSQL Vector(384), "
                f"got {vec.shape[0]}-d."
            ),
        )

    norm = float(np.linalg.norm(vec))
    if norm > 0.0 and not np.isclose(norm, 1.0, atol=1e-3):
        vec = vec / norm

    return EmbeddingResult(
        vector=vec.tolist(),
        dimensions=EXPECTED_EMBEDDING_DIM,
        status="completed",
    )
