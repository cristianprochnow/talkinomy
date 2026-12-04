"""Montagem das respostas de job a partir dos arquivos Markdown."""

from __future__ import annotations

import shutil
from pathlib import Path

from shared.config import Settings
from shared.departments import DEPARTMENT_BY_ID
from shared.ids import is_ulid
from shared.schemas.jobs import JobDetail, JobSummary, Language, QueueJob
from shared.state.progress_tracker import ProgressTracker
from shared.state.publish import publish_progress
from shared.state.queue_store import QueueConflict, QueueStore, queue_position


class JobNotFound(Exception):
    pass


class JobConflict(Exception):
    def __init__(self, status: str) -> None:
        self.status = status
        super().__init__(status)


def require_job_id(job_id: str) -> str:
    if not is_ulid(job_id):
        raise JobNotFound(job_id)
    return job_id


def summary_from(job: QueueJob, jobs: list[QueueJob]) -> JobSummary:
    title = None
    if job.current_department and job.current_department in DEPARTMENT_BY_ID:
        title = DEPARTMENT_BY_ID[job.current_department].title
    return JobSummary(
        id=job.id,
        original_filename=job.original_filename,
        language=job.language,
        status=job.status,
        overall_progress_pct=job.overall_progress_pct,
        current_department=job.current_department,
        current_department_title=title,
        created_at=job.created_at,
        started_at=job.started_at,
        finished_at=job.finished_at,
        raw_video_deleted=job.raw_video_deleted,
        error=job.error,
        queue_position=queue_position(jobs, job.id),
    )


def list_summaries(settings: Settings) -> list[JobSummary]:
    jobs = QueueStore(settings.queue_path()).list_jobs()
    return [summary_from(job, jobs) for job in jobs]


def job_detail(settings: Settings, job_id: str) -> JobDetail:
    require_job_id(job_id)
    store = QueueStore(settings.queue_path())
    jobs = store.list_jobs()
    job = next((item for item in jobs if item.id == job_id), None)
    if job is None:
        raise JobNotFound(job_id)
    base = summary_from(job, jobs)
    tracker = ProgressTracker(settings.progress_path(job_id), settings.job_dir(job_id))
    try:
        document = tracker.load()
        raw = tracker.load_raw()
    except FileNotFoundError:
        return JobDetail(**base.model_dump(), departments=[], progress_markdown="")
    return JobDetail(
        **base.model_dump(),
        departments=document.departments,
        progress_markdown=raw,
    )


def sync_queue(settings: Settings, job_id: str) -> None:
    publish_progress(settings, job_id)


def remove_job(settings: Settings, job_id: str) -> None:
    require_job_id(job_id)
    store = QueueStore(settings.queue_path())
    try:
        store.remove(job_id)
    except KeyError as exc:
        raise JobNotFound(job_id) from exc
    except QueueConflict as exc:
        raise JobConflict(exc.args[0] if exc.args else "conflict") from exc
    directory = settings.job_dir(job_id)
    if directory.exists():
        shutil.rmtree(directory)


def retry_job(settings: Settings, job_id: str) -> JobSummary:
    require_job_id(job_id)
    store = QueueStore(settings.queue_path())
    if store.get(job_id) is None:
        raise JobNotFound(job_id)
    progress = settings.progress_path(job_id)
    if not progress.exists():
        raise JobNotFound(job_id)
    try:
        store.requeue(job_id)
    except QueueConflict as exc:
        raise JobConflict(str(exc)) from exc
    ProgressTracker(progress, settings.job_dir(job_id)).prepare_retry()
    sync_queue(settings, job_id)
    jobs = store.list_jobs()
    job = next(item for item in jobs if item.id == job_id)
    return summary_from(job, jobs)


def safe_filename(name: str | None) -> str:
    raw = Path(name or "video.mp4").name
    cleaned = "".join(char if char.isalnum() or char in "._- " else "_" for char in raw)
    cleaned = cleaned.strip("._ ") or "video.mp4"
    return cleaned[:180]


def language_or_raise(value: str) -> Language:
    if value not in {"pt-br", "en-us"}:
        raise ValueError("Idioma deve ser pt-br ou en-us")
    return value  # type: ignore[return-value]
