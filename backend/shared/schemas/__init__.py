"""Modelos Pydantic do contrato entre API, worker e interface."""

from shared.schemas.jobs import (
    DepartmentState,
    HealthReport,
    JobDetail,
    JobStatus,
    JobSummary,
    Language,
    ProgressDocument,
    QueueFile,
    QueueJob,
    UploadResult,
)

__all__ = [
    "DepartmentState",
    "HealthReport",
    "JobDetail",
    "JobStatus",
    "JobSummary",
    "Language",
    "ProgressDocument",
    "QueueFile",
    "QueueJob",
    "UploadResult",
]
