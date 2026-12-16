from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    google_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    jwt_secret: str = "dev-change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    database_url: str = "sqlite:///./app.db"
    checkpoint_path: str = "./checkpoints.sqlite"
    storage_dir: str = "./storage"
    max_upload_bytes: int = 1_000_000


@lru_cache
def get_settings() -> Settings:
    return Settings()


def litellm_model_name(model: str) -> str:
    """Return a LiteLLM model id. A bare Gemini name gets the gemini/ prefix."""
    cleaned = model.strip()
    if "/" not in cleaned:
        return f"gemini/{cleaned}"
    return cleaned
