"""Data-grounded candidate construction, scoring, and diversity selection."""

from __future__ import annotations

import json
import math
from datetime import date
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Cluster, DatasetPaper, Gap, GapItem, Paper
from app.services.embedding import embed_texts


def percentile_ranks(values: list[float]) -> list[float]:
    """Return deterministic 0..1 average ranks, with ties sharing their rank."""
    if not values:
        return []
    if len(values) == 1:
        return [1.0]
    order = sorted(range(len(values)), key=lambda idx: values[idx])
    ranks = [0.0] * len(values)
    cursor = 0
    while cursor < len(order):
        end = cursor + 1
        while end < len(order) and values[order[end]] == values[order[cursor]]:
            end += 1
        rank = (cursor + end - 1) / 2 / (len(values) - 1)
        for pos in range(cursor, end):
            ranks[order[pos]] = rank
        cursor = end
    return ranks


def read_json(value: str | None, fallback: Any) -> Any:
    try:
        return json.loads(value or "")
    except (json.JSONDecodeError, TypeError):
        return fallback


def _cluster_ids(evidence: dict[str, Any]) -> list[int]:
    ids: list[int] = []
    for key in ("cluster_id", "cluster_a", "cluster_b"):
        value = evidence.get(key)
        if isinstance(value, dict):
            value = value.get("id")
        if isinstance(value, int) and value not in ids:
            ids.append(value)
    for value in evidence.get("cluster_ids") or []:
        if isinstance(value, int) and value not in ids:
            ids.append(value)
    return ids


def _recent_years() -> set[int]:
    year = date.today().year
    return {year - 3, year - 2, year - 1}


def build_candidates(db: Session, dataset_id: int) -> list[dict[str, Any]]:
    clusters = db.query(Cluster).filter(Cluster.dataset_id == dataset_id).all()
    cluster_map = {cluster.id: cluster for cluster in clusters}
    has_gap_items = db.query(GapItem.id).filter(GapItem.dataset_id == dataset_id).first() is not None
    gap_items = (db.query(GapItem)
        .filter(GapItem.dataset_id == dataset_id, GapItem.status != "dismissed")
        .order_by(GapItem.score.desc(), GapItem.id.asc()).all())
    candidates: list[dict[str, Any]] = []
    if gap_items:
        for item in gap_items:
            evidence = read_json(item.evidence_json, {})
            ids = [cid for cid in _cluster_ids(evidence) if cid in cluster_map]
            evidence_paper_ids = [
                str(record.get("paper_id") or record.get("id"))
                for key in ("supporting_papers", "recent_papers", "top_papers")
                for record in (evidence.get(key) or [])
                if record.get("paper_id") or record.get("id")
            ]
            if evidence_paper_ids:
                linked_clusters = (db.query(DatasetPaper.cluster_id)
                    .filter(DatasetPaper.dataset_id == dataset_id, DatasetPaper.paper_id.in_(evidence_paper_ids),
                            DatasetPaper.cluster_id.isnot(None)).distinct().all())
                ids.extend(cid for (cid,) in linked_clusters if cid in cluster_map and cid not in ids)
            candidates.append({
                "source_type": item.type, "source_ref": f"gap_item:{item.id}",
                "title": item.title, "summary": item.summary,
                "opportunity_raw": float(item.score),
                "clusters": [cluster_map[cid] for cid in ids], "evidence": evidence,
                "evidence_paper_ids": evidence_paper_ids,
            })
    elif not has_gap_items:
        gaps = db.query(Gap).filter(Gap.dataset_id == dataset_id).order_by(Gap.score.desc()).all()
        for gap in gaps:
            evidence = read_json(gap.evidence_json, {})
            candidates.append({
                "source_type": "combination", "source_ref": f"gap:{gap.id}",
                "title": "Topic combination", "summary": "", "opportunity_raw": float(gap.score),
                "clusters": [cluster_map[cid] for cid in (gap.cluster_a, gap.cluster_b) if cid in cluster_map],
                "evidence": evidence, "gap_id": gap.id,
            })
    for cluster in clusters:
        if cluster.trend_label == "rising" and cluster.size >= 30:
            candidates.append({
                "source_type": "rising_area", "source_ref": f"cluster:{cluster.id}",
                "title": cluster.label, "summary": cluster.summary,
                "opportunity_raw": float(cluster.relative_slope or 0.0),
                "clusters": [cluster], "evidence": {},
            })
    return candidates


