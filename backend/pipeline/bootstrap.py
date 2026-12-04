"""Baixa modelos que ainda não estão no volume de cache. O modo stub não baixa nada."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

from pipeline.clients.ollama_client import OllamaClient
from shared.config import Settings

logger = logging.getLogger(__name__)

VOICE_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"


async def ensure_runtime(settings: Settings, ollama: OllamaClient) -> None:
    if settings.pipeline_mode != "real":
        return
    for model in (settings.vlm_model, settings.llm_model):
        if await ollama.has_model(model):
            logger.info("Modelo já presente: %s", model)
            continue
        logger.info("Baixando modelo %s", model)
        await ollama.pull(model)
    for voice in (settings.piper_voice_pt_br, settings.piper_voice_en_us):
        await _ensure_voice(settings.piper_voice_dir, voice)


async def _ensure_voice(directory: Path, name: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    model = directory / f"{name}.onnx"
    config = directory / f"{name}.onnx.json"
    if model.is_file() and config.is_file():
        return
    relative = _voice_path(name)
    await _download(f"{VOICE_BASE}/{relative}.onnx", model)
    await _download(f"{VOICE_BASE}/{relative}.onnx.json", config)
    logger.info("Voz Piper pronta: %s", name)


def _voice_path(name: str) -> str:
    locale, speaker, quality = name.split("-", 2)
    language = locale.split("_", 1)[0]
    return f"{language}/{locale}/{speaker}/{quality}/{name}"


async def _download(url: str, destination: Path) -> None:
    temporary = destination.with_suffix(destination.suffix + ".part")
    timeout = httpx.Timeout(None, connect=30)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            with temporary.open("wb") as handle:
                async for chunk in response.aiter_bytes(1024 * 1024):
                    handle.write(chunk)
    temporary.replace(destination)
