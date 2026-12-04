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
