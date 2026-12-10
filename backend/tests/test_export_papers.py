"""Tests for Stage 8: Dataset export/import, paper details, related papers, citing works, and report PDF."""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.db import Base, get_db
from app.main import app
from app.models import (
    Cluster,
    Dataset,
    DatasetPaper,
    Gap,
    Idea,
    Paper,
    Review,
)
from app.services import dataset_pdf, export


@pytest.fixture
def temp_data_dir(monkeypatch):
    temp_dir = tempfile.mkdtemp()
    settings = get_settings()
    monkeypatch.setattr(settings, "data_dir", temp_dir)
    try:
        yield temp_dir
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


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


def test_export_then_import_produces_identical_dataset(test_db: Session, temp_data_dir: str):
    """Verify that export then import produces an identical dataset (same cluster ids and paper counts)."""
    # 1. Setup original dataset
    ds = Dataset(name="Original AI Dataset", query="artificial intelligence", year_from=2020, year_to=2024, max_papers=10)
    test_db.add(ds)
    test_db.flush()

    papers = []
    for i in range(1, 6):
        p = Paper(
            id=f"W_TEST_{i}",
            title=f"Paper {i} Title",
            abstract=f"Abstract for paper {i}...",
            year=2020 + (i % 4),
            cited_by_count=10 * i,
            authors_json=json.dumps([f"Author {i}"]),
            keywords_json=json.dumps([f"kw_{i}"]),
        )
        papers.append(p)
        test_db.add(p)
    test_db.flush()

    c1 = Cluster(
        dataset_id=ds.id, idx=0, label="Machine Learning", summary="ML core", size=3,
        yearly_counts_json=json.dumps({"2021": 1, "2022": 2}), trend_label="rising", relative_slope=0.25,
        x=1.0, y=2.0, centroid_json="[0.1, 0.2]",
    )
    c2 = Cluster(
        dataset_id=ds.id, idx=1, label="Robotics", summary="Robotics systems", size=2,
        yearly_counts_json=json.dumps({"2021": 1, "2023": 1}), trend_label="steady", relative_slope=0.02,
        x=3.0, y=4.0, centroid_json="[0.3, 0.4]",
    )
    test_db.add_all([c1, c2])
    test_db.flush()

    for idx, p in enumerate(papers):
        cid = c1.id if idx < 3 else c2.id
        test_db.add(DatasetPaper(dataset_id=ds.id, paper_id=p.id, row_index=idx, cluster_id=cid, x=float(idx), y=float(idx)))
    test_db.flush()

    gap = Gap(
        dataset_id=ds.id, cluster_a=c1.id, cluster_b=c2.id, score=2.45, observed=0.0, expected=1.5, similarity=0.45,
        evidence_json=json.dumps({"reason": "under-explored"}),
    )
    test_db.add(gap)
    test_db.flush()

    idea = Idea(
        dataset_id=ds.id, gap_id=gap.id, question="How to combine ML with robotics?",
        method="Reinforcement learning", rationale="Novel bridge",
        supporting_paper_ids_json=json.dumps(["W_TEST_1", "W_TEST_4"]),
    )
    test_db.add(idea)

    rev = Review(
        dataset_id=ds.id, scope_json="{}", markdown="# Review\n\nContent [P1].",
        references_json=json.dumps([{"tag": "P1", "title": "Paper 1 Title"}]),
    )
    test_db.add(rev)
    test_db.commit()

    # Create dummy embeddings
    emb_data = np.random.randn(5, 16).astype(np.float32)
    norm = np.linalg.norm(emb_data, axis=1, keepdims=True)
    emb_data = emb_data / norm
    emb_dir = os.path.join(temp_data_dir, "embeddings")
    os.makedirs(emb_dir, exist_ok=True)
    np.save(os.path.join(emb_dir, f"{ds.id}.npy"), emb_data)

    # 2. Export dataset
    bundle = export.export_dataset(test_db, ds.id)
    assert bundle["version"] == "1.0"
    assert len(bundle["papers"]) == 5
    assert len(bundle["clusters"]) == 2
    assert len(bundle["gaps"]) == 1
    assert len(bundle["ideas"]) == 1
    assert len(bundle["reviews"]) == 1
    assert bundle["embeddings_base64"]

    # 3. Import dataset
    imported_ds = export.import_dataset(test_db, bundle, new_name="Imported AI Dataset")
    assert imported_ds.id != ds.id
    assert imported_ds.name == "Imported AI Dataset"

    # Verify paper count
    imp_dps = test_db.query(DatasetPaper).filter(DatasetPaper.dataset_id == imported_ds.id).all()
    assert len(imp_dps) == 5

    # Verify cluster count and properties
    imp_clusters = test_db.query(Cluster).filter(Cluster.dataset_id == imported_ds.id).order_by(Cluster.idx).all()
    assert len(imp_clusters) == 2
    assert imp_clusters[0].label == "Machine Learning"
    assert imp_clusters[0].size == 3
    assert imp_clusters[0].trend_label == "rising"
    assert imp_clusters[1].label == "Robotics"
    assert imp_clusters[1].size == 2

    # Verify gaps
    imp_gaps = test_db.query(Gap).filter(Gap.dataset_id == imported_ds.id).all()
    assert len(imp_gaps) == 1
    assert imp_gaps[0].score == pytest.approx(2.45)
    assert imp_gaps[0].cluster_a == imp_clusters[0].id
    assert imp_gaps[0].cluster_b == imp_clusters[1].id

    # Verify ideas
    imp_ideas = test_db.query(Idea).filter(Idea.dataset_id == imported_ds.id).all()
    assert len(imp_ideas) == 1
    assert imp_ideas[0].gap_id == imp_gaps[0].id

    # Verify embeddings restored identically
    imp_emb_file = os.path.join(temp_data_dir, "embeddings", f"{imported_ds.id}.npy")
    assert os.path.exists(imp_emb_file)
    restored_emb = np.load(imp_emb_file)
    np.testing.assert_allclose(restored_emb, emb_data)


