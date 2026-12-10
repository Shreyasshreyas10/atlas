"""Tests for data-grounded suggested-topic scoring, writing, diversity, and cache."""

from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.db import Base, get_db
from app.main import app
from app.models import Cluster, Dataset, DatasetPaper, GapItem, Paper, TopicSuggestion
from app.services import suggestion_scoring as scoring
from app.services import suggestion_writing as writing
from app.services import topic_suggester


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    try:
        yield session
    finally:
        session.close()


def make_candidate(ref: str, opportunity: float, slope: float, centroid: list[float], cluster: Cluster) -> dict:
    return {"source_type": "combination", "source_ref": ref, "opportunity_raw": opportunity,
            "clusters": [cluster], "title": ref, "embedding": np.asarray(centroid, dtype=np.float32)}


def test_score_weights_and_matching_interests_rank_candidate_first(db: Session, monkeypatch) -> None:
    dataset = Dataset(name="Scores", query="research", year_from=2020, year_to=2025, max_papers=50, status="done")
    db.add(dataset)
    db.flush()
    clusters = [
        Cluster(dataset_id=dataset.id, idx=0, label="Unrelated", size=40, trend_label="rising", relative_slope=0.1, centroid_json="[0,1]"),
        Cluster(dataset_id=dataset.id, idx=1, label="Match", size=40, trend_label="rising", relative_slope=0.9, centroid_json="[1,0]"),
        Cluster(dataset_id=dataset.id, idx=2, label="Middle", size=40, trend_label="rising", relative_slope=0.3, centroid_json="[0.6,0.8]"),
    ]
    db.add_all(clusters)
    db.flush()
    current_complete_year = date.today().year - 1
    for index, cluster in enumerate(clusters):
        paper = Paper(id=f"SCORE_{index}", title=f"Paper {index}", abstract="Evidence", year=current_complete_year)
        db.add(paper)
        db.flush()
        db.add(DatasetPaper(dataset_id=dataset.id, paper_id=paper.id, row_index=index, cluster_id=cluster.id))
    candidates = [
        make_candidate("low", 1, 0.1, [0, 1], clusters[0]),
        make_candidate("high", 10, 0.9, [1, 0], clusters[1]),
        make_candidate("mid", 5, 0.3, [0.6, 0.8], clusters[2]),
    ]
    monkeypatch.setattr(scoring, "embed_texts", lambda texts: np.array([[1.0, 0.0]], dtype=np.float32))
    scoring.score_candidates(db, dataset.id, candidates, "matching interest")
    ranked = sorted(candidates, key=lambda row: row["score"], reverse=True)
    assert ranked[0]["source_ref"] == "high"
    assert sum(ranked[0]["weights"].values()) == pytest.approx(1.0)
    assert ranked[0]["fit"] > ranked[-1]["fit"]
    assert ranked[0]["recent_papers"] == 1


def test_interests_raise_matching_fit(db: Session, monkeypatch) -> None:
    ds = Dataset(name="Fit", query="fit", year_from=2020, year_to=2025, max_papers=5)
    db.add(ds)
    db.flush()
    cluster = Cluster(dataset_id=ds.id, idx=0, label="Match", size=30, centroid_json="[1,0]", trend_label="rising", relative_slope=0.2)
    db.add(cluster)
    db.flush()
    candidate = make_candidate("match", 1, 0.2, [1, 0], cluster)
    monkeypatch.setattr(scoring, "embed_texts", lambda texts: np.array([[1.0, 0.0]], dtype=np.float32))
    scoring.score_candidates(db, ds.id, [candidate], "matching interests")
    assert candidate["fit_raw"] == pytest.approx(1.0)
    assert candidate["fit"] == 1.0


def test_diversity_rejects_near_duplicate_candidates() -> None:
    source = [
        {"source_ref": "one", "score": 0.9, "embedding": np.array([1.0, 0.0])},
        {"source_ref": "near", "score": 0.8, "embedding": np.array([0.99, 0.01])},
        {"source_ref": "other", "score": 0.7, "embedding": np.array([0.0, 1.0])},
    ]
    selected = scoring.select_diverse(source, 3)
    refs = {item["source_ref"] for item in selected}
    assert not {"one", "near"}.issubset(refs)
    assert "other" in refs


def _seed_suggestion_db(db: Session) -> int:
    dataset = Dataset(name="Templates", query="topic", year_from=2020, year_to=2025, max_papers=10, status="done")
    db.add(dataset)
    db.flush()
    cluster_a = Cluster(dataset_id=dataset.id, idx=0, label="AI", summary="Artificial intelligence", size=35,
                        trend_label="rising", relative_slope=0.3, centroid_json="[1,0]")
    cluster_b = Cluster(dataset_id=dataset.id, idx=1, label="Health", summary="Health research", size=32,
                        trend_label="steady", relative_slope=0.05, centroid_json="[0,1]")
    db.add_all([cluster_a, cluster_b])
    db.flush()
    for idx, cluster in enumerate((cluster_a, cluster_a, cluster_b, cluster_b)):
        paper = Paper(id=f"P{idx}", title=f"Evidence {idx}", abstract="Evidence about the topic", year=date.today().year - 1, cited_by_count=10 - idx)
        db.add(paper)
        db.flush()
        db.add(DatasetPaper(dataset_id=dataset.id, paper_id=paper.id, row_index=idx, cluster_id=cluster.id))
    item = GapItem(dataset_id=dataset.id, type="combination", title="AI and health", summary="Two fields", score=2.0,
                   evidence_json=json.dumps({"cluster_a": {"id": cluster_a.id}, "cluster_b": {"id": cluster_b.id}}))
    db.add(item)
    db.commit()
    return dataset.id


