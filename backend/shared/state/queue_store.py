"""Fila FIFO em queue.md, com escrita atômica e file lock."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from filelock import Timeout

from shared.atomic import atomic_write, dump_markdown, lock_for, read_text, split_frontmatter
from shared.schemas.jobs import QueueFile, QueueJob
from shared.timeutil import now_iso


class QueueConflict(Exception):
    """Operação recusada pelo estado atual do job."""


class QueueStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def ensure(self) -> None:
        if self.path.exists():
            return
        self._write(QueueFile())

    def list_jobs(self) -> list[QueueJob]:
        return self._read().jobs

    def get(self, job_id: str) -> QueueJob | None:
        for job in self.list_jobs():
            if job.id == job_id:
                return job
        return None

    def enqueue(self, job: QueueJob) -> QueueJob:
        def mutate(document: QueueFile) -> None:
            if any(item.id == job.id for item in document.jobs):
                raise QueueConflict("Job já está na fila")
            document.jobs.append(job)

        self._update(mutate)
        return job

    def remove(self, job_id: str) -> QueueJob:
        removed: list[QueueJob] = []

        def mutate(document: QueueFile) -> None:
            match = next((item for item in document.jobs if item.id == job_id), None)
            if match is None:
                raise KeyError(job_id)
            if match.status in {"processing", "completed"}:
                raise QueueConflict(match.status)
            document.jobs = [item for item in document.jobs if item.id != job_id]
            removed.append(match)

        self._update(mutate)
        return removed[0]

    def claim_next(self) -> QueueJob | None:
        claimed: list[QueueJob] = []

        def mutate(document: QueueFile) -> None:
            if any(item.status == "processing" for item in document.jobs):
                return
            waiting = sorted(
                (item for item in document.jobs if item.status == "queued"),
                key=lambda item: item.created_at,
            )
            if not waiting:
                return
            target = waiting[0]
            target.status = "processing"
            target.started_at = target.started_at or now_iso()
            target.error = None
            claimed.append(target)

        self._update(mutate)
        return claimed[0] if claimed else None

    def processing_job(self) -> QueueJob | None:
        """Garante um único processing. Extras voltam para a fila."""
        kept: list[QueueJob] = []

        def mutate(document: QueueFile) -> None:
            running = sorted(
                (item for item in document.jobs if item.status == "processing"),
                key=lambda item: item.started_at or item.created_at,
            )
            if len(running) > 1:
                for extra in running[1:]:
                    extra.status = "queued"
            if running:
                kept.append(running[0])

        self._update(mutate)
        return kept[0] if kept else None

    def update_job(self, job_id: str, **fields: object) -> QueueJob:
        updated: list[QueueJob] = []

        def mutate(document: QueueFile) -> None:
            match = next((item for item in document.jobs if item.id == job_id), None)
            if match is None:
                raise KeyError(job_id)
            for key, value in fields.items():
                setattr(match, key, value)
            updated.append(match)

        self._update(mutate)
        return updated[0]

    def requeue(self, job_id: str) -> QueueJob:
        updated: list[QueueJob] = []

        def mutate(document: QueueFile) -> None:
            match = next((item for item in document.jobs if item.id == job_id), None)
            if match is None:
                raise KeyError(job_id)
            if match.status != "failed":
                raise QueueConflict(match.status)
            match.status = "queued"
            match.finished_at = None
            match.error = None
            updated.append(match)

        self._update(mutate)
        return updated[0]

    def _update(self, mutate: Callable[[QueueFile], None]) -> QueueFile:
        try:
            with lock_for(self.path):
                document = self._read_unlocked()
                mutate(document)
                self._write(document)
                return document
        except Timeout as exc:
            raise TimeoutError("Fila ocupada") from exc

    def _read(self) -> QueueFile:
        try:
            with lock_for(self.path):
                return self._read_unlocked()
        except Timeout as exc:
            raise TimeoutError("Fila ocupada") from exc

    def _read_unlocked(self) -> QueueFile:
        if not self.path.exists():
            return QueueFile()
        data, _body = split_frontmatter(read_text(self.path))
        return QueueFile.model_validate(data or {})

    def _write(self, document: QueueFile) -> None:
        payload = document.model_dump(mode="json")
        atomic_write(self.path, dump_markdown(payload, render_queue(document)))


def queue_position(jobs: list[QueueJob], job_id: str) -> int | None:
    waiting = sorted(
        (item for item in jobs if item.status == "queued"),
        key=lambda item: item.created_at,
    )
    for index, item in enumerate(waiting, start=1):
        if item.id == job_id:
            return index
    return None


def render_queue(document: QueueFile) -> str:
    lines = [
        "# Fila",
        "",
        "Um vídeo por vez, na ordem de chegada. Esta página é regenerada a cada atualização.",
        "",
    ]
    if not document.jobs:
        lines.append("Nenhum vídeo na fila.")
        return "\n".join(lines)

    groups = (
        ("processing", "Em processamento"),
        ("queued", "Na fila"),
        ("completed", "Concluídos"),
        ("failed", "Com erro"),
        ("cancelled", "Cancelados"),
    )
    labels = {
        "queued": "na fila",
        "processing": "em processamento",
        "completed": "concluído",
        "failed": "com erro",
        "cancelled": "cancelado",
    }
    for status, title in groups:
        members = [item for item in document.jobs if item.status == status]
        if status == "queued":
            members.sort(key=lambda item: item.created_at)
        if not members:
            continue
        lines.append(f"## {title}")
        lines.append("")
        for index, item in enumerate(members, start=1):
            position = f"{index}. " if status == "queued" else "- "
            lines.append(
                f"{position}**{item.original_filename}** — {labels[item.status]} — "
                f"{item.overall_progress_pct:.0f}% — `{item.language}` — `{item.id}`"
            )
        lines.append("")
    return "\n".join(lines).rstrip()
