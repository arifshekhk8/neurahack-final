"""FastAPI app: queue, DMA detail, map, ingest, health, metrics, faults (Task 11). Endpoints in ARCHITECTURE.md §13.

Run: uvicorn nrw.api:app --host 0.0.0.0 --port 8000
Fusion runs when data, the clock or a fault switch changes; GET /api/queue reads the cached result. When the DB is
unreachable (or the "db" fault switch is on) the API serves the last good snapshot read-only and refuses writes (503).
"""
from __future__ import annotations

import json
import os
import threading
import time
from contextlib import asynccontextmanager
from typing import Literal

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from nrw import MODEL_VERSION, POLICY_VERSION, cases, db, faults
from nrw.config import Settings, get_settings
from nrw.contracts import QueueResult
from nrw.fusion import run_pipeline
from nrw.ingest.loaders import ingest_rows, load_baseline, missing_columns, parse_bytes
from nrw.ingest import scenarios
from nrw.ingest.validate import ENTITIES
from nrw.observability_hooks import emit, install_middleware, set_gauge
from nrw.state import load_state


class FaultIn(BaseModel):
    target: str
    down: bool


class ActionIn(BaseModel):
    action: str
    actor: str
    note: str = ""
    owner: str | None = None
    crew_id: str | None = None
    expected_status: str | None = None


class ManualReviewIn(BaseModel):
    action: Literal["accept", "reject", "start", "resolve"]
    actor: str
    expected_revision: int
    note: str = ""


class CrewActionIn(BaseModel):
    action: Literal["acknowledge", "reject", "start", "resolve"]
    actor: str
    crew_id: str
    expected_status: str
    note: str = ""


class AnalystFindingIn(BaseModel):
    actor: str
    finding: str
    note: str = ""


