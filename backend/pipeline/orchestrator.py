"""Fila FIFO: um vídeo e uma etapa por vez, com retomada e descarga de VRAM."""

from __future__ import annotations

import asyncio
import logging
import shutil
import signal

import httpx

from pipeline.bootstrap import ensure_runtime
from pipeline.clients.ollama_client import OllamaClient
from pipeline.context import JobContext
from pipeline.department import BaseDepartment
from pipeline.registry import load_departments
from pipeline.vram import VramGuard
from shared.atomic import atomic_write
from shared.config import Settings, get_settings
from shared.departments import partial_paths
from shared.schemas.jobs import QueueJob
from shared.state.progress_tracker import ProgressTracker
from shared.state.publish import publish_progress
from shared.state.queue_store import QueueStore
from shared.timeutil import now_iso

logger = logging.getLogger(__name__)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    settings = get_settings()
    settings.ensure_workspace()
    QueueStore(settings.queue_path()).ensure()
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    heartbeat = asyncio.create_task(_heartbeat(settings, stop))
    ollama = OllamaClient(settings.ollama_base_url, settings.llm_timeout)
    try:
        while not stop.is_set():
            try:
                await ensure_runtime(settings, ollama)
                break
            except (httpx.HTTPError, OSError, TimeoutError):
                logger.exception("Modelos ainda indisponíveis. Nova tentativa em 10s.")
                await asyncio.sleep(10)
        departments = load_departments()
        while not stop.is_set():
            worked = await process_available(settings, ollama, departments)
            if worked or stop.is_set():
                continue
            try:
                await asyncio.wait_for(stop.wait(), timeout=2)
            except asyncio.TimeoutError:
                continue
    finally:
        stop.set()
        heartbeat.cancel()
        await asyncio.gather(heartbeat, return_exceptions=True)


async def process_available(
    settings: Settings,
    ollama: OllamaClient | None = None,
    departments: list[BaseDepartment] | None = None,
) -> bool:
    store = QueueStore(settings.queue_path())
    store.ensure()
    job = store.processing_job()
    if job is None:
        job = store.claim_next()
    if job is None:
        return False
    client = ollama or OllamaClient(settings.ollama_base_url, settings.llm_timeout)
    loaded = departments or load_departments()
    try:
        await execute_job(settings, job, client, loaded)
    except Exception:
        logger.exception("Falha interna no job %s", job.id)
        try:
            store.update_job(job.id, status="failed", error="Falha interna do worker.")
        except Exception:
            logger.exception("Não foi possível marcar o job %s como failed", job.id)
    return True


async def execute_job(
    settings: Settings,
    job: QueueJob,
    ollama: OllamaClient,
    departments: list[BaseDepartment],
) -> None:
    tracker = ProgressTracker(settings.progress_path(job.id), settings.job_dir(job.id))
    tracker.mark_processing()
    publish_progress(settings, job.id)
    ctx = JobContext(
        settings=settings,
        job=job,
        tracker=tracker,
        ollama=ollama,
        vram=VramGuard(ollama),
    )
    try:
        for department in departments:
            document = tracker.load()
            state = next(item for item in document.departments if item.id == department.id)
            if state.status == "completed":
                logger.info("Pulando %s, já concluído", department.id)
                continue
            _clear_later(ctx, department.id)
            tracker.reset_later(department.id)
            if not await _attempt(ctx, department):
                return
        tracker.mark_completed()
        publish_progress(settings, job.id)
        logger.info("Job %s concluído", job.id)
    except Exception as exc:
        logger.exception("Job %s interrompido", job.id)
        tracker.mark_failed(str(exc))
        publish_progress(settings, job.id)
    finally:
        await ctx.vram.release()


async def _attempt(ctx: JobContext, department: BaseDepartment) -> bool:
    tries = ctx.settings.department_retries + 1
    for attempt in range(tries):
        department.clean_partial(ctx.root)
        ctx.tracker.start_department(department.id)
        ctx.publish()
        try:
            if attempt:
                ctx.step(department.id, f"Nova tentativa {attempt + 1} após erro transitório.")
            summary = await department.run(ctx)
        except Exception as exc:
            await ctx.vram.release()
            if _is_transient(exc) and attempt < tries - 1:
                ctx.step(department.id, f"Falha transitória: {exc}")
                logger.warning("Tentativa %s de %s falhou: %s", attempt + 1, department.id, exc)
                continue
            ctx.tracker.fail_department(department.id, str(exc))
            ctx.publish()
            logger.exception("Departamento %s falhou", department.id)
            return False
        await ctx.vram.release()
        ctx.tracker.complete_department(department.id, summary)
        ctx.publish()
        return True
    return False


def _clear_later(ctx: JobContext, department_id: str) -> None:
    found = False
    for department in ctx.tracker.load().departments:
        if not found:
            if department.id == department_id:
                found = True
            continue
        for relative in partial_paths(department.id):
            path = ctx.root / relative
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            elif path.exists():
                path.unlink()


def _is_transient(exc: BaseException) -> bool:
    if isinstance(exc, (TimeoutError, asyncio.TimeoutError, ConnectionError, httpx.TimeoutException, httpx.TransportError)):
        return True
    text = str(exc).lower()
    return "out of memory" in text or "cuda error" in text


async def _heartbeat(settings: Settings, stop: asyncio.Event) -> None:
    while not stop.is_set():
        atomic_write(settings.heartbeat_file(), f"{now_iso()}\n{settings.pipeline_mode}\n")
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except asyncio.TimeoutError:
            continue


if __name__ == "__main__":
    asyncio.run(main())
