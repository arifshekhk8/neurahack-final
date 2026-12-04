"""Fusion policy layer (Task 8), version fusion-policy-1.0. ARCHITECTURE.md §10.

Combines the four roles into one ranked queue. Named rules handle conflict and missing data, and every item says
how sure we are (confidence + band), whether a human must review it, what the safe next step is, and what is
still for humans to decide. If fusion itself fails, a simple rules-only fallback ranker takes over.
"""
from __future__ import annotations

import importlib
import time

import pandas as pd

from nrw import MODEL_VERSION, POLICY_VERSION
from nrw.contracts import Evidence, QueueItem, QueueResult, RoleOutput
from nrw.observability_hooks import emit
from nrw.roles import impact as impact_role
from nrw.state import WorldState

ROLE_WEIGHTS = {"temporal": 0.45, "reports": 0.30, "hydraulic": 0.25}
ROLE_ORDER = ("temporal", "hydraulic", "reports", "impact")
LOSS = {"physical_loss_suspected", "night_flow_drift"}
REVIEW_RULES = {"R1_reports_without_hydraulic", "R2_billing_artifact", "R3_stale_feed", "R6_role_down"}
PRETTY = {"temporal": "night-flow / NRW", "hydraulic": "pressure / stress", "reports": "citizen reports"}


def _fmt(ts) -> str | None:
    return None if ts is None or pd.isna(ts) else pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def band(conf: float) -> str:
    return "high" if conf >= 0.75 else "medium" if conf >= 0.5 else "low"


def run_roles(state: WorldState) -> tuple[dict[str, dict[str, RoleOutput]], set[str]]:
    """Run each role on its own; a fault switch or an exception marks only that role as down."""
    outs: dict[str, dict[str, RoleOutput]] = {}
    down: set[str] = set()
    for role in ROLE_ORDER:
        if role in state.faults:
            down.add(role)
            emit("role_failure", role=role, reason="fault switch")
            continue
        try:
            mod = importlib.import_module(f"nrw.roles.{role}")
            outs[role] = mod.run(state, temporal=outs.get("temporal")) if role == "impact" else mod.run(state)
        except Exception as e:  # one role failing must never take the queue down
            down.add(role)
            emit("role_failure", role=role, reason=f"{type(e).__name__}: {e}"[:200])
    return outs, down


def _ev(out: RoleOutput | None, field: str):
    if out is None:
        return None
    return next((e for e in out.evidence if e.field == field), None)


def fuse(role_outputs: dict[str, dict[str, RoleOutput]], state: WorldState) -> list[QueueItem]:
    items = [_fuse_one(dma, role_outputs, state) for dma in state.dma_master.dma_id]
    items.sort(key=lambda i: (-i.priority, i.dma_id))
    return [it.model_copy(update={"rank": n}) for n, it in enumerate(items, start=1)]


