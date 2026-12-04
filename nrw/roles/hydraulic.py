"""Role 2, Hydraulic / stress (Task 5). ARCHITECTURE.md §9.2.

score = 0.6 x pressure + 0.4 x work-order stress
- pressure: open or recently ended pressure events (low 0.3, medium 0.6, high 0.9; 12 h half-life after the end).
  An event on a demand-surge day counts x 0.6 (demand-driven); otherwise in full.
- work-order stress: open suspected-leak work orders, min(1, days open / 14) x priority (low 0.3, medium 0.6, high 1.0).
Feed freshness: a stale or offline sensor freezes the view at its last live time (events after it are ignored),
lowers confidence (stale 0.5, offline 0.3) and says so in plain words. All ages use the replay clock.
"""
from __future__ import annotations

import pandas as pd

from nrw.contracts import Evidence, RoleOutput
from nrw.roles import temporal
from nrw.state import WorldState

SEVERITY = {"low": 0.3, "medium": 0.6, "high": 0.9}
PRIORITY = {"low": 0.3, "medium": 0.6, "high": 1.0}
CONFIDENCE = {"live": 0.85, "stale": 0.5, "offline": 0.3}
LOCAL = pd.Timedelta(hours=6)


def _iso(ts: pd.Timestamp) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def _age(delta: pd.Timedelta) -> str:
    mins = int(delta.total_seconds() // 60)
    return f"{mins // 60} h {mins % 60} min"


def run(state: WorldState) -> dict[str, RoleOutput]:
    return {dma: _assess(state, dma) for dma in state.dma_master.dma_id}


def _assess(state: WorldState, dma: str) -> RoleOutput:
    now = state.as_of
    sensors = state.sensors[state.sensors.dma_id == dma]
    worst = None
    for _, s in sensors.iterrows():
        if s.feed_status in ("stale", "offline"):
            if worst is None or CONFIDENCE[s.feed_status] < CONFIDENCE[worst.feed_status]:
                worst = s
    frozen_at = worst.last_live_at if worst is not None and pd.notna(worst.last_live_at) else None
    view_until = frozen_at if frozen_at is not None else now

    notes, patterns, evidence = [], [], []
    ev = state.pressure_events[(state.pressure_events.dma_id == dma) & (state.pressure_events.ts_start <= view_until)]
    pressure = 0.0
    for _, e in ev.iterrows():
        ended = pd.notna(e.ts_end) and e.ts_end <= view_until
        if ended:
            hours = (now - e.ts_end).total_seconds() / 3600
            if hours > 24:
                continue
            w = SEVERITY.get(e.severity, 0.3) * 0.5 ** (hours / 12)
        else:
            w = SEVERITY.get(e.severity, 0.3)
        demand = "demand_surge" in temporal.patterns_on(state, dma, e.ts_start)
        if demand:
            w *= 0.6
            patterns.append("demand_driven_pressure")
        pressure = max(pressure, w)
        state_txt = f"ended {_iso(e.ts_end)}" if ended else "ongoing"
        evidence.append(Evidence(label=f"pressure event {e.event_id} ({e.severity}, {state_txt}{', demand-driven' if demand else ''})",
                                 value=float(e.pressure_kpa), unit="kPa", ts=_iso(e.ts_start), source="pressure_events",
                                 field="pressure_kpa"))
    wos = state.work_orders[(state.work_orders.dma_id == dma) & (state.work_orders.status != "closed")
                            & (state.work_orders.type == "suspected_leak")]
    wo_stress = 0.0
    for _, w in wos.iterrows():
        days = (now - w.opened_at).total_seconds() / 86400
        wo_stress = max(wo_stress, min(1.0, days / 14) * PRIORITY.get(w.priority_hint or "low", 0.3))
        evidence.append(Evidence(label=f"work order {w.wo_id} ({w.type}, {w.priority_hint}) open", value=round(days, 1),
                                 unit="days", ts=_iso(w.opened_at), source="work_orders", field="opened_at"))
    if pressure >= 0.3 and "demand_driven_pressure" not in patterns:
        patterns.append("pressure_drop")
    if wo_stress >= 0.5:
        patterns.append("aged_work_order")

    feed = "none" if sensors.empty else (worst.feed_status if worst is not None else "live")
    evidence.append(Evidence(label="pressure feed status", value=feed, ts=_iso(frozen_at) if frozen_at is not None else None,
                             source="sensors", field="feed_status"))
    if worst is not None:
        when = _iso(frozen_at) if frozen_at is not None else "unknown"
        local = (frozen_at + LOCAL).strftime("%H:%M") if frozen_at is not None else "?"
        utc = frozen_at.strftime("%H:%M") if frozen_at is not None else "?"
        age = _age(now - frozen_at) if frozen_at is not None else "unknown time"
        notes.append(f"Pressure feed {worst.sensor_id} {worst.feed_status} since {utc} UTC ({local} local), {age} before "
                     f"the replay clock; hydraulic view frozen at {utc} ({when}).")
        confidence = CONFIDENCE[worst.feed_status]
        status = "degraded"
    elif sensors.empty:
        notes.append("No pressure sensor in this DMA; hydraulic view uses work orders only.")
        confidence, status = 0.6, "ok"
    else:
        confidence, status = CONFIDENCE["live"], "ok"

    score = round(min(1.0, 0.6 * pressure + 0.4 * wo_stress), 3)
    return RoleOutput(role="hydraulic", dma_id=dma, score=score, confidence=confidence, patterns=sorted(set(patterns)),
                      evidence=evidence, status=status, notes=notes,
                      frozen_since=_iso(frozen_at) if frozen_at is not None else None)
