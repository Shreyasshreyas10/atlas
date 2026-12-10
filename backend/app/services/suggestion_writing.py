"""LLM-checked suggestion writing, template fallbacks, and shortlist exports."""

from __future__ import annotations

import json
import re
from html import escape
from io import BytesIO
from typing import Any

from sqlalchemy.orm import Session

from app.models import Cluster, Idea, Paper, TopicSuggestion
from app.services import llm
from app.services.suggestion_scoring import candidate_papers, read_json


def template_card(candidate: dict[str, Any]) -> dict[str, Any]:
    clusters = candidate["clusters"]
    if len(clusters) >= 2:
        title = f"Combine {clusters[0].label} with {clusters[1].label}"
    elif clusters:
        title = f"Explore the growing area {clusters[0].label}"
    else:
        title = candidate["title"] or "Explore a research topic"
    cluster_evidence = " ".join(
        f"{cluster.label}: {cluster.summary}" for cluster in clusters if cluster.summary
    )
    evidence = cluster_evidence or candidate.get("summary") or "Candidate selected from the dataset's scored gaps and trends."
    return {
        "title": title[:200],
        "pitch": f"Data basis: {evidence}",
        "why_now": f"The candidate has a score of {candidate['score']:.2f} and {candidate['recent_papers']} papers in the last three complete years.",
        "first_steps": ["Read the supporting papers", "Define a focused research question", "Check the relevant datasets and methods"],
        "difficulty": "medium",
        "difficulty_reason": "Estimate based on the scope of the existing literature; feasibility depends on the final question.",
        "risks": ["The apparent opportunity may narrow after a broader literature search."],
        "supporting_paper_ids": [paper.id for paper in candidate.get("papers", [])[:8]],
    }


def _numbers_are_grounded(texts: list[str], candidate: dict[str, Any]) -> bool:
    supplied = {f"{candidate['score']:.2f}", str(candidate["recent_papers"])}
    for key in ("opportunity", "opportunity_raw", "momentum", "momentum_raw", "literature_base", "fit", "fit_raw"):
        value = candidate.get(key)
        if value is not None:
            supplied.add(f"{value:.2f}")
    for weight in candidate.get("weights", {}).values():
        supplied.add(f"{weight:.2f}")
    for cluster in candidate["clusters"]:
        supplied.add(str(cluster.size))
        if cluster.relative_slope is not None:
            supplied.add(f"{cluster.relative_slope:.2f}")
        supplied.update(re.findall(r"(?<!\w)\d+(?:\.\d+)?%?", f"{cluster.label} {cluster.summary}"))
    for paper in candidate.get("papers", []):
        if paper.year is not None:
            supplied.add(str(paper.year))
        supplied.update(re.findall(r"(?<!\w)\d+(?:\.\d+)?%?", f"{paper.title} {paper.abstract or ''}"))
    numeric_values = [float(value) for value in supplied if re.fullmatch(r"\d+(?:\.\d+)?", value)]
    for text in texts:
        for token in re.findall(r"(?<!\w)\d+(?:\.\d+)?%?", text):
            value = token.rstrip("%")
            if value not in supplied:
                try:
                    numeric = float(value)
                except ValueError:
                    return False
                if not any(abs(numeric - allowed) < 0.011 for allowed in numeric_values):
                    return False
    return True


def _sentence_count(text: str) -> int:
    return len([part for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part])


def write_candidate(candidate: dict[str, Any], interests: str | None, outcome: str | None, effort: str | None) -> dict[str, Any]:
    fallback = template_card(candidate)
    settings = llm.get_settings()
    if settings.llm_provider == "none" or not settings.llm_provider:
        return fallback
    papers = candidate["papers"]
    context = {
        "clusters": [{"label": cluster.label, "summary": cluster.summary} for cluster in candidate["clusters"]],
        "score_breakdown": candidate["breakdown"],
        "papers": [{"id": paper.id, "title": paper.title, "year": paper.year, "abstract": (paper.abstract or "")[:500]} for paper in papers],
        "interests": interests or "", "outcome": outcome, "effort": effort,
    }
    schema = '{"title":"max 14 words","pitch":"2 sentences","why_now":"1 sentence","first_steps":["3 short steps"],"difficulty":"low|medium|high","difficulty_reason":"1 sentence","risks":["max 2"],"supporting_paper_ids":["paper ids"]}'
    allowed = {paper.id for paper in papers}
    for attempt in range(3):
        prompt = "Create a grounded research-topic suggestion from this JSON. Use ONLY its facts and numbers; cite at least 2 allowed paper IDs. Return exactly JSON." + json.dumps(context, ensure_ascii=False)
        if attempt:
            prompt += f" Correct the previous response. Allowed paper IDs: {sorted(allowed)}."
        try:
            result = llm.complete_json(
                "You are a careful academic research navigator. Never invent statistics, evidence, methods, or paper details.",
                prompt, schema,
            )
            if not isinstance(result, dict):
                continue
            ids = list(dict.fromkeys(str(pid) for pid in result.get("supporting_paper_ids", []) if str(pid) in allowed))
            steps = [str(step).strip() for step in (result.get("first_steps") or []) if str(step).strip()][:3]
            difficulty = result.get("difficulty")
            if len(ids) < 2 or len(steps) != 3 or difficulty not in {"low", "medium", "high"}:
                continue
            title = " ".join(str(result.get("title") or "").split()[:14])
            pitch = str(result.get("pitch") or "").strip()
            why = str(result.get("why_now") or "").strip()
            reason = str(result.get("difficulty_reason") or "").strip()
            if not title or not pitch or not why or not reason:
                continue
            if _sentence_count(pitch) != 2 or _sentence_count(why) != 1 or _sentence_count(reason) != 1:
                continue
            risks = [str(risk) for risk in (result.get("risks") or [])[:2]]
            if not _numbers_are_grounded([title, pitch, why, reason, *steps, *risks], candidate):
                continue
            result.update({"title": title, "pitch": pitch, "why_now": why, "first_steps": steps,
                           "difficulty_reason": reason, "risks": risks,
                           "supporting_paper_ids": ids})
            return result
        except (llm.LLMError, llm.LLMNotConfiguredError, ValueError, TypeError):
            continue
    return fallback


