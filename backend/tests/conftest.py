"""Pytest fixtures providing an isolated SQLite DB and temp media directories."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.database.database import Base, get_db
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch):
    db_file = tmp_path / "test_aeris.db"
    upload_dir = tmp_path / "uploads"
    processed_dir = tmp_path / "processed"
    export_dir = tmp_path / "exports"
    for d in (upload_dir, processed_dir, export_dir):
        d.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("PROCESSED_DIR", str(processed_dir))
    monkeypatch.setenv("EXPORT_DIR", str(export_dir))
    monkeypatch.setenv("USE_YOLO", "false")  # Deterministic OpenCV fallback in CI/unit tests
    monkeypatch.setenv("LLM_PROVIDER", "none")

    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as tc:
        yield tc

    get_settings.cache_clear()
