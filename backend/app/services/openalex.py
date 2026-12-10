"""OpenAlex works client with caching and retries."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.models import ApiCache
from app.services.cleaning import reconstruct_abstract

OPENALEX_WORKS_URL = "https://api.openalex.org/works"
CACHE_TTL = timedelta(days=7)
SELECT_FIELDS = (
    "id,title,publication_year,doi,cited_by_count,"
    "abstract_inverted_index,authorships,primary_location,primary_topic,keywords"
)
# Verified 2026-10-15: authorships[*].countries is a list of ISO-2 codes (e.g. ['IN', 'US'])


class OpenAlexError(Exception):
    """Raised when OpenAlex returns an unrecoverable error."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def cache_key_for_request(url: str, params: dict[str, Any]) -> str:
    cache_params = {k: v for k, v in params.items() if k not in ("api_key", "mailto")}
    items = sorted((str(k), str(v)) for k, v in cache_params.items())
    raw = f"{url}?{urlencode(items)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def get_cached_json(db: Session, key: str) -> dict[str, Any] | None:
    row = db.get(ApiCache, key)
    if row is None:
        return None
    fetched_at = row.fetched_at
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    if _utcnow() - fetched_at > CACHE_TTL:
        return None
    return json.loads(row.response_json)


def set_cached_json(db: Session, key: str, payload: dict[str, Any]) -> None:
    existing = db.get(ApiCache, key)
    body = json.dumps(payload)
    if existing is None:
        db.add(
            ApiCache(key=key, response_json=body, fetched_at=_utcnow())
        )
    else:
        existing.response_json = body
        existing.fetched_at = _utcnow()
    db.commit()


def _should_retry(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        # 401 means the cursor token expired — not retryable, restart pagination instead
        if code == 401:
            return False
        return code == 429 or code >= 500
    return isinstance(exc, httpx.TransportError)


@retry(
    retry=retry_if_exception(_should_retry),
    wait=wait_exponential(multiplier=1, min=1, max=30),
    stop=stop_after_attempt(5),
    reraise=True,
)
def _get_json(
    client: httpx.Client,
    url: str,
    params: dict[str, Any],
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    response = client.get(url, params=params, headers=headers)
    response.raise_for_status()
    return response.json()


def normalize_openalex_id(work_id: str) -> str:
    value = work_id.strip()
    if "/" in value:
        value = value.rstrip("/").rsplit("/", 1)[-1]
    return value


def parse_work(work: dict[str, Any]) -> dict[str, Any]:
    """Map a raw OpenAlex work object into an ATLAS paper dict.

    Country extraction: each authorship has a 'countries' field with ISO-2 codes.
    We collect and deduplicate across all authorships.
    Verified 2026-10-15 via live API call: authorships[*].countries = ["SG"].
    """
    authorships = work.get("authorships") or []
    authors: list[str] = []
    countries_set: list[str] = []  # ordered, deduplicated
    _seen_countries: set[str] = set()
    for item in authorships:
        author = item.get("author") or {}
        name = author.get("display_name") or item.get("raw_author_name")
        if name:
            authors.append(name)
        for code in item.get("countries") or []:
            if isinstance(code, str) and code and code not in _seen_countries:
                _seen_countries.add(code)
                countries_set.append(code)

    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    venue = location.get("raw_source_name") or source.get("display_name")
    url = location.get("landing_page_url") or work.get("doi")

    topic = work.get("primary_topic") or {}
    primary_topic = topic.get("display_name")

    keywords_raw = work.get("keywords") or []
    keywords = [
        kw.get("display_name")
        for kw in keywords_raw
        if isinstance(kw, dict) and kw.get("display_name")
    ]

    abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
    paper_id = normalize_openalex_id(str(work.get("id") or ""))

    return {
        "id": paper_id,
        "title": work.get("title") or "",
        "abstract": abstract,
        "year": work.get("publication_year"),
        "doi": work.get("doi"),
        "url": url,
        "venue": venue,
        "cited_by_count": int(work.get("cited_by_count") or 0),
        "authors": authors,
        "keywords": keywords,
        "primary_topic": primary_topic,
        "source": "openalex",
        "countries": countries_set,
    }


def fetch_works_page(
    db: Session,
    *,
    query: str,
    year_from: int,
    year_to: int,
    cursor: str = "*",
    per_page: int = 100,
    client: httpx.Client | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    params: dict[str, Any] = {
        "search": query,
        "filter": f"publication_year:{year_from}-{year_to},has_abstract:true",
        "per-page": per_page,
        "cursor": cursor,
        "select": SELECT_FIELDS,
    }
    headers = {"User-Agent": "ATLAS/0.1.0 (https://github.com/atlas; research-navigator)"}
    mailto = settings.openalex_mailto.strip()
    if mailto:
        params["mailto"] = mailto
        headers["User-Agent"] = f"ATLAS/0.1.0 (mailto:{mailto})"
    api_key = settings.openalex_api_key.strip().strip("\"'").strip()
    if api_key:
        params["api_key"] = api_key

    # Only cache the first page (cursor="*").  Subsequent cursor tokens are
    # session-scoped and expire; caching them causes 401 on replay.
    is_first_page = cursor == "*"
    key = cache_key_for_request(OPENALEX_WORKS_URL, params)
    if is_first_page:
        cached = get_cached_json(db, key)
        if cached is not None:
            return cached

    owns_client = client is None
    http = client or httpx.Client(timeout=60.0)
    try:
        try:
            payload = _get_json(http, OPENALEX_WORKS_URL, params, headers=headers)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 401:
                raise OpenAlexError(
                    "OpenAlex rejected the request. Add a free key from "
                    "openalex.org/settings/api to OPENALEX_API_KEY in .env and restart."
                ) from exc
            else:
                raise OpenAlexError(f"OpenAlex request failed: {exc}") from exc
        except httpx.HTTPError as exc:
            raise OpenAlexError(f"OpenAlex request failed: {exc}") from exc
    finally:
        if owns_client:
            http.close()

    if is_first_page:
        set_cached_json(db, key, payload)
    return payload


def collect_papers(
    db: Session,
    *,
    query: str,
    year_from: int,
    year_to: int,
    max_papers: int,
    on_progress: Any | None = None,
) -> list[dict[str, Any]]:
    """Fetch up to max_papers works via cursor pagination."""
    papers: list[dict[str, Any]] = []
    cursor = "*"
    with httpx.Client(timeout=60.0) as client:
        while len(papers) < max_papers:
            page = fetch_works_page(
                db,
                query=query,
                year_from=year_from,
                year_to=year_to,
                cursor=cursor,
                per_page=100,
                client=client,
            )
            results = page.get("results") or []
            if not results:
                break
            for work in results:
                papers.append(parse_work(work))
                if len(papers) >= max_papers:
                    break
            if on_progress is not None:
                on_progress(len(papers), max_papers)
            next_cursor = (page.get("meta") or {}).get("next_cursor")
            if not next_cursor:
                break
            cursor = next_cursor
    return papers[:max_papers]
