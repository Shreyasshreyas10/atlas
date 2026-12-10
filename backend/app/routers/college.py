"""College / institution research routes per SPEC 6.12 and Depth Features."""

from __future__ import annotations

import json
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import InstitutionReport
from app.schemas_college import (
    AffiliationPreviewItem,
    CollegeAuthorItem,
    CollegeDepartmentItem,
    CollegeFutureDirectionsResponse,
    CollegePapersResponse,
    CollegeTopicItem,
    DepartmentFutureWork,
    InstitutionReportInput,
    InstitutionReportOut,
    UnifiedSearchItem,
)
from app.services import (
    college,
    college_affiliations,
    college_dept_roadmap,
    college_niche,
    college_papers,
    college_pdf,
    college_search,
)

router = APIRouter(prefix="/api/institutions", tags=["college"])


def _format_report(rec: InstitutionReport) -> InstitutionReportOut:
    data = json.loads(rec.report_json or "{}")
    roadmaps = data.get("department_roadmaps")
    if not roadmaps and data.get("departments"):
        roadmaps = college_dept_roadmap.generate_all_department_roadmaps(
            rec.name, data.get("departments", []), data.get("top_authors", [])
        )
    return InstitutionReportOut(
        id=rec.id,
        institution_ids=data.get("institution_ids", []),
        affiliation_variants=data.get("affiliation_variants", []),
        name=rec.name,
        coverage_mode=data.get("coverage_mode", "registered"),
        coverage_note=data.get("coverage_note", ""),
        year_from=data.get("year_from", 2018),
        year_to=data.get("year_to", 2024),
        baseline_country=data.get("baseline_country", "IN"),
        country_filter=data.get("country_filter", "IN"),
        total_works=data.get("total_works", 0),
        total_citations=data.get("total_citations", 0),
        warning=data.get("warning"),
        department_proxy_note=data.get(
            "department_proxy_note",
            "OpenAlex does not index university department structures. ATLAS groups research by OpenAlex Field and Subfield as a standard academic department proxy.",
        ),
        works_per_year=data.get("works_per_year", []),
        top_subfields=data.get("top_subfields", []),
        top_fields=data.get("top_fields", []),
        growth=data.get("growth", []),
        blind_spots=data.get("blind_spots", []),
        most_cited_works=data.get("most_cited_works", []),
        common_affiliation_strings=data.get("common_affiliation_strings", []),
        departments=data.get("departments", []),
        top_authors=data.get("top_authors", []),
        top_topics_summary=data.get("top_topics_summary", []),
        analytics_summary=data.get("analytics_summary"),
        department_roadmaps=roadmaps or [],
        created_at=rec.created_at.isoformat() if rec.created_at else "",
    )


@router.get("/preview-affiliations", response_model=list[AffiliationPreviewItem])
def preview_affiliation_strings(
    variants: list[str] = Query(default=[]),
    institution_ids: list[str] = Query(default=[]),
    country: str | None = Query(default="IN"),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> list[AffiliationPreviewItem]:
    """Preview top matching raw affiliation strings for variants or institutions."""
    try:
        results = college_affiliations.fetch_preview_affiliation_strings(
            db=db,
            variants=variants,
            institution_ids=institution_ids,
            country_code=country,
            limit=limit,
        )
        return [AffiliationPreviewItem(**item) for item in results]
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "openalex_error", "message": f"Failed to preview affiliations: {exc}"},
        ) from exc


@router.get("/search", response_model=list[UnifiedSearchItem])
def search_institutions(
    q: str = Query(..., min_length=1, description="Institution, campus, or author search query"),
    db: Session = Depends(get_db),
) -> list[UnifiedSearchItem]:
    """Unified search across registered institutions, specific campuses, and authors."""
    try:
        return college_search.unified_institution_search(db=db, query=q)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "openalex_error", "message": f"Failed to search: {exc}"},
        ) from exc


