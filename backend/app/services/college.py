"""College research view service per SPEC 6.12."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
import httpx
from sqlalchemy.orm import Session
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from app.config import get_settings
from app.models import InstitutionReport
from app.services.openalex import (
    cache_key_for_request,
    get_cached_json,
    normalize_openalex_id,
    set_cached_json,
)
from app.services.college_affiliations import (
    build_affiliation_filter,
    fetch_group_by_data,
    fetch_preview_affiliation_strings,
    fetch_top_works,
)
from app.services.college_analytics import (
    compute_blind_spots,
    compute_college_extended_analytics,
    compute_growth,
)
from app.services.college_dept_roadmap import generate_all_department_roadmaps
from app.services.college_papers import fetch_all_college_papers, process_college_analytics

OPENALEX_INSTITUTIONS_URL = "https://api.openalex.org/institutions"
OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def normalize_institution_id(inst_id: str) -> str:
    """Normalize full URL or short ID to canonical OpenAlex ID like I3132975163."""
    return normalize_openalex_id(inst_id)


def _should_retry_http(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout)):
        return True
    return isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code in (429, 500, 502, 503, 504)


@retry(
    retry=retry_if_exception(_should_retry_http),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    stop=stop_after_attempt(5),
    reraise=True,
)
def _openalex_get(url: str, params: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    req_params = dict(params)
    if settings.openalex_api_key:
        req_params["api_key"] = settings.openalex_api_key
    if settings.openalex_mailto:
        req_params["mailto"] = settings.openalex_mailto

    with httpx.Client(timeout=30.0) as client:
        res = client.get(url, params=req_params)
        res.raise_for_status()
        return res.json()


def _fetch_cached_or_api(db: Session, url: str, params: dict[str, Any]) -> dict[str, Any]:
    key = cache_key_for_request(url, params)
    cached = get_cached_json(db, key)
    if cached is not None:
        return cached
    data = _openalex_get(url, params)
    set_cached_json(db, key, data)
    return data


def search_institutions(db: Session, query: str) -> list[dict[str, Any]]:
    """Search OpenAlex institutions endpoint and return candidates."""
    query = query.strip()
    if not query:
        return []

    data = _fetch_cached_or_api(db, OPENALEX_INSTITUTIONS_URL, {"search": query, "per-page": 25})
    results = []
    for item in data.get("results", []):
        short_id = normalize_institution_id(item.get("id") or "")
        results.append({
            "id": short_id,
            "display_name": item.get("display_name") or "Unknown Institution",
            "country_code": item.get("country_code"),
            "type": item.get("type"),
            "works_count": int(item.get("works_count") or 0),
            "cited_by_count": int(item.get("cited_by_count") or 0),
            "homepage_url": item.get("homepage_url"),
            "lineage": [normalize_institution_id(x) for x in item.get("lineage") or []],
        })
    return results


# Re-exported from college_analytics: compute_growth, compute_blind_spots


def generate_institution_report(
    db: Session,
    institution_ids: list[str] | None = None,
    affiliation_variants: list[str] | None = None,
    year_from: int = 2018,
    year_to: int = 2024,
    baseline_country: str = "IN",
    country_filter: str | None = "IN",
    force_refresh: bool = False,
) -> InstitutionReport:
    """Generate or retrieve cached institution research report per SPEC 6.12."""
    clean_ids = sorted({normalize_institution_id(i) for i in (institution_ids or []) if i.strip()})
    clean_vars = sorted({v.strip() for v in (affiliation_variants or []) if v.strip()})
    if not clean_ids and not clean_vars:
        raise ValueError("At least one institution ID or affiliation variant must be provided")

    if clean_ids and clean_vars:
        mode = "merged"
        mode_label = f"Merged ({len(clean_ids)} registered IDs + {len(clean_vars)} affiliation variants)"
    elif clean_ids:
        mode = "registered"
        mode_label = "Registered institution search"
    else:
        mode = "affiliation_text"
        mode_label = f"Affiliation text search ({', '.join(clean_vars)})"

    cache_ident = f"ids:{'|'.join(clean_ids)};affs:{'|'.join(clean_vars)}"
    params_dict = {
        "institution_ids": clean_ids,
        "affiliation_variants": clean_vars,
        "year_from": year_from,
        "year_to": year_to,
        "baseline_country": baseline_country.upper(),
        "country_filter": country_filter.upper() if country_filter else None,
    }
    params_json = json.dumps(params_dict, sort_keys=True)

    if not force_refresh:
        existing = (
            db.query(InstitutionReport)
            .filter(InstitutionReport.institution_id == cache_ident, InstitutionReport.params_json == params_json)
            .order_by(InstitutionReport.created_at.desc())
            .first()
        )
        if existing:
            return existing

    name_parts: list[str] = []
    for sid in clean_ids:
        try:
            inst_obj = _fetch_cached_or_api(db, f"{OPENALEX_INSTITUTIONS_URL}/{sid}", {})
            name_parts.append(inst_obj.get("display_name") or sid)
        except Exception:
            name_parts.append(sid)
    for v in clean_vars:
        name_parts.append(v)
    primary_name = " + ".join(name_parts) if name_parts else "College Report"

    inst_clause = f"institutions.id:{'|'.join(clean_ids)}" if clean_ids else None
    aff_clause = build_affiliation_filter(clean_vars, country_code=country_filter) if clean_vars else None
    yr_span = f"publication_year:{year_from}-{year_to}"

    # 1. Yearly counts
    yearly_counts, _ = fetch_group_by_data(_fetch_cached_or_api, db, mode, inst_clause, aff_clause, yr_span, "publication_year")
    works_per_year = [{"year": y, "count": int(yearly_counts.get(str(y), 0))} for y in range(year_from, year_to + 1)]
    total_works = sum(item["count"] for item in works_per_year)

    # 2. Subfields
    subfield_counts, subfield_names = fetch_group_by_data(_fetch_cached_or_api, db, mode, inst_clause, aff_clause, yr_span, "primary_topic.subfield.id")
    inst_subfields = [
        {"id": normalize_institution_id(sid), "display_name": subfield_names.get(sid) or "Unknown Subfield", "count": cnt, "share": round(cnt / total_works, 4) if total_works > 0 else 0.0}
        for sid, cnt in sorted(subfield_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # 3. Fields
    field_counts, field_names = fetch_group_by_data(_fetch_cached_or_api, db, mode, inst_clause, aff_clause, yr_span, "primary_topic.field.id")
    inst_fields = [
        {"id": normalize_institution_id(fid), "display_name": field_names.get(fid) or "Unknown Field", "count": cnt, "share": round(cnt / total_works, 4) if total_works > 0 else 0.0}
        for fid, cnt in sorted(field_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # 4. Growth: last 3y vs previous 3y
    rec_years = f"publication_year:{max(year_from, year_to - 2)}-{year_to}"
    prev_years = f"publication_year:{max(year_from, year_to - 5)}-{max(year_from, year_to - 3)}"
    rec_counts, rec_names = fetch_group_by_data(
        _fetch_cached_or_api, db, mode, inst_clause, aff_clause, rec_years, "primary_topic.subfield.id"
    )
    prev_counts, prev_names = fetch_group_by_data(
        _fetch_cached_or_api, db, mode, inst_clause, aff_clause, prev_years, "primary_topic.subfield.id"
    )
    all_sids = set(rec_counts.keys()).union(prev_counts.keys())
    growth = compute_growth(
        [{"id": sid, "display_name": rec_names.get(sid, "Unknown"), "count": rec_counts.get(sid, 0)} for sid in all_sids],
        [{"id": sid, "display_name": prev_names.get(sid, "Unknown"), "count": prev_counts.get(sid, 0)} for sid in all_sids],
    )

    # 5. Blind spots against baseline country
    c_data = _fetch_cached_or_api(
        db,
        OPENALEX_WORKS_URL,
        {"filter": f"institutions.country_code:{baseline_country.lower()},{yr_span}", "group_by": "primary_topic.subfield.id"},
    )
    c_subfields = [
        {"id": g.get("key", ""), "display_name": g.get("key_display_name", ""), "count": int(g.get("count", 0))}
        for g in c_data.get("group_by", [])
    ]
    blind_spots = compute_blind_spots(inst_subfields, c_subfields, total_works)

    # 6. Most cited works
    raw_top_works = fetch_top_works(
        _fetch_cached_or_api, db, mode, inst_clause, aff_clause, year_from, year_to, limit=10
    )
    most_cited_works = []
    total_citations = 0
    for w in raw_top_works:
        c_count = int(w.get("cited_by_count") or 0)
        total_citations += c_count
        authors = [a.get("author", {}).get("display_name", "") for a in w.get("authorships", []) if a.get("author", {}).get("display_name")]
        venue = (w.get("primary_location") or {}).get("source", {}).get("display_name")
        most_cited_works.append({
            "id": normalize_institution_id(w.get("id") or ""),
            "title": w.get("title") or "Untitled",
            "year": w.get("publication_year"),
            "cited_by_count": c_count,
            "doi": w.get("doi"),
            "venue": venue,
            "authors": authors[:5],
        })

    # 7. Common affiliation strings preview
    common_affiliations = fetch_preview_affiliation_strings(
        db,
        variants=clean_vars,
        institution_ids=clean_ids,
        country_code=country_filter,
        limit=20,
    )

    warning = (
        f"Data-Quality Warning: Fewer than 50 works were found ({total_works} works in range). "
        "College publications may be split across multiple OpenAlex records due to name variants. "
        "Try adding name variants or wildcards (e.g., 'KLE Tech*') or merge affiliated institution IDs."
    ) if total_works < 50 else None

    dept_note = (
        "OpenAlex does not index university department structures. ATLAS groups research by OpenAlex "
        "Field and Subfield as a standard academic department proxy."
    )
    coverage_note = (
        f"Mode: {mode_label}. Found {total_works:,} works indexed across {year_from}–{year_to}. "
        "Notice: Results only include papers OpenAlex has indexed."
    )

    # 8. Enrich with papers, departments, authors, and topics
    fetch_clause = aff_clause if aff_clause else inst_clause
    if inst_clause and aff_clause:
        fetch_clause = f"{inst_clause},{aff_clause}"
    full_filter = f"{fetch_clause},{yr_span}" if fetch_clause else yr_span
    inst_papers = fetch_all_college_papers(db, full_filter, max_papers=10000)
    depts, authors, topics = process_college_analytics(inst_papers)
    analytics_summary = compute_college_extended_analytics(inst_papers, [d.model_dump() for d in depts])
    department_roadmaps = generate_all_department_roadmaps(
        primary_name, [d.model_dump() for d in depts], [a.model_dump() for a in authors]
    )

    report_payload = {
        "institution_ids": clean_ids,
        "affiliation_variants": clean_vars,
        "name": primary_name,
        "coverage_mode": mode,
        "coverage_note": coverage_note,
        "year_from": year_from,
        "year_to": year_to,
        "baseline_country": baseline_country.upper(),
        "country_filter": country_filter.upper() if country_filter else None,
        "total_works": total_works,
        "total_citations": total_citations,
        "warning": warning,
        "department_proxy_note": dept_note,
        "works_per_year": works_per_year,
        "top_subfields": inst_subfields[:15],
        "top_fields": inst_fields[:10],
        "growth": growth[:15],
        "blind_spots": blind_spots,
        "most_cited_works": most_cited_works,
        "common_affiliation_strings": common_affiliations,
        "departments": [d.model_dump() for d in depts],
        "top_authors": [a.model_dump() for a in authors],
        "top_topics_summary": [t.model_dump() for t in topics],
        "analytics_summary": analytics_summary,
        "department_roadmaps": department_roadmaps,
        "full_filter": full_filter,
    }

    report_record = InstitutionReport(
        institution_id=cache_ident,
        name=primary_name,
        params_json=params_json,
        report_json=json.dumps(report_payload),
        created_at=datetime.now(timezone.utc),
    )
    db.add(report_record)
    db.commit()
    db.refresh(report_record)
    return report_record

