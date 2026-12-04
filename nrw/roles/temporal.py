"""Role 1, Temporal / NRW anomaly (Task 4). ARCHITECTURE.md §9.1.

Per DMA, compare the latest day with the DMA's own robust 28-day baseline and name the pattern:
- billing_artifact: consumption jumps while inflow stays flat and apparent loss goes negative (or flag billing_batch)
- demand_surge: consumption and inflow rise together day over day, night flow flat
- physical_loss_suspected: night flow up >= 10% AND apparent loss far above baseline (robust z >= 3)
- night_flow_drift: one-sided CUSUM alarm on night flow (catches slow ramps)
- recently_normalised: yesterday looked like physical loss, today is back within baseline
- unusual_pattern: the isolation forest (fitted on generated normal history) flags a day no rule explains
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from nrw.contracts import Evidence, RoleOutput
from nrw.state import WorldState

TAG_TO_PATTERN: dict[str, set[str]] = {
    "physical_leak_onset": {"physical_loss_suspected", "night_flow_drift"},
    "billing_batch_artifact": {"billing_artifact"},
    "heat_demand_surge": {"demand_surge"},
    "normal": set(),
    "ok": set(),  # holdout negative control: no loss pattern expected
}
BASELINE_DAYS = 28
SOURCE_RANK = {"generated": 1, "original": 2, "holdout": 2}  # scenario_* rank 3 (latest replay wins)
LOSS_PATTERNS = {"physical_loss_suspected", "night_flow_drift"}


def _fmt(ts: pd.Timestamp) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def daily_series(state: WorldState, dma_id: str) -> pd.DataFrame:
    """One row per day up to the replay clock. Values come from the day's daily (00:00) row; flags are the union of
    every row that day (Scenario B's 18:00 overlay is a same-day check, not a new day)."""
    m = state.metrics[(state.metrics.dma_id == dma_id) & (state.metrics.ts <= state.as_of)].copy()
    if m.empty:
        return m
    m["day"] = m.ts.dt.normalize()
    m["rank"] = m.source.map(lambda s: SOURCE_RANK.get(s, 3))
    m["is_daily"] = m.ts == m.day
    flags = m.groupby("day")["flags"].agg(lambda fl: sorted({f for lst in fl for f in lst}))
    daily = m[m.is_daily].sort_values(["day", "rank"]).groupby("day").tail(1).set_index("day")
    daily["flags"] = flags.reindex(daily.index)
    daily["loss"] = daily.inflow_kl - daily.metered_consumption_kl
    daily = daily.sort_index()
    daily["clean"] = _clean_mask(daily)
    return daily


def _robust(x: pd.Series) -> tuple[float, float]:
    med = float(x.median())
    mad = float((x - med).abs().median())
    return med, max(1.4826 * mad, 0.02 * abs(med), 1e-6)


def _clean_mask(days: pd.DataFrame) -> np.ndarray:
    """True for days that may enter a baseline. Walks forward in time and drops days that already look like physical
    loss, so a leak that is never repaired does not slowly become 'normal' (found by validation run 1)."""
    nf = days.night_flow_kl_h.to_numpy(float)
    loss = days.loss.to_numpy(float)
    ok = days["flags"].map(lambda f: f == ["ok"]).to_numpy(bool) & (loss >= 0)
    t = days.index.asi8
    span = BASELINE_DAYS * 86_400 * 10**9
    clean = np.ones(len(days), bool)
    for i in range(len(days)):
        sel = (t < t[i]) & (t >= t[i] - span) & clean & ok
        if sel.sum() < 7:
            continue
        med_nf = np.median(nf[sel])
        med_l = np.median(loss[sel])
        sd_l = max(1.4826 * np.median(np.abs(loss[sel] - med_l)), 0.02 * abs(med_l), 1e-6)
        if nf[i] / med_nf - 1 >= 0.10 and (loss[i] - med_l) / sd_l >= 3 and loss[i] > 0:
            clean[i] = False
    return clean


def _baseline(days: pd.DataFrame, day: pd.Timestamp) -> pd.DataFrame:
    window = days[(days.index < day) & (days.index >= day - pd.Timedelta(days=BASELINE_DAYS))]
    keep = window["flags"].map(lambda f: f == ["ok"]) & (window.loss >= 0)
    if "clean" in window:
        keep &= window["clean"]
    return window[keep]


def classify_day(row: pd.Series, baseline: pd.DataFrame, prev: pd.Series | None) -> list[str]:
    """Pattern names for one day given its baseline rows and the previous day (None if unknown)."""
    if baseline.empty:
        return []
    pats = []
    med_c = float(baseline.metered_consumption_kl.median())
    med_i = float(baseline.inflow_kl.median())
    cons_change = row.metered_consumption_kl / med_c - 1
    inflow_change = row.inflow_kl / med_i - 1
    if "billing_batch" in row["flags"] or (cons_change >= 0.10 and abs(inflow_change) < 0.03 and row.loss < 0):
        return ["billing_artifact"]
    med_nf, _ = _robust(baseline.night_flow_kl_h)
    med_l, sd_l = _robust(baseline.loss)
    nf_uplift = row.night_flow_kl_h / med_nf - 1
    loss_z = (row.loss - med_l) / sd_l
    if nf_uplift >= 0.10 and loss_z >= 3 and row.loss > 0:
        pats.append("physical_loss_suspected")
    # Demand surge (v2 after validation run 1): consumption must be >= 5% above the DMA's normal level, and either
    # (a) it jumped day over day with inflow rising by about the same amount (works on top of an ongoing leak, Scenario D)
    # or (b) consumption and inflow are both up vs baseline by about the same amount with night flow flat (day 2 of heat).
    if cons_change >= 0.05:
        surge = False
        if prev is not None:
            d_cons = row.metered_consumption_kl - prev.metered_consumption_kl
            d_inflow = row.inflow_kl - prev.inflow_kl
            d_nf = row.night_flow_kl_h / prev.night_flow_kl_h - 1
            surge = (d_cons / prev.metered_consumption_kl >= 0.05 and d_inflow > 0
                     and abs(d_inflow - d_cons) <= 0.2 * d_cons and abs(d_nf) < 0.05)
        up_c, up_i = row.metered_consumption_kl - med_c, row.inflow_kl - med_i
        surge = surge or (up_i > 0 and abs(up_i - up_c) <= 0.25 * up_c and abs(nf_uplift) < 0.05 and abs(loss_z) < 3)
        if surge:
            pats.append("demand_surge")
    return pats


def patterns_on(state: WorldState, dma_id: str, day: pd.Timestamp) -> list[str]:
    """Patterns for a given day (used by the hydraulic role to tell demand-driven pressure drops from leaks)."""
    days = daily_series(state, dma_id)
    day = pd.Timestamp(day).normalize()
    if day not in days.index:
        return []
    pos = days.index.get_loc(day)
    prev = days.iloc[pos - 1] if pos > 0 else None
    return classify_day(days.loc[day], _baseline(days, day), prev)


def _cusum_onset(days: pd.DataFrame, day: pd.Timestamp, med: float, sd: float) -> pd.Timestamp | None:
    """One-sided CUSUM on night flow over the last 10 days (k = 0.5 sd, h = 4 sd). Returns the drift onset day."""
    recent = days[(days.index <= day) & (days.index > day - pd.Timedelta(days=10))]
    s, onset, alarm = 0.0, None, None
    for d, x in recent.night_flow_kl_h.items():
        s_new = max(0.0, s + (x - med - 0.5 * sd))
        if s == 0.0 and s_new > 0:
            onset = d
        if s_new == 0.0:
            onset = None
        s = s_new
        if s > 4 * sd:
            alarm = onset
    return alarm if s > 4 * sd else None


def _features(rows: pd.DataFrame, med: dict) -> np.ndarray:
    return np.column_stack([rows.night_flow_kl_h / med["nf"] - 1, (rows.loss - med["loss"]) / med["inflow"],
                            rows.metered_consumption_kl / med["cons"] - 1, rows.inflow_kl / med["inflow"] - 1])


def _medians(rows: pd.DataFrame) -> dict:
    return {"nf": rows.night_flow_kl_h.median(), "loss": rows.loss.median(), "inflow": rows.inflow_kl.median(),
            "cons": rows.metered_consumption_kl.median()}


def _fit_forest(state: WorldState):
    gen = state.metrics[state.metrics.source == "generated"]
    if len(gen) < 50:
        return None
    gen = gen.assign(loss=gen.inflow_kl - gen.metered_consumption_kl)
    X = np.vstack([_features(g, _medians(g)) for _, g in gen.groupby("dma_id")])
    forest = IsolationForest(n_estimators=200, random_state=42).fit(X)
    raw = -forest.score_samples(X)
    return forest, float(np.quantile(raw, 0.95)), float(raw.max())


def run(state: WorldState) -> dict[str, RoleOutput]:
    forest = _fit_forest(state)
    return {dma: _assess(state, dma, forest) for dma in state.dma_master.dma_id}


def _assess(state: WorldState, dma: str, forest) -> RoleOutput:
    days = daily_series(state, dma)
    if days.empty:
        return RoleOutput(role="temporal", dma_id=dma, score=0.0, confidence=0.2, status="degraded",
                          notes=["No metric rows up to the replay clock."])
    day = days.index[-1]
    row = days.iloc[-1]
    prev = days.iloc[-2] if len(days) > 1 else None
    base = _baseline(days, day)
    if len(base) < 7:
        return RoleOutput(role="temporal", dma_id=dma, score=0.0, confidence=0.3, status="degraded",
                          notes=[f"Only {len(base)} clean baseline days; cannot judge night flow yet."])
    pats = classify_day(row, base, prev)
    med_nf, sd_nf = _robust(base.night_flow_kl_h)
    med_l, sd_l = _robust(base.loss)
    nf_uplift = row.night_flow_kl_h / med_nf - 1
    loss_z = (row.loss - med_l) / sd_l
    onset = _cusum_onset(days, day, med_nf, sd_nf)
    if onset is not None and nf_uplift >= 0.05 and "billing_artifact" not in pats:  # drift must still be present today
        pats.append("night_flow_drift")
    if prev is not None and not set(pats) & LOSS_PATTERNS and "billing_artifact" not in pats:
        prev_base = _baseline(days, days.index[-2])
        prev_prev = days.iloc[-3] if len(days) > 2 else None
        if "physical_loss_suspected" in classify_day(prev, prev_base, prev_prev):
            pats.append("recently_normalised")

    iso = 0.0
    if forest is not None:
        model, p95, pmax = forest
        raw = -model.score_samples(_features(days.iloc[[-1]], _medians(base)))[0]
        iso = float(np.clip((raw - p95) / max(pmax - p95, 1e-6), 0, 1))
    physical = bool(set(pats) & LOSS_PATTERNS)
    rule = float(np.clip(max(nf_uplift / 0.30, loss_z / 8), 0, 1)) if physical else min(0.1, max(0.0, nf_uplift / 0.30))
    score = 0.7 * rule + 0.3 * iso
    notes = []
    if "billing_artifact" in pats:
        score = min(score, 0.1)
        notes.append(f"Billing artifact, not a leak: consumption {row.metered_consumption_kl:.1f} vs usual "
                     f"{base.metered_consumption_kl.median():.1f} kL/day while inflow stayed flat ({row.inflow_kl:.1f} vs "
                     f"{base.inflow_kl.median():.1f}); apparent loss {row.loss:.1f} kL/day.")
    elif not physical:
        if iso >= 0.8:
            pats.append("unusual_pattern")
            notes.append("Isolation forest flags an unusual day that matches no known signature; needs verification.")
        score = min(score, 0.25)
    if "demand_surge" in pats:
        notes.append(f"Demand surge: consumption and inflow rose together (consumption {row.metered_consumption_kl:.1f} "
                     f"kL/day, night flow flat at {row.night_flow_kl_h:.1f} kL/h).")
    if "recently_normalised" in pats:
        notes.append("Night flow and apparent loss are back within baseline after a suspected-loss day.")

    flags = set(row["flags"])
    confidence = 0.85
    if flags & {"stale", "estimated"}:
        confidence *= 0.6
        notes.append(f"Latest metrics flagged {'/'.join(sorted(flags & {'stale', 'estimated'}))}; values are the last "
                     f"known readings observed {_fmt(row.obs_ts) if pd.notna(row.obs_ts) else _fmt(row.ts)}.")
    if "billing_artifact" in pats:
        confidence *= 0.7

    ok_days = days[days["flags"].map(lambda f: "billing_batch" not in f) & (days.loss >= 0)].tail(3)
    band = f"{ok_days.loss.min():.1f}-{ok_days.loss.max():.1f}" if len(ok_days) else "n/a"
    ts = _fmt(row.ts)
    excess = max(0.0, float(row.loss - med_l)) if physical else 0.0
    evidence = [
        Evidence(label=f"night flow vs {BASELINE_DAYS}-day baseline ({nf_uplift:+.0%})", value=round(float(row.night_flow_kl_h), 2),
                 baseline=round(med_nf, 2), unit="kL/h", ts=ts, source="dma_metrics", field="night_flow_kl_h"),
        Evidence(label="apparent loss (inflow - consumption), last 3 clean days", value=band, baseline=round(med_l, 1),
                 unit="kL/day", ts=ts, source="dma_metrics", field="inflow_kl-metered_consumption_kl"),
        Evidence(label="apparent loss today", value=round(float(row.loss), 1), baseline=round(med_l, 1), unit="kL/day",
                 ts=ts, source="dma_metrics", field="apparent_loss_kl_day"),
        Evidence(label="excess loss above baseline", value=round(excess, 1), unit="kL/day", ts=ts,
                 source="dma_metrics", field="apparent_loss_excess_kl_day"),
        Evidence(label="isolation forest anomaly (0-1)", value=round(iso, 2), unit="", ts=ts, source="dma_metrics",
                 field="isolation_forest_score"),
    ]
    if onset is not None and "night_flow_drift" in pats:
        evidence.append(Evidence(label="night-flow drift onset (CUSUM)", value=_fmt(onset), unit="", ts=ts,
                                 source="dma_metrics", field="night_flow_kl_h"))
    return RoleOutput(role="temporal", dma_id=dma, score=round(float(score), 3), confidence=round(confidence, 3),
                      patterns=pats, evidence=evidence, notes=notes,
                      status="degraded" if flags & {"stale", "estimated"} else "ok")
