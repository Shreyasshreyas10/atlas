"""Abstract reconstruction, filtering, and deduplication."""

from __future__ import annotations

import re
from typing import Any

from app.config import get_settings

_TITLE_NORM_RE = re.compile(r"[^a-z0-9]+")


def reconstruct_abstract(inverted_index: dict[str, list[int]] | None) -> str:
    """Rebuild abstract text from OpenAlex abstract_inverted_index."""
    if not inverted_index:
        return ""
    pairs: list[tuple[int, str]] = []
    for word, positions in inverted_index.items():
        for pos in positions:
            pairs.append((pos, word))
    if not pairs:
        return ""
    pairs.sort(key=lambda item: item[0])
    return " ".join(word for _, word in pairs)


def normalize_title(title: str) -> str:
    return _TITLE_NORM_RE.sub("", title.lower())


def normalize_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    value = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
            break
    value = value.strip()
    return value or None


def clean_papers(
    papers: list[dict[str, Any]],
    *,
    min_abstract_chars: int | None = None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Drop short/missing abstracts and dedupe by DOI then title.

    Prefers OpenAlex records over arXiv when duplicates collide.
    """
    settings = get_settings()
    min_chars = (
        min_abstract_chars
        if min_abstract_chars is not None
        else settings.min_abstract_chars
    )

    fetched = len(papers)
    with_abstract: list[dict[str, Any]] = []
    dropped_no_abstract = 0

    for paper in papers:
        title = (paper.get("title") or "").strip()
        abstract = (paper.get("abstract") or "").strip()
        if not title or len(abstract) < min_chars:
            dropped_no_abstract += 1
            continue
        cleaned = dict(paper)
        cleaned["title"] = title
        cleaned["abstract"] = abstract
        cleaned["doi_norm"] = normalize_doi(paper.get("doi"))
        cleaned["title_norm"] = normalize_title(title)
        with_abstract.append(cleaned)

    def prefer(existing: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
        if existing.get("source") == "openalex" and new.get("source") != "openalex":
            return existing
        if new.get("source") == "openalex" and existing.get("source") != "openalex":
            return new
        return existing

    by_doi: dict[str, dict[str, Any]] = {}
    no_doi: list[dict[str, Any]] = []
    for paper in with_abstract:
        doi_norm = paper.get("doi_norm")
        if doi_norm:
            if doi_norm in by_doi:
                by_doi[doi_norm] = prefer(by_doi[doi_norm], paper)
            else:
                by_doi[doi_norm] = paper
        else:
            no_doi.append(paper)

    after_doi = list(by_doi.values()) + no_doi

    by_title: dict[str, dict[str, Any]] = {}
    for paper in after_doi:
        key = paper["title_norm"]
        if key in by_title:
            by_title[key] = prefer(by_title[key], paper)
        else:
            by_title[key] = paper

    kept_papers = list(by_title.values())
    for paper in kept_papers:
        paper.pop("doi_norm", None)
        paper.pop("title_norm", None)

    dropped_duplicates = len(with_abstract) - len(kept_papers)
    stats = {
        "fetched": fetched,
        "kept": len(kept_papers),
        "dropped_no_abstract": dropped_no_abstract,
        "dropped_duplicates": dropped_duplicates,
    }
    return kept_papers, stats
