from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from api.main import create_app
from shared.config import get_settings
from shared.state.queue_store import QueueStore
from shared.timeutil import now_iso


@pytest.fixture
async def client(workspace):
    application = create_app()
    transport = ASGITransport(app=application)
    async with AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


async def test_health_reports_each_component(client, workspace):
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["api"] == "ok"
    assert body["ollama"] == "down"
    assert body["workspace_writable"] is True
    assert body["worker"] == "down"
    assert body["status"] == "degraded"

    (workspace / ".worker_heartbeat").write_text(f"{now_iso()}\nstub\n", encoding="utf-8")
    live = await client.get("/health")
    assert live.json()["worker"] == "ok"
    assert live.json()["pipeline_mode"] == "stub"


async def test_upload_lists_deletes_and_retries(client, workspace, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "64")
    from shared.config import get_settings as settings_factory

    settings_factory.cache_clear()

    too_big = await client.post(
        "/api/v1/uploads",
        data={"language": "pt-br"},
        files={"file": ("aula.mp4", b"x" * 200, "video/mp4")},
    )
    assert too_big.status_code == 413

    monkeypatch.setenv("MAX_UPLOAD_BYTES", str(10 * 1024 * 1024 * 1024))
    settings_factory.cache_clear()

    rejected = await client.post(
        "/api/v1/uploads",
        data={"language": "fr"},
        files={"file": ("aula.mp4", b"video", "video/mp4")},
    )
    assert rejected.status_code == 400

    created = await client.post(
        "/api/v1/uploads",
        data={"language": "pt-br"},
        files={"file": ("Aula 01.mp4", b"video-bytes", "video/mp4")},
    )
    assert created.status_code == 201
    job_id = created.json()["job_id"]
    assert (workspace / "jobs" / job_id / "input" / "Aula 01.mp4").read_bytes() == b"video-bytes"

    listed = await client.get("/api/v1/jobs")
    assert listed.status_code == 200
    assert listed.json()[0]["queue_position"] == 1
    assert listed.json()[0]["status"] == "queued"

    detail = await client.get(f"/api/v1/jobs/{job_id}")
    assert len(detail.json()["departments"]) == 9
    assert "Plano completo de execução" in detail.json()["progress_markdown"]

    missing = await client.get(f"/api/v1/jobs/{job_id}/download/markdown")
    assert missing.status_code == 404

    store = QueueStore(get_settings().queue_path())
    store.update_job(job_id, status="processing")
    conflict = await client.delete(f"/api/v1/jobs/{job_id}")
    assert conflict.status_code == 409

    store.update_job(job_id, status="completed")
    assert (await client.delete(f"/api/v1/jobs/{job_id}")).status_code == 409

    store.update_job(job_id, status="failed", error="caiu", finished_at=now_iso())
    from shared.state.progress_tracker import ProgressTracker

    ProgressTracker(get_settings().progress_path(job_id), get_settings().job_dir(job_id)).mark_failed("caiu")
    retried = await client.post(f"/api/v1/jobs/{job_id}/retry")
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert retried.json()["error"] is None

    processing_retry = await client.post(f"/api/v1/jobs/{job_id}/retry")
    assert processing_retry.status_code == 409

    removed = await client.delete(f"/api/v1/jobs/{job_id}")
    assert removed.status_code == 204
    assert not (workspace / "jobs" / job_id).exists()
    missing_job = await client.get(f"/api/v1/jobs/{job_id}")
    assert missing_job.status_code == 404


def test_sse_snapshot_payload(workspace):
    from api.routers.events import _event

    payload = _event(get_settings())
    assert payload.startswith("data: ")
    assert '"jobs"' in payload
    assert get_settings().workspace_dir == workspace


async def test_download_serves_only_output_files(client, workspace):
    created = await client.post(
        "/api/v1/uploads",
        data={"language": "en-us"},
        files={"file": ("lesson.mov", b"mov", "video/quicktime")},
    )
    job_id = created.json()["job_id"]
    target = Path(workspace) / "jobs" / job_id / "output" / "resumo.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# Lesson\n\nNotes.\n", encoding="utf-8")
    inline = await client.get(f"/api/v1/jobs/{job_id}/download/markdown", params={"inline": "true"})
    assert inline.status_code == 200
    assert "# Lesson" in inline.text
    assert "inline" in inline.headers["content-disposition"]
