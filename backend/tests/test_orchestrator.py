import zipfile

from api.services.jobs import retry_job
from pipeline.orchestrator import process_available
from shared.config import Settings
from shared.ids import new_ulid
from shared.schemas.jobs import QueueJob
from shared.state.progress_tracker import ProgressTracker
from shared.state.queue_store import QueueStore
from shared.timeutil import now_iso


def _settings(root, fail: str = "") -> Settings:
    return Settings(
        workspace_dir=root,
        pipeline_mode="stub",
        stub_fail_department=fail,
        ollama_base_url="http://127.0.0.1:9",
        piper_voice_dir=root / "voices",
        department_retries=2,
    )


def _seed(settings: Settings, name: str = "aula.mp4") -> str:
    job_id = new_ulid()
    directory = settings.job_dir(job_id)
    (directory / "input").mkdir(parents=True)
    (directory / "input" / name).write_bytes(b"fake-video")
    (directory / "output").mkdir()
    ProgressTracker(settings.progress_path(job_id), directory).create(
        job_id=job_id,
        original_filename=name,
        language="pt-br",
    )
    QueueStore(settings.queue_path()).enqueue(
        QueueJob(id=job_id, original_filename=name, language="pt-br", created_at=now_iso())
    )
    return job_id


async def test_stub_pipeline_writes_four_artifacts_and_deletes_the_video(tmp_path):
    settings = _settings(tmp_path)
    job_id = _seed(settings)
    assert await process_available(settings) is True

    output = settings.job_dir(job_id) / "output"
    for name in ("resumo.md", "slides.pptx", "slides.pdf", "audio_resumo.mp3"):
        path = output / name
        assert path.is_file() and path.stat().st_size > 0
    assert zipfile.is_zipfile(output / "slides.pptx")
    assert (output / "resumo.md").read_text(encoding="utf-8").startswith("# ")
    assert not any((settings.job_dir(job_id) / "input").iterdir())
    assert not (settings.job_dir(job_id) / "temp").exists()

    document = ProgressTracker(settings.progress_path(job_id), settings.job_dir(job_id)).load()
    assert document.status == "completed"
    assert document.raw_video_deleted is True
    assert document.overall_progress_pct == 100
    assert all(item.status == "completed" for item in document.departments)
    raw = (settings.job_dir(job_id) / "PROGRESS.md").read_text(encoding="utf-8")
    assert "Vídeo original apagado: **sim**" in raw
    assert QueueStore(settings.queue_path()).get(job_id).status == "completed"


async def test_failure_keeps_the_video_and_retry_resumes(tmp_path):
    settings = _settings(tmp_path, fail="audio_transcriber")
    job_id = _seed(settings)
    assert await process_available(settings) is True

    document = ProgressTracker(settings.progress_path(job_id), settings.job_dir(job_id)).load()
    assert document.status == "failed"
    assert document.departments[0].status == "completed"
    assert document.departments[1].status == "error"
    assert any((settings.job_dir(job_id) / "input").iterdir())

    settings.stub_fail_department = ""
    retry_job(settings, job_id)
    assert await process_available(settings) is True
    document = ProgressTracker(settings.progress_path(job_id), settings.job_dir(job_id)).load()
    assert document.status == "completed"
    assert document.departments[0].status == "completed"
    assert not any((settings.job_dir(job_id) / "input").iterdir())
