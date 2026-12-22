from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app:app@localhost:5432/whatsapp_ai"
    db_pool_size: int = 5
    db_max_overflow: int = 0
    db_pool_timeout: float = 30.0
    llm_provider: str = "fake"
    llm_timeout_seconds: float = 30.0
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    openrouter_api_key: str = ""
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openai/gpt-4o-mini"


@lru_cache
def get_settings() -> Settings:
    return Settings()
