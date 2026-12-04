"""Contexto de um job passado a cada departamento."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pipeline.clients.ollama_client import OllamaClient
from pipeline.vram import VramGuard
from shared.config import Settings
from shared.schemas.jobs import QueueJob
from shared.state.progress_tracker import ProgressTracker
from shared.state.publish import publish_progress


@dataclass
class JobContext:
    settings: Settings
    job: QueueJob
    tracker: ProgressTracker
    ollama: OllamaClient
    vram: VramGuard

    @property
    def root(self) -> Path:
        return self.settings.job_dir(self.job.id)

    @property
    def language(self) -> str:
        return self.job.language

    def input_video(self) -> Path:
        folder = self.root / "input"
        if not folder.is_dir():
            raise FileNotFoundError("Pasta de entrada ausente.")
        files = sorted(path for path in folder.iterdir() if path.is_file())
        if not files:
            raise FileNotFoundError("Vídeo de entrada ausente.")
        return files[0]

    def step(self, department_id: str, message: str, progress_pct: float | None = None) -> None:
        self.tracker.add_step(department_id, message, progress_pct)
        self.publish()

    def publish(self) -> None:
        publish_progress(self.settings, self.job.id)
