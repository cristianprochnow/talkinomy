import pytest

from shared.config import get_settings


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("WORKSPACE_DIR", str(tmp_path))
    monkeypatch.setenv("PIPELINE_MODE", "stub")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("TTS_ENGINE", "piper")
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()
