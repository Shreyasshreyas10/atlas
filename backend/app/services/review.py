"""Literature review service per SPEC 6.11."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.models import Cluster, Dataset, DatasetPaper, Paper, Review
from app.services import embedding, llm


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def format_author_list(authors: list[str]) -> str:
    """Format author list in standard academic citation format."""
    if not authors:
        return "Unknown Authors"
    if len(authors) == 1:
        return authors[0]
    if len(authors) == 2:
        return f"{authors[0]} & {authors[1]}"
    if len(authors) == 3:
        return f"{authors[0]}, {authors[1]}, & {authors[2]}"
    return f"{authors[0]} et al."


def format_reference_string(paper: Paper, tag_number: int) -> str:
    """Build a code-formatted reference string strictly from database records."""
    authors = json.loads(paper.authors_json or "[]")
    authors_str = format_author_list(authors)
    year = str(paper.year) if paper.year is not None else "n.d."
    title = (paper.title or "Untitled").rstrip(".")

    venue_part = f". <i>{paper.venue}</i>" if paper.venue else ""

    link = ""
    if paper.doi:
        link = f" https://doi.org/{paper.doi}"
    elif paper.url:
        link = f" {paper.url}"

    return f"[P{tag_number}] {authors_str} ({year}). {title}{venue_part}.{link}".replace("..", ".")


def build_references_list(papers: list[Paper]) -> list[dict[str, Any]]:
    """Build structured references list from database paper rows."""
    refs: list[dict[str, Any]] = []
    for idx, paper in enumerate(papers, 1):
        tag = f"P{idx}"
        formatted = format_reference_string(paper, tag_number=idx)
        authors = json.loads(paper.authors_json or "[]")
        refs.append({
            "tag": tag,
            "paper_id": str(paper.id),
            "title": paper.title,
            "authors": authors,
            "year": paper.year,
            "venue": paper.venue,
            "doi": paper.doi,
            "url": paper.url,
            "cited_by_count": paper.cited_by_count,
            "formatted": formatted,
        })
    return refs


def select_review_papers(
    db: Session,
    dataset_id: int,
    cluster_ids: list[int] | None = None,
    focus: str | None = None,
    max_papers: int = 30,
) -> list[Paper]:
    """Select up to 30 most relevant papers based on scope, focus similarity, or citations."""
    query = (
        db.query(Paper, DatasetPaper)
        .join(DatasetPaper, DatasetPaper.paper_id == Paper.id)
        .filter(DatasetPaper.dataset_id == dataset_id)
    )

    if cluster_ids:
        query = query.filter(DatasetPaper.cluster_id.in_(cluster_ids))

    rows = query.all()
    if not rows:
        return []

    if len(rows) <= max_papers and not focus:
        # Sort by citations descending
        rows_sorted = sorted(rows, key=lambda r: int(r[0].cited_by_count or 0), reverse=True)
        return [r[0] for r in rows_sorted]

    # Load dataset embeddings if similarity ranking needed
    vectors = embedding.load_dataset_embeddings(dataset_id)

    # 1. Focus text similarity ranking
    clean_focus = (focus or "").strip()
    if clean_focus and vectors is not None:
        focus_vec = embedding.embed_texts([clean_focus])[0]
        scored: list[tuple[float, int, Paper]] = []
        for paper, link in rows:
            row_idx = link.row_index
            if row_idx is not None and row_idx < len(vectors):
                sim = float(np.dot(vectors[row_idx], focus_vec))
            else:
                sim = 0.0
            scored.append((sim, int(paper.cited_by_count or 0), paper))

        # Sort by similarity descending, then citations descending
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:max_papers]]

    # 2. Cluster centroid similarity ranking if specific clusters were chosen
    if cluster_ids and vectors is not None:
        clusters = (
            db.query(Cluster)
            .filter(Cluster.dataset_id == dataset_id, Cluster.id.in_(cluster_ids))
            .all()
        )
        centroids = []
        for c in clusters:
            try:
                cent = np.array(json.loads(c.centroid_json or "[]"), dtype=np.float32)
                if cent.size > 0:
                    centroids.append(cent)
            except Exception:
                pass

        if centroids:
            scored = []
            for paper, link in rows:
                row_idx = link.row_index
                if row_idx is not None and row_idx < len(vectors):
                    p_vec = vectors[row_idx]
                    sim = max(float(np.dot(p_vec, c_vec)) for c_vec in centroids)
                else:
                    sim = 0.0
                scored.append((sim, int(paper.cited_by_count or 0), paper))

            scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
            return [item[2] for item in scored[:max_papers]]

    # 3. Default: citation count descending
    rows_sorted = sorted(rows, key=lambda r: int(r[0].cited_by_count or 0), reverse=True)
    return [r[0] for r in rows_sorted[:max_papers]]


_TAG_RE = re.compile(r"\[P(\d+)\]")


def validate_and_clean_tags(text: str, valid_tag_numbers: set[int]) -> str:
    """Remove unknown inline [P#] tags that are not in the valid tag set."""
    def _replace_tag(match: re.Match[str]) -> str:
        num = int(match.group(1))
        if num in valid_tag_numbers:
            return match.group(0)
        return ""

    cleaned = _TAG_RE.sub(_replace_tag, text)
    # Clean up double spaces created by removed tags
    cleaned = re.sub(r" {2,}", " ", cleaned)
    return cleaned


def calculate_paragraph_citation_coverage(text: str, valid_tag_numbers: set[int]) -> float:
    """Calculate the fraction of body paragraphs containing at least one valid [P#] tag.

    Headings (#), dividers (---), and references sections are excluded.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    substantive_paras: list[str] = []

    for p in paragraphs:
        # Stop at references section
        if re.match(r"^#{1,4}\s+References", p, re.IGNORECASE):
            break
        # Ignore headings and dividers
        if p.startswith("#") or p.startswith("---") or p.startswith("***"):
            continue
        # Ignore very short single-line fragments
        if len(p) < 40 and not _TAG_RE.search(p):
            continue
        substantive_paras.append(p)

    if not substantive_paras:
        return 1.0

    covered = 0
    for p in substantive_paras:
        found_tags = {int(m) for m in _TAG_RE.findall(p)}
        if found_tags.intersection(valid_tag_numbers):
            covered += 1

    return covered / len(substantive_paras)


def generate_literature_review(
    db: Session,
    dataset_id: int,
    cluster_ids: list[int] | None = None,
    focus: str | None = None,
) -> Review:
    """Generate literature review with inline citations, validation, and code reference list."""
    dataset = db.get(Dataset, dataset_id)
    if not dataset:
        raise ValueError(f"Dataset #{dataset_id} not found")

    selected_papers = select_review_papers(
        db=db,
        dataset_id=dataset_id,
        cluster_ids=cluster_ids,
        focus=focus,
        max_papers=30,
    )
    if not selected_papers:
        raise ValueError("No papers available in the selected scope to write a review")

    references = build_references_list(selected_papers)
    valid_tag_numbers = set(range(1, len(selected_papers) + 1))
    valid_tags_str = ", ".join(f"[P{i}]" for i in sorted(valid_tag_numbers))

    # Paper context for LLM
    paper_context_lines = []
    for idx, paper in enumerate(selected_papers, 1):
        year = paper.year or "n.d."
        venue = f", {paper.venue}" if paper.venue else ""
        abstract_snippet = (paper.abstract or "")[:450]
        paper_context_lines.append(
            f"[P{idx}] \"{paper.title}\" ({year}{venue})\nAbstract: {abstract_snippet}..."
        )
    papers_context = "\n\n".join(paper_context_lines)

    scope_desc = "Whole dataset"
    if cluster_ids:
        clusters = db.query(Cluster).filter(Cluster.id.in_(cluster_ids)).all()
        cluster_names = [f"Cluster #{c.idx+1} ({c.label})" for c in clusters]
        scope_desc = f"Selected topics: {', '.join(cluster_names)}"

    focus_desc = f"Specific Focus: {focus.strip()}" if focus and focus.strip() else "Comprehensive synthesis across themes"

    system_prompt = (
        "You are an expert academic literature reviewer and principal investigator. "
        "Write a rigorous, publication-grade Literature Review in Markdown synthesizing the provided research papers. "
        "Every substantive claim and paragraph MUST cite supporting papers using inline tags strictly of the form [P1], [P2], etc. "
        "Use ONLY tags corresponding to the provided papers. "
        "DO NOT output a References section at the end; the reference list will be compiled automatically from the database."
    )

    user_prompt = (
        f"Topic Dataset: {dataset.name} (Query: \"{dataset.query}\")\n"
        f"Review Scope: {scope_desc}\n"
        f"{focus_desc}\n\n"
        f"Provided Papers ({len(selected_papers)} papers):\n"
        f"{papers_context}\n\n"
        f"Allowed Citation Tags:\n{valid_tags_str}\n\n"
        "Instructions:\n"
        "1. Write an in-depth literature review organized with standard sections:\n"
        "   - ## Introduction & Problem Landscape\n"
        "   - ## Core Methodologies & Theoretical Frameworks\n"
        "   - ## Comparative Synthesis & Emerging Insights\n"
        "   - ## Open Challenges & Future Directions\n"
        "2. Cite papers frequently with inline [P#] tags. Every paragraph must have citations.\n"
        "3. Output JSON with fields:\n"
        "   - title: A concise, academic review title\n"
        "   - markdown: The review markdown body (do NOT include a References header)"
    )

    schema_hint = '{"title": "string", "markdown": "string"}'

    # Attempt 1
    resp = llm.complete_json(system_prompt, user_prompt, schema_hint)
    review_title = "Literature Review"
    review_markdown = ""
    if isinstance(resp, dict):
        review_title = str(resp.get("title") or "Literature Review").strip()
        review_markdown = str(resp.get("markdown") or "").strip()

    # Validate tags
    cleaned_markdown = validate_and_clean_tags(review_markdown, valid_tag_numbers)
    coverage = calculate_paragraph_citation_coverage(cleaned_markdown, valid_tag_numbers)

    # Paragraph coverage rule: at least 80% of paragraphs must contain a valid tag, otherwise regenerate once
    if coverage < 0.80:
        retry_prompt = (
            f"{user_prompt}\n\n"
            f"CRITICAL REQUIREMENT: Your previous draft achieved only {coverage*100:.0f}% citation coverage. "
            "At least 80% of all body paragraphs MUST contain at least one valid [P#] tag from the allowed list: "
            f"{valid_tags_str}.\n"
            "Please rewrite the review ensuring thorough paragraph citation density."
        )
        try:
            retry_resp = llm.complete_json(system_prompt, retry_prompt, schema_hint)
            if isinstance(retry_resp, dict):
                review_title = str(retry_resp.get("title") or review_title).strip()
                retry_markdown = str(retry_resp.get("markdown") or "").strip()
                if retry_markdown:
                    cleaned_markdown = validate_and_clean_tags(retry_markdown, valid_tag_numbers)
        except Exception:
            pass

    # Append code-built Reference list
    references_md = "\n\n## References\n\n" + "\n\n".join(r["formatted"] for r in references)
    final_full_markdown = f"# {review_title}\n\n" + cleaned_markdown.rstrip() + references_md

    # Save to database
    review_record = Review(
        dataset_id=dataset_id,
        scope_json=json.dumps({"cluster_ids": cluster_ids or [], "focus": focus or ""}),
        markdown=final_full_markdown,
        references_json=json.dumps(references),
        created_at=_utcnow(),
    )
    db.add(review_record)
    db.commit()
    db.refresh(review_record)

    return review_record
