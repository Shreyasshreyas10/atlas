from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class ErrorResponse(BaseModel):
    error: str
    message: str


class HealthResponse(BaseModel):
    status: str = "ok"


class SettingsStatusResponse(BaseModel):
    openalex_api_key: bool = Field(description="Whether OPENALEX_API_KEY is set")
    openalex_mailto: bool = Field(description="Whether OPENALEX_MAILTO is set")
    llm_provider: str
    llm_model: bool = Field(description="Whether LLM_MODEL is set")
    anthropic_api_key: bool = Field(description="Whether ANTHROPIC_API_KEY is set")
    openai_api_key: bool = Field(description="Whether OPENAI_API_KEY is set")
    embed_model: bool = Field(description="Whether EMBED_MODEL is set")


class DatasetCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    query: str = Field(min_length=1)
    year_from: int
    year_to: int
    max_papers: int = 2000
    sources: list[Literal["openalex", "arxiv"]] = Field(default_factory=lambda: ["openalex"])

    @field_validator("max_papers")
    @classmethod
    def clamp_max_papers(cls, value: int) -> int:
        if value < 1:
            raise ValueError("max_papers must be at least 1")
        return min(value, 5000)

    @field_validator("year_to")
    @classmethod
    def years_ordered(cls, value: int, info: ValidationInfo) -> int:
        year_from = info.data.get("year_from")
        if year_from is not None and value < year_from:
            raise ValueError("year_to must be >= year_from")
        return value

    @field_validator("sources")
    @classmethod
    def sources_nonempty(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("sources must include at least one of openalex, arxiv")
        return value


class DatasetStats(BaseModel):
    fetched: int = 0
    kept: int = 0
    dropped_no_abstract: int = 0
    dropped_duplicates: int = 0


class DatasetOut(BaseModel):
    id: int
    name: str
    query: str
    year_from: int
    year_to: int
    max_papers: int
    sources: list[str]
    status: str
    stage: str
    progress: int
    error: str | None
    stats: DatasetStats | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = {"from_attributes": True}


class DatasetStatusOut(BaseModel):
    id: int
    status: str
    stage: str
    progress: int
    error: str | None
    stats: DatasetStats | None = None


class PaperOut(BaseModel):
    id: str
    title: str
    abstract: str
    year: int | None
    doi: str | None
    url: str | None
    venue: str | None
    cited_by_count: int
    authors: list[str]
    keywords: list[str]
    primary_topic: str | None
    source: str
    cluster_id: int | None = None
    row_index: int | None = None


class PaperListOut(BaseModel):
    items: list[PaperOut]
    total: int
    page: int
    page_size: int


class ClusterOut(BaseModel):
    id: int
    idx: int
    label: str
    summary: str
    size: int
    keywords: list[str]
    centroid: list[float]
    x: float | None
    y: float | None
    yearly_counts: dict[str, int] = Field(default_factory=dict)
    trend_label: str = "insufficient"
    relative_slope: float | None = None


class MapPaperPoint(BaseModel):
    id: str
    title: str
    x: float
    y: float
    cluster_id: int | None
    cluster_idx: int | None
    year: int | None
    cited_by_count: int


class MapGapLine(BaseModel):
    gap_id: int
    cluster_a: int
    cluster_b: int
    x0: float
    y0: float
    x1: float
    y1: float
    score: float


class DatasetMapOut(BaseModel):
    clusters: list[ClusterOut]
    papers: list[MapPaperPoint]
    top_gaps: list[MapGapLine] = Field(default_factory=list)



class ClusterTrendOut(BaseModel):
    id: int
    idx: int
    label: str
    size: int
    trend_label: str
    relative_slope: float | None
    yearly_counts: dict[str, int]
    yearly_shares: dict[str, float]


class DatasetTrendsOut(BaseModel):
    dataset_id: int
    current_year_excluded: int
    years: list[int]
    clusters: list[ClusterTrendOut]
    yearly_totals: dict[str, int]


class GapPaperItem(BaseModel):
    id: str
    title: str
    year: int | None = None
    cited_by_count: int = 0
    bridge_score: float | None = None


class GapEvidenceCluster(BaseModel):
    id: int
    idx: int
    label: str
    size: int
    trend: str
    n_papers: int
    recent_papers: int


class GapEvidenceOut(BaseModel):
    cluster_a: GapEvidenceCluster
    cluster_b: GapEvidenceCluster
    observed: float
    expected: float
    similarity: float
    explanation: str
    top_papers_a: list[GapPaperItem] = Field(default_factory=list)
    top_papers_b: list[GapPaperItem] = Field(default_factory=list)
    bridge_papers: list[GapPaperItem] = Field(default_factory=list)


class GapOut(BaseModel):
    id: int
    dataset_id: int
    cluster_a: int
    cluster_b: int
    score: float
    observed: float
    expected: float
    similarity: float
    evidence: GapEvidenceOut


class DatasetGapsOut(BaseModel):
    dataset_id: int
    total_gaps: int
    disclaimer: str
    items: list[GapOut]



class SupportingPaperOut(BaseModel):
    id: str
    title: str
    year: int | None = None
    venue: str | None = None
    cited_by_count: int = 0
    doi: str | None = None
    url: str | None = None


class IdeaOut(BaseModel):
    id: int
    dataset_id: int
    gap_id: int | None = None
    question: str
    rationale: str = ""
    method: str = ""
    data_sources: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    supporting_paper_ids: list[str] = Field(default_factory=list)
    supporting_papers: list[SupportingPaperOut] = Field(default_factory=list)
    created_at: str


class DatasetIdeasOut(BaseModel):
    dataset_id: int
    total_ideas: int
    items: list[IdeaOut]


class OverlapInput(BaseModel):
    text: str
    live: bool = False


class OverlapPaperItem(BaseModel):
    id: str
    title: str
    year: int | None = None
    venue: str | None = None
    cited_by_count: int = 0
    doi: str | None = None
    url: str | None = None
    similarity: float
    level: str
    live: bool = False


class OverlapExplanationOut(BaseModel):
    what_is_already_done: str
    what_may_be_new: str
    cited_paper_ids: list[str] = Field(default_factory=list)


class OverlapOut(BaseModel):
    dataset_id: int
    input_text: str
    max_similarity: float
    level: str
    note: str = "indicative, thresholds are heuristics"
    papers: list[OverlapPaperItem]
    live_papers: list[OverlapPaperItem] = Field(default_factory=list)
    explanation: OverlapExplanationOut | None = None


class CreateReviewInput(BaseModel):
    cluster_ids: list[int] | None = None
    focus: str | None = None


class ReviewReferenceItem(BaseModel):
    tag: str
    paper_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    url: str | None = None
    cited_by_count: int = 0
    formatted: str


class ReviewOut(BaseModel):
    id: int
    dataset_id: int
    scope: dict[str, Any] = Field(default_factory=dict)
    markdown: str
    references: list[ReviewReferenceItem] = Field(default_factory=list)
    created_at: str


class DatasetReviewsOut(BaseModel):
    dataset_id: int
    total_reviews: int
    items: list[ReviewOut]


# ── Gap Explorer schemas ────────────────────────────────────────────────────


class GapItemOut(BaseModel):
    id: int
    dataset_id: int
    type: str
    title: str
    summary: str
    score: float
    evidence: dict[str, Any] = Field(default_factory=dict)
    status: str
    created_at: str


class GapItemsOut(BaseModel):
    dataset_id: int
    total: int
    items: list[GapItemOut]


class GapItemStatusUpdate(BaseModel):
    status: str  # new | shortlisted | dismissed


class StatedEstimateOut(BaseModel):
    n_papers: int
    n_batches: int
    n_llm_calls: int


class StatedJobStatusOut(BaseModel):
    status: str   # idle | running | done | error
    progress: int
    message: str


class GenerateIdeasForItemInput(BaseModel):
    gap_item_id: int


class GenerateIdeasInput(BaseModel):
    gap_id: int | None = None
    gap_item_id: int | None = None
    suggestion_id: int | None = None


class SuggestTopicsInput(BaseModel):
    interests_text: str | None = Field(default=None, max_length=2000)
    outcome: Literal["project", "paper"] | None = None
    effort: Literal["days", "weeks", "months"] | None = None
    count: int = Field(default=6, ge=1, le=12)
    regenerate: bool = False


class SuggestionStatusInput(BaseModel):
    status: Literal["shortlisted", "dismissed", "new"]


class SuggestionScoreBreakdown(BaseModel):
    opportunity: float
    opportunity_raw: float
    momentum: float
    momentum_raw: float
    literature_base: float
    recent_papers: int
    fit: float
    fit_raw: float | None = None
    weights: dict[str, float]


class SuggestionPaperOut(BaseModel):
    id: str
    title: str
    year: int | None = None
    venue: str | None = None
    doi: str | None = None
    url: str | None = None


class TopicSuggestionOut(BaseModel):
    id: int
    dataset_id: int
    source_type: str
    source_ref: str
    title: str
    pitch: str
    why_now: str
    first_steps: list[str]
    difficulty: Literal["low", "medium", "high"]
    difficulty_reason: str
    risks: list[str]
    supporting_paper_ids: list[str]
    supporting_papers: list[SuggestionPaperOut]
    score: float
    score_breakdown: SuggestionScoreBreakdown
    cluster_ids: list[int]
    status: Literal["new", "shortlisted", "dismissed"]
    created_at: str
    outcome: Literal["project", "paper"] | None = None
    effort: Literal["days", "weeks", "months"] | None = None


class DatasetSuggestionsOut(BaseModel):
    dataset_id: int
    total: int
    items: list[TopicSuggestionOut]
