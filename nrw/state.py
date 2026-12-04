"""WorldState: one in-memory snapshot of all tables at the replay clock, given to every role (Task 1/2).
ground_truth_tag is dropped here, so no role can ever see it."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine

from nrw import db, faults

TIME_COLS = {
    "metrics": ["ts", "obs_ts", "flags_applied_at"], "reports": ["ts"], "work_orders": ["opened_at", "closed_at"],
    "pressure_events": ["ts_start", "ts_end"], "sensors": ["last_live_at"], "crews": ["shift_start", "shift_end"],
}
TABLES = {"dma_master": "dma_master", "metrics": "dma_metrics", "reports": "citizen_reports",
          "work_orders": "work_orders", "pressure_events": "pressure_events", "sensors": "sensors",
          "critical_sites": "critical_sites", "crews": "crews", "landmarks": "landmarks"}


@dataclass
class WorldState:
    as_of: pd.Timestamp
    global_ingest_status: str
    faults: set[str]
    dma_master: pd.DataFrame
    metrics: pd.DataFrame
    reports: pd.DataFrame
    work_orders: pd.DataFrame
    pressure_events: pd.DataFrame
    sensors: pd.DataFrame
    critical_sites: pd.DataFrame
    crews: pd.DataFrame
    landmarks: pd.DataFrame
    polygons: dict[str, list[tuple[float, float]]] = field(default_factory=dict)

    def dma_name(self, dma_id: str) -> str:
        m = self.dma_master.set_index("dma_id")
        return str(m.loc[dma_id, "name"]) if dma_id in m.index else dma_id


def _none_list(values) -> list:
    """Real None for missing values (pandas 3 string columns would show NaN)."""
    return [None if v is None or (isinstance(v, float) and v != v) or v is pd.NA else v for v in values]


def load_state(engine: Engine, pack_dir: Path) -> WorldState:
    frames = {}
    with engine.connect() as c:
        for key, table in TABLES.items():
            df = pd.read_sql(f"select * from {table}", c)
            for col in TIME_COLS.get(key, []):
                if col in df:
                    df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
            frames[key] = df
    m = frames["metrics"].drop(columns=["ground_truth_tag"], errors="ignore")
    m["flags"] = m["flags"].map(lambda s: json.loads(s) if isinstance(s, str) else ["ok"])
    frames["metrics"] = m
    for key in ("work_orders", "reports", "crews", "sensors"):
        df = frames[key]
        obj_cols = [c for c in df.columns if df[c].dtype == object or pd.api.types.is_string_dtype(df[c])]
        for c in obj_cols:
            df[c] = pd.Series(_none_list(df[c].astype(object).tolist()), index=df.index, dtype=object)
    return WorldState(as_of=pd.Timestamp(db.get_as_of(engine)), global_ingest_status=db.get_global_status(engine),
                      faults=faults.active(), polygons=_polygons(pack_dir), **frames)


def _polygons(pack_dir: Path) -> dict[str, list[tuple[float, float]]]:
    p = Path(pack_dir) / "samples" / "dma_boundaries.geojson"
    if not p.exists():
        return {}
    gj = json.loads(p.read_text())
    return {f["properties"]["dma_id"]: [tuple(pt) for pt in f["geometry"]["coordinates"][0]] for f in gj["features"]}
