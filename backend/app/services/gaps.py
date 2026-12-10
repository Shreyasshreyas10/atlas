"""Research gap identification per SPEC 6.8."""

from __future__ import annotations

import datetime
import json
import logging
import math
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.models import Cluster, DatasetPaper, Gap, Paper

logger = logging.getLogger(__name__)


def compute_gap_score(
    n_a: int,
    n_b: int,
    total_papers: int,
    observed: int,
    recent_a: int,
    recent_b: int,
) -> tuple[float, float]:
    """Compute (score, expected) per SPEC 6.8:
    E = n_i * n_j / N
    score = log2((E+1)/(O+1)) * sqrt(min(recent_i, recent_j))
    """
    if total_papers <= 0:
        return 0.0, 0.0

    expected = (n_a * n_b) / total_papers
    ratio = (expected + 1.0) / (observed + 1.0)
    log_term = math.log2(ratio) if ratio > 0 else 0.0
    rec_term = math.sqrt(max(0, min(recent_a, recent_b)))
    score = log_term * rec_term
    return round(float(score), 4), round(float(expected), 2)


def get_recent_years(current_year: int | None = None, num_years: int = 3) -> set[int]:
    """Return the set of the last `num_years` complete years (excluding current partial year)."""
    cur = current_year if current_year is not None else datetime.date.today().year
    return {cur - num_years + i for i in range(num_years)}


def find_gaps(
    clusters: list[dict[str, Any]],
    paper_records: list[dict[str, Any]],
    total_papers: int,
    current_year: int | None = None,
    membership_threshold: float = 0.15,
    min_cluster_size: int = 30,
    min_similarity: float = 0.25,
    max_similarity: float = 0.80,
    max_gaps: int = 15,
) -> list[dict[str, Any]]:
    """Identify and rank under-explored topic gaps between eligible cluster pairs.

    Eligible clusters: size >= min_cluster_size (30) and trend != 'fading'.
    Pair requirement: min_similarity (0.25) <= cosine_similarity <= max_similarity (0.80).
    """
    cur_year = current_year if current_year is not None else datetime.date.today().year
    recent_years = get_recent_years(cur_year, 3)

    # 1. Filter eligible clusters
    eligible = [
        c
        for c in clusters
        if c.get("size", 0) >= min_cluster_size and c.get("trend_label") != "fading"
    ]
    if len(eligible) < 2:
        return []

    # Map papers to cluster membership values: dict[paper_id, dict[cluster_id, float]]
    paper_map: dict[str, dict[str, Any]] = {}
    cluster_mem_papers: dict[int, set[str]] = {c["id"]: set() for c in eligible}
    cluster_recent_papers: dict[int, set[str]] = {c["id"]: set() for c in eligible}

    for p in paper_records:
        pid = str(p["id"])
        paper_map[pid] = p
        p_mems = p.get("memberships") or {}
        p_cid = p.get("cluster_id")
        p_yr = p.get("year")

        for c in eligible:
            cid = c["id"]
            # Membership probability
            prob = float(p_mems.get(cid, 0.0))
            if prob < membership_threshold and p_cid == cid and not p_mems:
                prob = 1.0

            if prob >= membership_threshold:
                cluster_mem_papers[cid].add(pid)
                if p_yr is not None and p_yr in recent_years:
                    cluster_recent_papers[cid].add(pid)

    candidates: list[dict[str, Any]] = []

    # 2. Evaluate all eligible pairs
    for i in range(len(eligible)):
        for j in range(i + 1, len(eligible)):
            cA = eligible[i]
            cB = eligible[j]
            cidA = cA["id"]
            cidB = cB["id"]

            # Centroid cosine similarity
            centA = np.array(cA.get("centroid") or [], dtype=np.float32)
            centB = np.array(cB.get("centroid") or [], dtype=np.float32)
            if centA.size == 0 or centB.size == 0:
                continue

            normA = float(np.linalg.norm(centA))
            normB = float(np.linalg.norm(centB))
            if normA == 0 or normB == 0:
                continue

            sim = float(np.dot(centA, centB) / (normA * normB))
            sim_rounded = round(sim, 4)

            # Similarity window requirement per SPEC 6.8 (0.25 <= sim <= 0.80)
            if not (min_similarity <= sim <= max_similarity):
                continue

            setA = cluster_mem_papers[cidA]
            setB = cluster_mem_papers[cidB]
            nA = len(setA)
            nB = len(setB)

            # Observed overlapping papers
            both_papers = setA.intersection(setB)
            O = len(both_papers)

            recentA = len(cluster_recent_papers[cidA])
            recentB = len(cluster_recent_papers[cidB])

            score, E = compute_gap_score(
                n_a=nA,
                n_b=nB,
                total_papers=total_papers,
                observed=O,
                recent_a=recentA,
                recent_b=recentB,
            )

            # Bridge papers: papers with highest min(membership_a, membership_b)
            bridge_candidates: list[tuple[float, dict[str, Any]]] = []
            for pid, p in paper_map.items():
                mems = p.get("memberships") or {}
                mA = float(mems.get(cidA, 0.0))
                mB = float(mems.get(cidB, 0.0))
                if p.get("cluster_id") == cidA and mA == 0:
                    mA = 0.5
                if p.get("cluster_id") == cidB and mB == 0:
                    mB = 0.5
                bridge_score = min(mA, mB)
                if bridge_score > 0.02:
                    bridge_candidates.append((bridge_score, p))

            bridge_candidates.sort(key=lambda item: item[0], reverse=True)
            bridge_papers = [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "year": p.get("year"),
                    "cited_by_count": p.get("cited_by_count", 0),
                    "bridge_score": round(b_score, 4),
                }
                for b_score, p in bridge_candidates[:5]
            ]

            # 5 representative papers per cluster (sorted by citations)
            papersA = [paper_map[pid] for pid in setA if pid in paper_map]
            papersA.sort(key=lambda p: int(p.get("cited_by_count") or 0), reverse=True)
            top_papers_A = [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "year": p.get("year"),
                    "cited_by_count": p.get("cited_by_count", 0),
                }
                for p in papersA[:5]
            ]

            papersB = [paper_map[pid] for pid in setB if pid in paper_map]
            papersB.sort(key=lambda p: int(p.get("cited_by_count") or 0), reverse=True)
            top_papers_B = [
                {
                    "id": p["id"],
                    "title": p["title"],
                    "year": p.get("year"),
                    "cited_by_count": p.get("cited_by_count", 0),
                }
                for p in papersB[:5]
            ]

            explanation = (
                f"{cA['label']} and {cB['label']} each have {cA['size']} and {cB['size']} "
                f"papers and are active, so about {E:.1f} papers should combine them, but only {O} do."
            )

            evidence = {
                "cluster_a": {
                    "id": cidA,
                    "idx": cA["idx"],
                    "label": cA["label"],
                    "size": cA["size"],
                    "trend": cA["trend_label"],
                    "n_papers": nA,
                    "recent_papers": recentA,
                },
                "cluster_b": {
                    "id": cidB,
                    "idx": cB["idx"],
                    "label": cB["label"],
                    "size": cB["size"],
                    "trend": cB["trend_label"],
                    "n_papers": nB,
                    "recent_papers": recentB,
                },
                "observed": O,
                "expected": E,
                "similarity": sim_rounded,
                "explanation": explanation,
                "top_papers_a": top_papers_A,
                "top_papers_b": top_papers_B,
                "bridge_papers": bridge_papers,
            }

            candidates.append({
                "cluster_a": cidA,
                "cluster_b": cidB,
                "score": score,
                "observed": float(O),
                "expected": float(E),
                "similarity": sim_rounded,
                "evidence": evidence,
            })

    # 3. Sort by score descending and return top max_gaps (15)
    candidates.sort(key=lambda g: g["score"], reverse=True)
    return candidates[:max_gaps]


