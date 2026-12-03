"""Blend probability files from several models (weighted average), optionally scoring on labelled rows.

    python -m toolkit.blend --probs artifacts/tfidf/oof_probs.csv:0.4 artifacts/tabular/oof_preds.csv:0.6 \
        --id-col id --truth data/train.csv --target label          # pick weights on OOF / validation
    python -m toolkit.blend --probs artifacts/tfidf/test_probs.csv:0.4 artifacts/xlmr/test_probs.csv:0.6 \
        --id-col id --target label --out submissions/blend.csv     # apply the same weights to test

Each file: an id column plus one probability column per class (same class columns in every file).
Choose weights on validation data only. Simple fixed weights beat finely tuned ones on small dev sets.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from toolkit.evaluate import classification_scores


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--probs", nargs="+", required=True, help="file.csv:weight")
    ap.add_argument("--id-col", default="id")
    ap.add_argument("--target", default="label")
    ap.add_argument("--truth", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    frames, weights = [], []
    for spec in a.probs:
        path, w = spec.rsplit(":", 1) if ":" in spec else (spec, "1")
        frames.append(pd.read_csv(path).set_index(a.id_col).sort_index())
        weights.append(float(w))
    cols = list(frames[0].columns)
    for f in frames[1:]:
        if list(f.columns) != cols or not f.index.equals(frames[0].index):
            raise SystemExit("All probability files need the same ids and class columns")
    w = np.array(weights) / sum(weights)
    P = sum(wi * f[cols].values for wi, f in zip(w, frames))
    pred = np.array(cols, dtype=object)[P.argmax(1)]
    blend = pd.DataFrame(P, index=frames[0].index, columns=cols)
    print("weights:", dict(zip(a.probs, w.round(3))))
    if a.truth:
        t = pd.read_csv(a.truth).set_index(a.id_col)[a.target].astype(str)
        common = blend.index.intersection(t.index)
        classification_scores(t.loc[common].values, pd.Series(pred, index=blend.index).loc[common].values, labels=cols)
    if a.out:
        sub = pd.DataFrame({a.id_col: blend.index, a.target: pred})
        sub.to_csv(a.out, index=False)
        blend.reset_index().to_csv(a.out.replace(".csv", "_probs.csv"), index=False)
        print("wrote", a.out)


if __name__ == "__main__":
    main()
