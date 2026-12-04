import pytest
from conftest import PACK
from fastapi.testclient import TestClient

from nrw import faults
from nrw.api import create_app


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c
    for t in faults.TARGETS:
        faults.set_fault(t, False)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert set(body["components"]) >= {"db", "ingest", "roles", "llm"}
    assert set(body["components"]["roles"]) == {"temporal", "hydraulic", "reports", "impact"}
    assert body["policy_version"] == "fusion-policy-1.0" and body["as_of"] == "2025-12-01T16:30:00Z"


def test_queue(client):
    r = client.get("/api/queue")
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 8 and [i["rank"] for i in body["items"]] == list(range(1, 9))
    assert body["as_of"] == "2025-12-01T16:30:00Z" and body["read_only"] is False


def test_dma_detail_and_404(client):
    r = client.get("/api/dma/DMA-GUL-014")
    assert r.status_code == 200
    body = r.json()
    assert body["item"]["dma_id"] == "DMA-GUL-014"
    assert {"original", "generated"} <= {m["source"] for m in body["metrics"]}
    assert client.get("/api/dma/DMA-NOPE-000").status_code == 404


def test_ingest_invalid_file(client):
    data = (PACK / "samples/invalid_ingest.csv").read_bytes()
    r = client.post("/api/ingest/dma_metrics", files={"file": ("invalid_ingest.csv", data, "text/csv")})
    assert r.status_code == 200 and r.json()["rejected"] == 6
    assert len(client.get("/api/ingest/rejections").json()) == 6


def test_upload_empty_wrong_columns_non_utf8(client):
    post = lambda name, data: client.post("/api/ingest/dma_metrics", files={"file": (name, data, "text/csv")})
    assert post("e.csv", b"").status_code == 400
    r = post("w.csv", b"foo,bar\n1,2\n")
    assert r.status_code == 400 and "dma_id" in r.json()["detail"]
    assert post("b.csv", b"\xff\xfe\x00\x01").status_code == 400
    assert client.post("/api/ingest/nope", files={"file": ("x.csv", b"a\n1\n", "text/csv")}).status_code == 404


def test_fault_switch_shows_gap(client):
    assert client.post("/api/admin/faults", json={"target": "temporal", "down": True}).status_code == 200
    items = client.get("/api/queue").json()["items"]
    assert all("R6_role_down" in i["rules_fired"] for i in items)
    assert client.get("/health").json()["components"]["roles"]["temporal"] == "down"


def test_db_down_serves_snapshot(client):
    client.post("/api/admin/faults", json={"target": "db", "down": True})
    r = client.get("/api/queue")
    assert r.status_code == 200 and r.json()["read_only"] is True and len(r.json()["items"]) == 8
    assert client.get("/health").json()["components"]["db"] == "down"
    data = (PACK / "samples/dma_metrics.csv").read_bytes()
    assert client.post("/api/ingest/dma_metrics", files={"file": ("m.csv", data, "text/csv")}).status_code == 503
    client.post("/api/admin/faults", json={"target": "db", "down": False})
    assert client.get("/api/queue").json()["read_only"] is False


def test_metrics_endpoint(client):
    r = client.get("/metrics")
    assert r.status_code == 200 and ("python_info" in r.text or "process_" in r.text)


def gul_case(client):
    return next(c for c in client.get("/api/cases").json() if c["dma_id"] == "DMA-GUL-014")


def test_cases_opened_without_owner(client):
    cs = client.get("/api/cases").json()
    assert {"DMA-GUL-014", "DMA-MDP-007"} <= {c["dma_id"] for c in cs}
    assert all(c["owner"] is None and c["status"] == "new" for c in cs)


def test_case_flow_via_api(client):
    cid = gul_case(client)["case_id"]
    r = client.post(f"/api/cases/{cid}/actions", json={"action": "assign", "actor": "coordinator: Meherab",
                                                      "owner": "crew_lead_night", "crew_id": "CREW-N1",
                                                      "expected_status": "new"})
    assert r.status_code == 200 and r.json()["status"] == "assigned"
    r = client.post(f"/api/cases/{cid}/actions", json={"action": "acknowledge", "actor": "crew_lead_night"})
    assert r.json()["status"] == "acknowledged" and len(r.json()["audit"]) == 2
    assert client.get(f"/api/cases/{cid}").json()["owner"] == "crew_lead_night"


def test_case_illegal_action_409(client):
    cid = gul_case(client)["case_id"]
    assert client.post(f"/api/cases/{cid}/actions", json={"action": "resolve", "actor": "x"}).status_code == 409
    assert client.post(f"/api/cases/{cid}/actions", json={"action": "assign", "actor": "x"}).status_code == 400
    assert client.post("/api/cases/NOPE/actions", json={"action": "assign", "actor": "x", "owner": "y"}).status_code == 404
    assert client.post(f"/api/cases/{cid}/actions", json={"action": "fly", "actor": "x"}).status_code == 400


