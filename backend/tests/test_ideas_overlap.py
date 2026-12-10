"""Tests for Stage 5: Ideas generation, citation validation, and Overlap checking."""

from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Cluster, Dataset, DatasetPaper, Gap, Idea, Paper
from app.services import ideas, llm, overlap


@pytest.fixture
def test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(test_db: Session):
    def override_get_db():
        try:
            yield test_db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_validator_removes_unknown_and_discards_under_two():
    """Validator removes unknown IDs and requires at least 2 valid IDs."""
    valid_ids = {"W1", "W2", "W3", "W4"}

    # Case 1: Idea with 2 valid IDs and 1 unknown ID -> unknown removed, valid kept
    idea_1 = {
        "question": "How to combine A and B?",
        "supporting_paper_ids": ["W1", "W2", "W999", "INVALID"],
    }
    is_valid, filtered_ids = ideas.validate_idea_citations(idea_1, valid_ids)
    assert is_valid is True
    assert set(filtered_ids) == {"W1", "W2"}

    # Case 2: Idea with only 1 valid ID and 2 unknown IDs -> marked invalid (< 2 valid IDs)
    idea_2 = {
        "question": "How to do X?",
        "supporting_paper_ids": ["W1", "W888", "W999"],
    }
    is_valid, filtered_ids = ideas.validate_idea_citations(idea_2, valid_ids)
    assert is_valid is False
    assert filtered_ids == ["W1"]

    # Case 3: Idea with 0 valid IDs -> marked invalid
    idea_3 = {
        "question": "How to do Y?",
        "supporting_paper_ids": ["UNKNOWN_A", "UNKNOWN_B"],
    }
    is_valid, filtered_ids = ideas.validate_idea_citations(idea_3, valid_ids)
    assert is_valid is False
    assert filtered_ids == []


def test_overlap_thresholds():
    """Verify high (>= 0.60), medium (0.45 to 0.60), and low (< 0.45) thresholds."""
    assert overlap.classify_overlap_level(0.85) == "high"
    assert overlap.classify_overlap_level(0.60) == "high"
    assert overlap.classify_overlap_level(0.599) == "medium"
    assert overlap.classify_overlap_level(0.45) == "medium"
    assert overlap.classify_overlap_level(0.449) == "low"
    assert overlap.classify_overlap_level(0.10) == "low"


