"""Case workflow with human owners and an append-only audit trail; work-order update merge (Task 9). ARCHITECTURE.md §11.

The system only ever OPENS a case (status "new", no owner) for a high-priority or review-required queue item.
Assigning, acknowledging, escalating, resolving and closing are human actions with a named actor. Each transition is
one transaction with a conditional UPDATE, so two operators acting at once cannot both win.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime, timezone

from sqlalchemy import and_, select, update
from sqlalchemy.engine import Engine

from nrw import POLICY_VERSION, db
from nrw.contracts import QueueItem
from nrw.observability_hooks import emit

TRANSITIONS: dict[str, dict[str, str]] = {
    "assign": {"new": "assigned", "escalated": "assigned"},
    "acknowledge": {"assigned": "acknowledged"},
    "start": {"acknowledged": "in_progress"},
    "escalate": {"assigned": "escalated", "acknowledged": "escalated", "in_progress": "escalated"},
    "resolve": {"in_progress": "resolved"},
    "close": {"resolved": "closed"},
}
OPEN = {"new", "assigned", "acknowledged", "in_progress", "escalated", "resolved"}
OPEN_PRIORITY = 40.0


class TransitionError(Exception):
    """The action is not allowed from the case's current status (or someone else changed it first)."""


def _ts(x: str):
    import pandas as pd
    return pd.Timestamp(x)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _tables():
    return db.metadata.tables["cases"], db.metadata.tables["case_audit"], db.metadata.tables["work_orders"]


def _open_wo_ids(conn, dma_id: str) -> list[str]:
    wo = db.metadata.tables["work_orders"]
    return [r[0] for r in conn.execute(select(wo.c.wo_id).where(and_(wo.c.dma_id == dma_id, wo.c.status != "closed")))]


def sync_cases(engine: Engine, items: list[QueueItem]) -> None:
    """Open a 'new' case (no owner) per DMA that needs attention; refresh priority/next step on open cases."""
    cases, _, _ = _tables()
    as_of = db.get_as_of(engine)
    with engine.begin() as c:
        for it in items:
            if it.fallback:
                continue
            existing = c.execute(select(cases).where(and_(cases.c.dma_id == it.dma_id, cases.c.status.in_(OPEN)))
                                 ).mappings().first()
            fields = {"priority": it.priority, "next_step": it.next_step, "review_required": int(it.review_required),
                      "wo_ids": json.dumps(_open_wo_ids(c, it.dma_id))}
            if existing:
                c.execute(update(cases).where(cases.c.case_id == existing["case_id"]).values(**fields))
                continue
            last = c.execute(select(cases).where(cases.c.dma_id == it.dma_id).order_by(cases.c.updated_at.desc())
                             ).mappings().first()
            if last is not None and last["status"] == "closed" and _ts(as_of) <= _ts(last["updated_at"]):
                continue  # closed on this same data: reopen only when new readings arrive after the closing time
            if it.priority >= OPEN_PRIORITY or it.review_required:
                n = len(c.execute(select(cases.c.case_id).where(cases.c.dma_id == it.dma_id)).all()) + 1
                c.execute(cases.insert().values(case_id=f"CASE-{it.dma_id}-{n}", dma_id=it.dma_id, status="new",
                                                owner=None, crew_id=None, opened_at=as_of, updated_at=as_of, **fields))
                emit("case_opened", case_id=f"CASE-{it.dma_id}-{n}", dma_id=it.dma_id, priority=it.priority,
                     review_required=it.review_required)


def _audit(conn, case: dict, action: str, actor: str, to: str, note: str, as_of: str) -> None:
    _, audit, _ = _tables()
    h = hashlib.sha256(f"{case['case_id']}|{case.get('priority')}|{case.get('next_step')}".encode()).hexdigest()[:16]
    conn.execute(audit.insert().values(case_id=case["case_id"], ts=as_of, wall_ts=_now(), actor=actor, action=action,
                                       from_status=case["status"], to_status=to, note=note,
                                       policy_version=POLICY_VERSION, evidence_hash=h))
    emit("case_transition", case_id=case["case_id"], action=action, actor=actor, from_status=case["status"], to_status=to)


def apply_action(engine: Engine, case_id: str, action: str, actor: str, note: str = "", owner: str | None = None,
                 crew_id: str | None = None, expected_status: str | None = None) -> dict:
    if action not in TRANSITIONS:
        raise ValueError(f"unknown action {action!r}; expected one of {sorted(TRANSITIONS)}")
    if not actor or not actor.strip():
        raise ValueError("an actor name is required for every case action")
    cases, _, _ = _tables()
    as_of = db.get_as_of(engine)
    with engine.begin() as c:
        case = c.execute(select(cases).where(cases.c.case_id == case_id)).mappings().first()
        if case is None:
            raise KeyError(case_id)
        case = dict(case)
        frm = case["status"]
        if expected_status is not None and expected_status != frm:
            raise TransitionError(f"case {case_id} is now '{frm}', not '{expected_status}': someone else changed it")
        to = TRANSITIONS[action].get(frm)
        if to is None:
            raise TransitionError(f"cannot {action} a case that is '{frm}'")
        if action == "assign" and not owner:
            raise ValueError("assign needs an owner")
        values = {"status": to, "updated_at": as_of}
        if action == "assign":
            values.update(owner=owner, crew_id=crew_id)
        res = c.execute(update(cases).where(and_(cases.c.case_id == case_id, cases.c.status == frm)).values(**values))
        if res.rowcount != 1:
            raise TransitionError(f"case {case_id} changed while you were acting; reload and try again")
        _audit(c, case, action, actor.strip(), to, note, as_of)
    return get_case(engine, case_id)


