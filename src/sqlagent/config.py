"""Settings loaded from .env (see .env.example)."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    pg_host: str = "localhost"
    pg_port: int = 5432
    pg_database: str = "shopdb"
    shop_owner_password: SecretStr
    agent_ro_password: SecretStr

    statement_timeout_ms: int = 5000
    row_limit: int = 500
    max_retries: int = 2

    llm_provider: str = ""
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = ""  # empty = Anthropic directly; set for an Anthropic-compatible provider

    def conninfo(self, role: str) -> str:
        """libpq connection string for 'shop_owner' or 'agent_ro'."""
        passwords = {
            "shop_owner": self.shop_owner_password,
            "agent_ro": self.agent_ro_password,
        }
        if role not in passwords:
            raise ValueError(f"unknown role {role!r}")
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_database} "
            f"user={role} password={passwords[role].get_secret_value()}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
