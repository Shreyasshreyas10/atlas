"""Gap Explorer service — four gap types per the Gap Explorer spec.

Types:
  combination — reuses the existing pair scoring, stores ALL eligible pairs with score > 0.
  emerging    — small rising clusters (size <= median cluster size).
  stated      — opt-in LLM job: extracts open problems stated by authors.
  regional    — clusters under-represented for a chosen country.

Run after the pipeline's gaps step via run_gap_explorer(db, dataset_id).
Stated gaps are on-demand only (started by the API).
"""

from __future__ import annotations

import datetime
import json
import logging
import math
import re
import threading
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.models import Cluster, DatasetPaper, Gap, GapItem, Paper

logger = logging.getLogger(__name__)

# In-memory progress store for stated jobs {dataset_id: {"status", "progress", "message"}}
_stated_progress: dict[int, dict[str, Any]] = {}
_stated_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_clusters(db: Session, dataset_id: int) -> list[dict[str, Any]]:
    rows = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .order_by(Cluster.idx.asc())
        .all()
    )
    result = []
    for c in rows:
        result.append({
            "id": c.id,
            "idx": c.idx,
            "label": c.label,
            "size": c.size,
            "trend_label": c.trend_label,
            "relative_slope": c.relative_slope,
            "centroid": json.loads(c.centroid_json or "[]"),
            "yearly_counts": json.loads(c.yearly_counts_json or "{}"),
        })
    return result


def _load_paper_records(db: Session, dataset_id: int) -> list[dict[str, Any]]:
    """Load papers for a dataset with memberships and country data."""
    links = (
        db.query(
            Paper.id,
            Paper.title,
            Paper.abstract,
            Paper.year,
            Paper.cited_by_count,
            Paper.source,
            Paper.countries_json,
            DatasetPaper.cluster_id,
            DatasetPaper.memberships_json,
        )
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id)
        .all()
    )
    result = []
    for (pid, ptitle, pabstract, pyear, pcited, psource,
         pcountries_json, pcid, pmems_json) in links:
        raw_mems = json.loads(pmems_json or "[]")
        mem_dict = {int(m[0]): float(m[1]) for m in raw_mems if len(m) >= 2}
        countries = json.loads(pcountries_json or "[]")
        result.append({
            "id": pid,
            "title": ptitle,
            "abstract": pabstract or "",
            "year": pyear,
            "cited_by_count": pcited,
            "source": psource,
            "countries": countries,
            "cluster_id": pcid,
            "memberships": mem_dict,
        })
    return result


def _recent_years(n: int = 3) -> set[int]:
    cur = datetime.date.today().year
    return {cur - n + i for i in range(n)}


# ---------------------------------------------------------------------------
# 1. Combination gaps
# ---------------------------------------------------------------------------

def compute_combination_gaps(
    db: Session,
    dataset_id: int,
    *,
    membership_threshold: float = 0.15,
    min_cluster_size: int = 30,
    min_similarity: float = 0.25,
    max_similarity: float = 0.80,
) -> list[dict[str, Any]]:
    """Reuse the existing pair scoring but store ALL eligible pairs with score > 0."""
    from app.services.gaps import find_gaps

    clusters = _load_clusters(db, dataset_id)
    papers = _load_paper_records(db, dataset_id)
    total = len(papers)

    if total == 0 or len(clusters) < 2:
        return []

    # find_gaps with max_gaps=99999 to get all, then filter score > 0
    all_pairs = find_gaps(
        clusters=clusters,
        paper_records=papers,
        total_papers=total,
        membership_threshold=membership_threshold,
        min_cluster_size=min_cluster_size,
        min_similarity=min_similarity,
        max_similarity=max_similarity,
        max_gaps=99_999,
    )
    return [g for g in all_pairs if g["score"] > 0]


