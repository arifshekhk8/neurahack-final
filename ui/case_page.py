"""Evidence, history and named human actions for a DMA's cases."""

from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

from ui.console import ApiError, clock


ACTIONS = {
    "new": ["assign"],
    "assigned": ["acknowledge", "escalate"],
    "acknowledged": ["start", "escalate"],
    "in_progress": ["resolve", "escalate"],
    "escalated": ["assign"],
    "resolved": ["close"],
}
HISTORY_COLORS = {"Generated": "#7b8794", "Original": "#2875be", "Scenario": "#db691b", "Upload": "#8056ab"}


def _show_history(metrics, frozen):
    st.subheader("Night flow and apparent loss")
    if not metrics:
        st.caption("Measurement history is unavailable.")
        return

    history = pd.DataFrame(metrics)
    history["time"] = pd.to_datetime(history["ts"], utc=True)
    history["Replay observation"] = history["ts"].map(clock)
    history["History"] = history["source"].map(
        lambda source: "Scenario" if source.startswith("scenario") else source.title()
    )
    history["loss_kl"] = history["inflow_kl"] - history["metered_consumption_kl"]
    for column, (field, title, unit) in zip(st.columns(2), [
        ("night_flow_kl_h", "Night flow", "kL/h"), ("loss_kl", "Apparent loss", "kL/day"),
    ]):
        dots = alt.Chart(history).mark_circle(size=65, opacity=0.9).encode(
            x=alt.X("time:T", title="Observation date (UTC)", scale=alt.Scale(type="utc")),
            y=alt.Y(f"{field}:Q", title=unit, scale=alt.Scale(zero=False)),
            color=alt.Color("History:N", scale=alt.Scale(domain=list(HISTORY_COLORS), range=list(HISTORY_COLORS.values()))),
            tooltip=["Replay observation:N", "History:N", alt.Tooltip(f"{field}:Q", title=title, format=".2f")],
        ).properties(title=title, height=230)
        with column:
            st.altair_chart(dots, width="stretch")

    latest = history[history["time"] == history["time"].max()]
    with st.expander("Latest measurements", expanded=frozen):
        rows = [{"Observation": clock(row.obs_ts), "Night flow (kL/h)": row.night_flow_kl_h,
                 "Apparent loss (kL/day)": round(row.loss_kl, 2), "Source": row.source, "Flags": row.flags}
                for row in latest.itertuples(index=False)]
        st.dataframe(rows, hide_index=True, width="stretch")


def _show_evidence(api, dma_id, detail):
    item = detail["item"]
    if item["review_required"]:
        st.error("**Review required**")
    if item.get("frozen_since") or item["caveats"]:
        warnings = []
        if item.get("frozen_since"):
            warnings.append(f"Hydraulic view frozen since {clock(item['frozen_since'])}.")
        warnings.extend(item["caveats"])
        st.warning("\n\n".join(warnings))

    rank, priority, confidence = st.columns(3)
    rank.metric("Rank", f"#{item['rank']}")
    priority.metric("Priority", f"{item['priority']:.1f} / 100")
    confidence.metric("Confidence", f"{item['confidence_band'].title()} · {item['confidence']:.2f}")

    with st.container(border=True):
        st.subheader("Evidence card")
        st.text(detail["card_en"] or "The API has no English evidence card for this DMA.")
        st.subheader("Bangla alert")
        st.text(detail["alert_bn"] or "The API has no Bangla alert for this DMA.")
        if st.button("Request AI wording", key="ai_wording", disabled=bool(detail.get("read_only"))):
            ai = api.get(f"/api/dma/{quote(dma_id, safe='')}", params={"llm": 1})
            if ai.get("llm_source") == "llm" and ai.get("llm_text"):
                st.caption("AI wording from evidence fields")
                st.text(ai["llm_text"])
            else:
                st.info("AI wording is unavailable. The template evidence card is shown above.")

    for heading, key, empty in [
        ("Signals that disagree", "conflicts", "No signal conflicts reported."),
        ("Alternatives considered", "alternatives", "No alternatives reported."),
        ("Human decisions", "human_decides", "No decisions requested."),
    ]:
        st.subheader(heading)
        for value in item[key] or [empty]:
            st.text(value)

    _show_history(detail["metrics"], frozen=bool(item.get("frozen_since")))
    reports = detail.get("reports", [])
    if reports:
        with st.expander("Citizen report evidence"):
            fields = ("report_id", "ts", "channel", "language_detected", "issue", "resolve_method", "cluster_id", "duplicate_of")
            rows = [{field: clock(report.get(field)) if field == "ts" else report.get(field) for field in fields}
                    for report in reports]
            st.dataframe(rows, hide_index=True, width="stretch")


