"""Research idea generation with citation validation and retry rules per SPEC 6.9."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import Cluster, Dataset, DatasetPaper, Gap, Idea, Paper
from app.services import llm


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def validate_idea_citations(
    idea: dict[str, Any],
    valid_ids: set[str],
) -> tuple[bool, list[str]]:
    """Validate supporting paper IDs against the provided context.

    Removes invalid IDs. Returns (is_valid, filtered_ids) where is_valid is True
    if at least 2 valid IDs remain.
    """
    raw_ids = idea.get("supporting_paper_ids") or []
    if isinstance(raw_ids, str):
        raw_ids = [raw_ids]

    valid_subset = [str(pid).strip() for pid in raw_ids if str(pid).strip() in valid_ids]
    # Deduplicate while preserving order
    seen: set[str] = set()
    deduped_subset: list[str] = []
    for pid in valid_subset:
        if pid not in seen:
            seen.add(pid)
            deduped_subset.append(pid)

    return len(deduped_subset) >= 2, deduped_subset


def build_gap_context(
    db: Session,
    dataset_id: int,
    gap_id: int,
) -> dict[str, Any]:
    """Retrieve top 8 papers per cluster plus bridge papers for a gap."""
    gap = db.get(Gap, gap_id)
    if not gap or gap.dataset_id != dataset_id:
        raise ValueError(f"Gap #{gap_id} not found in dataset #{dataset_id}")

    cluster_a = db.get(Cluster, gap.cluster_a)
    cluster_b = db.get(Cluster, gap.cluster_b)

    def _get_top_cluster_papers(cluster_id: int) -> list[dict[str, Any]]:
        links = (
            db.query(Paper)
            .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
            .filter(
                DatasetPaper.dataset_id == dataset_id,
                DatasetPaper.cluster_id == cluster_id,
            )
            .order_by(Paper.cited_by_count.desc())
            .limit(8)
            .all()
        )
        return [
            {
                "id": str(p.id),
                "title": p.title,
                "year": p.year,
                "abstract": (p.abstract or "")[:600],
                "cited_by_count": p.cited_by_count,
            }
            for p in links
        ]

    papers_a = _get_top_cluster_papers(cluster_a.id) if cluster_a else []
    papers_b = _get_top_cluster_papers(cluster_b.id) if cluster_b else []

    # Bridge papers from evidence_json
    bridge_ids: list[str] = []
    try:
        ev = json.loads(gap.evidence_json or "{}")
        bridge_ids = [str(bp["id"]) for bp in ev.get("bridge_papers", []) if "id" in bp]
    except (json.JSONDecodeError, KeyError):
        bridge_ids = []

    bridge_papers: list[dict[str, Any]] = []
    if bridge_ids:
        b_records = db.query(Paper).filter(Paper.id.in_(bridge_ids)).all()
        bridge_papers = [
            {
                "id": str(p.id),
                "title": p.title,
                "year": p.year,
                "abstract": (p.abstract or "")[:600],
                "cited_by_count": p.cited_by_count,
            }
            for p in b_records
        ]

    # Combine all papers and deduplicate
    all_context: dict[str, dict[str, Any]] = {}
    for p in papers_a + papers_b + bridge_papers:
        all_context[p["id"]] = p

    return {
        "gap": gap,
        "cluster_a": cluster_a,
        "cluster_b": cluster_b,
        "papers_a": papers_a,
        "papers_b": papers_b,
        "bridge_papers": bridge_papers,
        "all_papers": list(all_context.values()),
        "valid_ids": set(all_context.keys()),
    }


def _format_paper_list(papers: list[dict[str, Any]]) -> str:
    lines = []
    for p in papers:
        lines.append(
            f"- [{p['id']}] \"{p['title']}\" ({p.get('year') or 'n.d.'}, {p.get('cited_by_count', 0)} cites)\n"
            f"  Abstract: {p.get('abstract', '')[:300]}..."
        )
    return "\n".join(lines)


def generate_ideas_for_gap(
    db: Session,
    dataset_id: int,
    gap_id: int,
) -> list[Idea]:
    """Generate 3 research ideas for a gap using LLM with retry validation."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset #{dataset_id} not found")

    context = build_gap_context(db, dataset_id, gap_id)
    valid_ids: set[str] = context["valid_ids"]
    ca = context["cluster_a"]
    cb = context["cluster_b"]

    label_a = ca.label if ca else "Topic A"
    summary_a = ca.summary if ca else ""
    label_b = cb.label if cb else "Topic B"
    summary_b = cb.summary if cb else ""

    valid_ids_str = ", ".join(sorted(valid_ids))

    system_prompt = (
        "You are an expert AI research navigator and principal investigator. "
        "Your task is to generate 3 novel, high-impact research ideas that bridge two "
        "distinct but conceptually related research topics. "
        "Every idea must be strictly grounded in the provided papers, and you must cite "
        "at least 2 valid paper IDs chosen strictly from the allowed context IDs."
    )

    user_prompt = (
        f"Topic 1: {label_a}\n"
        f"Summary: {summary_a}\n"
        f"Key Papers in Topic 1:\n{_format_paper_list(context['papers_a'])}\n\n"
        f"Topic 2: {label_b}\n"
        f"Summary: {summary_b}\n"
        f"Key Papers in Topic 2:\n{_format_paper_list(context['papers_b'])}\n\n"
        f"Bridge Papers:\n{_format_paper_list(context['bridge_papers']) or 'None available'}\n\n"
        f"Allowed Context Paper IDs (you must use only these IDs):\n{valid_ids_str}\n\n"
        "Propose 3 research ideas bridging Topic 1 and Topic 2. "
        "Each idea must specify:\n"
        "- question: A concise, compelling research question\n"
        "- rationale: Why bridging these topics is timely and significant\n"
        "- method: Concrete methodology, model architecture, or experimental setup\n"
        "- data_sources: List of 1-3 datasets or benchmarks\n"
        "- risks: List of 1-3 technical or feasibility risks\n"
        "- supporting_paper_ids: List of at least 2 paper IDs from the allowed context IDs above"
    )

    schema_hint = (
        '{"ideas": [{"question": "...", "rationale": "...", "method": "...", '
        '"data_sources": ["..."], "risks": ["..."], "supporting_paper_ids": ["..."]}]}'
    )

    # Initial call
    response = llm.complete_json(system_prompt, user_prompt, schema_hint)
    raw_ideas: list[dict[str, Any]] = []
    if isinstance(response, dict) and "ideas" in response and isinstance(response["ideas"], list):
        raw_ideas = response["ideas"]
    elif isinstance(response, list):
        raw_ideas = response

    # Process and validate
    final_ideas: list[dict[str, Any]] = []
    for idea in raw_ideas:
        is_valid, filtered_ids = validate_idea_citations(idea, valid_ids)
        idea["supporting_paper_ids"] = filtered_ids

        # Retry loop for invalid ideas (up to 2 times per SPEC 6.9)
        retries = 0
        while not is_valid and retries < 2:
            retries += 1
            retry_prompt = (
                f"The following idea had invalid supporting paper IDs or fewer than 2 valid IDs:\n"
                f"Question: {idea.get('question', '')}\n"
                f"Current IDs: {idea.get('supporting_paper_ids', [])}\n\n"
                f"You MUST select at least 2 valid paper IDs chosen ONLY from this exact allowed list:\n"
                f"{valid_ids_str}\n\n"
                "Return the corrected idea with at least 2 valid supporting_paper_ids."
            )
            try:
                fixed_resp = llm.complete_json(
                    system_prompt,
                    retry_prompt,
                    '{"question": "...", "rationale": "...", "method": "...", '
                    '"data_sources": ["..."], "risks": ["..."], "supporting_paper_ids": ["..."]}',
                )
                fixed_dict = fixed_resp if isinstance(fixed_resp, dict) else {}
                if "ideas" in fixed_dict and isinstance(fixed_dict["ideas"], list) and fixed_dict["ideas"]:
                    fixed_dict = fixed_dict["ideas"][0]

                is_valid, filtered_ids = validate_idea_citations(fixed_dict, valid_ids)
                if is_valid:
                    idea = fixed_dict
                    idea["supporting_paper_ids"] = filtered_ids
                    break
            except Exception:
                pass

        if is_valid:
            final_ideas.append(idea)
        # Otherwise, discard the idea per SPEC 6.9

    # Save valid ideas into the database
    saved_records: list[Idea] = []
    for item in final_ideas:
        question = str(item.get("question") or "").strip()
        if not question:
            continue
        record = Idea(
            dataset_id=dataset_id,
            gap_id=gap_id,
            question=question,
            rationale=str(item.get("rationale") or "").strip(),
            method=str(item.get("method") or "").strip(),
            data_sources_json=json.dumps(item.get("data_sources") or []),
            risks_json=json.dumps(item.get("risks") or []),
            supporting_paper_ids_json=json.dumps(item.get("supporting_paper_ids") or []),
            created_at=_utcnow(),
        )
        db.add(record)
        saved_records.append(record)

    db.commit()
    for rec in saved_records:
        db.refresh(rec)

    return saved_records


