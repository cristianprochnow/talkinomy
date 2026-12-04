"""Aplicação FastAPI. Todo I/O de rede e disco nas rotas é assíncrono."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from api.routers import downloads, events, health, jobs, uploads
from shared.config import get_settings
from shared.state.queue_store import QueueStore


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    settings.ensure_workspace()
    QueueStore(settings.queue_path()).ensure()
    yield


def create_app() -> FastAPI:
    application = FastAPI(title="Talkinomy", lifespan=lifespan)
    application.include_router(health.router)
    application.include_router(uploads.router)
    application.include_router(jobs.router)
    application.include_router(events.router)
    application.include_router(downloads.router)
    return application


app = create_app()
