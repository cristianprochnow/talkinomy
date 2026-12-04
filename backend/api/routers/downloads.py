from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from api.services.jobs import JobNotFound, require_job_id
from shared.config import get_settings
from shared.state.queue_store import QueueStore

router = APIRouter(prefix="/api/v1", tags=["downloads"])

KINDS: dict[str, tuple[str, str]] = {
    "markdown": ("resumo.md", "text/markdown; charset=utf-8"),
    "pptx": (
        "slides.pptx",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ),
    "pdf": ("slides.pdf", "application/pdf"),
    "audio": ("audio_resumo.mp3", "audio/mpeg"),
}


@router.get("/jobs/{job_id}/download/{kind}")
async def download(job_id: str, kind: str, inline: bool = Query(default=False)) -> FileResponse:
    try:
        require_job_id(job_id)
    except JobNotFound as exc:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.") from exc
    if kind not in KINDS:
        raise HTTPException(status_code=404, detail="Formato não disponível.")
    settings = get_settings()
    if QueueStore(settings.queue_path()).get(job_id) is None:
        raise HTTPException(status_code=404, detail="Vídeo não encontrado.")
    filename, media_type = KINDS[kind]
    path = settings.job_dir(job_id) / "output" / filename
    if not _is_safe_output(settings.job_dir(job_id), path) or not path.is_file():
        raise HTTPException(status_code=404, detail="Arquivo ainda não foi gerado.")
    disposition = "inline" if inline else "attachment"
    return FileResponse(
        path,
        media_type=media_type,
        filename=filename,
        content_disposition_type=disposition,
    )


def _is_safe_output(job_dir: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to((job_dir / "output").resolve())
    except ValueError:
        return False
    return True