@router.get("/search-authors", response_model=list[UnifiedSearchItem])
def search_authors(
    q: str = Query(..., min_length=1, description="Author search query"),
    db: Session = Depends(get_db),
) -> list[UnifiedSearchItem]:
    """Search authors directly."""
    try:
        return college_search.search_authors_unified(db=db, query=q)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "openalex_error", "message": f"Failed to search authors: {exc}"},
        ) from exc


@router.post("/report", response_model=InstitutionReportOut)
def create_institution_report(
    payload: InstitutionReportInput,
    db: Session = Depends(get_db),
) -> InstitutionReportOut:
    """Generate or retrieve cached institution research intelligence report."""
    ids = list(payload.institution_ids or [])
    if payload.institution_id and payload.institution_id not in ids:
        ids.append(payload.institution_id)

    variants = [v.strip() for v in (payload.affiliation_variants or []) if v.strip()]
    if not ids and not variants:
        raise HTTPException(
            status_code=400,
            detail={"error": "bad_request", "message": "At least one institution ID or affiliation variant must be provided"},
        )

    try:
        report_record = college.generate_institution_report(
            db=db,
            institution_ids=ids,
            affiliation_variants=variants,
            year_from=payload.year_from,
            year_to=payload.year_to,
            baseline_country=payload.baseline_country,
            country_filter=payload.country_filter,
            force_refresh=payload.force_refresh,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"error": "bad_request", "message": str(exc)},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": "openalex_error", "message": f"Failed to compute institution report: {exc}"},
        ) from exc

    return _format_report(report_record)


