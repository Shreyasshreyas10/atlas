from app.services.cleaning import clean_papers, normalize_title, reconstruct_abstract


def test_reconstruct_abstract_from_inverted_index() -> None:
    inverted = {
        "Hello": [0],
        "world": [1],
        "from": [2],
        "ATLAS.": [3],
    }
    assert reconstruct_abstract(inverted) == "Hello world from ATLAS."


def test_reconstruct_abstract_empty() -> None:
    assert reconstruct_abstract(None) == ""
    assert reconstruct_abstract({}) == ""


def test_normalize_title() -> None:
    assert normalize_title("Federated Learning!") == "federatedlearning"
    assert normalize_title("Fed-Learning 2") == "fedlearning2"


def test_normalize_doi() -> None:
    from app.services.cleaning import normalize_doi

    assert normalize_doi("https://doi.org/10.1234/ABC.123") == "10.1234/abc.123"
    assert normalize_doi("http://doi.org/10.1234/ABC.123") == "10.1234/abc.123"
    assert normalize_doi("doi:10.1234/ABC.123") == "10.1234/abc.123"
    assert normalize_doi("  10.1234/ABC.123  ") == "10.1234/abc.123"
    assert normalize_doi(None) is None
    assert normalize_doi("") is None


def test_clean_papers_custom_min_chars() -> None:
    papers = [
        {
            "id": "W1",
            "title": "Short abstract paper",
            "abstract": "a" * 150,
            "doi": None,
            "source": "openalex",
        }
    ]
    # Dropped at default (200 chars)
    kept, stats = clean_papers(papers, min_abstract_chars=200)
    assert stats["kept"] == 0
    assert stats["dropped_no_abstract"] == 1

    # Kept with custom threshold (100 chars)
    kept, stats = clean_papers(papers, min_abstract_chars=100)
    assert stats["kept"] == 1
    assert stats["dropped_no_abstract"] == 0


def test_dedupe_prefers_openalex_and_counts_stats() -> None:
    papers = [
        {
            "id": "W1",
            "title": "Federated Learning",
            "abstract": "a" * 220,
            "doi": "https://doi.org/10.1/abc",
            "source": "arxiv",
        },
        {
            "id": "W2",
            "title": "Federated Learning",
            "abstract": "b" * 220,
            "doi": "10.1/ABC",
            "source": "openalex",
        },
        {
            "id": "W3",
            "title": "Other Paper Title",
            "abstract": "c" * 220,
            "doi": None,
            "source": "openalex",
        },
        {
            "id": "W4",
            "title": "Other Paper Title!!!",
            "abstract": "d" * 220,
            "doi": None,
            "source": "arxiv",
        },
        {
            "id": "W5",
            "title": "Short",
            "abstract": "too short",
            "doi": None,
            "source": "openalex",
        },
        {
            "id": "W6",
            "title": "",
            "abstract": "e" * 220,
            "doi": None,
            "source": "openalex",
        },
    ]
    kept, stats = clean_papers(papers, min_abstract_chars=200)
    assert stats["fetched"] == 6
    assert stats["dropped_no_abstract"] == 2
    assert stats["dropped_duplicates"] == 2
    assert stats["kept"] == 2
    ids = {p["id"] for p in kept}
    assert ids == {"W2", "W3"}
