"""Backdate Gap Evaluation (SPEC Section 9).

Validates ATLAS predictive research gaps on historical publication cutoffs:
1. Builds/fetches a historical dataset up to cutoff year Y.
2. Identifies the top 15 predicted research gaps (under-explored cluster pairs).
3. Samples 15 random eligible baseline cluster pairs.
4. Collects and embeds future papers published in [Y+1, Y+2].
5. Assigns future papers to clusters by centroid similarity.
6. Measures joint co-occurrence (hits) in future papers and computes the lift ratio.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import sys
from typing import Any

# Ensure backend directory is in sys.path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
backend_dir = os.path.join(root_dir, "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

import numpy as np
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Cluster, Dataset, Gap, Paper
from app.services import cleaning, embedding, openalex
from app.services.pipeline import run_pipeline

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


def ensure_historical_dataset(
    db: Session,
    query: str,
    year_from: int,
    cutoff: int,
    max_papers: int = 500,
) -> Dataset:
    """Finds or builds a dataset for the historical period up to cutoff year Y."""
    clean_q = query.strip()
    existing = (
        db.query(Dataset)
        .filter(
            Dataset.query == clean_q,
            Dataset.year_from == year_from,
            Dataset.year_to == cutoff,
            Dataset.status == "done",
        )
        .first()
    )
    if existing:
        logger.info("Found existing dataset #%s for '%s' (%s-%s)", existing.id, clean_q, year_from, cutoff)
        return existing

    logger.info("Creating new historical dataset for '%s' (%s-%s)...", clean_q, year_from, cutoff)
    ds = Dataset(
        name=f"{clean_q.title()} (Historical {cutoff})",
        query=clean_q,
        year_from=year_from,
        year_to=cutoff,
        max_papers=max_papers,
        sources_json=json.dumps(["openalex"]),
        status="queued",
        stage="queued",
        progress=0,
    )
    db.add(ds)
    db.commit()
    db.refresh(ds)

    logger.info("Running pipeline for dataset #%s...", ds.id)
    run_pipeline(ds.id)
    db.refresh(ds)
    if ds.status != "done":
        raise RuntimeError(f"Pipeline failed for dataset #{ds.id}: {ds.error}")
    return ds


def get_top_gaps_with_clusters(
    db: Session, dataset_id: int, limit: int = 15
) -> list[dict[str, Any]]:
    """Returns top ranked gaps with their cluster objects and centroids."""
    gaps_db = (
        db.query(Gap)
        .filter(Gap.dataset_id == dataset_id)
        .order_by(Gap.score.desc())
        .limit(limit)
        .all()
    )
    clusters_db = {
        c.id: c
        for c in db.query(Cluster).filter(Cluster.dataset_id == dataset_id).all()
    }

    results = []
    for g in gaps_db:
        cA = clusters_db.get(g.cluster_a)
        cB = clusters_db.get(g.cluster_b)
        if not cA or not cB:
            continue
        try:
            centA = np.array(json.loads(cA.centroid_json or "[]"), dtype=np.float32)
            centB = np.array(json.loads(cB.centroid_json or "[]"), dtype=np.float32)
        except Exception:
            continue
        results.append({
            "gap_id": g.id,
            "cluster_a": cA,
            "cluster_b": cB,
            "score": float(g.score),
            "centroid_a": centA,
            "centroid_b": centB,
        })
    return results


def sample_random_eligible_pairs(
    db: Session,
    dataset_id: int,
    exclude_pairs: set[tuple[int, int]],
    count: int = 15,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Samples random eligible baseline cluster pairs not in top predicted gaps."""
    clusters_db = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .all()
    )
    # Eligible per SPEC 6.8: size >= 30 and trend != 'fading'
    eligible = [c for c in clusters_db if c.size >= 30 and c.trend_label != "fading"]
    if len(eligible) < 2:
        eligible = [c for c in clusters_db if c.size >= 10]
    if len(eligible) < 2:
        eligible = clusters_db

    all_pairs: list[tuple[Cluster, Cluster]] = []
    for i in range(len(eligible)):
        for j in range(i + 1, len(eligible)):
            pair_key = (min(eligible[i].id, eligible[j].id), max(eligible[i].id, eligible[j].id))
            if pair_key not in exclude_pairs:
                all_pairs.append((eligible[i], eligible[j]))

    rng = random.Random(seed)
    rng.shuffle(all_pairs)
    sampled = all_pairs[:count]

    results = []
    for cA, cB in sampled:
        try:
            centA = np.array(json.loads(cA.centroid_json or "[]"), dtype=np.float32)
            centB = np.array(json.loads(cB.centroid_json or "[]"), dtype=np.float32)
        except Exception:
            continue
        results.append({
            "cluster_a": cA,
            "cluster_b": cB,
            "centroid_a": centA,
            "centroid_b": centB,
        })
    return results


