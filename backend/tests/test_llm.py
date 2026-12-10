"""Tests for LLM service and complete_json with retry logic."""

import httpx
import pytest

from app.config import get_settings
from app.services import llm


def test_llm_not_configured_raises(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "none")
    with pytest.raises(llm.LLMNotConfiguredError, match="LLM not configured"):
        llm.complete_json("system", "user")


def test_extract_json_str() -> None:
    assert llm._extract_json_str('```json\n{"label": "FL"}\n```') == '{"label": "FL"}'
    assert llm._extract_json_str('Some text before {"label": "FL"} and after') == '{"label": "FL"}'
    assert llm._extract_json_str('["item1", "item2"]') == '["item1", "item2"]'


def test_complete_json_openai_success(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "sk-fake")
    monkeypatch.setattr(settings, "llm_model", "gpt-4o-mini")
    monkeypatch.setattr(settings, "openai_base_url", "https://api.openai.com/v1")

    def mock_post(url, headers, json):
        req = httpx.Request("POST", url)
        return httpx.Response(
            status_code=200,
            request=req,
            json={"choices": [{"message": {"content": '{"label": "Privacy ML", "summary": "Study of privacy."}'}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(lambda req: mock_post(str(req.url), req.headers, None)))
    res = llm.complete_json("sys", "user", client=client)
    assert res == {"label": "Privacy ML", "summary": "Study of privacy."}


def test_complete_json_openai_uses_configured_gemini_base_url(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "AQ.fake-gemini-key")
    monkeypatch.setattr(settings, "llm_model", "gemini-2.5-flash")
    monkeypatch.setattr(
        settings,
        "openai_base_url",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )

    observed: dict[str, str] = {}

    def mock_post(req: httpx.Request) -> httpx.Response:
        observed["url"] = str(req.url)
        observed["authorization"] = req.headers.get("authorization", "")
        return httpx.Response(
            status_code=200,
            request=req,
            json={"choices": [{"message": {"content": '{"reply":"ok"}'}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(mock_post))
    result = llm.complete_json("sys", "Reply with the word ok", client=client)

    assert result == {"reply": "ok"}
    assert observed["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    )
    assert observed["authorization"] == "Bearer AQ.fake-gemini-key"


def test_complete_json_retries_transient_openai_compatible_503(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "AQ.fake-gemini-key")
    monkeypatch.setattr(settings, "llm_model", "gemini-3.5-flash-lite")
    monkeypatch.setattr(
        settings,
        "openai_base_url",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    monkeypatch.setattr(llm.time, "sleep", lambda _seconds: None)
    call_count = 0

    def mock_post(req: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(
                status_code=503,
                request=req,
                json={"error": {"message": "temporarily overloaded"}},
            )
        return httpx.Response(
            status_code=200,
            request=req,
            json={"choices": [{"message": {"content": '{"reply":"ok"}'}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(mock_post))
    result = llm.complete_json("sys", "Reply with the word ok", '{"reply":"ok"}', client=client)

    assert result == {"reply": "ok"}
    assert call_count == 2


def test_complete_json_retry_on_invalid_json(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "anthropic")
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-ant-fake")
    monkeypatch.setattr(settings, "llm_model", "claude-3-5-sonnet")

    call_count = 0

    def mock_post(req: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            # First attempt: invalid JSON
            body = {"content": [{"type": "text", "text": "Sure! Here is the JSON: {bad json without closing"}]}
        else:
            # Second attempt (retry): valid JSON
            body = {"content": [{"type": "text", "text": '{"label": "Fixed Label", "summary": "Corrected."}'}]}
        return httpx.Response(status_code=200, request=req, json=body)

    client = httpx.Client(transport=httpx.MockTransport(mock_post))
    res = llm.complete_json("sys", "user", client=client)

    assert call_count == 2
    assert res == {"label": "Fixed Label", "summary": "Corrected."}


def test_complete_json_raises_on_persistent_invalid_json(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "sk-fake")
    monkeypatch.setattr(settings, "llm_model", "gpt-4o-mini")

    def mock_post(req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            request=req,
            json={"choices": [{"message": {"content": "This is plain text and definitely not JSON."}}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(mock_post))
    with pytest.raises(llm.LLMError, match="LLM returned invalid JSON after retry"):
        llm.complete_json("sys", "user", client=client)
