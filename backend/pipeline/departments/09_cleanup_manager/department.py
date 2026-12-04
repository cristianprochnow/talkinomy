"""Confere os quatro artefatos e só então apaga o vídeo e os temporários."""

from __future__ import annotations

import shutil
from pathlib import Path

from pipeline.context import JobContext
from pipeline.department import BaseDepartment

DEPARTMENT_ID = "cleanup_manager"
REQUIRED = ("resumo.md", "slides.pptx", "slides.pdf", "audio_resumo.mp3")


class CleanupManager(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        output = ctx.root / "output"
        missing = [
            name
            for name in REQUIRED
            if not (output / name).is_file() or (output / name).stat().st_size == 0
        ]
        if missing:
            raise RuntimeError("Artefatos ausentes ou vazios: " + ", ".join(missing))
        removed_video = _delete_input(ctx.root / "input")
        temp = ctx.root / "temp"
        if temp.exists():
            shutil.rmtree(temp)
        ctx.tracker.mark_video_deleted()
        ctx.step(
            self.id,
            "Quatro artefatos conferidos. Vídeo original e temporários apagados.",
            100,
        )
        return (
            "resumo.md, slides.pptx, slides.pdf e audio_resumo.mp3 conferidos. "
            f"Vídeo original removido ({removed_video} arquivo(s))."
        )


def _delete_input(folder: Path) -> int:
    if not folder.exists():
        return 0
    count = 0
    for path in folder.iterdir():
        if path.is_file():
            path.unlink()
            count += 1
        elif path.is_dir():
            shutil.rmtree(path)
            count += 1
    return count


DEPARTMENT = CleanupManager()
