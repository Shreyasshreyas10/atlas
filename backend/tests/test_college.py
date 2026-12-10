"""Tests for Stage 7: College research view, blind-spots, growth calculation, caching, and PDF."""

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
from app.models import InstitutionReport
from app.services import college, college_pdf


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


def test_blind_spot_rule_on_synthetic_counts():
    """Verify SPEC 6.12 blind spot rule: mark as blind spot if 0 papers or < 10% expected share."""
    # Country has 100,000 total works across subfields
    # Top 3 subfields:
    # S1: 10,000 works (10% national share)
    # S2: 8,000 works (8% national share)
    # S3: 6,000 works (6% national share)
    # S4: 4,000 works (4% national share)
    country_subfields = [
        {"id": "S1", "display_name": "Artificial Intelligence", "count": 10000},
        {"id": "S2", "display_name": "Biomedical Engineering", "count": 8000},
        {"id": "S3", "display_name": "Civil Engineering", "count": 6000},
        {"id": "S4", "display_name": "Materials Science", "count": 4000},
    ]
    # Add dummy subfields 5..30 with count 1000 each (26,000 total)
    for i in range(5, 31):
        country_subfields.append({"id": f"S{i}", "display_name": f"Subfield {i}", "count": 1000})

    # Add 92 lower-ranked subfields with count 500 each (46,000 total) to reach exactly 100,000 national works
    for i in range(31, 123):
        country_subfields.append({"id": f"S{i}", "display_name": f"Subfield {i}", "count": 500})

    # Total institution works = 1,000
    # Expected for S1: 10% * 1000 = 100 papers
    # Expected for S2: 8% * 1000 = 80 papers
    # Expected for S3: 6% * 1000 = 60 papers
    # Expected for S4: 4% * 1000 = 40 papers

    # Institution actual counts:
    # S1 has 0 papers -> Blind spot! (0 papers)
    # S2 has 5 papers -> Blind spot! (5 < 10% of 80 = 8.0)
    # S3 has 8 papers -> NOT a blind spot (8 >= 10% of 60 = 6.0)
    # S4 has 40 papers -> NOT a blind spot (40 == 100% of 40)
    institution_subfields = [
        {"id": "S2", "display_name": "Biomedical Engineering", "count": 5},
        {"id": "S3", "display_name": "Civil Engineering", "count": 8},
        {"id": "S4", "display_name": "Materials Science", "count": 40},
    ]

    results = college.compute_blind_spots(
        institution_subfields=institution_subfields,
        country_subfields=country_subfields,
        institution_total_works=1000,
    )

    # Exactly 30 subfields evaluated (top 30 national)
    assert len(results) == 30

    res_by_id = {r["id"]: r for r in results}

    # S1 has 0 papers -> blind spot
    assert res_by_id["S1"]["is_blind_spot"] is True
    assert res_by_id["S1"]["actual_count"] == 0
    assert res_by_id["S1"]["expected_count"] == pytest.approx(100.0, rel=0.05)
    assert "Zero publications" in res_by_id["S1"]["reason"]

    # S2 has 5 papers (< 10% of 80 = 8.0) -> blind spot
    assert res_by_id["S2"]["is_blind_spot"] is True
    assert res_by_id["S2"]["actual_count"] == 5
    assert "Under 10% threshold" in res_by_id["S2"]["reason"]

    # S3 has 8 papers (>= 10% of 60 = 6.0) -> NOT a blind spot
    assert res_by_id["S3"]["is_blind_spot"] is False
    assert res_by_id["S3"]["actual_count"] == 8
    assert "Active" in res_by_id["S3"]["reason"]

    # S4 has 40 papers (100% of expected) -> NOT a blind spot
    assert res_by_id["S4"]["is_blind_spot"] is False
    assert res_by_id["S4"]["actual_count"] == 40