def merge_wo_update(engine: Engine, update_doc: dict, actor: str) -> None:
    """Scenario E: merge a partial work-order update by wo_id, keep every other field (owner included), record each
    change in wo_history, and close the linked open case in the audit."""
    cases, _, wo = _tables()
    hist = db.metadata.tables["wo_history"]
    wo_id = update_doc["wo_id"]
    as_of = db.get_as_of(engine)
    with engine.begin() as c:
        current = c.execute(select(wo).where(wo.c.wo_id == wo_id)).mappings().first()
        if current is None:
            raise KeyError(wo_id)
        changes = {k: v for k, v in update_doc.items() if k != "wo_id" and k in wo.c and current[k] != v}
        if not changes:
            return
        when = update_doc.get("closed_at") or as_of
        for k, v in changes.items():
            c.execute(hist.insert().values(wo_id=wo_id, ts=when, field=k, old=None if current[k] is None else str(current[k]),
                                           new=None if v is None else str(v), actor=actor))
        c.execute(update(wo).where(wo.c.wo_id == wo_id).values(**changes))
        if changes.get("status") == "closed":
            for case in c.execute(select(cases).where(and_(cases.c.dma_id == current["dma_id"], cases.c.status.in_(OPEN)))
                                  ).mappings().all():
                if wo_id in json.loads(case["wo_ids"] or "[]"):
                    note = (f"Work order {wo_id} closed at {update_doc.get('closed_at')} "
                            f"({update_doc.get('resolution_code')}): {update_doc.get('notes') or ''}").strip()
                    c.execute(update(cases).where(cases.c.case_id == case["case_id"]).values(status="closed", updated_at=as_of))
                    _audit(c, dict(case), "close", actor, "closed", note, as_of)
    emit("wo_update_merged", wo_id=wo_id, fields=sorted(changes))


def _audit_rows(conn, case_id: str | None = None) -> list[dict]:
    _, audit, _ = _tables()
    q = select(audit).order_by(audit.c.id)
    if case_id:
        q = q.where(audit.c.case_id == case_id)
    return [dict(r) for r in conn.execute(q).mappings()]


def get_case(engine: Engine, case_id: str) -> dict:
    cases, _, _ = _tables()
    with engine.connect() as c:
        row = c.execute(select(cases).where(cases.c.case_id == case_id)).mappings().first()
        if row is None:
            raise KeyError(case_id)
        out = dict(row)
        out["wo_ids"] = json.loads(out["wo_ids"] or "[]")
        out["audit"] = _audit_rows(c, case_id)
    return out


def list_cases(engine: Engine) -> list[dict]:
    cases, _, _ = _tables()
    with engine.connect() as c:
        ids = [r[0] for r in c.execute(select(cases.c.case_id).order_by(cases.c.priority.desc()))]
    return [get_case(engine, i) for i in ids]


ACTIVE = {"assigned", "acknowledged", "in_progress", "escalated", "resolved"}


def case_overview(engine: Engine) -> dict[str, dict]:
    """Latest case per DMA for the queue and crew plan: status, owner, crew, outcome, and whether it was closed on
    the current data ('handled': waiting for new readings)."""
    cases, _, _ = _tables()
    as_of = _ts(db.get_as_of(engine))
    out: dict[str, dict] = {}
    with engine.connect() as c:
        rows = c.execute(select(cases).order_by(cases.c.updated_at)).mappings().all()
        for r in rows:  # later rows overwrite earlier ones, so the newest case per DMA wins (open beats closed below)
            cur = out.get(r["dma_id"])
            if cur and cur["status"] != "closed" and r["status"] == "closed":
                continue
            note = ""
            if r["status"] == "closed":
                last = c.execute(select(db.metadata.tables["case_audit"].c.note).where(
                    db.metadata.tables["case_audit"].c.case_id == r["case_id"]).order_by(
                    db.metadata.tables["case_audit"].c.id.desc())).first()
                note = (last[0] or "") if last else ""
            outcome = note.split("Outcome:", 1)[1].split(".")[0].strip() if "Outcome:" in note else ""
            out[r["dma_id"]] = {"case_id": r["case_id"], "status": r["status"], "owner": r["owner"],
                                "crew_id": r["crew_id"], "updated_at": r["updated_at"], "outcome": outcome,
                                "handled": r["status"] == "closed" and as_of <= _ts(r["updated_at"])}
    return out


def export_audit(engine: Engine, fmt: str = "csv") -> str:
    with engine.connect() as c:
        rows = _audit_rows(c)
    if fmt == "json":
        return json.dumps(rows, indent=1)
    buf = io.StringIO()
    cols = ["id", "case_id", "ts", "wall_ts", "actor", "action", "from_status", "to_status", "note", "policy_version",
            "evidence_hash"]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
