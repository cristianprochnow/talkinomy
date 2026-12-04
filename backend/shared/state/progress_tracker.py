"""PROGRESS.md: metadados, plano e log vivo de um job."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from filelock import Timeout

from shared.atomic import atomic_write, dump_markdown, lock_for, read_text, split_frontmatter
from shared.departments import DEPARTMENTS
from shared.schemas.jobs import DepartmentState, Language, ProgressDocument
from shared.timeutil import duration_seconds, format_duration, now_iso

STATUS_LABEL = {
    "pending": "[ ] Pendente",
    "running": "[/] Em andamento",
    "completed": "[x] Concluído",
    "error": "[!] Erro",
}

OUTPUTS = (
    ("resumo.md", "output/resumo.md"),
    ("slides.pptx", "output/slides.pptx"),
    ("slides.pdf", "output/slides.pdf"),
    ("audio_resumo.mp3", "output/audio_resumo.mp3"),
)


class ProgressTracker:
    def __init__(self, path: Path, job_dir: Path | None = None) -> None:
        self.path = path
        self.job_dir = job_dir or path.parent

    def create(
        self,
        *,
        job_id: str,
        original_filename: str,
        language: Language,
    ) -> ProgressDocument:
        document = ProgressDocument(
            job_id=job_id,
            original_filename=original_filename,
            language=language,
            status="queued",
            created_at=now_iso(),
            departments=[
                DepartmentState(id=item.id, title=item.title, description=item.description)
                for item in DEPARTMENTS
            ],
        )
        self._write(document)
        return document

    def load(self) -> ProgressDocument:
        try:
            with lock_for(self.path):
                return self._read_unlocked()
        except Timeout as exc:
            raise TimeoutError("Progresso ocupado") from exc

    def load_raw(self) -> str:
        try:
            with lock_for(self.path):
                if not self.path.exists():
                    return ""
                return read_text(self.path)
        except Timeout as exc:
            raise TimeoutError("Progresso ocupado") from exc

    def mark_processing(self) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            document.status = "processing"
            document.started_at = document.started_at or now_iso()
            document.finished_at = None
            document.error = None

        return self._mutate(mutate)

    def mark_completed(self) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            document.status = "completed"
            document.finished_at = now_iso()
            document.error = None
            document.current_department = None
            recompute(document)
            document.overall_progress_pct = 100

        return self._mutate(mutate)

    def mark_failed(self, message: str) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            document.status = "failed"
            document.error = message
            document.finished_at = now_iso()
            recompute(document)

        return self._mutate(mutate)

    def mark_video_deleted(self) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            document.raw_video_deleted = True

        return self._mutate(mutate)

    def prepare_retry(self) -> ProgressDocument:
        """Mantém departamentos concluídos e reabre o primeiro que falhou."""

        def mutate(document: ProgressDocument) -> None:
            document.status = "queued"
            document.error = None
            document.finished_at = None
            reopening = False
            for department in document.departments:
                if department.status == "completed" and not reopening:
                    continue
                reopening = True
                department.status = "pending"
                department.started_at = None
                department.finished_at = None
                department.duration_sec = None
                department.progress_pct = 0
                department.summary = None
                if department.steps and not department.steps[-1].startswith("Reenfileirado"):
                    department.steps.append("Reenfileirado para nova tentativa.")
            recompute(document)

        return self._mutate(mutate)

    def reset_later(self, department_id: str) -> ProgressDocument:
        """Reabre as etapas seguintes para que um rerun não reaproveite artefato velho."""

        def mutate(document: ProgressDocument) -> None:
            found = False
            for department in document.departments:
                if not found:
                    if department.id == department_id:
                        found = True
                    continue
                department.status = "pending"
                department.started_at = None
                department.finished_at = None
                department.duration_sec = None
                department.progress_pct = 0
                department.summary = None
                department.steps = []
            recompute(document)

        return self._mutate(mutate)

    def start_department(self, department_id: str) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            department = _find(document, department_id)
            department.status = "running"
            department.started_at = now_iso()
            department.finished_at = None
            department.duration_sec = None
            department.progress_pct = 0
            department.summary = None
            recompute(document)

        return self._mutate(mutate)

    def add_step(
        self,
        department_id: str,
        message: str,
        progress_pct: float | None = None,
    ) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            department = _find(document, department_id)
            department.steps.append(message)
            if progress_pct is not None:
                department.progress_pct = max(0, min(100, progress_pct))
            recompute(document)

        return self._mutate(mutate)

    def complete_department(self, department_id: str, summary: str) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            department = _find(document, department_id)
            department.status = "completed"
            department.finished_at = now_iso()
            department.duration_sec = duration_seconds(department.started_at, department.finished_at)
            department.progress_pct = 100
            department.summary = summary
            recompute(document)

        return self._mutate(mutate)

    def fail_department(self, department_id: str, message: str) -> ProgressDocument:
        def mutate(document: ProgressDocument) -> None:
            department = _find(document, department_id)
            department.status = "error"
            department.finished_at = now_iso()
            department.duration_sec = duration_seconds(department.started_at, department.finished_at)
            department.summary = message
            department.steps.append(f"Erro: {message}")
            document.status = "failed"
            document.error = message
            document.finished_at = now_iso()
            recompute(document)

        return self._mutate(mutate)

    def _mutate(self, mutate: Callable[[ProgressDocument], None]) -> ProgressDocument:
        try:
            with lock_for(self.path):
                document = self._read_unlocked()
                mutate(document)
                self._write(document)
                return document
        except Timeout as exc:
            raise TimeoutError("Progresso ocupado") from exc

    def _read_unlocked(self) -> ProgressDocument:
        if not self.path.exists():
            raise FileNotFoundError(self.path)
        data, _body = split_frontmatter(read_text(self.path))
        return ProgressDocument.model_validate(data)

    def _write(self, document: ProgressDocument) -> None:
        payload = document.model_dump(mode="json")
        body = render_progress(document, self.job_dir)
        atomic_write(self.path, dump_markdown(payload, body))


def recompute(document: ProgressDocument) -> None:
    total = len(document.departments) or 1
    accumulated = 0.0
    current: str | None = None
    for department in document.departments:
        if department.status == "completed":
            accumulated += 1
        elif department.status == "running":
            accumulated += max(0.0, min(100.0, department.progress_pct)) / 100
            current = department.id
        elif department.status == "error":
            current = department.id
    document.overall_progress_pct = round(accumulated / total * 100, 1)
    document.current_department = current


def _find(document: ProgressDocument, department_id: str) -> DepartmentState:
    for department in document.departments:
        if department.id == department_id:
            return department
    raise KeyError(department_id)


def first_incomplete(document: ProgressDocument) -> DepartmentState | None:
    for department in document.departments:
        if department.status != "completed":
            return department
    return None


def render_progress(document: ProgressDocument, job_dir: Path) -> str:
    lines = [
        "# Plano completo de execução",
        "",
        "O que será feito neste vídeo:",
        "",
    ]
    for index, department in enumerate(document.departments, start=1):
        lines.append(
            f"{index}. {STATUS_LABEL[department.status]} **{department.title}** — {department.description}"
        )
    lines.extend(["", "# Detalhamento", ""])
    lines.append("O que está sendo feito e o que já foi feito:")
    lines.append("")
    for index, department in enumerate(document.departments, start=1):
        lines.append(f"## {index}. {department.title}")
        lines.append("")
        lines.append(f"- Status: {STATUS_LABEL[department.status]}")
        lines.append(f"- Início: {department.started_at or '—'}")
        lines.append(f"- Fim: {department.finished_at or '—'}")
        lines.append(f"- Duração: {format_duration(department.duration_sec)}")
        lines.append(f"- Progresso parcial: {department.progress_pct:.0f}%")
        lines.append("")
        if department.steps:
            lines.append("### Sub-etapas")
            lines.append("")
            for step in department.steps:
                lines.append(f"- {step}")
            lines.append("")
        if department.summary:
            lines.append("### Resultado")
            lines.append("")
            lines.append(department.summary)
            lines.append("")
    lines.extend(["# Artefatos finais e limpeza", ""])
    for label, relative in OUTPUTS:
        path = job_dir / relative
        exists = path.is_file() and path.stat().st_size > 0
        mark = "[x]" if exists else "[ ]"
        lines.append(f"- {mark} `{label}`")
    deleted = "sim" if document.raw_video_deleted else "não"
    lines.append(f"- Vídeo original apagado: **{deleted}**")
    if document.error:
        lines.extend(["", f"Erro do job: {document.error}"])
    return "\n".join(lines).rstrip()