class Service:
    """Holds the engine, the cached queue snapshot and the role health from the last fusion run."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.lock = threading.RLock()
        self.engine = None
        self.snapshot: QueueResult | None = None
        self.snapshot_at: str | None = None
        self.role_health: dict[str, str] = {}
        self._db_ok_cache = (0.0, True)

    # ---- startup -------------------------------------------------------------------------------------------------
    def start(self) -> None:
        s = self.settings
        s.runtime.mkdir(parents=True, exist_ok=True)
        if not s.history_csv.exists():
            from nrw.datagen import write_history
            write_history(s)
        self.engine = db.make_engine(s.database_url)
        db.init_schema(self.engine, s.baseline_as_of)
        with self.engine.connect() as c:
            empty = c.execute(text("select count(*) from dma_master")).scalar_one() == 0
        if empty:
            load_baseline(self.engine, s)
        self.refresh()

    # ---- DB health -----------------------------------------------------------------------------------------------
    def db_ok(self) -> bool:
        if "db" in faults.active():
            set_gauge("DB_UP", 0)
            return False
        ts, ok = self._db_ok_cache
        if time.monotonic() - ts < 1.0:
            set_gauge("DB_UP", 1 if ok else 0)
            return ok
        try:
            with self.engine.connect() as c:
                c.execute(text("select 1"))
            ok = True
        except Exception:
            ok = False
        self._db_ok_cache = (time.monotonic(), ok)
        set_gauge("DB_UP", 1 if ok else 0)
        return ok

    def require_db(self) -> None:
        if not self.db_ok():
            raise HTTPException(503, "Database unavailable: the platform is read-only until it is back.")

    # ---- fusion ----------------------------------------------------------------------------------------------------
    def open_case_counts(self) -> dict[str, int]:
        try:
            with self.engine.connect() as c:
                rows = c.execute(text("select crew_id, count(*) from cases where crew_id is not null and status in "
                                      "('assigned','acknowledged','in_progress') group by crew_id")).all()
            return {r[0]: int(r[1]) for r in rows}
        except DBAPIError:
            return {}

    def refresh(self) -> QueueResult:
        with self.lock:
            state = load_state(self.engine, self.settings.data_pack)
            try:
                info = cases.case_overview(self.engine)
            except DBAPIError:
                info = {}
            res = run_pipeline(state, self.open_case_counts(), info)
            self.after_fusion(res)
            self.snapshot = res
            self.snapshot_at = res.as_of
            self.role_health = self._role_health(res)
            set_gauge("REVIEW_REQUIRED", sum(i.review_required for i in res.items))
            set_gauge("STALE_DMAS", int(state.sensors[state.sensors.feed_status.isin(["stale", "offline"])].dma_id.nunique()))
            (self.settings.runtime / "snapshot.json").write_text(res.model_dump_json())
            return res

    def after_fusion(self, res: QueueResult) -> None:
        """Open 'new' cases (never assigned by the system) for items that need attention."""
        cases.sync_cases(self.engine, res.items)

    @staticmethod
    def _role_health(res: QueueResult) -> dict[str, str]:
        health = {}
        for role in ("temporal", "hydraulic", "reports", "impact"):
            outs = [i.roles[role] for i in res.items if role in i.roles]
            if res.fallback or not outs:
                health[role] = "down"
            elif any(o.status == "degraded" for o in outs):
                health[role] = "degraded"
            else:
                health[role] = "ok"
        return health

    def queue(self) -> QueueResult:
        if self.snapshot is None:
            p = self.settings.runtime / "snapshot.json"
            if not p.exists():
                raise HTTPException(503, "No queue snapshot yet")
            self.snapshot = QueueResult(**json.loads(p.read_text()))
        return self.snapshot.model_copy(update={"read_only": not self.db_ok()})


def _records(engine, sql: str, **params) -> list[dict]:
    with engine.connect() as c:
        df = pd.read_sql(text(sql), c, params=params)
    return json.loads(df.to_json(orient="records"))


def _dma_reports(engine, settings, dma_id: str) -> list[dict]:
    """Reports mapped to this DMA (by hint, landmark or location) with the NLP fields the case page shows."""
    from nrw.roles import reports as reports_role
    df = reports_role.enrich(load_state(engine, settings.data_pack))
    if df.empty:
        return []
    df = df[df.dma_resolved == dma_id].sort_values("ts")
    cols = ["report_id", "ts", "channel", "text", "language", "language_detected", "landmark", "dma_id_hint",
            "dma_resolved", "resolve_method", "issue", "cluster_id", "duplicate_of", "lat", "lon"]
    return json.loads(df[cols].to_json(orient="records", date_format="iso"))


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    svc = Service(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        svc.start()
        yield

    app = FastAPI(title="Water Loss & Leak Prioritization Command Platform", version=POLICY_VERSION, lifespan=lifespan)
    app.state.svc = svc
    install_middleware(app)

    @app.get("/health")
    def health():
        db_ok = svc.db_ok()
        q = svc.snapshot
        llm = "disabled"
        if settings.llm_enabled and os.environ.get("ANTHROPIC_API_KEY"):
            llm = "down" if "llm" in faults.active() else "ok"
        roles = dict(svc.role_health)
        degraded = (not db_ok) or any(v == "down" for v in roles.values()) or (q is not None and q.fallback)
        return {"status": "degraded" if degraded else "ok",
                "components": {"db": "ok" if db_ok else "down", "ingest": q.global_ingest_status if q else "unknown",
                               "roles": roles, "llm": llm, "fusion": "fallback" if q and q.fallback else "ok"},
                "as_of": q.as_of if q else None, "global_ingest_status": q.global_ingest_status if q else None,
                "snapshot_at": svc.snapshot_at, "faults": sorted(faults.active()),
                "policy_version": POLICY_VERSION, "model_version": MODEL_VERSION}

    @app.get("/metrics")
    def metrics():
        from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/version")
    def version():
        return {"policy_version": POLICY_VERSION, "model_version": MODEL_VERSION}

    @app.get("/api/queue", response_model=QueueResult)
    def queue():
        return svc.queue()

    @app.get("/api/state")
    def state():
        q = svc.queue()
        return {"as_of": q.as_of, "global_ingest_status": q.global_ingest_status, "faults": sorted(faults.active()),
                "read_only": q.read_only, "fallback": q.fallback}

    @app.get("/api/dma/{dma_id}")
    def dma_detail(dma_id: str, llm: int = 0):
        q = svc.queue()
        it = next((i for i in q.items if i.dma_id == dma_id), None)
        if it is None:
            raise HTTPException(404, f"Unknown DMA {dma_id}")
        out = {"item": it.model_dump(), "card_en": None, "alert_bn": None, "alert_banglish": None, "llm_text": None,
               "llm_source": None}
        try:
            from nrw import explain
            out["card_en"], out["alert_bn"] = explain.card_en(it), explain.alert_bn(it)
            out["alert_banglish"] = explain.alert_banglish(it)
            if llm:  # only on request: it may call a paid API
                out["llm_text"], out["llm_source"] = explain.llm_text(it, settings)
        except Exception as e:
            emit("explain_failed", dma_id=dma_id, reason=f"{type(e).__name__}: {e}"[:200])
        if not svc.db_ok():
            return {**out, "metrics": [], "reports": [], "work_orders": [], "pressure_events": [], "sensors": [],
                    "sites": [], "read_only": True}
        e = svc.engine
        out.update(
            metrics=_records(e, "select dma_id, ts, metered_consumption_kl, night_flow_kl_h, inflow_kl, flags, source, "
                                "obs_ts, flags_applied_at from dma_metrics where dma_id = :d order by ts", d=dma_id),
            reports=_dma_reports(e, settings, dma_id),
            work_orders=_records(e, "select * from work_orders where dma_id = :d", d=dma_id),
            pressure_events=_records(e, "select * from pressure_events where dma_id = :d", d=dma_id),
            sensors=_records(e, "select * from sensors where dma_id = :d", d=dma_id),
            sites=_records(e, "select * from critical_sites where dma_id = :d", d=dma_id), read_only=False)
        return out

    @app.get("/api/map")
    def map_data():
        q = svc.queue()
        st = load_state(svc.engine, settings.data_pack) if svc.db_ok() else None
        by = {i.dma_id: i for i in q.items}
        dmas = []
        if st is not None:
            for _, d in st.dma_master.iterrows():
                it = by.get(d.dma_id)
                dmas.append({"dma_id": d.dma_id, "name": d["name"], "lat": d.centroid_lat, "lon": d.centroid_lon,
                             "priority": it.priority if it else 0, "band": it.confidence_band if it else "low",
                             "review_required": it.review_required if it else True, "rank": it.rank if it else None,
                             "polygon": st.polygons.get(d.dma_id)})
        return {"dmas": dmas,
                "sites": json.loads(st.critical_sites.to_json(orient="records")) if st is not None else [],
                "reports": json.loads(st.reports[st.reports.lat.notna()][["report_id", "ts", "lat", "lon", "channel",
                                                                          "dma_id_hint"]].to_json(orient="records", date_format="iso"))
                if st is not None else [], "read_only": st is None}

    @app.post("/api/ingest/{entity}")
    async def ingest(entity: str, file: UploadFile = File(...)):
        if entity not in ENTITIES:
            raise HTTPException(404, f"Unknown entity {entity}; expected one of {sorted(ENTITIES)}")
        svc.require_db()
        data = await file.read()
        try:
            rows = parse_bytes(data, file.filename or "upload.csv")
        except ValueError as e:
            emit("ingest_rejected", entity=entity, source_file=file.filename, reason="unreadable_file", field=None)
            raise HTTPException(400, f"Could not read the file: {e}")
        missing = missing_columns(entity, rows)
        if missing:
            raise HTTPException(400, f"Missing required columns: {', '.join(missing)}")
        try:
            rep = ingest_rows(svc.engine, entity, rows, "upload", file.filename or "upload")
            svc.refresh()
        except DBAPIError:
            raise HTTPException(503, "Database unavailable during ingest; nothing was saved.")
        return rep

    @app.get("/api/ingest/rejections")
    def rejections():
        svc.require_db()
        return _records(svc.engine, "select * from ingest_rejections order by id desc")

    @app.get("/api/cases")
    def list_cases():
        svc.require_db()
        return cases.list_cases(svc.engine)

    @app.get("/api/cases/{case_id}")
    def get_case(case_id: str):
        svc.require_db()
        try:
            return cases.get_case(svc.engine, case_id)
        except KeyError:
            raise HTTPException(404, f"Unknown case {case_id}")

    def change_case(case_id, operation, **fields):
        svc.require_db()
        try:
            return operation(svc.engine, case_id, **fields)
        except KeyError:
            raise HTTPException(404, f"Unknown case {case_id}")
        except cases.TransitionError as e:
            raise HTTPException(409, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))
        except DBAPIError:
            raise HTTPException(503, "Database unavailable; the action was not saved.")

    @app.post("/api/cases/{case_id}/actions")
    def case_action(case_id: str, body: ActionIn):
        out = change_case(case_id, cases.apply_action, **body.model_dump())
        svc.refresh()
        return out

    @app.get("/api/manual-reviews")
    def manual_reviews():
        svc.require_db()
        return cases.list_manual_reviews(svc.engine)

    @app.post("/api/cases/{case_id}/manual-review")
    def manual_review(case_id: str, body: ManualReviewIn):
        return change_case(case_id, cases.apply_manual_review, **body.model_dump())

    @app.post("/api/cases/{case_id}/crew-actions")
    def crew_action(case_id: str, body: CrewActionIn):
        fields = body.model_dump(exclude={"crew_id"})
        out = change_case(case_id, cases.apply_action, **fields, expected_crew_id=body.crew_id)
        svc.refresh()
        return out

    @app.post("/api/cases/{case_id}/analyst-findings")
    def analyst_finding(case_id: str, body: AnalystFindingIn):
        return change_case(case_id, cases.record_analyst_finding, **body.model_dump())

    @app.get("/api/audit/export")
    def audit_export(format: str = "csv"):
        svc.require_db()
        if format == "json":
            return json.loads(cases.export_audit(svc.engine, "json"))
        return PlainTextResponse(cases.export_audit(svc.engine, "csv"), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=case_audit.csv"})

    @app.get("/api/scenarios")
    def list_scenarios():
        return [{"id": k, "description": scenarios.DESCRIPTIONS[k], "files": v} for k, v in scenarios.SCENARIOS.items()]

    @app.post("/api/scenarios/{scenario_id}/replay")
    def replay(scenario_id: str):
        svc.require_db()
        try:
            reps = scenarios.replay(svc.engine, scenario_id, settings)
        except KeyError as e:
            raise HTTPException(404, str(e))
        except ValueError as e:
            raise HTTPException(400, str(e))
        res = svc.refresh()
        return {"scenario": scenario_id.upper(), "as_of": res.as_of, "global_ingest_status": res.global_ingest_status,
                "ingest": [r.model_dump() for r in reps]}

    @app.post("/api/reset")
    def reset():
        svc.require_db()
        scenarios.reset(svc.engine, settings)
        res = svc.refresh()
        return {"as_of": res.as_of, "global_ingest_status": res.global_ingest_status}

    @app.post("/api/refresh")
    def refresh():
        svc.require_db()
        return {"as_of": svc.refresh().as_of}

    @app.get("/api/admin/faults")
    def get_faults():
        return {"active": sorted(faults.active()), "targets": list(faults.TARGETS)}

    @app.post("/api/admin/faults")
    def set_faults(body: FaultIn):
        try:
            faults.set_fault(body.target, body.down)
        except ValueError as e:
            raise HTTPException(400, str(e))
        emit("fault_switch", target=body.target, down=body.down)
        if body.target != "db" and svc.db_ok():
            svc.refresh()
        return {"active": sorted(faults.active())}

    return app


app = create_app()
