"""Score predictions against labels.

    python -m toolkit.evaluate --truth data/dev.csv --pred submissions/sub.csv --id-col id --target label
    python -m toolkit.evaluate ... --task regression

Prints the headline metric plus per-class detail and the confusion matrix (classification),
or RMSE / MAE / R2 (regression). Use only on OUR validation data, never to probe test labels.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn import metrics as M


def infer_task(y: pd.Series) -> str:
    if not pd.api.types.is_numeric_dtype(y) or pd.api.types.is_bool_dtype(y):
        return "classification"  # strings, categories, booleans
    if pd.api.types.is_integer_dtype(y) and y.nunique() <= 50:
        return "classification"
    return "regression"


def classification_scores(y_true, y_pred, labels=None, verbose: bool = True) -> dict:
    labels = labels if labels is not None else sorted(pd.unique(pd.concat([pd.Series(y_true), pd.Series(y_pred)])), key=str)
    out = {
        "macro_f1": M.f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0),
        "weighted_f1": M.f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0),
        "accuracy": M.accuracy_score(y_true, y_pred),
        "per_class_f1": dict(zip(map(str, labels), M.f1_score(y_true, y_pred, labels=labels, average=None, zero_division=0).round(4))),
        "n": int(len(y_true)),
    }
    if verbose:
        print(f"macro-F1 {out['macro_f1']:.4f} | accuracy {out['accuracy']:.4f} | n={out['n']}")
        print(M.classification_report(y_true, y_pred, labels=labels, zero_division=0, digits=3))
        cm = pd.DataFrame(M.confusion_matrix(y_true, y_pred, labels=labels),
                          index=[f"true {l}" for l in labels], columns=[f"pred {l}" for l in labels])
        print(cm.to_string())
    return out


def regression_scores(y_true, y_pred, verbose: bool = True) -> dict:
    out = {
        "rmse": float(np.sqrt(M.mean_squared_error(y_true, y_pred))),
        "mae": float(M.mean_absolute_error(y_true, y_pred)),
        "r2": float(M.r2_score(y_true, y_pred)),
        "n": int(len(y_true)),
    }
    if verbose:
        print(f"RMSE {out['rmse']:.4f} | MAE {out['mae']:.4f} | R2 {out['r2']:.4f} | n={out['n']}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--truth", required=True)
    ap.add_argument("--pred", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--target", required=True, help="label column (same name in both files unless --pred-col)")
    ap.add_argument("--pred-col", default=None)
    ap.add_argument("--task", choices=["auto", "classification", "regression"], default="auto")
    a = ap.parse_args()
    t = pd.read_csv(a.truth)
    p = pd.read_csv(a.pred)
    pc = a.pred_col or a.target
    m = t[[a.id_col, a.target]].merge(p[[a.id_col, pc]].rename(columns={pc: "_pred"}), on=a.id_col, how="inner")
    if len(m) < len(t):
        print(f"WARNING: only {len(m)} of {len(t)} truth ids found in predictions")
    task = infer_task(m[a.target]) if a.task == "auto" else a.task
    res = classification_scores(m[a.target], m["_pred"]) if task == "classification" else regression_scores(m[a.target], m["_pred"])
    print(json.dumps({k: v for k, v in res.items() if k != "per_class_f1"}))


if __name__ == "__main__":
    main()
