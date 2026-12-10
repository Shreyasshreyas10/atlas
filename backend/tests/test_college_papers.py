"""Tests for college papers fetching, department extraction, and filtering."""

from app.services.college_papers import (
    extract_department_from_affiliation,
    filter_college_papers,
    process_college_analytics,
)


def test_extract_department_from_affiliation():
    # Regular Department of X
    aff1 = "Department of Chemical Engineering, KLE Dr. M. S. Sheshgiri College of Engineering and Technology, Belagavi 590008, Karnataka, India"
    assert extract_department_from_affiliation(aff1) == "Department of Chemical Engineering"

    # Dept. of X
    aff2 = "Dept. of Electrical and Electronics Engineering, KLE Technological University, Belagavi, India"
    assert extract_department_from_affiliation(aff2) == "Department of Electrical and Electronics Engineering"

    # Acronym matching
    aff3 = "KLE Dr. MSSCET, ECE Department, Belagavi"
    assert extract_department_from_affiliation(aff3) == "Department of Electronics and Communication Engineering"

    aff4 = "CSE Department, Belagavi, Karnataka"
    assert extract_department_from_affiliation(aff4) == "Department of Computer Science and Engineering"

    # Noise check
    aff_noise = "Belagavi, Karnataka, India"
    assert extract_department_from_affiliation(aff_noise) is None


def test_process_college_analytics():
    sample_papers = [
        {
            "id": "W1",
            "title": "TinyML for Edge Devices",
            "year": 2023,
            "citations": 100,
            "doi": "10.1000/1",
            "venue": "IEEE IoT Journal",
            "authors": ["Rakhee Kallimani", "Krishna Pai"],
            "departments": ["Department of Electrical and Electronics Engineering"],
            "topics": ["IoT and Edge/Fog Computing", "Neural Networks"],
            "primary_topic": "IoT and Edge/Fog Computing",
        },
        {
            "id": "W2",
            "title": "Hexavalent Chromium Removal using Bio-adsorbent",
            "year": 2021,
            "citations": 150,
            "doi": "10.1000/2",
            "venue": "Chemical Engineering Journal",
            "authors": ["Umesh B. Deshannavar", "Prasad G. Hegde"],
            "departments": ["Department of Chemical Engineering"],
            "topics": ["Chromium effects and bioremediation", "Adsorption and biosorption"],
            "primary_topic": "Chromium effects and bioremediation",
        },
    ]

    depts, authors, topics = process_college_analytics(sample_papers)

    # Verify departments
    assert len(depts) == 2
    dept_names = [d.name for d in depts]
    assert "Department of Chemical Engineering" in dept_names
    assert "Department of Electrical and Electronics Engineering" in dept_names

    # Verify authors
    assert len(authors) == 4
    author_names = [a.name for a in authors]
    assert "Rakhee Kallimani" in author_names
    assert "Umesh B. Deshannavar" in author_names

    # Verify topics
    assert len(topics) == 4
    topic_names = [t.name for t in topics]
    assert "IoT and Edge/Fog Computing" in topic_names
    assert "Chromium effects and bioremediation" in topic_names


def test_filter_college_papers():
    sample_papers = [
        {
            "id": "W1",
            "title": "Paper One",
            "year": 2024,
            "citations": 10,
            "authors": ["Author A"],
            "departments": ["Department of Chemical Engineering"],
            "topics": ["Topic Alpha"],
            "abstract": "First abstract about chemical catalysis",
        },
        {
            "id": "W2",
            "title": "Paper Two",
            "year": 2023,
            "citations": 20,
            "authors": ["Author B"],
            "departments": ["Department of Electronics and Communication Engineering"],
            "topics": ["Topic Beta"],
            "abstract": "Second abstract about hardware accelerators",
        },
    ]

    # Filter by year
    res_2024 = filter_college_papers(sample_papers, year=2024)
    assert res_2024.total == 1
    assert res_2024.papers[0].id == "W1"

    # Filter by department
    res_chem = filter_college_papers(sample_papers, department="Chemical")
    assert res_chem.total == 1
    assert res_chem.papers[0].id == "W1"

    # Filter by author
    res_author = filter_college_papers(sample_papers, author="Author B")
    assert res_author.total == 1
    assert res_author.papers[0].id == "W2"

    # Search query in abstract
    res_q = filter_college_papers(sample_papers, query="catalysis")
    assert res_q.total == 1
    assert res_q.papers[0].id == "W1"
