"""Leak priority console: the operator app (PLAN Task 14).

Chosen at 12:40 after the team compared two builds; it folds in the best ideas of Saikat's version (commit 117bcd3).

Run:  API_URL=http://localhost:8000 streamlit run ui/app.py --server.port 8501
Talks to the API only (ARCHITECTURE §13). Design: priority bars are solid when the system is confident and hatched
when it is not, so uncertainty is visible inside the ranking; tonight's crew limit is drawn as physical slots.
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

API = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
PUBLIC_API = os.environ.get("PUBLIC_API_URL", "http://localhost:8000").rstrip("/")
PROMETHEUS = os.environ.get("PROMETHEUS_URL", "http://localhost:9090").rstrip("/")
PAGES = ["Queue", "Case", "Map", "Scenarios", "Health"]
ROLE_NAMES = {"temporal": "Night flow and loss", "hydraulic": "Pressure and work orders", "reports": "Citizen reports",
              "impact": "Impact (sites, people, SLA)", "impact_uplift": "Impact (sites, people, SLA)",
              "fallback_rules": "Fallback rules"}
ROLE_COLORS = {"temporal": "#1B6CA8", "hydraulic": "#2A7F75", "reports": "#C98A0B", "impact_uplift": "#6B7F92",
               "fallback_rules": "#B3261E"}
PATTERNS = {"physical_loss_suspected": "suspected physical loss", "night_flow_drift": "night-flow drift",
            "billing_artifact": "billing artifact (not a loss)", "demand_surge": "demand surge",
            "recently_normalised": "back to normal", "unusual_pattern": "unusual pattern",
            "pressure_drop": "pressure drop", "aged_work_order": "old work order",
            "demand_driven_pressure": "demand-driven pressure dip", "report_cluster": "report cluster",
            "viral_repetition": "viral repetition"}
NEXT = {"new": ["assign"], "assigned": ["acknowledge", "escalate"], "acknowledged": ["start", "escalate"],
        "in_progress": ["resolve", "escalate"], "escalated": ["assign"], "resolved": ["close"], "closed": []}
ACTION_LABEL = {"assign": "Assign", "acknowledge": "Acknowledge", "start": "Start work", "escalate": "Escalate",
                "resolve": "Mark resolved", "close": "Close case"}
DONE_LABEL = {"assign": "assigned", "acknowledge": "acknowledged", "start": "started", "escalate": "escalated",
              "resolve": "marked resolved", "close": "closed"}

st.set_page_config(page_title="Leak priority console", page_icon="💧", layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=IBM+Plex+Mono:wght@400;600&family=Hind+Siliguri:wght@400;600&display=swap');
:root { --paper:#EEF3F6; --ink:#13293D; --wasa:#1B6CA8; --amber:#C98A0B; --crimson:#B3261E; --teal:#2A7F75; --line:#C9D6DF; }
.stApp { background: var(--paper); color: var(--ink); }
.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp [data-testid="stMarkdownContainer"],
.stApp [data-testid="stMetric"] *, .stApp [data-testid="stSidebar"] p, .stApp [data-testid="stCaptionContainer"] {
  font-family: 'Atkinson Hyperlegible', system-ui, sans-serif !important; }
.stApp [data-testid="stIconMaterial"] { font-family: 'Material Symbols Rounded' !important; }
.stApp [data-testid="stMetricValue"] { color: var(--ink) !important; font-size: 2rem; }
.stApp [data-testid="stMetricLabel"] p { color: #3D5568 !important; font-size: 0.95rem; }
.stApp [data-testid="stSidebar"] { background: #DCE6EC; }
.stApp [data-testid="stSidebar"] * { color: var(--ink); }
.stApp header[data-testid="stHeader"] { background: var(--paper); }
.stApp [data-testid="stAppDeployButton"], .stApp [data-testid="stMainMenu"] { display: none; }
.stApp div[role="radiogroup"][aria-label="Page"] label { font-size: 1.05rem; }
h1, h2, h3 { font-family: 'Atkinson Hyperlegible', system-ui, sans-serif; color: var(--ink); letter-spacing: -0.01em; }
.clock { font-size: 1.05rem; color: var(--ink); margin: -0.4rem 0 0.6rem 0; }
.clock b { font-size: 1.35rem; }
.banner { padding: 0.7rem 1rem; margin: 0.35rem 0; border-left: 6px solid; font-size: 1.02rem; background: #fff; }
.banner.amber { border-color: var(--amber); background: #FDF3DC; }
.banner.crimson { border-color: var(--crimson); background: #FBE4E2; }
.banner.info { border-color: var(--wasa); background: #E3EEF7; }
.qrow { display: grid; grid-template-columns: 3.2rem 1fr 15rem; gap: 0.9rem; align-items: center;
  padding: 0.75rem 0.4rem; border-bottom: 1px solid var(--line); }
.qrank { font-size: 2rem; font-weight: 700; color: var(--wasa); text-align: right; }
.qname { font-size: 1.15rem; font-weight: 700; }
.qname span { font-weight: 400; color: #4A6075; }
.qmeta { font-size: 0.95rem; color: #2E4458; margin-top: 0.15rem; }
.qstep { font-size: 0.95rem; margin-top: 0.2rem; }
.bar { height: 16px; background: #DCE6EC; position: relative; }
.fill { height: 100%; }
.fill.high { background: var(--wasa); }
.fill.medium { background: repeating-linear-gradient(135deg, var(--wasa) 0 6px, #9CBBD6 6px 10px); }
.fill.low { background: repeating-linear-gradient(135deg, var(--wasa) 0 2px, transparent 2px 9px); outline: 1px solid var(--wasa); }
.prio { font-size: 0.9rem; margin-top: 0.25rem; }
.chip { display: inline-block; padding: 0.05rem 0.5rem; border-radius: 999px; font-size: 0.85rem; margin-right: 0.3rem; border: 1px solid; }
.chip.high { border-color: var(--wasa); color: var(--wasa); }
.chip.medium { border-color: var(--amber); color: #7A5200; }
.chip.low { border-color: var(--crimson); color: var(--crimson); }
.tag-review { display: inline-block; padding: 0.05rem 0.55rem; background: #FDF1D8; border: 1px solid var(--amber);
  color: #6B4700; font-weight: 700; font-size: 0.85rem; }
.slot { border: 2px solid var(--wasa); background: #fff; padding: 0.6rem 0.8rem; margin-bottom: 0.5rem; }
.slot.empty { border-style: dashed; color: #6B7F92; background: transparent; }
.slot b { color: var(--wasa); }
.card { font-family: 'IBM Plex Mono', ui-monospace, monospace; font-size: 0.86rem; white-space: pre-wrap;
  background: #fff; border-left: 5px solid var(--wasa); padding: 0.9rem 1rem; line-height: 1.5; }
.bangla { font-family: 'Hind Siliguri', sans-serif; font-size: 1.15rem; line-height: 1.75; background: #fff;
  padding: 0.9rem 1rem; border-left: 5px solid var(--teal); }
.box { padding: 0.6rem 0.9rem; margin: 0.3rem 0; background: #fff; border-left: 4px solid var(--line); }
.box.amber { border-color: var(--amber); background: #FDF7EA; }
.box.crimson { border-color: var(--crimson); }
.role { background: #fff; padding: 0.6rem 0.8rem; border-top: 4px solid var(--line); min-height: 7.5rem; }
.role h4 { margin: 0 0 0.3rem 0; font-size: 1rem; }
.role .score { font-size: 1.6rem; font-weight: 700; }
.role.down { border-top-color: var(--crimson); opacity: 0.75; }
.role.degraded { border-top-color: var(--amber); }
.small { font-size: 0.88rem; color: #3D5568; }
.fpoints { margin-top: 0.3rem; line-height: 1.5; }
.fp { display: inline-block; font-size: 0.8rem; color: #2E4458; margin-right: 0.6rem; white-space: nowrap; }
.fp i { display: inline-block; width: 0.6rem; height: 0.6rem; margin-right: 0.25rem; vertical-align: baseline; }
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
    """'2025-12-01T14:32:00Z' -> '14:32 UTC (20:32 local), 1 Dec 2025'."""
    if not iso:
        return "unknown time"
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return str(iso)
    return f"{t:%H:%M} UTC ({t + timedelta(hours=6):%H:%M} local), {t.day} {t:%b %Y}"


def flash(msg: str, kind: str = "success") -> None:
    st.session_state["flash"] = (kind, msg)


def show_flash() -> None:
    f = st.session_state.pop("flash", None)
    if f:
        getattr(st, f[0])(f[1])


def human_patterns(pats: list[str]) -> str:
    return ", ".join(PATTERNS.get(p, p.replace("_", " ")) for p in pats) or "no unusual pattern"


# ---------------------------------------------------------------- shared chrome
for k, v in {"page": "Queue", "dma": None, "actor": ""}.items():
    st.session_state.setdefault(k, v)

with st.sidebar:
    st.markdown("### Leak priority console")
    st.text_input("Your name (recorded in the audit)", key="actor", placeholder="e.g. coordinator: Meherab")
    st.caption("The system suggests; people decide. Nothing is dispatched automatically.")

st.radio("Page", PAGES, key="page", horizontal=True, label_visibility="collapsed")

try:
    queue = api_get("/api/queue")
except (requests.RequestException, ApiError) as e:
    st.error(f"Cannot reach the API at {API}. Start the stack with `docker compose up` (or `make dev`), then reload "
             f"this page. Details: {e}")
    st.stop()

items = queue["items"]
by_id = {i["dma_id"]: i for i in items}

st.markdown("## Where should tonight's crew go first?")
st.markdown(f"<div class='clock'>Replay clock <b>{esc(when(queue['as_of']))}</b> &nbsp; Policy {esc(queue['policy_version'])}"
            f"</div>", unsafe_allow_html=True)
if queue.get("read_only"):
    st.markdown("<div class='banner crimson'><b>Database unreachable.</b> Showing the last saved snapshot. Case actions, "
                "uploads and replays are paused until it is back; the queue recovers by itself.</div>", unsafe_allow_html=True)
if queue.get("fallback"):
    st.markdown("<div class='banner crimson'><b>Fallback ranking in use.</b> The fusion service is off, so the queue uses "
                "simple rules only (work-order priority, SLA, critical sites, loss ratio). Every item needs human review."
                "</div>", unsafe_allow_html=True)
if queue["global_ingest_status"] != "ok":
    st.markdown(f"<div class='banner amber'><b>Ingest {esc(queue['global_ingest_status'])}.</b> Some pressure feeds are "
                "stale or offline. Affected areas keep their last readings, show lower confidence and need review.</div>",
                unsafe_allow_html=True)
show_flash()


# ---------------------------------------------------------------- pages
def page_queue() -> None:
    review = sum(i["review_required"] for i in items)
    stale = sum(1 for i in items if "R3_stale_feed" in i["rules_fired"])
    try:
        open_cases = sum(1 for c in api_get("/api/cases") if c["status"] != "closed")
    except (ApiError, requests.RequestException):
        open_cases = "n/a"
    m = st.columns(4)
    m[0].metric("Areas needing review", review)
    m[1].metric("Areas with a stale or offline feed", stale)
    m[2].metric("Open cases", open_cases)
    m[3].metric("Top priority", f"{items[0]['priority']:.0f} / 100" if items else "n/a")

    left, right = st.columns([2.1, 1])
    with left:
        st.markdown("#### Ranked queue")
        st.caption("Bar length is priority. A solid bar means the system is confident; a hatched bar means it is not.")
        rows = []
        for it in items:
            band = it["confidence_band"]
            review_tag = "<span class='tag-review'>Needs review</span>" if it["review_required"] else ""
            f = it["factors"]
            pts = "".join(f"<span class='fp'><i style='background:{ROLE_COLORS[k]}'></i>{lab} {f.get(k, 0):.1f}</span>"
                          for k, lab in (("temporal", "Night flow"), ("hydraulic", "Pressure"), ("reports", "Reports"),
                                         ("impact_uplift", "Impact")) if k in f) if not it.get("fallback") else \
                "<span class='fp'><i style='background:#B3261E'></i>Fallback rules only</span>"
            crew_txt = (it.get("crew_plan") or "").split(" - suggested")[0].split(":")[0]
            crew = f"<div class='qmeta'>Crew suggestion: {esc(crew_txt)}</div>" if crew_txt else ""
            rows.append(
                f"<div class='qrow'><div class='qrank'>{it['rank']}</div><div>"
                f"<div class='qname'>{esc(it['dma_id'])} <span>{esc(it['dma_name'])}</span></div>"
                f"<div class='qmeta'><span class='chip {band}'>confidence {band} {it['confidence']:.2f}</span>{review_tag} "
                f"{esc(human_patterns(it['patterns']))}</div>"
                f"<div class='qstep'><b>Next:</b> {esc(it['next_step'])}</div>{crew}</div>"
                f"<div><div class='bar'><div class='fill {band}' style='width:{max(it['priority'], 1.5):.1f}%'></div></div>"
                f"<div class='prio'>priority {it['priority']:.1f}</div><div class='fpoints'>{pts}</div></div></div>")
        st.markdown("".join(rows), unsafe_allow_html=True)
        c1, c2 = st.columns([3, 1])
        target = c1.selectbox("Open the case for", [i["dma_id"] for i in items],
                              format_func=lambda d: f"#{by_id[d]['rank']} {d} {by_id[d]['dma_name']}", key="open_target")
        c2.button("Open case", key="open_case", use_container_width=True,
                  on_click=lambda: st.session_state.update(page="Case", dma=st.session_state["open_target"]))
    with right:
        st.markdown("#### Tonight's crews")
        slots = [l for l in queue.get("crew_plan", []) if "->" in l]
        others = [l for l in queue.get("crew_plan", []) if "->" not in l]
        if slots:
            for l in slots:
                head, tail = l.split("->", 1)
                dma, _, what = tail.strip().partition(":")
                st.markdown(f"<div class='slot'><b>{esc(head.strip())}</b><br>{esc(dma)}<br>"
                            f"<span class='small'>{esc(what.strip())}</span></div>", unsafe_allow_html=True)
        else:
            st.markdown("<div class='slot empty'>No crew slot suggested right now.</div>", unsafe_allow_html=True)
        for l in others:
            st.caption(l)
        st.caption("Suggestions only. A coordinator assigns crews on the case page.")
        st.markdown("#### What drives each rank")
        shown = [i for i in items[:6] if sum(i["factors"].values()) >= 0.5]
        order = [f"#{i['rank']} {i['dma_id']}" for i in shown]
        fac = [{"dma": f"#{i['rank']} {i['dma_id']}", "factor": ROLE_NAMES.get(k, k), "key": k, "points": v}
               for i in shown for k, v in i["factors"].items() if v > 0]
        if fac:
            df = pd.DataFrame(fac)
            chart = alt.Chart(df).mark_bar().encode(
                y=alt.Y("dma:N", sort=order, title=None),
                x=alt.X("points:Q", title="priority points", scale=alt.Scale(domain=[0, 100])),
                color=alt.Color("factor:N", title=None, legend=alt.Legend(orient="bottom", columns=1, labelLimit=260),
                                scale=alt.Scale(domain=[ROLE_NAMES.get(k, k) for k in ROLE_COLORS if k in set(df.key)],
                                                range=[c for k, c in ROLE_COLORS.items() if k in set(df.key)])),
                tooltip=["dma", "factor", alt.Tooltip("points:Q", format=".1f")]).properties(height=alt.Step(30))
            st.altair_chart(chart, use_container_width=True)


def _case_for(dma: str):
    cases = [c for c in api_get("/api/cases") if c["dma_id"] == dma]
    open_ = [c for c in cases if c["status"] != "closed"]
    return (open_ or cases or [None])[0]


def _case_panel(dma: str, read_only: bool) -> None:
    st.markdown("#### Case")
    try:
        case = _case_for(dma)
    except ApiError as e:
        st.warning(f"Cases unavailable: {e.detail}")
        return
    if case is None:
        st.info("No case for this area yet. The system opens one when priority reaches 40 or when review is needed.")
        return
    st.markdown(f"**{esc(case['case_id'])}** is **{esc(case['status'].replace('_', ' '))}**. "
                f"Owner: **{esc(case['owner'] or 'nobody yet')}**. Crew: **{esc(case['crew_id'] or 'none')}**. "
                f"Work orders: {esc(', '.join(case['wo_ids']) or 'none')}.")
    actions = NEXT.get(case["status"], [])
    if read_only:
        st.warning("Actions are paused while the database is unreachable.")
    elif actions:
        action = st.selectbox("Action", actions, format_func=lambda a: ACTION_LABEL[a], key="action")
        if action == "assign":
            c1, c2 = st.columns(2)
            c1.text_input("Owner (role or person)", key="owner", placeholder="crew_lead_night")
            crews = ["(none)", "CREW-N1", "CREW-N2", "CREW-D1", "CREW-D2", "CREW-D3"]
            c2.selectbox("Crew", crews, key="crew")
        st.text_input("Note for the audit (optional)", key="note")
        if st.button(ACTION_LABEL[action], key="do_action", type="primary"):
            actor = (st.session_state.get("actor") or "").strip()
            if not actor:
                st.warning("Enter your name in the sidebar first (open it with the » arrow at the top left); every "
                           "action is recorded in the audit.")
            else:
                body = {"action": action, "actor": actor, "note": st.session_state.get("note", ""),
                        "expected_status": case["status"]}
                if action == "assign":
                    body["owner"] = (st.session_state.get("owner") or "").strip() or None
                    crew = st.session_state.get("crew")
                    body["crew_id"] = None if crew in (None, "(none)") else crew
                try:
                    out = api_post(f"/api/cases/{case['case_id']}/actions", body)
                    flash(f"Case {out['case_id']} {DONE_LABEL[action]} by {actor}.")
                    st.rerun()
                except ApiError as e:
                    st.error(f"Not done: {e.detail}")
    else:
        st.caption("This case is closed. A new case opens if the area needs attention again.")
    if case["audit"]:
        audit = pd.DataFrame(case["audit"])[["ts", "actor", "action", "from_status", "to_status", "note"]]
        audit["ts"] = audit.ts.map(when)
        st.dataframe(audit, hide_index=True, use_container_width=True)
    st.markdown(f"[Download the full audit (CSV)]({PUBLIC_API}/api/audit/export?format=csv)")


def page_case() -> None:
    ids = [i["dma_id"] for i in items]
    if st.session_state.get("dma") not in ids:
        st.session_state["dma"] = ids[0]
    dma = st.selectbox("Area", ids, key="dma", format_func=lambda d: f"#{by_id[d]['rank']} {d} {by_id[d]['dma_name']}")
    try:
        d = api_get(f"/api/dma/{dma}")
    except ApiError as e:
        st.error(f"Could not load {dma}: {e.detail}")
        return
    it = d["item"]
    band = it["confidence_band"]
    tag = " <span class='tag-review'>Needs review</span>" if it["review_required"] else ""
    st.markdown(f"### #{it['rank']} {esc(it['dma_id'])} {esc(it['dma_name'])}", unsafe_allow_html=True)
    st.markdown(f"<span class='chip {band}'>confidence {band} {it['confidence']:.2f}</span>{tag} "
                f"priority {it['priority']:.1f} of 100. {esc(human_patterns(it['patterns']).capitalize())}.",
                unsafe_allow_html=True)
    if it.get("frozen_since") or it["caveats"]:
        lines = [esc(c) for c in it["caveats"]]
        if it.get("frozen_since"):
            lines.insert(0, f"Hydraulic view frozen at {esc(when(it['frozen_since']))}.")
        st.markdown("<div class='box amber'><b>What we don't know</b><br>" + "<br>".join(lines) + "</div>",
                    unsafe_allow_html=True)

    left, right = st.columns([1.35, 1])
    with left:
        st.markdown("#### Evidence card")
        st.markdown(f"<div class='card'>{esc(d.get('card_en') or 'Card unavailable')}</div>", unsafe_allow_html=True)
        st.markdown("#### Bangla alert")
        st.markdown(f"<div class='bangla'>{esc(d.get('alert_bn') or 'Alert unavailable')}</div>", unsafe_allow_html=True)
        if st.button("Write a plain-language summary (AI)", key="llm"):
            try:
                s = api_get(f"/api/dma/{dma}", llm=1)
                if s.get("llm_source") == "llm":
                    st.markdown(f"<div class='box'>{esc(s['llm_text'])}</div>", unsafe_allow_html=True)
                    st.caption("AI wording from the evidence fields above; every number was checked against them.")
                else:
                    st.info("AI wording is unavailable (no key, switched off, or it failed the number check), so the "
                            "template card above stands.")
            except ApiError as e:
                st.error(f"Summary failed: {e.detail}")
    with right:
        _case_panel(dma, bool(d.get("read_only")))

    c = st.columns(3)
    with c[0]:
        st.markdown("#### Where signals disagree")
        for x in it["conflicts"] or ["The roles broadly agree."]:
            st.markdown(f"<div class='box'>{esc(x)}</div>", unsafe_allow_html=True)
    with c[1]:
        st.markdown("#### Alternatives considered")
        for x in it["alternatives"] or ["None needed for this area."]:
            st.markdown(f"<div class='box'>{esc(x)}</div>", unsafe_allow_html=True)
    with c[2]:
        st.markdown("#### For people to decide")
        for x in it["human_decides"] or ["Whether to act on this area at all."]:
            st.markdown(f"<div class='box'>{esc(x)}</div>", unsafe_allow_html=True)
        if it["rules_fired"]:
            st.caption("Fusion rules applied: " + ", ".join(it["rules_fired"]))

    st.markdown("#### The four roles")
    cols = st.columns(4)
    for col, role in zip(cols, ["temporal", "hydraulic", "reports", "impact"]):
        r = it["roles"].get(role)
        with col:
            if r is None:
                st.markdown(f"<div class='role down'><h4>{ROLE_NAMES[role]}</h4>Unavailable: ranked without it.</div>",
                            unsafe_allow_html=True)
                continue
            notes = "<br>".join(esc(n) for n in r["notes"][:2])
            st.markdown(f"<div class='role {r['status']}'><h4>{ROLE_NAMES[role]}</h4><span class='score'>{r['score']:.2f}"
                        f"</span> score, confidence {r['confidence']:.2f}<br><span class='small'>"
                        f"{esc(human_patterns(r['patterns']))}<br>{notes}</span></div>", unsafe_allow_html=True)

    if d.get("metrics"):
        st.markdown("#### Night flow and apparent loss")
        m = pd.DataFrame(d["metrics"])
        m["ts"] = pd.to_datetime(m.ts, utc=True)
        m = m[m.ts <= pd.Timestamp(queue["as_of"])]
        m = m[m.ts == m.ts.dt.normalize()]
        m["apparent loss (kL/day)"] = m.inflow_kl - m.metered_consumption_kl
        m["night flow (kL/h)"] = m.night_flow_kl_h
        m["data"] = m.source.map(lambda s: "generated history" if s == "generated" else
                                 "original pack" if s == "original" else f"replayed ({s})")
        long = m.melt(id_vars=["ts", "data"], value_vars=["night flow (kL/h)", "apparent loss (kL/day)"])
        chart = alt.Chart(long).mark_line(color="#9CB3C6").encode(x=alt.X("ts:T", title=None), y=alt.Y("value:Q", title=None)) + \
            alt.Chart(long).mark_circle(size=55).encode(
                x="ts:T", y="value:Q",
                color=alt.Color("data:N", title=None, scale=alt.Scale(
                    domain=["generated history", "original pack"] + sorted({x for x in long.data if x.startswith("replayed")}),
                    range=["#A7B8C6", "#1B6CA8", "#C98A0B", "#B3261E", "#2A7F75", "#6B4700", "#13293D"])),
                tooltip=[alt.Tooltip("ts:T", title="day"), "variable", alt.Tooltip("value:Q", format=".1f"), "data"])
        st.altair_chart(chart.properties(height=200).facet(row=alt.Row("variable:N", title=None))
                        .resolve_scale(y="independent"), use_container_width=True)

    if d.get("metrics"):
        raw = pd.DataFrame(d["metrics"])
        raw["t"] = pd.to_datetime(raw.ts, utc=True)
        raw = raw[raw.t <= pd.Timestamp(queue["as_of"])].sort_values("t", ascending=False).head(4)
        flags = raw["flags"].map(lambda f: ", ".join(json.loads(f)) if isinstance(f, str) and f.startswith("[") else str(f))
        latest = pd.DataFrame({
            "observed": raw.obs_ts.fillna(raw.ts).map(when), "night flow (kL/h)": raw.night_flow_kl_h,
            "inflow (kL/day)": raw.inflow_kl, "metered (kL/day)": raw.metered_consumption_kl,
            "apparent loss (kL/day)": (raw.inflow_kl - raw.metered_consumption_kl).round(1), "flags": flags,
            "flags set at": raw.flags_applied_at.map(lambda x: when(x) if isinstance(x, str) and x else ""),
            "source": raw.source})
        stale = any(("stale" in f or "estimated" in f) for f in flags)
        with st.expander("Latest measurements (exactly what the system is using)", expanded=stale or bool(it.get("frozen_since"))):
            st.dataframe(latest, hide_index=True, use_container_width=True)
            if stale:
                st.caption("These are the last known readings with their original observation time; the flags say they "
                           "are stale or estimated, so confidence is capped.")

    if d.get("reports"):
        st.markdown("#### Citizen reports mapped to this area")
        r = pd.DataFrame(d["reports"])
        r["when"] = r.ts.map(when)
        r["language"] = r.apply(lambda x: x.language if x.language == x.language_detected else
                                f"{x.language} -> {x.language_detected}", axis=1)
        st.dataframe(r[["when", "channel", "text", "language", "issue", "resolve_method", "cluster_id"]]
                     .rename(columns={"resolve_method": "mapped by", "cluster_id": "same complaint as"}),
                     hide_index=True, use_container_width=True)
    with st.expander("Work orders, pressure events and sensors"):
        for key, title in (("work_orders", "Work orders"), ("pressure_events", "Pressure events"), ("sensors", "Sensors")):
            if d.get(key):
                st.markdown(f"**{title}**")
                st.dataframe(pd.DataFrame(d[key]), hide_index=True, use_container_width=True)


def page_map() -> None:
    try:
        mp = api_get("/api/map")
    except ApiError as e:
        st.error(f"Map unavailable: {e.detail}")
        return
    if not mp["dmas"]:
        st.warning("Map data needs the database; it is unreachable right now.")
        return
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
    st.pydeck_chart(pdk.Deck(layers=layers, map_provider="carto", map_style="light", tooltip={"text": "{label}"},
                             initial_view_state=pdk.ViewState(latitude=23.78, longitude=90.39, zoom=11.2)),
                    use_container_width=True)
    st.caption("Circles are DMA centres, sized by priority and coloured by confidence (blue high, amber medium, red low). "
               "Outlined areas are the two DMAs with official boundaries. Teal dots are schools, clinics and hospitals; "
               "small amber dots are geolocated citizen reports.")


def _replay(ids: list[str], reset_first: bool = False) -> None:
    try:
        if reset_first:
            api_post("/api/reset")
        out = None
        for s in ids:
            out = api_post(f"/api/scenarios/{s}/replay")
        flash(f"Replayed {' then '.join(ids)}. The clock is now {when(out['as_of'])}.")
    except ApiError as e:
        flash(f"Replay failed: {e.detail}", "error")


def page_scenarios() -> None:
    ro = bool(queue.get("read_only"))
    st.markdown("#### Replay a scenario")
    st.caption("Each replay ingests the organisers' files and moves the clock forward. Start from a reset so numbers match "
               "the demo script.")
    try:
        scenarios = api_get("/api/scenarios")
    except ApiError as e:
        st.error(f"Scenarios unavailable: {e.detail}")
        return
    for s in scenarios:
        c1, c2 = st.columns([4, 1])
        live = " (live demo)" if s["id"] in ("B", "C") else ""
        c1.markdown(f"**{s['id']}{live}.** {esc(s['description'])}  \n<span class='small'>{esc(', '.join(s['files']))}"
                    f"</span>", unsafe_allow_html=True)
        c2.button(f"Replay {s['id']}", key=f"replay_{s['id']}", use_container_width=True, on_click=_replay, args=([s["id"]],),
                  disabled=ro)
    c1, c2 = st.columns(2)
    c1.button("Reset to the baseline", key="reset", use_container_width=True, disabled=ro,
              on_click=lambda: (api_post("/api/reset"), flash("Back to the baseline (1 Dec 2025, 16:30 UTC).")))
    c2.button("Reset, then replay B and C together", key="replay_BC", use_container_width=True, on_click=_replay,
              args=(["B", "C"], True), disabled=ro)
    if ro:
        st.caption("Replays, resets and uploads are paused while the database is unreachable.")

    st.markdown("#### Upload a file")
    c1, c2 = st.columns([1, 2])
    entity = c1.selectbox("Data type", ["dma_metrics", "citizen_reports", "work_orders", "pressure_events", "dma_master",
                                        "critical_sites", "crews", "landmark_gazetteer"], key="entity")
    up = c2.file_uploader("CSV or JSON file", type=["csv", "json"], key="upload")
    if st.button("Ingest file", key="ingest", disabled=ro) and up is not None:
        try:
            rep = api_post(f"/api/ingest/{entity}", files={"file": (up.name, up.getvalue())})
            (st.success if not rep["rejected"] else st.warning)(
                f"{rep['accepted']} rows accepted, {rep['rejected']} rejected and logged.")
            if rep["rejections"]:
                st.dataframe(pd.DataFrame(rep["rejections"]), hide_index=True, use_container_width=True)
        except ApiError as e:
            st.error(f"File not ingested: {e.detail}")
    st.markdown("#### Rejected rows")
    try:
        rej = api_get("/api/ingest/rejections")
        if rej:
            st.dataframe(pd.DataFrame(rej)[["ts", "entity", "source_file", "row_number", "reason", "field"]].head(50),
                         hide_index=True, use_container_width=True)
        else:
            st.caption("No rejected rows yet. Try uploading samples/invalid_ingest.csv as dma_metrics.")
    except ApiError as e:
        st.caption(f"Rejection log unavailable: {e.detail}")


def _toggle(target: str) -> None:
    try:
        api_post("/api/admin/faults", {"target": target, "down": bool(st.session_state[f"fault_{target}"])})
    except ApiError as e:
        flash(f"Switch failed: {e.detail}", "error")


def page_health() -> None:
    h = api_get("/health")
    ok = h["status"] == "ok"
    st.markdown(f"<div class='banner {'info' if ok else 'amber'}'><b>System {esc(h['status'])}.</b> Policy "
                f"{esc(h['policy_version'])}, roles {esc(h['model_version'])}. Last fusion at clock "
                f"{esc(when(h.get('snapshot_at')))}.</div>", unsafe_allow_html=True)
    comp = h["components"]
    rows = [("Database", comp["db"]), ("Ingest", comp["ingest"]), ("Fusion", comp["fusion"]), ("AI wording", comp["llm"])]
    rows += [(ROLE_NAMES[k], v) for k, v in comp["roles"].items()]
    st.dataframe(pd.DataFrame(rows, columns=["Component", "Status"]), hide_index=True, use_container_width=True)

    st.markdown("#### Resilience switches")
    st.caption("Switch a part off to show how the platform degrades. For a real database outage, run "
               "`docker compose stop db` and later `docker compose start db`.")
    active = set(api_get("/api/admin/faults")["active"])
    labels = {"temporal": "Night-flow role", "hydraulic": "Pressure role", "reports": "Citizen-reports role",
              "impact": "Impact role", "fusion": "Fusion service (fallback ranker)", "llm": "AI wording",
              "db": "Database (simulated outage)"}
    cols = st.columns(4)
    for n, (t, label) in enumerate(labels.items()):
        st.session_state[f"fault_{t}"] = t in active
        cols[n % 4].toggle(f"{label} off", key=f"fault_{t}", on_change=_toggle, args=(t,))

    st.markdown("#### Evidence for judges")
    st.markdown(f"- [Health JSON]({PUBLIC_API}/health) and [Prometheus metrics]({PUBLIC_API}/metrics)\n"
                f"- [Prometheus dashboard]({PROMETHEUS}/graph?g0.expr=sum%20by%20(path)%20(rate(nrw_http_requests_total%5B1m%5D)))\n"
                f"- [API reference]({PUBLIC_API}/docs) and [case audit export]({PUBLIC_API}/api/audit/export?format=csv)\n"
                "- Load-test results: `docs/LOADTEST.md`; validation: `docs/VALIDATION.md`")


{"Queue": page_queue, "Case": page_case, "Map": page_map, "Scenarios": page_scenarios,
 "Health": page_health}[st.session_state["page"]]()
