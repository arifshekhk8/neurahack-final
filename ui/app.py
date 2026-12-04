"""Leak priority console: the operator app.

Five big tabs (Priorities, Case details, Map, Practice scenarios, System health), plain-language summaries first,
details in tabs. Role views for the crew lead and the NRW analyst live in ui/role_dashboards.py.

Run:  API_URL=http://localhost:8000 streamlit run ui/app.py --server.port 8501
Talks to the API only (ARCHITECTURE §13). One bar per area: length = priority, colours = which check pushed it up,
stripes = the system is not sure.
"""
from __future__ import annotations

import html
import json
import os
from datetime import datetime, timedelta

import altair as alt
import pandas as pd
import pydeck as pdk
import requests
import streamlit as st

from role_dashboards import RoleDashboards

API = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
PUBLIC_API = os.environ.get("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
PROMETHEUS = os.environ.get("PROMETHEUS_URL", "http://localhost:9090").rstrip("/")
GRAFANA = os.environ.get("GRAFANA_URL", "http://localhost:3000").rstrip("/")
PAGES = {"Queue": "Priorities", "Case": "Case details", "Map": "Map", "Scenarios": "Practice scenarios",
         "Health": "System health"}
ROLE_NAMES = {"temporal": "Night flow", "hydraulic": "Pressure", "reports": "Reports", "impact_uplift": "Impact",
              "impact": "Impact", "fallback_rules": "Fallback rules"}
ROLE_LONG = {"temporal": "Night flow and loss check", "hydraulic": "Pressure and repair-job check",
             "reports": "Citizen-report reader", "impact": "Impact check (sites, people, deadlines)"}
ROLE_COLORS = {"temporal": "#1B6CA8", "hydraulic": "#2A7F75", "reports": "#C98A0B", "impact_uplift": "#6B7F92",
               "fallback_rules": "#B3261E"}
PATTERNS = {"physical_loss_suspected": "suspected leak", "night_flow_drift": "night flow rising",
            "billing_artifact": "billing mistake (not a leak)", "demand_surge": "hot-weather demand",
            "recently_normalised": "back to normal", "unusual_pattern": "unusual pattern",
            "pressure_drop": "pressure drop", "aged_work_order": "old repair job",
            "demand_driven_pressure": "demand-driven pressure dip", "report_cluster": "several complaints",
            "viral_repetition": "copied social posts"}
STEPS = ["new", "assigned", "acknowledged", "in_progress", "resolved", "closed"]
STEP_LABEL = {"new": "New", "assigned": "Assigned", "acknowledged": "Accepted by crew", "in_progress": "Work started",
              "resolved": "Resolved", "closed": "Closed", "escalated": "Escalated"}
NEXT = {"new": ["assign"], "assigned": ["acknowledge", "escalate"], "acknowledged": ["start", "escalate"],
        "in_progress": ["resolve", "escalate"], "escalated": ["assign"], "resolved": ["close"], "closed": []}
ACTION_LABEL = {"assign": "Assign to a crew", "acknowledge": "Crew accepts", "start": "Start work",
                "escalate": "Escalate", "resolve": "Mark resolved", "close": "Close case"}
DONE_LABEL = {"assign": "assigned", "acknowledge": "accepted", "start": "started", "escalate": "escalated",
              "resolve": "resolved", "close": "closed"}
OUTCOMES = ["Leak found and repaired", "No leak found", "False positive: billing mistake",
            "False positive: hot-weather demand", "False positive: copied or viral reports",
            "Data problem (sensor or feed)", "Other (see note)"]
CREWS = ["(no crew)", "CREW-N1", "CREW-N2", "CREW-D1", "CREW-D2", "CREW-D3"]

st.set_page_config(page_title="Leak priority console", page_icon="💧", layout="wide", initial_sidebar_state="collapsed")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=IBM+Plex+Mono:wght@400;600&family=Hind+Siliguri:wght@400;600&display=swap');
:root { --paper:#F1F4F8; --ink:#0B1B2E; --wasa:#145C9E; --amber:#B07400; --crimson:#B3261E; --teal:#1F7268; --line:#CBD5E1; --soft:#334155; --navy:#0B2340; }
.stApp { background: var(--paper); color: var(--ink); }
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stMetric"] *, .stApp [data-testid="stCaptionContainer"] {
  font-family: 'Atkinson Hyperlegible', system-ui, sans-serif !important; }
.stApp [data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
.stApp [data-testid="stAppDeployButton"], .stApp [data-testid="stMainMenu"] { display: none; }
.block-container { padding: 0 2.5rem 3rem 2.5rem; max-width: 1640px; }
.stApp header[data-testid="stHeader"] { display: none !important; }
.stApp [data-testid="stMain"], .stApp [data-testid="stMainBlockContainer"] { padding-top: 0 !important; margin-top: 0 !important; }
.stApp [data-testid="stDecoration"] { display: none !important; }
.appbar { background: var(--navy); color: #fff; margin: -1.25rem -2.5rem 1.1rem -2.5rem; padding: 0.95rem 2.5rem; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.8rem; }
.appbar .brand { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.01em; color: #fff; }
.appbar .brand span { font-weight: 400; color: #B8C7DA; margin-left: 0.6rem; font-size: 1rem; }
.appbar .st { font-size: 1rem; color: #E2E8F0; }
.appbar .st b { color: #fff; }
.appbar .pill { display: inline-block; padding: 0.25rem 0.75rem; border-radius: 999px; font-weight: 700; margin-right: 0.9rem; }
.appbar .pill.ok { background: #DCFCE7; color: #14532D; } .appbar .pill.warn { background: #FEF3C7; color: #78350F; }
.appbar .pill.bad { background: #FEE2E2; color: #7F1D1D; }
/* page tabs */
.stApp div[role="radiogroup"][aria-label="Page"] { gap: 0.4rem; flex-wrap: wrap; }
.stApp div[role="radiogroup"][aria-label="Page"] label { background: #fff; border: 1px solid var(--line); border-radius: 999px;
  padding: 0.35rem 1rem; margin: 0; }
.stApp div[role="radiogroup"][aria-label="Page"] label:has(input:checked) { background: var(--wasa); border-color: var(--wasa); }
.stApp div[role="radiogroup"][aria-label="Page"] label:has(input:checked) p { color: #fff !important; }
.stApp div[role="radiogroup"][aria-label="Page"] label > div:first-child { display: none; }
.stApp div[role="radiogroup"][aria-label="Page"] label p { font-size: 1.05rem; font-weight: 700; }
.status { display: flex; flex-wrap: wrap; gap: 1.4rem; align-items: baseline; margin: 0.4rem 0 0.8rem 0; color: var(--soft); }
.status b { color: var(--ink); font-size: 1.15rem; }
.dot { display: inline-block; width: 0.7rem; height: 0.7rem; border-radius: 50%; margin-right: 0.35rem; }
.dot.ok { background: var(--teal); } .dot.warn { background: var(--amber); } .dot.bad { background: var(--crimson); }
.banner { padding: 0.8rem 1.1rem; margin: 0.35rem 0 0.8rem 0; border-left: 6px solid; border-radius: 6px; font-size: 1.05rem; background: #fff; color: var(--ink); }
.banner.amber { border-color: var(--amber); background: #FDF3DC; }
.banner.crimson { border-color: var(--crimson); background: #FBE4E2; }
.plan { background: #fff; border: 1px solid var(--line); border-top: 5px solid var(--wasa); border-radius: 10px; padding: 1rem 1.2rem; height: 100%; box-shadow: 0 1px 2px rgba(15,23,42,.06); }
.plan.review { border-top-color: var(--amber); background: #FFFBEB; }
.plan.empty { border-top-color: var(--line); color: var(--soft); background: #F8FAFC; }
.plan h5 { margin: 0 0 0.35rem 0; font-size: 0.95rem; color: var(--soft); font-weight: 700; }
.plan .big { font-size: 1.3rem; font-weight: 700; color: var(--ink); }
.rank { font-size: 2.4rem; font-weight: 700; color: var(--wasa); line-height: 1; text-align: center; }
.aname { font-size: 1.2rem; font-weight: 700; }
.aname span { font-weight: 400; color: var(--soft); }
.headline { font-size: 1.12rem; margin: 0.2rem 0 0.35rem 0; color: var(--ink); }
.next { font-size: 0.98rem; color: var(--soft); margin: 0.3rem 0 0.35rem 0; }
.chip { display: inline-block; padding: 0.12rem 0.65rem; border-radius: 999px; font-size: 0.88rem; font-weight: 700; margin-right: 0.35rem; border: 1px solid; }
.chip.high { border-color: #93C5FD; background: #DBEAFE; color: #1E3A8A; }
.chip.medium { border-color: #FCD34D; background: #FEF3C7; color: #78350F; }
.chip.low { border-color: #FCA5A5; background: #FEE2E2; color: #7F1D1D; }
.tag.done { background: #E3F2EE; border-color: var(--teal); color: #1D5C54; }
.tag { display: inline-block; padding: 0.05rem 0.55rem; background: #FDF1D8; border: 1px solid var(--amber); color: #6B4700;
  font-weight: 700; font-size: 0.85rem; }
.bar { height: 20px; background: #E2E8F0; border-radius: 4px; overflow: hidden; position: relative; display: flex; margin-top: 0.5rem; }
.seg { height: 100%; }
.hatch { position: absolute; top: 0; left: 0; height: 100%; }
.hatch.medium { background: repeating-linear-gradient(135deg, rgba(255,255,255,0) 0 6px, rgba(255,255,255,.65) 6px 10px); }
.hatch.low { background: repeating-linear-gradient(135deg, rgba(255,255,255,0) 0 3px, rgba(255,255,255,.8) 3px 9px); }
.prio { font-size: 0.92rem; color: var(--soft); margin-top: 0.3rem; }
.legend span { display: inline-block; margin-right: 0.9rem; font-size: 0.88rem; color: var(--soft); }
.legend i { display: inline-block; width: 0.75rem; height: 0.75rem; margin-right: 0.3rem; vertical-align: -1px; }
.legend i.striped { background: repeating-linear-gradient(135deg, var(--wasa) 0 3px, #fff 3px 6px); outline: 1px solid var(--wasa); }
.sum { background: #fff; padding: 1rem 1.2rem; margin-bottom: 0.7rem; border: 1px solid var(--line); border-left: 5px solid var(--wasa); border-radius: 8px; }
.sum.amber { border-left-color: var(--amber); background: #FFFBEB; }
.sum h4 { margin: 0 0 0.35rem 0; font-size: 1.05rem; }
.sum ul { margin: 0; padding-left: 1.1rem; } .sum li { margin: 0.15rem 0; }
.steps { display: flex; flex-wrap: wrap; gap: 0.3rem; margin: 0.3rem 0 0.8rem 0; }
.steps span { padding: 0.2rem 0.55rem; border: 1px solid var(--line); background: #fff; font-size: 0.85rem; color: var(--soft); }
.steps span.done { background: #DCE9F5; color: var(--ink); border-color: #9CBBD6; }
.steps span.now { background: var(--wasa); color: #fff; border-color: var(--wasa); font-weight: 700; }
.steps span.esc { background: var(--crimson); color: #fff; border-color: var(--crimson); font-weight: 700; }
.card { font-family: 'IBM Plex Mono', ui-monospace, monospace !important; font-size: 0.86rem; white-space: pre-wrap;
  background: #fff; border-left: 5px solid var(--wasa); padding: 0.9rem 1rem; line-height: 1.5; }
.bangla { font-family: 'Hind Siliguri', sans-serif !important; font-size: 1.15rem; line-height: 1.75; background: #fff;
  padding: 0.9rem 1rem; border-left: 5px solid var(--teal); }
.box { padding: 0.6rem 0.95rem; margin: 0.35rem 0; background: #fff; border: 1px solid var(--line); border-left: 4px solid #94A3B8; border-radius: 6px; }
.role { background: #fff; padding: 0.8rem 1rem; border: 1px solid var(--line); border-top: 4px solid #94A3B8; border-radius: 8px; min-height: 7.5rem; }
.role h4 { margin: 0 0 0.3rem 0; font-size: 1rem; }
.role .score { font-size: 1.6rem; font-weight: 700; }
.role.down { border-top-color: var(--crimson); opacity: 0.75; }
.role.degraded { border-top-color: var(--amber); }
.small { font-size: 0.88rem; color: var(--soft); }
.scen { background: #fff; padding: 0.9rem 1.1rem; border: 1px solid var(--line); border-radius: 10px; min-height: 6.5rem; }
.scen b { font-size: 1.1rem; }
.stApp [data-testid="stVerticalBlockBorderWrapper"], .stApp div[data-testid="stVerticalBlock"] > div > div[data-testid="stVerticalBlockBorderWrapper"] { background: #fff; border-color: var(--line) !important; border-radius: 10px; box-shadow: 0 1px 2px rgba(15,23,42,.05); }
.stApp h2 { font-size: 2rem; } .stApp h4 { font-size: 1.3rem; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; animation: none !important; } }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------- API helpers
class ApiError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _detail(r: requests.Response) -> str:
    try:
        return str(r.json().get("detail", r.text))
    except ValueError:
        return r.text


def api_get(path: str, **params):
    r = requests.get(API + path, params=params or None, timeout=15)
    if not r.ok:
        raise ApiError(r.status_code, _detail(r))
    return r.json()


def api_post(path: str, json: dict | None = None, files=None):
    r = requests.post(API + path, json=json, files=files, timeout=60)
    if not r.ok:
        raise ApiError(r.status_code, _detail(r))
    return r.json()


def esc(x) -> str:
    return html.escape(str(x)) if x is not None else ""


def when(iso: str | None) -> str:
    """'2025-12-01T14:32:00Z' -> '14:32 UTC (20:32 Dhaka), 1 Dec 2025'."""
    if not iso:
        return "unknown time"
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return str(iso)
    return f"{t:%H:%M} UTC ({t + timedelta(hours=6):%H:%M} Dhaka), {t.day} {t:%b %Y}"


def flash(msg: str, kind: str = "success") -> None:
    st.session_state["flash"] = (kind, msg)


def show_flash() -> None:
    f = st.session_state.pop("flash", None)
    if f:
        getattr(st, f[0])(f[1])


def human_patterns(pats: list[str]) -> str:
    return ", ".join(PATTERNS.get(p, p.replace("_", " ")) for p in pats) or "nothing unusual"


def ev(item: dict, field: str):
    return next((e for e in item.get("evidence", []) if e["field"] == field), None)


def go_case(dma: str) -> None:
    st.session_state.update(page="Case", dma=dma)


# ---------------------------------------------------------------- plain language
def headline(it: dict) -> str:
    """One plain sentence for a queue row."""
    rules, pats = set(it["rules_fired"]), set(it["patterns"])
    nf = ev(it, "night_flow_kl_h")
    pct = (nf["value"] / nf["baseline"] - 1) if nf and isinstance(nf["value"], (int, float)) and nf["baseline"] else None
    if it.get("fallback"):
        return "Backup ranking only (the main decision service is off)"
    if "R1_reports_without_hydraulic" in rules:
        return "Many complaints, but meters and pressure look normal: check before sending anyone"
    if "billing_artifact" in pats:
        return "Billing mistake, not a leak: the meters did not show more water going in"
    if "R8_resolved" in rules or "recently_normalised" in pats:
        return "Back to normal after the repair"
    leak = pats & {"physical_loss_suspected", "night_flow_drift"}
    if leak and "R3_stale_feed" in rules:
        return f"Likely leak (night flow {pct:+.0%}), but some sensor data is old" if pct is not None else \
            "Likely leak, but some sensor data is old"
    if leak and "demand_surge" in pats:
        return "Likely leak, plus extra hot-weather use on top"
    if leak:
        return f"Likely leak: night-time flow is {pct:+.0%} above normal" if pct is not None else "Likely leak"
    if "demand_surge" in pats:
        return "Higher use from hot weather, not a leak"
    if "report_cluster" in pats:
        return "A few complaints, meters look normal"
    return "Nothing unusual"


def plain_summary(it: dict) -> list[str]:
    """Short, plain sentences built only from the item's own evidence."""
    out, pats = [], set(it["patterns"])
    try:
        nf, loss = ev(it, "night_flow_kl_h"), ev(it, "apparent_loss_excess_kl_day")
        if nf and isinstance(nf["value"], (int, float)) and nf["baseline"]:
            pct = nf["value"] / nf["baseline"] - 1
            if abs(pct) >= 0.05:
                out.append(f"Night-time water flow is <b>{pct:+.0%}</b> compared with this area's normal "
                           f"({nf['value']} vs {nf['baseline']} kL/h).")
            else:
                out.append(f"Night-time water flow is normal ({nf['value']} vs {nf['baseline']} kL/h).")
        if loss and isinstance(loss["value"], (int, float)) and loss["value"] > 0:
            out.append(f"About <b>{loss['value']:.0f} kL per day</b> more water goes in than is billed.")
        if "billing_artifact" in pats:
            out.append("Billed water jumped but the water going in did not: this is a billing mistake, not a leak.")
        if "demand_surge" in pats:
            out.append("Water use and inflow rose together (hot weather). That extra use is not a leak.")
        rep = ev(it, "unique_complaints")
        if rep and rep["value"]:
            extra = " Many of them are copies of the same social post." if "viral_repetition" in pats else ""
            out.append(f"<b>{rep['value']:g}</b> separate citizen complaint(s) recently.{extra}")
        for e in it.get("evidence", []):
            if e["field"] == "opened_at" and isinstance(e["value"], (int, float)):
                wo = e["label"].split(" (")[0].replace("work order ", "")
                out.append(f"Repair job {esc(wo)} has been open <b>{e['value']:.0f} days</b>.")
            if e["field"] == "pressure_kpa":
                out.append(f"{esc(e['label'][0].upper() + e['label'][1:])}.")
        sites = ev(it, "critical_sites_score")
        if sites and sites["value"]:
            names = sites["label"].replace("critical sites: ", "")
            out.append(f"Nearby: {esc(names)}.")
    except (KeyError, TypeError, ValueError):
        pass
    return out or ["Nothing unusual in the latest data."]


def bar_html(it: dict) -> str:
    band = it["confidence_band"]
    f = it["factors"]
    segs = "".join(f"<div class='seg' style='width:{v:.2f}%;background:{ROLE_COLORS.get(k, '#6B7F92')}'></div>"
                   for k, v in f.items() if v > 0)
    tip = ", ".join(f"{ROLE_NAMES.get(k, k)} {v:.1f}" for k, v in f.items())
    hatch = f"<div class='hatch {band}' style='width:{it['priority']:.2f}%'></div>" if band != "high" else ""
    return (f"<div class='bar' title='{esc(tip)}'>{segs}{hatch}</div>"
            f"<div class='prio'>priority {it['priority']:.0f} of 100 &nbsp; <span style='opacity:.8'>{esc(tip)}</span></div>")


# ---------------------------------------------------------------- shared chrome
try:
    queue = api_get("/api/queue")
except (requests.RequestException, ApiError) as e:
    st.error(f"Cannot reach the API at {API}. Start the platform with `docker compose up` (or `make dev`), then "
             f"reload this page. Details: {e}")
    st.stop()

items = queue["items"]
by_id = {i["dma_id"]: i for i in items}
ok = queue["global_ingest_status"] == "ok" and not queue.get("fallback") and not queue.get("read_only")
dot = "ok" if ok else ("bad" if queue.get("fallback") or queue.get("read_only") else "warn")
state_txt = "All systems normal" if ok else ("Running in safe mode" if dot == "bad" else "Some data is late")
st.markdown(f"<div class='appbar'><div class='brand'>💧 Leak priority console<span>Water loss command centre</span></div>"
            f"<div class='st'><span class='pill {dot}'>{state_txt}</span>Time in the data: <b>{esc(when(queue['as_of']))}</b>"
            f"</div></div>", unsafe_allow_html=True)
dashboard_role = st.radio("View as", ["Operator", "Control Room", "Crew", "NRW Analyst"],
                          key="dashboard_role", horizontal=True)
if dashboard_role == "Operator":
    st.session_state.setdefault("page", "Queue")
    st.radio("Page", list(PAGES), key="page", horizontal=True, format_func=PAGES.get, label_visibility="collapsed")
if queue.get("read_only"):
    st.markdown("<div class='banner crimson'><b>Database unreachable.</b> You are seeing the last saved list. "
                "Actions, uploads and replays are paused; the screen recovers by itself when the database is back."
                "</div>", unsafe_allow_html=True)
if queue.get("fallback"):
    st.markdown("<div class='banner crimson'><b>Backup ranking in use.</b> The main decision service is off, so the "
                "list uses simple rules only. Every area needs a human check.</div>", unsafe_allow_html=True)
if queue["global_ingest_status"] != "ok":
    st.markdown("<div class='banner amber'><b>Some sensor data is late.</b> Affected areas keep their last readings, "
                "show lower confidence and need a human check.</div>", unsafe_allow_html=True)
show_flash()


# ---------------------------------------------------------------- page: priorities
ACTED_ON = ("assigned", "acknowledged", "in_progress", "resolved", "closed")


def human_checked() -> set[str]:
    """Areas whose current case a person has already looked at: its manual review is resolved or rejected, or the case
    moved past 'new'. The data may still be uncertain (review_required stays on), but the human check is done."""
    if queue.get("read_only"):
        return set()
    try:
        cases = api_get("/api/cases")
        reviews = {r["case_id"]: r["status"] for r in api_get("/api/manual-reviews")}
    except (ApiError, requests.RequestException):
        return set()
    current: dict[str, dict] = {}
    for c in cases:   # the open case wins over older closed ones
        if c["dma_id"] not in current or current[c["dma_id"]]["status"] == "closed":
            current[c["dma_id"]] = c
    return {d for d, c in current.items() if c["status"] in ACTED_ON or reviews.get(c["case_id"]) in ("resolved", "rejected")}


def page_queue() -> None:
    st.markdown("## Where should tonight's crew go first?")
    slots = [l for l in queue.get("crew_plan", []) if "->" in l]
    checked = human_checked()
    review = [i for i in items if i["review_required"] and i["dma_id"] not in checked]
    cols = st.columns(3)
    for n in range(2):
        with cols[n]:
            if n < len(slots):
                head, tail = slots[n].split("->", 1)
                dma = tail.strip().split(":")[0]
                crew = head.split("(")[0].strip()
                if "assigned by a coordinator" in tail:
                    detail = tail.split("(", 1)[1].rstrip(")") if "(" in tail else ""
                    note = f"<b>Confirmed by a coordinator</b> ({esc(detail)})."
                else:
                    note = "Acoustic check: find the leak before digging. Waiting for a coordinator to confirm."
                st.markdown(f"<div class='plan'><h5>Crew job {n + 1} of 2 &nbsp; ({esc(crew)})</h5>"
                            f"<div class='big'>{esc(dma)} {esc(by_id.get(dma, {}).get('dma_name', ''))}</div>"
                            f"<div class='small'>{note}</div></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div class='plan empty'><h5>Crew job {n + 1}</h5>No crew job suggested right now.</div>",
                            unsafe_allow_html=True)
    with cols[2]:
        if review:
            names = "<br>".join(f"{esc(i['dma_id'])} {esc(i['dma_name'])}" for i in review[:4])
            st.markdown(f"<div class='plan review'><h5>Needs a human check</h5><div class='big'>{len(review)} "
                        f"area(s)</div><div class='small'>{names}</div></div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='plan empty'><h5>Needs a human check</h5>None right now.</div>",
                        unsafe_allow_html=True)
    others = [l for l in queue.get("crew_plan", []) if "->" not in l]
    if others:
        st.caption(". ".join(others) + ". Suggestions only: a coordinator assigns crews on the Case details page.")

    st.markdown("#### Ranked areas")
    leg = "".join(f"<span><i style='background:{ROLE_COLORS[k]}'></i>{ROLE_NAMES[k]}</span>"
                  for k in ("temporal", "hydraulic", "reports", "impact_uplift"))
    st.markdown(f"<div class='legend'>{leg}<span><i class='striped'></i>Striped = not sure</span>"
                f"<span>Bar length = priority</span></div>", unsafe_allow_html=True)
    important = [i for i in items if i["priority"] >= 2 or i["review_required"]]
    quiet = [i for i in items if i not in important]
    for it in important:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([0.6, 4.2, 2.6, 1.1], vertical_alignment="center")
            c1.markdown(f"<div class='rank'>{it['rank']}</div>", unsafe_allow_html=True)
            band = it["confidence_band"]
            plan = it.get("crew_plan") or ""
            handled = plan.startswith("Handled")
            tag = ""
            if it["review_required"] and not handled:
                tag = (" <span class='tag done'>Human check done</span>" if it["dma_id"] in checked
                       else " <span class='tag'>Needs a human check</span>")
            if handled:
                tag += " <span class='tag done'>Handled</span>"
                rest = plan.replace("Handled: ", "")
                nxt = esc(rest[:1].upper() + rest[1:]) + "."
            elif plan.startswith("Assigned to"):
                nxt = f"Case in progress: {esc(plan)}."
            elif plan.startswith(("Returned by", "Escalated", "Resolved")):
                nxt = f"{esc(plan)}."
            else:
                nxt = f"Next step: {esc(it['next_step'])}"
            c2.markdown(f"<div class='aname'>{esc(it['dma_id'])} <span>{esc(it['dma_name'])}</span></div>"
                        f"<div class='headline'>{esc(headline(it))}</div>"
                        f"<div><span class='chip {band}'>{band} confidence</span>{tag}</div>"
                        f"<div class='next'>{nxt}</div>", unsafe_allow_html=True)
            c3.markdown(bar_html(it), unsafe_allow_html=True)
            c4.button("Open", key=f"open_{it['dma_id']}", on_click=go_case, args=(it["dma_id"],),
                      use_container_width=True, type="primary" if it["rank"] <= 2 else "secondary")
    if quiet:
        with st.expander(f"{len(quiet)} other areas look normal"):
            for it in quiet:
                st.markdown(f"**{esc(it['dma_id'])}** {esc(it['dma_name'])}: {esc(headline(it))} "
                            f"(priority {it['priority']:.1f}, {it['confidence_band']} confidence)")
    with st.expander("How to read this page"):
        st.markdown("- The list is ranked by **priority** (0 to 100). It combines four checks: night flow, pressure "
                    "and repair jobs, citizen reports, and impact (schools, clinics, hospitals, people).\n"
                    "- **Confidence** says how sure the system is. Old sensor data or checks that disagree lower it.\n"
                    "- **Needs a human check** means a person should look before acting. Once the control room has "
                    "reviewed it (or a crew has taken the case), it shows **Human check done**.\n"
                    "- The system only **suggests**. Nothing is sent or changed until a person acts on the Case page.")


# ---------------------------------------------------------------- page: case details
def _case_for(dma: str):
    cases = [c for c in api_get("/api/cases") if c["dma_id"] == dma]
    open_ = [c for c in cases if c["status"] != "closed"]
    return (open_ or cases or [None])[0]


def _stepper(status: str) -> str:
    if status == "escalated":
        return "<div class='steps'><span class='esc'>Escalated: needs a new assignment</span></div>"
    idx = STEPS.index(status) if status in STEPS else 0
    parts = [f"<span class='{'done' if n < idx else 'now' if n == idx else ''}'>{STEP_LABEL[s]}</span>"
             for n, s in enumerate(STEPS)]
    return "<div class='steps'>" + "".join(parts) + "</div>"


def _remember_actor() -> None:
    st.session_state["_actor"] = st.session_state.get("actor", "")


def _closure_event(case: dict) -> dict:
    return next((entry for entry in reversed(case["audit"]) if entry["action"] == "close"), {})


def _action_box(dma: str, read_only: bool) -> None:
    st.markdown("#### Take action")
    try:
        case = _case_for(dma)
    except ApiError as e:
        st.warning(f"Cases are unavailable right now: {e.detail}")
        return
    if case is None:
        st.info("No case for this area. The system opens one when the area needs attention (priority 40 or more, or "
                "a human check).")
        return
    st.markdown(_stepper(case["status"]), unsafe_allow_html=True)
    try:
        older = [c for c in api_get("/api/cases") if c["dma_id"] == dma and c["status"] == "closed"
                 and c["case_id"] != case["case_id"]]
    except ApiError:
        older = []
    for c in older[-1:]:
        last = _closure_event(c)
        st.caption(f"Previous case {c['case_id']} was closed by {last.get('actor', '?')} at {when(last.get('ts'))}. "
                   f"{last.get('note') or ''}")
    st.markdown(f"Case **{esc(case['case_id'])}**. Owner: **{esc(case['owner'] or 'nobody yet')}**. "
                f"Crew: **{esc(case['crew_id'] or 'none')}**.")
    if case["review_required"]:
        st.caption("The Control Room view tracks this case's manual review.")
    if case["status"] == "escalated":
        handoff = next((a for a in reversed(case["audit"]) if a["action"] in ("reject", "escalate")), None)
        if handoff and handoff["action"] == "reject":
            st.warning("The crew returned this assignment. See History for the reason.")
    actions = NEXT.get(case["status"], [])
    if read_only:
        st.warning("Actions are paused while the database is unreachable.")
        return
    if not actions:
        last = _closure_event(case)
        st.success(f"Closed by {last.get('actor', '?')} at {when(last.get('ts'))}. {last.get('note') or ''}")
        st.caption("A new case opens only if new readings, arriving after this time, still show a problem.")
        return
    if "actor" not in st.session_state:
        st.session_state["actor"] = st.session_state.get("_actor", "")
    st.text_input("Your name or role (saved in the history)", key="actor", placeholder="e.g. coordinator-1",
                  on_change=_remember_actor)
    action = st.radio("What do you want to do?", actions, format_func=ACTION_LABEL.get, key="action", horizontal=True)
    if action == "assign":
        c1, c2 = st.columns(2)
        c1.text_input("Who owns it", key="owner", placeholder="crew_lead_night")
        c2.selectbox("Crew", CREWS, key="crew")
    if action in ("resolve", "close"):
        st.selectbox("Outcome", OUTCOMES, key="outcome",
                     help="Pick a 'False positive' outcome when the alarm turned out not to be a leak.")
    st.text_input("Note (optional)", key="note")
    if st.button(ACTION_LABEL[action], key="do_action", type="primary", use_container_width=True):
        actor = (st.session_state.get("actor") or "").strip()
        if not actor:
            st.warning("Type your name or role first; every action is saved in the history.")
            return
        _remember_actor()
        note = (st.session_state.get("note") or "").strip()
        if action in ("resolve", "close"):
            note = f"Outcome: {st.session_state.get('outcome', OUTCOMES[0])}." + (f" {note}" if note else "")
        body = {"action": action, "actor": actor, "note": note, "expected_status": case["status"]}
        if action == "assign":
            body["owner"] = (st.session_state.get("owner") or "").strip() or None
            crew = st.session_state.get("crew")
            body["crew_id"] = None if crew in (None, "(no crew)") else crew
        try:
            out = api_post(f"/api/cases/{case['case_id']}/actions", body)
            flash(f"Done: case {out['case_id']} {DONE_LABEL[action]} by {actor}.")
            st.rerun()
        except ApiError as e:
            st.error(f"Not done: {e.detail}")


def page_case() -> None:
    ids = [i["dma_id"] for i in items]
    if st.session_state.get("dma") not in ids:
        st.session_state["dma"] = ids[0]
    dma = st.selectbox("Area", ids, key="dma", format_func=lambda d: f"#{by_id[d]['rank']}  {d}  {by_id[d]['dma_name']}")
    try:
        d = api_get(f"/api/dma/{dma}")
    except ApiError as e:
        st.error(f"Could not load {dma}: {e.detail}")
        return
    it = d["item"]
    band = it["confidence_band"]
    tag = ""
    if it["review_required"]:
        tag = (" <span class='tag done'>Human check done</span>" if dma in human_checked()
               else " <span class='tag'>Needs a human check</span>")
    st.markdown(f"## #{it['rank']} {esc(it['dma_id'])} {esc(it['dma_name'])}", unsafe_allow_html=True)
    st.markdown(f"<span class='chip {band}'>{band} confidence ({it['confidence']:.2f})</span>{tag} "
                f"&nbsp; priority {it['priority']:.0f} of 100", unsafe_allow_html=True)

    left, right = st.columns([1.5, 1], gap="large")
    with left:
        st.markdown("<div class='sum'><h4>What's happening</h4><ul>" +
                    "".join(f"<li>{s}</li>" for s in plain_summary(it)) + "</ul></div>", unsafe_allow_html=True)
        crew = (it.get("crew_plan") or "").split(" - suggested")[0]
        st.markdown(f"<div class='sum'><h4>What we suggest</h4>{esc(it['next_step'])}."
                    + (f"<br><span class='small'>Crew: {esc(crew)}. A coordinator must confirm.</span>" if crew else "")
                    + "</div>", unsafe_allow_html=True)
        plain = {"night-flow / NRW signal": "The night-flow check", "pressure / stress": "the pressure check",
                 "citizen reports is": "the citizen-report check is", "citizen reports": "the citizen-report check"}
        unsure = [esc(c) for c in it["caveats"]]
        if it.get("frozen_since") and not any("frozen" in c for c in it["caveats"]):
            unsure.insert(0, f"Pressure view frozen at {esc(when(it['frozen_since']))}.")
        for c in it["conflicts"]:
            for a, b in plain.items():
                c = c.replace(a, b)
            unsure.append(esc(c[0].upper() + c[1:]))
        if unsure:
            st.markdown("<div class='sum amber'><h4>What we're not sure about</h4><ul>" +
                        "".join(f"<li>{u}</li>" for u in unsure) + "</ul></div>", unsafe_allow_html=True)
        if st.button("Explain this area in plain words", key="llm"):
            with st.spinner("Asking Claude; it may only use the numbers shown on this page..."):
                try:
                    s = api_get(f"/api/dma/{dma}", llm=1)
                except ApiError as e:
                    s = {"llm_source": None}
                    st.error(f"Summary failed: {e.detail}")
            if s.get("llm_source") == "llm":
                with st.container(border=True):
                    st.markdown(s["llm_text"].replace("**", ""))
                st.caption("AI wording by Claude from the evidence fields above (cited in [brackets]). Every number "
                           "was checked against the stored data; the decision stays with a person.")
            elif s.get("llm_source") == "template":
                st.info("AI wording is unavailable right now (no key, switched off, or it failed our number check), "
                        "so only the summary above is shown.")
    with right:
        _action_box(dma, bool(d.get("read_only")))

    tabs = st.tabs(["Why", "Alerts (Bangla / Banglish)", "Data and charts", "Citizen reports", "The 4 checks",
                    "History"])
    with tabs[0]:
        c = st.columns(2)
        with c[0]:
            st.markdown("**Other explanations we ruled out**")
            for x in it["alternatives"] or ["None needed for this area."]:
                st.markdown(f"<div class='box'>{esc(x)}</div>", unsafe_allow_html=True)
        with c[1]:
            st.markdown("**For people to decide**")
            for x in it["human_decides"] or ["Whether to act on this area at all."]:
                st.markdown(f"<div class='box'>{esc(x)}</div>", unsafe_allow_html=True)
        if it["rules_fired"]:
            st.caption("Decision rules applied: " + ", ".join(it["rules_fired"]))
        with st.expander("Full evidence card (as in the brief)"):
            st.markdown(f"<div class='card'>{esc(d.get('card_en') or 'Card unavailable')}</div>", unsafe_allow_html=True)
    with tabs[1]:
        st.markdown("**Bangla**")
        st.markdown(f"<div class='bangla'>{esc(d.get('alert_bn') or 'Alert unavailable')}</div>", unsafe_allow_html=True)
        st.markdown("**Banglish**")
        st.markdown(f"<div class='box'>{esc(d.get('alert_banglish') or 'Alert unavailable')}</div>",
                    unsafe_allow_html=True)
    with tabs[2]:
        _data_tab(d, it)
    with tabs[3]:
        if d.get("reports"):
            r = pd.DataFrame(d["reports"])
            r["when"] = r.ts.map(when)
            r["language"] = r.apply(lambda x: x.language if x.language == x.language_detected else
                                    f"{x.language} -> {x.language_detected}", axis=1)
            st.dataframe(r[["when", "channel", "text", "language", "issue", "resolve_method", "cluster_id"]]
                         .rename(columns={"resolve_method": "how we found the area", "cluster_id": "same complaint as"}),
                         hide_index=True, use_container_width=True)
            st.caption("Copies of the same complaint share a 'same complaint as' id. 'en -> banglish' means the "
                       "original language label was wrong and we corrected it.")
        else:
            st.caption("No citizen reports mapped to this area.")
    with tabs[4]:
        cols = st.columns(4)
        for col, role in zip(cols, ["temporal", "hydraulic", "reports", "impact"]):
            r = it["roles"].get(role)
            with col:
                if r is None:
                    st.markdown(f"<div class='role down'><h4>{ROLE_LONG[role]}</h4>Unavailable: ranked without it."
                                f"</div>", unsafe_allow_html=True)
                    continue
                notes = "<br>".join(esc(n) for n in r["notes"][:2])
                st.markdown(f"<div class='role {r['status']}'><h4>{ROLE_LONG[role]}</h4><span class='score'>"
                            f"{r['score']:.2f}</span> score, confidence {r['confidence']:.2f}<br><span class='small'>"
                            f"{esc(human_patterns(r['patterns']))}<br>{notes}</span></div>", unsafe_allow_html=True)
    with tabs[5]:
        _history_tab(dma)


def _data_tab(d: dict, it: dict) -> None:
    if not d.get("metrics"):
        st.caption("Measurements are unavailable right now.")
        return
    raw = pd.DataFrame(d["metrics"])
    raw["t"] = pd.to_datetime(raw.ts, utc=True)
    raw = raw[raw.t <= pd.Timestamp(queue["as_of"])]
    latest = raw.sort_values("t", ascending=False).head(4)
    flags = latest["flags"].map(lambda f: ", ".join(json.loads(f)) if isinstance(f, str) and f.startswith("[") else str(f))
    table = pd.DataFrame({
        "observed": latest.obs_ts.fillna(latest.ts).map(when), "night flow (kL/h)": latest.night_flow_kl_h,
        "inflow (kL/day)": latest.inflow_kl, "metered (kL/day)": latest.metered_consumption_kl,
        "apparent loss (kL/day)": (latest.inflow_kl - latest.metered_consumption_kl).round(1), "flags": flags,
        "flags set at": latest.flags_applied_at.map(lambda x: when(x) if isinstance(x, str) and x else ""),
        "source": latest.source})
    stale = any(("stale" in f or "estimated" in f) for f in flags)
    with st.expander("Latest measurements (exactly what the system is using)", expanded=True):
        st.dataframe(table, hide_index=True, use_container_width=True)
        if stale:
            st.caption("These are the last known readings with their original time. They are flagged stale or "
                       "estimated, so confidence is capped.")
    daily = raw[raw.t == raw.t.dt.normalize()].copy()
    daily["apparent loss (kL/day)"] = daily.inflow_kl - daily.metered_consumption_kl
    daily["night flow (kL/h)"] = daily.night_flow_kl_h
    daily["data"] = daily.source.map(lambda s: "generated history" if s == "generated" else
                                     "organisers' data" if s == "original" else "replayed scenario")
    long = daily.melt(id_vars=["t", "data"], value_vars=["night flow (kL/h)", "apparent loss (kL/day)"])
    base = alt.Chart(long).encode(x=alt.X("t:T", title=None))
    chart = base.mark_line(color="#9CB3C6").encode(y=alt.Y("value:Q", title=None)) + base.mark_circle(size=50).encode(
        y="value:Q", color=alt.Color("data:N", title=None, scale=alt.Scale(
            domain=["generated history", "organisers' data", "replayed scenario"],
            range=["#A7B8C6", "#1B6CA8", "#C98A0B"])),
        tooltip=[alt.Tooltip("t:T", title="day"), "variable", alt.Tooltip("value:Q", format=".1f"), "data"])
    st.altair_chart(chart.properties(height=180).facet(row=alt.Row("variable:N", title=None))
                    .resolve_scale(y="independent"), use_container_width=True)
    with st.expander("Repair jobs, pressure events and sensors"):
        for key, title in (("work_orders", "Repair jobs (work orders)"), ("pressure_events", "Pressure events"),
                           ("sensors", "Pressure sensors")):
            if d.get(key):
                st.markdown(f"**{title}**")
                st.dataframe(pd.DataFrame(d[key]), hide_index=True, use_container_width=True)


def _history_tab(dma: str) -> None:
    try:
        case = _case_for(dma)
    except ApiError as e:
        st.caption(f"History unavailable: {e.detail}")
        return
    if case and case["audit"]:
        audit = pd.DataFrame(case["audit"])[["ts", "actor", "action", "from_status", "to_status", "note"]]
        audit["ts"] = audit.ts.map(when)
        st.dataframe(audit.rename(columns={"ts": "time in the data", "from_status": "from", "to_status": "to"}),
                     hide_index=True, use_container_width=True)
    else:
        st.caption("No actions yet for this area.")
    st.markdown(f"[Download the full history of all cases (CSV)]({PUBLIC_API}/api/audit/export?format=csv)")


# ---------------------------------------------------------------- page: map
def page_map(focus_dma: str | None = None) -> None:
    st.markdown("## Map")
    try:
        mp = api_get("/api/map")
    except ApiError as e:
        st.error(f"Map unavailable: {e.detail}")
        return
    if not mp["dmas"]:
        st.warning("The map needs the database, which is unreachable right now.")
        return
    st.markdown("<div class='legend'><span><i style='background:#1B6CA8'></i>High confidence</span>"
                "<span><i style='background:#C98A0B'></i>Medium</span><span><i style='background:#B3261E'></i>Low</span>"
                "<span><i style='background:#2A7F75'></i>School, clinic or hospital</span>"
                "<span>Bigger circle = higher priority</span></div>", unsafe_allow_html=True)
    color = {"high": [27, 108, 168, 210], "medium": [201, 138, 11, 210], "low": [179, 38, 30, 210]}
    dmas = pd.DataFrame(mp["dmas"])
    dmas["color"] = dmas.band.map(color)
    dmas["radius"] = 180 + dmas.priority * 9
    dmas["label"] = dmas.apply(lambda r: f"#{r['rank']} {r['dma_id']} {r['name']}", axis=1)
    polys = [{"dma_id": r.dma_id, "polygon": [list(p) for p in r.polygon]} for r in dmas.itertuples() if r.polygon]
    layers = [
        pdk.Layer("PolygonLayer", polys, get_polygon="polygon", get_fill_color=[27, 108, 168, 40],
                  get_line_color=[27, 108, 168], line_width_min_pixels=2, pickable=False),
        pdk.Layer("ScatterplotLayer", dmas, get_position=["lon", "lat"], get_radius="radius", get_fill_color="color",
                  get_line_color=[255, 255, 255], line_width_min_pixels=2, stroked=True, pickable=True),
    ]
    if mp["sites"]:
        sites = pd.DataFrame(mp["sites"]).assign(label=lambda x: x["name"] + " (" + x["site_type"] + ")")
        layers.append(pdk.Layer("ScatterplotLayer", sites, get_position=["lon", "lat"], get_radius=70,
                                get_fill_color=[42, 127, 117, 230], pickable=True))
    if mp["reports"]:
        reps = pd.DataFrame(mp["reports"]).assign(label=lambda x: "report " + x["report_id"] + " (" + x["channel"] + ")")
        layers.append(pdk.Layer("ScatterplotLayer", reps, get_position=["lon", "lat"], get_radius=45,
                                get_fill_color=[201, 138, 11, 200], pickable=True))
    focus = next((dma for dma in mp["dmas"] if dma["dma_id"] == focus_dma), None)
    view = (pdk.ViewState(latitude=focus["lat"], longitude=focus["lon"], zoom=13.5) if focus else
            pdk.ViewState(latitude=23.775, longitude=90.395, zoom=11.9))
    st.pydeck_chart(pdk.Deck(layers=layers, map_provider="carto", map_style="light", tooltip={"text": "{label}"},
                             initial_view_state=view),
                    use_container_width=True)
    st.caption("Point at a circle to see its name. Outlined areas are the two DMAs with official boundaries; small "
               "amber dots are citizen reports with a location.")


# ---------------------------------------------------------------- page: practice scenarios
def _replay(ids: list[str], reset_first: bool = False) -> None:
    try:
        if reset_first:
            api_post("/api/reset")
        out = None
        for s in ids:
            out = api_post(f"/api/scenarios/{s}/replay")
        flash(f"Ran scenario {' then '.join(ids)}. Time in the data is now {when(out['as_of'])}. "
              f"Open Priorities to see what changed.")
    except ApiError as e:
        flash(f"Could not run the scenario: {e.detail}", "error")


def _reset() -> None:
    try:
        api_post("/api/reset")
        flash("Back to the start (1 Dec 2025, 16:30 UTC).")
    except ApiError as e:
        flash(f"Reset failed: {e.detail}", "error")


def page_scenarios() -> None:
    ro = bool(queue.get("read_only"))
    st.markdown("## Practice scenarios")
    st.caption("Each button loads the organisers' test files and moves the time forward. Press **Reset to the start** "
               "first so the numbers match the demo script.")
    st.button("Reset to the start", key="reset", on_click=_reset, disabled=ro)
    st.markdown("#### Live demo (the judge picks one)")
    live = {"B": ("Scenario B: a flood of copied complaints",
                  "Many people post 'no water' but the meters look normal. Expect: check first, no crew sent."),
            "C": ("Scenario C: pressure sensors stop updating",
                  "Two sensors go stale or offline. Expect: lower confidence and a human check, last readings kept.")}
    cols = st.columns(3)
    for col, (sid, (title, what)) in zip(cols, live.items()):
        with col:
            st.markdown(f"<div class='scen'><b>{title}</b><br><span class='small'>{what}</span></div>",
                        unsafe_allow_html=True)
            st.button(f"Run scenario {sid}", key=f"replay_{sid}", on_click=_replay, args=([sid],), disabled=ro,
                      use_container_width=True, type="primary")
    with cols[2]:
        st.markdown("<div class='scen'><b>B and C together</b><br><span class='small'>Used if two teams tie. "
                    "Starts from a reset, then runs B and C.</span></div>", unsafe_allow_html=True)
        st.button("Run B and C together", key="replay_BC", on_click=_replay, args=(["B", "C"], True), disabled=ro,
                  use_container_width=True)
    st.markdown("#### Other scenarios")
    other = {"A": "A: billing mistake (not a leak)", "D": "D: hot weather plus a real leak",
             "E": "E: repair job closed, flow back to normal"}
    cols = st.columns(3)
    for col, (sid, label) in zip(cols, other.items()):
        col.button(label, key=f"replay_{sid}", on_click=_replay, args=([sid],), disabled=ro, use_container_width=True)
    if ro:
        st.caption("Scenarios, reset and uploads are paused while the database is unreachable.")

    with st.expander("Upload a data file and see rejected rows"):
        c1, c2 = st.columns([1, 2])
        entity = c1.selectbox("Data type", ["dma_metrics", "citizen_reports", "work_orders", "pressure_events",
                                            "dma_master", "critical_sites", "crews", "landmark_gazetteer"], key="entity")
        up = c2.file_uploader("CSV or JSON file", type=["csv", "json"], key="upload")
        if st.button("Upload file", key="ingest", disabled=ro) and up is not None:
            try:
                rep = api_post(f"/api/ingest/{entity}", files={"file": (up.name, up.getvalue())})
                (st.success if not rep["rejected"] else st.warning)(
                    f"{rep['accepted']} rows accepted, {rep['rejected']} rejected and logged.")
                if rep["rejections"]:
                    st.dataframe(pd.DataFrame(rep["rejections"]), hide_index=True, use_container_width=True)
            except ApiError as e:
                st.error(f"File not uploaded: {e.detail}")
        st.markdown("**Rejected rows so far**")
        try:
            rej = api_get("/api/ingest/rejections")
            if rej:
                st.dataframe(pd.DataFrame(rej)[["ts", "entity", "source_file", "row_number", "reason", "field"]].head(50),
                             hide_index=True, use_container_width=True)
            else:
                st.caption("None yet. Try uploading samples/invalid_ingest.csv as dma_metrics: all 6 rows are rejected.")
        except ApiError as e:
            st.caption(f"Rejection log unavailable: {e.detail}")


# ---------------------------------------------------------------- page: system health
def _toggle(target: str) -> None:
    try:
        api_post("/api/admin/faults", {"target": target, "down": bool(st.session_state[f"fault_{target}"])})
    except ApiError as e:
        flash(f"Switch failed: {e.detail}", "error")


def page_health() -> None:
    st.markdown("## System health")
    h = api_get("/health")
    comp = h["components"]
    parts = [("Database", comp["db"]), ("Data feeds", comp["ingest"]), ("Decision service", comp["fusion"]),
             ("AI wording", comp["llm"])] + [(ROLE_LONG[k], v) for k, v in comp["roles"].items()]
    good = {"ok", "live"}
    cells = "".join(
        f"<div class='box'><span class='dot {'ok' if v in good else 'warn' if v in ('degraded', 'disabled') else 'bad'}'>"
        f"</span><b>{esc(name)}</b>: {esc(v)}</div>" for name, v in parts)
    st.markdown(cells, unsafe_allow_html=True)
    st.caption(f"Policy {h['policy_version']}, checks {h['model_version']}. Last decision run at {when(h.get('snapshot_at'))}.")

    st.markdown("#### Resilience switches (for the demo)")
    st.caption("Turn a part off to see how the platform copes. For a real database outage run "
               "`docker compose stop db`, then `docker compose start db`.")
    active = set(api_get("/api/admin/faults")["active"])
    labels = {"reports": "Turn off the citizen-report reader", "fusion": "Turn off the decision service",
              "temporal": "Turn off the night-flow check", "hydraulic": "Turn off the pressure check",
              "impact": "Turn off the impact check", "llm": "Turn off AI wording",
              "db": "Simulate a database outage"}
    cols = st.columns(2)
    for n, (t, label) in enumerate(labels.items()):
        st.session_state[f"fault_{t}"] = t in active
        cols[n % 2].toggle(label, key=f"fault_{t}", on_change=_toggle, args=(t,))

    st.markdown("#### For the judges")
    st.markdown(f"- [Grafana dashboard]({GRAFANA}) and [Prometheus]({PROMETHEUS}/graph?g0.expr=sum%20by%20(path)%20"
                f"(rate(nrw_http_requests_total%5B1m%5D)))\n"
                f"- [Health JSON]({PUBLIC_API}/health), [raw metrics]({PUBLIC_API}/metrics), [API reference]({PUBLIC_API}/docs)\n"
                "- Load test: `docs/LOADTEST.md`. Validation: `docs/VALIDATION.md`.")


if dashboard_role == "Operator":
    {"Queue": page_queue, "Case": page_case, "Map": page_map, "Scenarios": page_scenarios,
     "Health": page_health}[st.session_state["page"]]()
else:
    dashboards = RoleDashboards(get=api_get, post=api_post, flash=flash, when=when, show_data=_data_tab,
                                show_map=page_map, audit_url=f"{PUBLIC_API}/api/audit/export?format=csv", crew_ids=CREWS[1:])
    try:
        dashboards.show(dashboard_role, queue)
    except (ApiError, requests.RequestException) as e:
        st.error(f"Could not complete the dashboard request. {e}")
