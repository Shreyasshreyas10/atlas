from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    year_from: Mapped[int] = mapped_column(Integer, nullable=False)
    year_to: Mapped[int] = mapped_column(Integer, nullable=False)
    max_papers: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    sources_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    stage: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    progress: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    params_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    papers: Mapped[list["DatasetPaper"]] = relationship(back_populates="dataset")
    clusters: Mapped[list["Cluster"]] = relationship(back_populates="dataset")
    gaps: Mapped[list["Gap"]] = relationship(back_populates="dataset")
    ideas: Mapped[list["Idea"]] = relationship(back_populates="dataset")
    reviews: Mapped[list["Review"]] = relationship(back_populates="dataset")
    gap_items: Mapped[list["GapItem"]] = relationship(back_populates="dataset")
    suggestions: Mapped[list["TopicSuggestion"]] = relationship(back_populates="dataset")


class Paper(Base):
    __tablename__ = "papers"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    abstract: Mapped[str] = mapped_column(Text, nullable=False, default="")
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    doi: Mapped[str | None] = mapped_column(String(255), nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    venue: Mapped[str | None] = mapped_column(Text, nullable=True)
    cited_by_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    authors_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    keywords_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    primary_topic: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="openalex")
    # ISO-2 country codes collected from OpenAlex authorships[*].countries (arXiv papers: [])
    countries_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    dataset_links: Mapped[list["DatasetPaper"]] = relationship(back_populates="paper")


class DatasetPaper(Base):
    __tablename__ = "dataset_papers"
    __table_args__ = (UniqueConstraint("dataset_id", "paper_id", name="uq_dataset_paper"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    paper_id: Mapped[str] = mapped_column(ForeignKey("papers.id"), nullable=False)
    row_index: Mapped[int] = mapped_column(Integer, nullable=False)
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    cluster_id: Mapped[int | None] = mapped_column(ForeignKey("clusters.id"), nullable=True)
    memberships_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

    dataset: Mapped["Dataset"] = relationship(back_populates="papers")
    paper: Mapped["Paper"] = relationship(back_populates="dataset_links")


class Cluster(Base):
    __tablename__ = "clusters"
    __table_args__ = (UniqueConstraint("dataset_id", "idx", name="uq_dataset_cluster_idx"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    keywords_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    centroid_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    x: Mapped[float | None] = mapped_column(Float, nullable=True)
    y: Mapped[float | None] = mapped_column(Float, nullable=True)
    yearly_counts_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    trend_label: Mapped[str] = mapped_column(String(32), nullable=False, default="insufficient")
    relative_slope: Mapped[float | None] = mapped_column(Float, nullable=True)

    dataset: Mapped["Dataset"] = relationship(back_populates="clusters")


class Gap(Base):
    __tablename__ = "gaps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    cluster_a: Mapped[int] = mapped_column(Integer, nullable=False)
    cluster_b: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    observed: Mapped[float] = mapped_column(Float, nullable=False)
    expected: Mapped[float] = mapped_column(Float, nullable=False)
    similarity: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    dataset: Mapped["Dataset"] = relationship(back_populates="gaps")


class Idea(Base):
    __tablename__ = "ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    gap_id: Mapped[int | None] = mapped_column(ForeignKey("gaps.id"), nullable=True)
    gap_item_id: Mapped[int | None] = mapped_column(ForeignKey("gap_items.id"), nullable=True)
    suggestion_id: Mapped[int | None] = mapped_column(ForeignKey("topic_suggestions.id"), nullable=True)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False, default="")
    method: Mapped[str] = mapped_column(Text, nullable=False, default="")
    data_sources_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    risks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supporting_paper_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="ideas")


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    scope_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    references_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="reviews")


class GapItem(Base):
    """Gap Explorer items — richer gap types beyond the original combination gaps."""
    __tablename__ = "gap_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False)
    # type: combination | emerging | stated | regional
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    # status: new | shortlisted | dismissed
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    dataset: Mapped["Dataset"] = relationship(back_populates="gap_items")


class TopicSuggestion(Base):
    __tablename__ = "topic_suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    pitch: Mapped[str] = mapped_column(Text, nullable=False, default="")
    why_now: Mapped[str] = mapped_column(Text, nullable=False, default="")
    first_steps_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    difficulty: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    difficulty_reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    risks_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    supporting_paper_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    score_breakdown_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    cluster_ids_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="new")
    params_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    dataset: Mapped["Dataset"] = relationship(back_populates="suggestions")


class InstitutionReport(Base):
    __tablename__ = "institution_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    institution_id: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(512), nullable=False)
    params_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    report_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ApiCache(Base):
    __tablename__ = "api_cache"

    key: Mapped[str] = mapped_column(String(512), primary_key=True)
    response_json: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