def test_generate_ideas_retry_and_discard(test_db: Session):
    """Test idea generation retry: first returns 1 valid id, retry fixes it to 2 valid ids."""
    ds = Dataset(name="Test DS", query="test", year_from=2020, year_to=2024, max_papers=50)
    test_db.add(ds)
    test_db.flush()

    ca = Cluster(dataset_id=ds.id, idx=0, label="Quantum", summary="Q summary", size=30)
    cb = Cluster(dataset_id=ds.id, idx=1, label="ML", summary="ML summary", size=30)
    test_db.add_all([ca, cb])
    test_db.flush()

    # Add papers
    p1 = Paper(id="W1", title="Paper 1", abstract="Abstract 1 " * 20, cited_by_count=50)
    p2 = Paper(id="W2", title="Paper 2", abstract="Abstract 2 " * 20, cited_by_count=40)
    p3 = Paper(id="W3", title="Paper 3", abstract="Abstract 3 " * 20, cited_by_count=30)
    test_db.add_all([p1, p2, p3])
    test_db.flush()

    dp1 = DatasetPaper(dataset_id=ds.id, paper_id="W1", row_index=0, cluster_id=ca.id)
    dp2 = DatasetPaper(dataset_id=ds.id, paper_id="W2", row_index=1, cluster_id=ca.id)
    dp3 = DatasetPaper(dataset_id=ds.id, paper_id="W3", row_index=2, cluster_id=cb.id)
    test_db.add_all([dp1, dp2, dp3])

    gap = Gap(
        dataset_id=ds.id,
        cluster_a=ca.id,
        cluster_b=cb.id,
        score=5.0,
        observed=0.0,
        expected=2.0,
        similarity=0.5,
        evidence_json=json.dumps({"bridge_papers": []}),
    )
    test_db.add(gap)
    test_db.commit()

    # Mock complete_json:
    # First response: idea 1 has ["W1", "W2"], idea 2 has ["W1", "INVALID"], idea 3 has ["UNKNOWN"]
    # Retry for idea 2 returns ["W1", "W3"] (now valid)
    # Retry for idea 3 returns ["STILL_INVALID"] (discarded)
    call_count = 0

    def mock_complete_json(system, user, schema_hint="", client=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return {
                "ideas": [
                    {
                        "question": "Idea 1: Quantum ML",
                        "rationale": "Rationale 1",
                        "method": "Method 1",
                        "data_sources": ["Data 1"],
                        "risks": ["Risk 1"],
                        "supporting_paper_ids": ["W1", "W2"],
                    },
                    {
                        "question": "Idea 2: Hybrid QML",
                        "rationale": "Rationale 2",
                        "method": "Method 2",
                        "data_sources": ["Data 2"],
                        "risks": ["Risk 2"],
                        "supporting_paper_ids": ["W1", "INVALID_ID"],
                    },
                    {
                        "question": "Idea 3: Bad Idea",
                        "rationale": "Rationale 3",
                        "method": "Method 3",
                        "data_sources": ["Data 3"],
                        "risks": ["Risk 3"],
                        "supporting_paper_ids": ["UNKNOWN_X"],
                    },
                ]
            }
        elif call_count == 2:  # retry for idea 2
            return {
                "question": "Idea 2: Hybrid QML Fixed",
                "rationale": "Rationale 2 fixed",
                "method": "Method 2 fixed",
                "data_sources": ["Data 2"],
                "risks": ["Risk 2"],
                "supporting_paper_ids": ["W1", "W3"],
            }
        else:  # retry for idea 3 (remains invalid)
            return {
                "question": "Idea 3: Bad Idea",
                "rationale": "Rationale 3",
                "method": "Method 3",
                "data_sources": ["Data 3"],
                "risks": ["Risk 3"],
                "supporting_paper_ids": ["UNKNOWN_Y"],
            }

    with patch("app.services.llm.complete_json", side_effect=mock_complete_json):
        with patch("app.services.llm.get_settings") as mock_settings:
            mock_settings.return_value.llm_provider = "openai"
            results = ideas.generate_ideas_for_gap(test_db, ds.id, gap.id)

    # Idea 1 (valid) and Idea 2 (fixed on retry) must be saved; Idea 3 (failed retry) discarded
    assert len(results) == 2
    assert results[0].question == "Idea 1: Quantum ML"
    assert json.loads(results[0].supporting_paper_ids_json) == ["W1", "W2"]
    assert results[1].question == "Idea 2: Hybrid QML Fixed"
    assert json.loads(results[1].supporting_paper_ids_json) == ["W1", "W3"]


def test_overlap_with_own_abstract_scores_high(test_db: Session):
    """Pasting a paper's own abstract into Overlap Check must score high with that paper first."""
    ds = Dataset(name="Test DS", query="test", year_from=2020, year_to=2024, max_papers=50)
    test_db.add(ds)
    test_db.flush()

    abstract_target = (
        "We propose a novel variational quantum eigensolver using parameterized quantum circuits "
        "for molecular ground state energy estimation with error mitigation."
    )
    abstract_other = (
        "A comprehensive survey of agricultural robot navigation in unstructured crop field environments."
    )

    p1 = Paper(id="W_TARGET", title="Target Paper on VQE", abstract=abstract_target, cited_by_count=100)
    p2 = Paper(id="W_OTHER", title="Agricultural Robotics", abstract=abstract_other, cited_by_count=10)
    test_db.add_all([p1, p2])
    test_db.flush()

    dp1 = DatasetPaper(dataset_id=ds.id, paper_id="W_TARGET", row_index=0)
    dp2 = DatasetPaper(dataset_id=ds.id, paper_id="W_OTHER", row_index=1)
    test_db.add_all([dp1, dp2])
    test_db.commit()

    # Create dummy embeddings for the 2 papers
    v1 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    v2 = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    mock_vectors = np.stack([v1, v2])

    # When embedding the abstract_target text, return a vector identical to v1
    def mock_embed_texts(texts, **kwargs):
        return np.array([[1.0, 0.0, 0.0]], dtype=np.float32)

    with patch("app.services.embedding.load_dataset_embeddings", return_value=mock_vectors):
        with patch("app.services.embedding.embed_texts", side_effect=mock_embed_texts):
            result = overlap.check_overlap(test_db, ds.id, text=abstract_target, live=False)

    assert result["level"] == "high"
    assert result["max_similarity"] >= 0.99
    assert len(result["papers"]) == 2
    # The target paper must rank first
    assert result["papers"][0]["id"] == "W_TARGET"
    assert result["papers"][0]["level"] == "high"


def test_llm_not_configured_returns_409(client: TestClient, test_db: Session, monkeypatch: pytest.MonkeyPatch):
    """When LLM_PROVIDER=none, POST ideas and overlap-explanation return HTTP 409."""
    from app.config import get_settings
    monkeypatch.setenv("LLM_PROVIDER", "none")
    get_settings.cache_clear()
    ds = Dataset(name="Test DS", query="test", year_from=2020, year_to=2024, max_papers=50)
    test_db.add(ds)
    test_db.commit()

    # 1. POST /api/datasets/{id}/ideas returns 409
    res_ideas = client.post(f"/api/datasets/{ds.id}/ideas", json={"gap_id": 1})
    assert res_ideas.status_code == 409
    data = res_ideas.json()
    assert "LLM not configured" in (data.get("message") or data.get("detail", {}).get("message", ""))

    # 2. POST /api/datasets/{id}/overlap-explanation returns 409
    res_expl = client.post(f"/api/datasets/{ds.id}/overlap-explanation", json={"text": "A new idea", "live": False})
    assert res_expl.status_code == 409
    data_expl = res_expl.json()
    assert "LLM not configured" in (data_expl.get("message") or data_expl.get("detail", {}).get("message", ""))
