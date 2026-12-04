"""Copia o progresso detalhado para o índice da fila, sem segurar os dois locks."""

from __future__ import annotations

from shared.config import Settings
from shared.state.progress_tracker import ProgressTracker
from shared.state.queue_store import QueueStore


def publish_progress(settings: Settings, job_id: str) -> None:
    document = ProgressTracker(settings.progress_path(job_id), settings.job_dir(job_id)).load()
    QueueStore(settings.queue_path()).update_job(
        job_id,
        status=document.status,
        overall_progress_pct=document.overall_progress_pct,
        current_department=document.current_department,
        started_at=document.started_at,
        finished_at=document.finished_at,
        raw_video_deleted=document.raw_video_deleted,
        error=document.error,
        language=document.language,
        original_filename=document.original_filename,
    )
