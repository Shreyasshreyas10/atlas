"""Tests for cluster trend calculation per SPEC 6.7."""

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Cluster, Dataset, DatasetPaper, Paper
from app.services import trends
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_db


def test_trend_rising() -> None:
    """Synthetic series with strong positive slope resulting in relative_slope >= 0.10."""
    # 5 consecutive years with rising share: mean is 0.12, slope is 0.02, rel_slope = 0.02 / 0.12 ~ 0.1667 >= 0.10
    shares = [0.08, 0.10, 0.12, 0.14, 0.16]
    rel_slope, label = trends.compute_series_trend(shares, rising_threshold=0.10, fading_threshold=-0.10)
    assert label == "rising"
    assert rel_slope is not None
    assert rel_slope >= 0.10


def test_trend_steady() -> None:
    """Synthetic series with near-zero slope resulting in 'steady'."""
    shares = [0.15, 0.15, 0.15, 0.15, 0.15]
    rel_slope, label = trends.compute_series_trend(shares, rising_threshold=0.10, fading_threshold=-0.10)
    assert label == "steady"
    assert rel_slope == 0.0


def test_trend_fading() -> None:
    """Synthetic series with negative slope resulting in relative_slope <= -0.10."""
    # 5 consecutive years with fading share: mean is 0.16, slope is -0.02, rel_slope = -0.02 / 0.16 = -0.125 <= -0.10
    shares = [0.20, 0.18, 0.16, 0.14, 0.12]
    rel_slope, label = trends.compute_series_trend(shares, rising_threshold=0.10, fading_threshold=-0.10)
    assert label == "fading"
    assert rel_slope is not None
    assert rel_slope <= -0.10


def test_trend_insufficient_fewer_than_3_years() -> None:
    """Synthetic series with fewer than 3 years of data or 0 mean share."""
    # Only 2 years of data
    rel_slope, label = trends.compute_series_trend([0.10, 0.20])
    assert label == "insufficient"
    assert rel_slope is None

    # 5-year window with 3 missing years (only 2 valid points)
    rel_slope, label = trends.compute_series_trend([None, 0.10, None, 0.15, None])
    assert label == "insufficient"
    assert rel_slope is None

    # Zero share across all years
    rel_slope, label = trends.compute_series_trend([0.0, 0.0, 0.0, 0.0, 0.0])
    assert label == "insufficient"
    assert rel_slope is None


def test_current_partial_year_excluded() -> None:
    """Verify that papers from current year (e.g. 2026) are excluded from trends."""
    current_year = 2026
    papers = [
        {"year": 2026, "cluster_id": 1},  # Partial year, must be excluded
        {"year": 2026, "cluster_id": 1},
        {"year": 2025, "cluster_id": 1},
        {"year": 2024, "cluster_id": 1},
        {"year": 2023, "cluster_id": 1},
        {"year": 2022, "cluster_id": 1},
        {"year": 2021, "cluster_id": 1},
    ]
    res = trends.compute_dataset_trends(papers, cluster_ids=[1], current_year=current_year)
    assert res["current_year_excluded"] == 2026
    assert 2026 not in res["years"]
    assert res["years"][-1] == 2025
    assert len(res["years"]) == 10
    # 2026 should not be counted in yearly_totals or cluster counts
    assert "2026" not in res["yearly_totals"]
    assert "2026" not in res["cluster_trends"][1]["yearly_counts"]


def test_get_dataset_trends_api() -> None:
    """Verify GET /api/datasets/{id}/trends returns complete dataset trends."""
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

    app.dependency_overrides[get_db] = override_get_db

    db = session_factory()
    ds = Dataset(
        name="Trends Test Dataset",
        query="privacy",
        year_from=2020,
        year_to=2025,
        max_papers=50,
        sources_json=json.dumps(["openalex"]),
        status="done",
        stage="done",
        progress=100,
    )
    db.add(ds)
    db.commit()

    cluster = Cluster(
        dataset_id=ds.id,
        idx=0,
        label="differential privacy",
        summary="DP mechanisms",
        size=5,
        keywords_json=json.dumps(["differential", "privacy"]),
        centroid_json="[0.0, 0.0]",
        x=1.0,
        y=1.0,
    )
    db.add(cluster)
    db.commit()

    # Add papers
    for i, yr in enumerate([2021, 2022, 2023, 2024, 2025]):
        p = Paper(id=f"P_{i}", title=f"Paper {i}", abstract="Abstract " * 25, year=yr)
        db.add(p)
        db.add(DatasetPaper(dataset_id=ds.id, paper_id=p.id, row_index=i, cluster_id=cluster.id))
    db.commit()
    dataset_id = ds.id
    db.close()

    client = TestClient(app)
    resp = client.get(f"/api/datasets/{dataset_id}/trends")
    assert resp.status_code == 200
    data = resp.json()
    assert data["dataset_id"] == ds.id
    assert len(data["clusters"]) == 1
    c_out = data["clusters"][0]
    assert c_out["label"] == "differential privacy"
    assert c_out["trend_label"] in ["rising", "steady", "fading", "insufficient"]
    assert "yearly_counts" in c_out
    assert "yearly_shares" in c_out

    app.dependency_overrides.clear()
