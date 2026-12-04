"""Store via SQLAlchemy Core: PostgreSQL in Docker, SQLite in local tests. Schema, engine, small helpers (Task 1). ARCHITECTURE.md §4.

Portable SQL only: timestamps are ISO-8601 TEXT with Z, lists are JSON TEXT, upserts use ON CONFLICT (both databases).
"""
from __future__ import annotations

import time
from pathlib import Path

import pandas as pd
from sqlalchemy import (Column, Float, ForeignKey, Integer, MetaData, Table, Text, UniqueConstraint, create_engine, select,
                        update)
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine

metadata = MetaData()


def _t(name: str, *cols, **kw) -> Table:
    return Table(name, metadata, *cols, **kw)


def _id() -> Column:
    return Column("id", Integer, primary_key=True, autoincrement=True)


T = Text
_t("dma_master", Column("dma_id", T, primary_key=True), Column("name", T), Column("zone_code", T),
   Column("centroid_lat", Float), Column("centroid_lon", Float), Column("population_est", Integer),
   Column("pipe_km_est", Float), Column("parent_dma_id", T))
_t("dma_metrics", _id(), Column("dma_id", T, nullable=False), Column("ts", T, nullable=False),
   Column("metered_consumption_kl", Float), Column("night_flow_kl_h", Float), Column("inflow_kl", Float),
   Column("flags", T), Column("ground_truth_tag", T), Column("source", T, nullable=False), Column("obs_ts", T),
   Column("flags_applied_at", T), Column("ingested_at", T),
   UniqueConstraint("dma_id", "ts", "source", name="uq_metrics_dma_ts_source"))
_t("citizen_reports", Column("report_id", T, primary_key=True), Column("ts", T), Column("channel", T),
   Column("text", T), Column("language", T), Column("landmark", T), Column("dma_id_hint", T), Column("lat", Float),
   Column("lon", Float), Column("duplicate_of", T), Column("source", T))
_t("work_orders", Column("wo_id", T, primary_key=True), Column("dma_id", T), Column("opened_at", T),
   Column("type", T), Column("status", T), Column("priority_hint", T), Column("sla_hours_remaining", Float),
   Column("assignee_role", T), Column("closed_at", T), Column("resolution_code", T), Column("notes", T),
   Column("source", T))
_t("wo_history", _id(), Column("wo_id", T), Column("ts", T), Column("field", T), Column("old", T),
   Column("new", T), Column("actor", T))
_t("pressure_events", Column("event_id", T, primary_key=True), Column("dma_id", T), Column("ts_start", T),
   Column("ts_end", T), Column("severity", T), Column("pressure_kpa", Float), Column("sensor_id", T),
   Column("feed_status", T), Column("source", T))
_t("sensors", Column("sensor_id", T, primary_key=True), Column("dma_id", T), Column("feed_status", T),
   Column("last_live_at", T))
_t("critical_sites", Column("site_id", T, primary_key=True), Column("name", T), Column("site_type", T),
   Column("dma_id", T), Column("lat", Float), Column("lon", Float))
_t("crews", Column("crew_id", T, primary_key=True), Column("crew_name", T), Column("crew_type", T),
   Column("assignee_role", T), Column("shift", T), Column("shift_start", T), Column("shift_end", T),
   Column("status", T), Column("base_zone_code", T), Column("max_jobs_per_shift", Integer))
_t("landmarks", Column("landmark_id", T, primary_key=True), Column("landmark", T), Column("aliases", T),
   Column("dma_id", T), Column("lat", Float), Column("lon", Float))
_t("cases", Column("case_id", T, primary_key=True), Column("dma_id", T), Column("status", T), Column("owner", T),
   Column("crew_id", T), Column("next_step", T), Column("opened_at", T), Column("updated_at", T),
   Column("wo_ids", T), Column("priority", Float), Column("review_required", Integer))
_t("case_audit", _id(), Column("case_id", T), Column("ts", T), Column("wall_ts", T), Column("actor", T),
   Column("action", T), Column("from_status", T), Column("to_status", T), Column("note", T),
   Column("policy_version", T), Column("evidence_hash", T))
_t("case_reviews", Column("case_id", T, ForeignKey("cases.case_id"), primary_key=True),
   Column("status", T, nullable=False), Column("reviewer", T), Column("requested_at", T, nullable=False),
   Column("updated_at", T, nullable=False), Column("note", T), Column("revision", Integer, nullable=False))
_t("ingest_rejections", _id(), Column("ts", T), Column("entity", T), Column("source_file", T),
   Column("row_number", Integer), Column("reason", T), Column("field", T), Column("raw_redacted", T))
_t("state", Column("id", Integer, primary_key=True), Column("as_of", T), Column("global_ingest_status", T))


def make_engine(url: str, retries: int = 5, wait_s: float = 2.0) -> Engine:
    """Engine with pre-ping (reconnects after a DB restart). Retries the first connection (Postgres may still be starting)."""
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        path = url.split("///", 1)[-1]
        if path and path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(url, **kwargs)
    for attempt in range(retries):
        try:
            with engine.connect():
                return engine
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(wait_s)
    return engine


def init_schema(engine: Engine, baseline_as_of: str) -> None:
    metadata.create_all(engine)
    st = metadata.tables["state"]
    with engine.begin() as c:
        if c.execute(select(st.c.id)).first() is None:
            c.execute(st.insert().values(id=1, as_of=baseline_as_of, global_ingest_status="ok"))


def upsert(engine: Engine, table: str, rows: list[dict], keys: list[str]) -> int:
    """INSERT ... ON CONFLICT (keys) DO UPDATE, same SQL on Postgres and SQLite. Missing columns become NULL."""
    if not rows:
        return 0
    tbl = metadata.tables[table]
    cols = [c.name for c in tbl.columns if not (c.primary_key and c.autoincrement is True and c.name == "id")]
    data = [{c: r.get(c) for c in cols} for r in rows]
    ins = pg_insert if engine.dialect.name == "postgresql" else sqlite_insert
    stmt = ins(tbl).values(data)
    updates = {c: stmt.excluded[c] for c in cols if c not in keys}
    stmt = stmt.on_conflict_do_update(index_elements=keys, set_=updates) if updates else stmt.on_conflict_do_nothing()
    with engine.begin() as c:
        c.execute(stmt)
    return len(data)


def _state(engine: Engine) -> dict:
    st = metadata.tables["state"]
    with engine.connect() as c:
        row = c.execute(select(st).where(st.c.id == 1)).mappings().first()
    return dict(row) if row else {}


def get_as_of(engine: Engine) -> str:
    return _state(engine)["as_of"]


def set_as_of(engine: Engine, ts: str) -> str:
    """Move the replay clock forward only; returns the effective clock."""
    current = get_as_of(engine)
    if pd.Timestamp(ts) > pd.Timestamp(current):
        _write_state(engine, as_of=ts)
        return ts
    return current


def reset_as_of(engine: Engine, ts: str) -> None:
    """Only used by reset: puts the clock back to the baseline."""
    _write_state(engine, as_of=ts)


def get_global_status(engine: Engine) -> str:
    return _state(engine)["global_ingest_status"]


def set_global_status(engine: Engine, status: str) -> None:
    _write_state(engine, global_ingest_status=status)


def _write_state(engine: Engine, **values) -> None:
    st = metadata.tables["state"]
    with engine.begin() as c:
        c.execute(update(st).where(st.c.id == 1).values(**values))
