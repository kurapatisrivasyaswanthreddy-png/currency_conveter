"""Application settings, loaded from environment variables or a `.env` file.

Every value here can be overridden without touching code, e.g.:
    FRANKFURTER_BASE_URL=https://api.frankfurter.dev/v1
"""

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
# On Vercel the code folder is read-only; only /tmp is writable. The database is rebuilt there
# from the official seed files (app/data/*.json) when an instance starts.
_DB_FILE = Path("/tmp/globetax.db") if os.environ.get("VERCEL") else BACKEND_DIR / "globetax.db"
DEFAULT_DATABASE_URL = f"sqlite:///{_DB_FILE.as_posix()}"
# Built website (frontend `npm run build` copied here by the deploy script); served by the API
# so the site and the API share one address. Absent during local development.
FRONTEND_DIST = BACKEND_DIR / "frontend_dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "GlobeTax API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Exchange-rate provider (Phase 1: Frankfurter, https://frankfurter.dev/)
    frankfurter_base_url: str = "https://api.frankfurter.dev/v1"
    http_timeout_seconds: float = 10.0
    # The currency list changes rarely, so it is cached in memory for this long.
    currency_cache_ttl_seconds: int = 3600

    # Fallback market rates for currencies the ECB does not publish (currency-api, no key).
    # Comma-separated mirrors, tried in order. {tag} = "latest" or YYYY-MM-DD, {base} = e.g. usd
    market_rates_urls: str = (
        "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{tag}/v1/currencies/{base}.json,"
        "https://{tag}.currency-api.pages.dev/v1/currencies/{base}.json"
    )

    # EU VAT rates (European Commission TEDB SOAP service, official, no key)
    tedb_url: str = "https://ec.europa.eu/taxation_customs/tedb/ws/"
    tedb_timeout_seconds: float = 20.0
    tedb_cache_ttl_seconds: int = 6 * 3600

    # Phase 5: official import tariffs (no API key)
    uk_tariff_url: str = "https://www.trade-tariff.service.gov.uk/api/v2"
    us_hts_url: str = "https://hts.usitc.gov/reststop"
    tariff_timeout_seconds: float = 20.0

    # Phase 3 database. Default: a SQLite file backend/globetax.db (nothing to install).
    # PostgreSQL example: postgresql+psycopg://globetax:PASSWORD@localhost:5432/globetax
    database_url: str = DEFAULT_DATABASE_URL

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
