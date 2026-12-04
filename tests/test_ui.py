"""Smoke and flow tests for the operator console in ui/ (talks to a real API server started in a thread)."""
import socket
import threading
import time

import pytest
import requests
import uvicorn
from streamlit.testing.v1 import AppTest

from nrw import faults
from nrw.api import create_app

APP = str(__import__("pathlib").Path(__file__).resolve().parents[1] / "ui" / "app.py")


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def api_url(settings):
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if requests.get(url + "/health", timeout=1).ok:
                break
        except requests.RequestException:
            time.sleep(0.1)
    yield url
    server.should_exit = True
    t.join(timeout=5)
    for f in faults.TARGETS:
        faults.set_fault(f, False)


def run_app(monkeypatch, url, page=None):
    monkeypatch.setenv("API_URL", url)
    at = AppTest.from_file(APP, default_timeout=60)
    if page:
        at.session_state["page"] = page
    return at.run()


def text_of(at) -> str:
    return " ".join(m.value for m in at.markdown) + " ".join(str(c.value) for c in at.caption)


def test_api_down_shows_a_clear_error(monkeypatch):
    at = run_app(monkeypatch, "http://127.0.0.1:9")
    assert not at.exception
    assert any("Cannot reach the API" in e.value for e in at.error)


def test_queue_page_shows_ranked_items_and_crew_slots(monkeypatch, api_url):
    at = run_app(monkeypatch, api_url)
    assert not at.exception
    txt = text_of(at)
    assert "DMA-GUL-014" in txt and "DMA-MDP-007" in txt
    assert "CREW-N1" in txt


@pytest.mark.parametrize("page", ["Case", "Map", "Scenarios", "Health"])
def test_every_page_renders(monkeypatch, api_url, page):
    at = run_app(monkeypatch, api_url, page)
    assert not at.exception, at.exception


def test_replay_b_from_the_console(monkeypatch, api_url):
    at = run_app(monkeypatch, api_url, "Scenarios")
    at.button(key="replay_B").click().run()
    assert not at.exception
    assert requests.get(api_url + "/api/state").json()["as_of"] == "2025-12-01T18:00:00Z"


def test_assign_case_from_the_console(monkeypatch, api_url):
    at = run_app(monkeypatch, api_url, "Case")
    at.session_state["dma"] = "DMA-GUL-014"
    at.run()
    at.text_input(key="actor").input("coordinator-1")
    at.text_input(key="owner").input("crew_lead_night")
    at.button(key="do_action").click().run()
    assert not at.exception
    case = next(c for c in requests.get(api_url + "/api/cases").json() if c["dma_id"] == "DMA-GUL-014")
    assert case["status"] == "assigned" and case["owner"] == "crew_lead_night"
    assert case["audit"][0]["actor"] == "coordinator-1"


def test_role_dashboards_review_receive_crew_work_and_record_analysis(monkeypatch, api_url):
    requests.post(api_url + "/api/scenarios/B/replay").raise_for_status()
    at = run_app(monkeypatch, api_url)

    at.radio(key="dashboard_role").set_value("Control Room").run()
    assert any("DMA-DHN-003" in option for option in at.selectbox(key="review_task").options)
    for state in ("accepted", "in_progress", "resolved"):
        next(widget for widget in at.text_input if widget.label == "Your name or role").input("control-room-1")
        next(button for button in at.button if button.label == "Save review update").click().run()
        assert not at.exception and not at.error
        review, = requests.get(api_url + "/api/manual-reviews").json()
        assert review["status"] == state
    cid = review["case_id"]
    assert at.radio(key="review_inbox").value == "Completed"
    next(widget for widget in at.text_input if widget.label == "Assigning operator").input("control-room-1")
    next(widget for widget in at.text_input if widget.label == "Who owns it").input("crew_lead_night")
    next(button for button in at.button if button.label == "Assign to crew").click().run()
    assert not at.exception and not at.error

    at.radio(key="dashboard_role").set_value("Crew").run()
    assert at.selectbox(key="crew_dashboard_team").value == "CREW-N1"
    assert at.selectbox(key="crew_dashboard_case").value == cid
    next(widget for widget in at.text_input if widget.label == "Your name or role").input("crew_lead_night")
    next(button for button in at.button if button.label == "Save crew update").click().run()
    assert not at.exception and not at.error
    assert requests.get(api_url + f"/api/cases/{cid}").json()["status"] == "acknowledged"

    at.radio(key="dashboard_role").set_value("NRW Analyst").run()
    at.selectbox(key="analyst_case").set_value(cid).run()
    next(widget for widget in at.text_input if widget.label == "Your name or role").input("analyst-1")
    next(widget for widget in at.selectbox if widget.label == "Finding").set_value("duplicate_reports")
    next(widget for widget in at.text_area if widget.label == "Evidence notes").input("Compared complaint groups with the live feed")
    next(button for button in at.button if button.label == "Save analyst finding").click().run()
    assert not at.exception and not at.error
    case = requests.get(api_url + f"/api/cases/{cid}").json()
    assert case["status"] == "acknowledged" and case["audit"][-1]["action"] == "analyst_finding"


