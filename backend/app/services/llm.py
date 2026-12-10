"""LLM service supporting anthropic, openai, and none providers."""

from __future__ import annotations

import json
import re
import time
from typing import Any

import httpx

from app.config import get_settings


class LLMNotConfiguredError(Exception):
    """Raised when LLM is called but LLM_PROVIDER is none or keys are missing."""


class LLMError(Exception):
    """Raised when the LLM provider fails or returns invalid output."""


_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def _extract_json_str(text: str) -> str:
    cleaned = text.strip()
    match = _JSON_BLOCK_RE.search(cleaned)
    if match:
        return match.group(1).strip()
    # If starts with { or [, find the outermost matching brace/bracket
    first_brace = cleaned.find("{")
    first_bracket = cleaned.find("[")
    if first_brace != -1 and (first_bracket == -1 or first_brace < first_bracket):
        last_brace = cleaned.rfind("}")
        if last_brace != -1:
            return cleaned[first_brace : last_brace + 1]
    elif first_bracket != -1:
        last_bracket = cleaned.rfind("]")
        if last_bracket != -1:
            return cleaned[first_bracket : last_bracket + 1]
    return cleaned


def _call_anthropic(
    system: str,
    user: str,
    schema_hint: str,
    *,
    client: httpx.Client | None = None,
) -> str:
    settings = get_settings()
    api_key = settings.anthropic_api_key.strip()
    if not api_key:
        raise LLMNotConfiguredError("ANTHROPIC_API_KEY is not configured")
    model = settings.llm_model.strip() or "claude-3-5-sonnet-20241022"

    prompt_user = user
    if schema_hint:
        prompt_user = f"{user}\n\nRespond with valid JSON matching this schema:\n{schema_hint}"

    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "max_tokens": 1024,
        "system": system,
        "messages": [{"role": "user", "content": prompt_user}],
    }

    http = client or httpx.Client(timeout=60.0)
    owns_client = client is None
    try:
        resp = http.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        content_items = data.get("content") or []
        texts = [item.get("text", "") for item in content_items if item.get("type") == "text"]
        return "".join(texts)
    except httpx.HTTPError as exc:
        raise LLMError(f"Anthropic API error: {exc}") from exc
    finally:
        if owns_client:
            http.close()


def _call_openai(
    system: str,
    user: str,
    schema_hint: str,
    *,
    client: httpx.Client | None = None,
) -> str:
    settings = get_settings()
    api_key = settings.openai_api_key.strip()
    if not api_key:
        raise LLMNotConfiguredError("OPENAI_API_KEY is not configured")
    model = settings.llm_model.strip() or "gpt-4o-mini"

    prompt_user = user
    if schema_hint:
        prompt_user = f"{user}\n\nRespond with valid JSON matching this schema:\n{schema_hint}"

    headers = {
        "Authorization": f"Bearer {api_key}",
        "content-type": "application/json",
    }
    payload = {
        "model": model,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt_user},
        ],
    }

    http = client or httpx.Client(timeout=60.0)
    owns_client = client is None
    try:
        base_url = settings.openai_base_url.strip().rstrip("/")
        for attempt in range(3):
            try:
                resp = http.post(f"{base_url}/chat/completions", headers=headers, json=payload)
                resp.raise_for_status()
                break
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
                    raise
                time.sleep(2**attempt)
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise LLMError("OpenAI returned no completions")
        return choices[0].get("message", {}).get("content", "")
    except httpx.HTTPError as exc:
        raise LLMError(f"OpenAI API error: {exc}") from exc
    finally:
        if owns_client:
            http.close()


def complete_json(
    system: str,
    user: str,
    schema_hint: str = "",
    *,
    client: httpx.Client | None = None,
) -> Any:
    """Call the configured LLM provider and parse the response as JSON.

    Retries once on invalid JSON, raises a clear error otherwise.
    """
    settings = get_settings()
    provider = settings.llm_provider

    if provider == "none" or not provider:
        raise LLMNotConfiguredError("LLM not configured")

    if provider == "anthropic":
        caller = lambda u, s: _call_anthropic(s, u, schema_hint, client=client)
    elif provider == "openai":
        caller = lambda u, s: _call_openai(s, u, schema_hint, client=client)
    else:
        raise LLMError(f"Unsupported LLM provider: {provider}")

    # First attempt
    raw = caller(user, system)
    json_candidate = _extract_json_str(raw)
    try:
        return json.loads(json_candidate)
    except json.JSONDecodeError:
        pass

    # Retry once on invalid JSON
    retry_user = (
        f"{user}\n\nYour previous response was not valid JSON:\n{raw[:300]}\n"
        f"Please output ONLY valid, well-formed JSON matching: {schema_hint}"
    )
    retry_raw = caller(retry_user, system)
    retry_candidate = _extract_json_str(retry_raw)
    try:
        return json.loads(retry_candidate)
    except json.JSONDecodeError as exc:
        raise LLMError(f"LLM returned invalid JSON after retry: {exc}. Output was: {retry_raw[:200]}") from exc
