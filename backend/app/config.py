"""Konfiguration fra miljøvariabler (12-factor: config i miljøet, ikke i koden)."""

from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_MODEL = (Path(__file__).parent / "risk_assessment" / "infrastructure" / "artifacts"
                 / "budget_overrun_model.joblib")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PG_", env_file=".env", extra="ignore")

    environment: str = "development"  # development | test | production
    database_url: str = "postgresql+psycopg://projectguard:projectguard@localhost:5432/projectguard"
    jwt_secret: str = ""
    jwt_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    model_path: Path = DEFAULT_MODEL
    rate_limit: str = "120/minute"
    login_rate_limit: str = "10/minute"
    log_level: str = "INFO"
    seed_demo: bool = False

    @model_validator(mode="after")
    def _require_secret(self):
        # I produktion SKAL hemmeligheden komme fra miljøet/secret store.
        if not self.jwt_secret:
            if self.environment == "production":
                raise ValueError("PG_JWT_SECRET skal være sat i produktion")
            self.jwt_secret = "dev-only-insecure-secret-change-me"
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