def test_paper_detail_and_related_papers(client: TestClient, test_db: Session, temp_data_dir: str):
    """Verify GET /api/papers/{id} and embedding-based related papers."""
    ds = Dataset(name="Test Dataset", query="deep learning", year_from=2021, year_to=2024, max_papers=5)
    test_db.add(ds)
    test_db.flush()

    papers = []
    for i in range(1, 4):
        p = Paper(
            id=f"W_REL_{i}",
            title=f"Transformer Architecture {i}",
            abstract=f"Abstract {i}...",
            year=2022,
            cited_by_count=50 * i,
            authors_json=json.dumps([f"Author {i}"]),
        )
        papers.append(p)
        test_db.add(p)
    test_db.flush()

    for idx, p in enumerate(papers):
        test_db.add(DatasetPaper(dataset_id=ds.id, paper_id=p.id, row_index=idx))
    test_db.commit()

    # Pre-calculated normalized embeddings where Paper 1 and Paper 2 are very close
    embs = np.array([
        [1.0, 0.0, 0.0],  # Paper 1
        [0.95, 0.31, 0.0], # Paper 2 (high similarity ~0.95 with Paper 1)
        [0.0, 1.0, 0.0],  # Paper 3 (orthogonal to Paper 1)
    ], dtype=np.float32)
    # Unit normalize
    embs = embs / np.linalg.norm(embs, axis=1, keepdims=True)

    emb_dir = os.path.join(temp_data_dir, "embeddings")
    os.makedirs(emb_dir, exist_ok=True)
    np.save(os.path.join(emb_dir, f"{ds.id}.npy"), embs)

    # 1. Detail endpoint
    res_det = client.get(f"/api/papers/{papers[0].id}")
    assert res_det.status_code == 200
    det_json = res_det.json()
    assert det_json["title"] == "Transformer Architecture 1"

    # 2. Related papers endpoint
    res_rel = client.get(f"/api/papers/{papers[0].id}/related?dataset_id={ds.id}&limit=2")
    assert res_rel.status_code == 200
    rel_json = res_rel.json()
    assert len(rel_json) == 2
    # Paper 2 must be ranked first (closest to Paper 1)
    assert rel_json[0]["id"] == "W_REL_2"
    assert rel_json[0]["similarity"] > 0.90
    assert rel_json[1]["id"] == "W_REL_3"


def test_paper_citing_works_endpoint(client: TestClient):
    """Verify POST /api/papers/{id}/citing retrieves citing works."""
    def mock_fetch(params):
        return {
            "results": [
                {
                    "id": "https://openalex.org/W999",
                    "title": "Citing Work On Transformers",
                    "publication_year": 2023,
                    "cited_by_count": 12,
                    "doi": "10.1000/182",
                    "primary_location": {"source": {"display_name": "Nature Machine Intelligence"}},
                    "authorships": [{"author": {"display_name": "Alice Smith"}}],
                }
            ]
        }

    with patch("app.routers.papers._fetch_citing_from_openalex", side_effect=mock_fetch):
        res = client.post("/api/papers/W123/citing?limit=10")
        assert res.status_code == 200
        citing = res.json()
        assert len(citing) == 1
        assert citing[0]["id"] == "W999"
        assert citing[0]["title"] == "Citing Work On Transformers"
        assert citing[0]["cited_by_count"] == 12


def test_dataset_report_pdf_endpoint(client: TestClient, test_db: Session):
    """Verify GET /api/datasets/{id}/report.pdf generates valid PDF with map and trends images."""
    ds = Dataset(name="Robotics Landscape", query="robotics control", year_from=2018, year_to=2024, max_papers=20)
    test_db.add(ds)
    test_db.flush()

    c1 = Cluster(dataset_id=ds.id, idx=0, label="Manipulation", size=10, trend_label="rising", relative_slope=0.15, x=0.0, y=0.0, yearly_counts_json=json.dumps({"2021": 3, "2022": 4, "2023": 5}))
    c2 = Cluster(dataset_id=ds.id, idx=1, label="Locomotion", size=10, trend_label="steady", relative_slope=0.01, x=2.0, y=2.0, yearly_counts_json=json.dumps({"2021": 3, "2022": 3, "2023": 3}))
    test_db.add_all([c1, c2])
    test_db.flush()

    gap = Gap(dataset_id=ds.id, cluster_a=c1.id, cluster_b=c2.id, score=3.1, observed=1.0, expected=4.0, similarity=0.55)
    test_db.add(gap)

    idea = Idea(dataset_id=ds.id, gap_id=gap.id, question="Quadruped manipulation?", method="Tactile RL", rationale="Gap bridge")
    test_db.add(idea)
    test_db.commit()

    res_pdf = client.get(f"/api/datasets/{ds.id}/report.pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF-")
    assert len(res_pdf.content) > 2000
