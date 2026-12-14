from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "mist_tea.db"


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    project_root: Path
    app_name: str
    app_version: str
    environment: str
    api_prefix: str
    schema_version: int
    phase: str
    db_path: Path
    frontend_dir: Path
    timezone: str

    @property
    def database_file(self) -> str:
        return self.db_path.name


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    project_root = Path(
        os.getenv("MIST_TEA_PROJECT_ROOT", str(PROJECT_ROOT))
    ).resolve()
    db_path = Path(
        os.getenv("MIST_TEA_DB_PATH", str(DEFAULT_DB_PATH))
    ).resolve()
    return Settings(
        project_root=project_root,
        app_name="MIST TEA",
        app_version="0.1.0",
        environment=os.getenv("MIST_TEA_ENV", "development"),
        api_prefix="/api/v1",
        schema_version=2,
        phase="P3",
        db_path=db_path,
        frontend_dir=project_root / "frontend",
        timezone="Asia/Shanghai",
    )