def test_audit_export(client):
    cid = gul_case(client)["case_id"]
    client.post(f"/api/cases/{cid}/actions", json={"action": "assign", "actor": "coordinator", "owner": "o"})
    assert "coordinator" in client.get("/api/audit/export?format=csv").text
    assert client.get("/api/audit/export?format=json").json()[0]["case_id"] == cid


def test_manual_review_is_routed_once_and_audited_without_dispatching(client):
    assert client.get("/api/manual-reviews").json() == []
    for _ in range(2):
        assert client.post("/api/scenarios/B/replay").status_code == 200
    review, = client.get("/api/manual-reviews").json()
    cid = review["case_id"]
    assert "DMA-DHN-003" in cid and review["status"] == "pending"
    path = f"/api/cases/{cid}/manual-review"
    original = dict(action="accept", actor="control-room-1", expected_revision=review["revision"])
    accepted = client.post(path, json=original)
    assert accepted.status_code == 200 and accepted.json()["status"] == "accepted"
    assert client.post(path, json=original).status_code == 409
    review = accepted.json()
    for action, status in (("start", "in_progress"), ("resolve", "resolved")):
        response = client.post(path, json=dict(action=action, actor="control-room-1", note="Verified with logger",
                                               expected_revision=review["revision"]))
        assert response.status_code == 200 and response.json()["status"] == status
        review = response.json()

    case = client.get(f"/api/cases/{cid}").json()
    assert case["status"] == "new" and case["crew_id"] is None and case["review_required"]
    assert [event["action"] for event in case["audit"]] == ["review_accept", "review_start", "review_resolve"]


def test_manual_review_reject_records_a_reason(client):
    assert client.post("/api/scenarios/C/replay").status_code == 200
    reviews = client.get("/api/manual-reviews").json()
    assert len(reviews) == 2
    review = next(item for item in reviews if "DMA-GUL-014" in item["case_id"])
    path = f"/api/cases/{review['case_id']}/manual-review"
    body = dict(action="reject", actor="control-room-1", expected_revision=review["revision"])
    assert client.post(path, json=body).status_code == 400
    response = client.post(path, json={**body, "note": "Logger needs service before verification"})
    assert response.status_code == 200 and response.json()["status"] == "rejected"
    case = client.get(f"/api/cases/{review['case_id']}").json()
    assert case["review_required"] and case["status"] == "new"
    assert case["audit"][-1]["note"] == "Logger needs service before verification"


def test_crew_can_reject_assignment_and_accept_reassigned_work(client):
    cid = gul_case(client)["case_id"]
    path = f"/api/cases/{cid}/crew-actions"
    assigned = {"action": "assign", "actor": "operator-1", "owner": "crew_lead_night", "crew_id": "CREW-N1"}
    reject = {"action": "reject", "actor": "crew_lead_night", "crew_id": "CREW-N1", "expected_status": "assigned"}
    assert client.post(path, json=reject).status_code == 409
    assert client.post(f"/api/cases/{cid}/actions", json=assigned).status_code == 200
    assert client.post(path, json={**reject, "crew_id": "CREW-N2", "note": "Wrong team"}).status_code == 409
    assert client.post(path, json=reject).status_code == 400
    result = client.post(path, json={**reject, "note": "Equipment unavailable"})
    assert result.status_code == 200 and result.json()["status"] == "escalated"
    assert result.json()["audit"][-1]["action"] == "reject"
    queue = client.get("/api/queue").json()
    item = next(item for item in queue["items"] if item["dma_id"] == "DMA-GUL-014")
    assert item["crew_plan"].startswith("Returned by CREW-N1")
    assert not any(" -> DMA-GUL-014:" in slot for slot in queue["crew_plan"])
    assert client.post(f"/api/cases/{cid}/actions", json=assigned).status_code == 200
    for action, before, after in (("acknowledge", "assigned", "acknowledged"), ("start", "acknowledged", "in_progress"),
                                  ("resolve", "in_progress", "resolved")):
        result = client.post(path, json={**reject, "action": action, "expected_status": before, "note": "Field check"})
        assert result.status_code == 200 and result.json()["status"] == after
    queue = client.get("/api/queue").json()
    item = next(item for item in queue["items"] if item["dma_id"] == "DMA-GUL-014")
    assert item["crew_plan"].startswith("Resolved")
    assert not any(" -> DMA-GUL-014:" in slot for slot in queue["crew_plan"])


