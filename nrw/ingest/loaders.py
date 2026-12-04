"""Read CSV/JSON, normalise quirks, load the baseline pack into the store (Task 2). ARCHITECTURE.md §5."""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import Engine

from nrw import db
from nrw.contracts import IngestReport, Rejection
from nrw.ingest.validate import ENTITIES, numeric_fields, schema, validate_rows

BASELINE_FILES = [
    ("dma_master", "dma_master.csv"), ("dma_metrics", "dma_metrics.csv"), ("citizen_reports", "citizen_reports.csv"),
    ("work_orders", "work_orders.csv"), ("pressure_events", "pressure_events.csv"),
    ("critical_sites", "critical_sites.csv"), ("crews", "crews.csv"), ("landmark_gazetteer", "landmark_gazetteer.csv"),
]


def parse_bytes(data: bytes, name: str) -> list[dict]:
    """CSV or JSON bytes -> list of dict rows. Raises ValueError on empty, undecodable or malformed input."""
    if not data or not data.strip():
        raise ValueError("empty file")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        raise ValueError(f"file is not UTF-8 text: {e.reason}") from e
    if name.lower().endswith(".json"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as e:
            raise ValueError(f"invalid JSON: {e.msg}") from e
        return obj if isinstance(obj, list) else [obj]
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV has no header row")
    rows = [dict(r) for r in reader]
    if not rows:
        raise ValueError("CSV has a header but no rows")
    return rows


def read_rows(path: Path) -> list[dict]:
    return parse_bytes(Path(path).read_bytes(), Path(path).name)


def missing_columns(entity: str, rows: list[dict]) -> list[str]:
    required = schema(entity).get("required", [])
    present = set().union(*(r.keys() for r in rows)) if rows else set()
    return [c for c in required if c not in present]


def normalise(entity: str, row: dict) -> dict:
    """Fix the pack's known quirks before validation: 'null'/'' -> None, numbers parsed, flags split on '|'."""
    nums = numeric_fields(entity)
    out = {}
    for k, v in row.items():
        if k is None:
            continue
        if isinstance(v, str):
            v = v.strip()
            if v == "" or v.lower() == "null":
                v = None
        if v is not None and k in nums and not isinstance(v, (int, float)):
            try:
                f = float(v)
                v = int(f) if "integer" in str(nums[k].get("type")) and f.is_integer() else f
            except ValueError:
                pass  # left as text: validation rejects it as not_a_number
        out[k] = v
    if entity == "dma_metrics":
        flags = out.get("data_quality_flags")
        if isinstance(flags, str):
            out["data_quality_flags"] = [f.strip() for f in flags.split("|") if f.strip()]
        elif flags is None:
            out["data_quality_flags"] = None
    return out


def _to_table_row(entity: str, row: dict, source: str, now: str) -> dict:
    r = dict(row)
    if entity == "dma_metrics":
        r["flags"] = json.dumps(r.pop("data_quality_flags", None) or ["ok"])
        r["obs_ts"] = r["ts"]
        r["ingested_at"] = now
    if entity in ("dma_metrics", "citizen_reports", "work_orders", "pressure_events"):
        r["source"] = source
    return r


def known_dmas(engine: Engine) -> set[str]:
    with engine.connect() as c:
        return {r[0] for r in c.exec_driver_sql("select dma_id from dma_master")}


def ingest_rows(engine: Engine, entity: str, rows: list[dict], source: str, source_file: str) -> IngestReport:
    """Normalise, validate, upsert the good rows, and log every rejected row with its reason."""
    if entity not in ENTITIES:
        raise ValueError(f"unknown entity {entity!r}")
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    normal = [normalise(entity, r) for r in rows]
    accepted, rejected = validate_rows(entity, normal, known_dmas(engine))
    _, table, keys = ENTITIES[entity]
    db.upsert(engine, table, [_to_table_row(entity, r, source, now) for r in accepted], keys)
    _log_rejections(engine, entity, source_file, rows, rejected, now)
    if accepted:
        from nrw.observability_hooks import emit
        emit("ingest_accepted", entity=entity, source_file=source_file, source=source, count=len(accepted))
    return IngestReport(entity=entity, accepted=len(accepted), rejected=len(rejected), rejections=rejected)


def _log_rejections(engine: Engine, entity: str, source_file: str, raw: list[dict], rejected: list[Rejection], now: str):
    if not rejected:
        return
    from nrw.observability_hooks import redact_row, emit

    tbl = db.metadata.tables["ingest_rejections"]
    rows = [{"ts": now, "entity": entity, "source_file": source_file, "row_number": r.row_number, "reason": r.reason,
             "field": r.field, "raw_redacted": redact_row(raw[r.row_number - 1])} for r in rejected]
    with engine.begin() as c:
        c.execute(tbl.insert(), rows)
    for r in rejected:
        emit("ingest_rejected", entity=entity, source_file=source_file, row_number=r.row_number, reason=r.reason,
             field=r.field)


def load_baseline(engine: Engine, settings) -> list[IngestReport]:
    """Load the 8 sample files (master first), derive sensors from pressure events, then the generated history."""
    samples = settings.data_pack / "samples"
    reports = [ingest_rows(engine, ent, read_rows(samples / f), "original", f) for ent, f in BASELINE_FILES]
    with engine.connect() as c:
        pe = c.exec_driver_sql("select sensor_id, dma_id, feed_status from pressure_events").mappings().all()
    db.upsert(engine, "sensors", [{**dict(r), "last_live_at": None} for r in pe if r["sensor_id"]], ["sensor_id"])
    if settings.history_csv.exists():
        reports.append(ingest_rows(engine, "dma_metrics", read_rows(settings.history_csv), "generated",
                                   settings.history_csv.name))
    return reports