def _fuse_one(dma: str, outs: dict[str, dict[str, RoleOutput]], state: WorldState) -> QueueItem:
    get = {r: outs[r].get(dma) for r in outs}
    tem, hyd, rep, imp = (get.get(r) for r in ROLE_ORDER)
    active = [r for r in ROLE_WEIGHTS if get.get(r) is not None]
    rules, caveats, conflicts, alternatives, human = [], [], [], [], []
    s = {r: get[r].score for r in active}
    c = {r: get[r].confidence for r in active}
    tpat = set(tem.patterns) if tem else set()
    physical = bool(tpat & LOSS)

    # R1: reports say "problem", meters and a live pressure feed say "normal" -> verification first
    feed = _ev(hyd, "feed_status")
    hyd_live = hyd is not None and hyd.status == "ok" and feed is not None and feed.value == "live"
    r1 = (rep is not None and rep.score >= 0.5 and tem is not None and tem.score < 0.3
          and hyd is not None and hyd.score < 0.3 and hyd_live)
    eff = dict(s)
    if r1:
        rules.append("R1_reports_without_hydraulic")
        eff["reports"] = s["reports"] * 0.5
        uniq = _ev(rep, "unique_complaints")
        nf = _ev(tem, "night_flow_kl_h")
        conflicts.append(
            f"Citizen reports point to a supply problem ({f'{uniq.value:g}' if uniq else 'several'} unique complaints) but the "
            f"meters are flat (night flow {nf.value if nf else '?'} vs baseline {nf.baseline if nf else '?'} kL/h) and the "
            f"live pressure feed shows nothing unusual.")
        human += ["Whether the reports describe a real supply problem", "Whether to send a pressure survey next shift"]

    # Generic disagreement between evidence roles (shown so operators see where signals differ)
    for a in active:
        for b in active:
            if a < b and abs(s[a] - s[b]) >= 0.5 and not r1:
                hi, lo = (a, b) if s[a] > s[b] else (b, a)
                conflicts.append(f"{PRETTY[hi]} signal is high ({s[hi]:.2f}) while {PRETTY[lo]} is low ({s[lo]:.2f}).")

    wsum = sum(ROLE_WEIGHTS[r] for r in active) or 1.0
    evidence_score = sum(ROLE_WEIGHTS[r] * eff[r] for r in active) / wsum
    imp_s = imp.score if imp is not None else 0.0
    raw = evidence_score * (1 + 0.5 * imp_s) / 1.5
    scale = (min(1.0, raw) / raw) if raw > 0 else 0.0
    factors = {r: round(100 * ROLE_WEIGHTS[r] * eff[r] / wsum / 1.5 * scale, 2) for r in active}
    factors["impact_uplift"] = round(100 * evidence_score * 0.5 * imp_s / 1.5 * scale, 2)
    priority = round(sum(factors.values()), 2)

    # Confidence: weighted by roles that actually point at something
    pointing = [r for r in active if s[r] >= 0.2]
    pool = pointing or active
    conf = (sum(ROLE_WEIGHTS[r] * c[r] for r in pool) / sum(ROLE_WEIGHTS[r] for r in pool)) if pool else 0.3
    if sum(1 for r in active if s[r] >= 0.5) >= 2:
        rules.append("R5_corroboration")
        conf += 0.10
    for r in ROLE_WEIGHTS:
        if r not in active:
            rules.append("R6_role_down") if "R6_role_down" not in rules else None
            caveats.append(f"gap: {r} role unavailable; ranking uses the remaining roles")
            conf *= 0.8
    if imp is None:
        caveats.append("gap: impact role unavailable; critical sites and SLA not counted")

    # R2: billing artifact
    if "billing_artifact" in tpat:
        rules.append("R2_billing_artifact")
        alternatives.append("Physical loss ruled out: " + " ".join(tem.notes[:1]))
        human.append("Confirm the billing batch with the billing team")

    # R3: stale or offline feeds (per DMA)
    sensors = state.sensors[state.sensors.dma_id == dma]
    statuses = set(sensors.feed_status.dropna())
    metric_stale = tem is not None and tem.status == "degraded"
    cap = None
    if "offline" in statuses:
        cap = 0.45
    elif "stale" in statuses or metric_stale:
        cap = 0.60
    frozen = hyd.frozen_since if hyd is not None else None
    if cap is not None:
        rules.append("R3_stale_feed")
        caveats += (hyd.notes if hyd is not None else []) + ([n for n in tem.notes if "flagged" in n] if tem else [])
        human.append("Whether to wait for the feed to recover before acting")
    if r1:
        cap = min(cap or 1.0, 0.45)

    # R4: leak + demand on the same DMA
    if physical and "demand_surge" in tpat:
        rules.append("R4_demand_plus_leak")
        nf = _ev(tem, "night_flow_kl_h")
        loss = _ev(tem, "apparent_loss_kl_day")
        up = (nf.value / nf.baseline - 1) if nf and nf.baseline else 0
        alternatives.append(
            f"Two causes at once: the suspected leak continues (night flow {up:+.0%}, apparent loss ~{loss.value if loss else '?'} "
            f"kL/day) and heat demand adds on top. The extra consumption is demand, not more leak.")
    elif physical:
        alternatives += ["Billing artifact: ruled out (apparent loss is positive and above baseline)",
                         "Demand surge alone: ruled out (night flow rose; demand does not raise the overnight minimum)"]
    for n in (tem.notes if tem else []):
        if n.startswith("Demand surge") and not physical:
            alternatives.append(n + " Not counted as loss.")

    # R8: resolved work order and metrics back to normal
    wo = state.work_orders[(state.work_orders.dma_id == dma) & (state.work_orders.status == "closed")]
    if "recently_normalised" in tpat and len(wo) and wo.resolution_code.notna().any():
        rules.append("R8_resolved")
        caveats.append(f"Recently resolved ({', '.join(wo.wo_id)}: {', '.join(wo.resolution_code.dropna())}); monitor 48 h")

    if cap is not None:
        conf = min(conf, cap)
    conf = round(max(0.0, min(1.0, conf)), 3)
    if conf < 0.6:
        rules.append("R7_low_confidence")
    review = conf < 0.6 or bool(REVIEW_RULES & set(rules))

    # Next safe step
    if r1:
        step = "Verify first: call back reporters and check the pressure logger before sending a crew"
    elif "billing_artifact" in tpat:
        step = "Meter/billing data review (meter audit team, next day shift)"
    elif "R8_resolved" in rules:
        step = "Monitor for 48 h; no field action unless night flow rises again"
    elif physical and conf >= 0.5:
        step = "Acoustic crew - verify before excavation"
        human += ["Dispatch tonight or wait for the day shift", "Excavate only after acoustic confirmation"]
    elif physical:
        step = "Human review first: confirm the data feeds, then decide on an acoustic survey"
        human.append("Whether the signal is real despite low confidence")
    elif rep is not None and rep.score >= 0.5:
        step = "Verify the reports (call back, check nearby DMAs) before any field work"
    else:
        step = "No field action needed; keep monitoring"

    patterns = sorted({p for r in (tem, hyd, rep) if r is not None for p in r.patterns})
    evidence: list[Evidence] = [e for r in (tem, hyd, rep, imp) if r is not None for e in r.evidence]
    return QueueItem(
        rank=0, dma_id=dma, dma_name=state.dma_name(dma), priority=priority, confidence=conf,
        confidence_band=band(conf), review_required=review, patterns=patterns, factors=factors, evidence=evidence,
        rules_fired=rules, conflicts=conflicts, alternatives=alternatives, caveats=caveats, next_step=step,
        human_decides=list(dict.fromkeys(human)), data_as_of=_data_as_of(state, dma), frozen_since=frozen,
        roles={r: o for r, o in get.items() if o is not None}, policy_version=POLICY_VERSION,
        model_version=MODEL_VERSION)


