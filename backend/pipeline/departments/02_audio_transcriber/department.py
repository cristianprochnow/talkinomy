"""Transcreve o WAV com faster-whisper e libera a GPU ao terminar."""

from __future__ import annotations

import asyncio
import gc
import json
from pathlib import Path

from pipeline.context import JobContext
from pipeline.department import BaseDepartment
from shared.timeutil import format_clock

DEPARTMENT_ID = "audio_transcriber"


class AudioTranscriber(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        if ctx.settings.pipeline_mode == "stub":
            self.maybe_fail_stub(self.id, ctx.settings.stub_fail_department)
            segments = [
                {"start": 5.0, "end": 40.0, "text": _stub_line(ctx.language, 1)},
                {"start": 40.0, "end": 180.0, "text": _stub_line(ctx.language, 2)},
                {"start": 180.0, "end": 420.0, "text": _stub_line(ctx.language, 3)},
            ]
            _write(ctx.root, ctx.language, segments)
            ctx.step(self.id, "Simulação: 3 trechos transcritos.", 100)
            return "Simulação: transcrição curta gravada em temp/transcript.json."

        audio = ctx.root / "temp" / "audio.wav"
        if not audio.is_file():
            raise FileNotFoundError("Áudio extraído não encontrado.")
        language = "pt" if ctx.language == "pt-br" else "en"
        loop = asyncio.get_running_loop()
        segments = await loop.run_in_executor(
            None,
            lambda: _transcribe(ctx, audio, language),
        )
        if not segments:
            raise RuntimeError("A transcrição ficou vazia.")
        _write(ctx.root, language, segments)
        last = format_clock(float(segments[-1]["end"]))
        return f"{len(segments)} segmentos transcritos, até {last}."


def _transcribe(ctx: JobContext, audio: Path, language: str) -> list[dict[str, object]]:
    from faster_whisper import WhisperModel

    model = None
    try:
        model = WhisperModel(
            ctx.settings.whisper_model,
            device=ctx.settings.whisper_device,
            compute_type=ctx.settings.whisper_compute_type,
        )
        waveform = _load_wav(audio)
        iterator, _info = model.transcribe(
            waveform,
            language=language,
            vad_filter=True,
            beam_size=5,
        )
        segments: list[dict[str, object]] = []
        for index, segment in enumerate(iterator, start=1):
            text = segment.text.strip()
            if not text:
                continue
            segments.append({"start": round(segment.start, 3), "end": round(segment.end, 3), "text": text})
            if index % 10 == 0:
                ctx.step(
                    DEPARTMENT_ID,
                    f"Trecho até {format_clock(segment.end)} transcrito ({index} segmentos).",
                    min(95, 10 + index),
                )
        return segments
    finally:
        _release_whisper(model)
        model = None
        gc.collect()
        _empty_cuda()


def _load_wav(path: Path):
    """Lê o WAV 16 kHz que o extrator gravou, sem passar pelo PyAV."""
    import wave

    import numpy as np

    with wave.open(str(path), "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def _release_whisper(model: object | None) -> None:
    if model is None:
        return
    inner = getattr(model, "model", None)
    unload = getattr(inner, "unload_model", None)
    if callable(unload):
        try:
            unload()
        except TypeError:
            unload(to_cpu=False)


def _empty_cuda() -> None:
    try:
        import torch
    except Exception:
        return
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def _write(root: Path, language: str, segments: list[dict[str, object]]) -> None:
    payload = {"language": language, "segments": segments}
    target = root / "temp" / "transcript.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines: list[str] = []
    for index, segment in enumerate(segments, start=1):
        lines.append(str(index))
        lines.append(f"{_srt_time(float(segment['start']))} --> {_srt_time(float(segment['end']))}")
        lines.append(str(segment["text"]))
        lines.append("")
    (root / "temp" / "transcript.srt").write_text("\n".join(lines), encoding="utf-8")


def _srt_time(seconds: float) -> str:
    total = max(0, int(seconds * 1000))
    hours, rem = divmod(total, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, millis = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _stub_line(language: str, index: int) -> str:
    if language == "en-us":
        return (
            "The lecture names the concept, walks through one example, and marks where the idea stops applying.",
            "A worked example keeps the same inputs the instructor used on the board.",
            "The review is to restate the definition and rebuild the example without looking.",
        )[index - 1]
    return (
        "A aula nomeia o conceito, percorre um exemplo e marca onde a ideia deixa de valer.",
        "O exemplo resolvido conserva os dados que o professor usou no quadro.",
        "A revisão é reescrever a definição e refazer o exemplo sem olhar.",
    )[index - 1]


DEPARTMENT = AudioTranscriber()
