"""Descarga explícita da GPU entre departamentos."""

from __future__ import annotations

import asyncio
import gc
import logging

from pipeline.clients.ollama_client import OllamaClient

logger = logging.getLogger(__name__)


class VramGuard:
    def __init__(self, ollama: OllamaClient) -> None:
        self.ollama = ollama
        self._ollama_model: str | None = None

    def note_ollama(self, model: str) -> None:
        self._ollama_model = model

    async def release(self) -> None:
        model = self._ollama_model
        self._ollama_model = None
        if model:
            await self.ollama.unload(model)
        await asyncio.to_thread(release_torch)


def release_torch() -> None:
    gc.collect()
    try:
        import torch
    except Exception:
        return
    if torch.cuda.is_available():
        try:
            torch.cuda.empty_cache()
        except Exception:
            logger.warning("Falha ao esvaziar o cache CUDA", exc_info=True)