@router.get("/report/{report_id}/papers", response_model=CollegePapersResponse)
def get_college_papers(
    report_id: int,
    year: int | None = Query(None, description="Filter by publication year"),
    department: str | None = Query(None, description="Filter by department"),
    author: str | None = Query(None, description="Filter by author name"),
    topic: str | None = Query(None, description="Filter by topic name"),
    q: str | None = Query(None, description="Search in paper title or abstract"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> CollegePapersResponse:
    """Filter, search, and paginate papers of a college report."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})

    data = json.loads(rec.report_json or "{}")
    full_filter = data.get("full_filter")
    if not full_filter:
        ids = data.get("institution_ids", [])
        vars = data.get("affiliation_variants", [])
        yfrom, yto = data.get("year_from", 2018), data.get("year_to", 2024)
        c_filter = data.get("country_filter")
        inst_c = f"institutions.id:{'|'.join(ids)}" if ids else None
        aff_c = college_affiliations.build_affiliation_filter(vars, country_code=c_filter) if vars else None
        fc = aff_c if aff_c else inst_c
        if inst_c and aff_c:
            fc = f"{inst_c},{aff_c}"
        full_filter = f"{fc},publication_year:{yfrom}-{yto}" if fc else f"publication_year:{yfrom}-{yto}"

    papers = college_papers.fetch_all_college_papers(db, full_filter, max_papers=10000)
    return college_papers.filter_college_papers(
        papers, year=year, department=department, author=author, topic=topic, query=q, page=page, page_size=page_size
    )


@router.get("/report/{report_id}/topics", response_model=list[CollegeTopicItem])
def get_college_topics(
    report_id: int,
    db: Session = Depends(get_db),
) -> list[CollegeTopicItem]:
    """Retrieve full catalog of topics published by the college."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})
    data = json.loads(rec.report_json or "{}")
    topics_raw = data.get("top_topics_summary", [])
    return [CollegeTopicItem(**t) for t in topics_raw]


@router.get("/report/{report_id}/authors", response_model=list[CollegeAuthorItem])
def get_college_authors(
    report_id: int,
    db: Session = Depends(get_db),
) -> list[CollegeAuthorItem]:
    """Retrieve roster of authors published under this college."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})
    data = json.loads(rec.report_json or "{}")
    authors_raw = data.get("top_authors", [])
    return [CollegeAuthorItem(**a) for a in authors_raw]


@router.get("/report/{report_id}/departments", response_model=list[CollegeDepartmentItem])
def get_college_departments(
    report_id: int,
    db: Session = Depends(get_db),
) -> list[CollegeDepartmentItem]:
    """Retrieve departments recognized for this college."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})
    data = json.loads(rec.report_json or "{}")
    depts_raw = data.get("departments", [])
    return [CollegeDepartmentItem(**d) for d in depts_raw]


@router.get("/report/{report_id}/roadmaps", response_model=list[DepartmentFutureWork])
def get_college_department_roadmaps(
    report_id: int,
    db: Session = Depends(get_db),
) -> list[DepartmentFutureWork]:
    """Retrieve full department research roadmaps for this college."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})
    data = json.loads(rec.report_json or "{}")
    roadmaps = data.get("department_roadmaps")
    if not roadmaps and data.get("departments"):
        roadmaps = college_dept_roadmap.generate_all_department_roadmaps(
            rec.name, data.get("departments", []), data.get("top_authors", [])
        )
        data["department_roadmaps"] = roadmaps
        rec.report_json = json.dumps(data)
        db.commit()
    return [DepartmentFutureWork(**rm) for rm in (roadmaps or [])]


@router.post("/report/{report_id}/roadmaps/generate", response_model=list[DepartmentFutureWork])
def generate_college_department_roadmaps(
    report_id: int,
    use_llm: bool = Query(True, description="Enhance with LLM reasoning if configured"),
    db: Session = Depends(get_db),
) -> list[DepartmentFutureWork]:
    """Generate or refresh department research roadmaps with optional LLM enhancement."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})
    data = json.loads(rec.report_json or "{}")
    roadmaps = college_dept_roadmap.generate_all_department_roadmaps(
        rec.name, data.get("departments", []), data.get("top_authors", []), use_llm=use_llm
    )
    data["department_roadmaps"] = roadmaps
    rec.report_json = json.dumps(data)
    db.commit()
    return [DepartmentFutureWork(**rm) for rm in roadmaps]


@router.get("/report/{report_id}/future-directions", response_model=CollegeFutureDirectionsResponse)
@router.post("/report/{report_id}/generate-future-directions", response_model=CollegeFutureDirectionsResponse)
def get_or_generate_future_directions(
    report_id: int,
    db: Session = Depends(get_db),
) -> CollegeFutureDirectionsResponse:
    """Generate or retrieve high-depth future niche research directions and strategic analytics."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Report #{report_id} not found"})

    data = json.loads(rec.report_json or "{}")
    depts = [CollegeDepartmentItem(**d) for d in data.get("departments", [])]
    authors = [CollegeAuthorItem(**a) for a in data.get("top_authors", [])]
    topics = [CollegeTopicItem(**t) for t in data.get("top_topics_summary", [])]
    
    full_filter = data.get("full_filter") or f"publication_year:{data.get('year_from', 2018)}-{data.get('year_to', 2024)}"
    papers = college_papers.fetch_all_college_papers(db, full_filter, max_papers=100)

    return college_niche.generate_college_future_directions(
        college_name=rec.name,
        departments=depts,
        authors=authors,
        topics=topics,
        papers=papers,
    )


@router.get("/report/{report_id}.pdf")
@router.get("/report/{report_id}/pdf")
def export_institution_report_pdf(
    report_id: int,
    db: Session = Depends(get_db),
) -> Response:
    """Export institution research intelligence brief as a PDF document."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Institution report #{report_id} not found"})

    data = json.loads(rec.report_json or "{}")
    pdf_bytes = college_pdf.build_college_report_pdf(data)
    slug = rec.name.lower().replace(" ", "-")[:30]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="college-report-{report_id}-{slug}.pdf"'},
    )


@router.get("/report/{report_id}", response_model=InstitutionReportOut)
def get_institution_report_by_id(
    report_id: int,
    db: Session = Depends(get_db),
) -> InstitutionReportOut:
    """Retrieve an existing institution report by ID."""
    rec = db.get(InstitutionReport, report_id)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": f"Institution report #{report_id} not found"})
    return _format_report(rec)
