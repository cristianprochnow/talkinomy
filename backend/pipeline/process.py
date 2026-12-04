"""Subprocessos assíncronos para FFmpeg, LibreOffice, Mermaid e Graphviz."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping


async def run_command(
    args: list[str],
    *,
    timeout: float,
    env: Mapping[str, str] | None = None,
) -> str:
    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=None if env is None else dict(env),
    )
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.wait()
        raise TimeoutError(f"Comando excedeu {timeout:.0f}s: {args[0]}") from None
    text = (stderr or b"").decode(errors="replace")
    output = (stdout or b"").decode(errors="replace")
    if process.returncode != 0:
        tail = (text or output)[-1500:]
        raise RuntimeError(f"{args[0]} saiu com código {process.returncode}: {tail}")
    return text + "\n" + output
