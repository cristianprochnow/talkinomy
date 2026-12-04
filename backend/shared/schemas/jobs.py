"""Contrato persistido no Markdown e devolvido pela API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Language = Literal["pt-br", "en-us"]
JobStatus = Literal["queued", "processing", "completed", "failed", "cancelled"]
DepartmentRunStatus = Literal["pending", "running", "completed", "error"]
VisualKind = Literal["none", "mermaid", "graphviz", "conceptual"]


class DepartmentState(BaseModel):
    id: str
    title: str
    description: str
    status: DepartmentRunStatus = "pending"
    started_at: str | None = None
    finished_at: str | None = None
    duration_sec: float | None = None
    progress_pct: float = 0
    summary: str | None = None
    steps: list[str] = Field(default_factory=list)


class ProgressDocument(BaseModel):
    schema_version: int = 1
    job_id: str
    original_filename: str
    language: Language
    status: JobStatus = "queued"
    overall_progress_pct: float = 0
    current_department: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    raw_video_deleted: bool = False
    error: str | None = None
    departments: list[DepartmentState]


class QueueJob(BaseModel):
    id: str
    original_filename: str
    language: Language
    status: JobStatus = "queued"
    overall_progress_pct: float = 0
    current_department: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    raw_video_deleted: bool = False
    error: str | None = None


class QueueFile(BaseModel):
    schema_version: int = 1
    jobs: list[QueueJob] = Field(default_factory=list)


class JobSummary(BaseModel):
    id: str
    original_filename: str
    language: Language
    status: JobStatus
    overall_progress_pct: float
    current_department: str | None = None
    current_department_title: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
    raw_video_deleted: bool = False
    error: str | None = None
    queue_position: int | None = None


class JobDetail(JobSummary):
    departments: list[DepartmentState] = Field(default_factory=list)
    progress_markdown: str = ""


class UploadResult(BaseModel):
    job_id: str
    status: JobStatus
    original_filename: str
    language: Language


class HealthReport(BaseModel):
    status: Literal["ok", "degraded"]
    api: Literal["ok"] = "ok"
    ollama: Literal["ok", "down"]
    workspace_writable: bool
    worker: Literal["ok", "down"]
    pipeline_mode: str | None = None
