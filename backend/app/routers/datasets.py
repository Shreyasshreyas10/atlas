"""Dataset routes: create, list, status, delete, papers."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Cluster, Dataset, DatasetPaper, Gap, GapItem, Idea, Paper, Review, TopicSuggestion
from app.schemas import (
    ClusterOut,
    ClusterTrendOut,
    DatasetCreate,
    DatasetGapsOut,
    DatasetMapOut,
    DatasetOut,
    DatasetStats,
    DatasetStatusOut,
    DatasetTrendsOut,
    GapOut,
    MapGapLine,
    MapPaperPoint,
    PaperListOut,
    PaperOut,
)
from app.services import gaps, trends
from app.services.pipeline import start_pipeline

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def _params(dataset: Dataset) -> dict[str, Any]:
    try:
        return json.loads(dataset.params_json or "{}")
    except json.JSONDecodeError:
        return {}


def _stats(dataset: Dataset) -> DatasetStats | None:
    stats = _params(dataset).get("stats")
    if not isinstance(stats, dict):
        return None
    return DatasetStats(
        fetched=int(stats.get("fetched", 0)),
        kept=int(stats.get("kept", 0)),
        dropped_no_abstract=int(stats.get("dropped_no_abstract", 0)),
        dropped_duplicates=int(stats.get("dropped_duplicates", 0)),
    )


def _to_out(dataset: Dataset) -> DatasetOut:
    return DatasetOut(
        id=dataset.id,
        name=dataset.name,
        query=dataset.query,
        year_from=dataset.year_from,
        year_to=dataset.year_to,
        max_papers=dataset.max_papers,
        sources=json.loads(dataset.sources_json or "[]"),
        status=dataset.status,
        stage=dataset.stage,
        progress=dataset.progress,
        error=dataset.error,
        stats=_stats(dataset),
        params=_params(dataset),
        created_at=dataset.created_at,
    )


def _get_dataset_or_404(db: Session, dataset_id: int) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset {dataset_id} not found"},
        )
    return dataset


@router.post("", response_model=DatasetOut, status_code=201)
def create_dataset(body: DatasetCreate, db: Session = Depends(get_db)) -> DatasetOut:
    dataset = Dataset(
        name=body.name.strip(),
        query=body.query.strip(),
        year_from=body.year_from,
        year_to=body.year_to,
        max_papers=body.max_papers,
        sources_json=json.dumps(body.sources),
        status="queued",
        stage="queued",
        progress=0,
        error=None,
        params_json="{}",
    )
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    start_pipeline(dataset.id)
    return _to_out(dataset)


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)) -> list[DatasetOut]:
    rows = db.query(Dataset).order_by(Dataset.created_at.desc()).all()
    return [_to_out(row) for row in rows]


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset_id: int, db: Session = Depends(get_db)) -> DatasetOut:
    return _to_out(_get_dataset_or_404(db, dataset_id))


@router.get("/{dataset_id}/status", response_model=DatasetStatusOut)
def get_dataset_status(dataset_id: int, db: Session = Depends(get_db)) -> DatasetStatusOut:
    dataset = _get_dataset_or_404(db, dataset_id)
    return DatasetStatusOut(
        id=dataset.id,
        status=dataset.status,
        stage=dataset.stage,
        progress=dataset.progress,
        error=dataset.error,
        stats=_stats(dataset),
    )


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(dataset_id: int, db: Session = Depends(get_db)) -> None:
    dataset = _get_dataset_or_404(db, dataset_id)
    db.query(Idea).filter(Idea.dataset_id == dataset_id).delete()
    db.query(TopicSuggestion).filter(TopicSuggestion.dataset_id == dataset_id).delete()
    db.query(Review).filter(Review.dataset_id == dataset_id).delete()
    db.query(GapItem).filter(GapItem.dataset_id == dataset_id).delete()
    db.query(DatasetPaper).filter(DatasetPaper.dataset_id == dataset_id).delete()
    db.query(Cluster).filter(Cluster.dataset_id == dataset_id).delete()
    db.query(Gap).filter(Gap.dataset_id == dataset_id).delete()
    db.delete(dataset)
    db.commit()
    emb_path = get_settings().embeddings_dir / f"{dataset_id}.npy"
    if emb_path.exists():
        try:
            emb_path.unlink()
        except OSError:
            pass


@router.get("/{dataset_id}/map", response_model=DatasetMapOut)
def get_dataset_map(dataset_id: int, db: Session = Depends(get_db)) -> DatasetMapOut:
    _get_dataset_or_404(db, dataset_id)

    clusters_db = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .order_by(Cluster.idx.asc())
        .all()
    )
    cluster_out_list: list[ClusterOut] = []
    cluster_id_to_idx: dict[int, int] = {}
    cluster_coord_map: dict[int, tuple[float, float]] = {}
    for c in clusters_db:
        cluster_id_to_idx[c.id] = c.idx
        if c.x is not None and c.y is not None:
            cluster_coord_map[c.id] = (float(c.x), float(c.y))
        cluster_out_list.append(
            ClusterOut(
                id=c.id, idx=c.idx, label=c.label, summary=c.summary, size=c.size,
                keywords=json.loads(c.keywords_json or "[]"),
                centroid=json.loads(c.centroid_json or "[]"),
                x=c.x, y=c.y, yearly_counts=json.loads(c.yearly_counts_json or "{}"),
                trend_label=c.trend_label, relative_slope=c.relative_slope,
            )
        )

    # Fetch top gaps to render dashed lines between cluster centroids
    top_gaps_db = (
        db.query(Gap)
        .filter(Gap.dataset_id == dataset_id)
        .order_by(Gap.score.desc())
        .limit(10)
        .all()
    )
    gap_lines: list[MapGapLine] = []
    for g in top_gaps_db:
        ptA = cluster_coord_map.get(g.cluster_a)
        ptB = cluster_coord_map.get(g.cluster_b)
        if ptA and ptB:
            gap_lines.append(
                MapGapLine(
                    gap_id=g.id,
                    cluster_a=g.cluster_a,
                    cluster_b=g.cluster_b,
                    x0=ptA[0],
                    y0=ptA[1],
                    x1=ptB[0],
                    y1=ptB[1],
                    score=float(g.score),
                )
            )

    # Fetch up to 3000 paper points with 2D coordinates
    paper_rows = (
        db.query(
            Paper.id,
            Paper.title,
            Paper.year,
            Paper.cited_by_count,
            DatasetPaper.x,
            DatasetPaper.y,
            DatasetPaper.cluster_id,
        )
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(
            DatasetPaper.dataset_id == dataset_id,
            DatasetPaper.x.isnot(None),
            DatasetPaper.y.isnot(None),
        )
        .limit(3000)
        .all()
    )

    paper_points: list[MapPaperPoint] = []
    for pid, ptitle, pyear, pcited, px, py, pcluster_id in paper_rows:
        paper_points.append(
            MapPaperPoint(
                id=pid,
                title=ptitle,
                x=float(px),
                y=float(py),
                cluster_id=pcluster_id,
                cluster_idx=cluster_id_to_idx.get(pcluster_id) if pcluster_id is not None else None,
                year=pyear,
                cited_by_count=pcited,
            )
        )

    return DatasetMapOut(clusters=cluster_out_list, papers=paper_points, top_gaps=gap_lines)


@router.get("/{dataset_id}/trends", response_model=DatasetTrendsOut)
def get_dataset_trends(dataset_id: int, db: Session = Depends(get_db)) -> DatasetTrendsOut:
    _get_dataset_or_404(db, dataset_id)

    clusters_db = (
        db.query(Cluster)
        .filter(Cluster.dataset_id == dataset_id)
        .order_by(Cluster.idx.asc())
        .all()
    )
    if not clusters_db:
        cur_year = trends.get_current_year()
        years = trends.get_complete_years(cur_year, 10)
        return DatasetTrendsOut(
            dataset_id=dataset_id,
            current_year_excluded=cur_year,
            years=years,
            clusters=[],
            yearly_totals={},
        )

    trends_data = trends.compute_and_save_trends(db, dataset_id)
    cur_year = trends_data["current_year_excluded"]
    years = trends_data["years"]
    yearly_totals = trends_data["yearly_totals"]
    cluster_trends = trends_data["cluster_trends"]

    cluster_list: list[ClusterTrendOut] = []
    for c in clusters_db:
        c_trend = cluster_trends.get(c.id, {})
        cluster_list.append(
            ClusterTrendOut(
                id=c.id,
                idx=c.idx,
                label=c.label,
                size=c.size,
                trend_label=c.trend_label,
                relative_slope=c.relative_slope,
                yearly_counts=c_trend.get("yearly_counts", {}),
                yearly_shares=c_trend.get("yearly_shares", {}),
            )
        )

    return DatasetTrendsOut(
        dataset_id=dataset_id,
        current_year_excluded=cur_year,
        years=years,
        clusters=cluster_list,
        yearly_totals=yearly_totals,
    )


@router.get("/{dataset_id}/gaps", response_model=DatasetGapsOut)
def get_dataset_gaps(dataset_id: int, db: Session = Depends(get_db)) -> DatasetGapsOut:
    _get_dataset_or_404(db, dataset_id)

    gaps_db = (
        db.query(Gap)
        .filter(Gap.dataset_id == dataset_id)
        .order_by(Gap.score.desc())
        .all()
    )

    # Compute if not yet computed
    if not gaps_db:
        gaps.compute_and_save_gaps(db, dataset_id)
        gaps_db = (
            db.query(Gap)
            .filter(Gap.dataset_id == dataset_id)
            .order_by(Gap.score.desc())
            .all()
        )

    disclaimer = (
        "Gaps are identified based on semantic embedding similarity and co-occurrence statistics. "
        "They serve as indicative starting points for exploration, not definitive proof of novelty."
    )

    gap_items: list[GapOut] = []
    for g in gaps_db:
        evidence_dict = json.loads(g.evidence_json or "{}")
        gap_items.append(
            GapOut(
                id=g.id,
                dataset_id=g.dataset_id,
                cluster_a=g.cluster_a,
                cluster_b=g.cluster_b,
                score=g.score,
                observed=g.observed,
                expected=g.expected,
                similarity=g.similarity,
                evidence=evidence_dict,
            )
        )

    return DatasetGapsOut(
        dataset_id=dataset_id,
        total_gaps=len(gap_items),
        disclaimer=disclaimer,
        items=gap_items,
    )


@router.get("/{dataset_id}/papers", response_model=PaperListOut)
def list_dataset_papers(
    dataset_id: int,
    db: Session = Depends(get_db),
    cluster_id: int | None = None,
    q: str | None = None,
    sort: str = Query("cited_by_count", pattern="^(cited_by_count|year|title)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
) -> PaperListOut:
    _get_dataset_or_404(db, dataset_id)

    query = (
        db.query(Paper, DatasetPaper)
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id)
    )
    if cluster_id is not None:
        query = query.filter(DatasetPaper.cluster_id == cluster_id)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(or_(Paper.id.ilike(like), Paper.title.ilike(like), Paper.abstract.ilike(like)))

    total = query.count()

    if sort == "cited_by_count":
        order_col = Paper.cited_by_count.desc()
    elif sort == "year":
        order_col = Paper.year.desc()
    else:
        order_col = Paper.title.asc()

    rows = (
        query.order_by(order_col, Paper.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items: list[PaperOut] = []
    for paper, link in rows:
        items.append(
            PaperOut(
                id=paper.id, title=paper.title, abstract=paper.abstract, year=paper.year,
                doi=paper.doi, url=paper.url, venue=paper.venue, cited_by_count=paper.cited_by_count,
                authors=json.loads(paper.authors_json or "[]"),
                keywords=json.loads(paper.keywords_json or "[]"),
                primary_topic=paper.primary_topic, source=paper.source,
                cluster_id=link.cluster_id, row_index=link.row_index,
            )
        )

    return PaperListOut(items=items, total=int(total), page=page, page_size=page_size)
