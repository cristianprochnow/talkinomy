"""Adapta o resumo para fala e sintetiza com Piper na CPU."""

from __future__ import annotations

import asyncio
import shutil
import wave
from pathlib import Path

from pipeline.context import JobContext
from pipeline.department import BaseDepartment
from pipeline.images import write_tiny_mp3
from pipeline.process import run_command
from pipeline.text_speech import markdown_to_sections

DEPARTMENT_ID = "audio_narrator"


class AudioNarrator(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        markdown = (ctx.root / "output" / "resumo.md").read_text(encoding="utf-8")
        sections = markdown_to_sections(markdown, ctx.language)
        if ctx.settings.pipeline_mode == "stub":
            self.maybe_fail_stub(self.id, ctx.settings.stub_fail_department)
            await _silence(ctx.root / "output" / "audio_resumo.mp3", sections)
            ctx.step(self.id, f"Simulação: áudio com {len(sections)} trechos.", 100)
            return f"Simulação: narração de {len(sections)} trechos em audio_resumo.mp3."

        if ctx.settings.tts_engine != "piper":
            raise RuntimeError("O único motor de narração configurado é o Piper.")
        voice = _voice_path(ctx)
        if not voice.is_file():
            raise FileNotFoundError(f"Voz Piper ausente: {voice.name}")
        folder = ctx.root / "temp" / "narration"
        folder.mkdir(parents=True, exist_ok=True)
        wavs: list[Path] = []
        for index, section in enumerate(sections, start=1):
            wav_path = folder / f"section_{index:03d}.wav"
            await asyncio.to_thread(_synthesize, voice, section, wav_path)
            wavs.append(wav_path)
            ctx.step(
                self.id,
                f"Áudio da seção {index}/{len(sections)} sintetizado.",
                round(index / len(sections) * 90, 1),
            )
        target = ctx.root / "output" / "audio_resumo.mp3"
        await _concat(folder, wavs, target)
        return f"Narração de {len(sections)} trechos gravada em audio_resumo.mp3."


def _voice_path(ctx: JobContext) -> Path:
    name = ctx.settings.piper_voice_pt_br if ctx.language == "pt-br" else ctx.settings.piper_voice_en_us
    return ctx.settings.piper_voice_dir / f"{name}.onnx"


def _synthesize(voice_path: Path, text: str, destination: Path) -> None:
    from piper import PiperVoice

    voice = PiperVoice.load(str(voice_path))
    with wave.open(str(destination), "wb") as handle:
        if hasattr(voice, "synthesize_wav"):
            voice.synthesize_wav(text, handle)
            return
        chunks = list(voice.synthesize(text))
        if not chunks:
            raise RuntimeError("O Piper não gerou áudio.")
        first = chunks[0]
        handle.setnchannels(getattr(first, "sample_channels", 1))
        handle.setsampwidth(getattr(first, "sample_width", 2))
        handle.setframerate(getattr(first, "sample_rate", 22050))
        for chunk in chunks:
            data = getattr(chunk, "audio_int16_bytes", None)
            if data is None:
                data = chunk.audio_int16_array.tobytes()
            handle.writeframes(data)


async def _concat(folder: Path, wavs: list[Path], target: Path) -> None:
    listing = folder / "list.txt"
    listing.write_text("".join(f"file '{path.resolve()}'\n" for path in wavs), encoding="utf-8")
    target.parent.mkdir(parents=True, exist_ok=True)
    await run_command(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c:a",
            "libmp3lame",
            "-q:a",
            "4",
            str(target),
        ],
        timeout=600,
    )


async def _silence(target: Path, sections: list[str]) -> None:
    if shutil.which("ffmpeg"):
        seconds = max(1, min(8, len(sections)))
        try:
            await run_command(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=22050:cl=mono",
                    "-t",
                    str(seconds),
                    "-c:a",
                    "libmp3lame",
                    "-q:a",
                    "9",
                    str(target),
                ],
                timeout=60,
            )
            if target.is_file() and target.stat().st_size > 0:
                return
        except (RuntimeError, TimeoutError):
            pass
    write_tiny_mp3(target)


DEPARTMENT = AudioNarrator()
