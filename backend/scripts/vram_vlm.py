"""Lê um slide com o VLM e confirma que a VRAM volta a cair depois do keep_alive 0."""

from __future__ import annotations

import asyncio
import base64
import subprocess
from pathlib import Path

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
    images = sorted(Path("/data/workspace/jobs").glob("*/temp/frames/slide_*.png"))
    if not images:
        raise SystemExit("Nenhum frame de slide encontrado.")
    image = images[-1]
    client = OllamaClient("http://ollama:11434", 600)
    guard = VramGuard(client)
    model = "qwen2.5vl:7b"
    guard.note_ollama(model)
    print("VRAM antes", memory(), flush=True)
    encoded = base64.b64encode(image.read_bytes()).decode("ascii")
    answer = await client.chat(
        model,
        "Read this slide. Reply with one short sentence.",
        images=[encoded],
        keep_alive="30s",
    )
    print("VLM", answer.strip().replace("\n", " ")[:400], flush=True)
    print("VRAM com o modelo", memory(), flush=True)
    await guard.release()
    print("VRAM depois", memory(), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
