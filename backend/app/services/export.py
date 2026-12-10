"""Dataset export and import service per SPEC 6, 7, and 9."""

from __future__ import annotations

import base64
import json
import os
import sys
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import (
    Cluster,
    Dataset,
    DatasetPaper,
    Gap,
    Idea,
    Paper,
    Review,
)


def export_dataset(db: Session, dataset_id: int) -> dict[str, Any]:
    """Export a complete dataset bundle including records and base64 embeddings."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset #{dataset_id} not found")

    settings = get_settings()
    embeddings_dir = os.path.join(settings.data_dir, "embeddings")
    embeddings_file = os.path.join(embeddings_dir, f"{dataset_id}.npy")

    embeddings_b64 = ""
    if os.path.exists(embeddings_file):
        with open(embeddings_file, "rb") as f:
            embeddings_b64 = base64.b64encode(f.read()).decode("ascii")

    # Papers linked to this dataset
    dp_rows = db.query(DatasetPaper).filter(DatasetPaper.dataset_id == dataset_id).all()
    paper_ids = [dp.paper_id for dp in dp_rows]
    papers_rows = db.query(Paper).filter(Paper.id.in_(paper_ids)).all() if paper_ids else []

    papers_data = []
    for p in papers_rows:
        papers_data.append({
            "id": p.id,
            "title": p.title,
            "abstract": p.abstract,
            "year": p.year,
            "doi": p.doi,
            "url": p.url,
            "venue": p.venue,
            "cited_by_count": p.cited_by_count,
            "authors_json": p.authors_json,
            "keywords_json": p.keywords_json,
            "primary_topic": p.primary_topic,
            "source": p.source,
        })

    dataset_papers_data = []
    for dp in dp_rows:
        dataset_papers_data.append({
            "paper_id": dp.paper_id,
            "row_index": dp.row_index,
            "x": dp.x,
            "y": dp.y,
            "cluster_id": dp.cluster_id,
            "memberships_json": dp.memberships_json,
        })

    clusters_rows = db.query(Cluster).filter(Cluster.dataset_id == dataset_id).order_by(Cluster.idx).all()
    clusters_data = []
    for c in clusters_rows:
        clusters_data.append({
            "id": c.id,
            "idx": c.idx,
            "label": c.label,
            "summary": c.summary,
            "size": c.size,
            "keywords_json": c.keywords_json,
            "centroid_json": c.centroid_json,
            "x": c.x,
            "y": c.y,
            "yearly_counts_json": c.yearly_counts_json,
            "trend_label": c.trend_label,
            "relative_slope": c.relative_slope,
        })

    gaps_rows = db.query(Gap).filter(Gap.dataset_id == dataset_id).all()
    gaps_data = []
    for g in gaps_rows:
        gaps_data.append({
            "id": g.id,
            "cluster_a": g.cluster_a,
            "cluster_b": g.cluster_b,
            "score": g.score,
            "observed": g.observed,
            "expected": g.expected,
            "similarity": g.similarity,
            "evidence_json": g.evidence_json,
        })

    ideas_rows = db.query(Idea).filter(Idea.dataset_id == dataset_id).all()
    ideas_data = []
    for i in ideas_rows:
        ideas_data.append({
            "id": i.id,
            "gap_id": i.gap_id,
            "question": i.question,
            "rationale": i.rationale,
            "method": i.method,
            "data_sources_json": i.data_sources_json,
            "risks_json": i.risks_json,
            "supporting_paper_ids_json": i.supporting_paper_ids_json,
            "created_at": i.created_at.isoformat() if i.created_at else "",
        })

    reviews_rows = db.query(Review).filter(Review.dataset_id == dataset_id).all()
    reviews_data = []
    for r in reviews_rows:
        reviews_data.append({
            "id": r.id,
            "scope_json": r.scope_json,
            "markdown": r.markdown,
            "references_json": r.references_json,
            "created_at": r.created_at.isoformat() if r.created_at else "",
        })

    return {
        "version": "1.0",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "name": dataset.name,
            "query": dataset.query,
            "year_from": dataset.year_from,
            "year_to": dataset.year_to,
            "max_papers": dataset.max_papers,
            "sources_json": dataset.sources_json,
            "status": dataset.status,
            "stage": dataset.stage,
            "progress": dataset.progress,
            "error": dataset.error,
            "params_json": dataset.params_json,
            "created_at": dataset.created_at.isoformat() if dataset.created_at else "",
        },
        "papers": papers_data,
        "dataset_papers": dataset_papers_data,
        "clusters": clusters_data,
        "gaps": gaps_data,
        "ideas": ideas_data,
        "reviews": reviews_data,
        "embeddings_base64": embeddings_b64,
    }


def import_dataset(db: Session, bundle: dict[str, Any], new_name: str | None = None) -> Dataset:
    """Import a dataset bundle, restoring all relational records and .npy embeddings."""
    ds_meta = bundle.get("dataset")
    if not ds_meta:
        raise ValueError("Invalid bundle: missing dataset metadata")

    ds_name = new_name or ds_meta.get("name") or "Imported Dataset"

    new_ds = Dataset(
        name=ds_name,
        query=ds_meta.get("query", ""),
        year_from=ds_meta.get("year_from", 2018),
        year_to=ds_meta.get("year_to", 2024),
        max_papers=ds_meta.get("max_papers", 1000),
        sources_json=ds_meta.get("sources_json", '["openalex"]'),
        status=ds_meta.get("status", "done"),
        stage=ds_meta.get("stage", "done"),
        progress=ds_meta.get("progress", 100),
        error=ds_meta.get("error"),
        params_json=ds_meta.get("params_json", "{}"),
    )
    db.add(new_ds)
    db.flush()

    # 1. Upsert papers
    for p_data in bundle.get("papers", []):
        existing_paper = db.get(Paper, p_data["id"])
        if not existing_paper:
            new_p = Paper(**p_data)
            db.add(new_p)
    db.flush()

    # 2. Add clusters and track mapping of old_id -> new_id
    cluster_id_map: dict[int, int] = {}
    for c_data in bundle.get("clusters", []):
        old_id = c_data["id"]
        c_fields = {k: v for k, v in c_data.items() if k != "id"}
        c_fields["dataset_id"] = new_ds.id
        new_c = Cluster(**c_fields)
        db.add(new_c)
        db.flush()
        cluster_id_map[old_id] = new_c.id

    # 3. Add dataset_papers with remapped cluster_id
    for dp_data in bundle.get("dataset_papers", []):
        old_cid = dp_data.get("cluster_id")
        new_cid = cluster_id_map.get(old_cid) if old_cid is not None else None
        new_dp = DatasetPaper(
            dataset_id=new_ds.id,
            paper_id=dp_data["paper_id"],
            row_index=dp_data.get("row_index"),
            x=dp_data.get("x"),
            y=dp_data.get("y"),
            cluster_id=new_cid,
            memberships_json=dp_data.get("memberships_json", "{}"),
        )
        db.add(new_dp)
    db.flush()

    # 4. Add gaps with remapped cluster_a and cluster_b
    gap_id_map: dict[int, int] = {}
    for g_data in bundle.get("gaps", []):
        old_gid = g_data["id"]
        new_ca = cluster_id_map.get(g_data["cluster_a"], g_data["cluster_a"])
        new_cb = cluster_id_map.get(g_data["cluster_b"], g_data["cluster_b"])
        new_gap = Gap(
            dataset_id=new_ds.id,
            cluster_a=new_ca,
            cluster_b=new_cb,
            score=g_data.get("score", 0.0),
            observed=g_data.get("observed", 0.0),
            expected=g_data.get("expected", 0.0),
            similarity=g_data.get("similarity", 0.0),
            evidence_json=g_data.get("evidence_json", "{}"),
        )
        db.add(new_gap)
        db.flush()
        gap_id_map[old_gid] = new_gap.id

    # 5. Add ideas with remapped gap_id
    for i_data in bundle.get("ideas", []):
        old_gid = i_data.get("gap_id")
        new_gid = gap_id_map.get(old_gid) if old_gid is not None else None
        new_idea = Idea(
            dataset_id=new_ds.id,
            gap_id=new_gid,
            question=i_data.get("question", ""),
            rationale=i_data.get("rationale", ""),
            method=i_data.get("method", ""),
            data_sources_json=i_data.get("data_sources_json", "[]"),
            risks_json=i_data.get("risks_json", "[]"),
            supporting_paper_ids_json=i_data.get("supporting_paper_ids_json", "[]"),
        )
        db.add(new_idea)

    # 6. Add reviews
    for r_data in bundle.get("reviews", []):
        new_rev = Review(
            dataset_id=new_ds.id,
            scope_json=r_data.get("scope_json", "{}"),
            markdown=r_data.get("markdown", ""),
            references_json=r_data.get("references_json", "[]"),
        )
        db.add(new_rev)

    # 7. Restore embeddings .npy file
    embeddings_b64 = bundle.get("embeddings_base64")
    if embeddings_b64:
        settings = get_settings()
        dest_dir = os.path.join(settings.data_dir, "embeddings")
        os.makedirs(dest_dir, exist_ok=True)
        dest_file = os.path.join(dest_dir, f"{new_ds.id}.npy")
        with open(dest_file, "wb") as f:
            f.write(base64.b64decode(embeddings_b64))

    db.commit()
    db.refresh(new_ds)
    return new_ds


def main():
    """CLI helper for make demo: python -m app.services.export import fixtures/demo_dataset.json."""
    if len(sys.argv) < 3 or sys.argv[1] != "import":
        print("Usage: python -m app.services.export import <fixture_path.json>")
        sys.exit(1)

    fixture_path = sys.argv[2]
    if not os.path.exists(fixture_path):
        print(f"Error: Fixture file not found: {fixture_path}")
        sys.exit(1)

    print(f"Importing offline demo dataset from: {fixture_path}")
    with open(fixture_path, "r", encoding="utf-8") as f:
        bundle = json.load(f)

    db = SessionLocal()
    try:
        ds = import_dataset(db, bundle)
        print(f"Successfully imported demo dataset #{ds.id}: '{ds.name}'")
    finally:
        db.close()


if __name__ == "__main__":
    main()
