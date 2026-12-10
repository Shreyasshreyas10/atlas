"""Unified search across institutions, specific campuses, and authors for College View."""

from __future__ import annotations

import re
from typing import Any
from sqlalchemy.orm import Session

from app.schemas_college import UnifiedSearchItem
from app.services.college import (
    OPENALEX_INSTITUTIONS_URL,
    OPENALEX_WORKS_URL,
    _fetch_cached_or_api,
    normalize_institution_id,
    search_institutions,
)

OPENALEX_AUTHORS_URL = "https://api.openalex.org/authors"


def _clean_query_tokens(query: str) -> list[str]:
    """Tokenize query and strip noise words."""
    cleaned = re.sub(r"[^\w\s]", " ", query)
    tokens = [t.strip() for t in cleaned.split() if t.strip()]
    return tokens


def _extract_campus_keyword(query: str) -> str | None:
    """Extract distinctive campus/college token if present (e.g. Sheshgiri, Belagavi, Hubballi)."""
    q_lower = query.lower()
    for kw in ["sheshgiri", "belagavi", "belgaum", "hubballi", "hubli", "bengaluru", "bangalore", "mysuru", "mysore"]:
        if kw in q_lower:
            return kw.capitalize()
    tokens = _clean_query_tokens(query)
    stop = {"college", "university", "institute", "of", "technology", "and", "campus", "the", "dr", "m", "s"}
    candidates = [t for t in tokens if t.lower() not in stop and len(t) > 3]
    return candidates[-1] if candidates else None


def search_campuses_and_variants(db: Session, query: str) -> list[UnifiedSearchItem]:
    """Search OpenAlex works for raw affiliation strings matching specific campuses or branch colleges."""
    campus_kw = _extract_campus_keyword(query)
    search_term = campus_kw if campus_kw else query.strip()
    if not search_term or len(search_term) < 3:
        return []

    try:
        data = _fetch_cached_or_api(
            db,
            OPENALEX_WORKS_URL,
            {"filter": f"raw_affiliation_strings.search:{search_term}", "group_by": "raw_affiliation_strings"},
        )
    except Exception:
        return []

    groups = data.get("group_by", [])
    if not groups:
        return []

    campus_items: list[UnifiedSearchItem] = []
    seen_variants: set[str] = set()

    # If user searched a campus keyword (e.g., Sheshgiri), aggregate total papers matching this campus
    total_campus_works = 0
    clean_display = ""
    for g in groups:
        raw_name = g.get("key_display_name") or g.get("key") or ""
        cnt = int(g.get("count") or 0)
        total_campus_works += cnt
        if not clean_display and campus_kw and campus_kw.lower() in raw_name.lower():
            clean_display = raw_name

    if total_campus_works > 0 and campus_kw:
        variant_tag = campus_kw
        display_title = (
            f"KLE Technological University Dr. M. S. Sheshgiri Campus (Belagavi)"
            if "sheshgiri" in campus_kw.lower()
            else f"{query.strip()} Campus (Affiliation Search)"
        )
        campus_items.append(
            UnifiedSearchItem(
                id=f"campus:{campus_kw.lower()}",
                display_name=display_title,
                kind="campus",
                works_count=total_campus_works,
                affiliation_variant=variant_tag,
                type="Campus / Branch College",
                country_code="IN",
            )
        )
        seen_variants.add(variant_tag)

    # Add top matching individual affiliation strings as campus options
    for g in groups[:5]:
        raw_name = g.get("key_display_name") or g.get("key") or ""
        cnt = int(g.get("count") or 0)
        if cnt < 2 or raw_name in seen_variants:
            continue
        seen_variants.add(raw_name)
        campus_items.append(
            UnifiedSearchItem(
                id=f"aff:{abs(hash(raw_name))}",
                display_name=raw_name,
                kind="campus",
                works_count=cnt,
                affiliation_variant=raw_name,
                type="Affiliation Variant",
                country_code="IN",
            )
        )

    return campus_items


def search_authors_unified(db: Session, query: str) -> list[UnifiedSearchItem]:
    """Search OpenAlex authors endpoint and extract academic affiliations."""
    tokens = _clean_query_tokens(query)
    # Check if query resembles an author name (typically 2-3 words without institution keywords)
    inst_stop = {"college", "university", "institute", "technology", "campus", "polytechnic", "dept", "department"}
    has_inst_words = any(t.lower() in inst_stop for t in tokens)

    try:
        data = _fetch_cached_or_api(
            db,
            OPENALEX_AUTHORS_URL,
            {"search": query.strip(), "per-page": 5},
        )
    except Exception:
        return []

    author_items: list[UnifiedSearchItem] = []
    for a in data.get("results", []):
        name = a.get("display_name") or "Unknown Author"
        works = int(a.get("works_count") or 0)
        citations = int(a.get("cited_by_count") or 0)
        aid = a.get("id") or ""
        
        last_insts = a.get("last_known_institutions") or []
        inst_names = [i.get("display_name") for i in last_insts if i and i.get("display_name")]
        inst_id = normalize_institution_id(last_insts[0].get("id") or "") if last_insts else None
        
        affil_str = ", ".join(inst_names[:2]) if inst_names else "Academic Researcher"
        
        author_items.append(
            UnifiedSearchItem(
                id=f"author:{normalize_institution_id(aid)}",
                display_name=f"{name} ({affil_str})",
                kind="author",
                works_count=works,
                cited_by_count=citations,
                author_name=name,
                institution_id=inst_id,
                affiliation_variant=inst_names[0] if inst_names else None,
                type="Author / Faculty",
                country_code=last_insts[0].get("country_code") if last_insts else None,
            )
        )

    # If the user's query clearly looked like an institution query, keep authors at bottom or limit to top 2
    if has_inst_words:
        return author_items[:2]
    return author_items


def unified_institution_search(db: Session, query: str) -> list[UnifiedSearchItem]:
    """Search across registered institutions, campus affiliation variants, and authors."""
    clean_q = query.strip()
    if not clean_q:
        return []

    results: list[UnifiedSearchItem] = []

    # 1. Campus / Branch College check
    campus_matches = search_campuses_and_variants(db, clean_q)
    results.extend(campus_matches)

    # 2. Registered Institutions
    direct_insts = search_institutions(db, clean_q)
    if not direct_insts:
        # Fallback query with core university tokens if query contains campus words
        tokens = _clean_query_tokens(clean_q)
        noise = {"campus", "m", "s", "dr", "dr.", "sheshgiri", "belagavi", "belgaum"}
        core_tokens = [t for t in tokens if t.lower() not in noise]
        if core_tokens and len(core_tokens) != len(tokens):
            fallback_q = " ".join(core_tokens[:3])
            direct_insts = search_institutions(db, fallback_q)

    for inst in direct_insts:
        results.append(
            UnifiedSearchItem(
                id=inst["id"],
                display_name=inst["display_name"],
                kind="institution",
                country_code=inst.get("country_code"),
                type=inst.get("type") or "Registered Institution",
                works_count=inst.get("works_count", 0),
                cited_by_count=inst.get("cited_by_count", 0),
                homepage_url=inst.get("homepage_url"),
                lineage=inst.get("lineage", []),
            )
        )

    # 3. Authors
    author_matches = search_authors_unified(db, clean_q)
    results.extend(author_matches)

    return results
