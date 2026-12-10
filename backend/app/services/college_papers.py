"""College papers fetching, department extraction, topics aggregation, and filtering."""

from __future__ import annotations

import json
import re
from typing import Any
from sqlalchemy.orm import Session

from app.schemas_college import (
    CollegeAuthorItem,
    CollegeDepartmentItem,
    CollegePaperItem,
    CollegePapersResponse,
    CollegeTopicItem,
)
from app.services.cleaning import reconstruct_abstract
from app.services.college_analytics import calculate_h_index
from app.services.openalex import (
    cache_key_for_request,
    get_cached_json,
    normalize_openalex_id,
    set_cached_json,
)

OPENALEX_WORKS_URL = "https://api.openalex.org/works"


def _fetch_api(db: Session, url: str, params: dict[str, Any]) -> dict[str, Any]:
    from app.services.college import _fetch_cached_or_api
    return _fetch_cached_or_api(db, url, params)

DEPT_PATTERN = re.compile(
    r"(?:Department\s+of|Dept\.?\s+of|Division\s+of|Centre\s+for|Center\s+for|School\s+of|Section\s+of)\s+"
    r"([A-Za-z0-9&/\-,\s]+?)"
    r"(?:,|\.|;|\d|KLE|Dr\.?|College|University|India|Belagavi|Belgaum|Karnataka|Hubballi|Hubli|$)",
    re.IGNORECASE,
)

COMMON_NOISE_TERMS = {"karnataka", "india", "belagavi", "belgaum", "hubballi", "hubli", "campus", "college"}


def extract_department_from_affiliation(affil_str: str) -> str | None:
    """Extract clean canonical department name from a raw affiliation string."""
    m = DEPT_PATTERN.search(affil_str)
    if not m:
        # Check acronyms like CSE, ECE, EEE, ME, CV
        for acr, name in [
            (r"\bCSE\b", "Computer Science and Engineering"),
            (r"\bECE\b", "Electronics and Communication Engineering"),
            (r"\bEEE\b", "Electrical and Electronics Engineering"),
            (r"\bCIVIL\b", "Civil Engineering"),
            (r"\bMECH\b", "Mechanical Engineering"),
            (r"\bCHEM\b", "Chemical Engineering"),
            (r"\bMBA\b", "Management Studies (MBA)"),
        ]:
            if re.search(acr, affil_str, re.IGNORECASE):
                return f"Department of {name}"
        return None

    raw_dept = m.group(1).strip(" ,.-/")
    raw_lower = raw_dept.lower()
    if len(raw_dept) < 3 or any(raw_lower == term for term in COMMON_NOISE_TERMS):
        return None

    # Normalization mappings
    if "computer" in raw_lower:
        return "Department of Computer Science and Engineering"
    if "electronics" in raw_lower and "communication" in raw_lower:
        return "Department of Electronics and Communication Engineering"
    if "electrical" in raw_lower:
        return "Department of Electrical and Electronics Engineering"
    if "chemical" in raw_lower:
        return "Department of Chemical Engineering"
    if "mechanical" in raw_lower:
        return "Department of Mechanical Engineering"
    if "civil" in raw_lower:
        return "Department of Civil Engineering"
    if "chemistry" in raw_lower:
        return "Department of Chemistry"
    if "physics" in raw_lower:
        return "Department of Physics"
    if "mathematics" in raw_lower or "maths" in raw_lower:
        return "Department of Mathematics"
    if "biotechnology" in raw_lower or "biotech" in raw_lower:
        return "Department of Biotechnology"

    clean_title = raw_dept.title()
    return f"Department of {clean_title}"


