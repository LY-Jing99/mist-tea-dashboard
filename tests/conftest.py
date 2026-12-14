from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
TESTS_DIR = Path(__file__).resolve().parent
for path in (BACKEND_DIR, TESTS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from app.core.config import get_settings  # noqa: E402
from app.db.init_db import init_db  # noqa: E402


def pytest_collection_modifyitems(config, items):
    """Skip browser tests unless a running server URL is explicitly provided."""
    base_url = config.getoption("--base-url", default=None)
    if base_url:
        return
    skip_e2e = pytest.mark.skip(
        reason="E2E test requires --base-url and a running server."
    )
    for item in items:
        if "e2e" in item.keywords:
            item.add_marker(skip_e2e)


@pytest.fixture()
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test_mist_tea.db"
    init_db(path)
    return path


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, db_path: Path):
    monkeypatch.setenv("MIST_TEA_DB_PATH", str(db_path))
    get_settings.cache_clear()

    from app.main import create_app

    app = create_app()
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client

    get_settings.cache_clear()
