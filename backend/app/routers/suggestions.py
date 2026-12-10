"""Suggested-topic endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Dataset, TopicSuggestion
from app.schemas import (
    DatasetSuggestionsOut,
    SuggestionStatusInput,
    SuggestTopicsInput,
    TopicSuggestionOut,
)
from app.services import topic_suggester

router = APIRouter(tags=["suggestions"])


def _dataset_or_404(db: Session, dataset_id: int) -> Dataset:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"})
    return dataset


def _response(db: Session, dataset_id: int, rows: list[TopicSuggestion]) -> DatasetSuggestionsOut:
    return DatasetSuggestionsOut(
        dataset_id=dataset_id,
        total=len(rows),
        items=[TopicSuggestionOut(**topic_suggester.format_suggestion(db, row)) for row in rows],
    )


@router.post("/api/datasets/{dataset_id}/suggestions", response_model=DatasetSuggestionsOut)
def suggest_topics(dataset_id: int, payload: SuggestTopicsInput, db: Session = Depends(get_db)) -> DatasetSuggestionsOut:
    dataset = _dataset_or_404(db, dataset_id)
    if dataset.status != "done":
        raise HTTPException(status_code=409, detail={"error": "dataset_not_ready", "message": "Wait until the dataset analysis is complete."})
    rows = topic_suggester.suggest_topics(
        db, dataset_id, interests_text=payload.interests_text,
        outcome=payload.outcome, effort=payload.effort,
        count=payload.count, regenerate=payload.regenerate,
    )
    return _response(db, dataset_id, rows)


@router.get("/api/datasets/{dataset_id}/suggestions", response_model=DatasetSuggestionsOut)
def list_suggestions(dataset_id: int, db: Session = Depends(get_db)) -> DatasetSuggestionsOut:
    _dataset_or_404(db, dataset_id)
    latest = db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id,
        TopicSuggestion.status != "dismissed",
    ).order_by(TopicSuggestion.created_at.desc()).first()
    if latest is None:
        return _response(db, dataset_id, [])
    rows = db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id,
        TopicSuggestion.params_hash == latest.params_hash,
        TopicSuggestion.status != "dismissed",
    ).order_by(TopicSuggestion.score.desc(), TopicSuggestion.created_at.desc()).all()
    return _response(db, dataset_id, rows)


@router.patch("/api/suggestions/{suggestion_id}", response_model=TopicSuggestionOut)
def update_suggestion(suggestion_id: int, payload: SuggestionStatusInput, db: Session = Depends(get_db)) -> TopicSuggestionOut:
    row = db.get(TopicSuggestion, suggestion_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Suggestion #{suggestion_id} not found"})
    row.status = payload.status
    db.commit()
    db.refresh(row)
    return TopicSuggestionOut(**topic_suggester.format_suggestion(db, row))


@router.get("/api/datasets/{dataset_id}/suggestions.pdf")
def suggestions_pdf(dataset_id: int, db: Session = Depends(get_db)) -> Response:
    dataset = _dataset_or_404(db, dataset_id)
    content = topic_suggester.build_suggestions_pdf(db, dataset_id)
    filename = f"atlas-suggestions-{dataset.id}.pdf"
    return Response(content=content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'})


