"""Pydantic schemas for College Research View per SPEC 6.12 and Depth Features."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class UnifiedSearchItem(BaseModel):
    id: str
    display_name: str
    kind: str = "institution"  # institution | campus | author
    country_code: str | None = None
    type: str | None = None
    works_count: int = 0
    cited_by_count: int = 0
    homepage_url: str | None = None
    affiliation_variant: str | None = None
    institution_id: str | None = None
    author_name: str | None = None
    lineage: list[str] = Field(default_factory=list)


class InstitutionSearchItem(BaseModel):
    id: str
    display_name: str
    country_code: str | None = None
    type: str | None = None
    works_count: int = 0
    cited_by_count: int = 0
    homepage_url: str | None = None
    lineage: list[str] = Field(default_factory=list)


class InstitutionReportInput(BaseModel):
    institution_id: str | None = None
    institution_ids: list[str] | None = None
    affiliation_variants: list[str] | None = None
    year_from: int = 2018
    year_to: int = 2024
    baseline_country: str = "IN"
    country_filter: str | None = "IN"
    force_refresh: bool = False


class AffiliationPreviewItem(BaseModel):
    affiliation: str
    count: int


class YearlyWorkCount(BaseModel):
    year: int
    count: int


class SubfieldMetric(BaseModel):
    id: str
    display_name: str
    count: int
    share: float


class GrowthMetric(BaseModel):
    id: str
    display_name: str
    recent_count: int
    prev_count: int
    growth_abs: int
    growth_pct: float | None = None


class BlindSpotMetric(BaseModel):
    id: str
    display_name: str
    country_count: int
    country_share: float
    expected_count: float
    actual_count: int
    achieved_ratio: float
    is_blind_spot: bool
    reason: str


class TopCitedWork(BaseModel):
    id: str
    title: str
    year: int | None = None
    cited_by_count: int = 0
    doi: str | None = None
    venue: str | None = None
    authors: list[str] = Field(default_factory=list)


class CollegeAuthorItem(BaseModel):
    id: str | None = None
    name: str
    works_count: int = 0
    citations_count: int = 0
    h_index: int = 0
    avg_citations: float = 0.0
    departments: list[str] = Field(default_factory=list)
    top_topics: list[str] = Field(default_factory=list)
    recent_year: int | None = None


class CollegeDepartmentItem(BaseModel):
    name: str
    works_count: int = 0
    citations_count: int = 0
    authors_count: int = 0
    top_topics: list[str] = Field(default_factory=list)


class CollegeTopicItem(BaseModel):
    id: str
    name: str
    subfield: str | None = None
    field: str | None = None
    domain: str | None = None
    works_count: int = 0
    citations_count: int = 0
    recent_works_count: int = 0
    authors: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)


class CollegePaperItem(BaseModel):
    id: str
    title: str
    year: int | None = None
    citations: int = 0
    doi: str | None = None
    venue: str | None = None
    abstract: str | None = None
    is_oa: bool = False
    authors: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    topics: list[str] = Field(default_factory=list)
    primary_topic: str | None = None


class CollegePapersResponse(BaseModel):
    total: int
    page: int
    page_size: int
    papers: list[CollegePaperItem] = Field(default_factory=list)
    available_years: list[int] = Field(default_factory=list)
    available_departments: list[str] = Field(default_factory=list)
    available_topics: list[str] = Field(default_factory=list)
    available_authors: list[str] = Field(default_factory=list)


class NicheDirectionItem(BaseModel):
    id: str
    title: str
    niche_depth_category: str = "Cross-Departmental Synthesis"
    depth_question: str
    target_departments: list[str] = Field(default_factory=list)
    lead_faculty: list[str] = Field(default_factory=list)
    grounded_rationale: str
    methodology_and_lab: str
    funding_and_impact: str
    readiness_score: float = 85.0
    suggested_first_milestone: str | None = None
    prerequisite_papers: list[str] = Field(default_factory=list)


class DepartmentSynergyItem(BaseModel):
    dept_a: str
    dept_b: str
    synergy_topic: str
    synergy_score: float
    rationale: str


class CollegeFutureDirectionsResponse(BaseModel):
    institution_name: str
    readiness_index: float = 85.0
    directions: list[NicheDirectionItem] = Field(default_factory=list)
    synergy_matrix: list[DepartmentSynergyItem] = Field(default_factory=list)
    generated_via: str = "llm"  # llm | heuristic


class VenueMetric(BaseModel):
    name: str
    count: int = 0
    citations: int = 0


class DepartmentMetricItem(BaseModel):
    department: str
    works: int = 0
    citations: int = 0
    avg_citations: float = 0.0
    authors_count: int = 0


class CollegeAnalyticsSummary(BaseModel):
    h_index: int = 0
    avg_citations: float = 0.0
    total_authors: int = 0
    total_departments: int = 0
    open_access_count: int = 0
    open_access_pct: float = 0.0
    top_venues: list[VenueMetric] = Field(default_factory=list)
    interdisciplinary_count: int = 0
    interdisciplinary_pct: float = 0.0
    avg_authors_per_paper: float = 0.0
    single_author_count: int = 0
    multi_author_count: int = 0
    yearly_citations: list[dict[str, Any]] = Field(default_factory=list)
    department_metrics: list[DepartmentMetricItem] = Field(default_factory=list)


class DepartmentRoadmapFrontier(BaseModel):
    title: str
    problem_statement: str
    tools_and_methods: str
    expected_impact: str


class DepartmentRoadmapCrossover(BaseModel):
    partner_department: str
    collaborative_topic: str
    rationale: str


class DepartmentFutureWork(BaseModel):
    department_name: str
    clean_name: str
    domain: str
    current_strengths: list[str] = Field(default_factory=list)
    lead_faculty: list[str] = Field(default_factory=list)
    emerging_frontiers: list[DepartmentRoadmapFrontier] = Field(default_factory=list)
    interdisciplinary_crossovers: list[DepartmentRoadmapCrossover] = Field(default_factory=list)
    funding_opportunities: list[str] = Field(default_factory=list)
    recommended_milestones: list[str] = Field(default_factory=list)


class InstitutionReportOut(BaseModel):
    id: int
    institution_ids: list[str] = Field(default_factory=list)
    affiliation_variants: list[str] = Field(default_factory=list)
    name: str
    coverage_mode: str = "registered"
    coverage_note: str = ""
    year_from: int
    year_to: int
    baseline_country: str
    country_filter: str | None = "IN"
    total_works: int
    total_citations: int
    warning: str | None = None
    department_proxy_note: str
    works_per_year: list[YearlyWorkCount] = Field(default_factory=list)
    top_subfields: list[SubfieldMetric] = Field(default_factory=list)
    top_fields: list[SubfieldMetric] = Field(default_factory=list)
    growth: list[GrowthMetric] = Field(default_factory=list)
    blind_spots: list[BlindSpotMetric] = Field(default_factory=list)
    most_cited_works: list[TopCitedWork] = Field(default_factory=list)
    common_affiliation_strings: list[AffiliationPreviewItem] = Field(default_factory=list)
    departments: list[CollegeDepartmentItem] = Field(default_factory=list)
    top_authors: list[CollegeAuthorItem] = Field(default_factory=list)
    top_topics_summary: list[CollegeTopicItem] = Field(default_factory=list)
    analytics_summary: CollegeAnalyticsSummary | None = None
    department_roadmaps: list[DepartmentFutureWork] = Field(default_factory=list)
    created_at: str
