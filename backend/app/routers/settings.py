from fastapi import APIRouter

from app.config import get_settings
from app.schemas import SettingsStatusResponse

router = APIRouter(prefix="/api/settings", tags=["settings"])


def _is_set(value: str) -> bool:
    return bool(value and value.strip())


@router.get("/status", response_model=SettingsStatusResponse)
def settings_status() -> SettingsStatusResponse:
    settings = get_settings()
    return SettingsStatusResponse(
        openalex_api_key=_is_set(settings.openalex_api_key),
        openalex_mailto=_is_set(settings.openalex_mailto),
        llm_provider=settings.llm_provider,
        llm_model=_is_set(settings.llm_model),
        anthropic_api_key=_is_set(settings.anthropic_api_key),
        openai_api_key=_is_set(settings.openai_api_key),
        embed_model=_is_set(settings.embed_model),
    )
