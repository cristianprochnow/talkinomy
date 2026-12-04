"""Map-reduce por janela de tempo. O LLM sai da VRAM ao fim da etapa."""

from __future__ import annotations

import json
from pathlib import Path

from pipeline.chunking import Segment, SlideNote, build_chunks
from pipeline.context import JobContext
from pipeline.deck import DeckFile, sanitize_deck, target_slide_count
from pipeline.department import BaseDepartment
from pipeline.jsonutil import parse_json_object
from pipeline.stub_content import sample_deck, sample_outline
from shared.timeutil import format_clock

DEPARTMENT_ID = "content_organizer"


class ContentOrganizer(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        if ctx.settings.pipeline_mode == "stub":
            self.maybe_fail_stub(self.id, ctx.settings.stub_fail_department)
            outline = sample_outline(ctx.language, ctx.job.original_filename)
            deck = sample_deck(ctx.language, ctx.job.original_filename)
            _store(ctx.root, outline, deck, chunk_count=1)
            ctx.step(self.id, "Simulação: 1 bloco sintetizado e o plano de slides gravado.", 100)
            return "Simulação: síntese e plano de 4 slides gravados."

        media = json.loads((ctx.root / "temp" / "media.json").read_text(encoding="utf-8"))
        transcript = json.loads((ctx.root / "temp" / "transcript.json").read_text(encoding="utf-8"))
        analysis = json.loads((ctx.root / "temp" / "slides_analysis.json").read_text(encoding="utf-8"))
        segments = [
            Segment(start=float(item["start"]), end=float(item["end"]), text=str(item["text"]))
            for item in transcript.get("segments", [])
            if str(item.get("text", "")).strip()
        ]
        if not segments:
            raise RuntimeError("Não há fala transcrita para organizar.")
        slides = [
            SlideNote(
                timestamp_sec=float(item["timestamp_sec"]),
                text=str(item.get("text", "")),
                visual_description=str(item.get("visual_description", "")),
            )
            for item in analysis.get("slides", [])
        ]
        duration = float(media.get("duration_sec") or 0)
        chunks = build_chunks(
            duration,
            segments,
            slides,
            window_sec=ctx.settings.chunk_minutes * 60,
            max_tokens=ctx.settings.chunk_max_tokens,
        )
        ctx.vram.note_ollama(ctx.settings.llm_model)
        partials: list[str] = []
        partial_dir = ctx.root / "temp" / "partials"
        partial_dir.mkdir(parents=True, exist_ok=True)
        total = len(chunks)
        for chunk in chunks:
            summary = await ctx.ollama.chat(
                ctx.settings.llm_model,
                _map_prompt(ctx, chunk, total),
            )
            (partial_dir / f"chunk_{chunk.index:03d}.md").write_text(summary.strip() + "\n", encoding="utf-8")
            partials.append(summary.strip())
            ctx.step(
                self.id,
                (
                    f"Chunk {chunk.index}/{total} sintetizado "
                    f"({format_clock(chunk.start)}–{format_clock(chunk.end)})."
                ),
                round(chunk.index / total * 70, 1),
            )
        merged = await _reduce_markdown(ctx, partials)
        wanted = target_slide_count(duration, ctx.settings.slides_per_hour)
        deck = await _slides_from_markdown(ctx, merged, wanted, max(1, len(chunks)))
        _store(ctx.root, merged, deck, chunk_count=len(chunks))
        ctx.step(self.id, f"Plano final com {len(deck.slides)} slides.", 100)
        return (
            f"{len(chunks)} blocos sintetizados e {len(deck.slides)} slides planejados "
            f"para cerca de {ctx.settings.slides_per_hour} slides por hora."
        )


async def _reduce_markdown(ctx: JobContext, partials: list[str]) -> str:
    current = partials
    while len(current) > 4:
        groups: list[str] = []
        for start in range(0, len(current), 4):
            batch = current[start : start + 4]
            groups.append(
                await ctx.ollama.chat(ctx.settings.llm_model, _merge_prompt(ctx.language, batch))
            )
            ctx.step(DEPARTMENT_ID, f"Grupo de resumos {len(groups)} consolidado.", 80)
        current = groups
    return await ctx.ollama.chat(ctx.settings.llm_model, _final_prompt(ctx.language, current))


async def _slides_from_markdown(
    ctx: JobContext,
    markdown: str,
    wanted: int,
    max_conceptual: int,
) -> DeckFile:
    headings = "\n".join(line for line in markdown.splitlines() if line.startswith("#"))
    body = markdown[: ctx.settings.chunk_max_tokens * 4]
    prompt = _slide_prompt(ctx.language, wanted, headings, body)
    last_error = "JSON inválido"
    for _attempt in range(3):
        raw = await ctx.ollama.chat(ctx.settings.llm_model, prompt, json_mode=True)
        try:
            loaded = parse_json_object(raw)
            deck = sanitize_deck(
                DeckFile.model_validate(loaded),
                max_slides=wanted,
                max_conceptual=max_conceptual,
            )
        except (ValueError, json.JSONDecodeError, Exception) as exc:
            last_error = str(exc)
            prompt = _repair_prompt(ctx.language, wanted, raw, last_error)
            continue
        if not deck.slides:
            last_error = "nenhum slide"
            prompt = _repair_prompt(ctx.language, wanted, raw, last_error)
            continue
        return deck
    raise RuntimeError(f"O plano de slides não ficou válido: {last_error}")


def _store(root: Path, outline: str, deck: DeckFile, chunk_count: int) -> None:
    temp = root / "temp"
    temp.mkdir(parents=True, exist_ok=True)
    (temp / "outline.md").write_text(outline.strip() + "\n", encoding="utf-8")
    (temp / "deck.json").write_text(
        deck.model_dump_json(indent=2),
        encoding="utf-8",
    )
    manifest = temp / "chunks"
    manifest.mkdir(parents=True, exist_ok=True)
    (manifest / "manifest.json").write_text(
        json.dumps({"chunks": chunk_count}, indent=2),
        encoding="utf-8",
    )


def _map_prompt(ctx: JobContext, chunk, total: int) -> str:
    speech = "\n".join(
        f"[{format_clock(segment.start)}] {segment.text}" for segment in chunk.segments
    ) or "(sem fala neste intervalo)"
    visual = "\n".join(
        f"[{format_clock(slide.timestamp_sec)}] {slide.text}\nDiagrama: {slide.visual_description}"
        for slide in chunk.slides
    ) or "(sem slide neste intervalo)"
    if ctx.language == "en-us":
        return (
            f"You are writing study notes for part {chunk.index} of {total} "
            f"({format_clock(chunk.start)} to {format_clock(chunk.end)}).\n"
            "Keep definitions, the instructor's examples, numbers, and the hierarchy of ideas.\n"
            "Write Markdown in English with ## and ### headings. No preamble.\n\n"
            f"Speech:\n{speech}\n\nSlides:\n{visual}"
        )
    return (
        f"Você está escrevendo o material de estudo da parte {chunk.index} de {total} "
        f"({format_clock(chunk.start)} a {format_clock(chunk.end)}).\n"
        "Preserve definições, exemplos do professor, números e a hierarquia das ideias.\n"
        "Escreva Markdown em português do Brasil, com títulos ## e ###. Sem preâmbulo.\n\n"
        f"Fala:\n{speech}\n\nSlides:\n{visual}"
    )


def _merge_prompt(language: str, partials: list[str]) -> str:
    joined = "\n\n---\n\n".join(partials)
    if language == "en-us":
        return (
            "Merge these partial lecture notes into one Markdown text in English. "
            "Keep examples and definitions. Use ## headings. No preamble.\n\n" + joined
        )
    return (
        "Una estes resumos parciais em um único Markdown em português do Brasil. "
        "Preserve exemplos e definições. Use títulos ##. Sem preâmbulo.\n\n" + joined
    )


def _final_prompt(language: str, partials: list[str]) -> str:
    joined = "\n\n---\n\n".join(partials)
    if language == "en-us":
        return (
            "Write the final study note in English Markdown. Start with a single # title. "
            "Use ## sections. Keep the worked examples, the definitions, and the limits of each idea. "
            "Do not mention that you are a model. No preamble outside the note.\n\n" + joined
        )
    return (
        "Escreva o resumo final em Markdown, em português do Brasil. Comece com um único título #. "
        "Use seções ##. Conserve os exemplos resolvidos, as definições e o limite de cada ideia. "
        "Não diga que você é um modelo. Não escreva nada fora do resumo.\n\n" + joined
    )


def _slide_prompt(language: str, wanted: int, headings: str, body: str) -> str:
    schema = (
        '{"title": "...", "slides": [{"title": "...", "section": "...", "bullets": ["..."], '
        '"speaker_notes": "...", "visual": "none|mermaid|graphviz|conceptual", "visual_source": "..."}]}'
    )
    if language == "en-us":
        return (
            f"Build {wanted} teaching slides as JSON: {schema}. "
            "Each slide has at most 5 short bullets, no paragraphs. "
            "visual mermaid or graphviz only for a real structure; conceptual at most once per section, "
            "with an English image prompt and no words inside the picture. "
            "speaker_notes carry the example that does not fit on the slide.\n\n"
            f"Headings:\n{headings}\n\nNotes:\n{body}"
        )
    return (
        f"Monte {wanted} slides didáticos em JSON: {schema}. "
        "Cada slide tem no máximo 5 bullets curtos, sem parágrafos. "
        "visual mermaid ou graphviz só quando houver estrutura real; conceptual no máximo uma vez por seção, "
        "com o prompt da imagem em inglês e sem palavras dentro da figura. "
        "speaker_notes guardam o exemplo que não cabe no slide.\n\n"
        f"Títulos:\n{headings}\n\nResumo:\n{body}"
    )


def _repair_prompt(language: str, wanted: int, raw: str, error: str) -> str:
    if language == "en-us":
        return (
            f"The previous JSON was invalid ({error}). Return only a valid JSON object with {wanted} slides. "
            "bullets is an array of short strings. visual is none, mermaid, graphviz, or conceptual.\n\n"
            f"Previous output:\n{raw[:4000]}"
        )
    return (
        f"O JSON anterior era inválido ({error}). Devolva só um objeto JSON válido com {wanted} slides. "
        "bullets é uma lista de frases curtas. visual é none, mermaid, graphviz ou conceptual.\n\n"
        f"Saída anterior:\n{raw[:4000]}"
    )


DEPARTMENT = ContentOrganizer()
