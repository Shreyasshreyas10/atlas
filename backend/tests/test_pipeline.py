"""Tests for pipeline execution and orchestration."""

import json
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Dataset, DatasetPaper, Paper
from app.services import openalex, pipeline


def _setup_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)
    return session_factory


def test_pipeline_run_success(monkeypatch) -> None:
    session_factory = _setup_db()
    monkeypatch.setattr(pipeline, "SessionLocal", session_factory)

    # Pre-create dataset
    db = session_factory()
    dataset = Dataset(
        name="Test Analysis",
        query="federated learning",
        year_from=2019,
        year_to=2025,
        max_papers=10,
        sources_json=json.dumps(["openalex"]),
        status="queued",
        stage="queued",
        progress=0,
    )
    db.add(dataset)
    db.commit()
    dataset_id = dataset.id
    db.close()

    mock_papers = [
        {
            "id": "W100",
            "title": "Federated Learning Survey",
            "abstract": "This is a comprehensive survey on federated learning " * 5,
            "year": 2021,
            "doi": "10.123/fl.1",
            "url": "https://doi.org/10.123/fl.1",
            "venue": "IEEE",
            "cited_by_count": 50,
            "authors": ["Author A"],
            "keywords": ["federated learning"],
            "primary_topic": "Machine Learning",
            "source": "openalex",
        },
        {
            "id": "W101",
            "title": "Duplicate FL Paper",
            "abstract": "This is a duplicate paper on federated learning " * 5,
            "year": 2021,
            "doi": "10.123/fl.1",  # Same DOI
            "url": "https://doi.org/10.123/fl.1",
            "venue": "IEEE",
            "cited_by_count": 10,
            "authors": ["Author B"],
            "keywords": ["federated learning"],
            "primary_topic": "Machine Learning",
            "source": "openalex",
        },
    ]

    monkeypatch.setattr(
        openalex,
        "collect_papers",
        lambda db, *, query, year_from, year_to, max_papers, on_progress=None: mock_papers,
    )

    pipeline.run_pipeline(dataset_id)

    db = session_factory()
    updated = db.get(Dataset, dataset_id)
    assert updated is not None
    assert updated.status == "done"
    assert updated.stage == "done"
    assert updated.progress == 100
    assert updated.error is None

    params = json.loads(updated.params_json)
    assert "stats" in params
    assert params["stats"]["fetched"] == 2
    assert params["stats"]["kept"] == 1
    assert params["stats"]["dropped_duplicates"] == 1

    papers = db.query(Paper).all()
    assert len(papers) == 1
    assert papers[0].id == "W100"

    links = db.query(DatasetPaper).filter(DatasetPaper.dataset_id == dataset_id).all()
    assert len(links) == 1
    assert links[0].paper_id == "W100"
    assert links[0].row_index == 0
    db.close()


def test_pipeline_run_failure(monkeypatch) -> None:
    session_factory = _setup_db()
    monkeypatch.setattr(pipeline, "SessionLocal", session_factory)

    db = session_factory()
    dataset = Dataset(
        name="Failing Analysis",
        query="broken query",
        year_from=2020,
        year_to=2024,
        max_papers=10,
        sources_json=json.dumps(["openalex"]),
        status="queued",
        stage="queued",
        progress=0,
    )
    db.add(dataset)
    db.commit()
    dataset_id = dataset.id
    db.close()

    def raise_err(*args, **kwargs):
        raise openalex.OpenAlexError("Network unreachable")

    monkeypatch.setattr(openalex, "collect_papers", raise_err)

    pipeline.run_pipeline(dataset_id)

    db = session_factory()
    updated = db.get(Dataset, dataset_id)
    assert updated is not None
    assert updated.status == "failed"
    assert "Network unreachable" in (updated.error or "")
    db.close()