def _save_combination_gap_items(db: Session, dataset_id: int, pairs: list[dict[str, Any]]) -> None:
    # Delete old combination items
    (db.query(GapItem)
       .filter(GapItem.dataset_id == dataset_id, GapItem.type == "combination")
       .delete())
    db.commit()

    for g in pairs:
        ev = g["evidence"]
        ca = ev["cluster_a"]
        cb = ev["cluster_b"]
        title = f"{ca['label']} × {cb['label']}"
        summary = (
            f"{ca['label']} ({ca['size']} papers) and {cb['label']} ({cb['size']} papers) "
            f"are active topics but only {ev['observed']:.0f} of an expected {ev['expected']:.1f} "
            f"papers combine them (similarity {ev['similarity']:.2f})."
        )
        db.add(GapItem(
            dataset_id=dataset_id,
            type="combination",
            title=title,
            summary=summary,
            score=g["score"],
            evidence_json=json.dumps(ev),
            status="new",
        ))
    db.commit()


# ---------------------------------------------------------------------------
# 2. Emerging gaps
# ---------------------------------------------------------------------------

def compute_emerging_gaps(
    db: Session,
    dataset_id: int,
) -> list[dict[str, Any]]:
    """Rising clusters with size <= median cluster size.

    score = relative_slope * (1 - size / max_cluster_size)
    """
    clusters = _load_clusters(db, dataset_id)
    papers = _load_paper_records(db, dataset_id)

    rising = [c for c in clusters if c["trend_label"] == "rising" and c["relative_slope"] is not None]
    if not rising:
        return []

    sizes = [c["size"] for c in clusters]
    if not sizes:
        return []

    max_size = max(sizes)
    median_size = float(np.median(sizes))
    recent_yrs = _recent_years(3)

    items: list[dict[str, Any]] = []
    for c in rising:
        if c["size"] > median_size:
            continue  # Only small rising clusters

        slope = float(c["relative_slope"])
        score = slope * (1.0 - c["size"] / max(max_size, 1))
        if score <= 0:
            continue

        # 5 most recent papers in this cluster
        cluster_papers = sorted(
            [p for p in papers if p["cluster_id"] == c["id"]],
            key=lambda p: (p["year"] or 0),
            reverse=True,
        )
        recent_papers = [
            {"id": p["id"], "title": p["title"], "year": p["year"], "cited_by_count": p["cited_by_count"]}
            for p in cluster_papers[:5]
        ]

        evidence = {
            "cluster_id": c["id"],
            "cluster_label": c["label"],
            "size": c["size"],
            "median_size": round(median_size, 1),
            "relative_slope": round(slope, 4),
            "yearly_counts": c["yearly_counts"],
            "recent_papers": recent_papers,
        }
        items.append({
            "title": f"Emerging niche: {c['label']}",
            "summary": (
                f"{c['label']} is a rising topic with {c['size']} papers "
                f"(below the dataset median of {median_size:.0f}), "
                f"growing at {slope*100:.1f}%/yr relative slope — an early-stage area with room to grow."
            ),
            "score": round(score, 4),
            "evidence": evidence,
        })

    items.sort(key=lambda x: x["score"], reverse=True)
    return items


def _save_emerging_gap_items(db: Session, dataset_id: int, items: list[dict[str, Any]]) -> None:
    (db.query(GapItem)
       .filter(GapItem.dataset_id == dataset_id, GapItem.type == "emerging")
       .delete())
    db.commit()
    for item in items:
        db.add(GapItem(
            dataset_id=dataset_id,
            type="emerging",
            title=item["title"],
            summary=item["summary"],
            score=item["score"],
            evidence_json=json.dumps(item["evidence"]),
            status="new",
        ))
    db.commit()


# ---------------------------------------------------------------------------
# 3. Regional gaps
# ---------------------------------------------------------------------------

