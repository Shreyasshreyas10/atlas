import json
from pathlib import Path

from app.services.openalex import normalize_openalex_id, parse_work

FIXTURE = Path(__file__).parent / "fixtures" / "openalex_works_sample.json"


def test_openalex_sample_shape_and_parse() -> None:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert "meta" in data
    assert "results" in data
    assert "next_cursor" in data["meta"]
    assert len(data["results"]) >= 1

    work = data["results"][0]
    for field in (
        "id",
        "title",
        "publication_year",
        "doi",
        "cited_by_count",
        "abstract_inverted_index",
        "authorships",
        "primary_location",
        "primary_topic",
        "keywords",
    ):
        assert field in work

    paper = parse_work(work)
    assert paper["id"] == normalize_openalex_id(work["id"])
    assert paper["id"].startswith("W")
    assert paper["title"] == "Model-Contrastive Federated Learning"
    assert paper["year"] == 2021
    assert paper["source"] == "openalex"
    assert len(paper["abstract"]) > 50
    assert paper["abstract"].startswith("Federated learning enables")
    assert "Qinbin Li" in paper["authors"]
    assert paper["primary_topic"] == "Privacy-Preserving Technologies in Data"
    assert "federated learning" in paper["keywords"]


def test_should_retry_conditions() -> None:
    import httpx
    from app.services.openalex import _should_retry

    req = httpx.Request("GET", "https://api.openalex.org/works")
    resp_429 = httpx.Response(status_code=429, request=req)
    resp_500 = httpx.Response(status_code=500, request=req)
    resp_503 = httpx.Response(status_code=503, request=req)
    resp_404 = httpx.Response(status_code=404, request=req)

    assert _should_retry(httpx.HTTPStatusError("429", request=req, response=resp_429)) is True
    assert _should_retry(httpx.HTTPStatusError("500", request=req, response=resp_500)) is True
    assert _should_retry(httpx.HTTPStatusError("503", request=req, response=resp_503)) is True
    assert _should_retry(httpx.HTTPStatusError("404", request=req, response=resp_404)) is False
    assert _should_retry(httpx.ConnectError("Connection refused")) is True
    assert _should_retry(ValueError("unexpected")) is False


def test_collect_papers_mocked(monkeypatch) -> None:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db import Base
    from app.services import openalex

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    work = data["results"][0]

    def mock_fetch(db, *, query, year_from, year_to, cursor="*", per_page=100, client=None):
        return {
            "meta": {"next_cursor": "cursor_2" if cursor == "*" else None},
            "results": [work],
        }

    monkeypatch.setattr(openalex, "fetch_works_page", mock_fetch)

    progress_calls = []

    def on_progress(n, total):
        progress_calls.append((n, total))

    papers = openalex.collect_papers(
        db,
        query="federated learning",
        year_from=2019,
        year_to=2025,
        max_papers=2,
        on_progress=on_progress,
    )

    assert len(papers) == 2
    assert papers[0]["title"] == "Model-Contrastive Federated Learning"
    assert len(progress_calls) == 2
    db.close()


def test_fetch_works_page_reports_clear_error_on_401(monkeypatch) -> None:
    import httpx
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db import Base
    from app.services import openalex
    from app.services.openalex import OpenAlexError

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    class StubClient:
        def __init__(self):
            self.calls = []

        def get(self, url, params=None, headers=None):
            self.calls.append((dict(params or {}), dict(headers or {})))
            request = httpx.Request("GET", url, params=params, headers=headers)
            response = httpx.Response(401, request=request, json={"error": "unauthorized"})
            raise httpx.HTTPStatusError("401 Unauthorized", request=request, response=response)

        def close(self):
            return None

    monkeypatch.setattr(
        openalex,
        "get_settings",
        lambda: type("S", (), {"openalex_api_key": "bad-key", "openalex_mailto": ""})(),
    )

    client = StubClient()
    try:
        openalex.fetch_works_page(db, query="ADHD", year_from=2018, year_to=2026, client=client)
    except OpenAlexError as exc:
        assert str(exc) == (
            "OpenAlex rejected the request. Add a free key from "
            "openalex.org/settings/api to OPENALEX_API_KEY in .env and restart."
        )
    else:
        raise AssertionError("Expected OpenAlexError for a 401 response")

    assert len(client.calls) == 1
    assert client.calls[0][0]["api_key"] == "bad-key"
    db.close()


def test_fetch_works_page_omits_empty_api_key(monkeypatch) -> None:
    import httpx
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db import Base
    from app.services import openalex

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()

    class StubClient:
        def __init__(self):
            self.calls = []

        def get(self, url, params=None, headers=None):
            self.calls.append(dict(params or {}))
            return httpx.Response(200, request=httpx.Request("GET", url), json={"results": []})

        def close(self):
            return None

    monkeypatch.setattr(
        openalex,
        "get_settings",
        lambda: type("S", (), {"openalex_api_key": "  ''  ", "openalex_mailto": "  "})(),
    )
    client = StubClient()
    openalex.fetch_works_page(db, query="ADHD", year_from=2018, year_to=2026, client=client)

    assert len(client.calls) == 1
    assert "api_key" not in client.calls[0]
    assert "mailto" not in client.calls[0]
    db.close()
