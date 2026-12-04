import json

import pytest
from conftest import PACK, count

from nrw import cases, db


@pytest.fixture
def synced(engine, result):
    cases.sync_cases(engine, result.items)
    return engine


def gul_case(engine):
    return next(c for c in cases.list_cases(engine) if c["dma_id"] == "DMA-GUL-014")


def test_system_never_assigns(synced):
    cs = cases.list_cases(synced)
    assert {c["dma_id"] for c in cs} >= {"DMA-GUL-014", "DMA-MDP-007"}
    assert all(c["status"] == "new" and c["owner"] is None and c["crew_id"] is None for c in cs)


def test_sync_is_idempotent(synced, result):
    n = count(synced, "cases")
    cases.sync_cases(synced, result.items)
    assert count(synced, "cases") == n


def test_happy_path_audit(synced):
    cid = gul_case(synced)["case_id"]
    cases.apply_action(synced, cid, "assign", "coordinator: Meherab", owner="crew_lead_night", crew_id="CREW-N1")
    for action in ("acknowledge", "start", "resolve", "close"):
        cases.apply_action(synced, cid, action, "crew_lead_night", note=f"{action} done")
    c = gul_case(synced)
    assert c["status"] == "closed" and c["owner"] == "crew_lead_night" and c["crew_id"] == "CREW-N1"
    steps = [(a["from_status"], a["to_status"]) for a in c["audit"]]
    assert steps == [("new", "assigned"), ("assigned", "acknowledged"), ("acknowledged", "in_progress"),
                     ("in_progress", "resolved"), ("resolved", "closed")]
    assert c["audit"][0]["actor"] == "coordinator: Meherab" and c["audit"][0]["ts"] == "2025-12-01T16:30:00Z"


def test_escalate_and_reassign(synced):
    cid = gul_case(synced)["case_id"]
    cases.apply_action(synced, cid, "assign", "coordinator", owner="crew_lead_night", crew_id="CREW-N1")
    cases.apply_action(synced, cid, "escalate", "crew_lead_night", note="needs repair crew")
    cases.apply_action(synced, cid, "assign", "coordinator", owner="zone_engineer", crew_id=None)
    assert gul_case(synced)["status"] == "assigned" and gul_case(synced)["owner"] == "zone_engineer"


def test_illegal_transition(synced):
    with pytest.raises(cases.TransitionError):
        cases.apply_action(synced, gul_case(synced)["case_id"], "resolve", "someone")


def test_assign_needs_owner_and_actor(synced):
    cid = gul_case(synced)["case_id"]
    with pytest.raises(ValueError):
        cases.apply_action(synced, cid, "assign", "coordinator")
    with pytest.raises(ValueError):
        cases.apply_action(synced, cid, "acknowledge", "")


def test_action_on_closed_case_is_refused(synced):
    cid = gul_case(synced)["case_id"]
    cases.apply_action(synced, cid, "assign", "c", owner="o")
    for a in ("acknowledge", "start", "resolve", "close"):
        cases.apply_action(synced, cid, a, "o")
    n = count(synced, "case_audit")
    for a in cases.TRANSITIONS:
        with pytest.raises(cases.TransitionError):
            cases.apply_action(synced, cid, a, "o", owner="o")
    assert count(synced, "case_audit") == n


def test_stale_status_is_refused(synced):
    """Two operators both saw 'new' and both press assign: the second gets a conflict, one audit row is written."""
    cid = gul_case(synced)["case_id"]
    cases.apply_action(synced, cid, "assign", "op A", owner="A", expected_status="new")
    with pytest.raises(cases.TransitionError):
        cases.apply_action(synced, cid, "assign", "op B", owner="B", expected_status="new")
    assert gul_case(synced)["owner"] == "A" and count(synced, "case_audit") == 1


def test_merge_wo_update(synced):
    upd = json.loads((PACK / "scenarios/scenario_e_case_closure/work_order_update.json").read_text())
    cases.merge_wo_update(synced, upd, actor="system:wo_update WO-8831")
    with synced.connect() as c:
        wo = c.exec_driver_sql("select status, closed_at, resolution_code, notes, assignee_role from work_orders "
                               "where wo_id = 'WO-8831'").mappings().one()
    assert wo["status"] == "closed" and wo["closed_at"] == "2025-12-01T20:15:00Z"
    assert wo["resolution_code"] == "leak_repaired" and wo["notes"].startswith("Acoustic survey")
    assert wo["assignee_role"] == "crew_lead_night"
    assert count(synced, "wo_history", "where wo_id = 'WO-8831'") >= 4
    c = gul_case(synced)
    assert c["status"] == "closed" and c["audit"][-1]["actor"] == "system:wo_update WO-8831"
    assert "leak_repaired" in c["audit"][-1]["note"]


def test_export_audit(synced):
    cid = gul_case(synced)["case_id"]
    cases.apply_action(synced, cid, "assign", "coordinator", owner="crew_lead_night")
    assert "coordinator" in cases.export_audit(synced, "csv").splitlines()[1]
    assert json.loads(cases.export_audit(synced, "json"))[0]["case_id"] == cid


def _close(engine, cid, outcome="Leak found and repaired"):
    cases.apply_action(engine, cid, "assign", "coordinator-1", owner="crew_lead_night", crew_id="CREW-N1")
    for a in ("acknowledge", "start", "resolve"):
        cases.apply_action(engine, cid, a, "crew_lead_night")
    cases.apply_action(engine, cid, "close", "coordinator-1", note=f"Outcome: {outcome}.")


def test_closed_case_not_reopened_until_new_data(synced, result):
    cid = gul_case(synced)["case_id"]
    _close(synced, cid)
    cases.sync_cases(synced, result.items)                       # same data: no new case
    assert [c["case_id"] for c in cases.list_cases(synced) if c["dma_id"] == "DMA-GUL-014"] == [cid]
    db.set_as_of(synced, "2025-12-02T06:00:00Z")                 # new readings arrive later and still look bad
    cases.sync_cases(synced, result.items)
    assert "CASE-DMA-GUL-014-2" in [c["case_id"] for c in cases.list_cases(synced)]


def test_case_overview_reports_handled_and_assigned(synced):
    gul = gul_case(synced)["case_id"]
    mdp = next(c for c in cases.list_cases(synced) if c["dma_id"] == "DMA-MDP-007")["case_id"]
    cases.apply_action(synced, mdp, "assign", "coordinator-1", owner="crew_lead_night", crew_id="CREW-N1")
    _close(synced, gul, "False positive: billing mistake")
    ov = cases.case_overview(synced)
    assert ov["DMA-GUL-014"]["handled"] and ov["DMA-GUL-014"]["outcome"] == "False positive: billing mistake"
    assert ov["DMA-MDP-007"]["status"] == "assigned" and ov["DMA-MDP-007"]["crew_id"] == "CREW-N1"