def fetch_future_papers(
    query: str,
    cutoff: int,
    max_future_papers: int = 250,
) -> tuple[list[dict[str, Any]], np.ndarray]:
    """Fetches and embeds future papers published in [cutoff + 1, cutoff + 2]."""
    y_start = cutoff + 1
    y_end = cutoff + 2
    logger.info("Fetching future validation papers for '%s' (%s-%s)...", query, y_start, y_end)

    with SessionLocal() as db:
        raw_papers = openalex.collect_papers(
            db,
            query=query,
            year_from=y_start,
            year_to=y_end,
            max_papers=max_future_papers,
        )
    cleaned_rows, _stats = cleaning.clean_papers(raw_papers)
    logger.info("Retrieved %s raw future papers; %s kept after cleaning.", len(raw_papers), len(cleaned_rows))

    if not cleaned_rows:
        return [], np.zeros((0, 384), dtype=np.float32)

    texts = [f"{p['title']}. {p.get('abstract', '')}" for p in cleaned_rows]
    embed_matrix = embedding.embed_texts(texts, batch_size=64)
    # Ensure vectors are normalized
    norms = np.linalg.norm(embed_matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    embed_matrix = embed_matrix / norms

    return cleaned_rows, embed_matrix


def compute_future_memberships(
    future_embeddings: np.ndarray,
    all_centroids: dict[int, np.ndarray],
    temperature: float = 0.08,
) -> dict[int, np.ndarray]:
    """Computes soft membership vectors for future papers against all cluster centroids."""
    if len(future_embeddings) == 0 or not all_centroids:
        return {}
    c_ids = list(all_centroids.keys())
    c_matrix = np.stack([all_centroids[cid] for cid in c_ids])  # (K, D)
    # Cosine similarities (N, K)
    sims = np.dot(future_embeddings, c_matrix.T)
    # Scaled softmax membership distribution over clusters
    exp_sims = np.exp(sims / temperature)
    memberships = exp_sims / np.sum(exp_sims, axis=1, keepdims=True)
    return {cid: memberships[:, idx] for idx, cid in enumerate(c_ids)}


def count_future_pair_hits(
    future_embeddings: np.ndarray,
    centroid_a: np.ndarray,
    centroid_b: np.ndarray,
    threshold: float = 0.15,
) -> int:
    """Counts future papers whose soft co-membership to both centroids >= threshold."""
    if len(future_embeddings) == 0:
        return 0
    # Pairwise centroid soft membership fallback
    sim_a = np.dot(future_embeddings, centroid_a)
    sim_b = np.dot(future_embeddings, centroid_b)
    # Scaled softmax for pair
    stacked = np.stack([sim_a, sim_b], axis=1)
    exp = np.exp(stacked / 0.08)
    probs = exp / np.sum(exp, axis=1, keepdims=True)
    hits = np.sum((probs[:, 0] >= threshold) & (probs[:, 1] >= threshold) & (sim_a >= 0.25) & (sim_b >= 0.25))
    return int(hits)


def run_evaluation(
    query: str = "federated learning",
    cutoff: int = 2022,
    year_from: int = 2018,
    max_papers: int = 500,
    max_future_papers: int = 250,
    threshold: float = 0.15,
    seed: int = 42,
) -> dict[str, Any]:
    """Executes the backdate evaluation and returns results."""
    with SessionLocal() as db:
        ds = ensure_historical_dataset(db, query, year_from, cutoff, max_papers)
        top_gaps = get_top_gaps_with_clusters(db, ds.id, limit=15)
        exclude = {
            (min(g["cluster_a"].id, g["cluster_b"].id), max(g["cluster_a"].id, g["cluster_b"].id))
            for g in top_gaps
        }
        random_pairs = sample_random_eligible_pairs(db, ds.id, exclude, count=15, seed=seed)

        all_clusters = db.query(Cluster).filter(Cluster.dataset_id == ds.id).all()
        centroids: dict[int, np.ndarray] = {}
        for c in all_clusters:
            try:
                centroids[c.id] = np.array(json.loads(c.centroid_json or "[]"), dtype=np.float32)
            except Exception:
                pass

    future_papers, future_embeddings = fetch_future_papers(query, cutoff, max_future_papers)
    memberships = compute_future_memberships(future_embeddings, centroids, temperature=0.08)

    gap_rows = []
    for g in top_gaps:
        cid_a = g["cluster_a"].id
        cid_b = g["cluster_b"].id
        if cid_a in memberships and cid_b in memberships:
            hits = int(np.sum((memberships[cid_a] >= threshold) & (memberships[cid_b] >= threshold)))
        else:
            hits = count_future_pair_hits(future_embeddings, g["centroid_a"], g["centroid_b"], threshold)
        gap_rows.append({
            "gap_id": g["gap_id"],
            "cluster_a": g["cluster_a"].label,
            "cluster_b": g["cluster_b"].label,
            "score": g["score"],
            "hits": hits,
        })

    random_rows = []
    for r in random_pairs:
        cid_a = r["cluster_a"].id
        cid_b = r["cluster_b"].id
        if cid_a in memberships and cid_b in memberships:
            hits = int(np.sum((memberships[cid_a] >= threshold) & (memberships[cid_b] >= threshold)))
        else:
            hits = count_future_pair_hits(future_embeddings, r["centroid_a"], r["centroid_b"], threshold)
        random_rows.append({
            "cluster_a": r["cluster_a"].label,
            "cluster_b": r["cluster_b"].label,
            "hits": hits,
        })

    return {
        "query": query,
        "cutoff": cutoff,
        "future_period": f"{cutoff + 1}-{cutoff + 2}",
        "historical_papers": ds.max_papers,
        "future_papers_count": len(future_papers),
        "threshold": threshold,
        "gaps": gap_rows,
        "random_pairs": random_rows,
    }


def format_markdown_table(eval_data: dict[str, Any]) -> str:
    """Formats evaluation results as a clean Markdown table."""
    gaps, rand = eval_data["gaps"], eval_data["random_pairs"]
    lines = [
        f"# ATLAS Backdate Evaluation: '{eval_data['query']}'",
        f"- **Historical Cutoff**: Up to {eval_data['cutoff']}",
        f"- **Future Test Window**: {eval_data['future_period']}",
        f"- **Future Papers Evaluated**: {eval_data['future_papers_count']}",
        f"- **Co-occurrence Membership Threshold**: {eval_data['threshold']}",
        "",
        "| Rank | Predicted Gap Pair (A x B) | Gap Score | Gap Hits | Random Baseline Pair | Random Hits | Ratio (Gap / Random) |",
        "|:---:|:---|:---:|:---:|:---|:---:|:---:|",
    ]

    total_gap_hits, total_rand_hits = 0, 0
    n = max(len(gaps), len(rand))

    for idx in range(n):
        g = gaps[idx] if idx < len(gaps) else None
        r = rand[idx] if idx < len(rand) else None
        g_label = f"{g['cluster_a'][:22]} x {g['cluster_b'][:22]}" if g else "N/A"
        g_score = f"{g['score']:.2f}" if g else "-"
        g_hits = g["hits"] if g else 0

        r_label = f"{r['cluster_a'][:22]} x {r['cluster_b'][:22]}" if r else "N/A"
        r_hits = r["hits"] if r else 0
        ratio_str = f"{(g_hits / r_hits):.2f}x" if r_hits > 0 else (f"{g_hits}.00x" if g_hits > 0 else "1.00x")

        total_gap_hits += g_hits
        total_rand_hits += r_hits
        lines.append(f"| {idx + 1} | {g_label} | {g_score} | {g_hits} | {r_label} | {r_hits} | {ratio_str} |")

    overall_ratio = (total_gap_hits / total_rand_hits) if total_rand_hits > 0 else 1.0
    mean_gap = total_gap_hits / len(gaps) if gaps else 0
    mean_rand = total_rand_hits / len(rand) if rand else 0

    lines.extend([
        "",
        "## Summary Metrics",
        f"- **Total Future Hits in Predicted Gaps**: {total_gap_hits}",
        f"- **Total Future Hits in Random Pairs**: {total_rand_hits}",
        f"- **Mean Hits per Gap**: {mean_gap:.2f}",
        f"- **Mean Hits per Random Pair**: {mean_rand:.2f}",
        f"- **Overall Convergence Lift Ratio**: **{overall_ratio:.2f}x**",
        "",
        "> **Methodology Note**: A future paper is counted as a 'hit' for a cluster pair if its soft",
        "> membership >= threshold to both cluster centroids, indicating cross-topic synthesis in [Y+1, Y+2].",
    ])
    return "\n".join(lines)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="ATLAS Historical Gap Backdate Evaluation")
    parser.add_argument("--query", type=str, default="federated learning", help="Research query topic")
    parser.add_argument("--cutoff", type=int, default=2022, help="Historical cutoff year Y")
    parser.add_argument("--year-from", type=int, default=2018, help="Start year for historical dataset")
    parser.add_argument("--max-papers", type=int, default=500, help="Max historical papers to collect")
    parser.add_argument("--max-future-papers", type=int, default=250, help="Max future papers to evaluate")
    parser.add_argument("--threshold", type=float, default=0.15, help="Soft membership threshold")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for baseline sampling")
    args = parser.parse_args()

    results = run_evaluation(
        query=args.query,
        cutoff=args.cutoff,
        year_from=args.year_from,
        max_papers=args.max_papers,
        max_future_papers=args.max_future_papers,
        threshold=args.threshold,
        seed=args.seed,
    )
    print("\n" + format_markdown_table(results))


if __name__ == "__main__":
    main()
