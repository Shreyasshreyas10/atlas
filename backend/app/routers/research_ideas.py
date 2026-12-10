"""Grounded idea generation and listing endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Dataset, Idea, TopicSuggestion
from app.schemas import DatasetIdeasOut, GenerateIdeasInput, IdeaOut
from app.services import ideas, llm, topic_suggester

router = APIRouter(tags=["ideas"])


@router.post("/api/datasets/{dataset_id}/ideas", response_model=DatasetIdeasOut, status_code=201)
def generate_ideas(dataset_id: int, payload: GenerateIdeasInput, db: Session = Depends(get_db)) -> DatasetIdeasOut:
    """Generate grounded ideas for a legacy gap or a suggested topic."""
    settings = get_settings()
    if settings.llm_provider == "none" or not settings.llm_provider:
        raise HTTPException(status_code=409, detail={"error": "llm_not_configured", "message": "LLM not configured"})
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"})

    if payload.suggestion_id is not None:
        suggestion = db.get(TopicSuggestion, payload.suggestion_id)
        if suggestion is None or suggestion.dataset_id != dataset_id:
            raise HTTPException(status_code=404, detail={"error": "not_found", "message": "Suggestion not found for this dataset"})
        try:
            new_ideas = topic_suggester.generate_ideas_for_suggestion(db, suggestion)
        except llm.LLMNotConfiguredError as exc:
            raise HTTPException(status_code=409, detail={"error": "llm_not_configured", "message": str(exc)}) from exc
        except llm.LLMError as exc:
            raise HTTPException(status_code=502, detail={"error": "llm_error", "message": str(exc)}) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"error": "bad_request", "message": str(exc)}) from exc
    else:
        if payload.gap_id is None:
            raise HTTPException(status_code=400, detail={"error": "bad_request", "message": "gap_id or suggestion_id is required"})
        try:
            new_ideas = ideas.generate_ideas_for_gap(db, dataset_id, payload.gap_id)
        except llm.LLMNotConfiguredError as exc:
            raise HTTPException(status_code=409, detail={"error": "llm_not_configured", "message": str(exc)}) from exc
        except llm.LLMError as exc:
            raise HTTPException(status_code=502, detail={"error": "llm_error", "message": str(exc)}) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail={"error": "bad_request", "message": str(exc)}) from exc

    formatted = [IdeaOut(**ideas.format_idea_with_papers(db, idea)) for idea in new_ideas]
    return DatasetIdeasOut(dataset_id=dataset_id, total_ideas=len(formatted), items=formatted)


@router.get("/api/datasets/{dataset_id}/ideas", response_model=DatasetIdeasOut)
def list_ideas(dataset_id: int, db: Session = Depends(get_db)) -> DatasetIdeasOut:
    dataset = db.get(Dataset, dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Dataset #{dataset_id} not found"})
    rows = db.query(Idea).filter(Idea.dataset_id == dataset_id).order_by(Idea.created_at.desc()).all()
    formatted = [IdeaOut(**ideas.format_idea_with_papers(db, row)) for row in rows]
    return DatasetIdeasOut(dataset_id=dataset_id, total_ideas=len(formatted), items=formatted)
