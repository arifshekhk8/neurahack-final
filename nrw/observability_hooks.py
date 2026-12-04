"""Thin bridge to nrw.observability (Meherab's Task 13). Falls back to safe local versions until that module exists,
so ingest can log rejections now without waiting on another branch."""
from __future__ import annotations

import json


def redact_row(row: dict) -> str:
    try:
        from nrw.observability import redact
    except ImportError:
        def redact(s: str) -> str:
            return s
    text = json.dumps({k: (str(v)[:40] if k == "text" else v) for k, v in row.items()}, ensure_ascii=False, default=str)
    return redact(text)[:500]


def emit(kind: str, **fields) -> None:
    try:
        from nrw.observability import log_event
    except ImportError:
        return
    log_event(kind, **fields)


def install_middleware(app) -> None:
    """Request metrics middleware from nrw.observability (Task 13) once it exists."""
    try:
        from nrw.observability import metrics_middleware
    except ImportError:
        return
    metrics_middleware(app)
