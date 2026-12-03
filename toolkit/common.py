"""Small shared helpers: paths, seeding, CSV loading, timing."""
from __future__ import annotations

import json
import os
import random
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ARTIFACTS = ROOT / "artifacts"
SUBMISSIONS = ROOT / "submissions"


def seed_everything(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)


def read_table(path: str | Path) -> pd.DataFrame:
    """Read CSV / TSV / Parquet / JSON(L) by extension."""
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".parquet":
        return pd.read_parquet(p)
    if suf in (".jsonl", ".ndjson"):
        return pd.read_json(p, lines=True)
    if suf == ".json":
        return pd.read_json(p)
    if suf == ".tsv":
        return pd.read_csv(p, sep="\t")
    return pd.read_csv(p)


def profile(df: pd.DataFrame, name: str = "df") -> None:
    """Aggregate profile only (shape, dtypes, missing, cardinality). Never prints raw rows."""
    print(f"== {name}: {df.shape[0]:,} rows x {df.shape[1]} cols")
    for c in df.columns:
        s = df[c]
        extra = ""
        if not pd.api.types.is_numeric_dtype(s):
            lens = s.dropna().astype(str).str.len()
            if len(lens):
                extra = f" | text len mean {lens.mean():.0f}, p95 {lens.quantile(.95):.0f}"
        print(f"  {c:30} {str(s.dtype):10} missing {s.isna().mean():6.1%}  unique {s.nunique():>8,}{extra}")


def save_json(obj, path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2, default=str))


@contextmanager
def timer(label: str):
    t = time.time()
    yield
    print(f"[{label}] {time.time() - t:.1f}s", flush=True)