def compute_and_save_gaps(
    db: Session,
    dataset_id: int,
    current_year: int | None = None,
) -> list[dict[str, Any]]:
    """Detect and save top research gaps in the database for a dataset."""
    clusters_db = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .order_by(Cluster.idx.asc())
        .all()
    )
    if not clusters_db:
        return []

    cluster_list = []
    for c in clusters_db:
        centroid = json.loads(c.centroid_json or "[]")
        cluster_list.append({
            "id": c.id,
            "idx": c.idx,
            "label": c.label,
            "size": c.size,
            "trend_label": c.trend_label,
            "centroid": centroid,
        })

    links = (
        db.query(
            Paper.id,
            Paper.title,
            Paper.year,
            Paper.cited_by_count,
            DatasetPaper.cluster_id,
            DatasetPaper.memberships_json,
        )
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id)
        .all()
    )

    paper_records: list[dict[str, Any]] = []
    for pid, ptitle, pyear, pcited, pcid, pmems_json in links:
        raw_mems = json.loads(pmems_json or "[]")
        mem_dict = {int(m[0]): float(m[1]) for m in raw_mems if len(m) >= 2}
        paper_records.append({
            "id": pid,
            "title": ptitle,
            "year": pyear,
            "cited_by_count": pcited,
            "cluster_id": pcid,
            "memberships": mem_dict,
        })

    total_papers = len(links)

    gaps = find_gaps(
        clusters=cluster_list,
        paper_records=paper_records,
        total_papers=total_papers,
        current_year=current_year,
    )

    # Clear previous gaps for this dataset
    db.query(Gap).filter(Gap.dataset_id == dataset_id).delete()
    db.commit()

    # Insert detected gaps
    for g in gaps:
        db_gap = Gap(
            dataset_id=dataset_id,
            cluster_a=g["cluster_a"],
            cluster_b=g["cluster_b"],
            score=g["score"],
            observed=g["observed"],
            expected=g["expected"],
            similarity=g["similarity"],
            evidence_json=json.dumps(g["evidence"]),
        )
        db.add(db_gap)

    db.commit()
    return gaps
