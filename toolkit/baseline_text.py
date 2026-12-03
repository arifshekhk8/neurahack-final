"""Strong first baseline for TEXT classification: TF-IDF (word + character n-grams) + logistic regression.

    python -m toolkit.baseline_text --train data/train.csv --test data/test.csv \
        --text-col text --target label --id-col id --out-dir artifacts/tfidf

Several text columns can be joined: --text-col title --text-col body
Writes to --out-dir: oof_probs.csv (cross-validated, for honest scores and blending), test_probs.csv,
submission.csv (id,target), metrics.json, model.joblib (fit on all training rows).

The vectoriser is fitted on TRAINING text only. Test text is only transformed, never learned from.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from toolkit.common import read_table, save_json, seed_everything, timer
from toolkit.evaluate import classification_scores


def make_pipeline(C: float = 4.0, max_features: int = 200_000) -> Pipeline:
    feats = FeatureUnion([
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, max_features=max_features, sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, max_features=max_features, sublinear_tf=True)),
    ])
    return Pipeline([("tfidf", feats), ("clf", LogisticRegression(C=C, max_iter=3000, class_weight="balanced"))])


def join_text(df: pd.DataFrame, cols: list[str]) -> pd.Series:
    return df[cols].fillna("").astype(str).agg(" \n ".join, axis=1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--train", required=True)
    ap.add_argument("--test", default=None)
    ap.add_argument("--text-col", action="append", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--out-dir", default="artifacts/tfidf")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--C", type=float, default=4.0)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    seed_everything(a.seed)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    tr = read_table(a.train)
    X, y = join_text(tr, a.text_col), tr[a.target]
    classes = sorted(y.unique(), key=str)
    folds = min(a.folds, int(y.value_counts().min()))
    oof = np.zeros((len(tr), len(classes)))
    if folds >= 2:
        skf = StratifiedKFold(n_splits=folds, shuffle=True, random_state=a.seed)
        with timer(f"{folds}-fold CV"):
            for k, (i_tr, i_va) in enumerate(skf.split(X, y)):
                m = make_pipeline(a.C).fit(X.iloc[i_tr], y.iloc[i_tr])
                oof[i_va] = m.predict_proba(X.iloc[i_va])[:, [list(m.classes_).index(c) for c in classes]]
        pred = np.array(classes, dtype=object)[oof.argmax(1)]
        res = classification_scores(y.astype(object).values, pred, labels=classes)
        save_json(res, out / "metrics.json")
        pd.concat([tr[[a.id_col]].reset_index(drop=True), pd.DataFrame(oof, columns=[str(c) for c in classes])], axis=1).to_csv(out / "oof_probs.csv", index=False)
    else:
        print("Too few rows per class for cross-validation; skipping CV.")

    with timer("fit on all training rows"):
        model = make_pipeline(a.C).fit(X, y)
    joblib.dump(model, out / "model.joblib")

    if a.test:
        te = read_table(a.test)
        P = model.predict_proba(join_text(te, a.text_col))[:, [list(model.classes_).index(c) for c in classes]]
        pd.concat([te[[a.id_col]].reset_index(drop=True), pd.DataFrame(P, columns=[str(c) for c in classes])], axis=1).to_csv(out / "test_probs.csv", index=False)
        sub = pd.DataFrame({a.id_col: te[a.id_col].values, a.target: np.array(classes, dtype=object)[P.argmax(1)]})
        sub.to_csv(out / "submission.csv", index=False)
        print(f"test: {len(te):,} rows -> {out/'submission.csv'} | predicted class shares:", sub[a.target].value_counts(normalize=True).round(3).to_dict())


if __name__ == "__main__":
    main()