def test_fault_switch_from_health_page(monkeypatch, api_url):
    at = run_app(monkeypatch, api_url, "Health")
    at.toggle(key="fault_reports").set_value(True).run()
    assert not at.exception
    assert "reports" in requests.get(api_url + "/api/admin/faults").json()["active"]


def test_case_shows_latest_measurements_with_flags(monkeypatch, api_url):
    """show the readings the system holds, when they were observed, and their flags (Scenario C)."""
    requests.post(api_url + "/api/scenarios/C/replay")
    at = run_app(monkeypatch, api_url, "Case")
    at.session_state["dma"] = "DMA-GUL-014"
    at.run()
    assert not at.exception
    assert any("Latest measurements" in e.label for e in at.expander)
    latest = next(d.value for d in at.dataframe if "observed" in d.value.columns)
    first = latest.iloc[0]
    assert "stale" in first["flags"] and "00:00 UTC" in first["observed"] and first["night flow (kL/h)"] == 21.5


def test_queue_rows_show_points_per_role(monkeypatch, api_url):
    """every queue row shows how many priority points each role contributed."""
    top = requests.get(api_url + "/api/queue").json()["items"][0]
    at = run_app(monkeypatch, api_url)
    txt = text_of(at)
    assert f"Night flow {top['factors']['temporal']:.1f}" in txt and f"Pressure {top['factors']['hydraulic']:.1f}" in txt
    assert f"Reports {top['factors']['reports']:.1f}" in txt and f"Impact {top['factors']['impact_uplift']:.1f}" in txt


def test_writes_disabled_while_database_is_down(monkeypatch, api_url):
    """replay, reset and upload are disabled in read-only mode instead of failing on click."""
    requests.post(api_url + "/api/admin/faults", json={"target": "db", "down": True})
    at = run_app(monkeypatch, api_url, "Scenarios")
    assert not at.exception
    for key in ("replay_B", "reset", "replay_BC", "ingest"):
        assert at.button(key=key).disabled, key
    assert any("Database unreachable" in m.value for m in at.markdown)


def test_analyst_documents_a_false_positive(monkeypatch, api_url):
    """Brief §4: the NRW analyst documents false positives. Resolving with an outcome is recorded in the audit."""
    cid = next(c for c in requests.get(api_url + "/api/cases").json() if c["dma_id"] == "DMA-GUL-014")["case_id"]
    for body in ({"action": "assign", "actor": "coordinator-1", "owner": "nrw_analyst"},
                 {"action": "acknowledge", "actor": "nrw_analyst"}, {"action": "start", "actor": "nrw_analyst"}):
        requests.post(f"{api_url}/api/cases/{cid}/actions", json=body).raise_for_status()
    at = run_app(monkeypatch, api_url, "Case")
    at.session_state["dma"] = "DMA-GUL-014"
    at.run()
    at.text_input(key="actor").input("nrw_analyst")
    at.selectbox(key="outcome").select("False positive: billing mistake")
    at.button(key="do_action").click().run()
    assert not at.exception
    case = requests.get(f"{api_url}/api/cases/{cid}").json()
    assert case["status"] == "resolved"
    assert case["audit"][-1]["note"].startswith("Outcome: False positive: billing mistake")


def test_front_page_marks_handled_and_confirmed_areas(monkeypatch, api_url):
    cs = {c["dma_id"]: c["case_id"] for c in requests.get(api_url + "/api/cases").json()}
    requests.post(f"{api_url}/api/cases/{cs['DMA-MDP-007']}/actions",
                  json={"action": "assign", "actor": "coordinator-1", "owner": "crew_lead_night", "crew_id": "CREW-N1"})
    for body in ({"action": "assign", "actor": "coordinator-1", "owner": "crew_lead_night"},
                 {"action": "acknowledge", "actor": "x"}, {"action": "start", "actor": "x"}, {"action": "resolve", "actor": "x"},
                 {"action": "close", "actor": "coordinator-1", "note": "Outcome: Leak found and repaired."}):
        requests.post(f"{api_url}/api/cases/{cs['DMA-GUL-014']}/actions", json=body).raise_for_status()
    requests.post(f"{api_url}/api/cases/{cs['DMA-GUL-014']}/analyst-findings", json={
        "actor": "analyst-1", "finding": "data_quality", "note": "Verify a separate historical observation",
    }).raise_for_status()
    txt = text_of(run_app(monkeypatch, api_url))
    assert "Handled" in txt and "Leak found and repaired" in txt
    assert "Confirmed by a coordinator" in txt
    case_at = run_app(monkeypatch, api_url, "Case")
    assert any(b.label == "Explain this area in plain words" for b in case_at.button)
    assert any("Closed by coordinator-1" in element.value and "Leak found and repaired" in element.value
               for element in case_at.success)