def compute_regional_gaps(
    db: Session,
    dataset_id: int,
    country: str = "IN",
    *,
    min_cluster_size: int = 30,
    min_coverage: float = 0.60,
    underrepresentation_threshold: float = 0.5,
) -> list[dict[str, Any]]:
    """Flag clusters where a country's share is < 50% of the dataset-wide baseline.

    Requires >= 60% of papers in the cluster to have country data.
    score = (baseline - country_share) / baseline * log(size)
    """
    clusters = _load_clusters(db, dataset_id)
    papers = _load_paper_records(db, dataset_id)
    country = country.upper()

    # Baseline: whole dataset country share
    dataset_papers_with_country = [p for p in papers if p["countries"]]
    total_with_country = len(dataset_papers_with_country)
    if total_with_country == 0:
        return []
    baseline = sum(1 for p in dataset_papers_with_country if country in p["countries"]) / total_with_country

    if baseline == 0:
        return []  # Country not represented at all in this dataset

    items: list[dict[str, Any]] = []

    for c in clusters:
        if c["size"] < min_cluster_size:
            continue

        cluster_papers = [p for p in papers if p["cluster_id"] == c["id"]]
        total_in_cluster = len(cluster_papers)
        if total_in_cluster == 0:
            continue

        with_country_data = [p for p in cluster_papers if p["countries"]]
        coverage = len(with_country_data) / total_in_cluster

        if coverage < min_coverage:
            continue  # Not enough country data

        n_with_target = sum(1 for p in with_country_data if country in p["countries"])
        country_share = n_with_target / len(with_country_data)

        if country_share >= underrepresentation_threshold * baseline:
            continue  # Not a blind spot

        score = (baseline - country_share) / baseline * math.log(max(c["size"], 1))

        # Top papers in cluster (most cited)
        top_papers = sorted(cluster_papers, key=lambda p: p["cited_by_count"], reverse=True)[:5]
        evidence = {
            "cluster_id": c["id"],
            "cluster_label": c["label"],
            "cluster_size": c["size"],
            "country": country,
            "country_share": round(country_share, 4),
            "baseline_share": round(baseline, 4),
            "coverage_pct": round(coverage * 100, 1),
            "n_papers_with_country": len(with_country_data),
            "n_papers_target_country": n_with_target,
            "top_papers": [
                {"id": p["id"], "title": p["title"], "year": p["year"], "cited_by_count": p["cited_by_count"]}
                for p in top_papers
            ],
        }
        items.append({
            "title": f"Regional gap ({country}): {c['label']}",
            "summary": (
                f"In {c['label']}, {country} authors account for only "
                f"{country_share*100:.1f}% of papers with country data, vs "
                f"{baseline*100:.1f}% across the whole dataset "
                f"(coverage: {coverage*100:.0f}% of cluster papers have country data)."
            ),
            "score": round(score, 4),
            "evidence": evidence,
        })

    items.sort(key=lambda x: x["score"], reverse=True)
    return items


def _save_regional_gap_items(
    db: Session,
    dataset_id: int,
    items: list[dict[str, Any]],
    country: str = "IN",
) -> None:
    (db.query(GapItem)
       .filter(GapItem.dataset_id == dataset_id, GapItem.type == "regional")
       .delete())
    db.commit()
    for item in items:
        db.add(GapItem(
            dataset_id=dataset_id,
            type="regional",
            title=item["title"],
            summary=item["summary"],
            score=item["score"],
            evidence_json=json.dumps(item["evidence"]),
            status="new",
        ))
    db.commit()


# ---------------------------------------------------------------------------
# 4. Stated gaps (opt-in LLM job)
# ---------------------------------------------------------------------------

def _normalize_ws(text: str) -> str:
    """Collapse whitespace for snippet matching."""
    return re.sub(r"\s+", " ", text).strip().lower()


def validate_snippet(snippet: str, abstract: str) -> bool:
    """Return True if snippet appears (case-insensitive, whitespace-normalized) in abstract."""
    if not snippet or not abstract:
        return False
    return _normalize_ws(snippet) in _normalize_ws(abstract)


