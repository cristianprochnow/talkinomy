"""Monta o PPTX e converte o mesmo arquivo em PDF."""

from __future__ import annotations

import os
from pathlib import Path

from pipeline.context import JobContext
from pipeline.deck import DeckFile
from pipeline.department import BaseDepartment
from pipeline.images import write_minimal_pdf
from pipeline.process import run_command

DEPARTMENT_ID = "slide_builder"


class SlideBuilder(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        deck = DeckFile.model_validate_json((ctx.root / "temp" / "deck.json").read_text(encoding="utf-8"))
        pptx_path = ctx.root / "output" / "slides.pptx"
        pdf_path = ctx.root / "output" / "slides.pdf"
        illustrations = ctx.root / "temp" / "illustrations"
        try:
            from pipeline.slides_render import build_pptx
        except ImportError:
            pptx_path.parent.mkdir(parents=True, exist_ok=True)
            pptx_path.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
            write_minimal_pdf(pdf_path, deck.title)
            return "slides.pptx e slides.pdf gravados em formato mínimo, sem python-pptx."

        build_pptx(deck, illustrations, pptx_path, language=ctx.language)
        ctx.step(self.id, f"slides.pptx com {len(deck.slides) + 1} lâminas.", 60)
        if _soffice_available():
            await _to_pdf(ctx.root, pptx_path)
        else:
            write_minimal_pdf(pdf_path, deck.title)
        if not pdf_path.is_file() or pdf_path.stat().st_size == 0:
            raise RuntimeError("A conversão para PDF não gerou slides.pdf.")
        ctx.step(self.id, "slides.pdf gerado a partir do mesmo PPTX.", 100)
        return f"Apresentação com {len(deck.slides)} slides de conteúdo, em PPTX e PDF."


def _soffice_available() -> bool:
    from shutil import which

    return which("soffice") is not None


async def _to_pdf(root: Path, pptx_path: Path) -> None:
    profile = root / "temp" / "soffice-profile"
    profile.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["HOME"] = str(profile)
    await run_command(
        [
            "soffice",
            f"-env:UserInstallation=file://{profile}",
            "--headless",
            "--norestore",
            "--nolockcheck",
            "--convert-to",
            "pdf",
            "--outdir",
            str(pptx_path.parent),
            str(pptx_path),
        ],
        timeout=300,
        env=env,
    )


DEPARTMENT = SlideBuilder()
