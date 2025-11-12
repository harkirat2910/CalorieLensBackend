from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    APP_NAME: str = "Food Logging Backend POC"
    API_PREFIX: str = "/api"
    DB_URL: str = "sqlite:///./foodlog.db"
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://127.0.0.1:5173", "*"]
    UPLOAD_DIR: str = "./uploads"

    # Optional: pick up .env if present
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

@lru_cache
def get_settings() -> Settings:
    return Settings()
