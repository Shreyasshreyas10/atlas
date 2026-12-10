"""Tests for evaluation/backdate.py logic."""

import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Cluster, Dataset, Gap
from evaluation.backdate import (
    count_future_pair_hits,
    format_markdown_table,
    get_top_gaps_with_clusters,
    sample_random_eligible_pairs,
)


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


def test_count_future_pair_hits():
    # Centroid A along [1, 0, 0], Centroid B along [0, 1, 0]
    cent_a = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    cent_b = np.array([0.0, 1.0, 0.0], dtype=np.float32)

    # Future papers:
    # 1: Diagonal [1/sqrt(2), 1/sqrt(2), 0] -> dot with A ~0.707, dot with B ~0.707 (Hit)
    # 2: Along A [1, 0, 0] -> dot with A = 1.0, dot with B = 0.0 (Miss)
    # 3: Along Z [0, 0, 1] -> dot with A = 0.0, dot with B = 0.0 (Miss)
    p1 = np.array([1.0 / np.sqrt(2), 1.0 / np.sqrt(2), 0.0], dtype=np.float32)
    p2 = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    p3 = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    future_embeddings = np.array([p1, p2, p3], dtype=np.float32)

    hits = count_future_pair_hits(future_embeddings, cent_a, cent_b, threshold=0.25)
    assert hits == 1

    # Empty embeddings edge case
    empty_hits = count_future_pair_hits(np.zeros((0, 3), dtype=np.float32), cent_a, cent_b, threshold=0.25)
    assert empty_hits == 0


def test_sample_random_eligible_pairs_and_top_gaps(test_db):
    ds = Dataset(
        name="Eval Test Dataset",
        query="test query",
        year_from=2018,
        year_to=2022,
        status="done",
    )
    test_db.add(ds)
    test_db.commit()
    test_db.refresh(ds)

    c1 = Cluster(
        dataset_id=ds.id,
        idx=0,
        label="Federated Optimization",
        size=45,
        trend_label="rising",
        centroid_json="[1.0, 0.0, 0.0]",
    )
    c2 = Cluster(
        dataset_id=ds.id,
        idx=1,
        label="Differential Privacy",
        size=50,
        trend_label="steady",
        centroid_json="[0.0, 1.0, 0.0]",
    )
    c3 = Cluster(
        dataset_id=ds.id,
        idx=2,
        label="Edge Computing",
        size=35,
        trend_label="steady",
        centroid_json="[0.0, 0.0, 1.0]",
    )
    c4 = Cluster(
        dataset_id=ds.id,
        idx=3,
        label="Legacy Networks",
        size=15,
        trend_label="fading",
        centroid_json="[0.5, 0.5, 0.0]",
    )
    test_db.add_all([c1, c2, c3, c4])
    test_db.commit()

    gap = Gap(
        dataset_id=ds.id,
        cluster_a=c1.id,
        cluster_b=c2.id,
        score=4.5,
        observed=1,
        expected=5.0,
        similarity=0.45,
    )
    test_db.add(gap)
    test_db.commit()

    # Verify top gaps extraction
    top_gaps = get_top_gaps_with_clusters(test_db, ds.id, limit=5)
    assert len(top_gaps) == 1
    assert top_gaps[0]["cluster_a"].id == c1.id
    assert top_gaps[0]["cluster_b"].id == c2.id
    assert top_gaps[0]["score"] == 4.5

    # Verify random eligible pair sampling excludes existing gaps and fading/small clusters
    exclude = {(min(c1.id, c2.id), max(c1.id, c2.id))}
    sampled = sample_random_eligible_pairs(test_db, ds.id, exclude, count=5, seed=42)
    assert len(sampled) >= 1
    for pair in sampled:
        pair_key = (min(pair["cluster_a"].id, pair["cluster_b"].id), max(pair["cluster_a"].id, pair["cluster_b"].id))
        assert pair_key not in exclude


def test_format_markdown_table():
    sample_eval = {
        "query": "federated learning",
        "cutoff": 2022,
        "future_period": "2023-2024",
        "historical_papers": 500,
        "future_papers_count": 120,
        "threshold": 0.25,
        "gaps": [
            {
                "gap_id": 1,
                "cluster_a": "Optimization",
                "cluster_b": "Privacy",
                "score": 3.75,
                "hits": 8,
            }
        ],
        "random_pairs": [
            {
                "cluster_a": "Optimization",
                "cluster_b": "Edge",
                "hits": 2,
            }
        ],
    }

    md = format_markdown_table(sample_eval)
    assert "# ATLAS Backdate Evaluation" in md
    assert "Optimization x Privacy" in md
    assert "3.75" in md
    assert "8" in md
    assert "4.00x" in md
    assert "Overall Convergence Lift Ratio" in md
