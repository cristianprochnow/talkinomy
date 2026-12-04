from pipeline.chunking import Segment, SlideNote, build_chunks
from pipeline.deck import DeckFile, SlideSpec, count_sections, normalize_markdown, sanitize_deck, target_slide_count
from pipeline.text_speech import markdown_to_sections


def test_chunks_follow_the_clock():
    segments = [
        Segment(start=minute * 60, end=minute * 60 + 10, text=f"fala {minute}")
        for minute in (1, 25, 50, 75)
    ]
    slides = [SlideNote(timestamp_sec=30 * 60, text="quadro", visual_description="fluxo")]
    chunks = build_chunks(100 * 60, segments, slides, window_sec=20 * 60, max_tokens=8000)
    assert len(chunks) == 5
    assert slides[0] in chunks[1].slides
    assert segments[0] in chunks[0].segments
    assert segments[-1] in chunks[3].segments


def test_slide_target_matches_the_hour_rate():
    assert target_slide_count(4 * 3600, 10) == 40
    assert target_slide_count(120, 10) == 4


def test_sanitize_deck_keeps_short_bullets_and_one_concept_per_chunk():
    deck = DeckFile(
        title="  Aula   ",
        slides=[
            SlideSpec(
                title="Ideia",
                bullets=["  um  ", "dois", "três", "quatro", "cinco", "seis"],
                visual="conceptual",
                visual_source="a clean diagram",
                speaker_notes="nota",
            ),
            SlideSpec(title="Outra", visual="conceptual", visual_source="another"),
            SlideSpec(title="Solto", visual="mermaid", visual_source=""),
        ],
    )
    clean = sanitize_deck(deck, max_slides=10, max_conceptual=1)
    assert clean.title == "Aula"
    assert len(clean.slides[0].bullets) == 5
    assert clean.slides[0].visual == "conceptual"
    assert clean.slides[1].visual == "none"
    assert clean.slides[2].visual == "none"


def test_markdown_and_speech_drop_code_and_tables():
    raw = """## sem título principal

Texto **importante** da aula.

```
segredo = 1
```

| a | b |
| --- | --- |
| 1 | 2 |

Um exemplo numérico com o valor 42.
"""
    markdown = normalize_markdown("Aula", raw)
    assert markdown.startswith("# Aula\n")
    assert count_sections(markdown) >= 1
    spoken = " ".join(markdown_to_sections(markdown, "pt-br"))
    assert "importante" in spoken
    assert "segredo" not in spoken
    assert "omitido" in spoken
    assert "| a | b |" not in spoken
    assert "42" in spoken
