"""Task 13: redaction, JSON event log and Prometheus metrics."""
from __future__ import annotations

import json

import prometheus_client
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nrw import observability as obs


def _last(tmp_path) -> dict:
    return json.loads((tmp_path / "events.jsonl").read_text(encoding="utf-8").strip().splitlines()[-1])


def test_redact():
    out = obs.redact("call 01712345678 or +8801712345678, mail a@b.com")
    for s in ("01712345678", "+8801712345678", "1712345678", "a@b.com"):
        assert s not in out
    assert "call" in out and "mail" in out


def test_redact_bangla_digits_and_plain_text():
    assert "০১৭১২৩৪৫৬৭৮" not in obs.redact("ফোন ০১৭১২৩৪৫৬৭৮")
    assert obs.redact("pipe burst near Gulshan 2 circle") == "pipe burst near Gulshan 2 circle"


def test_log_event_jsonl(tmp_path, monkeypatch):
    monkeypatch.setenv("NRW_RUNTIME", str(tmp_path))
    obs.log_event("fusion_run", top=["DMA-GUL-014"])
    rec = _last(tmp_path)
    assert rec["kind"] == "fusion_run" and rec["top"] == ["DMA-GUL-014"]


def test_report_text_truncated(tmp_path, monkeypatch):
    monkeypatch.setenv("NRW_RUNTIME", str(tmp_path))
    obs.log_event("ingest_rejected", text="x" * 200)
    assert len(_last(tmp_path)["text"]) <= 40


def test_text_redacted_before_cut(tmp_path, monkeypatch):
    monkeypatch.setenv("NRW_RUNTIME", str(tmp_path))
    obs.log_event("ingest_rejected", text="leak 01712345678 call me", reporter="a@b.com")
    rec = _last(tmp_path)
    assert "01712345678" not in rec["text"] and "a@b.com" not in rec["reporter"]


def test_metrics_exposed():
    body = prometheus_client.generate_latest()
    for name in (b"nrw_fusion_runs_total", b"nrw_http_requests_total", b"nrw_role_up", b"nrw_db_up",
                 b"nrw_review_required_items", b"nrw_stale_dmas", b"nrw_llm_calls_total"):
        assert name in body


def test_fusion_event_updates_metrics(tmp_path, monkeypatch):
    monkeypatch.setenv("NRW_RUNTIME", str(tmp_path))
    before = prometheus_client.REGISTRY.get_sample_value("nrw_fusion_runs_total") or 0
    obs.log_event("fusion_run", roles_down=["reports"], latency_ms=12.0)
    assert prometheus_client.REGISTRY.get_sample_value("nrw_fusion_runs_total") == before + 1
    assert prometheus_client.REGISTRY.get_sample_value("nrw_role_up", {"role": "reports"}) == 0
    obs.log_event("fusion_run", roles_down=[], latency_ms=10.0)
    assert prometheus_client.REGISTRY.get_sample_value("nrw_role_up", {"role": "reports"}) == 1


def test_middleware_counts_by_route():
    app = FastAPI()
    obs.metrics_middleware(app)

    @app.get("/api/dma/{dma_id}")
    def dma(dma_id: str):
        return {"dma_id": dma_id}

    labels = {"path": "/api/dma/{dma_id}", "status": "200"}
    before = prometheus_client.REGISTRY.get_sample_value("nrw_http_requests_total", labels) or 0
    c = TestClient(app)
    c.get("/api/dma/DMA-GUL-014")
    c.get("/api/dma/DMA-MDP-007")
    assert prometheus_client.REGISTRY.get_sample_value("nrw_http_requests_total", labels) == before + 2
