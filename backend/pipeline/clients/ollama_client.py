"""Cliente assíncrono do Ollama, com descarga imediata de VRAM."""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, timeout: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    async def chat(
        self,
        model: str,
        prompt: str,
        *,
        images: list[str] | None = None,
        json_mode: bool = False,
        keep_alive: str | int = "15m",
    ) -> str:
        message: dict[str, object] = {"role": "user", "content": prompt}
        if images:
            message["images"] = images
        payload: dict[str, object] = {
            "model": model,
            "messages": [message],
            "stream": False,
            "keep_alive": keep_alive,
            "options": {"temperature": 0.2},
        }
        if json_mode:
            payload["format"] = "json"
        timeout = httpx.Timeout(self.timeout, connect=30)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            body = response.json()
        content = body.get("message", {}).get("content", "")
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"Ollama devolveu resposta vazia para {model}.")
        return content

    async def unload(self, model: str) -> None:
        payload = {"model": model, "keep_alive": 0, "prompt": " "}
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(f"{self.base_url}/api/generate", json=payload)
                if response.status_code >= 400:
                    logger.warning("Descarga do %s respondeu %s", model, response.status_code)
        except httpx.HTTPError:
            logger.warning("Não foi possível descarregar %s da VRAM", model, exc_info=True)

    async def pull(self, model: str) -> None:
        timeout = httpx.Timeout(None, connect=30)
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/api/pull",
                json={"name": model, "stream": True},
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line:
                        logger.info("ollama pull %s: %s", model, line[:240])

    async def has_model(self, model: str) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                names = [item.get("name", "") for item in response.json().get("models", [])]
        except httpx.HTTPError:
            return False
        base = model.split(":")[0]
        return any(name == model or name.startswith(base + ":") for name in names)
