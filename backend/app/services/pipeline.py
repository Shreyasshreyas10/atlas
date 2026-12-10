"""Background analysis pipeline (Stage 1: fetch + clean only)."""

from __future__ import annotations

import json
import logging
import threading
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Cluster, Dataset, DatasetPaper, Paper
from app.services import arxiv, cleaning, clustering, embedding, gaps, gap_explorer, labeling, openalex, trends
from app.services.cleaning import clean_papers

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_running: set[int] = set()


def _set_progress(
    db: Session,
    dataset: Dataset,
    *,
    status: str,
    stage: str,
    progress: int,
    error: str | None = None,
    params: dict[str, Any] | None = None,
) -> None:
    dataset.status = status
    dataset.stage = stage
    dataset.progress = max(0, min(100, progress))
    dataset.error = error
    if params is not None:
        dataset.params_json = json.dumps(params)
    db.commit()


def _load_params(dataset: Dataset) -> dict[str, Any]:
    try:
        return json.loads(dataset.params_json or "{}")
    except json.JSONDecodeError:
        return {}


def _clear_dataset_papers(db: Session, dataset_id: int) -> None:
    db.query(DatasetPaper).filter(DatasetPaper.dataset_id == dataset_id).delete()
    db.commit()


def _persist_papers(
    db: Session, dataset_id: int, papers: list[dict[str, Any]]
) -> None:
    _clear_dataset_papers(db, dataset_id)
    seen_ids: set[str] = set()
    row_idx = 0
    for item in papers:
        paper_id = item["id"]
        if paper_id in seen_ids:
            continue
        seen_ids.add(paper_id)
        existing = db.get(Paper, paper_id)
        payload = {
            "title": item["title"],
            "abstract": item["abstract"],
            "year": item.get("year"),
            "doi": item.get("doi"),
            "url": item.get("url"),
            "venue": item.get("venue"),
            "cited_by_count": int(item.get("cited_by_count") or 0),
            "authors_json": json.dumps(item.get("authors") or []),
            "keywords_json": json.dumps(item.get("keywords") or []),
            "primary_topic": item.get("primary_topic"),
            "source": item.get("source") or "openalex",
            "countries_json": json.dumps(item.get("countries") or []),
        }
        if existing is None:
            db.add(Paper(id=paper_id, **payload))
        else:
            for key, value in payload.items():
                setattr(existing, key, value)
        db.add(
            DatasetPaper(
                dataset_id=dataset_id,
                paper_id=paper_id,
                row_index=row_idx,
                x=None,
                y=None,
                cluster_id=None,
                memberships_json="[]",
            )
        )
        row_idx += 1
    db.commit()


