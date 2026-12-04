"""Scenario replay A-E, reset to baseline, replay clock moves forward only (Task 10). ARCHITECTURE.md §7.

Each replay ingests its bundle with source="scenario_<ID>" and moves the replay clock to the latest timestamp in the
bundle. Replaying twice changes nothing (upserts + forward-only clock). Scenario C applies sensor statuses and puts
the overlay flags on each DMA's latest metric row, keeping its values and original observation time.
Scenario E merges the work-order update (owner kept, audit written) and ingests the normalised metrics.
"""
from __future__ import annotations

import json

import pandas as pd
from jsonschema import Draft202012Validator
from sqlalchemy import and_, select, update
from sqlalchemy.engine import Engine

from nrw import cases, db, faults
from nrw.contracts import IngestReport
from nrw.ingest.loaders import ingest_rows, load_baseline, read_rows
from nrw.observability_hooks import emit

SCENARIOS: dict[str, list[str]] = {
    "A": ["scenario_a_billing_spike/dma_metrics_overlay.csv"],
    "B": ["scenario_b_report_flood/citizen_reports_burst.csv", "scenario_b_report_flood/dma_metrics_overlay.csv"],
    "C": ["scenario_c_stale_pressure/pressure_feed_status.json"],
    "D": ["scenario_d_combined_stress/dma_metrics_overlay.csv"],
    "E": ["scenario_e_case_closure/work_order_update.json", "scenario_e_case_closure/dma_metrics_normalize.csv"],
}
DESCRIPTIONS = {
    "A": "Billing-cycle consumption spike (artifact vs physical loss)",
    "B": "Many duplicate reports, stable DMA metrics (verification first)",
    "C": "Stale / delayed pressure ingest (degraded mode)",
    "D": "Heat demand + real leak in one DMA (multi-cause)",
    "E": "Work order closed; metrics normalise (case closed, rank refresh)",
}


def _validate(doc: dict, settings, schema_name: str) -> None:
    schema = json.loads((settings.data_pack / "schemas" / f"{schema_name}.schema.json").read_text())
    err = next(iter(Draft202012Validator(schema).iter_errors(doc)), None)
    if err is not None:
        raise ValueError(f"{schema_name}: {err.message}")


def _apply_feed_status(engine: Engine, doc: dict) -> list[str]:
    """Scenario C: sensor statuses + flags-only overlay on each DMA's latest metric row."""
    sensors = db.metadata.tables["sensors"]
    metrics = db.metadata.tables["dma_metrics"]
    pe = db.metadata.tables["pressure_events"]
    stamps = []
    db.upsert(engine, "sensors", [{k: s[k] for k in ("sensor_id", "dma_id", "feed_status", "last_live_at")}
                                  for s in doc["sensors"]], ["sensor_id"])
    with engine.begin() as c:
        for s in doc["sensors"]:
            c.execute(update(pe).where(pe.c.sensor_id == s["sensor_id"]).values(feed_status=s["feed_status"]))
            stamps.append(s["last_live_at"])
        for ov in doc["dma_metric_overlay"]:
            latest = c.execute(select(metrics).where(and_(metrics.c.dma_id == ov["dma_id"], metrics.c.ts <= ov["ts"]))
                               .order_by(metrics.c.ts.desc())).mappings().first()
            if latest is None:
                continue
            flags = sorted((set(json.loads(latest["flags"] or "[]")) - {"ok"}) | set(ov["data_quality_flags"]))
            c.execute(update(metrics).where(metrics.c.id == latest["id"])
                      .values(flags=json.dumps(flags), flags_applied_at=ov["ts"]))
            stamps.append(ov["ts"])
    db.set_global_status(engine, doc["global_ingest_status"])
    return stamps


def replay(engine: Engine, scenario_id: str, settings) -> list[IngestReport]:
    sid = scenario_id.upper()
    if sid not in SCENARIOS:
        raise KeyError(f"unknown scenario {scenario_id!r}; expected one of {sorted(SCENARIOS)}")
    base = settings.data_pack / "scenarios"
    reports: list[IngestReport] = []
    stamps: list[str] = []
    for rel in SCENARIOS[sid]:
        path = base / rel
        name = path.name
        if name == "pressure_feed_status.json":
            doc = json.loads(path.read_text())
            _validate(doc, settings, "pressure_feed_status")
            stamps += _apply_feed_status(engine, doc)
        elif name == "work_order_update.json":
            doc = json.loads(path.read_text())
            _validate(doc, settings, "work_order_update")
            cases.merge_wo_update(engine, doc, actor=f"system:wo_update {doc['wo_id']}")
            stamps += [t for t in (doc.get("closed_at"),) if t]
        else:
            rows = read_rows(path)
            entity = "citizen_reports" if "reports" in name else "dma_metrics"
            reports.append(ingest_rows(engine, entity, rows, f"scenario_{sid}", name))
            stamps += [r["ts"] for r in rows if r.get("ts")]
    if stamps:
        db.set_as_of(engine, max(stamps, key=pd.Timestamp))
    emit("scenario_replayed", scenario=sid, as_of=db.get_as_of(engine),
         accepted=sum(r.accepted for r in reports), rejected=sum(r.rejected for r in reports))
    return reports


def reset(engine: Engine, settings) -> None:
    """Back to the baseline: fresh tables, baseline pack + generated history, clock and fault switches reset."""
    db.metadata.drop_all(engine)
    db.init_schema(engine, settings.baseline_as_of)
    load_baseline(engine, settings)
    for t in faults.TARGETS:
        faults.set_fault(t, False)
    emit("reset", as_of=settings.baseline_as_of)
