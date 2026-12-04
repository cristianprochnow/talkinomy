"""Extrai WAV 16 kHz mono e frames de slide com timestamp."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from pipeline.context import JobContext
from pipeline.department import BaseDepartment
from pipeline.process import run_command
from shared.timeutil import format_clock

DEPARTMENT_ID = "media_extractor"


class MediaExtractor(BaseDepartment):
    id = DEPARTMENT_ID

    async def run(self, ctx: JobContext) -> str:
        if ctx.settings.pipeline_mode == "stub":
            self.maybe_fail_stub(self.id, ctx.settings.stub_fail_department)
            payload = {
                "duration_sec": 600.0,
                "audio_path": "temp/audio.wav",
                "frames": [
                    {"path": "temp/frames/slide_0001.png", "timestamp_sec": 30.0},
                    {"path": "temp/frames/slide_0002.png", "timestamp_sec": 180.0},
                ],
            }
            path = ctx.root / "temp" / "media.json"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            ctx.step(self.id, "Simulação: duração de 10 min e 2 slides fictícios.", 100)
            return "Simulação: áudio e 2 frames registrados, sem abrir o vídeo."

        video = ctx.input_video()
        duration = await _duration(video)
        ctx.step(self.id, f"Duração detectada: {format_clock(duration)}.", 15)
        audio = ctx.root / "temp" / "audio.wav"
        audio.parent.mkdir(parents=True, exist_ok=True)
        await run_command(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video),
                "-vn",
                "-acodec",
                "pcm_s16le",
                "-ar",
                "16000",
                "-ac",
                "1",
                str(audio),
            ],
            timeout=max(600, duration),
        )
        ctx.step(self.id, "Áudio extraído em WAV 16 kHz mono.", 40)

        threshold = ctx.settings.scene_threshold
        frames: list[dict[str, object]] = []
        while True:
            frames = await _extract_frames(ctx, video, threshold, duration)
            if len(frames) <= ctx.settings.max_slide_frames or threshold >= 0.8:
                break
            threshold = round(min(0.8, threshold + 0.15), 2)
            ctx.step(
                self.id,
                f"{len(frames)} frames ainda são muitos. Novo limiar de cena: {threshold:.2f}.",
                60,
            )
        if not frames:
            frames = await _fallback_frame(ctx, video, duration)
        payload = {"duration_sec": duration, "audio_path": "temp/audio.wav", "frames": frames}
        (ctx.root / "temp" / "media.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        ctx.step(
            self.id,
            f"{len(frames)} slides preservados após a deduplicação.",
            100,
        )
        return (
            f"Áudio de {format_clock(duration)} e {len(frames)} frames de slide "
            f"gravados em temp/."
        )


async def _duration(video: Path) -> float:
    text = await run_command(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video),
        ],
        timeout=120,
    )
    for line in text.splitlines():
        try:
            return max(0.0, float(line.strip()))
        except ValueError:
            continue
    raise RuntimeError("Não foi possível ler a duração do vídeo.")


async def _extract_frames(
    ctx: JobContext,
    video: Path,
    threshold: float,
    duration: float,
) -> list[dict[str, object]]:
    raw_dir = ctx.root / "temp" / "frames" / "raw"
    if raw_dir.exists():
        shutil.rmtree(raw_dir)
    raw_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(raw_dir / "frame_%05d.png")
    select = f"select='gt(scene,{threshold})',showinfo"
    try:
        log = await run_command(
            ["ffmpeg", "-y", "-i", str(video), "-vf", select, "-fps_mode", "vfr", pattern],
            timeout=max(900, duration * 2),
        )
    except RuntimeError:
        log = await run_command(
            ["ffmpeg", "-y", "-i", str(video), "-vf", select, "-vsync", "vfr", pattern],
            timeout=max(900, duration * 2),
        )
    times = [float(match) for match in re.findall(r"pts_time:([0-9.]+)", log)]
    files = sorted(raw_dir.glob("frame_*.png"))
    paired = list(zip(files, times or [index * 1.0 for index in range(len(files))], strict=False))
    kept = _dedup(paired, ctx.settings.hash_distance)
    final_dir = ctx.root / "temp" / "frames"
    frames: list[dict[str, object]] = []
    for index, (source, timestamp) in enumerate(kept, start=1):
        target = final_dir / f"slide_{index:04d}.png"
        if target.exists():
            target.unlink()
        source.replace(target)
        frames.append({"path": f"temp/frames/{target.name}", "timestamp_sec": round(timestamp, 3)})
    shutil.rmtree(raw_dir, ignore_errors=True)
    return frames


def _dedup(frames: list[tuple[Path, float]], distance: int) -> list[tuple[Path, float]]:
    if not frames:
        return []
    try:
        import imagehash
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("imagehash e Pillow são necessários para deduplicar slides.") from exc
    kept: list[tuple[Path, float]] = []
    last_hash = None
    for path, timestamp in frames:
        current = imagehash.dhash(Image.open(path))
        if last_hash is not None and (current - last_hash) <= distance:
            path.unlink(missing_ok=True)
            continue
        kept.append((path, timestamp))
        last_hash = current
    return kept


async def _fallback_frame(ctx: JobContext, video: Path, duration: float) -> list[dict[str, object]]:
    folder = ctx.root / "temp" / "frames"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "slide_0001.png"
    moment = min(1.0, max(0.0, duration / 2))
    await run_command(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{moment:.3f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            str(target),
        ],
        timeout=180,
    )
    ctx.step(DEPARTMENT_ID, "Nenhuma troca de cena. Um frame do meio do vídeo foi guardado.", 80)
    return [{"path": "temp/frames/slide_0001.png", "timestamp_sec": round(moment, 3)}]


DEPARTMENT = MediaExtractor()