def test_growth_calculation():
    """Verify subfield growth calculation between recent and previous 3-year periods."""
    subfields_recent = [
        {"id": "SF1", "display_name": "Quantum Computing", "count": 120},
        {"id": "SF2", "display_name": "Robotics", "count": 30},
        {"id": "SF3", "display_name": "Nanotech", "count": 50},  # newly emerging
    ]
    subfields_prev = [
        {"id": "SF1", "display_name": "Quantum Computing", "count": 60},  # +60 (+100%)
        {"id": "SF2", "display_name": "Robotics", "count": 50},           # -20 (-40%)
        {"id": "SF4", "display_name": "Legacy Signals", "count": 40},     # 0 now (-40)
    ]

    growth = college.compute_growth(subfields_recent, subfields_prev)
    g_map = {g["id"]: g for g in growth}

    # SF1: 120 vs 60 -> +60 (+100.0%)
    assert g_map["SF1"]["recent_count"] == 120
    assert g_map["SF1"]["prev_count"] == 60
    assert g_map["SF1"]["growth_abs"] == 60
    assert g_map["SF1"]["growth_pct"] == 100.0

    # SF2: 30 vs 50 -> -20 (-40.0%)
    assert g_map["SF2"]["recent_count"] == 30
    assert g_map["SF2"]["prev_count"] == 50
    assert g_map["SF2"]["growth_abs"] == -20
    assert g_map["SF2"]["growth_pct"] == -40.0

    # SF3: 50 vs 0 -> +50 (+100.0% newly emerging)
    assert g_map["SF3"]["recent_count"] == 50
    assert g_map["SF3"]["prev_count"] == 0
    assert g_map["SF3"]["growth_abs"] == 50
    assert g_map["SF3"]["growth_pct"] == 100.0

    # SF4: 0 vs 40 -> -40 (-100.0%)
    assert g_map["SF4"]["recent_count"] == 0
    assert g_map["SF4"]["prev_count"] == 40
    assert g_map["SF4"]["growth_abs"] == -40
    assert g_map["SF4"]["growth_pct"] == -100.0

    # Sorted by growth_abs descending
    assert growth[0]["id"] == "SF1"


def test_report_caching(test_db: Session):
    """Verify that generated reports are saved in institution_reports and reused upon subsequent requests."""
    api_calls = 0

    def mock_fetch(db, url, params):
        nonlocal api_calls
        api_calls += 1
        if "institutions/I100" in url:
            return {"display_name": "KLE Technological University"}
        if "institutions" in url:
            return {"results": [{"id": "I100", "display_name": "KLE Tech", "works_count": 500}]}
        if "group_by=publication_year" in params.get("group_by", ""):
            return {"group_by": [{"key": "2023", "count": 100}, {"key": "2024", "count": 150}]}
        if "primary_topic.subfield.id" in params.get("group_by", ""):
            return {"group_by": [{"key": "S1", "key_display_name": "AI", "count": 50}]}
        if "primary_topic.field.id" in params.get("group_by", ""):
            return {"group_by": [{"key": "F1", "key_display_name": "CS", "count": 80}]}
        return {"results": [], "group_by": []}

    with patch("app.services.college._fetch_cached_or_api", side_effect=mock_fetch):
        # First call generates and caches report
        rep1 = college.generate_institution_report(
            db=test_db,
            institution_ids=["I100"],
            year_from=2023,
            year_to=2024,
            baseline_country="IN",
        )
        assert rep1.id is not None
        first_call_count = api_calls
        assert first_call_count > 0

        # Second call with identical params must hit DB cache without calling _fetch_cached_or_api
        rep2 = college.generate_institution_report(
            db=test_db,
            institution_ids=["I100"],
            year_from=2023,
            year_to=2024,
            baseline_country="IN",
        )
        assert rep2.id == rep1.id
        assert api_calls == first_call_count  # zero new API calls made!


