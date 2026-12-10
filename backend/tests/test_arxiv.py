"""Tests for arXiv client parsing and rate limiting."""

import time
from app.services import arxiv


def test_arxiv_id_from_entry() -> None:
    assert arxiv._arxiv_id_from_entry({"id": "http://arxiv.org/abs/2101.12345v2"}) == "arxiv:2101.12345"
    assert arxiv._arxiv_id_from_entry({"id": "http://arxiv.org/abs/2101.12345"}) == "arxiv:2101.12345"
    assert arxiv._arxiv_id_from_entry({"id": "2101.12345v1"}) == "arxiv:2101.12345"
    assert arxiv._arxiv_id_from_entry({"id": ""}) == "arxiv:"


def test_arxiv_parse_entry() -> None:
    entry = {
        "id": "http://arxiv.org/abs/2101.12345v1",
        "title": "  Federated Learning   with   Differential Privacy  \n",
        "summary": "<p>This is a <b>test</b> summary for <i>ATLAS</i> research.</p>",
        "published": "2021-01-15T12:00:00Z",
        "authors": [{"name": "Alice Smith"}, {"name": "Bob Jones"}],
        "links": [
            {"type": "text/html", "href": "https://arxiv.org/abs/2101.12345"},
            {"title": "doi", "href": "https://doi.org/10.1234/arxiv.2101.12345"},
        ],
        "tags": [{"term": "cs.LG"}, {"term": "cs.CR"}],
    }
    paper = arxiv.parse_entry(entry)
    assert paper["id"] == "arxiv:2101.12345"
    assert paper["title"] == "Federated Learning with Differential Privacy"
    assert paper["year"] == 2021
    assert paper["url"] == "https://arxiv.org/abs/2101.12345"
    assert paper["doi"] == "https://doi.org/10.1234/arxiv.2101.12345"
    assert paper["venue"] == "arXiv"
    assert paper["cited_by_count"] == 0
    assert paper["authors"] == ["Alice Smith", "Bob Jones"]
    assert paper["keywords"] == ["cs.LG", "cs.CR"]
    assert paper["primary_topic"] == "cs.LG"
    assert paper["source"] == "arxiv"
    assert "<p>" not in paper["abstract"]
    assert "test summary for ATLAS" in paper["abstract"]


def test_arxiv_throttle(monkeypatch) -> None:
    slept = []
    monkeypatch.setattr(time, "sleep", lambda s: slept.append(s))
    
    # Reset throttle state
    arxiv._last_request_at = time.monotonic() - 1.0  # only 1s ago
    arxiv._throttle()
    
    assert len(slept) == 1
    assert 1.5 < slept[0] <= 2.1


def test_arxiv_collect_papers_mocked(monkeypatch) -> None:
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <feed xmlns="http://www.w3.org/2005/Atom">
      <entry>
        <id>http://arxiv.org/abs/2005.00001v1</id>
        <published>2020-05-01T00:00:00Z</published>
        <title>Sample FL Paper</title>
        <summary>A detailed summary about federated learning optimization.</summary>
        <author><name>Author One</name></author>
      </entry>
    </feed>
    """
    monkeypatch.setattr(arxiv, "_fetch_feed", lambda params: sample_xml)

    progress_reports = []
    papers = arxiv.collect_papers(
        query="federated learning",
        year_from=2019,
        year_to=2025,
        max_papers=1,
        on_progress=lambda n, total: progress_reports.append((n, total)),
    )

    assert len(papers) == 1
    assert papers[0]["id"] == "arxiv:2005.00001"
    assert papers[0]["title"] == "Sample FL Paper"
    assert len(progress_reports) == 1
