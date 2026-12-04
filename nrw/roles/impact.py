"""Role 4, Impact ranker + crew plan (Task 7). ARCHITECTURE.md §9.4.

Impact = 0.4 x critical sites + 0.2 x population + 0.25 x SLA urgency + 0.15 x excess loss volume.
The crew plan is a capacity-limited greedy suggestion after fusion. It never assigns anything: every line says
"suggested, awaiting human assignment".
"""
from __future__ import annotations

import math

import pandas as pd

from nrw.contracts import Evidence, QueueItem, RoleOutput
from nrw.state import WorldState

SITE_WEIGHT = {"hospital": 1.0, "clinic": 0.8, "school": 0.6, "other": 0.4}
NEAR_M = 500
AWAIT = "suggested, awaiting human assignment"
LOSS = {"physical_loss_suspected", "night_flow_drift"}


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def sites_near(state: WorldState, dma: pd.Series) -> list[tuple[str, str, float]]:
    """(name, type, metres from DMA centre) for sites in the DMA or within 500 m of its centre."""
    out = []
    for _, s in state.critical_sites.iterrows():
        dist = haversine_m(dma.centroid_lat, dma.centroid_lon, s.lat, s.lon)
        if s.dma_id == dma.dma_id or dist <= NEAR_M:
            out.append((s["name"], s.site_type, dist))
    return sorted(out, key=lambda t: -SITE_WEIGHT.get(t[1], 0.4))


def run(state: WorldState, temporal: dict[str, RoleOutput] | None = None) -> dict[str, RoleOutput]:
    max_pop = float(state.dma_master.population_est.max() or 1)
    open_wo = state.work_orders[state.work_orders.status != "closed"]
    res = {}
    for _, dma in state.dma_master.iterrows():
        near = sites_near(state, dma)
        sites = min(1.0, SITE_WEIGHT.get(near[0][1], 0.4) + 0.1 * (len(near) - 1)) if near else 0.0
        pop = float(dma.population_est or 0) / max_pop
        wo = open_wo[open_wo.dma_id == dma.dma_id]
        sla_h = float(wo.sla_hours_remaining.min()) if len(wo) and wo.sla_hours_remaining.notna().any() else None
        sla = 1 - min(max(sla_h / 72, 0), 1) if sla_h is not None else 0.0
        excess = 0.0
        if temporal and dma.dma_id in temporal:
            e = next((x for x in temporal[dma.dma_id].evidence if x.field == "apparent_loss_excess_kl_day"), None)
            excess = float(e.value) if e and isinstance(e.value, (int, float)) else 0.0
        volume = min(max(excess / 100, 0), 1)
        score = 0.4 * sites + 0.2 * pop + 0.25 * sla + 0.15 * volume
        site_txt = "; ".join(f"{n} ({t}, {d:.0f} m from DMA centre)" for n, t, d in near) or "none within 500 m"
        evidence = [
            Evidence(label=f"critical sites: {site_txt}", value=round(sites, 2), source="critical_sites",
                     field="critical_sites_score"),
            Evidence(label="population served (estimate)", value=int(dma.population_est or 0), source="dma_master",
                     field="population_est"),
            Evidence(label="shortest SLA left on an open work order", value=sla_h, unit="h", source="work_orders",
                     field="sla_hours_remaining"),
            Evidence(label="excess loss volume used for impact", value=round(excess, 1), unit="kL/day",
                     source="dma_metrics", field="apparent_loss_excess_kl_day"),
        ]
        res[dma.dma_id] = RoleOutput(role="impact", dma_id=dma.dma_id, score=round(score, 3), confidence=0.9,
                                     evidence=evidence)
    return res


def _fmt(ts: pd.Timestamp) -> str:
    return ts.strftime("%Y-%m-%d %H:%M UTC")


CASE_STEP = {"assigned": "assigned", "acknowledged": "accepted by the crew", "in_progress": "work started"}


