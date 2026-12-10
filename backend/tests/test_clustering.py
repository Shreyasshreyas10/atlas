"""Tests for clustering, noise assignment, and UMAP projections."""

import numpy as np

from app.services import clustering


def test_noise_assignment_rule() -> None:
    # 2 cluster centroids in 4D space
    # c0 along axis 0: [1, 0, 0, 0]
    # c1 along axis 1: [0, 1, 0, 0]
    # Point 0: member of cluster 0
    # Point 1: member of cluster 1
    # Point 2: noise point close to c0 [0.9, 0.1, 0, 0] (cosine sim ~ 0.99 >= 0.3) -> should become 0
    # Point 3: noise point orthogonal to both [0, 0, 1, 0] (cosine sim == 0.0 < 0.3) -> should remain -1
    embeddings = np.array(
        [
            [1.0, 0.0, 0.0, 0.0],
            [0.0, 1.0, 0.0, 0.0],
            [0.9, 0.1, 0.0, 0.0],
            [0.0, 0.0, 1.0, 0.0],
        ],
        dtype=np.float32,
    )
    # Normalize rows
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    embeddings = embeddings / norms

    labels = np.array([0, 1, -1, -1], dtype=np.int32)
    updated_labels, centroids = clustering.assign_noise_to_nearest_centroid(
        embeddings, labels, num_clusters=2, threshold=0.3
    )

    assert updated_labels[0] == 0
    assert updated_labels[1] == 1
    assert updated_labels[2] == 0  # Reassigned because sim >= 0.3
    assert updated_labels[3] == -1  # Kept as unassigned noise because sim < 0.3
    assert len(centroids) == 2


def test_clustering_returns_stored_params() -> None:
    # Generate 120 points in 8D with 3 synthetic clusters
    rng = np.random.default_rng(42)
    c1 = rng.normal(loc=-2.0, scale=0.3, size=(40, 8))
    c2 = rng.normal(loc=2.0, scale=0.3, size=(40, 8))
    c3 = rng.normal(loc=0.0, scale=0.3, size=(40, 8))
    raw = np.vstack([c1, c2, c3]).astype(np.float32)
    raw /= np.linalg.norm(raw, axis=1, keepdims=True)

    result = clustering.cluster_embeddings(raw, random_state=42)

    assert "params" in result
    params = result["params"]
    assert "min_cluster_size" in params
    assert "min_samples" in params
    assert "retries" in params
    assert "num_clusters" in params
    assert params["min_samples"] == 5
    assert isinstance(params["retries"], int)

    assert result["coords_2d"].shape == (120, 2)
    assert len(result["labels"]) == 120
    assert len(result["memberships"]) == 120


def test_clustering_deterministic_with_fixed_seed() -> None:
    rng = np.random.default_rng(100)
    data = rng.normal(size=(60, 16)).astype(np.float32)
    data /= np.linalg.norm(data, axis=1, keepdims=True)

    res1 = clustering.cluster_embeddings(data, random_state=42)
    res2 = clustering.cluster_embeddings(data, random_state=42)

    np.testing.assert_array_equal(res1["labels"], res2["labels"])
    np.testing.assert_allclose(res1["coords_2d"], res2["coords_2d"], atol=1e-5)
    assert res1["params"] == res2["params"]