def _data_as_of(state: WorldState, dma: str) -> dict[str, str]:
    out = {}
    m = state.metrics[(state.metrics.dma_id == dma) & (state.metrics.ts <= state.as_of)]
    if len(m):
        out["dma_metrics"] = _fmt(m.ts.max())
    p = state.pressure_events[(state.pressure_events.dma_id == dma) & (state.pressure_events.ts_start <= state.as_of)]
    if len(p):
        out["pressure_events"] = _fmt(p.ts_start.max())
    r = state.reports[(state.reports.dma_id_hint == dma) & (state.reports.ts <= state.as_of)]
    if len(r):
        out["citizen_reports"] = _fmt(r.ts.max())
    s = state.sensors[(state.sensors.dma_id == dma) & state.sensors.last_live_at.notna()]
    if len(s):
        out["pressure_feed_last_live"] = _fmt(s.last_live_at.min())
    return out


def fallback_rank(state: WorldState) -> list[QueueItem]:
    """Rules only (no models): open work-order priority, SLA urgency, critical sites, latest loss ratio."""
    prio_w = {"high": 1.0, "medium": 0.6, "low": 0.3}
    items = []
    open_wo = state.work_orders[state.work_orders.status != "closed"]
    for _, dma in state.dma_master.iterrows():
        wo = open_wo[open_wo.dma_id == dma.dma_id]
        wo_s = max((prio_w.get(p, 0.3) for p in wo.priority_hint), default=0.0)
        sla_h = wo.sla_hours_remaining.min() if len(wo) else None
        sla = 1 - min(max(sla_h / 72, 0), 1) if sla_h is not None and pd.notna(sla_h) else 0.0
        near = impact_role.sites_near(state, dma)
        sites = min(1.0, impact_role.SITE_WEIGHT.get(near[0][1], 0.4) + 0.1 * (len(near) - 1)) if near else 0.0
        m = state.metrics[(state.metrics.dma_id == dma.dma_id) & (state.metrics.ts <= state.as_of)].sort_values("ts")
        loss_ratio = 0.0
        if len(m) and m.inflow_kl.iloc[-1]:
            loss_ratio = min(max((m.inflow_kl.iloc[-1] - m.metered_consumption_kl.iloc[-1]) / m.inflow_kl.iloc[-1] * 5, 0), 1)
        priority = round(100 * (0.35 * wo_s + 0.25 * sla + 0.2 * sites + 0.2 * loss_ratio), 2)
        items.append(QueueItem(
            rank=0, dma_id=dma.dma_id, dma_name=str(dma["name"]), priority=priority, confidence=0.3,
            confidence_band="low", review_required=True, factors={"fallback_rules": priority},
            caveats=["Fallback ranker: the fusion service is unavailable, so ranking uses simple rules only "
                     "(work-order priority, SLA, critical sites, latest loss ratio). Human review required."],
            next_step="Human review required (fallback ranking)", human_decides=["Every dispatch decision"],
            data_as_of=_data_as_of(state, dma.dma_id), policy_version=POLICY_VERSION, model_version=MODEL_VERSION,
            fallback=True))
    items.sort(key=lambda i: (-i.priority, i.dma_id))
    return [it.model_copy(update={"rank": n}) for n, it in enumerate(items, start=1)]


def run_pipeline(state: WorldState, open_case_counts: dict[str, int] | None = None,
                 case_info: dict[str, dict] | None = None) -> QueueResult:
    t0 = time.perf_counter()
    outs, down = run_roles(state)
    fallback = False
    try:
        if "fusion" in state.faults:
            raise RuntimeError("fusion switched off (fault switch)")
        items = fuse(outs, state)
    except Exception as e:
        fallback = True
        emit("fallback_used", reason=f"{type(e).__name__}: {e}"[:200])
        items = fallback_rank(state)
    items, lines = impact_role.plan_crews(items, state, open_case_counts or {}, case_info or {})
    res = QueueResult(as_of=_fmt(state.as_of), global_ingest_status=state.global_ingest_status,
                      policy_version=POLICY_VERSION, model_version=MODEL_VERSION, fallback=fallback, items=items,
                      crew_plan=lines)
    emit("fusion_run", as_of=res.as_of, roles_down=sorted(down), fallback=fallback,
         rules=sorted({r for i in items for r in i.rules_fired}), top5=[i.dma_id for i in items[:5]],
         latency_ms=round(1000 * (time.perf_counter() - t0), 1))
    return res
