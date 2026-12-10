"""Tests for affiliation text search, deduplication across merged records, and fallback in College View."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import InstitutionReport
from app.services import college
from app.services.college_affiliations import (
    build_affiliation_filter,
    deduplicate_works,
    merge_group_counts,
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


def test_openalex_affiliation_exact_sample_fixture():
    """Verify saved fixture locks in real OpenAlex response syntax for raw_affiliation_strings.search.exact."""
    fixture_path = Path(__file__).parent / "fixtures" / "openalex_affiliation_exact_sample.json"
    assert fixture_path.exists(), f"Fixture missing at {fixture_path}"

    with open(fixture_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert "meta" in data
    assert data["meta"]["count"] > 0
    assert "results" in data
    assert len(data["results"]) > 0

    first_work = data["results"][0]
    assert "id" in first_work
    assert "title" in first_work
    assert "publication_year" in first_work
    assert "authorships" in first_work


def test_build_affiliation_filter_syntax():
    """Test wildcard exact filter vs normal search filter construction."""
    # Wildcard triggers .search.exact
    f_star = build_affiliation_filter(["KLE Tech*", "B V Bhoomaraddi*"], country_code="IN")
    assert "raw_affiliation_strings.search.exact:KLE Tech*|B V Bhoomaraddi*" in f_star
    assert "institutions.country_code:in" in f_star

    # Non-wildcard uses raw_affiliation_strings.search
    f_plain = build_affiliation_filter(["KLE Technological University"], country_code="ALL")
    assert f_plain == "raw_affiliation_strings.search:KLE Technological University"


def test_dedupe_across_merged_ids_and_variants(test_db: Session):
    """Verify deduplication helper and report generation with overlapping mock results."""
    # 1. Direct deduplicate_works test
    raw_works = [
        {"id": "W100", "title": "Paper 1", "cited_by_count": 50},
        {"id": "W200", "title": "Paper 2", "cited_by_count": 80},
        {"id": "W100", "title": "Paper 1 Duplicate", "cited_by_count": 50},
        {"id": "https://openalex.org/W200", "title": "Paper 2 URL form", "cited_by_count": 80},
        {"id": "W300", "title": "Paper 3", "cited_by_count": 30},
    ]
    deduped = deduplicate_works(raw_works)
    assert len(deduped) == 3
    ids = [d["id"] for d in deduped]
    assert ids == ["W100", "W200", "W300"]

    # 2. Test inclusion-exclusion merge_group_counts
    # Set A: {2023: 10, 2024: 15}
    # Set B: {2023: 8, 2024: 12}
    # Intersection A n B: {2023: 5, 2024: 7}
    # Union: {2023: 10+8-5=13, 2024: 15+12-7=20}
    counts_a = {"2023": 10, "2024": 15}
    counts_b = {"2023": 8, "2024": 12}
    counts_int = {"2023": 5, "2024": 7}
    merged_counts = merge_group_counts(counts_a, counts_b, counts_int)
    assert merged_counts["2023"] == 13
    assert merged_counts["2024"] == 20

    # 3. Report generation in merged mode
    def mock_fetch(db, url, params):
        filter_str = params.get("filter", "")
        group_by = params.get("group_by", "")

        if "institutions/I100" in url:
            return {"display_name": "KLE Tech University"}
        if group_by == "publication_year":
            # If intersection query (both inst and aff in filter)
            if "institutions.id" in filter_str and "raw_affiliation_strings" in filter_str:
                return {"group_by": [{"key": "2023", "count": 10}, {"key": "2024", "count": 15}]}
            elif "institutions.id" in filter_str:
                return {"group_by": [{"key": "2023", "count": 25}, {"key": "2024", "count": 30}]}
            elif "raw_affiliation_strings" in filter_str:
                return {"group_by": [{"key": "2023", "count": 20}, {"key": "2024", "count": 25}]}
        if "primary_topic.subfield.id" in group_by:
            return {"group_by": [{"key": "S1", "key_display_name": "AI", "count": 15}]}
        if "primary_topic.field.id" in group_by:
            return {"group_by": [{"key": "F1", "key_display_name": "CS", "count": 25}]}
        if group_by == "raw_affiliation_strings":
            return {"group_by": [{"key": "KLE Tech, Hubli", "key_display_name": "KLE Tech, Hubli", "count": 35}]}
        if "sort" in params:
            # works list
            if "institutions.id" in filter_str:
                return {"results": [{"id": "W1", "title": "Paper 1", "cited_by_count": 100}]}
            return {"results": [
                {"id": "W1", "title": "Paper 1 (overlapping)", "cited_by_count": 100},
                {"id": "W2", "title": "Paper 2", "cited_by_count": 40},
            ]}
        return {"results": [], "group_by": []}

    with patch("app.services.college._fetch_cached_or_api", side_effect=mock_fetch):
        report = college.generate_institution_report(
            db=test_db,
            institution_ids=["I100"],
            affiliation_variants=["KLE Tech*"],
            year_from=2023,
            year_to=2024,
            baseline_country="IN",
        )
        assert report is not None
        rep_data = json.loads(report.report_json)
        assert rep_data["coverage_mode"] == "merged"
        # 2023: 25 + 20 - 10 = 35; 2024: 30 + 25 - 15 = 40. Total = 75
        assert rep_data["total_works"] == 75
        # Top works deduped: W1 and W2 only once
        assert len(rep_data["most_cited_works"]) == 2
        work_ids = [w["id"] for w in rep_data["most_cited_works"]]
        assert work_ids == ["W1", "W2"]


def test_fallback_triggers_under_50_works(test_db: Session):
    """Verify fallback criteria triggers when works count is under 50."""
    def mock_fetch(db, url, params):
        group_by = params.get("group_by", "")
        if "institutions/I99" in url:
            return {"display_name": "Small Rural College"}
        if "publication_year" in group_by:
            return {"group_by": [{"key": "2023", "count": 12}, {"key": "2024", "count": 15}]}
        if "primary_topic.subfield.id" in group_by:
            return {"group_by": [{"key": "S1", "key_display_name": "AI", "count": 10}]}
        if "primary_topic.field.id" in group_by:
            return {"group_by": [{"key": "F1", "key_display_name": "CS", "count": 15}]}
        return {"results": [], "group_by": []}

    with patch("app.services.college._fetch_cached_or_api", side_effect=mock_fetch):
        report = college.generate_institution_report(
            db=test_db,
            institution_ids=["I99"],
            year_from=2023,
            year_to=2024,
            baseline_country="IN",
        )
        data = json.loads(report.report_json)
        assert data["total_works"] == 27  # Under 50!
        assert data["warning"] is not None
        assert "Data-Quality Warning: Fewer than 50 works were found" in data["warning"]
        assert "Try adding name variants or wildcards" in data["warning"]


def test_blind_spot_and_growth_with_affiliation_text(test_db: Session):
    """Verify blind-spot and growth calculations execute cleanly with affiliation text search."""
    def mock_fetch(db, url, params):
        group_by = params.get("group_by", "")
        filter_str = params.get("filter", "")

        if "publication_year" in group_by:
            return {"group_by": [
                {"key": "2021", "count": 20},
                {"key": "2022", "count": 30},
                {"key": "2023", "count": 40},
                {"key": "2024", "count": 50},
            ]}
        if "primary_topic.subfield.id" in group_by:
            # National baseline subfields do not have raw_affiliation_strings in the filter
            if "raw_affiliation_strings" not in filter_str:
                return {"group_by": [
                    {"key": "S1", "key_display_name": "AI", "count": 50000},
                    {"key": "S2", "key_display_name": "Robotics", "count": 30000},
                    {"key": "S3", "key_display_name": "Agriculture", "count": 20000},
                ]}
            # Affiliation text query subfields
            return {"group_by": [
                {"key": "S1", "key_display_name": "AI", "count": 60},
                {"key": "S2", "key_display_name": "Robotics", "count": 25},
            ]}
        if "primary_topic.field.id" in group_by:
            return {"group_by": [{"key": "F1", "key_display_name": "CS", "count": 75}]}
        if "sort" in params:
            return {"results": [{"id": "W500", "title": "Affiliation Paper", "cited_by_count": 88}]}
        return {"results": [], "group_by": []}


    with patch("app.services.college._fetch_cached_or_api", side_effect=mock_fetch):
        report = college.generate_institution_report(
            db=test_db,
            affiliation_variants=["KLE Tech*", "B V Bhoomaraddi"],
            year_from=2021,
            year_to=2024,
            baseline_country="IN",
            country_filter="IN",
        )
        data = json.loads(report.report_json)

        assert data["coverage_mode"] == "affiliation_text"
        assert "Mode: Affiliation text search" in data["coverage_note"]
        assert data["total_works"] == 140
        assert len(data["blind_spots"]) > 0
        # S3 was in national top subfields but college has 0 works -> Blind spot!
        s3_blind = next((b for b in data["blind_spots"] if b["id"] == "S3"), None)
        assert s3_blind is not None
        assert s3_blind["is_blind_spot"] is True
        assert s3_blind["actual_count"] == 0

        # Growth calculation exists
        assert len(data["growth"]) > 0
        assert data["growth"][0]["display_name"] in ["AI", "Robotics"]


def test_preview_affiliations_endpoint(client: TestClient):
    """Test preview raw affiliation strings endpoint."""
    def mock_preview(db, variants, institution_ids, country_code, limit):
        return [
            {"affiliation": "KLE Technological University, Hubballi", "count": 170},
            {"affiliation": "B. V. Bhoomaraddi College of Engineering & Technology", "count": 85},
        ]

    with patch("app.services.college_affiliations.fetch_preview_affiliation_strings", side_effect=mock_preview):
        res = client.get("/api/institutions/preview-affiliations?variants=KLE%20Tech*&variants=B%20V%20Bhoomaraddi")
        assert res.status_code == 200
        items = res.json()
        assert len(items) == 2
        assert items[0]["affiliation"] == "KLE Technological University, Hubballi"
        assert items[0]["count"] == 170
