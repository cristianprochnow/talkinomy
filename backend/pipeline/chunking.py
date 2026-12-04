"""Janelas temporais para o map-reduce. Não carrega modelo nenhum."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Segment:
    start: float
    end: float
    text: str


@dataclass
class SlideNote:
    timestamp_sec: float
    text: str
    visual_description: str


@dataclass
class Chunk:
    index: int
    start: float
    end: float
    segments: list[Segment] = field(default_factory=list)
    slides: list[SlideNote] = field(default_factory=list)

    def token_estimate(self) -> int:
        text = "\n".join(segment.text for segment in self.segments)
        text += "\n".join(slide.text + " " + slide.visual_description for slide in self.slides)
        return max(1, len(text) // 4)


def build_chunks(
    duration_sec: float,
    segments: list[Segment],
    slides: list[SlideNote],
    *,
    window_sec: float,
    max_tokens: int,
) -> list[Chunk]:
    span = duration_sec
    if segments:
        span = max(span, max(segment.end for segment in segments))
    if slides:
        span = max(span, max(slide.timestamp_sec for slide in slides))
    if span <= 0:
        span = window_sec

    chunks: list[Chunk] = []
    start = 0.0
    guard = 0
    while start < span - 0.05 and guard < 10000:
        guard += 1
        end = min(span, start + window_sec)
        selected_segments, selected_slides = _slice(segments, slides, start, end)
        estimate = _estimate(selected_segments, selected_slides)
        while estimate > max_tokens and end - start > 90:
            end = start + (end - start) * 0.6
            selected_segments, selected_slides = _slice(segments, slides, start, end)
            estimate = _estimate(selected_segments, selected_slides)
        chunks.append(
            Chunk(
                index=len(chunks) + 1,
                start=start,
                end=end,
                segments=selected_segments,
                slides=selected_slides,
            )
        )
        if end <= start:
            break
        start = end
    if not chunks:
        chunks.append(Chunk(index=1, start=0, end=span, segments=segments, slides=slides))
    return chunks


def _slice(
    segments: list[Segment],
    slides: list[SlideNote],
    start: float,
    end: float,
) -> tuple[list[Segment], list[SlideNote]]:
    selected_segments = [
        segment for segment in segments if segment.end > start and segment.start < end
    ]
    selected_slides = [slide for slide in slides if start <= slide.timestamp_sec < end]
    return selected_segments, selected_slides


def _estimate(segments: list[Segment], slides: list[SlideNote]) -> int:
    text = "\n".join(segment.text for segment in segments)
    text += "\n".join(f"{slide.text} {slide.visual_description}" for slide in slides)
    return len(text) // 4
