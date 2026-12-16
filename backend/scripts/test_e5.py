"""Smoke test for Multilingual E5 embeddings and cosine similarity.

Usage:
    python backend/scripts/test_e5.py
"""

import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "intfloat/multilingual-e5-small"


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    return float(np.dot(vec_a, vec_b))


def main() -> None:
    print(f"Loading {MODEL_NAME}...")
    model = SentenceTransformer(MODEL_NAME)

    # Multilingual E5 uses 'passage: ' prefix for stored documents
    passages = [
        "passage: Deep pothole on Main Street near the traffic light causing car damage.",
        "passage: Huge hole in the asphalt at Main St intersection.",
        "passage: Broken streetlight near Oak Park playground, completely dark at night.",
    ]

    embeddings = model.encode(passages, normalize_embeddings=True)
    print(f"Embedding shape: {embeddings.shape}")
    print(f"Similarity (pothole vs hole in asphalt): {cosine_similarity(embeddings[0], embeddings[1]):.4f}")
    print(f"Similarity (pothole vs streetlight):     {cosine_similarity(embeddings[0], embeddings[2]):.4f}")


if __name__ == "__main__":
    main()