def test_no_llm_returns_template_and_cache_regenerates(db: Session, monkeypatch) -> None:
    dataset_id = _seed_suggestion_db(db)
    settings = SimpleNamespace(llm_provider="none")
    monkeypatch.setattr(writing.llm, "get_settings", lambda: settings)
    calls = 0
    original = scoring.score_candidates

    def count_scores(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(scoring, "score_candidates", count_scores)
    first = topic_suggester.suggest_topics(db, dataset_id, count=1)
    cached = topic_suggester.suggest_topics(db, dataset_id, count=1)
    assert len(first) == 1
    assert first[0].id == cached[0].id
    assert calls == 1
    formatted = topic_suggester.format_suggestion(db, first[0])
    assert formatted["title"].startswith(("Combine ", "Explore the growing area "))
    assert formatted["supporting_papers"]
    regenerated = topic_suggester.suggest_topics(db, dataset_id, count=1, regenerate=True)
    assert regenerated[0].id == first[0].id
    assert calls == 2


def test_writer_strips_unknown_paper_ids_and_falls_back_when_less_than_two(db: Session, monkeypatch) -> None:
    dataset_id = _seed_suggestion_db(db)
    cluster = db.query(Cluster).filter(Cluster.dataset_id == dataset_id).first()
    papers = db.query(Paper).limit(3).all()
    candidate = {"clusters": [cluster], "papers": papers, "score": 0.8, "recent_papers": 4,
                 "opportunity_raw": 3.0, "momentum_raw": 0.3, "fit_raw": 0.7,
                 "breakdown": {"score": 0.8}}
    monkeypatch.setattr(writing.llm, "get_settings", lambda: SimpleNamespace(llm_provider="openai"))
    good = {"title": "Evidence led study", "pitch": "Grounded pitch. Check scope.", "why_now": "The signal supports review.",
            "first_steps": ["Read studies", "Set scope", "Check data"], "difficulty": "low",
            "difficulty_reason": "The scope is bounded.", "risks": [], "supporting_paper_ids": [papers[0].id, papers[1].id, "UNKNOWN"]}
    monkeypatch.setattr(writing.llm, "complete_json", lambda *args, **kwargs: good)
    result = writing.write_candidate(candidate, None, None, None)
    assert result["supporting_paper_ids"] == [papers[0].id, papers[1].id]

    bad = {**good, "supporting_paper_ids": [papers[0].id, "UNKNOWN"]}
    monkeypatch.setattr(writing.llm, "complete_json", lambda *args, **kwargs: bad)
    fallback = writing.write_candidate(candidate, None, None, None)
    assert fallback["supporting_paper_ids"] == [paper.id for paper in papers[:3]]


def test_suggestion_routes_status_list_and_shortlisted_pdf(db: Session, monkeypatch) -> None:
    dataset_id = _seed_suggestion_db(db)
    monkeypatch.setattr(writing.llm, "get_settings", lambda: SimpleNamespace(llm_provider="none"))

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            generated = client.post(f"/api/datasets/{dataset_id}/suggestions", json={"count": 2})
            assert generated.status_code == 200
            data = generated.json()
            assert 0 < data["total"] <= 2
            suggestion_id = data["items"][0]["id"]
            assert data["items"][0]["score_breakdown"]["weights"]["opportunity"] == pytest.approx(0.4)

            updated = client.patch(f"/api/suggestions/{suggestion_id}", json={"status": "shortlisted"})
            assert updated.status_code == 200
            assert updated.json()["status"] == "shortlisted"

            listed = client.get(f"/api/datasets/{dataset_id}/suggestions")
            assert listed.status_code == 200
            assert listed.json()["items"][0]["status"] == "shortlisted"

            second = TopicSuggestion(
                dataset_id=dataset_id, source_type="rising_area", source_ref="test:unshortlisted",
                title="Not shortlisted", pitch="Excluded from the report", why_now="No", first_steps_json="[]",
                difficulty="low", difficulty_reason="Estimate", risks_json="[]", supporting_paper_ids_json="[]",
                score=0.1, score_breakdown_json="{}", cluster_ids_json="[]", status="new", params_hash="unrelated",
            )
            db.add(second)
            db.commit()
            pdf_response = client.get(f"/api/datasets/{dataset_id}/suggestions.pdf")
            assert pdf_response.status_code == 200
            assert pdf_response.content.startswith(b"%PDF-")
            shortlist_rows = db.query(TopicSuggestion).filter(
                TopicSuggestion.dataset_id == dataset_id, TopicSuggestion.status == "shortlisted",
            ).all()
            assert [row.id for row in shortlist_rows] == [suggestion_id]
    finally:
        app.dependency_overrides.clear()
