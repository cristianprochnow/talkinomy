"""Uma resposta curta do LLM e a descarga da VRAM."""

from __future__ import annotations

import asyncio
import subprocess

from pipeline.clients.ollama_client import OllamaClient
from pipeline.vram import VramGuard


def memory() -> str:
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader"],
        check=False,
        capture_output=True,
        text=True,
    )
    return (result.stdout or result.stderr).strip()


async def main() -> None:
    client = OllamaClient("http://ollama:11434", 600)
    guard = VramGuard(client)
    model = "qwen2.5:14b"
    guard.note_ollama(model)
    print("VRAM antes", memory(), flush=True)
    answer = await client.chat(model, "Reply with exactly: pronto", keep_alive="30s")
    print("LLM", answer.strip().replace("\n", " ")[:200], flush=True)
    print("VRAM com o modelo", memory(), flush=True)
    await guard.release()
    print("VRAM depois", memory(), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
