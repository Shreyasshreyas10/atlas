from datetime import datetime, timedelta, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import ApiCache
from app.services import openalex


def _session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_cache_roundtrip_and_expiry() -> None:
    db = _session()
    key = "test-key"
    payload = {"ok": True, "n": 1}
    openalex.set_cached_json(db, key, payload)
    assert openalex.get_cached_json(db, key) == payload

    row = db.get(ApiCache, key)
    assert row is not None
    row.fetched_at = datetime.now(timezone.utc) - timedelta(days=8)
    db.commit()

    assert openalex.get_cached_json(db, key) is None
    db.close()


def test_cache_key_generation() -> None:
    key1 = openalex.cache_key_for_request(
        "https://api.openalex.org/works",
        {"search": "fl", "cursor": "*", "per-page": 100, "mailto": "a@b.com", "api_key": "secret"},
    )
    key2 = openalex.cache_key_for_request(
        "https://api.openalex.org/works",
        {"per-page": 100, "cursor": "*", "search": "fl"},
    )
    # Cache key must be stable and invariant to param ordering and credentials
    assert key1 == key2
