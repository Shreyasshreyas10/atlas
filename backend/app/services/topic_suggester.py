"""Persistence, caching, and response formatting for suggested topics."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm import Session

from app.models import Paper, TopicSuggestion
from app.services import suggestion_scoring as scoring
from app.services.suggestion_writing import (
    build_suggestions_pdf,
    generate_ideas_for_suggestion,
    write_candidate,
)


def _params_hash(interests_text: str | None, outcome: str | None, effort: str | None, count: int) -> str:
    raw = json.dumps({"interests": (interests_text or "").strip(), "outcome": outcome, "effort": effort, "count": count}, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def suggest_topics(
    db: Session,
    dataset_id: int,
    *,
    interests_text: str | None = None,
    outcome: str | None = None,
    effort: str | None = None,
    count: int = 6,
    regenerate: bool = False,
) -> list[TopicSuggestion]:
    params_hash = _params_hash(interests_text, outcome, effort, count)
    cached = db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id,
        TopicSuggestion.params_hash == params_hash,
        TopicSuggestion.status != "dismissed",
    ).order_by(TopicSuggestion.score.desc()).all()
    if cached and not regenerate:
        return cached
    if regenerate:
        prior_rows = db.query(TopicSuggestion).filter(
            TopicSuggestion.dataset_id == dataset_id, TopicSuggestion.params_hash == params_hash,
        ).all()
        for prior_row in prior_rows:
            prior_row.status = "dismissed"
        db.flush()

    existing_rows = db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id, TopicSuggestion.params_hash == params_hash,
    ).all()
    existing_by_ref = {row.source_ref: row for row in existing_rows}

    candidates = scoring.build_candidates(db, dataset_id)
    if not candidates:
        return []
    scoring.score_candidates(db, dataset_id, candidates, interests_text)
    selected = scoring.select_diverse(candidates, count)
    for candidate in selected:
        candidate["papers"] = scoring.candidate_papers(db, dataset_id, [cluster.id for cluster in candidate["clusters"]])
        candidate["breakdown"] = {
            "opportunity": round(candidate["opportunity"], 4),
            "opportunity_raw": round(candidate["opportunity_raw"], 4),
            "momentum": round(candidate["momentum"], 4),
            "momentum_raw": round(candidate["momentum_raw"], 4),
            "literature_base": round(candidate["literature_base"], 4),
            "recent_papers": candidate["recent_papers"],
            "fit": round(candidate["fit"], 4),
            "fit_raw": round(candidate["fit_raw"], 4),
            "weights": candidate["weights"],
            "request": {"outcome": outcome, "effort": effort},
        }
        written = write_candidate(candidate, interests_text, outcome, effort)
        row = existing_by_ref.get(candidate["source_ref"])
        values = dict(
            dataset_id=dataset_id, source_type=candidate["source_type"], source_ref=candidate["source_ref"],
            title=written["title"], pitch=written["pitch"], why_now=written["why_now"],
            first_steps_json=json.dumps(written["first_steps"]), difficulty=written["difficulty"],
            difficulty_reason=written["difficulty_reason"], risks_json=json.dumps(written["risks"]),
            supporting_paper_ids_json=json.dumps(written["supporting_paper_ids"]),
            score=round(candidate["score"], 4), score_breakdown_json=json.dumps(candidate["breakdown"]),
            cluster_ids_json=json.dumps([cluster.id for cluster in candidate["clusters"]]),
            status="new", params_hash=params_hash,
        )
        if row is None:
            db.add(TopicSuggestion(**values))
        else:
            for key, value in values.items():
                setattr(row, key, value)
    db.commit()
    return db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id, TopicSuggestion.params_hash == params_hash,
        TopicSuggestion.status != "dismissed",
    ).order_by(TopicSuggestion.score.desc()).all()


def format_suggestion(db: Session, suggestion: TopicSuggestion) -> dict[str, Any]:
    paper_ids = scoring.read_json(suggestion.supporting_paper_ids_json, [])
    breakdown = scoring.read_json(suggestion.score_breakdown_json, {})
    request = breakdown.get("request") or {}
    papers = db.query(Paper).filter(Paper.id.in_(paper_ids)).all() if paper_ids else []
    paper_map = {paper.id: paper for paper in papers}
    return {
        "id": suggestion.id, "dataset_id": suggestion.dataset_id,
        "source_type": suggestion.source_type, "source_ref": suggestion.source_ref,
        "title": suggestion.title, "pitch": suggestion.pitch, "why_now": suggestion.why_now,
        "first_steps": scoring.read_json(suggestion.first_steps_json, []),
        "difficulty": suggestion.difficulty, "difficulty_reason": suggestion.difficulty_reason,
        "risks": scoring.read_json(suggestion.risks_json, []),
        "supporting_paper_ids": paper_ids,
        "supporting_papers": [
            {"id": pid, "title": paper_map[pid].title, "year": paper_map[pid].year,
             "venue": paper_map[pid].venue, "doi": paper_map[pid].doi, "url": paper_map[pid].url}
            for pid in paper_ids if pid in paper_map
        ],
        "score": suggestion.score, "score_breakdown": breakdown,
        "cluster_ids": scoring.read_json(suggestion.cluster_ids_json, []),
        "status": suggestion.status,
        "created_at": suggestion.created_at.isoformat() if suggestion.created_at else "",
        "outcome": request.get("outcome"), "effort": request.get("effort"),
    }


generate_ideas_for_suggestion = __import__("app.services.suggestion_writing", fromlist=["generate_ideas_for_suggestion"]).generate_ideas_for_suggestion
