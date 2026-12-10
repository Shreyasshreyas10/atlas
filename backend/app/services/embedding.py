"""Text embedding using sentence-transformers (all-MiniLM-L6-v2)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from app.config import get_settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

_model_cache: dict[str, SentenceTransformer] = {}


def get_embedding_model(model_name: str | None = None) -> SentenceTransformer:
    from sentence_transformers import SentenceTransformer

    name = model_name or get_settings().embed_model
    if name not in _model_cache:
        _model_cache[name] = SentenceTransformer(name)
    return _model_cache[name]


def embed_texts(texts: list[str], *, model_name: str | None = None, batch_size: int = 64) -> np.ndarray:
    """Generate normalized float32 embeddings for a list of texts."""
    if not texts:
        return np.empty((0, 384), dtype=np.float32)
    model = get_embedding_model(model_name)
    vectors = model.encode(
        texts,
        batch_size=batch_size,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype=np.float32)


def embed_dataset(dataset_id: int, papers: list[dict[str, Any]]) -> np.ndarray:
    """Embed title + '. ' + abstract for dataset papers, save as .npy, and return."""
    settings = get_settings()
    texts = [f"{(p.get('title') or '').strip()}. {(p.get('abstract') or '').strip()}" for p in papers]
    vectors = embed_texts(texts, model_name=settings.embed_model, batch_size=64)

    # Save to data/embeddings/<dataset_id>.npy
    out_dir = settings.embeddings_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{dataset_id}.npy"
    np.save(out_path, vectors)
    return vectors


def load_dataset_embeddings(dataset_id: int) -> np.ndarray | None:
    settings = get_settings()
    path = settings.embeddings_dir / f"{dataset_id}.npy"
    if not path.exists():
        return None
    return np.load(path)
