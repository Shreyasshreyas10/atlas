"""HDBSCAN clustering, UMAP dimensionality reduction, and noise assignment."""

from __future__ import annotations

import logging
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


def compute_umap_2d(embeddings: np.ndarray, random_state: int = 42) -> np.ndarray:
    """Project normalized embeddings to 2D for plotting."""
    n_samples = len(embeddings)
    if n_samples < 3:
        return np.zeros((n_samples, 2), dtype=np.float32)

    import umap

    n_neighbors = min(15, max(2, n_samples - 1))
    reducer = umap.UMAP(
        n_components=2,
        n_neighbors=n_neighbors,
        min_dist=0.1,
        metric="cosine",
        random_state=random_state,
    )
    coords = reducer.fit_transform(embeddings)
    return np.asarray(coords, dtype=np.float32)


def compute_umap_5d(embeddings: np.ndarray, random_state: int = 42) -> np.ndarray:
    """Project normalized embeddings to 5D for HDBSCAN clustering."""
    n_samples = len(embeddings)
    if n_samples <= 6:
        return embeddings

    n_neighbors = min(15, max(2, n_samples - 1))
    n_components = min(5, n_samples - 1)
    import umap

    reducer = umap.UMAP(
        n_components=n_components,
        n_neighbors=n_neighbors,
        min_dist=0.0,
        metric="cosine",
        random_state=random_state,
    )
    coords = reducer.fit_transform(embeddings)
    return np.asarray(coords, dtype=np.float32)


def assign_noise_to_nearest_centroid(
    embeddings: np.ndarray,
    labels: np.ndarray,
    num_clusters: int,
    threshold: float = 0.3,
) -> tuple[np.ndarray, dict[int, np.ndarray]]:
    """Assign noise papers (label == -1) to nearest centroid if cosine similarity >= threshold.

    Returns (updated_labels, centroids_dict).
    """
    updated_labels = np.copy(labels)
    centroids: dict[int, np.ndarray] = {}

    for c in range(num_clusters):
        members = np.where(labels == c)[0]
        if len(members) > 0:
            mean_vec = embeddings[members].mean(axis=0)
            norm = np.linalg.norm(mean_vec)
            centroids[c] = mean_vec / (norm if norm > 0 else 1.0)
        else:
            centroids[c] = np.zeros(embeddings.shape[1], dtype=np.float32)

    if not centroids:
        return updated_labels, centroids

    noise_indices = np.where(labels == -1)[0]
    for idx in noise_indices:
        vec = embeddings[idx]
        best_cluster = -1
        best_sim = -1.0
        for c, centroid in centroids.items():
            sim = float(np.dot(vec, centroid))
            if sim > best_sim:
                best_sim = sim
                best_cluster = c
        if best_sim >= threshold and best_cluster >= 0:
            updated_labels[idx] = best_cluster

    # Recompute centroids with all assigned papers per SPEC 6.5
    for c in range(num_clusters):
        all_members = np.where(updated_labels == c)[0]
        if len(all_members) > 0:
            mean_vec = embeddings[all_members].mean(axis=0)
            norm = np.linalg.norm(mean_vec)
            centroids[c] = mean_vec / (norm if norm > 0 else 1.0)

    return updated_labels, centroids


