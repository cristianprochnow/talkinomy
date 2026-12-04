"""Apresentação clara, fonte Carlito, poucos bullets e a figura à direita."""

from __future__ import annotations

from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from pipeline.deck import DeckFile

BG = RGBColor(0xF7, 0xF5, 0xF2)
INK = RGBColor(0x1C, 0x19, 0x17)
NAVY = RGBColor(0x1E, 0x3A, 0x5F)
MUTED = RGBColor(0x57, 0x53, 0x4E)
FONT = "Carlito"
WIDTH = Inches(13.333)
HEIGHT = Inches(7.5)


def build_pptx(deck: DeckFile, illustrations: Path, destination: Path, *, language: str = "pt-br") -> None:
    presentation = Presentation()
    presentation.slide_width = WIDTH
    presentation.slide_height = HEIGHT
    blank = presentation.slide_layouts[6]
    _title_slide(presentation, blank, deck.title, len(deck.slides), language)
    total = len(deck.slides) + 1
    for index, slide_spec in enumerate(deck.slides, start=1):
        image = illustrations / f"slide_{index - 1:03d}.png"
        _content_slide(
            presentation,
            blank,
            slide_spec,
            image if image.is_file() else None,
            index + 1,
            total,
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    presentation.save(destination)


def _title_slide(presentation: Presentation, layout, title: str, count: int, language: str) -> None:
    slide = presentation.slides.add_slide(layout)
    _background(slide)
    _bar(slide)
    box = slide.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.5), Inches(2.4))
    frame = box.text_frame
    frame.word_wrap = True
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.LEFT
    _run(paragraph, title, 40, INK, bold=True)
    subtitle = frame.add_paragraph()
    if language == "en-us":
        subtitle_text = "Study material"
        meta = f"{count} content slides"
    else:
        subtitle_text = "Material de estudo"
        meta = f"{count} slides de conteúdo"
    _run(subtitle, subtitle_text, 20, NAVY, bold=False)
    note = frame.add_paragraph()
    _run(note, meta, 16, MUTED, bold=False)
    _footer(slide, 1, count + 1)


def _content_slide(presentation, layout, spec, image: Path | None, number: int, total: int) -> None:
    slide = presentation.slides.add_slide(layout)
    _background(slide)
    _bar(slide)
    if spec.section:
        label = slide.shapes.add_textbox(Inches(0.55), Inches(0.28), Inches(8), Inches(0.35))
        paragraph = label.text_frame.paragraphs[0]
        _run(paragraph, spec.section.upper(), 12, NAVY, bold=True)
    title_box = slide.shapes.add_textbox(Inches(0.55), Inches(0.6), Inches(12), Inches(0.9))
    _run(title_box.text_frame.paragraphs[0], spec.title, 28, INK, bold=True)
    has_image = image is not None
    text_width = Inches(6.3) if has_image else Inches(11.8)
    body = slide.shapes.add_textbox(Inches(0.55), Inches(1.7), text_width, Inches(5.0))
    frame = body.text_frame
    frame.word_wrap = True
    bullets = spec.bullets or [" "]
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(12)
        _run(paragraph, f"•  {bullet}", 20, INK, bold=False)
    if has_image:
        slide.shapes.add_picture(str(image), Inches(7.15), Inches(1.75), width=Inches(5.5))
    if spec.speaker_notes:
        notes = slide.notes_slide.notes_text_frame
        notes.text = spec.speaker_notes
    _footer(slide, number, total)


def _background(slide) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG


def _bar(slide) -> None:
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Emu(0), Emu(0), Inches(0.12), HEIGHT)
    shape.fill.solid()
    shape.fill.fore_color.rgb = NAVY
    shape.line.fill.background()


def _footer(slide, number: int, total: int) -> None:
    box = slide.shapes.add_textbox(Inches(0.55), Inches(7.05), Inches(12), Inches(0.3))
    _run(box.text_frame.paragraphs[0], f"Talkinomy    {number} / {total}", 12, MUTED, bold=False)


def _run(paragraph, text: str, size: int, color: RGBColor, *, bold: bool) -> None:
    run = paragraph.add_run()
    run.text = text
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    properties = run._r.get_or_add_rPr()
    for tag in ("latin", "ea", "cs"):
        element = properties.find(qn(f"a:{tag}"))
        if element is None:
            element = etree.SubElement(properties, qn(f"a:{tag}"))
        element.set("typeface", FONT)
