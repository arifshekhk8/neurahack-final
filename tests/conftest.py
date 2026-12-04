"""Shared fixtures. Tests run on SQLite by default; set NRW_TEST_DATABASE_URL to run them on Postgres (CI)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "data" / "Data_Pack"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def settings(tmp_path):
    from nrw.config import get_settings

    url = os.environ.get("NRW_TEST_DATABASE_URL", f"sqlite:///{tmp_path}/t.db")
    return get_settings(runtime=tmp_path, database_url=url)


@pytest.fixture
def queue_sample() -> dict:
    return json.loads((FIXTURES / "queue_sample.json").read_text())