def test_human_check_box_clears_once_a_person_has_reviewed(monkeypatch, api_url):
    """Bug from the demo: after the control room resolved DHN-003's review (and a crew finished the job), the front
    page still said 'Needs a human check: 1 area'. The data stays uncertain, but the human check has been done."""
    requests.post(api_url + "/api/scenarios/B/replay").raise_for_status()
    before = text_of(run_app(monkeypatch, api_url))
    assert "1 area(s)" in before and "Needs a human check</span>" in before

    review, = requests.get(api_url + "/api/manual-reviews").json()
    for action in ("accept", "start", "resolve"):
        review = requests.post(f"{api_url}/api/cases/{review['case_id']}/manual-review",
                               json={"action": action, "actor": "control-room-1", "note": "Called back reporters",
                                     "expected_revision": review["revision"]}).json()
    txt = text_of(run_app(monkeypatch, api_url))
    assert "None right now" in txt and "1 area(s)" not in txt
    assert "Needs a human check</span>" not in txt        # no row tag either
    assert "Human check done" in txt
    case_at = run_app(monkeypatch, api_url, "Case")
    case_at.session_state["dma"] = "DMA-DHN-003"
    case_txt = text_of(case_at.run())
    assert "Human check done" in case_txt and "Needs a human check</span>" not in case_txt


def test_control_room_and_crew_record_an_outcome_when_resolving(monkeypatch, api_url):
    """Like the operator's Case page, resolving in the Control Room and Crew views asks what was found."""
    requests.post(api_url + "/api/scenarios/B/replay").raise_for_status()
    review, = requests.get(api_url + "/api/manual-reviews").json()
    cid = review["case_id"]
    for action in ("accept", "start"):
        review = requests.post(f"{api_url}/api/cases/{cid}/manual-review", json={
            "action": action, "actor": "control-room-1", "expected_revision": review["revision"]}).json()

    at = run_app(monkeypatch, api_url)
    at.radio(key="dashboard_role").set_value("Control Room").run()
    next(w for w in at.text_input if w.label == "Your name or role").input("control-room-1")
    next(w for w in at.radio if w.label == "Update status").set_value("resolve")
    next(w for w in at.selectbox if w.label.startswith("Outcome")).set_value("False positive: copied or viral reports")
    next(b for b in at.button if b.label == "Save review update").click().run()
    assert not at.exception and not at.error
    review, = requests.get(api_url + "/api/manual-reviews").json()
    assert review["status"] == "resolved" and review["note"].startswith("Outcome: False positive: copied or viral reports.")

    requests.post(f"{api_url}/api/cases/{cid}/actions", json={"action": "assign", "actor": "control-room-1",
                  "owner": "crew_lead_night", "crew_id": "CREW-N1"}).raise_for_status()
    for action, frm in (("acknowledge", "assigned"), ("start", "acknowledged")):
        requests.post(f"{api_url}/api/cases/{cid}/crew-actions", json={"action": action, "actor": "crew_lead_night",
                      "crew_id": "CREW-N1", "expected_status": frm}).raise_for_status()
    at.radio(key="dashboard_role").set_value("Crew").run()
    at.selectbox(key="crew_dashboard_case").set_value(cid).run()
    next(w for w in at.text_input if w.label == "Your name or role").input("crew_lead_night")
    next(w for w in at.radio if w.label == "Update status").set_value("resolve")
    next(w for w in at.selectbox if w.label.startswith("Outcome")).set_value("No leak found")
    next(b for b in at.button if b.label == "Save crew update").click().run()
    assert not at.exception and not at.error
    case = requests.get(f"{api_url}/api/cases/{cid}").json()
    assert case["status"] == "resolved" and case["audit"][-1]["note"].startswith("Outcome: No leak found.")
    at.radio(key="dashboard_role").set_value("NRW Analyst").run()
    fp = next(m for m in at.metric if m.label == "False positives documented")
    assert fp.value == "1"          # the reviewer's 'copied or viral reports' outcome counts too