def cluster_embeddings(
    embeddings: np.ndarray,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run UMAP 2D + 5D, HDBSCAN with retries aiming for 6–25 clusters, and noise assignment.

    Returns a dict with:
      - coords_2d: (N, 2) array
      - labels: (N,) array of cluster ids (-1 for remaining unassigned noise)
      - centroids: dict[int, list[float]]
      - memberships: list of top 3 (cluster_idx, prob) per paper
      - cluster_meta: list of {idx, size, x, y, centroid}
      - params: dict with chosen clustering parameters
    """
    n_samples = len(embeddings)
    if n_samples == 0:
        return {
            "coords_2d": np.empty((0, 2), dtype=np.float32),
            "labels": np.empty(0, dtype=np.int32),
            "centroids": {},
            "memberships": [],
            "cluster_meta": [],
            "params": {"min_cluster_size": 15, "min_samples": 5, "retries": 0, "num_clusters": 0},
        }

    # 1. 2D Coordinates for plotting
    coords_2d = compute_umap_2d(embeddings, random_state=random_state)

    if n_samples < 6:
        labels = np.zeros(n_samples, dtype=np.int32)
        mean_vec = embeddings.mean(axis=0)
        norm = float(np.linalg.norm(mean_vec))
        centroid_vec = [float(v) for v in (mean_vec / (norm if norm > 0 else 1.0))]
        centroids = {0: centroid_vec}
        memberships = [[[0, 1.0]] for _ in range(n_samples)]
        cluster_meta = [{
            "idx": 0,
            "size": n_samples,
            "x": float(round(float(coords_2d[:, 0].mean()), 4)),
            "y": float(round(float(coords_2d[:, 1].mean()), 4)),
            "centroid": centroid_vec,
        }]
        return {
            "coords_2d": coords_2d,
            "labels": labels,
            "centroids": centroids,
            "memberships": memberships,
            "cluster_meta": cluster_meta,
            "params": {"min_cluster_size": 2, "min_samples": 2, "retries": 0, "num_clusters": 1},
        }

    # 2. 5D Coordinates for clustering
    reduced_5d = compute_umap_5d(embeddings, random_state=random_state)

    # 3. HDBSCAN with retries aiming for 6 to 25 clusters
    import hdbscan

    initial_mcs = max(15, n_samples // 80)
    if n_samples < 40:
        initial_mcs = max(3, n_samples // 5)

    candidates: list[tuple[int, Any, np.ndarray, int]] = []
    current_mcs = initial_mcs
    tried_sizes: set[int] = set()

    for attempt in range(5):  # initial + up to 4 retries
        if current_mcs in tried_sizes:
            break
        tried_sizes.add(current_mcs)

        clusterer = hdbscan.HDBSCAN(
            min_cluster_size=current_mcs,
            min_samples=min(5, max(2, current_mcs - 1)),
            cluster_selection_method="eom",
            prediction_data=True,
        )
        labels = clusterer.fit_predict(reduced_5d)
        unique_clusters = sorted([c for c in set(labels) if c != -1])
        num_clusters = len(unique_clusters)

        candidates.append((current_mcs, clusterer, labels, num_clusters))

        if 6 <= num_clusters <= 25:
            break

        # Adjust min_cluster_size
        if num_clusters < 6:
            # Too few clusters: reduce min_cluster_size
            next_mcs = max(5, int(current_mcs * 0.75))
            if next_mcs == current_mcs:
                next_mcs = max(3, current_mcs - 2)
            current_mcs = next_mcs
        else:
            # Too many clusters: increase min_cluster_size
            current_mcs = int(current_mcs * 1.35) + 3

    # Pick the best candidate (prefer 6..25, else closest to range)
    def dist_to_target(c: tuple[int, Any, np.ndarray, int]) -> int:
        k = c[3]
        if 6 <= k <= 25:
            return 0
        return min(abs(k - 6), abs(k - 25))

    best_candidate = min(candidates, key=dist_to_target)
    chosen_mcs, chosen_clusterer, raw_labels, raw_k = best_candidate
    retries = len(candidates) - 1

    # Remap clusters to sequential 0 .. k-1 if needed
    unique_active = sorted([c for c in set(raw_labels) if c != -1])
    k = len(unique_active)
    mapping = {old: new for new, old in enumerate(unique_active)}
    mapping[-1] = -1
    clean_labels = np.array([mapping.get(val, -1) for val in raw_labels], dtype=np.int32)

    # 4. Soft memberships: hdbscan.all_points_membership_vectors
    memberships: list[list[list[Any]]] = []
    try:
        raw_memberships = hdbscan.all_points_membership_vectors(chosen_clusterer)
        for i in range(n_samples):
            row = raw_memberships[i]
            # Map columns to new cluster indices
            probs: list[tuple[int, float]] = []
            for old_idx, new_idx in mapping.items():
                if old_idx >= 0 and old_idx < len(row):
                    probs.append((new_idx, float(round(float(row[old_idx]), 4))))
            probs.sort(key=lambda item: item[1], reverse=True)
            memberships.append([[c, p] for c, p in probs[:3]])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Membership vectors computation failed: %s", exc)
        memberships = [[] for _ in range(n_samples)]

    # 5. Noise assignment rule (cosine similarity >= 0.3 to nearest centroid)
    final_labels, centroids = assign_noise_to_nearest_centroid(
        embeddings, clean_labels, k, threshold=0.3
    )

    # 6. Cluster metadata
    cluster_meta: list[dict[str, Any]] = []
    for c in range(k):
        members = np.where(final_labels == c)[0]
        size = len(members)
        if size > 0:
            x_val = float(coords_2d[members, 0].mean())
            y_val = float(coords_2d[members, 1].mean())
        else:
            x_val = 0.0
            y_val = 0.0
        centroid_list = [float(round(val, 6)) for val in centroids.get(c, np.zeros(embeddings.shape[1]))]
        cluster_meta.append({
            "idx": c,
            "size": size,
            "x": float(round(x_val, 4)),
            "y": float(round(y_val, 4)),
            "centroid": centroid_list,
        })

    params = {
        "min_cluster_size": chosen_mcs,
        "min_samples": 5,
        "retries": retries,
        "num_clusters": k,
    }

    return {
        "coords_2d": coords_2d,
        "labels": final_labels,
        "centroids": {c: [float(v) for v in vec] for c, vec in centroids.items()},
        "memberships": memberships,
        "cluster_meta": cluster_meta,
        "params": params,
    }
