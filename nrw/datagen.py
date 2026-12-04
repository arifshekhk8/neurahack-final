"""Extended history generator: 42 days per DMA before its first real row, labelled source=generated (Task 3).
ARCHITECTURE.md §8. Run: python -m nrw.datagen  (writes data/generated/dma_metrics_history.csv)

Method (documented in docs/DATA_NOTE.md): anchor on the DMA's first original row (C0, I0, N0, L0 = I0 - C0).
consumption = C0 x weekday factor (Fri 0.96, Sat 0.98, else 1.00) x (1 + N(0, 0.015))
inflow      = consumption + L0 x (1 + N(0, 0.08))
night flow  = N0 x (1 + N(0, 0.02)), always below inflow / 24.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

WEEKDAY_FACTOR = {4: 0.96, 5: 0.98}  # Friday, Saturday (Bangladesh weekend)


def generate_history(original: pd.DataFrame, days: int = 42, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    out = []
    orig = original.assign(_t=pd.to_datetime(original["ts"], utc=True)).sort_values(["dma_id", "_t"])
    for dma_id, rows in orig.groupby("dma_id", sort=True):
        first = rows.iloc[0]
        c0, i0, n0 = float(first.metered_consumption_kl), float(first.inflow_kl), float(first.night_flow_kl_h)
        l0 = i0 - c0
        start = first._t.normalize() - pd.Timedelta(days=days)
        for d in range(days):
            day = start + pd.Timedelta(days=d)
            cons = c0 * WEEKDAY_FACTOR.get(day.weekday(), 1.0) * (1 + rng.normal(0, 0.015))
            inflow = cons + l0 * (1 + rng.normal(0, 0.08))
            nf = min(n0 * (1 + rng.normal(0, 0.02)), 0.95 * inflow / 24)
            out.append({"dma_id": dma_id, "ts": day.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "metered_consumption_kl": round(cons, 1), "night_flow_kl_h": round(nf, 2),
                        "inflow_kl": round(inflow, 1), "data_quality_flags": "ok",
                        "ground_truth_tag": "generated_normal", "source": "generated"})
    return pd.DataFrame(out)


def write_history(settings) -> "Path":
    original = pd.read_csv(settings.data_pack / "samples" / "dma_metrics.csv")
    hist = generate_history(original, days=settings.history_days, seed=settings.seed)
    settings.history_csv.parent.mkdir(parents=True, exist_ok=True)
    hist.to_csv(settings.history_csv, index=False)
    return settings.history_csv


if __name__ == "__main__":
    from nrw.config import get_settings

    path = write_history(get_settings())
    print(f"wrote {path}")
