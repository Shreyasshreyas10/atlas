"""arXiv Atom API client with a 3-second request rate limit."""

from __future__ import annotations

import threading
import time
from typing import Any
from xml.etree import ElementTree

import feedparser
import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

ARXIV_API_URL = "https://export.arxiv.org/api/query"
_MIN_INTERVAL_SEC = 3.0
_last_request_at = 0.0
_throttle_lock = threading.Lock()


class ArxivError(Exception):
    """Raised when an arXiv request fails."""


def _throttle() -> None:
    global _last_request_at
    with _throttle_lock:
        elapsed = time.monotonic() - _last_request_at
        if _last_request_at > 0 and elapsed < _MIN_INTERVAL_SEC:
            time.sleep(_MIN_INTERVAL_SEC - elapsed)
        _last_request_at = time.monotonic()


@retry(
    retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    stop=stop_after_attempt(5),
    reraise=True,
)
def _fetch_feed(params: dict[str, Any]) -> str:
    _throttle()
    response = httpx.get(ARXIV_API_URL, params=params, timeout=60.0)
    if response.status_code >= 500 or response.status_code == 429:
        response.raise_for_status()
    if response.status_code >= 400:
        raise ArxivError(f"arXiv HTTP {response.status_code}: {response.text[:200]}")
    return response.text


def _get_field(entry: Any, key: str, default: Any = None) -> Any:
    if isinstance(entry, dict):
        return entry.get(key, default)
    return getattr(entry, key, default)


def _arxiv_id_from_entry(entry: Any) -> str:
    raw = _get_field(entry, "id", "") or ""
    # e.g. http://arxiv.org/abs/1902.00146v1
    part = raw.rstrip("/").rsplit("/", 1)[-1]
    if "v" in part:
        base, _, suffix = part.rpartition("v")
        if suffix.isdigit():
            part = base
    return f"arxiv:{part}"


def parse_entry(entry: Any) -> dict[str, Any]:
    authors: list[str] = []
    raw_authors = _get_field(entry, "authors", []) or []
    for author in raw_authors:
        name = _get_field(author, "name", None)
        if name:
            authors.append(name)

    published = _get_field(entry, "published", "") or ""
    year = None
    if len(published) >= 4 and published[:4].isdigit():
        year = int(published[:4])

    links = _get_field(entry, "links", []) or []
    url = _get_field(entry, "link", None)
    for link in links:
        link_type = _get_field(link, "type", "")
        if link_type == "text/html":
            url = _get_field(link, "href", url)
            break

    doi = None
    for link in links:
        title = _get_field(link, "title", "") or ""
        if title.lower() == "doi":
            doi = _get_field(link, "href", None)
            break

    categories: list[str] = []
    tags = _get_field(entry, "tags", []) or []
    for tag in tags:
        term = _get_field(tag, "term", None)
        if term:
            categories.append(term)

    abstract = (_get_field(entry, "summary", "") or "").strip()
    # feedparser may leave HTML entities; strip simple tags if present
    if "<" in abstract:
        try:
            abstract = "".join(ElementTree.fromstring(f"<x>{abstract}</x>").itertext())
        except ElementTree.ParseError:
            abstract = abstract.replace("<p>", " ").replace("</p>", " ")

    raw_title = _get_field(entry, "title", "") or ""

    return {
        "id": _arxiv_id_from_entry(entry),
        "title": " ".join(raw_title.split()),
        "abstract": " ".join(abstract.split()),
        "year": year,
        "doi": doi,
        "url": url,
        "venue": "arXiv",
        "cited_by_count": 0,
        "authors": authors,
        "keywords": categories,
        "primary_topic": categories[0] if categories else None,
        "source": "arxiv",
    }


def collect_papers(
    *,
    query: str,
    year_from: int,
    year_to: int,
    max_papers: int,
    on_progress: Any | None = None,
) -> list[dict[str, Any]]:
    """Search arXiv; at most 100 results per request, ≥3s between requests."""
    search_query = (
        f"all:{query} AND "
        f"submittedDate:[{year_from}01010000 TO {year_to}12312359]"
    )
    papers: list[dict[str, Any]] = []
    start = 0
    while len(papers) < max_papers:
        batch = min(100, max_papers - len(papers))
        params = {
            "search_query": search_query,
            "start": start,
            "max_results": batch,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }
        try:
            xml = _fetch_feed(params)
        except Exception as exc:  # noqa: BLE001
            raise ArxivError(f"arXiv request failed: {exc}") from exc

        parsed = feedparser.parse(xml)
        entries = parsed.entries or []
        if not entries:
            break
        for entry in entries:
            paper = parse_entry(entry)
            if paper["year"] is not None and (
                paper["year"] < year_from or paper["year"] > year_to
            ):
                continue
            papers.append(paper)
            if len(papers) >= max_papers:
                break
        if on_progress is not None:
            on_progress(len(papers), max_papers)
        if len(entries) < batch:
            break
        start += len(entries)
    return papers[:max_papers]
