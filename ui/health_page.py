"""API component health and controls for the resilience demonstration."""

import os
from urllib.parse import urlsplit

import streamlit as st

from ui.console import ApiError, clock


FAULTS = {"reports": "Citizen reports", "fusion": "Fusion", "llm": "LLM wording", "db": "Database"}
LOAD_REPORT = "https://github.com/arifshekhk8/neurahack-final/blob/3424a7c/docs/LOADTEST.md"


def _components(health):
    st.subheader("Components")
    for column, (label, value) in zip(st.columns(3), [
        ("Platform", health["status"]), ("Policy", health["policy_version"]), ("Model", health["model_version"]),
    ]):
        column.metric(label, value)
    components = health["components"]
    rows = [{"Component": component.replace("_", " ").title(), "Status": status}
            for component, status in components.items() if component != "roles"]
    rows.extend({"Component": f"Role · {role.title()}", "Status": status}
                for role, status in components["roles"].items())
    st.dataframe(rows, hide_index=True, width="stretch")


def _fault_switch(api, target, title, active):
    down = target in active
    action = "Restore" if down else "Simulate outage"
    st.markdown(f"**{title}**")
    st.caption("Outage simulated" if down else "No simulated outage")
    if st.button(f"{action}: {title}", key=f"fault_{target}", width="stretch"):
        try:
            api.post("/api/admin/faults", json={"target": target, "down": not down})
        except ApiError as error:
            st.error(str(error))
            return
        st.rerun()


def show(api, queue):
    try:
        health = api.get("/health")
        _components(health)
        if not queue:
            st.info(f"**Replay clock**  {clock(health.get('as_of'))}")
        elif "reports" in health.get("faults", []):
            gap = next((caveat for item in queue["items"] for caveat in item["caveats"] if "reports role" in caveat), None)
            if gap:
                st.warning(gap)

        st.subheader("Fault switches")
        active = api.get("/api/admin/faults")["active"]
        for column, (target, title) in zip(st.columns(len(FAULTS)), FAULTS.items()):
            with column, st.container(border=True):
                _fault_switch(api, target, title, active)
    except ApiError as error:
        st.error(str(error))

    st.subheader("Monitoring")
    default_api = "http://localhost:8000" if urlsplit(api.url).hostname == "api" else api.url
    public_api = os.getenv("API_PUBLIC_URL", default_api).rstrip("/")
    metrics, prometheus = st.columns(2)
    metrics.link_button("API metrics", f"{public_api}/metrics")
    prometheus.link_button("Prometheus", os.getenv("PROMETHEUS_URL", "http://localhost:9090"))

    st.subheader("Load-test summary")
    st.caption("Locust · Docker Compose · 4 Dec 2026, 11:19–11:22 Bangladesh time · two intelligence roles enabled")
    st.dataframe([
        {"Concurrent users": 10, "p50 (ms)": 3, "p95 (ms)": 24, "p99 (ms)": 54, "Requests/sec": 10.2, "Errors": "0%"},
        {"Concurrent users": 25, "p50 (ms)": 3, "p95 (ms)": 29, "p99 (ms)": 83, "Requests/sec": 25.5, "Errors": "0%"},
        {"Concurrent users": 50, "p50 (ms)": 5, "p95 (ms)": 78, "p99 (ms)": 170, "Requests/sec": 50.5, "Errors": "0%"},
    ], hide_index=True, width="stretch")
    st.link_button("Load-test report and raw results", LOAD_REPORT)