def test_pdf_export_generation():
    """Verify that build_college_report_pdf builds a valid PDF document."""
    report_dict = {
        "institution_ids": ["I3132975163"],
        "name": "KLE Technological University",
        "year_from": 2018,
        "year_to": 2024,
        "baseline_country": "IN",
        "total_works": 1200,
        "total_citations": 14500,
        "warning": None,
        "department_proxy_note": "OpenAlex groups research by OpenAlex Field and Subfield as a standard academic department proxy.",
        "works_per_year": [
            {"year": 2021, "count": 300},
            {"year": 2022, "count": 400},
            {"year": 2023, "count": 500},
        ],
        "top_subfields": [
            {"id": "S1", "display_name": "Electrical Engineering", "count": 400, "share": 0.33},
            {"id": "S2", "display_name": "Artificial Intelligence", "count": 300, "share": 0.25},
        ],
        "growth": [
            {"id": "S1", "display_name": "Electrical Engineering", "recent_count": 250, "prev_count": 150, "growth_abs": 100, "growth_pct": 66.7},
        ],
        "blind_spots": [
            {"id": "B1", "display_name": "Plant Science", "country_share": 0.05, "expected_count": 60.0, "actual_count": 0, "is_blind_spot": True, "reason": "Zero publications (0% of expected)"},
        ],
        "most_cited_works": [
            {"id": "W1", "title": "Advanced Nanotechnology Materials", "year": 2021, "cited_by_count": 420},
        ],
    }

    pdf_bytes = college_pdf.build_college_report_pdf(report_dict)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b"%PDF-")


def test_college_api_endpoints(client: TestClient, test_db: Session):
    """Test /api/institutions/search, /report, and PDF export endpoints."""
    # 1. Search endpoint
    def mock_search(db, query):
        return [{
            "id": "I3132975163",
            "display_name": "KLE Technological University",
            "country_code": "IN",
            "type": "education",
            "works_count": 6335,
            "cited_by_count": 45000,
            "homepage_url": "https://kletech.ac.in",
            "lineage": ["I3132975163"],
        }]

    with patch("app.services.college_search.unified_institution_search", side_effect=mock_search):
        res_search = client.get("/api/institutions/search?q=KLE")
        assert res_search.status_code == 200
        items = res_search.json()
        assert len(items) == 1
        assert items[0]["id"] == "I3132975163"
        assert items[0]["display_name"] == "KLE Technological University"

    # 2. Create sample report directly in DB to test GET and PDF endpoints
    report_data = {
        "institution_ids": ["I3132975163"],
        "name": "KLE Technological University",
        "year_from": 2018,
        "year_to": 2024,
        "baseline_country": "IN",
        "total_works": 45,  # under 50 to test warning
        "total_citations": 320,
        "warning": "Data-Quality Warning: Only 45 works were found in the selected range.",
        "department_proxy_note": "Department proxy note.",
        "works_per_year": [{"year": 2023, "count": 20}, {"year": 2024, "count": 25}],
        "top_subfields": [{"id": "S1", "display_name": "Computer Science", "count": 25, "share": 0.55}],
        "top_fields": [{"id": "F1", "display_name": "Engineering", "count": 40, "share": 0.88}],
        "growth": [],
        "blind_spots": [],
        "most_cited_works": [],
    }

    report_rec = InstitutionReport(
        institution_id="I3132975163",
        name="KLE Technological University",
        params_json=json.dumps({"institution_ids": ["I3132975163"]}),
        report_json=json.dumps(report_data),
    )
    test_db.add(report_rec)
    test_db.commit()

    # 3. GET report by ID
    res_get = client.get(f"/api/institutions/report/{report_rec.id}")
    assert res_get.status_code == 200
    res_json = res_get.json()
    assert res_json["id"] == report_rec.id
    assert res_json["total_works"] == 45
    assert "Warning: Only 45 works" in res_json["warning"]

    # 4. GET report PDF
    res_pdf = client.get(f"/api/institutions/report/{report_rec.id}.pdf")
    assert res_pdf.status_code == 200
    assert res_pdf.headers["content-type"] == "application/pdf"
    assert res_pdf.content.startswith(b"%PDF-")