def fetch_all_college_papers(
    db: Session,
    filter_clause: str,
    max_papers: int = 10000,
) -> list[dict[str, Any]]:
    """Fetch college papers from OpenAlex with cursor pagination and caching."""
    cache_key = f"college_papers:{filter_clause}:max_{max_papers}"
    cached = get_cached_json(db, cache_key)
    if cached is not None:
        return cached

    papers: list[dict[str, Any]] = []
    cursor = "*"
    select_fields = (
        "id,title,publication_year,doi,cited_by_count,primary_location,"
        "authorships,topics,primary_topic,abstract_inverted_index,open_access"
    )

    while len(papers) < max_papers and cursor:
        params = {
            "filter": filter_clause,
            "per_page": min(100, max_papers - len(papers)),
            "cursor": cursor,
            "select": select_fields,
        }
        try:
            data = _fetch_api(db, OPENALEX_WORKS_URL, params)
        except Exception:
            break

        results = data.get("results", [])
        if not results:
            break

        for item in results:
            raw_abstract = item.get("abstract_inverted_index")
            abstract_text = reconstruct_abstract(raw_abstract) if raw_abstract else None
            loc = item.get("primary_location") or {}
            source = loc.get("source") or {}
            venue_name = source.get("display_name")
            doi_str = item.get("doi")
            oa_obj = item.get("open_access") or {}
            is_oa = bool(oa_obj.get("is_oa") or doi_str)

            # Extract authors and departments
            author_names: list[str] = []
            paper_depts: set[str] = set()
            for auth in item.get("authorships", []):
                aname = auth.get("author", {}).get("display_name")
                if aname:
                    author_names.append(aname)
                for aff in auth.get("raw_affiliation_strings", []):
                    dept = extract_department_from_affiliation(aff)
                    if dept:
                        paper_depts.add(dept)

            # Extract topics
            topic_names: list[str] = []
            for t in item.get("topics", []):
                tname = t.get("display_name")
                if tname and tname not in topic_names:
                    topic_names.append(tname)

            ptopic = item.get("primary_topic", {}).get("display_name")

            papers.append({
                "id": normalize_openalex_id(item.get("id") or ""),
                "title": item.get("title") or "Untitled",
                "year": item.get("publication_year"),
                "citations": int(item.get("cited_by_count") or 0),
                "doi": doi_str,
                "venue": venue_name,
                "abstract": abstract_text,
                "is_oa": is_oa,
                "authors": author_names,
                "departments": sorted(paper_depts),
                "topics": topic_names,
                "primary_topic": ptopic,
            })

        meta = data.get("meta", {})
        cursor = meta.get("next_cursor")
        if not cursor:
            break

    set_cached_json(db, cache_key, papers)
    return papers


