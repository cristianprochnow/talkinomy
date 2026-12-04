"""Monta resumo.md a partir do outline, sem carregar outro modelo."""

from __future__ import annotations

import json

from pipeline.context import JobContext
from pipeline.deck import count_sections, count_words, normalize_markdown
from pipeline.department import BaseDepartment

DEPARTMENT_ID = "markdown_builder"


class MarkdownBuilder(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        outline_path = ctx.root / "temp" / "outline.md"
        if not outline_path.is_file():
            raise FileNotFoundError("Outline da síntese não encontrado.")
        deck_path = ctx.root / "temp" / "deck.json"
        title = ctx.job.original_filename
        if deck_path.is_file():
            title = str(json.loads(deck_path.read_text(encoding="utf-8")).get("title") or title)
        markdown = normalize_markdown(title, outline_path.read_text(encoding="utf-8"))
        if count_words(markdown) < 20:
            raise RuntimeError("O resumo ficou curto demais para ser publicado.")
        target = ctx.root / "output" / "resumo.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown, encoding="utf-8")
        words = count_words(markdown)
        sections = count_sections(markdown)
        ctx.step(self.id, f"Resumo com {words} palavras e {sections} seções.", 100)
        return f"resumo.md gravado com {words} palavras e {sections} seções."


DEPARTMENT = MarkdownBuilder()
