from fastapi import APIRouter, HTTPException

from api.services.jobs import JobConflict, JobNotFound, job_detail, list_summaries, remove_job, retry_job
from shared.config import get_settings
from shared.schemas.jobs import JobDetail, JobSummary

router = APIRouter(prefix="/api/v1", tags=["jobs"])


@router.get("/jobs", response_model=list[JobSummary])
async def list_jobs() -> list[JobSummary]:
    return list_summaries(get_settings())


@router.get("/jobs/{job_id}", response_model=JobDetail)
async def get_job(job_id: str) -> JobDetail:
    try:
        return job_detail(get_settings(), job_id)
    except JobNotFound as exc:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.") from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=503, detail="Arquivo de progresso ocupado.") from exc


@router.delete("/jobs/{job_id}", status_code=204)
async def delete_job(job_id: str) -> None:
    try:
        remove_job(get_settings(), job_id)
    except JobNotFound as exc:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.") from exc
    except JobConflict as exc:
        raise HTTPException(
            status_code=409,
            detail="Só é possível remover vídeos na fila ou com erro.",
        ) from exc


@router.post("/jobs/{job_id}/retry", response_model=JobSummary)
async def retry(job_id: str) -> JobSummary:
    try:
        return retry_job(get_settings(), job_id)
    except JobNotFound as exc:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.") from exc
    except JobConflict as exc:
        raise HTTPException(
            status_code=409,
            detail="Só é possível reprocessar um vídeo que falhou.",
        ) from exc