def run_pipeline(dataset_id: int) -> None:
    """Run fetch + clean for a dataset. Safe to call from a background thread."""
    with _lock:
        if dataset_id in _running:
            return
        _running.add(dataset_id)

    db = SessionLocal()
    try:
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return

        params = _load_params(dataset)
        sources = json.loads(dataset.sources_json or '["openalex"]')
        max_papers = min(int(dataset.max_papers), 5000)

        _clear_dataset_papers(db, dataset_id)
        _set_progress(
            db, dataset, status="running", stage="fetching", progress=5, error=None
        )

        collected: list[dict[str, Any]] = []

        def on_openalex_progress(n: int, total: int) -> None:
            # fetching occupies roughly 5–55%
            pct = 5 + int(50 * (n / max(total, 1)))
            ds = db.get(Dataset, dataset_id)
            if ds is not None:
                _set_progress(db, ds, status="running", stage="fetching", progress=pct)

        if "openalex" in sources:
            collected.extend(
                openalex.collect_papers(
                    db,
                    query=dataset.query,
                    year_from=dataset.year_from,
                    year_to=dataset.year_to,
                    max_papers=max_papers,
                    on_progress=on_openalex_progress,
                )
            )

        remaining = max_papers - len(collected)
        if "arxiv" in sources and remaining > 0:
            def on_arxiv_progress(n: int, total: int) -> None:
                pct = 55 + int(15 * (n / max(total, 1)))
                ds = db.get(Dataset, dataset_id)
                if ds is not None:
                    _set_progress(
                        db, ds, status="running", stage="fetching", progress=min(pct, 70)
                    )

            collected.extend(
                arxiv.collect_papers(
                    query=dataset.query,
                    year_from=dataset.year_from,
                    year_to=dataset.year_to,
                    max_papers=remaining,
                    on_progress=on_arxiv_progress,
                )
            )

        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="cleaning", progress=65)

        kept, stats = clean_papers(collected)
        params["stats"] = stats

        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(
            db,
            dataset,
            status="running",
            stage="cleaning",
            progress=70,
            params=params,
        )

        _persist_papers(db, dataset_id, kept)

        if not kept:
            dataset = db.get(Dataset, dataset_id)
            if dataset is not None:
                _set_progress(
                    db,
                    dataset,
                    status="done",
                    stage="done",
                    progress=100,
                    params=params,
                    error=None,
                )
            return

        # Stage 2: Embedding
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="embedding", progress=75, params=params)

        vectors = embedding.embed_dataset(dataset_id, kept)

        # Stage 2: Clustering
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="clustering", progress=88, params=params)

        cluster_result = clustering.cluster_embeddings(vectors, random_state=42)
        params["clustering"] = cluster_result["params"]

        # Stage 2: Labeling
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="labeling", progress=94, params=params)

        labels = cluster_result["labels"]
        cluster_meta = cluster_result["cluster_meta"]
        k = len(cluster_meta)

        # Compute c-TF-IDF keywords per cluster
        cluster_texts: list[str] = []
        for c in range(k):
            member_indices = np.where(labels == c)[0]
            c_text = " ".join([f"{kept[i]['title']}. {kept[i]['abstract']}" for i in member_indices])
            cluster_texts.append(c_text)

        all_keywords = labeling.compute_ctfidf_keywords(cluster_texts, top_k=10)

        # Clear old clusters for this dataset if retried
        db.query(Cluster).filter(Cluster.dataset_id == dataset_id).delete()
        db.commit()

        # Create Cluster records
        cluster_db_map: dict[int, int] = {}
        for c in range(k):
            meta = cluster_meta[c]
            member_indices = np.where(labels == c)[0]
            top_papers: list[dict[str, Any]] = []
            if len(member_indices) > 0:
                c_centroid = np.array(meta["centroid"], dtype=np.float32)
                sims = np.dot(vectors[member_indices], c_centroid)
                top_order = np.argsort(sims)[::-1][:12]
                top_papers = [kept[member_indices[idx]] for idx in top_order]

            kw = all_keywords[c] if c < len(all_keywords) else []
            lbl, summary = labeling.label_cluster(c, kw, top_papers, meta["size"])

            cluster_row = Cluster(
                dataset_id=dataset_id,
                idx=c,
                label=lbl,
                summary=summary,
                size=meta["size"],
                keywords_json=json.dumps(kw),
                centroid_json=json.dumps(meta["centroid"]),
                x=meta["x"],
                y=meta["y"],
                yearly_counts_json="{}",
                trend_label="insufficient",
                relative_slope=None,
            )
            db.add(cluster_row)
            db.flush()
            cluster_db_map[c] = cluster_row.id

        db.commit()

        # Update DatasetPaper records with 2D coords, cluster_id, memberships
        paper_links = (
            db.query(DatasetPaper)
            .filter(DatasetPaper.dataset_id == dataset_id)
            .order_by(DatasetPaper.row_index.asc())
            .all()
        )
        for link in paper_links:
            idx = link.row_index
            if idx < len(cluster_result["coords_2d"]):
                link.x = float(cluster_result["coords_2d"][idx, 0])
                link.y = float(cluster_result["coords_2d"][idx, 1])
                c_label = int(labels[idx])
                link.cluster_id = cluster_db_map.get(c_label) if c_label >= 0 else None
                if idx < len(cluster_result["memberships"]):
                    raw_mems = cluster_result["memberships"][idx]
                    mapped_mems = [
                        [cluster_db_map.get(m[0], m[0]), m[1]] for m in raw_mems if m[0] in cluster_db_map
                    ]
                    link.memberships_json = json.dumps(mapped_mems)
        db.commit()

        # Stage 3: Trends
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="trends", progress=96, params=params)

        trends.compute_and_save_trends(db, dataset_id)

        # Stage 4: Gaps
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="gaps", progress=99, params=params)

        gaps.compute_and_save_gaps(db, dataset_id)

        # Stage 5: Gap Explorer (combination, emerging, regional)
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(db, dataset, status="running", stage="gap_explorer", progress=99, params=params)
        try:
            gap_explorer.run_gap_explorer(db, dataset_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gap explorer failed (non-fatal): %s", exc)

        # Stage 4 completes after gaps
        dataset = db.get(Dataset, dataset_id)
        if dataset is None:
            return
        _set_progress(
            db,
            dataset,
            status="done",
            stage="done",
            progress=100,
            params=params,
            error=None,
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Pipeline failed for dataset %s", dataset_id)
        dataset = db.get(Dataset, dataset_id)
        if dataset is not None:
            _set_progress(
                db,
                dataset,
                status="failed",
                stage=dataset.stage or "fetching",
                progress=dataset.progress,
                error=str(exc),
            )
    finally:
        db.close()
        with _lock:
            _running.discard(dataset_id)


def start_pipeline(dataset_id: int) -> None:
    thread = threading.Thread(
        target=run_pipeline, args=(dataset_id,), daemon=True, name=f"pipeline-{dataset_id}"
    )
    thread.start()
