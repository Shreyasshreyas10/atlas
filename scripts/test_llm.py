"""Safely probe the configured LLM provider without displaying API keys."""

from __future__ import annotations

import sys
import re
from pathlib import Path
from typing import Iterator
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # noqa: E402

from app.config import ENV_FILE, get_settings  # noqa: E402
from app.services.llm import complete_json  # noqa: E402


def exception_messages(error: BaseException) -> Iterator[str]:
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        yield str(current)
        response = getattr(current, "response", None)
        if response is not None:
            body = getattr(response, "text", "")
            if body:
                yield body
        current = current.__cause__ or current.__context__


def main() -> int:
    load_dotenv(ENV_FILE, override=False)
    get_settings.cache_clear()
    settings = get_settings()
    secrets = [settings.openai_api_key.strip(), settings.anthropic_api_key.strip()]

    try:
        result = complete_json(
            system="Return a JSON object with a single 'reply' field containing your answer.",
            user="Reply with the word ok",
            schema_hint='{"reply":"ok"}',
        )
        print(f"LLM result: {result}")
        return 0
    except Exception as error:  # noqa: BLE001
        messages: list[str] = []
        for message in exception_messages(error):
            for secret in secrets:
                if secret:
                    message = message.replace(secret, "[REDACTED API KEY]")
                    message = message.replace(quote(secret, safe=""), "[REDACTED API KEY]")
            message = re.sub(
                r"(Incorrect API key provided:\s*)[^\s]+",
                r"\1[REDACTED API KEY]",
                message,
                flags=re.IGNORECASE,
            )
            if message and message not in messages:
                messages.append(message)
        print("LLM error:")
        print("\nCaused by: ".join(messages) or type(error).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
