from __future__ import annotations

import os
from pathlib import Path

from open_admin.config import Settings
from open_admin.database import Base, make_engine


def test_database_url(tmp_path: Path, filename: str) -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if url:
        engine = make_engine(url)
        Base.metadata.drop_all(engine)
        engine.dispose()
        return url
    return f"sqlite:///{tmp_path / filename}"


def make_settings(tmp_path: Path, filename: str = "test.db", **kwargs) -> Settings:
    values = {
        "data_dir": tmp_path,
        "database_url": test_database_url(tmp_path, filename),
        "debug": True,
    }
    values.update(kwargs)
    return Settings(**values)