def process_college_analytics(
    papers: list[dict[str, Any]],
) -> tuple[list[CollegeDepartmentItem], list[CollegeAuthorItem], list[CollegeTopicItem]]:
    """Process papers to extract aggregated departments, authors roster, and topic catalogue."""
    dept_map: dict[str, dict[str, Any]] = {}
    author_map: dict[str, dict[str, Any]] = {}
    topic_map: dict[str, dict[str, Any]] = {}

    for p in papers:
        cits = p["citations"]
        year = p.get("year")
        p_depts = p.get("departments", [])
        p_authors = p.get("authors", [])
        p_topics = p.get("topics", [])

        # 1. Departments
        for d in p_depts:
            if d not in dept_map:
                dept_map[d] = {"works": 0, "citations": 0, "authors": set(), "topics": {}}
            dept_map[d]["works"] += 1
            dept_map[d]["citations"] += cits
            for a in p_authors:
                dept_map[d]["authors"].add(a)
            for t in p_topics:
                dept_map[d]["topics"][t] = dept_map[d]["topics"].get(t, 0) + 1

        # 2. Authors
        for a in p_authors:
            if a not in author_map:
                author_map[a] = {
                    "works": 0,
                    "citations": 0,
                    "citations_list": [],
                    "depts": set(),
                    "topics": {},
                    "recent_year": year,
                }
            author_map[a]["works"] += 1
            author_map[a]["citations"] += cits
            author_map[a]["citations_list"].append(cits)
            for d in p_depts:
                author_map[a]["depts"].add(d)
            for t in p_topics:
                author_map[a]["topics"][t] = author_map[a]["topics"].get(t, 0) + 1
            if year and (author_map[a]["recent_year"] is None or year > author_map[a]["recent_year"]):
                author_map[a]["recent_year"] = year

        # 3. Topics
        for t in p_topics:
            if t not in topic_map:
                topic_map[t] = {
                    "works": 0,
                    "citations": 0,
                    "recent_works": 0,
                    "authors": {},
                    "departments": set(),
                }
            topic_map[t]["works"] += 1
            topic_map[t]["citations"] += cits
            if year and year >= 2022:
                topic_map[t]["recent_works"] += 1
            for a in p_authors:
                topic_map[t]["authors"][a] = topic_map[t]["authors"].get(a, 0) + 1
            for d in p_depts:
                topic_map[t]["departments"].add(d)

    # Format Departments
    departments: list[CollegeDepartmentItem] = []
    for d, info in sorted(dept_map.items(), key=lambda x: x[1]["works"], reverse=True):
        top_t = sorted(info["topics"].items(), key=lambda x: x[1], reverse=True)[:5]
        departments.append(
            CollegeDepartmentItem(
                name=d,
                works_count=info["works"],
                citations_count=info["citations"],
                authors_count=len(info["authors"]),
                top_topics=[t[0] for t in top_t],
            )
        )

    # Format Authors - include all authors with computed h-index and avg citations
    authors: list[CollegeAuthorItem] = []
    for a, info in sorted(author_map.items(), key=lambda x: (x[1]["works"], x[1]["citations"]), reverse=True):
        top_t = sorted(info["topics"].items(), key=lambda x: x[1], reverse=True)[:5]
        h_idx = calculate_h_index(info.get("citations_list", []))
        avg_c = round(info["citations"] / info["works"], 1) if info["works"] > 0 else 0.0
        authors.append(
            CollegeAuthorItem(
                name=a,
                works_count=info["works"],
                citations_count=info["citations"],
                h_index=h_idx,
                avg_citations=avg_c,
                departments=sorted(info["depts"]),
                top_topics=[t[0] for t in top_t],
                recent_year=info["recent_year"],
            )
        )

    # Format Topics
    topics: list[CollegeTopicItem] = []
    for t, info in sorted(topic_map.items(), key=lambda x: (x[1]["works"], x[1]["citations"]), reverse=True):
        top_a = sorted(info["authors"].items(), key=lambda x: x[1], reverse=True)[:5]
        topics.append(
            CollegeTopicItem(
                id=f"topic:{abs(hash(t))}",
                name=t,
                works_count=info["works"],
                citations_count=info["citations"],
                recent_works_count=info["recent_works"],
                authors=[a[0] for a in top_a],
                departments=sorted(info["departments"]),
            )
        )

    return departments, authors, topics


def filter_college_papers(
    papers: list[dict[str, Any]],
    year: int | None = None,
    department: str | None = None,
    author: str | None = None,
    topic: str | None = None,
    query: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> CollegePapersResponse:
    """Filter, search, and paginate college papers."""
    filtered = papers

    if year is not None:
        filtered = [p for p in filtered if p.get("year") == year]

    if department and department.strip():
        d_lower = department.strip().lower()
        filtered = [p for p in filtered if any(d_lower in d.lower() for d in p.get("departments", []))]

    if author and author.strip():
        a_lower = author.strip().lower()
        filtered = [p for p in filtered if any(a_lower in a.lower() for a in p.get("authors", []))]

    if topic and topic.strip():
        t_lower = topic.strip().lower()
        filtered = [p for p in filtered if any(t_lower in t.lower() for t in p.get("topics", []))]

    if query and query.strip():
        q_lower = query.strip().lower()
        filtered = [
            p for p in filtered
            if q_lower in p.get("title", "").lower() or (p.get("abstract") and q_lower in p["abstract"].lower())
        ]

    total = len(filtered)
    start_idx = (page - 1) * page_size
    end_idx = start_idx + page_size
    page_items = [CollegePaperItem(**p) for p in filtered[start_idx:end_idx]]

    # Compute available filter options from the full papers collection
    all_years = sorted({p["year"] for p in papers if p.get("year") is not None}, reverse=True)
    all_depts = sorted({d for p in papers for d in p.get("departments", [])})
    all_topics = sorted({t for p in papers for t in p.get("topics", [])})
    all_authors = sorted({a for p in papers for a in p.get("authors", [])})

    return CollegePapersResponse(
        total=total,
        page=page,
        page_size=page_size,
        papers=page_items,
        available_years=all_years,
        available_departments=all_depts,
        available_topics=all_topics,
        available_authors=all_authors,
    )
