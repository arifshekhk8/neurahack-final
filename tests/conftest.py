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
    if not url.startswith("sqlite"):  # a shared Postgres keeps rows between tests: start every test from empty tables
        from nrw import db
        e = db.make_engine(url)
        db.metadata.drop_all(e)
        e.dispose()
    return get_settings(runtime=tmp_path, database_url=url)


@pytest.fixture
def queue_sample() -> dict:
    return json.loads((FIXTURES / "queue_sample.json").read_text())


def count(engine, table: str, where: str = "") -> int:
    with engine.connect() as c:
        return c.exec_driver_sql(f"select count(*) from {table} {where}").scalar_one()


@pytest.fixture
def engine(settings):
    """Fresh schema + the baseline pack (and generated history if present)."""
    from nrw import db
    from nrw.ingest.loaders import load_baseline

    e = db.make_engine(settings.database_url)
    db.metadata.drop_all(e)
    db.init_schema(e, settings.baseline_as_of)
    load_baseline(e, settings)
    return e


@pytest.fixture
def state(engine, settings):
    from nrw.state import load_state

    return load_state(engine, settings.data_pack)


@pytest.fixture
def state_at(engine, settings):
    """Factory: world state with the replay clock set to any time (also earlier than the baseline)."""
    from nrw import db
    from nrw.state import load_state

    def _at(ts: str):
        db.reset_as_of(engine, ts)
        return load_state(engine, settings.data_pack)

    return _at


@pytest.fixture
def result(state):
    from nrw.fusion import run_pipeline

    return run_pipeline(state)


def item(result, dma_id: str):
    return next(i for i in result.items if i.dma_id == dma_id)
