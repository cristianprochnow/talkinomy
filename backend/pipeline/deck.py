"""Plano de slides validado antes de desenhar qualquer arquivo."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

VisualKind = Literal["none", "mermaid", "graphviz", "conceptual"]


class SlideSpec(BaseModel):
    title: str
    bullets: list[str] = Field(default_factory=list)
    speaker_notes: str = ""
    visual: VisualKind = "none"
    visual_source: str = ""
    section: str = ""


class DeckFile(BaseModel):
    title: str
    slides: list[SlideSpec] = Field(default_factory=list)


def target_slide_count(duration_sec: float, slides_per_hour: int) -> int:
    hours = max(duration_sec, 60.0) / 3600
    return max(4, int(round(hours * slides_per_hour)))


def sanitize_deck(deck: DeckFile, *, max_slides: int, max_conceptual: int) -> DeckFile:
    slides: list[SlideSpec] = []
    conceptual = 0
    for raw in deck.slides[:max_slides]:
        title = " ".join(raw.title.split()).strip() or "Tópico"
        bullets = []
        for bullet in raw.bullets:
            cleaned = " ".join(bullet.split()).strip(" -•")
            if not cleaned:
                continue
            if len(cleaned) > 110:
                cleaned = cleaned[:107].rstrip() + "..."
            bullets.append(cleaned)
            if len(bullets) == 5:
                break
        visual = raw.visual
        source = raw.visual_source.strip()
        if visual != "none" and not source:
            visual = "none"
        if visual == "conceptual":
            conceptual += 1
            if conceptual > max_conceptual:
                visual = "none"
                source = ""
        notes = " ".join(raw.speaker_notes.split())
        if len(notes) > 2000:
            notes = notes[:1997].rstrip() + "..."
        slides.append(
            SlideSpec(
                title=title[:120],
                bullets=bullets,
                speaker_notes=notes,
                visual=visual,
                visual_source=source if visual != "none" else "",
                section=" ".join(raw.section.split())[:80],
            )
        )
    title = " ".join(deck.title.split()).strip() or "Material de estudo"
    return DeckFile(title=title[:160], slides=slides)


def normalize_markdown(title: str, body: str) -> str:
    text = body.replace("\r\n", "\n").strip()
    text = _strip_fence(text)
    if not text.startswith("# "):
        text = f"# {title.strip() or 'Material de estudo'}\n\n{text}"
    if "\n## " not in f"\n{text}":
        text = text.rstrip() + "\n\n## Síntese\n"
    return text.rstrip() + "\n"


def count_words(markdown: str) -> int:
    plain = markdown
    for token in ("#", "*", "_", "`", "|", "-"):
        plain = plain.replace(token, " ")
    return len([word for word in plain.split() if word])


def count_sections(markdown: str) -> int:
    return sum(1 for line in markdown.splitlines() if line.startswith("## "))


def _strip_fence(text: str) -> str:
    if not text.startswith("```"):
        return text
    lines = text.splitlines()
    if lines and lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].startswith("```"):
        lines = lines[:-1]
    return "\n".join(lines).strip()
