"""Tests for research gap identification per SPEC 6.8."""

import json
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Cluster, Dataset, DatasetPaper, Paper
from app.services import gaps
from fastapi.testclient import TestClient


def test_planted_gap_ranks_first() -> None:
    """A synthetic membership matrix with one planted gap must rank first per SPEC 6.8."""
    # 4 clusters: C0, C1, C2, C3
    # Pair (C0, C1) is planted to have:
    # - E = 50 * 50 / 200 = 12.5
    # - O = 0 (zero co-occurring papers)
    # - Both active/recent (recent_0=40, recent_1=40)
    # - Similarity = 0.50 (in [0.25, 0.80])
    clusters = [
        {
            "id": 100,
            "idx": 0,
            "label": "Cluster 0",
            "size": 50,
            "trend_label": "rising",
            "centroid": [1.0, 0.0, 0.0, 0.0],
        },
        {
            "id": 101,
            "idx": 1,
            "label": "Cluster 1",
            "size": 50,
            "trend_label": "rising",
            "centroid": [0.5, 0.866, 0.0, 0.0],
        },
        {
            "id": 102,
            "idx": 2,
            "label": "Cluster 2",
            "size": 50,
            "trend_label": "steady",
            "centroid": [0.5, 0.0, 0.866, 0.0],
        },
        {
            "id": 103,
            "idx": 3,
            "label": "Cluster 3",
            "size": 50,
            "trend_label": "steady",
            "centroid": [0.5, 0.0, 0.0, 0.866],
        },
    ]

    total_papers = 200
    current_year = 2026
    # Recent years: 2023, 2024, 2025
    recent_yr = 2024
    old_yr = 2018

    paper_records = []

    # C0 papers: 50 papers (40 recent)
    for i in range(50):
        paper_records.append({
            "id": f"P_C0_{i}",
            "title": f"Paper C0 {i}",
            "year": recent_yr if i < 40 else old_yr,
            "cited_by_count": 10 + i,
            "cluster_id": 100,
            "memberships": {100: 0.85},
        })

    # C1 papers: 50 papers (40 recent)
    # None of these have membership in C0 -> O(C0, C1) = 0!
    for i in range(50):
        paper_records.append({
            "id": f"P_C1_{i}",
            "title": f"Paper C1 {i}",
            "year": recent_yr if i < 40 else old_yr,
            "cited_by_count": 10 + i,
            "cluster_id": 101,
            "memberships": {101: 0.85},
        })

    # C2 papers: 50 papers
    # High overlap with C3 (observed = 25 >= expected)
    for i in range(50):
        mems = {102: 0.85}
        if i < 25:
            mems[103] = 0.50
        paper_records.append({
            "id": f"P_C2_{i}",
            "title": f"Paper C2 {i}",
            "year": old_yr,
            "cited_by_count": 5,
            "cluster_id": 102,
            "memberships": mems,
        })

    # C3 papers: remaining 50 papers
    for i in range(50):
        paper_records.append({
            "id": f"P_C3_{i}",
            "title": f"Paper C3 {i}",
            "year": old_yr,
            "cited_by_count": 5,
            "cluster_id": 103,
            "memberships": {103: 0.85},
        })

    result_gaps = gaps.find_gaps(
        clusters=clusters,
        paper_records=paper_records,
        total_papers=total_papers,
        current_year=current_year,
    )

    assert len(result_gaps) > 0, "Expected at least one gap candidate"
    top_gap = result_gaps[0]

    # Planted pair (100, 101) must rank first!
    planted_pair = {100, 101}
    assert {top_gap["cluster_a"], top_gap["cluster_b"]} == planted_pair
    assert top_gap["observed"] == 0.0
    assert top_gap["expected"] == 12.5
    assert top_gap["score"] > 0
    assert "explanation" in top_gap["evidence"]
    assert "Cluster 0 and Cluster 1" in top_gap["evidence"]["explanation"]


