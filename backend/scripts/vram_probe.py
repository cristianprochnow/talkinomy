"""Sonda curta: extrai mídia, transcreve e mostra a VRAM antes e depois de soltar o modelo."""

from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path

from pipeline.context import JobContext
from pipeline.clients.ollama_client import OllamaClient
from pipeline.registry import load_departments
from pipeline.vram import VramGuard
from shared.config import Settings
from shared.ids import new_ulid
from shared.schemas.jobs import QueueJob
from shared.state.progress_tracker import ProgressTracker
from shared.state.queue_store import QueueStore
from shared.timeutil import now_iso


def memory() -> str:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"],
        check=False,
        capture_output=True,
        text=True,
    )
    return (result.stdout or result.stderr).strip()


async def main() -> None:
    settings = Settings(
        workspace_dir=Path("/data/workspace"),
        pipeline_mode="real",
        ollama_base_url="http://ollama:11434",
        piper_voice_dir=Path("/root/.cache/piper"),
        department_retries=0,
    )
    settings.ensure_workspace()
    job_id = new_ulid()
    root = settings.job_dir(job_id)
    (root / "input").mkdir(parents=True)
    (root / "output").mkdir()
    source = Path("/data/aula-fala.mp4")
    target = root / "input" / "aula-fala.mp4"
    target.write_bytes(source.read_bytes())
    ProgressTracker(settings.progress_path(job_id), root).create(
        job_id=job_id,
        original_filename="aula-fala.mp4",
        language="en-us",
    )
    QueueStore(settings.queue_path()).enqueue(
        QueueJob(id=job_id, original_filename="aula-fala.mp4", language="en-us", created_at=now_iso())
    )
    ollama = OllamaClient(settings.ollama_base_url, 120)
    ctx = JobContext(
        settings=settings,
        job=QueueStore(settings.queue_path()).get(job_id),
        tracker=ProgressTracker(settings.progress_path(job_id), root),
        ollama=ollama,
        vram=VramGuard(ollama),
    )
    departments = {item.id: item for item in load_departments()}
    print("VRAM antes", memory(), flush=True)
    summary = await departments["media_extractor"].run(ctx)
    print("MIDIA", summary, flush=True)
    print("VRAM antes do Whisper", memory(), flush=True)
    try:
        summary = await departments["audio_transcriber"].run(ctx)
        print("WHISPER", summary, flush=True)
    finally:
        await ctx.vram.release()
        print("VRAM depois de soltar o Whisper", memory(), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
