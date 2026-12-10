"""College extended analytics computation: h-index, venues, OA, collaboration, and department metrics."""

from __future__ import annotations

from typing import Any
from app.services.openalex import normalize_openalex_id


def normalize_institution_id(inst_id: str) -> str:
    """Normalize full URL or short ID to canonical OpenAlex ID like I3132975163."""
    return normalize_openalex_id(inst_id)


def compute_growth(
    subfields_recent: list[dict[str, Any]],
    subfields_prev: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compute subfield growth counts in recent 3 years vs previous 3 years."""
    recent_map = {normalize_institution_id(s["id"]): s for s in subfields_recent}
    prev_map = {normalize_institution_id(s["id"]): s for s in subfields_prev}
    all_ids = set(recent_map.keys()).union(prev_map.keys())
    growth_list = []

    for sid in all_ids:
        r_item, p_item = recent_map.get(sid), prev_map.get(sid)
        name = (r_item or p_item or {}).get("display_name", "Unknown")
        r_count = int((r_item or {}).get("count", 0))
        p_count = int((p_item or {}).get("count", 0))
        diff = r_count - p_count

        pct: float | None = None
        if p_count > 0:
            pct = round((diff / p_count) * 100.0, 1)
        elif r_count > 0:
            pct = 100.0

        growth_list.append({
            "id": sid,
            "display_name": name,
            "recent_count": r_count,
            "prev_count": p_count,
            "growth_abs": diff,
            "growth_pct": pct,
        })

    growth_list.sort(key=lambda x: (x["growth_abs"], x["recent_count"]), reverse=True)
    return growth_list


def compute_blind_spots(
    institution_subfields: list[dict[str, Any]],
    country_subfields: list[dict[str, Any]],
    institution_total_works: int,
) -> list[dict[str, Any]]:
    """Compute blind spots per SPEC 6.12 (top 30 country subfields, 0 papers or <10% expected share)."""
    total_country = sum(int(c.get("count", 0)) for c in country_subfields)
    inst_counts = {normalize_institution_id(s["id"]): int(s.get("count", 0)) for s in institution_subfields}
    top_30_country = sorted(country_subfields, key=lambda x: int(x.get("count", 0)), reverse=True)[:30]

    blind_spots = []
    for item in top_30_country:
        sid = normalize_institution_id(item["id"])
        name = item.get("display_name", "Unknown")
        c_count = int(item.get("count", 0))

        c_share = (c_count / total_country) if total_country > 0 else 0.0
        expected = c_share * institution_total_works
        actual = inst_counts.get(sid, 0)
        ratio = (actual / expected) if expected > 0 else (1.0 if actual > 0 else 0.0)

        is_blind_spot = (actual == 0) or (actual < 0.10 * expected)
        if actual == 0:
            reason = "Zero publications (0% of expected)"
        elif is_blind_spot:
            reason = f"Under 10% threshold ({ratio * 100:.1f}% of expected share)"
        else:
            reason = f"Active ({ratio * 100:.1f}% of expected share)"

        blind_spots.append({
            "id": sid,
            "display_name": name,
            "country_count": c_count,
            "country_share": round(c_share, 4),
            "expected_count": round(expected, 1),
            "actual_count": actual,
            "achieved_ratio": round(ratio, 3),
            "is_blind_spot": is_blind_spot,
            "reason": reason,
        })

    blind_spots.sort(key=lambda x: (1 if x["is_blind_spot"] else 0, x["expected_count"] - x["actual_count"]), reverse=True)
    return blind_spots


def calculate_h_index(citations: list[int]) -> int:
    """Calculate h-index from a list of citation counts."""
    if not citations:
        return 0
    sorted_cits = sorted(citations, reverse=True)
    h = 0
    for idx, c in enumerate(sorted_cits, start=1):
        if c >= idx:
            h = idx
        else:
            break
    return h


def compute_college_extended_analytics(
    papers: list[dict[str, Any]],
    departments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute comprehensive analytics for a college's publications."""
    if not papers:
        return {
            "h_index": 0,
            "avg_citations": 0.0,
            "total_authors": 0,
            "total_departments": 0,
            "open_access_count": 0,
            "open_access_pct": 0.0,
            "top_venues": [],
            "interdisciplinary_count": 0,
            "interdisciplinary_pct": 0.0,
            "avg_authors_per_paper": 0.0,
            "single_author_count": 0,
            "multi_author_count": 0,
            "yearly_citations": [],
            "department_metrics": [],
        }

    total_works = len(papers)
    all_citations = [int(p.get("citations", 0) or 0) for p in papers]
    total_citations = sum(all_citations)
    h_index = calculate_h_index(all_citations)
    avg_citations = round(total_citations / total_works, 2) if total_works > 0 else 0.0

    all_authors: set[str] = set()
    all_depts: set[str] = set()
    open_access_count = 0
    venue_map: dict[str, dict[str, int]] = {}
    interdisciplinary_count = 0
    total_author_slots = 0
    single_author_count = 0
    multi_author_count = 0
    yearly_map: dict[int, dict[str, int]] = {}

    for p in papers:
        cits = int(p.get("citations", 0) or 0)
        p_authors = p.get("authors", [])
        p_depts = p.get("departments", [])
        y = p.get("year")
        venue = p.get("venue")
        doi = p.get("doi")
        is_oa = bool(p.get("is_oa") or doi)

        if is_oa:
            open_access_count += 1

        for a in p_authors:
            all_authors.add(a)
        for d in p_depts:
            all_depts.add(d)

        num_authors = len(p_authors)
        total_author_slots += num_authors
        if num_authors == 1:
            single_author_count += 1
        elif num_authors > 1:
            multi_author_count += 1

        if len(p_depts) >= 2:
            interdisciplinary_count += 1

        if venue:
            if venue not in venue_map:
                venue_map[venue] = {"count": 0, "citations": 0}
            venue_map[venue]["count"] += 1
            venue_map[venue]["citations"] += cits

        if y is not None:
            if y not in yearly_map:
                yearly_map[y] = {"works": 0, "citations": 0}
            yearly_map[y]["works"] += 1
            yearly_map[y]["citations"] += cits

    oa_pct = round((open_access_count / total_works) * 100.0, 1) if total_works > 0 else 0.0
    inter_pct = round((interdisciplinary_count / total_works) * 100.0, 1) if total_works > 0 else 0.0
    avg_authors = round(total_author_slots / total_works, 2) if total_works > 0 else 0.0

    # Top venues
    top_venues = []
    for vname, vdata in sorted(venue_map.items(), key=lambda x: (x[1]["count"], x[1]["citations"]), reverse=True)[:10]:
        top_venues.append({
            "name": vname,
            "count": vdata["count"],
            "citations": vdata["citations"],
        })

    # Yearly citations trend
    yearly_citations = []
    for y in sorted(yearly_map.keys()):
        w_cnt = yearly_map[y]["works"]
        c_cnt = yearly_map[y]["citations"]
        yearly_citations.append({
            "year": y,
            "works": w_cnt,
            "citations": c_cnt,
            "avg_citations": round(c_cnt / w_cnt, 2) if w_cnt > 0 else 0.0,
        })

    # Department performance metrics
    dept_metrics = []
    if departments:
        for d in departments:
            d_name = d.get("name", "") if isinstance(d, dict) else getattr(d, "name", "")
            d_works = d.get("works_count", 0) if isinstance(d, dict) else getattr(d, "works_count", 0)
            d_cits = d.get("citations_count", 0) if isinstance(d, dict) else getattr(d, "citations_count", 0)
            d_authors = d.get("authors_count", 0) if isinstance(d, dict) else getattr(d, "authors_count", 0)
            avg_c = round(d_cits / d_works, 2) if d_works > 0 else 0.0
            dept_metrics.append({
                "department": d_name,
                "works": d_works,
                "citations": d_cits,
                "avg_citations": avg_c,
                "authors_count": d_authors,
            })
        dept_metrics.sort(key=lambda x: x["works"], reverse=True)

    return {
        "h_index": h_index,
        "avg_citations": avg_citations,
        "total_authors": len(all_authors),
        "total_departments": len(all_depts),
        "open_access_count": open_access_count,
        "open_access_pct": oa_pct,
        "top_venues": top_venues,
        "interdisciplinary_count": interdisciplinary_count,
        "interdisciplinary_pct": inter_pct,
        "avg_authors_per_paper": avg_authors,
        "single_author_count": single_author_count,
        "multi_author_count": multi_author_count,
        "yearly_citations": yearly_citations,
        "department_metrics": dept_metrics,
    }
