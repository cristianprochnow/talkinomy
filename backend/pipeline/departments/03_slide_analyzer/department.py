"""Lê cada slide com o VLM e descarrega o modelo ao fim da etapa."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from pipeline.context import JobContext
from pipeline.department import BaseDepartment
from pipeline.jsonutil import parse_json_object
from shared.timeutil import format_clock

DEPARTMENT_ID = "slide_analyzer"


class SlideAnalyzer(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        if ctx.settings.pipeline_mode == "stub":
            self.maybe_fail_stub(self.id, ctx.settings.stub_fail_department)
            slides = [
                {
                    "index": 1,
                    "timestamp_sec": 30.0,
                    "image": "temp/frames/slide_0001.png",
                    "text": "Definição do conceito e o exemplo que será resolvido.",
                    "visual_description": "Quadro com três blocos: problema, mecanismo e exemplo.",
                },
                {
                    "index": 2,
                    "timestamp_sec": 180.0,
                    "image": "temp/frames/slide_0002.png",
                    "text": "Passos do exemplo e o limite da ideia.",
                    "visual_description": "Fluxo da esquerda para a direita, da entrada ao resultado.",
                },
            ]
            if ctx.language == "en-us":
                slides[0]["text"] = "Definition of the concept and the example that will be solved."
                slides[0]["visual_description"] = "Board with three blocks: problem, mechanism, example."
                slides[1]["text"] = "Example steps and the limit of the idea."
                slides[1]["visual_description"] = "Left-to-right flow from input to result."
            _write(ctx.root, slides)
            ctx.step(self.id, "Simulação: 2 slides lidos.", 100)
            return "Simulação: leitura visual de 2 slides gravada."

        media = json.loads((ctx.root / "temp" / "media.json").read_text(encoding="utf-8"))
        frames = media.get("frames", [])
        if not frames:
            _write(ctx.root, [])
            return "Nenhum frame de slide para ler."

        ctx.vram.note_ollama(ctx.settings.vlm_model)
        analyzed: list[dict[str, object]] = []
        total = len(frames)
        for index, frame in enumerate(frames, start=1):
            image_path = ctx.root / str(frame["path"])
            timestamp = float(frame["timestamp_sec"])
            parsed = await _read_slide(ctx, image_path)
            analyzed.append(
                {
                    "index": index,
                    "timestamp_sec": timestamp,
                    "image": frame["path"],
                    "text": parsed.get("text", ""),
                    "visual_description": parsed.get("visual_description", ""),
                }
            )
            ctx.step(
                self.id,
                (
                    f"Slide {index}/{total} analisado com {ctx.settings.vlm_model} "
                    f"(timestamp {format_clock(timestamp)})."
                ),
                round(index / total * 100, 1),
            )
        _write(ctx.root, analyzed)
        return f"{len(analyzed)} slides lidos e vinculados ao timestamp do vídeo."


async def _read_slide(ctx: JobContext, image_path: Path) -> dict:
    if not image_path.is_file():
        return {"text": "", "visual_description": "Imagem ausente."}
    encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompt = _prompt(ctx.language)
    raw = await ctx.ollama.chat(
        ctx.settings.vlm_model,
        prompt,
        images=[encoded],
        json_mode=True,
    )
    try:
        loaded = parse_json_object(raw)
    except (ValueError, json.JSONDecodeError):
        return {"text": raw.strip(), "visual_description": ""}
    return {
        "text": str(loaded.get("text", "")).strip(),
        "visual_description": str(loaded.get("visual_description", "")).strip(),
    }


def _prompt(language: str) -> str:
    if language == "en-us":
        return (
            "Read this lecture slide. Reply as JSON with keys text and visual_description. "
            "text is the faithful transcription, including tables and code. "
            "visual_description explains diagrams or charts. If the frame is only a camera, "
            "leave text empty and say so in visual_description. Do not invent content."
        )
    return (
        "Leia este slide de aula. Responda em JSON com as chaves text e visual_description. "
        "text é a transcrição fiel, incluindo tabelas e código. "
        "visual_description explica diagramas ou gráficos. Se o quadro for só a câmera, "
        "deixe text vazio e diga isso em visual_description. Não invente conteúdo."
    )


def _write(root: Path, slides: list[dict[str, object]]) -> None:
    path = root / "temp" / "slides_analysis.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"slides": slides}, ensure_ascii=False, indent=2), encoding="utf-8")


DEPARTMENT = SlideAnalyzer()
