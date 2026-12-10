"""Analysis routes (ideas, overlap, literature review) per SPEC 6.9, 6.10, 6.11, and 7."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Dataset, Review
from app.schemas import (
    CreateReviewInput,
    DatasetReviewsOut,
    OverlapExplanationOut,
    OverlapInput,
    OverlapOut,
    ReviewOut,
)
from app.services import dataset_pdf, export, llm, overlap, pdf, review

router = APIRouter(tags=["analysis"])


def _format_review(rec: Review) -> ReviewOut:
    scope = json.loads(rec.scope_json or "{}")
    refs = json.loads(rec.references_json or "[]")
    return ReviewOut(
        id=rec.id,
        dataset_id=rec.dataset_id,
        scope=scope,
        markdown=rec.markdown,
        references=refs,
        created_at=rec.created_at.isoformat() if rec.created_at else "",
    )


# --- OVERLAP CHECK ---

@router.post("/api/datasets/{dataset_id}/overlap", response_model=OverlapOut)
def check_overlap_endpoint(
    dataset_id: int,
    payload: OverlapInput,
    db: Session = Depends(get_db),
) -> OverlapOut:
    """Check idea text similarity against dataset embeddings and optionally OpenAlex live."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"},
        )

    try:
        result = overlap.check_overlap(
            db=db,
            dataset_id=dataset_id,
            text=payload.text,
            live=payload.live,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "bad_request", "message": str(exc)},
        ) from exc

    return OverlapOut(**result)


@router.post("/api/datasets/{dataset_id}/overlap-explanation", response_model=OverlapExplanationOut)
def overlap_explanation_endpoint(
    dataset_id: int,
    payload: OverlapInput,
    db: Session = Depends(get_db),
) -> OverlapExplanationOut:
    """Generate grounded LLM explanation for overlap check. Returns 409 if LLM not configured."""
    settings = get_settings()
    if settings.llm_provider == "none" or not settings.llm_provider:
        raise HTTPException(
            status_code=409,
            detail={"error": "llm_not_configured", "message": "LLM not configured"},
        )

    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"},
        )

    result = overlap.check_overlap(
        db=db,
        dataset_id=dataset_id,
        text=payload.text,
        live=False,
    )
    if not result.get("explanation"):
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "message": "Could not generate grounded explanation"},
        )

    return OverlapExplanationOut(**result["explanation"])


# --- LITERATURE REVIEW ---

@router.post("/api/datasets/{dataset_id}/review", response_model=ReviewOut, status_code=201)
def create_review(
    dataset_id: int,
    payload: CreateReviewInput,
    db: Session = Depends(get_db),
) -> ReviewOut:
    """Generate literature review in markdown with inline [P#] citations and code reference list."""
    settings = get_settings()
    if settings.llm_provider == "none" or not settings.llm_provider:
        raise HTTPException(
            status_code=409,
            detail={"error": "llm_not_configured", "message": "LLM not configured"},
        )

    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"},
        )

    try:
        review_record = review.generate_literature_review(
            db=db,
            dataset_id=dataset_id,
            cluster_ids=payload.cluster_ids,
            focus=payload.focus,
        )
    except llm.LLMNotConfiguredError as exc:
        raise HTTPException(
            status_code=409,
            detail={"error": "llm_not_configured", "message": str(exc)},
        ) from exc
    except llm.LLMError as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "llm_error", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "bad_request", "message": str(exc)},
        ) from exc

    return _format_review(review_record)


@router.get("/api/datasets/{dataset_id}/reviews", response_model=DatasetReviewsOut)
def list_dataset_reviews(
    dataset_id: int,
    db: Session = Depends(get_db),
) -> DatasetReviewsOut:
    """List all literature reviews generated for a dataset."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"},
        )

    rows = (
        db.query(Review)
        .filter(Review.dataset_id == dataset_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    formatted = [_format_review(r) for r in rows]
    return DatasetReviewsOut(
        dataset_id=dataset_id,
        total_reviews=len(formatted),
        items=formatted,
    )


@router.get("/api/reviews/{review_id}.pdf")
@router.get("/api/reviews/{review_id}/pdf")
def export_review_pdf(
    review_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Export a literature review as a publication-ready PDF document."""
    rec = db.get(Review, review_id)
    if not rec:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Review #{review_id} not found"},
        )

    dataset = db.get(Dataset, rec.dataset_id)
    doc_title = dataset.name if dataset else "Literature Review"

    scope_meta = json.loads(rec.scope_json or "{}")
    refs = json.loads(rec.references_json or "[]")

    metadata: dict[str, Any] = {
        "created_at": rec.created_at.isoformat() if rec.created_at else "",
        "papers_count": len(refs),
    }
    if scope_meta.get("focus"):
        metadata["focus"] = scope_meta["focus"]

    pdf_bytes = pdf.build_review_pdf(
        title=f"Literature Review: {doc_title}",
        markdown_content=rec.markdown,
        references=refs,
        metadata=metadata,
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="review-{review_id}.pdf"',
        },
    )


@router.get("/api/reviews/{review_id}", response_model=ReviewOut)
def get_review_by_id(
    review_id: int,
    db: Session = Depends(get_db),
) -> ReviewOut:
    """Get a literature review by ID."""
    rec = db.get(Review, review_id)
    if not rec:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Review #{review_id} not found"},
        )
    return _format_review(rec)


# --- DATASET EXPORT, IMPORT & LANDSCAPE REPORT PDF ---

@router.get("/api/datasets/{dataset_id}/export")
def export_dataset_endpoint(
    dataset_id: int,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Export a dataset bundle with all relational records and base64 embeddings."""
    try:
        return export.export_dataset(db, dataset_id)
    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": str(exc)},
        ) from exc


@router.post("/api/datasets/import")
def import_dataset_endpoint(
    bundle: dict[str, Any],
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Import a dataset bundle and restore all records and .npy embeddings."""
    try:
        new_ds = export.import_dataset(db, bundle)
        return {
            "id": new_ds.id,
            "name": new_ds.name,
            "status": new_ds.status,
            "message": f"Successfully imported dataset #{new_ds.id}",
        }
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "bad_request", "message": str(exc)},
        ) from exc


@router.get("/api/datasets/{dataset_id}/report.pdf")
@router.get("/api/datasets/{dataset_id}/report/pdf")
def export_dataset_report_pdf(
    dataset_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Generate and download a comprehensive research landscape report PDF."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"},
        )
    try:
        pdf_bytes = dataset_pdf.build_dataset_report_pdf(db, dataset_id)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={"error": "pdf_generation_error", "message": f"Failed to build report PDF: {exc}"},
        ) from exc

    slug = dataset.name.lower().replace(" ", "-")[:30]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="atlas-report-{dataset_id}-{slug}.pdf"',
        },
    )


