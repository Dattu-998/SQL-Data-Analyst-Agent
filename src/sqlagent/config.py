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
    pg_sslmode: str = ""        # "require" for a hosted database such as Supabase
    pg_user_suffix: str = ""    # Supabase pooler logins are "<role>.<project-ref>": set ".<project-ref>"
    shop_owner_password: SecretStr = SecretStr("")   # only setup and data loading need it
    agent_ro_password: SecretStr

    statement_timeout_ms: int = 5000
    row_limit: int = 500
    max_retries: int = 2

    llm_provider: str = ""
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_base_url: str = ""  # empty = Anthropic directly; set for an Anthropic-compatible provider

    # Hosting
    cors_origins: str = ""          # comma-separated origins allowed to call the API from a browser
    ask_limit_per_hour: int = 0     # POST /ask requests per client IP per hour; 0 = no limit

    def conninfo(self, role: str) -> str:
        """libpq connection string for 'shop_owner' or 'agent_ro'."""
        passwords = {
            "shop_owner": self.shop_owner_password,
            "agent_ro": self.agent_ro_password,
        }
        if role not in passwords:
            raise ValueError(f"unknown role {role!r}")
        info = (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_database} "
            f"user={role}{self.pg_user_suffix} password={passwords[role].get_secret_value()}"
        )
        return info + (f" sslmode={self.pg_sslmode}" if self.pg_sslmode else "")


@lru_cache
def get_settings() -> Settings:
    return Settings()