def format_idea_with_papers(
    db: Session,
    idea: Idea,
) -> dict[str, Any]:
    """Format an Idea record, looking up real paper details from the database."""
    supporting_ids: list[str] = []
    try:
        supporting_ids = json.loads(idea.supporting_paper_ids_json or "[]")
    except json.JSONDecodeError:
        supporting_ids = []

    supporting_papers: list[dict[str, Any]] = []
    if supporting_ids:
        papers = db.query(Paper).filter(Paper.id.in_(supporting_ids)).all()
        paper_map = {str(p.id): p for p in papers}
        for pid in supporting_ids:
            p = paper_map.get(pid)
            if p:
                supporting_papers.append({
                    "id": str(p.id),
                    "title": p.title,
                    "year": p.year,
                    "venue": p.venue,
                    "cited_by_count": p.cited_by_count,
                    "doi": p.doi,
                    "url": p.url,
                })

    return {
        "id": idea.id,
        "dataset_id": idea.dataset_id,
        "gap_id": idea.gap_id,
        "question": idea.question,
        "rationale": idea.rationale,
        "method": idea.method,
        "data_sources": json.loads(idea.data_sources_json or "[]"),
        "risks": json.loads(idea.risks_json or "[]"),
        "supporting_paper_ids": supporting_ids,
        "supporting_papers": supporting_papers,
        "created_at": idea.created_at.isoformat() if idea.created_at else "",
    }
