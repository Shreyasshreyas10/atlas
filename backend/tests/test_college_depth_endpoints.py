"""Tests for college depth routes (search, papers, topics, authors, future-directions)."""

import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import InstitutionReport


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


def test_college_depth_endpoints(client: TestClient, test_db: Session):
    report_data = {
        "institution_ids": ["I3132975163"],
        "affiliation_variants": ["*Sheshgiri*"],
        "name": "KLE Technological University Dr. M. S. Sheshgiri Campus",
        "coverage_mode": "affiliation_text",
        "year_from": 2020,
        "year_to": 2024,
        "total_works": 2,
        "total_citations": 250,
        "works_per_year": [{"year": 2021, "count": 1}, {"year": 2023, "count": 1}],
        "departments": [
            {
                "name": "Department of Electrical and Electronics Engineering",
                "works_count": 1,
                "citations_count": 100,
                "authors_count": 1,
                "top_topics": ["IoT and Edge/Fog Computing"],
            },
            {
                "name": "Department of Chemical Engineering",
                "works_count": 1,
                "citations_count": 150,
                "authors_count": 1,
                "top_topics": ["Adsorption and biosorption"],
            },
        ],
        "top_authors": [
            {
                "name": "Rakhee Kallimani",
                "works_count": 1,
                "citations_count": 100,
                "departments": ["Department of Electrical and Electronics Engineering"],
                "top_topics": ["IoT and Edge/Fog Computing"],
                "recent_year": 2023,
            },
            {
                "name": "Umesh B. Deshannavar",
                "works_count": 1,
                "citations_count": 150,
                "departments": ["Department of Chemical Engineering"],
                "top_topics": ["Adsorption and biosorption"],
                "recent_year": 2021,
            },
        ],
        "top_topics_summary": [
            {
                "id": "t1",
                "name": "IoT and Edge/Fog Computing",
                "works_count": 1,
                "citations_count": 100,
                "recent_works_count": 1,
                "authors": ["Rakhee Kallimani"],
                "departments": ["Department of Electrical and Electronics Engineering"],
            },
            {
                "id": "t2",
                "name": "Adsorption and biosorption",
                "works_count": 1,
                "citations_count": 150,
                "recent_works_count": 0,
                "authors": ["Umesh B. Deshannavar"],
                "departments": ["Department of Chemical Engineering"],
            },
        ],
        "full_filter": "raw_affiliation_strings.search:Sheshgiri,publication_year:2020-2024",
    }

    rec = InstitutionReport(
        institution_id="ids:I3132975163;affs:*Sheshgiri*",
        name="KLE Technological University Dr. M. S. Sheshgiri Campus",
        params_json=json.dumps({"institution_ids": ["I3132975163"]}),
        report_json=json.dumps(report_data),
    )
    test_db.add(rec)
    test_db.commit()
    test_db.refresh(rec)

    # 1. GET /api/institutions/report/{id}/topics
    res_topics = client.get(f"/api/institutions/report/{rec.id}/topics")
    assert res_topics.status_code == 200
    topics = res_topics.json()
    assert len(topics) == 2
    assert topics[0]["name"] in ["IoT and Edge/Fog Computing", "Adsorption and biosorption"]

    # 2. GET /api/institutions/report/{id}/authors
    res_authors = client.get(f"/api/institutions/report/{rec.id}/authors")
    assert res_authors.status_code == 200
    authors = res_authors.json()
    assert len(authors) == 2
    assert any(a["name"] == "Rakhee Kallimani" for a in authors)

    # 3. GET /api/institutions/report/{id}/departments
    res_depts = client.get(f"/api/institutions/report/{rec.id}/departments")
    assert res_depts.status_code == 200
    depts = res_depts.json()
    assert len(depts) == 2
    assert any("Chemical" in d["name"] for d in depts)

    # 4. GET /api/institutions/report/{id}/future-directions
    res_future = client.get(f"/api/institutions/report/{rec.id}/future-directions")
    assert res_future.status_code == 200
    future = res_future.json()
    assert len(future["directions"]) >= 1
    assert future["readiness_index"] > 60.0
    assert len(future["synergy_matrix"]) >= 1
