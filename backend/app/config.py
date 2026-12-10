from functools import lru_cache
import re
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = (PROJECT_ROOT / ".env").resolve()
_ENV_NAME = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


def env_setting_names() -> list[str]:
    """Return names declared in the project .env without exposing their values."""
    if not ENV_FILE.is_file():
        return []
    names = {
        match.group(1)
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines()
        if (match := _ENV_NAME.match(line)) is not None
    }
    return sorted(names)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openalex_api_key: str = ""
    openalex_mailto: str = ""
    llm_provider: Literal["anthropic", "openai", "none"] = "none"
    llm_model: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    embed_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    data_dir: Path = PROJECT_ROOT / "data"

    # Cleaning
    min_abstract_chars: int = 200

    # Trends
    trend_rising_threshold: float = 0.10
    trend_fading_threshold: float = -0.10

    # Overlap
    overlap_high: float = 0.60
    overlap_medium: float = 0.45

    # Suggested-topic score weights
    suggestion_opportunity_weight: float = 0.40
    suggestion_momentum_weight: float = 0.25
    suggestion_literature_weight: float = 0.15
    suggestion_fit_weight: float = 0.20

    @property
    def db_path(self) -> Path:
        path = self.data_dir
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path / "atlas.db"

    @property
    def embeddings_dir(self) -> Path:
        path = self.data_dir
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path / "embeddings"


@lru_cache
def get_settings() -> Settings:
    return Settings()
