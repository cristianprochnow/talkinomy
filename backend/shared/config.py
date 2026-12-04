"""Configuração única via variáveis de ambiente."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    workspace_dir: Path = Path("./data")
    llm_base_url: str = "http://ollama:11434/v1"
    ollama_base_url: str = "http://ollama:11434"
    llm_model: str = "qwen2.5:14b"
    vlm_model: str = "qwen2.5vl:7b"
    llm_timeout: float = 900

    whisper_model: str = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"
    whisper_compute_type: str = "int8_float16"
    whisper_device: str = "cuda"

    tts_engine: str = "piper"
    piper_voice_pt_br: str = "pt_BR-faber-medium"
    piper_voice_en_us: str = "en_US-lessac-medium"
    piper_voice_dir: Path = Path("/root/.cache/piper")

    image_model: str = "stabilityai/sdxl-turbo"
    image_enabled: bool = True
    slide_theme: str = "light_academic"
    slides_per_hour: int = 10

    chunk_minutes: int = 20
    chunk_max_tokens: int = 8000
    max_upload_bytes: int = 10 * 1024 * 1024 * 1024
    scene_threshold: float = 0.3
    max_slide_frames: int = 400
    hash_distance: int = 6

    pipeline_mode: str = "real"
    department_retries: int = 2
    stub_fail_department: str = ""
    worker_heartbeat_sec: int = 30
    upload_chunk_bytes: int = 4 * 1024 * 1024
    conceptual_steps: int = 2
    heartbeat_path: Path | None = None

    allowed_extensions: tuple[str, ...] = Field(
        default=(".mp4", ".mkv", ".webm", ".mov")
    )

    @field_validator("pipeline_mode")
    @classmethod
    def _mode(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"real", "stub"}:
            raise ValueError("PIPELINE_MODE deve ser real ou stub")
        return normalized

    @field_validator("tts_engine")
    @classmethod
    def _tts(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized != "piper":
            raise ValueError("TTS_ENGINE suportado nesta versão: piper")
        return normalized

    def job_dir(self, job_id: str) -> Path:
        return self.workspace_dir / "jobs" / job_id

    def queue_path(self) -> Path:
        return self.workspace_dir / "queue.md"

    def progress_path(self, job_id: str) -> Path:
        return self.job_dir(job_id) / "PROGRESS.md"

    def heartbeat_file(self) -> Path:
        if self.heartbeat_path is not None:
            return self.heartbeat_path
        return self.workspace_dir / ".worker_heartbeat"

    def ensure_workspace(self) -> None:
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        (self.workspace_dir / "jobs").mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
