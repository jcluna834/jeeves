from datetime import date
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


class ExtractorMode(StrEnum):
    AUTO = "auto"
    CLAUDE = "claude"
    DEMO = "demo"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Storage
    database_url: str = f"sqlite:///{BACKEND_DIR / 'var' / 'app.db'}"
    upload_dir: Path = BACKEND_DIR / "var" / "uploads"
    seed_dir: Path = REPO_DIR / "data" / "seed"
    sample_receipts_dir: Path = REPO_DIR / "data" / "sample_receipts"

    # Extraction
    extractor_mode: ExtractorMode = ExtractorMode.AUTO
    anthropic_api_key: str | None = None
    anthropic_model: str = "claude-opus-5-5"
    demo_cache_dir: Path = REPO_DIR / "data" / "demo_extractions"

    # Reconciliation
    base_currency: str = "MXN"
    auto_match_threshold: float = 0.85
    review_threshold: float = 0.60
    missing_receipt_after_days: int = 7
    as_of_date: date | None = date(2026, 12, 15)

    # API
    cors_origins: list[str] = ["http://localhost:5173"]

    @property
    def effective_as_of(self) -> date:
        return self.as_of_date or date.today()


@lru_cache
def get_settings() -> Settings:
    return Settings()
