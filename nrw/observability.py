"""JSON event log with PII redaction, Prometheus metrics, health, fault switches (Task 13). ARCHITECTURE.md §14."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from prometheus_client import Counter, Gauge, Histogram

TEXT_LIMIT = 40
ROLES = ("temporal", "hydraulic", "reports", "impact")

_D = "[0-9০-৯]"
_PHONE = re.compile(rf"(?:\+?[8৮][8৮][\s-]?)?[0০][1১]{_D}{{3}}[\s-]?{_D}{{6}}")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

HTTP_REQUESTS = Counter("nrw_http_requests_total", "HTTP requests", ["path", "status"])
HTTP_SECONDS = Histogram("nrw_http_request_seconds", "HTTP request latency", ["path"],
                         buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5))
INGEST_ROWS = Counter("nrw_ingest_rows_total", "Ingested rows", ["entity", "result"])
FUSION_RUNS = Counter("nrw_fusion_runs_total", "Fusion runs")
FUSION_SECONDS = Histogram("nrw_fusion_seconds", "Fusion run latency")
ROLE_UP = Gauge("nrw_role_up", "1 if the role ran in the last fusion", ["role"])
REVIEW_REQUIRED = Gauge("nrw_review_required_items", "Queue items with review_required")
STALE_DMAS = Gauge("nrw_stale_dmas", "DMAs with a stale or offline feed")
CASE_TRANSITIONS = Counter("nrw_case_transitions_total", "Case transitions", ["action"])
LLM_CALLS = Counter("nrw_llm_calls_total", "LLM calls", ["result"])
DB_UP = Gauge("nrw_db_up", "1 if the database answers")

for _r in ROLES:
    ROLE_UP.labels(role=_r).set(1)
DB_UP.set(1)


def redact(text: str) -> str:
    """Mask Bangladeshi phone numbers (01XXXXXXXXX, +880...) and email addresses."""
    if not text:
        return text
    return _EMAIL.sub("[email]", _PHONE.sub("[phone]", str(text)))


def _runtime() -> Path:
    try:
        from nrw.config import get_settings
        return Path(get_settings().runtime)
    except Exception:
        return Path(os.environ.get("NRW_RUNTIME", "data/runtime"))


def _clean(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    return value


def _count(kind: str, fields: dict) -> None:
    if kind == "fusion_run":
        FUSION_RUNS.inc()
        if isinstance(fields.get("latency_ms"), (int, float)):
            FUSION_SECONDS.observe(fields["latency_ms"] / 1000)
        down = set(fields.get("roles_down") or [])
        for r in ROLES:
            ROLE_UP.labels(role=r).set(0 if r in down else 1)
    elif kind in ("ingest_accepted", "ingest_rejected"):
        n = fields.get("count", 1)
        INGEST_ROWS.labels(entity=str(fields.get("entity", "unknown")),
                           result=kind.split("_")[1]).inc(n if isinstance(n, (int, float)) and n > 0 else 1)
    elif kind == "case_transition":
        CASE_TRANSITIONS.labels(action=str(fields.get("action", "unknown"))).inc()
    elif kind == "llm_call":
        LLM_CALLS.labels(result=str(fields.get("result", "unknown"))).inc()


def log_event(kind: str, **fields) -> None:
    """One JSON line to stdout and runtime/events.jsonl. Strings are redacted; `text` is cut to 40 characters."""
    record = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "kind": kind}
    for k, v in fields.items():
        v = _clean(v)
        if k == "text" and v is not None:
            v = str(v)[:TEXT_LIMIT]
        record[k] = v
    line = json.dumps(record, ensure_ascii=False, default=str)
    print(line, file=sys.stdout, flush=True)
    try:
        path = _runtime()
        path.mkdir(parents=True, exist_ok=True)
        with open(path / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass
    try:
        _count(kind, fields)
    except Exception:
        pass


def metrics_middleware(app) -> None:
    """Count requests and time them per route template (so /api/dma/{dma_id} is one series)."""

    @app.middleware("http")
    async def _metrics(request, call_next):
        t0 = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            route = request.scope.get("route")
            path = getattr(route, "path", None) or "unmatched"
            HTTP_REQUESTS.labels(path=path, status=str(status)).inc()
            HTTP_SECONDS.labels(path=path).observe(time.perf_counter() - t0)
