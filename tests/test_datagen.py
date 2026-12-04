import pandas as pd
from conftest import PACK

from nrw.datagen import generate_history

ORIG = pd.read_csv(PACK / "samples/dma_metrics.csv")


def test_history_window_and_labels():
    h = generate_history(ORIG, days=42, seed=42)
    gul = h[h.dma_id == "DMA-GUL-014"].sort_values("ts")
    assert len(gul) == 42
    assert gul.ts.iloc[0] == "2025-10-17T00:00:00Z" and gul.ts.iloc[-1] == "2025-11-27T00:00:00Z"
    assert h[h.dma_id == "DMA-UTT-011"].ts.max() == "2025-11-30T00:00:00Z"
    assert set(h.source) == {"generated"} and set(h.data_quality_flags) == {"ok"}
    assert set(h.ground_truth_tag) == {"generated_normal"}
    assert len(h) == 8 * 42


def test_history_physics_and_determinism():
    h = generate_history(ORIG, days=42, seed=42)
    assert (h.night_flow_kl_h < h.inflow_kl / 24).all()
    loss = (h.inflow_kl - h.metered_consumption_kl).groupby(h.dma_id).median()
    first = ORIG.sort_values("ts").groupby("dma_id").first()
    anchor = first.inflow_kl - first.metered_consumption_kl
    assert ((loss - anchor).abs() <= 0.15 * anchor).all()
    assert h.equals(generate_history(ORIG, days=42, seed=42))


def test_originals_unchanged_in_store(engine):
    with engine.connect() as c:
        db_rows = pd.read_sql("select dma_id, ts, metered_consumption_kl, night_flow_kl_h, inflow_kl from dma_metrics "
                              "where source = 'original'", c)
    merged = ORIG.merge(db_rows, on=["dma_id", "ts"], suffixes=("", "_db"))
    assert len(merged) == len(ORIG) == 17
    for col in ("metered_consumption_kl", "night_flow_kl_h", "inflow_kl"):
        assert (merged[col] == merged[f"{col}_db"]).all()
