"""Tests for college extended analytics computation and department roadmaps."""

import pytest
from app.services.college_analytics import (
    calculate_h_index,
    compute_blind_spots,
    compute_college_extended_analytics,
    compute_growth,
)
from app.services.college_dept_roadmap import (
    generate_all_department_roadmaps,
    generate_single_department_roadmap,
)


def test_calculate_h_index():
    assert calculate_h_index([]) == 0
    assert calculate_h_index([0, 0, 0]) == 0
    assert calculate_h_index([1]) == 1
    # 4 papers with at least 4 citations: 10, 8, 5, 4
    assert calculate_h_index([10, 8, 5, 4, 3]) == 4
    # 3 papers with at least 3 citations: 25, 8, 5
    assert calculate_h_index([25, 8, 5, 3, 3]) == 3
    assert calculate_h_index([100, 100, 100]) == 3


def test_compute_college_extended_analytics():
    sample_papers = [
        {
            "id": "W1",
            "title": "Quantum TinyML on RISC-V",
            "year": 2023,
            "citations": 12,
            "doi": "10.1000/182",
            "venue": "IEEE IoT Journal",
            "authors": ["Alice Smith", "Bob Jones"],
            "departments": ["Department of Computer Science and Engineering", "Department of Electronics and Communication Engineering"],
            "is_oa": True,
        },
        {
            "id": "W2",
            "title": "Biosorption of Lead by Bacteria",
            "year": 2023,
            "citations": 8,
            "doi": None,
            "venue": "Bioresource Technology",
            "authors": ["Carol White"],
            "departments": ["Department of Chemical Engineering"],
            "is_oa": False,
        },
        {
            "id": "W3",
            "title": "CFD Analysis of Fractal Fins",
            "year": 2024,
            "citations": 3,
            "doi": "10.1000/183",
            "venue": "IEEE IoT Journal",
            "authors": ["Alice Smith", "David Miller"],
            "departments": ["Department of Mechanical Engineering"],
            "is_oa": True,
        },
    ]

    sample_depts = [
        {"name": "Department of Computer Science and Engineering", "works_count": 1, "citations_count": 12, "authors_count": 2},
        {"name": "Department of Electronics and Communication Engineering", "works_count": 1, "citations_count": 12, "authors_count": 2},
        {"name": "Department of Chemical Engineering", "works_count": 1, "citations_count": 8, "authors_count": 1},
        {"name": "Department of Mechanical Engineering", "works_count": 1, "citations_count": 3, "authors_count": 2},
    ]

    res = compute_college_extended_analytics(sample_papers, sample_depts)
    assert res["h_index"] == 3  # citations: 12, 8, 3 -> all 3 >= 3
    assert res["avg_citations"] == round((12 + 8 + 3) / 3, 2)
    assert res["total_authors"] == 4  # Alice, Bob, Carol, David
    assert res["total_departments"] == 4
    assert res["open_access_count"] == 2
    assert res["open_access_pct"] == round(2 / 3 * 100, 1)
    assert res["interdisciplinary_count"] == 1  # W1 has 2 depts
    assert res["single_author_count"] == 1  # W2 has 1 author
    assert res["multi_author_count"] == 2  # W1 and W3

    # Top venues
    assert len(res["top_venues"]) == 2
    assert res["top_venues"][0]["name"] == "IEEE IoT Journal"
    assert res["top_venues"][0]["count"] == 2

    # Yearly citations
    assert len(res["yearly_citations"]) == 2
    assert res["yearly_citations"][0]["year"] == 2023
    assert res["yearly_citations"][0]["works"] == 2
    assert res["yearly_citations"][0]["citations"] == 20


def test_department_roadmaps():
    depts = [
        {"name": "Department of Computer Science and Engineering", "works_count": 15, "top_topics": ["TinyML", "Edge AI"]},
        {"name": "Department of Electronics and Communication Engineering", "works_count": 12, "top_topics": ["VLSI", "Sensors"]},
    ]
    authors = [
        {"name": "Dr. Alice", "departments": ["Department of Computer Science and Engineering"]},
        {"name": "Dr. Bob", "departments": ["Department of Electronics and Communication Engineering"]},
    ]

    roadmaps = generate_all_department_roadmaps("KLE Tech", depts, authors)
    assert len(roadmaps) == 2

    cse = roadmaps[0]
    assert cse["department_name"] == "Department of Computer Science and Engineering"
    assert cse["clean_name"] == "Computer Science and Engineering"
    assert len(cse["emerging_frontiers"]) >= 2
    assert len(cse["funding_opportunities"]) >= 1
    assert len(cse["recommended_milestones"]) >= 2
    assert "Dr. Alice" in cse["lead_faculty"]

    # Check single department roadmap for general dept
    gen = generate_single_department_roadmap(
        "Department of Aerospace Engineering",
        "Test College",
        ["Aerodynamics"],
        ["Dr. Eagle"],
    )
    assert gen["clean_name"] == "Aerospace Engineering"
    assert len(gen["emerging_frontiers"]) >= 2
