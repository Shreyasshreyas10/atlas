"""Tests for embedding generation and storage."""

import numpy as np

from app.services import embedding


def test_embed_texts_and_dataset(tmp_path, monkeypatch) -> None:
    # Use tmp_path for embeddings directory to avoid polluting real data
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "data_dir", tmp_path)

    papers = [
        {"title": "Federated Optimization in Heterogeneous Networks", "abstract": "Federated learning involves training statistical models over remote devices."},
        {"title": "Communication-Efficient Learning of Deep Networks", "abstract": "Modern mobile devices have access to a wealth of data suitable for learning."},
    ]

    vectors = embedding.embed_dataset(dataset_id=999, papers=papers)

    assert vectors.shape == (2, 384)
    assert vectors.dtype == np.float32

    # Vectors must be L2-normalized per SPEC 6.4
    norms = np.linalg.norm(vectors, axis=1)
    np.testing.assert_allclose(norms, [1.0, 1.0], atol=1e-4)

    # Saved file should load identically
    loaded = embedding.load_dataset_embeddings(999)
    assert loaded is not None
    np.testing.assert_array_equal(vectors, loaded)