def plan_crews(items: list[QueueItem], state: WorldState, open_case_counts: dict[str, int],
               case_info: dict[str, dict] | None = None) -> tuple[list[QueueItem], list[str]]:
    """Greedy by rank: give each item the crew type its next step needs, if one is on shift with capacity left."""
    crews = state.crews
    on_shift = crews[(crews.shift_start <= state.as_of) & (crews.shift_end > state.as_of)]
    free = on_shift[on_shift.status == "available"]
    capacity = {c.crew_id: int(c.max_jobs_per_shift or 1) - open_case_counts.get(c.crew_id, 0) for _, c in free.iterrows()}
    used: dict[str, int] = {}
    lines: list[str] = []
    out = []
    case_info = case_info or {}
    assigned_n: dict[str, int] = {}
    for it in sorted(items, key=lambda i: i.rank):
        plan = None
        ci = case_info.get(it.dma_id)
        if ci and ci.get("handled"):
            outcome = f" ({ci['outcome']})" if ci.get("outcome") else ""
            plan = f"Handled: case {ci['case_id']} closed{outcome}; waiting for new readings to confirm"
        elif ci and ci.get("crew_returned"):
            plan = f"Returned by {ci['crew_id']}; waiting for a coordinator to reassign"
        elif ci and ci.get("status") == "escalated":
            plan = f"Escalated: case {ci['case_id']} needs coordinator review"
        elif ci and ci.get("status") == "resolved":
            plan = f"Resolved: case {ci['case_id']} is waiting for a coordinator to close it"
        elif ci and ci.get("status") in CASE_STEP and ci.get("crew_id"):
            crew_id = ci["crew_id"]
            assigned_n[crew_id] = assigned_n.get(crew_id, 0) + 1
            row = crews[crews.crew_id == crew_id]
            name = row.crew_name.iloc[0] if len(row) else crew_id
            cap = int(row.max_jobs_per_shift.iloc[0]) if len(row) and pd.notna(row.max_jobs_per_shift.iloc[0]) else 1
            plan = f"Assigned to {crew_id} by a coordinator (case {ci['case_id']}, {CASE_STEP[ci['status']]})"
            lines.append(f"{crew_id} ({name}) slot {assigned_n[crew_id]}/{cap} -> {it.dma_id}: assigned by a coordinator "
                         f"(case {ci['case_id']}, {CASE_STEP[ci['status']]})")
        elif "billing_artifact" in it.patterns:
            plan = f"No crew tonight: meter/billing data review by the meter audit team (day shift) - {AWAIT}"
        elif "R1_reports_without_hydraulic" in it.rules_fired:
            plan = f"No crew tonight: verify first (control room calls back reporters, checks the pressure logger), then pressure survey next shift - {AWAIT}"
        elif set(it.patterns) & LOSS:
            if it.confidence < 0.5:
                plan = f"Human review first (low confidence); no crew suggested - {AWAIT}"
            else:
                crew = next((c for _, c in free.iterrows() if c.crew_type == "acoustic_survey"
                             and capacity.get(c.crew_id, 0) - used.get(c.crew_id, 0) > 0), None)
                if crew is not None:
                    used[crew.crew_id] = used.get(crew.crew_id, 0) + 1
                    cap = int(crew.max_jobs_per_shift or 1)
                    slot = cap - capacity[crew.crew_id] + used[crew.crew_id]
                    review = " (human review first)" if it.review_required else ""
                    plan = f"{crew.crew_id} ({crew.crew_name}) slot {slot}/{cap}: acoustic survey, verify before excavation{review} - {AWAIT}"
                    lines.append(f"{crew.crew_id} ({crew.crew_name}) slot {slot}/{cap} -> {it.dma_id}: acoustic survey, "
                                 f"verify before excavation. Suggested, awaiting human assignment")
                else:
                    plan = f"No acoustic crew free tonight; queue for the next shift - {AWAIT}"
        out.append(it.model_copy(update={"crew_plan": plan}))
    for _, c in crews.iterrows():
        if c.crew_id in set(on_shift.crew_id) and c.status != "available":
            lines.append(f"{c.crew_id} ({c.crew_name}): {c.status}")
    if on_shift.empty:
        nxt = crews[crews.shift_start > state.as_of].shift_start.min()
        lines.append(f"No crew on shift at {_fmt(state.as_of)}" + (f"; next shift starts {_fmt(nxt)}" if pd.notna(nxt) else
                                                                   "; no later shift in the roster"))
    else:
        off = crews[~crews.crew_id.isin(on_shift.crew_id)]
        if len(off):
            lines.append(f"Off shift now: {', '.join(off.crew_id)}")
    return out, lines
