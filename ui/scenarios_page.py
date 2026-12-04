"""Replay exercises, multipart data uploads and rejection evidence."""

import streamlit as st

from ui.console import ApiError, clock


SCENARIOS = {
    "A": ("Billing spike", "Consumption spikes while inflow stays flat."),
    "B": ("Report flood", "Duplicate complaints increase while the hydraulic signals stay flat."),
    "C": ("Stale pressure", "Stale and offline sensors limit confidence."),
    "D": ("Combined stress", "Heat-related demand and suspected loss appear together."),
    "E": ("Case closure", "A work order closes and measurements return to baseline."),
}
ENTITIES = ["dma_metrics", "citizen_reports", "work_orders", "pressure_events", "dma_master", "critical_sites",
            "crews", "landmark_gazetteer"]


def _apply(api, path, label, **kwargs):
    try:
        with st.spinner(f"{label} in progress…"):
            outcome = api.post(path, **kwargs)
    except ApiError as error:
        st.error(str(error))
        return
    st.session_state.ingest_notice = (label, outcome)
    st.rerun()


def show(api, queue):
    read_only = queue.get("read_only", False)
    notice = st.session_state.pop("ingest_notice", None)
    if notice:
        label, outcome = notice
        if "as_of" in outcome:
            st.success(f"{label} complete. Replay clock {clock(outcome['as_of'])}.")
        else:
            st.info(f"{label} complete. Accepted {outcome['accepted']} · Rejected {outcome['rejected']}.")

    st.subheader("Scenario replay")
    for column, (scenario, (title, description)) in zip(st.columns(len(SCENARIOS)), SCENARIOS.items()):
        with column, st.container(border=True):
            st.markdown(f"**{title}**")
            st.caption(description)
            if st.button(f"Replay {scenario}", disabled=read_only, width="stretch", type="primary"):
                _apply(api, f"/api/scenarios/{scenario}/replay", f"Replay {scenario}")

    if st.button("Reset to baseline", disabled=read_only):
        _apply(api, "/api/reset", "Reset to baseline")

    st.subheader("Upload data")
    with st.form("ingest", clear_on_submit=False):
        entity = st.selectbox("Entity", ENTITIES, format_func=lambda value: value.replace("_", " ").title(),
                              disabled=read_only)
        file = st.file_uploader("CSV or JSON", type=["csv", "json"], disabled=read_only)
        upload = st.form_submit_button("Upload", disabled=read_only)
    if upload:
        if file is None:
            st.error("Choose a CSV or JSON file to upload.")
        else:
            _apply(api, f"/api/ingest/{entity}", "Upload", files={"file": (file.name, file.getvalue(), file.type)})

    st.subheader("Rejection log")
    if read_only:
        st.caption("The rejection log is unavailable during read-only mode.")
        return
    try:
        rejections = api.get("/api/ingest/rejections")
    except ApiError as error:
        st.error(str(error))
        return
    if rejections:
        rows = [{**entry, "ts": clock(entry["ts"])} if entry.get("ts") else entry for entry in rejections]
        st.dataframe(rows, hide_index=True, width="stretch")
    else:
        st.caption("No rows have been rejected.")