def generate_ideas_for_suggestion(db: Session, suggestion: TopicSuggestion) -> list[Idea]:
    """Generate and validate conventional research ideas grounded in a suggestion's clusters."""
    from app.services.ideas import validate_idea_citations

    cluster_ids = read_json(suggestion.cluster_ids_json, [])
    clusters = db.query(Cluster).filter(Cluster.id.in_(cluster_ids)).all() if cluster_ids else []
    papers = candidate_papers(db, suggestion.dataset_id, cluster_ids)
    allowed = {paper.id for paper in papers}
    if len(allowed) < 2:
        raise ValueError("At least two supporting papers are required to generate ideas.")
    context = {
        "suggestion": suggestion.title, "pitch": suggestion.pitch,
        "clusters": [{"label": cluster.label, "summary": cluster.summary} for cluster in clusters],
        "papers": [{"id": paper.id, "title": paper.title, "year": paper.year, "abstract": (paper.abstract or "")[:500]} for paper in papers],
    }
    response = llm.complete_json(
        "Generate exactly three grounded research ideas. Only cite supplied paper IDs.",
        "Use this suggestion context: " + json.dumps(context, ensure_ascii=False),
        '{"ideas":[{"question":"...","rationale":"...","method":"...","data_sources":[],"risks":[],"supporting_paper_ids":[]}]}',
    )
    raw_ideas = response.get("ideas", []) if isinstance(response, dict) else response
    saved: list[Idea] = []
    for raw in raw_ideas if isinstance(raw_ideas, list) else []:
        valid, paper_ids = validate_idea_citations(raw, allowed)
        if not valid:
            continue
        record = Idea(
            dataset_id=suggestion.dataset_id, suggestion_id=suggestion.id,
            question=str(raw.get("question") or "").strip(), rationale=str(raw.get("rationale") or "").strip(),
            method=str(raw.get("method") or "").strip(), data_sources_json=json.dumps(raw.get("data_sources") or []),
            risks_json=json.dumps((raw.get("risks") or [])[:3]), supporting_paper_ids_json=json.dumps(paper_ids),
        )
        if record.question:
            db.add(record)
            saved.append(record)
    db.commit()
    for record in saved:
        db.refresh(record)
    return saved


def build_suggestions_pdf(db: Session, dataset_id: int) -> bytes:
    """Create a shortlist PDF with references resolved exclusively from the database."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    items = db.query(TopicSuggestion).filter(
        TopicSuggestion.dataset_id == dataset_id, TopicSuggestion.status == "shortlisted",
    ).order_by(TopicSuggestion.score.desc()).all()
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=2 * cm, leftMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm)
    styles = getSampleStyleSheet()
    body = ParagraphStyle("SuggestionBody", parent=styles["BodyText"], leading=14, spaceAfter=6)
    story: list[Any] = [Paragraph("ATLAS Suggested Topics", styles["Title"]), Spacer(1, 10)]
    if not items:
        story.append(Paragraph("No shortlisted topics.", body))
    for index, item in enumerate(items, 1):
        story.extend([
            Paragraph(f"{index}. {escape(item.title)}", styles["Heading2"]),
            Paragraph(escape(item.pitch), body),
            Paragraph(f"Why now: {escape(item.why_now)}", body),
            Paragraph(
                f"Score: {item.score:.2f} · Difficulty estimate: {escape(item.difficulty)} — "
                f"{escape(item.difficulty_reason)}",
                body,
            ),
        ])
        breakdown = read_json(item.score_breakdown_json, {})
        evidence = (
            f"Why this stands out — Opportunity: {breakdown.get('opportunity', 0):.2f} "
            f"(raw {breakdown.get('opportunity_raw', 0):.2f}); Momentum: "
            f"{breakdown.get('momentum', 0):.2f} (slope {breakdown.get('momentum_raw', 0):.3f}); "
            f"Literature base: {breakdown.get('literature_base', 0):.2f} "
            f"({breakdown.get('recent_papers', 0)} papers in the last 3 complete years); "
            f"Fit: {breakdown.get('fit', 0):.2f}."
        )
        story.append(Paragraph(escape(evidence), body))
        steps = read_json(item.first_steps_json, [])
        if steps:
            story.append(Paragraph("First steps: " + escape("; ".join(str(step) for step in steps[:3])), body))
        risks = read_json(item.risks_json, [])
        if risks:
            story.append(Paragraph("Risks: " + escape("; ".join(str(risk) for risk in risks[:2])), body))
        paper_ids = read_json(item.supporting_paper_ids_json, [])
        papers = db.query(Paper).filter(Paper.id.in_(paper_ids)).all() if paper_ids else []
        for paper in papers:
            authors = read_json(paper.authors_json, [])
            reference = f"{authors[0] if authors else 'Unknown author'} ({paper.year or 'n.d.'}). {paper.title}."
            if paper.venue:
                reference += f" {paper.venue}."
            reference += f" {paper.doi or paper.url or paper.id}"
            story.append(Paragraph(escape(reference), body))
        story.append(Spacer(1, 8))
    doc.build(story)
    return buffer.getvalue()