def candidate_papers(db: Session, dataset_id: int, cluster_ids: list[int]) -> list[Paper]:
    if not cluster_ids:
        return []
    return (db.query(Paper).join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id, DatasetPaper.cluster_id.in_(cluster_ids))
        .order_by(Paper.cited_by_count.desc(), Paper.id.asc()).limit(8).all())


def cosine(left: np.ndarray, right: np.ndarray) -> float:
    if left.size == 0 or right.size == 0 or left.shape != right.shape:
        return 0.0
    denom = float(np.linalg.norm(left) * np.linalg.norm(right))
    return float(np.dot(left, right) / denom) if denom else 0.0


def _candidate_embedding(candidate: dict[str, Any]) -> np.ndarray:
    vectors = [np.asarray(read_json(c.centroid_json, []), dtype=np.float32) for c in candidate["clusters"]]
    vectors = [vector for vector in vectors if vector.size]
    if not vectors:
        return np.empty(0, dtype=np.float32)
    size = min(vector.size for vector in vectors)
    mean = np.mean([vector[:size] for vector in vectors], axis=0)
    norm = float(np.linalg.norm(mean))
    return mean / norm if norm else mean


def _recent_count(db: Session, dataset_id: int, cluster_ids: list[int]) -> int:
    if not cluster_ids:
        return 0
    return int(db.query(DatasetPaper.paper_id).join(Paper, Paper.id == DatasetPaper.paper_id)
        .filter(DatasetPaper.dataset_id == dataset_id, DatasetPaper.cluster_id.in_(cluster_ids),
                Paper.year.in_(_recent_years())).distinct().count())


def score_candidates(db: Session, dataset_id: int, candidates: list[dict[str, Any]], interests_text: str | None) -> None:
    settings = get_settings()
    by_type: dict[str, list[int]] = {}
    for index, candidate in enumerate(candidates):
        by_type.setdefault(candidate["source_type"], []).append(index)
    for indices in by_type.values():
        ranks = percentile_ranks([candidates[index]["opportunity_raw"] for index in indices])
        for index, rank in zip(indices, ranks):
            candidates[index]["opportunity"] = rank

    momentum_raw = [float(np.mean([cluster.relative_slope or 0.0 for cluster in item["clusters"]])) if item["clusters"] else 0.0 for item in candidates]
    momentum_ranks = percentile_ranks(momentum_raw)
    vectors = [_candidate_embedding(candidate) for candidate in candidates]
    if interests_text and any(vector.size for vector in vectors):
        interest_vector = embed_texts([interests_text.strip()])[0]
        fit_raw = [cosine(vector, interest_vector) for vector in vectors]
        fit_ranks = percentile_ranks(fit_raw)
    else:
        fit_raw = [0.5] * len(candidates)
        fit_ranks = [0.5] * len(candidates)
    weights = {
        "opportunity": settings.suggestion_opportunity_weight,
        "momentum": settings.suggestion_momentum_weight,
        "literature_base": settings.suggestion_literature_weight,
        "fit": settings.suggestion_fit_weight,
    }
    literature_raw: list[int] = []
    for index, candidate in enumerate(candidates):
        recent = _recent_count(db, dataset_id, [cluster.id for cluster in candidate["clusters"]])
        candidate.update({
            "momentum_raw": momentum_raw[index], "momentum": momentum_ranks[index],
            "recent_papers": recent, "fit_raw": fit_raw[index], "fit": fit_ranks[index],
            "embedding": vectors[index], "weights": weights,
        })
        literature_raw.append(recent)
    for candidate, rank in zip(candidates, percentile_ranks([math.log1p(value) for value in literature_raw])):
        candidate["literature_base"] = rank
        candidate["score"] = sum(candidate[key] * weight for key, weight in weights.items())


def select_diverse(candidates: list[dict[str, Any]], count: int, max_similarity: float = 0.85) -> list[dict[str, Any]]:
    """Select high-scoring candidates with maximal marginal relevance and a hard similarity cap."""
    remaining = sorted(candidates, key=lambda item: (-item["score"], item["source_ref"]))
    selected: list[dict[str, Any]] = []
    while remaining and len(selected) < count:
        choice = None
        best = -math.inf
        for candidate in remaining:
            similarities = [cosine(candidate["embedding"], item["embedding"]) for item in selected]
            if any(similarity > max_similarity for similarity in similarities):
                continue
            mmr = 0.75 * candidate["score"] - 0.25 * max(similarities, default=0.0)
            if mmr > best:
                best, choice = mmr, candidate
        if choice is None:
            break
        selected.append(choice)
        remaining.remove(choice)
    return selected
