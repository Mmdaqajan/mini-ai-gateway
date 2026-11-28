from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Mini AI Gateway"
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/mini_ai_gateway"
    default_user_id: str = "default-user"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    provider_a_name: str = "provider_a"
    provider_a_base_url: str = "https://openrouter.ai/api/v1"
    provider_a_api_key: str = ""
    provider_a_public_model: str = "gpt-mini"
    provider_a_model: str = "openrouter/free"

    provider_b_name: str = "provider_b"
    provider_b_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    provider_b_api_key: str = ""
    provider_b_public_model: str = "claude-fast"
    provider_b_model: str = "gemini-2.5-flash"

    provider_timeout_seconds: float = 60.0

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
