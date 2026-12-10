"""Research idea overlap checking against dataset embeddings and OpenAlex per SPEC 6.10."""

from __future__ import annotations

from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Dataset, DatasetPaper, Paper
from app.services import embedding, llm, openalex


def classify_overlap_level(similarity: float) -> str:
    """Classify cosine similarity into high, medium, or low level."""
    settings = get_settings()
    if similarity >= settings.overlap_high:
        return "high"
    if similarity >= settings.overlap_medium:
        return "medium"
    return "low"


def search_live_openalex(
    db: Session,
    query_text: str,
    max_results: int = 10,
) -> list[dict[str, Any]]:
    """Perform a one-off live OpenAlex search with the idea text, returning top papers."""
    try:
        # Use first 200 chars as query for cleaner search
        search_query = query_text.strip()[:200]
        page = openalex.fetch_works_page(
            db,
            query=search_query,
            year_from=1900,
            year_to=2100,
            per_page=max_results,
        )
        works = page.get("results") or []
        parsed = [openalex.parse_work(w) for w in works[:max_results]]
        results: list[dict[str, Any]] = []
        for p in parsed:
            results.append({
                "id": str(p["id"]),
                "title": p.get("title") or "Untitled",
                "year": p.get("year"),
                "venue": p.get("venue"),
                "cited_by_count": p.get("cited_by_count", 0),
                "doi": p.get("doi"),
                "url": p.get("url"),
                "similarity": 0.0,
                "level": "low",
                "live": True,
            })
        return results
    except Exception:
        return []


def generate_grounded_explanation(
    idea_text: str,
    top_papers: list[dict[str, Any]],
) -> dict[str, Any] | None:
    """Generate a short grounded explanation {what_is_already_done, what_may_be_new} citing only returned IDs."""
    settings = get_settings()
    if settings.llm_provider == "none" or not settings.llm_provider:
        return None

    if not top_papers:
        return {
            "what_is_already_done": "No directly overlapping papers found in this dataset.",
            "what_may_be_new": "The proposed idea appears conceptually distinct from the retrieved topics.",
            "cited_paper_ids": [],
        }

    valid_ids = {p["id"] for p in top_papers}
    valid_ids_str = ", ".join(sorted(valid_ids))

    paper_lines = []
    for p in top_papers[:8]:
        paper_lines.append(
            f"- [{p['id']}] \"{p.get('title')}\" ({p.get('year') or 'n.d.'}, sim: {p.get('similarity', 0):.2f})"
        )
    papers_text = "\n".join(paper_lines)

    system_prompt = (
        "You are an expert research reviewer assessing literature overlap and novelty. "
        "Analyze the user's research idea against the provided top papers. "
        "Explain what is already addressed by existing work, and what aspects of the idea may be novel. "
        "You may cite ONLY paper IDs from the allowed list, e.g. [W123]."
    )

    user_prompt = (
        f"Proposed Research Idea:\n{idea_text}\n\n"
        f"Most Overlapping Existing Papers:\n{papers_text}\n\n"
        f"Allowed Paper IDs: {valid_ids_str}\n\n"
        "Provide a grounded explanation formatted as JSON with:\n"
        "- what_is_already_done: (1-2 sentences summarizing existing contributions)\n"
        "- what_may_be_new: (1-2 sentences summarizing potential novelty or gap addressed)\n"
        "- cited_paper_ids: (list of paper IDs strictly from Allowed Paper IDs cited in your explanation)"
    )

    schema_hint = (
        '{"what_is_already_done": "...", "what_may_be_new": "...", "cited_paper_ids": ["..."]}'
    )

    try:
        resp = llm.complete_json(system_prompt, user_prompt, schema_hint)
        if isinstance(resp, dict):
            raw_cites = resp.get("cited_paper_ids") or []
            if isinstance(raw_cites, str):
                raw_cites = [raw_cites]
            filtered_cites = [str(cid).strip() for cid in raw_cites if str(cid).strip() in valid_ids]
            return {
                "what_is_already_done": str(resp.get("what_is_already_done") or "").strip(),
                "what_may_be_new": str(resp.get("what_may_be_new") or "").strip(),
                "cited_paper_ids": filtered_cites,
            }
    except Exception:
        pass

    return None


def check_overlap(
    db: Session,
    dataset_id: int,
    text: str,
    live: bool = False,
) -> dict[str, Any]:
    """Check idea overlap against dataset embeddings and optionally OpenAlex live."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset #{dataset_id} not found")

    vectors = embedding.load_dataset_embeddings(dataset_id)
    if vectors is None or len(vectors) == 0:
        raise ValueError("Dataset embeddings not found. Please wait for pipeline embedding stage to finish.")

    # 1. Embed idea text
    clean_text = text.strip()
    if not clean_text:
        raise ValueError("Input text cannot be empty")

    idea_vec = embedding.embed_texts([clean_text])[0]  # shape (384,), normalized

    # 2. Compute cosine similarity against all dataset embeddings
    # Dot product of unit-normalized vectors equals cosine similarity
    sims = np.dot(vectors, idea_vec)

    # 3. Top 10 indices
    top_indices = np.argsort(sims)[::-1][:10]

    # Map row_index to Paper via DatasetPaper
    links = (
        db.query(DatasetPaper.row_index, Paper)
        .join(Paper, Paper.id == DatasetPaper.paper_id)
        .filter(
            DatasetPaper.dataset_id == dataset_id,
            DatasetPaper.row_index.in_([int(idx) for idx in top_indices]),
        )
        .all()
    )

    row_to_paper: dict[int, Paper] = {row_idx: p for row_idx, p in links}

    top_papers: list[dict[str, Any]] = []
    for idx in top_indices:
        idx_int = int(idx)
        paper = row_to_paper.get(idx_int)
        if not paper:
            continue
        sim_val = float(round(float(sims[idx_int]), 4))
        lvl = classify_overlap_level(sim_val)
        top_papers.append({
            "id": str(paper.id),
            "title": paper.title,
            "year": paper.year,
            "venue": paper.venue,
            "cited_by_count": paper.cited_by_count,
            "doi": paper.doi,
            "url": paper.url,
            "similarity": sim_val,
            "level": lvl,
            "live": False,
        })

    max_sim = float(round(float(sims[top_indices[0]]), 4)) if len(top_indices) > 0 else 0.0
    overall_level = classify_overlap_level(max_sim)

    # 4. Optional Live search from OpenAlex
    live_papers: list[dict[str, Any]] = []
    if live:
        live_papers = search_live_openalex(db, clean_text, max_results=10)
        # Compute embeddings for live papers if any
        if live_papers:
            live_texts = [f"{p['title']}" for p in live_papers]
            try:
                live_vecs = embedding.embed_texts(live_texts)
                live_sims = np.dot(live_vecs, idea_vec)
                for i, lp in enumerate(live_papers):
                    lp_sim = float(round(float(live_sims[i]), 4))
                    lp["similarity"] = lp_sim
                    lp["level"] = classify_overlap_level(lp_sim)
                live_papers.sort(key=lambda p: float(p["similarity"]), reverse=True)
            except Exception:
                pass

    # 5. Grounded explanation if LLM configured
    explanation = generate_grounded_explanation(clean_text, top_papers)

    return {
        "dataset_id": dataset_id,
        "input_text": clean_text,
        "max_similarity": max_sim,
        "level": overall_level,
        "note": "indicative, thresholds are heuristics",
        "papers": top_papers,
        "live_papers": live_papers,
        "explanation": explanation,
    }
