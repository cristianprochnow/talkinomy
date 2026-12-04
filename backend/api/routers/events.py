"""SSE com o snapshot da fila e do progresso sempre que um Markdown muda."""

from __future__ import annotations

import asyncio
import json
import logging

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from api.services.jobs import job_detail, list_summaries
from shared.config import Settings, get_settings
from shared.timeutil import now_iso

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["events"])


@router.get("/events/stream")
async def stream(request: Request) -> StreamingResponse:
    settings = get_settings()

    async def generate():
        yield _event(settings)
        changes: asyncio.Queue[object] = asyncio.Queue()

        async def watch() -> None:
            try:
                from watchfiles import awatch
            except ImportError:
                while True:
                    await asyncio.sleep(2)
                    await changes.put(True)
                return
            async for _batch in awatch(settings.workspace_dir, recursive=True, step=300):
                await changes.put(True)

        async def heartbeat() -> None:
            while True:
                await asyncio.sleep(15)
                await changes.put(False)

        tasks = [asyncio.create_task(watch()), asyncio.create_task(heartbeat())]
        try:
            while not await request.is_disconnected():
                item = await changes.get()
                if await request.is_disconnected():
                    break
                if item is False:
                    yield ": ping\n\n"
                else:
                    yield _event(settings)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _event(settings: Settings) -> str:
    details = []
    for summary in list_summaries(settings):
        try:
            details.append(job_detail(settings, summary.id).model_dump(mode="json"))
        except (FileNotFoundError, TimeoutError, ValueError):
            logger.warning("Falha ao ler o progresso de %s", summary.id, exc_info=True)
            details.append(summary.model_dump(mode="json"))
    payload = {"generated_at": now_iso(), "jobs": details}
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
