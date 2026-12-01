"""Application configuration loaded from environment variables."""

import os
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = bool(os.environ.get("VERCEL"))
DEFAULT_DB_URL = (
    "sqlite:////tmp/aeris.db"
    if IS_VERCEL
    else f"sqlite:///{(BASE_DIR / 'aeris.db').as_posix()}"
)
DEFAULT_DATA_DIR = Path("/tmp/aeris_data") if IS_VERCEL else (BASE_DIR / "data")


class Settings(BaseSettings):
    """AERIS runtime settings with safe local and serverless defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    aeris_env: str = "development"
    aeris_host: str = "127.0.0.1"
    aeris_port: int = 8000
    aeris_cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = DEFAULT_DB_URL

    upload_dir: str = str(DEFAULT_DATA_DIR / "uploads")
    processed_dir: str = str(DEFAULT_DATA_DIR / "processed")
    export_dir: str = str(DEFAULT_DATA_DIR / "exports")

    max_image_upload_mb: int = 50
    max_video_upload_mb: int = 150
    max_archive_upload_mb: int = 150

    use_yolo: bool = True
    yolo_model_path: str = "yolov8n.pt"
    yolo_confidence_threshold: float = 0.25
    damage_model_path: str = ""
    video_frame_interval_seconds: float = 2.0
    video_max_frames: int = 12

    osrm_base_url: str = ""
    default_routing_speed_kmh: float = 30.0

    llm_provider: str = "none"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 15

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.aeris_cors_origins.split(",") if o.strip()]

    def ensure_directories(self) -> None:
        for path_str in (self.upload_dir, self.processed_dir, self.export_dir):
            Path(path_str).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
