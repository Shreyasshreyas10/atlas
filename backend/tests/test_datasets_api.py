"""Tests for /api/datasets API endpoints."""

import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Dataset, DatasetPaper, Paper
from app.services import pipeline


def _get_test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    return session_factory, override_get_db


def test_create_dataset_starts_pipeline(monkeypatch) -> None:
    session_factory, override_get_db = _get_test_db()
    app.dependency_overrides[get_db] = override_get_db

    started = []
    from app.routers import datasets
    monkeypatch.setattr(datasets, "start_pipeline", lambda ds_id: started.append(ds_id))

    client = TestClient(app)
    payload = {
        "name": "Federated Learning Study",
        "query": "federated learning",
        "year_from": 2019,
        "year_to": 2025,
        "max_papers": 500,
        "sources": ["openalex"],
    }
    resp = client.post("/api/datasets", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Federated Learning Study"
    assert data["query"] == "federated learning"
    assert data["max_papers"] == 500
    assert data["status"] == "queued"
    assert len(started) == 1
    assert started[0] == data["id"]
    app.dependency_overrides.clear()


def test_create_dataset_validation() -> None:
    session_factory, override_get_db = _get_test_db()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    # Invalid year order
    resp = client.post(
        "/api/datasets",
        json={
            "name": "Invalid Years",
            "query": "test",
            "year_from": 2025,
            "year_to": 2019,
            "max_papers": 100,
            "sources": ["openalex"],
        },
    )
    assert resp.status_code == 422

    # Empty sources
    resp = client.post(
        "/api/datasets",
        json={
            "name": "No Sources",
            "query": "test",
            "year_from": 2020,
            "year_to": 2022,
            "max_papers": 100,
            "sources": [],
        },
    )
    assert resp.status_code == 422
    app.dependency_overrides.clear()


def test_dataset_crud_and_status() -> None:
    session_factory, override_get_db = _get_test_db()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    db = session_factory()
    ds = Dataset(
        name="DS1",
        query="query1",
        year_from=2020,
        year_to=2022,
        max_papers=100,
        sources_json=json.dumps(["openalex"]),
        status="done",
        stage="done",
        progress=100,
        params_json=json.dumps({"stats": {"fetched": 100, "kept": 90, "dropped_no_abstract": 5, "dropped_duplicates": 5}}),
    )
    db.add(ds)
    db.commit()
    ds_id = ds.id
    db.close()

    # List datasets
    resp = client.get("/api/datasets")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 1
    assert items[0]["id"] == ds_id
    assert items[0]["stats"]["kept"] == 90

    # Get single dataset
    resp = client.get(f"/api/datasets/{ds_id}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "DS1"

    # Status endpoint
    resp = client.get(f"/api/datasets/{ds_id}/status")
    assert resp.status_code == 200
    status_data = resp.json()
    assert status_data["status"] == "done"
    assert status_data["progress"] == 100
    assert status_data["stats"]["kept"] == 90

    # 404 for unknown dataset
    resp = client.get("/api/datasets/999999")
    assert resp.status_code == 404
    assert resp.json()["error"] == "not_found"

    # Delete dataset
    resp = client.delete(f"/api/datasets/{ds_id}")
    assert resp.status_code == 204

    resp = client.get(f"/api/datasets/{ds_id}")
    assert resp.status_code == 404
    app.dependency_overrides.clear()


def test_list_dataset_papers() -> None:
    session_factory, override_get_db = _get_test_db()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    db = session_factory()
    ds = Dataset(
        name="Papers Test",
        query="test",
        year_from=2020,
        year_to=2023,
        max_papers=50,
        sources_json="[]",
        status="done",
    )
    db.add(ds)
    db.commit()

    p1 = Paper(
        id="W1",
        title="Alpha Learning",
        abstract="Comprehensive abstract on alpha models.",
        year=2021,
        cited_by_count=100,
        source="openalex",
    )
    p2 = Paper(
        id="W2",
        title="Beta Architecture",
        abstract="Novel deep beta architecture for networks.",
        year=2023,
        cited_by_count=20,
        source="arxiv",
    )
    db.add_all([p1, p2])
    db.flush()

    db.add(DatasetPaper(dataset_id=ds.id, paper_id="W1", row_index=0))
    db.add(DatasetPaper(dataset_id=ds.id, paper_id="W2", row_index=1))
    db.commit()
    ds_id = ds.id
    db.close()

    # Default sort cited_by_count desc
    resp = client.get(f"/api/datasets/{ds_id}/papers")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 2
    assert body["items"][0]["id"] == "W1"

    # Sort year desc
    resp = client.get(f"/api/datasets/{ds_id}/papers?sort=year")
    assert resp.status_code == 200
    assert resp.json()["items"][0]["id"] == "W2"

    # Sort title asc
    resp = client.get(f"/api/datasets/{ds_id}/papers?sort=title")
    assert resp.status_code == 200
    assert resp.json()["items"][0]["id"] == "W1"

    # Search filter q
    resp = client.get(f"/api/datasets/{ds_id}/papers?q=beta")
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["id"] == "W2"

    # Pagination page_size=1
    resp = client.get(f"/api/datasets/{ds_id}/papers?page=1&page_size=1")
    assert resp.status_code == 200
    app.dependency_overrides.clear()


def test_get_dataset_map() -> None:
    from app.models import Cluster

    session_factory, override_get_db = _get_test_db()
    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    db = session_factory()
    ds = Dataset(
        name="Map Test",
        query="test",
        year_from=2020,
        year_to=2023,
        max_papers=50,
        sources_json="[]",
        status="done",
    )
    db.add(ds)
    db.commit()

    c1 = Cluster(
        dataset_id=ds.id,
        idx=0,
        label="Federated Optimization",
        summary="Summary of federated optimization.",
        size=10,
        keywords_json=json.dumps(["federated", "optimization"]),
        centroid_json=json.dumps([0.1, 0.2]),
        x=1.5,
        y=-0.5,
        yearly_counts_json=json.dumps({"2021": 5, "2022": 5}),
        trend_label="steady",
        relative_slope=0.02,
    )
    db.add(c1)
    db.commit()

    p1 = Paper(
        id="W1",
        title="FL Paper",
        abstract="Abstract of FL.",
        year=2021,
        cited_by_count=50,
        source="openalex",
    )
    db.add(p1)
    db.commit()

    db.add(
        DatasetPaper(
            dataset_id=ds.id,
            paper_id="W1",
            row_index=0,
            x=1.5,
            y=-0.5,
            cluster_id=c1.id,
        )
    )
    db.commit()
    ds_id = ds.id
    c1_id = c1.id
    db.close()

    resp = client.get(f"/api/datasets/{ds_id}/map")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["clusters"]) == 1
    assert data["clusters"][0]["label"] == "Federated Optimization"
    assert data["clusters"][0]["idx"] == 0
    assert len(data["papers"]) == 1
    assert data["papers"][0]["title"] == "FL Paper"
    assert data["papers"][0]["x"] == 1.5
    assert data["papers"][0]["cluster_id"] == c1_id

    app.dependency_overrides.clear()

