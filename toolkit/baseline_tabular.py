"""Strong first baseline for TABULAR data: gradient boosting (scikit-learn HistGradientBoosting).

    python -m toolkit.baseline_tabular --train data/train.csv --test data/test.csv --target y --id-col id
    python -m toolkit.baseline_tabular ... --task regression --drop name --drop free_text

Handles missing values and text-like category columns automatically. Classification or regression is
guessed from the target (override with --task). Writes oof predictions, test predictions,
submission.csv, metrics.json and model.joblib to --out-dir.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import KFold, StratifiedKFold

from toolkit.common import read_table, save_json, seed_everything, timer
from toolkit.evaluate import classification_scores, infer_task, regression_scores


def prepare(tr: pd.DataFrame, te: pd.DataFrame | None, feats: list[str]):
    """Object columns -> pandas categories using TRAIN categories only (unseen test values become missing)."""
    Xtr = tr[feats].copy()
    Xte = te[feats].copy() if te is not None else None
    for c in feats:
        if not pd.api.types.is_numeric_dtype(Xtr[c]) or pd.api.types.is_bool_dtype(Xtr[c]):
            cats = pd.Categorical(Xtr[c].astype(str)).categories
            if len(cats) > 255:  # too many levels for HGB categorical support: frequency-encode instead
                freq = Xtr[c].astype(str).value_counts(normalize=True)
                Xtr[c] = Xtr[c].astype(str).map(freq).astype(float)
                if Xte is not None:
                    Xte[c] = Xte[c].astype(str).map(freq).astype(float)
                continue
            Xtr[c] = pd.Categorical(Xtr[c].astype(str), categories=cats)
            if Xte is not None:
                Xte[c] = pd.Categorical(Xte[c].astype(str), categories=cats)
    return Xtr, Xte


def make_model(task: str, seed: int):
    kw = dict(learning_rate=0.06, max_iter=600, early_stopping=True, validation_fraction=0.1,
              n_iter_no_change=30, categorical_features="from_dtype", random_state=seed)
    if task == "classification":
        return HistGradientBoostingClassifier(class_weight="balanced", **kw)
    return HistGradientBoostingRegressor(**kw)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", default=None)
    ap.add_argument("--target", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--drop", action="append", default=[], help="columns to exclude (repeatable)")
    ap.add_argument("--task", choices=["auto", "classification", "regression"], default="auto")
    ap.add_argument("--out-dir", default="artifacts/tabular")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    seed_everything(a.seed)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    tr = read_table(a.train)
    te = read_table(a.test) if a.test else None
    y = tr[a.target]
    task = infer_task(y) if a.task == "auto" else a.task
    feats = [c for c in tr.columns if c not in {a.target, a.id_col, *a.drop} and (te is None or c in te.columns)]
    print(f"task: {task} | {len(feats)} features | {len(tr):,} train rows")
    Xtr, Xte = prepare(tr, te, feats)

    if task == "classification":
        classes = sorted(y.unique(), key=str)
        folds = min(a.folds, int(y.value_counts().min()))
        splitter = StratifiedKFold(folds, shuffle=True, random_state=a.seed) if folds >= 2 else None
        oof = np.zeros((len(tr), len(classes)))
    else:
        splitter = KFold(a.folds, shuffle=True, random_state=a.seed)
        oof = np.zeros(len(tr))

    if splitter is not None:
        with timer("cross-validation"):
            for i_tr, i_va in splitter.split(Xtr, y):
                m = make_model(task, a.seed).fit(Xtr.iloc[i_tr], y.iloc[i_tr])
                if task == "classification":
                    oof[i_va] = m.predict_proba(Xtr.iloc[i_va])[:, [list(m.classes_).index(c) for c in classes]]
                else:
                    oof[i_va] = m.predict(Xtr.iloc[i_va])
        if task == "classification":
            res = classification_scores(y.astype(object).values, np.array(classes, dtype=object)[oof.argmax(1)], labels=classes)
            oof_df = pd.DataFrame(oof, columns=[str(c) for c in classes])
        else:
            res = regression_scores(y.values, oof)
            oof_df = pd.DataFrame({"pred": oof})
        save_json(res, out / "metrics.json")
        pd.concat([tr[[a.id_col]].reset_index(drop=True), oof_df], axis=1).to_csv(out / "oof_preds.csv", index=False)

    with timer("fit on all training rows"):
        model = make_model(task, a.seed).fit(Xtr, y)
    joblib.dump({"model": model, "features": feats}, out / "model.joblib")

    if te is not None:
        if task == "classification":
            P = model.predict_proba(Xte)[:, [list(model.classes_).index(c) for c in classes]]
            pd.concat([te[[a.id_col]].reset_index(drop=True), pd.DataFrame(P, columns=[str(c) for c in classes])], axis=1).to_csv(out / "test_probs.csv", index=False)
            pred = np.array(classes, dtype=object)[P.argmax(1)]
        else:
            pred = model.predict(Xte)
        pd.DataFrame({a.id_col: te[a.id_col].values, a.target: pred}).to_csv(out / "submission.csv", index=False)
        print(f"test: {len(te):,} rows -> {out/'submission.csv'}")


if __name__ == "__main__":
    main()
