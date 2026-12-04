"""Diagramas locais e um lote curto de ilustrações, com descarga da VRAM no fim."""

from __future__ import annotations

import asyncio
import gc
from pathlib import Path

from pipeline.context import JobContext
from pipeline.deck import DeckFile
from pipeline.department import BaseDepartment
from pipeline.images import write_solid_png
from pipeline.process import run_command

DEPARTMENT_ID = "illustration_gen"
_COLORS = {
    "mermaid": (232, 236, 241),
    "graphviz": (236, 241, 232),
    "conceptual": (241, 236, 228),
}


class IllustrationGen(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        deck = DeckFile.model_validate_json((ctx.root / "temp" / "deck.json").read_text(encoding="utf-8"))
        folder = ctx.root / "temp" / "illustrations"
        folder.mkdir(parents=True, exist_ok=True)
        diagrams = 0
        concepts: list[tuple[Path, str]] = []
        for index, slide in enumerate(deck.slides):
            if slide.visual == "none":
                continue
            target = folder / f"slide_{index:03d}.png"
            if ctx.settings.pipeline_mode == "stub":
                write_solid_png(target, _COLORS.get(slide.visual, (232, 236, 241)))
                diagrams += 1
                ctx.step(self.id, f"Ilustração {diagrams} preparada para o slide {index + 1}.", None)
                continue
            if slide.visual == "conceptual":
                if not ctx.settings.image_enabled:
                    ctx.step(self.id, f"Ilustração conceitual do slide {index + 1} omitida por configuração.", None)
                    continue
                concepts.append((target, slide.visual_source))
                continue
            try:
                await _render_diagram(slide.visual, slide.visual_source, target)
            except (RuntimeError, TimeoutError) as exc:
                ctx.step(self.id, f"Diagrama do slide «{slide.title}» não foi renderizado: {exc}")
                continue
            diagrams += 1
            ctx.step(self.id, f"Diagrama {diagrams} renderizado para o slide «{slide.title}».", None)

        if ctx.settings.pipeline_mode != "stub" and concepts:
            await asyncio.to_thread(_render_concepts, ctx.settings.image_model, ctx.settings.conceptual_steps, concepts)
            for offset, _item in enumerate(concepts, start=1):
                ctx.step(self.id, f"Ilustração {offset}/{len(concepts)} renderizada.", None)
        rendered = diagrams + len(concepts)
        return f"{rendered} ilustrações gravadas em temp/illustrations."


async def _render_diagram(kind: str, source: str, target: Path) -> None:
    work = target.with_suffix(".mmd" if kind == "mermaid" else ".dot")
    work.write_text(source.strip() + "\n", encoding="utf-8")
    if kind == "mermaid":
        await run_command(
            ["mmdc", "-i", str(work), "-o", str(target), "-b", "white", "-s", "2"],
            timeout=120,
        )
        return
    await run_command(["dot", "-Tpng", "-o", str(target), str(work)], timeout=60)


def _render_concepts(model_name: str, steps: int, items: list[tuple[Path, str]]) -> None:
    import torch
    from diffusers import AutoPipelineForText2Image

    pipe = AutoPipelineForText2Image.from_pretrained(
        model_name,
        torch_dtype=torch.float16,
        variant="fp16",
    )
    try:
        pipe.enable_attention_slicing()
        pipe.to("cuda")
        for path, prompt in items:
            image = pipe(
                prompt=(
                    "Simple educational illustration, flat shapes, clean background, "
                    f"no text, no watermark, no letters. {prompt}"
                ),
                num_inference_steps=max(1, steps),
                guidance_scale=0.0,
                height=512,
                width=512,
            ).images[0]
            image.save(path)
    finally:
        del pipe
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()


DEPARTMENT = IllustrationGen()