def test_analyst_documents_false_positive_in_case_audit(client):
    cid = gul_case(client)["case_id"]
    path = f"/api/cases/{cid}/analyst-findings"
    result = client.post(path, json={"actor": "analyst-1", "finding": "billing_artifact",
                                     "note": "Checked same-day inflow and billing records"})
    assert result.status_code == 200 and result.json()["status"] == "new"
    entry = result.json()["audit"][-1]
    assert entry["actor"] == "analyst-1" and entry["action"] == "analyst_finding"
    assert entry["note"].startswith("Outcome: False positive: billing mistake")
    assert "analyst-1" in client.get("/api/audit/export?format=csv").text


def test_replay_and_reset(client):
    assert len(client.get("/api/scenarios").json()) == 5
    r = client.post("/api/scenarios/B/replay")
    assert r.status_code == 200 and r.json()["as_of"] == "2025-12-01T18:00:00Z"
    dhn = next(i for i in client.get("/api/queue").json()["items"] if i["dma_id"] == "DMA-DHN-003")
    assert dhn["review_required"] and "R1_reports_without_hydraulic" in dhn["rules_fired"]
    reps = client.get("/api/dma/DMA-DHN-003").json()["reports"]
    assert any(r["language_detected"] for r in reps) and len(reps) >= 10
    assert client.post("/api/scenarios/Z/replay").status_code == 404
    assert client.post("/api/reset").json()["as_of"] == "2025-12-01T16:30:00Z"
    assert client.get("/api/queue").json()["as_of"] == "2025-12-01T16:30:00Z"


def test_cli_load_replay_status(tmp_path, monkeypatch, capsys):
    from nrw import cli
    monkeypatch.setenv("NRW_RUNTIME", str(tmp_path))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/cli.db")
    assert cli.main(["load"]) == 0
    assert cli.main(["replay", "B"]) == 0
    assert cli.main(["status"]) == 0
    assert "2025-12-01T18:00:00Z" in capsys.readouterr().out
    assert cli.main(["replay", "Z"]) == 1


def test_dma_detail_has_card_and_bangla_alert(client):
    body = client.get("/api/dma/DMA-GUL-014").json()
    assert body["card_en"].startswith("PRIORITY CASE: DMA-GUL-014") and "DMA-GUL-014" in body["alert_bn"]
    assert "DMA-GUL-014" in body["alert_banglish"]
    assert body["llm_text"] is None


def test_llm_wording_on_request_falls_back_without_key(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    body = client.get("/api/dma/DMA-GUL-014?llm=1").json()
    assert body["llm_source"] == "template" and body["llm_text"].startswith("PRIORITY CASE")


def test_gauges_follow_queue_and_db(client):
    from prometheus_client import REGISTRY
    client.post("/api/scenarios/C/replay")
    q = client.get("/api/queue").json()
    assert REGISTRY.get_sample_value("nrw_review_required_items") == sum(i["review_required"] for i in q["items"])
    assert REGISTRY.get_sample_value("nrw_stale_dmas") == 2
    client.post("/api/admin/faults", json={"target": "db", "down": True})
    client.get("/health")
    assert REGISTRY.get_sample_value("nrw_db_up") == 0
    client.post("/api/admin/faults", json={"target": "db", "down": False})
    client.get("/health")
    assert REGISTRY.get_sample_value("nrw_db_up") == 1


def test_closing_a_case_marks_area_handled_and_reset_restarts_everything(client):
    cid = gul_case(client)["case_id"]
    for body in ({"action": "assign", "actor": "coordinator-1", "owner": "crew_lead_night", "crew_id": "CREW-N1"},
                 {"action": "acknowledge", "actor": "crew_lead_night"}, {"action": "start", "actor": "crew_lead_night"},
                 {"action": "resolve", "actor": "crew_lead_night"},
                 {"action": "close", "actor": "coordinator-1", "note": "Outcome: Leak found and repaired."}):
        assert client.post(f"/api/cases/{cid}/actions", json=body).status_code == 200
    gul = [c for c in client.get("/api/cases").json() if c["dma_id"] == "DMA-GUL-014"]
    assert len(gul) == 1 and gul[0]["status"] == "closed"                          # not reopened on the same data
    item = next(i for i in client.get("/api/queue").json()["items"] if i["dma_id"] == "DMA-GUL-014")
    assert item["crew_plan"].startswith("Handled")
    client.post(f"/api/cases/{cid}/analyst-findings", json={
        "actor": "analyst-1", "finding": "data_quality", "note": "Verify a separate historical observation",
    }).raise_for_status()
    client.post("/api/refresh").raise_for_status()
    item = next(i for i in client.get("/api/queue").json()["items"] if i["dma_id"] == "DMA-GUL-014")
    assert "Leak found and repaired" in item["crew_plan"]
    client.post("/api/reset")
    cs = client.get("/api/cases").json()
    assert all(c["status"] == "new" and not c["audit"] for c in cs) and gul_case(client)["case_id"].endswith("-1")
