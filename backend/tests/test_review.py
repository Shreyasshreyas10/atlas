"""Tests for Stage 6: Literature review, tag validator, reference formatting, and PDF export."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Dataset, DatasetPaper, Paper, Review
from app.services import pdf, review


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


def test_tag_validator_removes_unknown_tags():
    """Verify that validate_and_clean_tags strips unknown [P#] tags and preserves valid ones."""
    valid_tags = {1, 2, 3}  # P1, P2, P3 are valid

    raw_text = (
        "Recent progress in quantum algorithms [P1] demonstrates quadratic speedups. "
        "However, error mitigation remains challenging [P99] and requires hybrid classical circuits [P2]. "
        "Nonexistent works [P0] and [P45] are also mentioned with [P3]."
    )

    cleaned = review.validate_and_clean_tags(raw_text, valid_tags)

    # Valid tags must remain
    assert "[P1]" in cleaned
    assert "[P2]" in cleaned
    assert "[P3]" in cleaned

    # Unknown tags must be removed
    assert "[P99]" not in cleaned
    assert "[P0]" not in cleaned
    assert "[P45]" not in cleaned


def test_reference_formatting_and_code_built():
    """Verify that reference formatting builds standard academic citation strings from DB models."""
    paper = Paper(
        id="W123456",
        title="Attention Is All You Need",
        abstract="The dominant sequence transduction models are based on complex recurrent or convolutional neural networks...",
        year=2017,
        venue="NeurIPS",
        doi="10.5555/3295222.3295349",
        url="https://arxiv.org/abs/1706.03762",
        cited_by_count=120000,
        authors_json=json.dumps(["Ashish Vaswani", "Noam Shazeer", "Niki Parmar", "Jakob Uszkoreit"]),
    )

    formatted = review.format_reference_string(paper, tag_number=1)

    # Formatted reference must have tag, authors, year, title, venue, and DOI/URL
    assert formatted.startswith("[P1] Ashish Vaswani et al. (2017). Attention Is All You Need. <i>NeurIPS</i>.")
    assert "https://doi.org/10.5555/3295222.3295349" in formatted

    refs = review.build_references_list([paper])
    assert len(refs) == 1
    assert refs[0]["tag"] == "P1"
    assert refs[0]["paper_id"] == "W123456"
    assert refs[0]["year"] == 2017
    assert refs[0]["formatted"] == formatted


def test_paragraph_coverage_rule():
    """Verify paragraph citation coverage calculation and the >= 80% rule."""
    valid_tags = {1, 2, 3}

    # Text with 5 substantive paragraphs: 4 have citations (80%), 1 does not
    text_80_percent = (
        "## Introduction\n\n"
        "Paragraph 1 discussing foundational advances [P1] in machine learning.\n\n"
        "Paragraph 2 exploring variational optimization techniques [P2].\n\n"
        "Paragraph 3 addressing continuous control environments [P3].\n\n"
        "Paragraph 4 with combined comparative perspectives [P1] [P2].\n\n"
        "Paragraph 5 concluding with general remarks about computational feasibility.\n\n"
        "## References\n\n[P1] Paper 1\n[P2] Paper 2\n"
    )

    coverage_80 = review.calculate_paragraph_citation_coverage(text_80_percent, valid_tags)
    assert coverage_80 == 0.80  # 4/5 = 0.80

    # Text with 5 paragraphs: only 2 have citations (40% < 80%)
    text_40_percent = (
        "## Introduction\n\n"
        "Paragraph 1 discussing foundational advances [P1] in machine learning.\n\n"
        "Paragraph 2 exploring variational optimization techniques without citations.\n\n"
        "Paragraph 3 addressing continuous control environments without citations.\n\n"
        "Paragraph 4 with combined comparative perspectives [P2].\n\n"
        "Paragraph 5 concluding with general remarks about computational feasibility.\n\n"
    )

    coverage_40 = review.calculate_paragraph_citation_coverage(text_40_percent, valid_tags)
    assert coverage_40 == 0.40  # 2/5 = 0.40


def test_literature_review_regeneration_on_low_coverage(test_db: Session):
    """If initial coverage is < 80%, system regenerates once with citation reminder."""
    ds = Dataset(name="Test Dataset", query="quantum", year_from=2020, year_to=2024, max_papers=10)
    test_db.add(ds)
    test_db.flush()

    papers = []
    for i in range(1, 4):
        p = Paper(
            id=f"W{i}",
            title=f"Quantum Paper {i}",
            abstract=f"Abstract of quantum paper {i}...",
            year=2020 + i,
            cited_by_count=50 - i,
            authors_json=json.dumps([f"Author {i}"]),
        )
        papers.append(p)
    test_db.add_all(papers)
    test_db.flush()

    for idx, p in enumerate(papers):
        test_db.add(DatasetPaper(dataset_id=ds.id, paper_id=p.id, row_index=idx))
    test_db.commit()

    call_count = 0

    def mock_complete_json(system, user, schema_hint="", client=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # Low coverage draft (only 1 out of 3 paragraphs has citations)
            return {
                "title": "Quantum Synthesis",
                "markdown": (
                    "## Background\n\n"
                    "First paragraph has a citation [P1].\n\n"
                    "Second paragraph is completely uncited.\n\n"
                    "Third paragraph is also completely uncited."
                ),
            }
        else:
            # Regenerated draft has thorough citations (all paragraphs cited)
            return {
                "title": "Quantum Synthesis Improved",
                "markdown": (
                    "## Background\n\n"
                    "First paragraph has a citation [P1].\n\n"
                    "Second paragraph now cites supporting work [P2].\n\n"
                    "Third paragraph now cites final work [P3]."
                ),
            }

    with patch("app.services.llm.complete_json", side_effect=mock_complete_json):
        rev = review.generate_literature_review(test_db, ds.id)

    # Regeneration must have been triggered
    assert call_count == 2
    assert "[P1]" in rev.markdown
    assert "[P2]" in rev.markdown
    assert "[P3]" in rev.markdown
    assert "## References" in rev.markdown
    assert "[P1] Author 1" in rev.markdown


def test_pdf_export_generation():
    """Verify that reportlab generates valid PDF bytes starting with %PDF-."""
    title = "Literature Review: Quantum Machine Learning"
    markdown_content = (
        "## Introduction & Problem Landscape\n\n"
        "Quantum algorithms [P1] offer superpolynomial speedups for structured linear algebra.\n\n"
        "## Core Methodologies\n\n"
        "Parameterized quantum circuits [P2] mitigate barren plateaus under local cost functions."
    )
    references = [
        {
            "tag": "P1",
            "paper_id": "W1",
            "title": "Quantum Speedups",
            "authors": ["Alice Smith", "Bob Jones"],
            "year": 2021,
            "venue": "Nature Quantum",
            "formatted": "[P1] Alice Smith & Bob Jones (2021). Quantum Speedups. Nature Quantum.",
        },
        {
            "tag": "P2",
            "paper_id": "W2",
            "title": "Parameterized Circuits",
            "authors": ["Charlie Brown"],
            "year": 2022,
            "venue": "PRX Quantum",
            "formatted": "[P2] Charlie Brown (2022). Parameterized Circuits. PRX Quantum.",
        },
    ]

    pdf_bytes = pdf.build_review_pdf(
        title=title,
        markdown_content=markdown_content,
        references=references,
        metadata={"scope": "Whole dataset", "papers_count": 2},
    )

    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF-")


def test_review_endpoints_api(client: TestClient, test_db: Session, monkeypatch: pytest.MonkeyPatch):
    """Test POST /api/datasets/{id}/review, GET reviews, and GET /api/reviews/{id}.pdf."""
    from app.config import get_settings
    monkeypatch.setenv("LLM_PROVIDER", "none")
    get_settings.cache_clear()
    ds = Dataset(name="Test AI Dataset", query="artificial intelligence", year_from=2020, year_to=2024, max_papers=10)
    test_db.add(ds)
    test_db.flush()

    # 1. When LLM is not configured, POST review returns HTTP 409
    res_409 = client.post(f"/api/datasets/{ds.id}/review", json={"cluster_ids": None, "focus": None})
    assert res_409.status_code == 409
    assert "LLM not configured" in res_409.text

    # 2. Add sample papers and create a Review directly
    p1 = Paper(id="W100", title="Deep Learning Survey", abstract="Survey abstract...", year=2021, cited_by_count=50)
    test_db.add(p1)
    test_db.flush()

    refs = review.build_references_list([p1])
    rev = Review(
        dataset_id=ds.id,
        scope_json=json.dumps({"cluster_ids": [], "focus": ""}),
        markdown="# AI Review\n\nDeep learning advances [P1].\n\n## References\n\n" + refs[0]["formatted"],
        references_json=json.dumps(refs),
    )
    test_db.add(rev)
    test_db.commit()

    # 3. GET /api/datasets/{id}/reviews returns the review
    res_list = client.get(f"/api/datasets/{ds.id}/reviews")
    assert res_list.status_code == 200
    list_data = res_list.json()
    assert list_data["total_reviews"] == 1
    assert list_data["items"][0]["id"] == rev.id
    assert len(list_data["items"][0]["references"]) == 1

    # 4. GET /api/reviews/{id}.pdf returns PDF file stream
    res_pdf = client.get(f"/api/reviews/{rev.id}.pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert "attachment; filename=" in res_pdf.headers["content-disposition"]
    assert res_pdf.content.startswith(b"%PDF-")
