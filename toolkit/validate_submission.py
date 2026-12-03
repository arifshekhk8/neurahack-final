"""Check a submission file against the organisers' sample before uploading it.

    python -m toolkit.validate_submission submissions/sub.csv --sample data/sample_submission.csv
    python -m toolkit.validate_submission sub.csv --sample sample.csv --id-col id --allowed label=0,1,2,3

Checks: same columns in the same order, same number of rows, every id present exactly once,
no empty cells, numeric columns stay numeric, optional allowed values per column.
The last line is VALID or INVALID (scripts can grep it).
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd


def validate(sub: pd.DataFrame, sample: pd.DataFrame, id_col: str | None = None, allowed: dict | None = None) -> list[str]:
    errs: list[str] = []
    id_col = id_col or sample.columns[0]
    if list(sub.columns) != list(sample.columns):
        errs.append(f"columns differ: got {list(sub.columns)}, expected {list(sample.columns)}")
    if len(sub) != len(sample):
        errs.append(f"row count {len(sub):,} != sample {len(sample):,}")
    if id_col in sub.columns:
        if sub[id_col].duplicated().any():
            errs.append(f"{int(sub[id_col].duplicated().sum()):,} duplicate ids")
        missing = set(sample[id_col]) - set(sub[id_col])
        extra = set(sub[id_col]) - set(sample[id_col])
        if missing:
            errs.append(f"{len(missing):,} sample ids missing (e.g. {sorted(missing, key=str)[:3]})")
        if extra:
            errs.append(f"{len(extra):,} ids not in sample (e.g. {sorted(extra, key=str)[:3]})")
    for c in sub.columns:
        n_empty = int(sub[c].isna().sum() + (sub[c].astype(str).str.strip() == "").sum())
        if n_empty:
            errs.append(f"column {c!r}: {n_empty:,} empty cells")
        if c in sample.columns and pd.api.types.is_numeric_dtype(sample[c]) and not pd.api.types.is_numeric_dtype(sub[c]):
            errs.append(f"column {c!r} should be numeric like the sample")
    for c, vals in (allowed or {}).items():
        if c not in sub.columns:
            errs.append(f"--allowed column {c!r} not in file")
            continue
        bad = ~sub[c].astype(str).isin(vals)
        if bad.any():
            errs.append(f"column {c!r}: {int(bad.sum()):,} values outside {vals} (e.g. {sub.loc[bad, c].astype(str).unique()[:3].tolist()})")
    return errs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("submission")
    ap.add_argument("--sample", required=True)
    ap.add_argument("--id-col", default=None, help="defaults to the sample's first column")
    ap.add_argument("--allowed", action="append", default=[], help="col=v1,v2,... (repeatable)")
    a = ap.parse_args()
    allowed = {}
    for spec in a.allowed:
        col, vals = spec.split("=", 1)
        allowed[col] = vals.split(",")
    sub = pd.read_csv(a.submission)
    sample = pd.read_csv(a.sample)
    errs = validate(sub, sample, a.id_col, allowed)
    for e in errs:
        print(" -", e)
    print(f"{len(sub):,} rows, {len(sub.columns)} columns")
    print("INVALID" if errs else "VALID")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
