"""Tests for future niche research directions and depth analytics."""

from app.schemas_college import (
    CollegeAuthorItem,
    CollegeDepartmentItem,
    CollegeTopicItem,
)
from app.services.college_niche import (
    _build_department_synergy_matrix,
    _build_deterministic_niche_directions,
    generate_college_future_directions,
)


def test_build_deterministic_niche_directions():
    departments = [
        CollegeDepartmentItem(
            name="Department of Chemical Engineering",
            works_count=20,
            citations_count=300,
            authors_count=5,
            top_topics=["Adsorption and biosorption"],
        ),
        CollegeDepartmentItem(
            name="Department of Electrical and Electronics Engineering",
            works_count=15,
            citations_count=250,
            authors_count=4,
            top_topics=["IoT and Edge/Fog Computing"],
        ),
    ]

    authors = [
        CollegeAuthorItem(
            name="Dr. Umesh B. Deshannavar",
            works_count=10,
            citations_count=200,
            departments=["Department of Chemical Engineering"],
        ),
        CollegeAuthorItem(
            name="Dr. Rakhee Kallimani",
            works_count=8,
            citations_count=180,
            departments=["Department of Electrical and Electronics Engineering"],
        ),
    ]

    topics = [
        CollegeTopicItem(id="t1", name="Adsorption and biosorption", works_count=10, citations_count=150),
        CollegeTopicItem(id="t2", name="IoT and Edge/Fog Computing", works_count=8, citations_count=120),
    ]

    papers = [
        {"id": "W1", "title": "Heavy metal removal using biosorption", "citations": 100, "year": 2021},
        {"id": "W2", "title": "TinyML for edge computing", "citations": 80, "year": 2023},
    ]

    directions = _build_deterministic_niche_directions(
        college_name="KLE Technological University Dr. M. S. Sheshgiri Campus",
        departments=departments,
        authors=authors,
        topics=topics,
        papers=papers,
    )

    assert len(directions) >= 2
    titles = [d.title for d in directions]
    # Check that synthesis direction was created
    assert any("Biosorption" in t or "Edge-AI" in t for t in titles)
    
    first = directions[0]
    assert first.readiness_score > 70.0
    assert len(first.target_departments) >= 2
    assert len(first.lead_faculty) >= 1
    assert "SERB" in first.funding_and_impact or "DST" in first.funding_and_impact


def test_department_synergy_matrix():
    departments = [
        CollegeDepartmentItem(name="Department of Chemical Engineering", works_count=10),
        CollegeDepartmentItem(name="Department of Electronics and Communication Engineering", works_count=10),
    ]
    synergies = _build_department_synergy_matrix(departments)
    assert len(synergies) == 1
    assert synergies[0].dept_a == "Department of Chemical Engineering"
    assert synergies[0].dept_b == "Department of Electronics and Communication Engineering"
    assert synergies[0].synergy_score >= 80.0
