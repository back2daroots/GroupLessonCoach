from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://grouplesson:grouplesson_dev@localhost:5432/grouplesson"
    redis_url: str = "redis://localhost:6379/0"
    media_root: Path = Path("media")
    secret_key: str = "dev-secret-change-in-production"

    openai_api_key: str = ""
    openai_transcribe_model: str = "gpt-4o-mini-transcribe"
    openai_report_model: str = "gpt-4o-mini"
    use_openai_diarization: bool = False

    magic_link_base_url: str = "http://localhost:3000"  # frontend URL for magic link


settings = Settings()