def _show_workflow(api, dma_id, actor):
    st.subheader("Case actions")
    matching = [case for case in api.get("/api/cases") if case["dma_id"] == dma_id]
    if not matching:
        st.caption("There is no case for this DMA.")
        return

    matching.sort(key=lambda case: case["status"] == "closed")
    by_id = {case["case_id"]: case for case in matching}
    case_id = st.selectbox(
        "Case record", list(by_id), format_func=lambda value: f"{value} · {by_id[value]['status'].replace('_', ' ')}",
        key=f"case_record_{dma_id}",
    )
    case = api.get(f"/api/cases/{quote(case_id, safe='')}")
    st.write(f"**Status** {case['status'].replace('_', ' ').title()}  ·  **Owner** {case.get('owner') or 'Unassigned'}"
             f"  ·  **Crew** {case.get('crew_id') or 'Unassigned'}")
    actions = ACTIONS.get(case["status"], [])
    if actions:
        if not actor:
            st.info("Enter your actor name in the sidebar to take a case action.")
        _action_form(api, case, actor, actions)

    st.subheader("Audit trail")
    st.link_button("Export audit (CSV)", f"{api.public_url}/api/audit/export?format=csv")
    if not case["audit"]:
        st.caption("No audit entries for this case.")
        return

    fields = ("ts", "wall_ts", "actor", "action", "from_status", "to_status", "note", "policy_version", "evidence_hash")
    rows = [{field: clock(entry.get(field)) if field in {"ts", "wall_ts"} else entry.get(field) for field in fields}
            for entry in case["audit"]]
    st.dataframe(rows, hide_index=True, width="stretch")


def _action_form(api, case, actor, actions):
    with st.form(f"action_{case['case_id']}_{case['status']}"):
        owner = crew = None
        if "assign" in actions:
            owner_column, crew_column = st.columns(2)
            owner = owner_column.text_input("Owner").strip()
            crew = crew_column.text_input("Crew ID (optional)").strip() or None
        note = st.text_area("Action note (optional)").strip()
        buttons = st.columns(len(actions))
        selected = None
        for column, action in zip(buttons, actions):
            with column:
                if st.form_submit_button(action.title(), disabled=not actor, width="stretch"):
                    selected = action
    if not selected:
        return
    if selected == "assign" and not owner:
        st.error("Enter an owner before assigning the case.")
        return

    try:
        result = api.post(f"/api/cases/{quote(case['case_id'], safe='')}/actions", json={
            "action": selected, "actor": actor, "note": note, "owner": owner, "crew_id": crew,
            "expected_status": case["status"],
        })
    except ApiError as error:
        st.error(str(error))
        return
    st.session_state.case_notice = f"{case['case_id']} is now {result['status'].replace('_', ' ')}."
    st.rerun()


def show(api, queue, actor):
    if not queue["items"]:
        st.info("The queue has no DMAs to investigate.")
        return
    names = {item["dma_id"]: item["dma_name"] for item in queue["items"]}
    previous = st.session_state.get("selected_dma")
    default = list(names).index(previous) if previous in names else 0
    dma_id = st.selectbox("DMA", list(names), index=default, format_func=lambda value: f"{value} · {names[value]}")
    st.session_state.selected_dma = dma_id
    if notice := st.session_state.pop("case_notice", None):
        st.success(notice)

    try:
        detail = api.get(f"/api/dma/{quote(dma_id, safe='')}")
        _show_evidence(api, dma_id, detail)
        if queue.get("read_only") or detail.get("read_only"):
            st.caption("Case actions and the audit trail are unavailable during read-only mode.")
        else:
            _show_workflow(api, dma_id, actor)
    except ApiError as error:
        st.error(str(error))
