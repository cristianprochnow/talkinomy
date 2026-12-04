"""Saúde da API, do Ollama, do workspace e do heartbeat do worker."""

from __future__ import annotations

from datetime import datetime, timezone

import httpx

from shared.config import Settings
from shared.schemas.jobs import HealthReport
from shared.timeutil import parse_iso


async def build_health(settings: Settings) -> HealthReport:
    writable = _workspace_writable(settings)
    ollama = await _ollama_status(settings)
    worker, mode = _worker_status(settings)
    degraded = (not writable) or ollama == "down" or worker == "down"
    return HealthReport(
        status="degraded" if degraded else "ok",
        ollama=ollama,
        workspace_writable=writable,
        worker=worker,
        pipeline_mode=mode,
    )


def _workspace_writable(settings: Settings) -> bool:
    try:
        settings.ensure_workspace()
        probe = settings.workspace_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


async def _ollama_status(settings: Settings) -> str:
    url = settings.ollama_base_url.rstrip("/") + "/api/version"
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(url)
            response.raise_for_status()
        return "ok"
    except (httpx.HTTPError, OSError):
        return "down"


def _worker_status(settings: Settings) -> tuple[str, str | None]:
    path = settings.heartbeat_file()
    if not path.exists():
        return "down", None
    try:
        raw = path.read_text(encoding="utf-8").strip().splitlines()
        moment = parse_iso(raw[0] if raw else None)
        mode = raw[1] if len(raw) > 1 else None
    except OSError:
        return "down", None
    if moment is None:
        return "down", mode
    age = (datetime.now(timezone.utc) - moment).total_seconds()
    if age > settings.worker_heartbeat_sec:
        return "down", mode
    return "ok", mode