def test_small_or_fading_clusters_excluded() -> None:
    """Verify that fading clusters or clusters with size < 30 are excluded."""
    clusters = [
        {
            "id": 1,
            "idx": 0,
            "label": "Small Cluster",
            "size": 25,  # < 30: must be excluded
            "trend_label": "rising",
            "centroid": [1.0, 0.0],
        },
        {
            "id": 2,
            "idx": 1,
            "label": "Fading Cluster",
            "size": 45,  # >= 30, but fading: must be excluded
            "trend_label": "fading",
            "centroid": [1.0, 0.0],
        },
        {
            "id": 3,
            "idx": 2,
            "label": "Eligible A",
            "size": 40,
            "trend_label": "rising",
            "centroid": [1.0, 0.0],
        },
        {
            "id": 4,
            "idx": 3,
            "label": "Eligible B",
            "size": 40,
            "trend_label": "steady",
            "centroid": [0.6, 0.8],  # sim ~ 0.60 in [0.25, 0.80]
        },
    ]

    paper_records = [
        {"id": f"P3_{i}", "title": f"P3 {i}", "year": 2024, "cluster_id": 3, "memberships": {3: 0.8}}
        for i in range(40)
    ] + [
        {"id": f"P4_{i}", "title": f"P4 {i}", "year": 2024, "cluster_id": 4, "memberships": {4: 0.8}}
        for i in range(40)
    ]

    result = gaps.find_gaps(
        clusters=clusters,
        paper_records=paper_records,
        total_papers=80,
    )

    # Only pair (3, 4) should be eligible
    for g in result:
        assert g["cluster_a"] not in (1, 2)
        assert g["cluster_b"] not in (1, 2)
        assert {g["cluster_a"], g["cluster_b"]} == {3, 4}


def test_similarity_bounds_enforced() -> None:
    """Verify that pairs outside [0.25, 0.80] centroid similarity are excluded."""
    # Orthogonal clusters: sim = 0.0 < 0.25
    c_ortho = [
        {"id": 1, "idx": 0, "label": "A", "size": 35, "trend_label": "steady", "centroid": [1.0, 0.0]},
        {"id": 2, "idx": 1, "label": "B", "size": 35, "trend_label": "steady", "centroid": [0.0, 1.0]},
    ]
    # Identical clusters: sim = 1.0 > 0.80
    c_ident = [
        {"id": 3, "idx": 2, "label": "C", "size": 35, "trend_label": "steady", "centroid": [1.0, 0.0]},
        {"id": 4, "idx": 3, "label": "D", "size": 35, "trend_label": "steady", "centroid": [1.0, 0.0]},
    ]
    dummy_papers = [
        {"id": f"P_{i}", "title": f"P {i}", "year": 2024, "cluster_id": 1, "memberships": {1: 0.8, 2: 0.8, 3: 0.8, 4: 0.8}}
        for i in range(70)
    ]

    assert len(gaps.find_gaps(c_ortho, dummy_papers, 70)) == 0
    assert len(gaps.find_gaps(c_ident, dummy_papers, 70)) == 0


def test_get_dataset_gaps_api() -> None:
    """Verify GET /api/datasets/{id}/gaps returns formatted gaps with disclaimer."""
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
        name="Gap Analysis Test",
        query="federated learning",
        year_from=2020,
        year_to=2025,
        max_papers=100,
        sources_json=json.dumps(["openalex"]),
        status="done",
        stage="done",
        progress=100,
    )
    db.add(ds)
    db.commit()
    dataset_id = ds.id

    c1 = Cluster(
        dataset_id=dataset_id,
        idx=0,
        label="Federated Optimization",
        summary="Local SGD",
        size=35,
        keywords_json=json.dumps(["federated", "sgd"]),
        centroid_json="[1.0, 0.0, 0.0]",
        x=1.0,
        y=1.0,
        trend_label="rising",
    )
    c2 = Cluster(
        dataset_id=dataset_id,
        idx=1,
        label="Differential Privacy",
        summary="DP noise injection",
        size=35,
        keywords_json=json.dumps(["privacy", "laplace"]),
        centroid_json="[0.5, 0.866, 0.0]",
        x=2.0,
        y=2.0,
        trend_label="rising",
    )
    db.add_all([c1, c2])
    db.commit()

    # Add papers
    for i in range(70):
        cid = c1.id if i < 35 else c2.id
        p = Paper(id=f"P_{i}", title=f"Paper {i}", abstract="Abstract " * 25, year=2024, cited_by_count=i)
        db.add(p)
        db.add(DatasetPaper(
            dataset_id=dataset_id,
            paper_id=p.id,
            row_index=i,
            cluster_id=cid,
            memberships_json=json.dumps([[cid, 0.85]]),
        ))
    db.commit()
    db.close()

    client = TestClient(app)
    resp = client.get(f"/api/datasets/{dataset_id}/gaps")
    assert resp.status_code == 200
    data = resp.json()

    assert data["dataset_id"] == dataset_id
    assert "disclaimer" in data
    assert "embedding similarity" in data["disclaimer"]
    assert len(data["items"]) > 0

    gap = data["items"][0]
    assert gap["observed"] == 0.0
    assert gap["expected"] > 0
    assert "explanation" in gap["evidence"]
    assert "bridge_papers" in gap["evidence"]

    app.dependency_overrides.clear()
