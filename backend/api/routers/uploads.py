"""Upload em blocos direto para o disco. O vídeo inteiro não entra na RAM."""

from __future__ import annotations

import shutil
from pathlib import Path

import aiofiles
from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from api.services.jobs import language_or_raise, safe_filename
from shared.config import get_settings
from shared.ids import new_ulid
from shared.schemas.jobs import QueueJob, UploadResult
from shared.state.progress_tracker import ProgressTracker
from shared.state.queue_store import QueueStore
from shared.timeutil import now_iso

router = APIRouter(prefix="/api/v1", tags=["uploads"])


@router.post("/uploads", response_model=UploadResult, status_code=201)
async def upload_video(
    file: UploadFile = File(...),
    language: str = Form(...),
) -> UploadResult:
    settings = get_settings()
    try:
        selected = language_or_raise(language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    filename = safe_filename(file.filename)
    extension = Path(filename).suffix.lower()
    if extension not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Formato não suportado. Use mp4, mkv, webm ou mov.",
        )

    content_length = _content_length(file)
    if content_length is not None and content_length > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="O vídeo excede o tamanho máximo de 10 GB.")
    if content_length == 0:
        raise HTTPException(status_code=400, detail="O arquivo está vazio.")

    job_id = new_ulid()
    directory = settings.job_dir(job_id)
    target = directory / "input" / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    (directory / "temp").mkdir(parents=True, exist_ok=True)
    (directory / "output").mkdir(parents=True, exist_ok=True)

    written = 0
    try:
        async with aiofiles.open(target, "wb") as handle:
            while True:
                chunk = await file.read(settings.upload_chunk_bytes)
                if not chunk:
                    break
                written += len(chunk)
                if written > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="O vídeo excede o tamanho máximo de 10 GB.",
                    )
                await handle.write(chunk)
    except HTTPException:
        shutil.rmtree(directory, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(directory, ignore_errors=True)
        raise HTTPException(status_code=500, detail="Falha ao gravar o vídeo.") from exc
    finally:
        await file.close()

    if written == 0:
        shutil.rmtree(directory, ignore_errors=True)
        raise HTTPException(status_code=400, detail="O arquivo está vazio.")

    created = now_iso()
    ProgressTracker(settings.progress_path(job_id), directory).create(
        job_id=job_id,
        original_filename=filename,
        language=selected,
    )
    QueueStore(settings.queue_path()).enqueue(
        QueueJob(
            id=job_id,
            original_filename=filename,
            language=selected,
            status="queued",
            created_at=created,
        )
    )
    return UploadResult(
        job_id=job_id,
        status="queued",
        original_filename=filename,
        language=selected,
    )


def _content_length(file: UploadFile) -> int | None:
    headers = getattr(file, "headers", None)
    if headers is None:
        return None
    raw = headers.get("content-length")
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None
