"""Paper routes for detail view, embedding-based related papers, and citing works per SPEC 7."""

from __future__ import annotations

import json
import os
from typing import Any
import httpx
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import DatasetPaper, Paper
from app.services.openalex import (
    cache_key_for_request,
    get_cached_json,
    normalize_openalex_id,
    set_cached_json,
)

router = APIRouter(prefix="/api/papers", tags=["papers"])
OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def _format_paper(p: Paper) -> dict[str, Any]:
    return {
        "id": p.id,
        "title": p.title,
        "abstract": p.abstract,
        "year": p.year,
        "doi": p.doi,
        "url": p.url,
        "venue": p.venue,
        "cited_by_count": p.cited_by_count,
        "authors": json.loads(p.authors_json or "[]"),
        "keywords": json.loads(p.keywords_json or "[]"),
        "primary_topic": p.primary_topic,
        "source": p.source,
    }


@router.get("/{paper_id}")
def get_paper_by_id(
    paper_id: str,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Get full details for a paper by ID."""
    clean_id = normalize_openalex_id(paper_id)
    paper = db.get(Paper, clean_id)
    if not paper:
        # Also check with original ID string
        paper = db.get(Paper, paper_id)
    if not paper:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Paper '{paper_id}' not found"},
        )
    return _format_paper(paper)


@router.get("/{paper_id}/related")
def get_related_papers(
    paper_id: str,
    dataset_id: int = Query(..., description="Dataset ID to search within"),
    limit: int = Query(5, ge=1, le=25),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Return papers nearest to this paper in the dataset embedding space."""
    clean_id = normalize_openalex_id(paper_id)
    dp = (
        db.query(DatasetPaper)
        .filter(DatasetPaper.dataset_id == dataset_id, DatasetPaper.paper_id == clean_id)
        .first()
    )
    if not dp:
        dp = (
            db.query(DatasetPaper)
            .filter(DatasetPaper.dataset_id == dataset_id, DatasetPaper.paper_id == paper_id)
            .first()
        )
    if not dp or dp.row_index is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Paper '{paper_id}' is not indexed in dataset #{dataset_id}"},
        )

    settings = get_settings()
    embeddings_file = os.path.join(settings.data_dir, "embeddings", f"{dataset_id}.npy")
    if not os.path.exists(embeddings_file):
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Embeddings file for dataset #{dataset_id} not found"},
        )

    embeddings = np.load(embeddings_file)
    target_idx = dp.row_index
    if target_idx >= len(embeddings):
        return []

    target_vec = embeddings[target_idx]
    # Unit-normalized embeddings dot product = cosine similarity
    similarities = np.dot(embeddings, target_vec)

    # Rank all indices descending
    ranked_indices = np.argsort(similarities)[::-1]

    # Map row_index to paper_id
    all_dps = db.query(DatasetPaper).filter(DatasetPaper.dataset_id == dataset_id).all()
    idx_to_pid = {item.row_index: item.paper_id for item in all_dps if item.row_index is not None}

    related_candidates = []
    for idx in ranked_indices:
        if idx == target_idx:
            continue
        pid = idx_to_pid.get(idx)
        if pid:
            related_candidates.append((pid, float(similarities[idx])))
            if len(related_candidates) >= limit:
                break

    if not related_candidates:
        return []

    pids = [c[0] for c in related_candidates]
    papers_rows = {p.id: p for p in db.query(Paper).filter(Paper.id.in_(pids)).all()}

    results = []
    for pid, sim in related_candidates:
        p_obj = papers_rows.get(pid)
        if p_obj:
            item = _format_paper(p_obj)
            item["similarity"] = round(sim, 4)
            results.append(item)
    return results


def _fetch_citing_from_openalex(req_params: dict[str, Any]) -> dict[str, Any]:
    with httpx.Client(timeout=25.0) as client:
        res = client.get(OPENALEX_WORKS_URL, params=req_params)
        res.raise_for_status()
        return res.json()


@router.post("/{paper_id}/citing")
def get_citing_works(
    paper_id: str,
    limit: int = Query(25, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    """Fetch on-demand up to 25 citing works from OpenAlex per SPEC 7."""
    clean_id = normalize_openalex_id(paper_id)
    params = {
        "filter": f"cites:{clean_id}",
        "per-page": limit,
        "select": "id,title,publication_year,cited_by_count,doi,primary_location,authorships",
    }

    cache_key = cache_key_for_request(OPENALEX_WORKS_URL, params)
    cached = get_cached_json(db, cache_key)
    if cached is not None:
        data = cached
    else:
        settings = get_settings()
        req_params = dict(params)
        if settings.openalex_api_key:
            req_params["api_key"] = settings.openalex_api_key
        if settings.openalex_mailto:
            req_params["mailto"] = settings.openalex_mailto

        try:
            data = _fetch_citing_from_openalex(req_params)
            set_cached_json(db, cache_key, data)
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail={"error": "openalex_error", "message": f"Failed to fetch citing works: {exc}"},
            ) from exc

    results = []
    for w in data.get("results", []):
        authors = [
            a.get("author", {}).get("display_name", "")
            for a in w.get("authorships", [])
            if a.get("author", {}).get("display_name")
        ]
        venue = (w.get("primary_location") or {}).get("source", {}).get("display_name")
        results.append({
            "id": normalize_openalex_id(w.get("id") or ""),
            "title": w.get("title") or "Untitled",
            "year": w.get("publication_year"),
            "cited_by_count": int(w.get("cited_by_count") or 0),
            "doi": w.get("doi"),
            "venue": venue,
            "authors": authors[:5],
        })
    return results
