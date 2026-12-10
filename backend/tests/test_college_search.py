"""Tests for unified college, campus, and author search."""

from unittest.mock import patch
from app.services import college_search


def test_extract_campus_keyword():
    assert college_search._extract_campus_keyword("KLE Technological University M S SHESHGIRI campus") == "Sheshgiri"
    assert college_search._extract_campus_keyword("RV College of Engineering Bengaluru campus") == "Bengaluru"
    assert college_search._extract_campus_keyword("Dr M S Sheshgiri College Belagavi") == "Sheshgiri"


def test_search_campuses_and_variants_synthetic():
    with patch("app.services.college_search._fetch_cached_or_api") as mock_fetch:
        mock_fetch.return_value = {
            "group_by": [
                {
                    "key": "KLE Dr. MS Sheshgiri College of Engineering and Technology",
                    "key_display_name": "KLE Dr. MS Sheshgiri College of Engineering and Technology",
                    "count": 45,
                },
                {
                    "key": "KLE Technological University Dr. M. S. Sheshgiri Campus",
                    "key_display_name": "KLE Technological University Dr. M. S. Sheshgiri Campus",
                    "count": 30,
                },
            ]
        }

        results = college_search.search_campuses_and_variants(
            db=None, query="KLE Technological University M S SHESHGIRI campus"
        )

        assert len(results) >= 1
        campus_item = results[0]
        assert campus_item.kind == "campus"
        assert "Sheshgiri" in (campus_item.affiliation_variant or "")
        assert "Sheshgiri Campus" in campus_item.display_name
        assert campus_item.works_count == 75


def test_search_authors_unified_synthetic():
    with patch("app.services.college_search._fetch_cached_or_api") as mock_fetch:
        mock_fetch.return_value = {
            "results": [
                {
                    "id": "https://openalex.org/A5022137813",
                    "display_name": "Rakhee Kallimani",
                    "works_count": 36,
                    "cited_by_count": 350,
                    "last_known_institutions": [
                        {"id": "https://openalex.org/I3132975163", "display_name": "KLE Technological University", "country_code": "IN"}
                    ],
                }
            ]
        }

        results = college_search.search_authors_unified(db=None, query="Rakhee Kallimani")
        assert len(results) == 1
        author_item = results[0]
        assert author_item.kind == "author"
        assert "Rakhee Kallimani" in author_item.display_name
        assert author_item.works_count == 36
        assert author_item.institution_id == "I3132975163"
