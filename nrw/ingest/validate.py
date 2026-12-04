"""Schema + business validation with named rejection reasons (Task 2). ARCHITECTURE.md §5."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import pandas as pd
from jsonschema import Draft202012Validator

from nrw.config import get_settings
from nrw.contracts import Rejection

# entity -> (schema file stem, table name, natural keys)
ENTITIES: dict[str, tuple[str, str, list[str]]] = {
    "dma_master": ("dma_master", "dma_master", ["dma_id"]),
    "dma_metrics": ("dma_metrics", "dma_metrics", ["dma_id", "ts", "source"]),
    "citizen_reports": ("citizen_reports", "citizen_reports", ["report_id"]),
    "work_orders": ("work_orders", "work_orders", ["wo_id"]),
    "pressure_events": ("pressure_events", "pressure_events", ["event_id"]),
    "critical_sites": ("critical_sites", "critical_sites", ["site_id"]),
    "crews": ("crews", "crews", ["crew_id"]),
    "landmark_gazetteer": ("landmark_gazetteer", "landmarks", ["landmark_id"]),
}
FLAGS = {"ok", "estimated", "stale", "interpolated", "billing_batch"}
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$")


@lru_cache(maxsize=None)
def schema(entity: str) -> dict:
    stem = ENTITIES[entity][0]
    return json.loads((get_settings().data_pack / "schemas" / f"{stem}.schema.json").read_text())


def _types(prop: dict) -> set[str]:
    t = prop.get("type", [])
    return {t} if isinstance(t, str) else set(t)


def numeric_fields(entity: str) -> dict[str, dict]:
    return {k: v for k, v in schema(entity)["properties"].items() if _types(v) & {"number", "integer"}}


def time_fields(entity: str) -> list[str]:
    return [k for k, v in schema(entity)["properties"].items() if v.get("format") == "date-time"]


def is_timestamp(value) -> bool:
    if not isinstance(value, str) or not _ISO.match(value):
        return False
    try:
        pd.Timestamp(value)
        return True
    except (ValueError, TypeError):
        return False


def validate_rows(entity: str, rows: list[dict], known_dmas: set[str]) -> tuple[list[dict], list[Rejection]]:
    """Return (accepted rows, rejections). Specific business reasons win over the generic schema_violation."""
    validator = Draft202012Validator(schema(entity))
    nums, times = numeric_fields(entity), time_fields(entity)
    accepted, rejected = [], []
    for i, row in enumerate(rows, start=1):
        reason, field = _business_check(entity, row, known_dmas, nums, times)
        if reason is None:
            clean = {k: v for k, v in row.items() if v is not None or k in schema(entity).get("required", [])}
            err = next(iter(validator.iter_errors(clean)), None)
            if err is not None:
                reason, field = "schema_violation", ".".join(str(p) for p in err.path) or None
        if reason:
            rejected.append(Rejection(entity=entity, row_number=i, reason=reason, field=field))
        else:
            accepted.append(row)
    return accepted, rejected


def _business_check(entity, row, known_dmas, nums, times):
    if "dma_id" in schema(entity)["properties"] and entity not in ("dma_master",):
        if not row.get("dma_id"):
            return "missing_dma_id", "dma_id"
        if row["dma_id"] not in known_dmas:
            return "unknown_dma", "dma_id"
    if entity == "dma_master" and not row.get("dma_id"):
        return "missing_dma_id", "dma_id"
    for f in times:
        v = row.get(f)
        if v is not None and not is_timestamp(v):
            return "bad_timestamp", f
    for f, prop in nums.items():
        v = row.get(f)
        if isinstance(v, str):
            return "not_a_number", f
        if v is not None and prop.get("minimum") is not None and v < prop["minimum"]:
            return "negative_value", f
    flags = row.get("data_quality_flags")
    if flags is not None and any(fl not in FLAGS for fl in flags):
        return "unknown_flag", "data_quality_flags"
    return None, None
