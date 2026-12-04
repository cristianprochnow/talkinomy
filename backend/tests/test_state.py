import threading

from shared.ids import is_ulid, new_ulid
from shared.schemas.jobs import QueueJob
from shared.state.progress_tracker import ProgressTracker, first_incomplete
from shared.state.queue_store import QueueConflict, QueueStore
from shared.timeutil import now_iso


def test_ulid_shape():
    value = new_ulid()
    assert is_ulid(value)
    assert not is_ulid("não-é-ulid")


def test_queue_is_atomic_and_fifo(tmp_path):
    store = QueueStore(tmp_path / "queue.md")
    store.ensure()
    first = _job("a.mp4", "2026-12-03T12:00:00+00:00")
    second = _job("b.mp4", "2026-12-03T12:05:00+00:00")
    store.enqueue(first)
    store.enqueue(second)

    claimed = store.claim_next()
    assert claimed is not None
    assert claimed.id == first.id
    assert claimed.status == "processing"
    assert store.claim_next() is None

    again = store.processing_job()
    assert again is not None
    assert again.id == first.id

    text = (tmp_path / "queue.md").read_text(encoding="utf-8")
    assert "Fila" in text
    assert "a.mp4" in text
    assert not (tmp_path / "queue.md.tmp").exists()


def test_queue_lock_accepts_parallel_updates(tmp_path):
    store = QueueStore(tmp_path / "queue.md")
    store.ensure()
    barrier = threading.Barrier(2)

    def add(name: str) -> None:
        barrier.wait()
        store.enqueue(_job(name, now_iso()))

    threads = [threading.Thread(target=add, args=(f"{index}.mp4",)) for index in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(store.list_jobs()) == 2


def test_remove_guards(tmp_path):
    store = QueueStore(tmp_path / "queue.md")
    job = _job("aula.mp4", now_iso())
    store.enqueue(job)
    store.update_job(job.id, status="processing")
    try:
        store.remove(job.id)
        raise AssertionError("deveria recusar")
    except QueueConflict as exc:
        assert "processing" in str(exc)
    store.update_job(job.id, status="failed", error="x")
    removed = store.remove(job.id)
    assert removed.id == job.id
    assert store.get(job.id) is None


def test_progress_plan_and_resume(tmp_path):
    job_dir = tmp_path / "job"
    tracker = ProgressTracker(job_dir / "PROGRESS.md", job_dir)
    document = tracker.create(job_id=new_ulid(), original_filename="aula.mp4", language="pt-br")
    assert len(document.departments) == 9
    assert first_incomplete(document).id == "media_extractor"

    tracker.start_department("media_extractor")
    tracker.add_step("media_extractor", "Áudio extraído.", 40)
    tracker.complete_department("media_extractor", "1 frame.")
    tracker.start_department("audio_transcriber")
    tracker.fail_department("audio_transcriber", "queda")

    raw = (job_dir / "PROGRESS.md").read_text(encoding="utf-8")
    assert "job_id:" in raw
    assert "Plano completo de execução" in raw
    assert "[x] Concluído" in raw
    assert "[!] Erro" in raw
    assert "Áudio extraído." in raw

    reopened = tracker.prepare_retry()
    assert reopened.status == "queued"
    assert reopened.departments[0].status == "completed"
    assert reopened.departments[1].status == "pending"
    assert first_incomplete(reopened).id == "audio_transcriber"


def _job(name: str, created_at: str) -> QueueJob:
    return QueueJob(
        id=new_ulid(),
        original_filename=name,
        language="pt-br",
        created_at=created_at,
    )
