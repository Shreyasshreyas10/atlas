"""Affiliation text query helper, deduplication, and preview for College View per SPEC 6.12."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.services.openalex import (
    cache_key_for_request,
    get_cached_json,
    normalize_openalex_id,
    set_cached_json,
)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def build_affiliation_filter(
    variants: list[str],
    country_code: str | None = None,
) -> str:
    """Build OpenAlex filter for raw affiliation text matching with exact/wildcard support."""
    clean_variants = [v.strip() for v in variants if v.strip()]
    if not clean_variants:
        raise ValueError("At least one affiliation text variant must be provided")

    # Strip any illegal leading asterisks to prevent OpenAlex 400 Bad Request error
    clean_variants = [v.lstrip("*").strip() for v in clean_variants if v.lstrip("*").strip()]
    if not clean_variants:
        raise ValueError("At least one valid affiliation text variant must be provided")

    # If any variant has wildcards (*), use raw_affiliation_strings.search.exact
    # Otherwise raw_affiliation_strings.search (or .exact for consistency)
    has_wildcard = any("*" in v for v in clean_variants)
    filter_prefix = "raw_affiliation_strings.search.exact" if has_wildcard else "raw_affiliation_strings.search"

    variants_pipe = "|".join(clean_variants)
    clause = f"{filter_prefix}:{variants_pipe}"

    if country_code and country_code.strip() and country_code.strip().upper() != "ALL":
        clause = f"{clause},institutions.country_code:{country_code.strip().lower()}"

    return clause


def deduplicate_works(works: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate a list of works by canonical OpenAlex work ID, preserving order."""
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for w in works:
        raw_id = w.get("id") or ""
        norm_id = normalize_openalex_id(raw_id)
        if norm_id and norm_id not in seen:
            seen.add(norm_id)
            deduped.append(w)
    return deduped


def merge_group_counts(
    counts_a: dict[str, int],
    counts_b: dict[str, int],
    counts_intersect: dict[str, int],
) -> dict[str, int]:
    """Merge two group_by count distributions via inclusion-exclusion: |A u B| = |A| + |B| - |A n B|."""
    all_keys = set(counts_a.keys()).union(counts_b.keys())
    merged: dict[str, int] = {}
    for k in all_keys:
        val_a = counts_a.get(k, 0)
        val_b = counts_b.get(k, 0)
        val_int = counts_intersect.get(k, 0)
        merged[k] = max(0, val_a + val_b - val_int)
    return merged


def fetch_preview_affiliation_strings(
    db: Session,
    variants: list[str] | None = None,
    institution_ids: list[str] | None = None,
    country_code: str | None = "IN",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Fetch the top raw affiliation strings from OpenAlex works endpoint using group_by."""
    from app.services.college import _fetch_cached_or_api

    filter_clauses: list[str] = []
    clean_insts = [i.strip() for i in (institution_ids or []) if i.strip()]
    clean_vars = [v.strip() for v in (variants or []) if v.strip()]

    if clean_insts:
        filter_clauses.append(f"institutions.id:{'|'.join(clean_insts)}")

    if clean_vars:
        filter_clauses.append(build_affiliation_filter(clean_vars, country_code=country_code))

    if not filter_clauses:
        return []

    # If both are present, fetch affiliation strings matching the affiliation filter (or inst filter)
    # Using the primary filter
    primary_filter = filter_clauses[0]
    data = _fetch_cached_or_api(
        db,
        OPENALEX_WORKS_URL,
        {"filter": primary_filter, "group_by": "raw_affiliation_strings"},
    )

    results: list[dict[str, Any]] = []
    for g in data.get("group_by", [])[:limit]:
        results.append({
            "affiliation": g.get("key_display_name") or g.get("key") or "Unknown",
            "count": int(g.get("count") or 0),
        })

    return results


def fetch_group_by_data(
    fetch_fn: Any,
    db: Session,
    mode: str,
    inst_clause: str | None,
    aff_clause: str | None,
    extra_filter: str,
    group_by: str,
) -> tuple[dict[str, int], dict[str, str]]:
    """Fetch group counts and display names across registered, affiliation, or merged modes."""
    def extract_info(data: dict[str, Any]) -> tuple[dict[str, int], dict[str, str]]:
        counts: dict[str, int] = {}
        names: dict[str, str] = {}
        for g in data.get("group_by", []):
            k = str(g.get("key") or "")
            if k:
                counts[k] = int(g.get("count") or 0)
                names[k] = g.get("key_display_name") or k
        return counts, names

    if mode == "registered":
        f = f"{inst_clause},{extra_filter}" if extra_filter else str(inst_clause)
        res = fetch_fn(db, OPENALEX_WORKS_URL, {"filter": f, "group_by": group_by})
        return extract_info(res)
    if mode == "affiliation_text":
        f = f"{aff_clause},{extra_filter}" if extra_filter else str(aff_clause)
        res = fetch_fn(db, OPENALEX_WORKS_URL, {"filter": f, "group_by": group_by})
        return extract_info(res)

    # Merged mode
    f_a = f"{inst_clause},{extra_filter}" if extra_filter else str(inst_clause)
    f_b = f"{aff_clause},{extra_filter}" if extra_filter else str(aff_clause)
    f_int = f"{inst_clause},{aff_clause},{extra_filter}" if extra_filter else f"{inst_clause},{aff_clause}"

    data_a = fetch_fn(db, OPENALEX_WORKS_URL, {"filter": f_a, "group_by": group_by})
    data_b = fetch_fn(db, OPENALEX_WORKS_URL, {"filter": f_b, "group_by": group_by})
    data_int = fetch_fn(db, OPENALEX_WORKS_URL, {"filter": f_int, "group_by": group_by})

    counts_a, names_a = extract_info(data_a)
    counts_b, names_b = extract_info(data_b)
    counts_int, _ = extract_info(data_int)

    merged_counts = merge_group_counts(counts_a, counts_b, counts_int)
    merged_names = {**names_a, **names_b}
    return merged_counts, merged_names


def fetch_top_works(
    fetch_fn: Any,
    db: Session,
    mode: str,
    inst_clause: str | None,
    aff_clause: str | None,
    year_from: int,
    year_to: int,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Fetch and deduplicate most cited works across registered, affiliation, or merged modes."""
    params_base = {
        "sort": "cited_by_count:desc",
        "per-page": limit,
        "select": "id,title,publication_year,cited_by_count,doi,primary_location,authorships",
    }
    yr_filter = f"publication_year:{year_from}-{year_to}"
    if mode == "registered":
        data = fetch_fn(db, OPENALEX_WORKS_URL, {**params_base, "filter": f"{inst_clause},{yr_filter}"})
        return data.get("results", [])
    if mode == "affiliation_text":
        data = fetch_fn(db, OPENALEX_WORKS_URL, {**params_base, "filter": f"{aff_clause},{yr_filter}"})
        return data.get("results", [])

    # Merged mode
    data_a = fetch_fn(db, OPENALEX_WORKS_URL, {**params_base, "filter": f"{inst_clause},{yr_filter}"})
    data_b = fetch_fn(db, OPENALEX_WORKS_URL, {**params_base, "filter": f"{aff_clause},{yr_filter}"})
    combined = data_a.get("results", []) + data_b.get("results", [])
    deduped = deduplicate_works(combined)
    deduped.sort(key=lambda w: int(w.get("cited_by_count") or 0), reverse=True)
    return deduped[:limit]

