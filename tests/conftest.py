import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-at-least-32-bytes")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("CHECKPOINT_PATH", str(tmp_path / "checkpoints.sqlite"))
    monkeypatch.setenv("GOOGLE_API_KEY", "")

    from app.core.config import get_settings

    get_settings.cache_clear()
    from app.main import create_app

    application = create_app(start_graph=False)
    with TestClient(application) as test_client:
        yield test_client