def estimate_stated_job(
    db: Session,
    dataset_id: int,
    max_papers: int = 400,
) -> dict[str, Any]:
    """Estimate cost: how many papers and LLM calls."""
    papers = _load_paper_records(db, dataset_id)
    recent_yrs = _recent_years(3)

    recent = sorted(
        [p for p in papers if p["year"] in recent_yrs and p["abstract"]],
        key=lambda p: (p["year"] or 0),
        reverse=True,
    )
    older = sorted(
        [p for p in papers if p["year"] not in recent_yrs and p["abstract"]],
        key=lambda p: p["cited_by_count"],
        reverse=True,
    )

    selected = (recent + older)[:max_papers]
    n_papers = len(selected)
    n_batches = math.ceil(n_papers / 10)
    # 1 call per batch + 1 label call per group (estimate ~n_batches/5 groups)
    est_groups = max(1, n_batches // 5)
    return {
        "n_papers": n_papers,
        "n_batches": n_batches,
        "n_llm_calls": n_batches + est_groups,
    }


def _select_stated_papers(papers: list[dict[str, Any]], max_papers: int = 400) -> list[dict[str, Any]]:
    recent_yrs = _recent_years(3)
    recent = sorted(
        [p for p in papers if p["year"] in recent_yrs and p["abstract"]],
        key=lambda p: (p["year"] or 0),
        reverse=True,
    )
    older = sorted(
        [p for p in papers if p["year"] not in recent_yrs and p["abstract"]],
        key=lambda p: p["cited_by_count"],
        reverse=True,
    )
    return (recent + older)[:max_papers]


def run_stated_job(db: Session, dataset_id: int, max_papers: int = 400) -> None:
    """Synchronous stated-gap computation (called from a background thread)."""
    from app.services import embedding as emb_svc
    from app.services.llm import LLMNotConfiguredError, complete_json

    with _stated_lock:
        _stated_progress[dataset_id] = {"status": "running", "progress": 0, "message": "Starting…"}

    def _update(pct: int, msg: str) -> None:
        with _stated_lock:
            _stated_progress[dataset_id] = {"status": "running", "progress": pct, "message": msg}

    try:
        papers = _load_paper_records(db, dataset_id)
        selected = _select_stated_papers(papers, max_papers)
        if not selected:
            with _stated_lock:
                _stated_progress[dataset_id] = {"status": "done", "progress": 100, "message": "No papers found."}
            return

        _update(5, f"Processing {len(selected)} papers in batches of 10…")

        # Collect raw (paper_id, statement, snippet) tuples
        raw_items: list[dict[str, Any]] = []
        batch_size = 10
        n_batches = math.ceil(len(selected) / batch_size)

        for batch_idx in range(n_batches):
            batch = selected[batch_idx * batch_size:(batch_idx + 1) * batch_size]
            pct = 5 + int(55 * batch_idx / n_batches)
            _update(pct, f"Batch {batch_idx + 1}/{n_batches}…")

            # Build prompt
            batch_text = "\n\n".join(
                f"[{i}] {p['title']}\n{p['abstract'][:800]}"
                for i, p in enumerate(batch)
            )
            system = (
                "You extract open problems and limitations that the authors explicitly state remain unsolved. "
                "Return a JSON object with key 'results': a list of objects, one per input paper (index 0 to N-1). "
                "Each paper object has key 'items': a list (may be empty) of {\"statement\": \"<25 words, plain language>\", "
                "\"snippet\": \"<exact phrase from abstract, max 20 words>\"}. "
                "Only include problems the AUTHORS say are open or limitations they acknowledge. Return [] if none."
            )
            user = batch_text

            try:
                resp = complete_json(system, user, schema_hint={"results": [{"items": []}]})
                results = resp.get("results") or []
                for i, paper_result in enumerate(results):
                    if i >= len(batch):
                        break
                    paper = batch[i]
                    for item in paper_result.get("items") or []:
                        statement = (item.get("statement") or "").strip()
                        snippet = (item.get("snippet") or "").strip()
                        if statement and snippet and validate_snippet(snippet, paper["abstract"]):
                            raw_items.append({
                                "paper_id": paper["id"],
                                "paper_title": paper["title"],
                                "paper_year": paper["year"],
                                "paper_cited": paper["cited_by_count"],
                                "statement": statement,
                                "snippet": snippet,
                            })
            except Exception as exc:  # noqa: BLE001
                logger.warning("Stated job batch %d failed: %s", batch_idx, exc)

        if not raw_items:
            with _stated_lock:
                _stated_progress[dataset_id] = {"status": "done", "progress": 100, "message": "No open problems found."}
            _save_stated_gap_items(db, dataset_id, [])
            return

        _update(62, f"Clustering {len(raw_items)} statements…")

        # Embed statements and cluster
        statements = [r["statement"] for r in raw_items]
        embed_model = emb_svc.get_model()
        vecs = embed_model.encode(statements, normalize_embeddings=True)

        from sklearn.cluster import AgglomerativeClustering

        n_samples = len(vecs)
        if n_samples < 2:
            labels = np.zeros(n_samples, dtype=int)
        else:
            # cosine distance = 1 - cosine_similarity; for normalized vectors = 1 - dot
            dist_matrix = 1.0 - np.clip(np.dot(vecs, vecs.T), -1, 1)
            ac = AgglomerativeClustering(
                n_clusters=None,
                distance_threshold=0.25,
                metric="precomputed",
                linkage="average",
            )
            labels = ac.fit_predict(dist_matrix)

        # Group by cluster label
        groups: dict[int, list[dict[str, Any]]] = {}
        for item, label in zip(raw_items, labels):
            groups.setdefault(int(label), []).append(item)

        _update(75, f"Labelling {len(groups)} groups…")

        # Filter groups: >= 3 distinct papers
        recent_yrs = _recent_years(3)
        valid_groups: list[dict[str, Any]] = []

        for group_id, members in groups.items():
            paper_ids = list({m["paper_id"] for m in members})
            if len(paper_ids) < 3:
                continue

            # Score: weighted count of distinct papers
            distinct_weighted = sum(
                1.0 if m.get("paper_year") in recent_yrs else 0.5
                for m in members
                if m["paper_id"] in set(paper_ids)  # count once per paper
            )
            # Actually weight each distinct paper once
            paper_weights = {}
            for m in members:
                if m["paper_id"] not in paper_weights:
                    w = 1.0 if m.get("paper_year") in recent_yrs else 0.5
                    paper_weights[m["paper_id"]] = w
            score = sum(paper_weights.values())

            # Label the group via LLM
            statements_text = "\n".join(f"- {m['statement']}" for m in members[:20])
            try:
                label_resp = complete_json(
                    "Label this cluster of research open problems with a concise title (max 8 words). "
                    "Return JSON {\"label\": \"...\"}.",
                    statements_text,
                    schema_hint={"label": ""},
                )
                group_label = label_resp.get("label") or "Unstated open problem"
            except Exception:  # noqa: BLE001
                group_label = members[0]["statement"][:60]

            supporting_papers = [
                {
                    "paper_id": m["paper_id"],
                    "paper_title": m["paper_title"],
                    "paper_year": m["paper_year"],
                    "paper_cited": m["paper_cited"],
                    "statement": m["statement"],
                    "snippet": m["snippet"],
                }
                for m in members
            ]

            valid_groups.append({
                "label": group_label,
                "score": round(score, 2),
                "n_papers": len(paper_ids),
                "supporting_papers": supporting_papers,
            })

        valid_groups.sort(key=lambda x: x["score"], reverse=True)
        _update(95, f"Saving {len(valid_groups)} gap groups…")
        _save_stated_gap_items(db, dataset_id, valid_groups)

        with _stated_lock:
            _stated_progress[dataset_id] = {
                "status": "done",
                "progress": 100,
                "message": f"Found {len(valid_groups)} open-problem clusters.",
            }

    except LLMNotConfiguredError as exc:
        with _stated_lock:
            _stated_progress[dataset_id] = {"status": "error", "progress": 0, "message": str(exc)}
    except Exception as exc:  # noqa: BLE001
        logger.exception("Stated job failed for dataset %d", dataset_id)
        with _stated_lock:
            _stated_progress[dataset_id] = {"status": "error", "progress": 0, "message": str(exc)}


def get_stated_status(dataset_id: int) -> dict[str, Any]:
    with _stated_lock:
        return dict(_stated_progress.get(dataset_id, {"status": "idle", "progress": 0, "message": ""}))


def _save_stated_gap_items(db: Session, dataset_id: int, groups: list[dict[str, Any]]) -> None:
    (db.query(GapItem)
       .filter(GapItem.dataset_id == dataset_id, GapItem.type == "stated")
       .delete())
    db.commit()
    for g in groups:
        db.add(GapItem(
            dataset_id=dataset_id,
            type="stated",
            title=g["label"],
            summary=(
                f"Authors in {g['n_papers']} papers explicitly state that this problem remains open."
            ),
            score=g["score"],
            evidence_json=json.dumps({"supporting_papers": g["supporting_papers"], "n_papers": g["n_papers"]}),
            status="new",
        ))
    db.commit()


def start_stated_job(db: Session, dataset_id: int, max_papers: int = 400) -> None:
    """Start stated job in a background thread."""
    with _stated_lock:
        existing = _stated_progress.get(dataset_id, {})
        if existing.get("status") == "running":
            return  # Already running

    # Clone db session for background thread
    from app.db import SessionLocal as _SessionLocal
    thread_db = _SessionLocal()

    def _worker() -> None:
        try:
            run_stated_job(thread_db, dataset_id, max_papers)
        finally:
            thread_db.close()

    t = threading.Thread(target=_worker, daemon=True, name=f"stated-{dataset_id}")
    t.start()


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------

def run_gap_explorer(db: Session, dataset_id: int) -> None:
    """Compute combination, emerging, and regional gaps and store as GapItems."""
    logger.info("Gap explorer: combination gaps for dataset %d", dataset_id)
    combination_pairs = compute_combination_gaps(db, dataset_id)
    _save_combination_gap_items(db, dataset_id, combination_pairs)
    logger.info("Gap explorer: %d combination gaps saved", len(combination_pairs))

    logger.info("Gap explorer: emerging gaps for dataset %d", dataset_id)
    emerging = compute_emerging_gaps(db, dataset_id)
    _save_emerging_gap_items(db, dataset_id, emerging)
    logger.info("Gap explorer: %d emerging gaps saved", len(emerging))

    logger.info("Gap explorer: regional gaps for dataset %d", dataset_id)
    regional = compute_regional_gaps(db, dataset_id)
    _save_regional_gap_items(db, dataset_id, regional)
    logger.info("Gap explorer: %d regional gaps saved", len(regional))


# ---------------------------------------------------------------------------
# Backfill: read existing api_cache and add countries_json to papers
# ---------------------------------------------------------------------------

def backfill_countries(db: Session) -> int:
    """Re-read api_cache entries to populate countries_json for existing OpenAlex papers.

    Returns the number of papers updated.
    """
    from app.models import ApiCache
    from app.services.openalex import parse_work

    count = 0
    rows = db.query(ApiCache).all()
    for cache_row in rows:
        try:
            payload = json.loads(cache_row.response_json)
        except json.JSONDecodeError:
            continue
        results = payload.get("results") or []
        for work in results:
            if not isinstance(work, dict):
                continue
            paper_id_raw = str(work.get("id") or "")
            if not paper_id_raw:
                continue
            # Normalize id
            from app.services.openalex import normalize_openalex_id
            paper_id = normalize_openalex_id(paper_id_raw)
            paper = db.get(Paper, paper_id)
            if paper is None or paper.source != "openalex":
                continue
            if paper.countries_json and paper.countries_json != "[]":
                continue  # Already has data
            parsed = parse_work(work)
            countries = parsed.get("countries") or []
            if countries:
                paper.countries_json = json.dumps(countries)
                count += 1
    if count:
        db.commit()
    return count
