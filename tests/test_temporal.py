import pandas as pd
from conftest import PACK

from nrw import db
from nrw.ingest.loaders import ingest_rows
from nrw.roles import temporal
from nrw.state import load_state

LOSS = {"physical_loss_suspected", "night_flow_drift"}


def ev(out, field):
    return next(e for e in out.evidence if e.field == field)


def test_gul_leak_detected(state):
    out = temporal.run(state)["DMA-GUL-014"]
    assert out.score >= 0.6
    assert set(out.patterns) & LOSS
    nf = ev(out, "night_flow_kl_h")
    assert nf.value == 21.5 and abs(nf.baseline - 18.2) <= 0.5


def test_mdp_leak(state):
    out = temporal.run(state)["DMA-MDP-007"]
    assert "physical_loss_suspected" in out.patterns and out.score >= 0.8


def test_billing_day_is_artifact(state_at):
    out = temporal.run(state_at("2025-11-30T12:00:00Z"))["DMA-DHN-003"]
    assert "billing_artifact" in out.patterns and out.score <= 0.1
    assert not set(out.patterns) & LOSS


def test_quiet_dmas_low(state):
    res = temporal.run(state)
    for d in ("DMA-UTT-011", "DMA-BRD-005", "DMA-MOT-012", "DMA-MDP-019", "DMA-JTR-002", "DMA-DHN-003"):
        assert res[d].score < 0.3, (d, res[d].score, res[d].patterns)


def test_ground_truth_agreement(engine, settings):
    """Validation only: the starter tags are compared with our patterns, never fed into the role."""
    tagged = pd.read_csv(PACK / "samples/dma_metrics.csv").dropna(subset=["ground_truth_tag"])
    assert len(tagged) == 5
    for _, row in tagged.iterrows():
        db.reset_as_of(engine, (pd.Timestamp(row.ts) + pd.Timedelta(hours=12)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        out = temporal.run(load_state(engine, settings.data_pack))[row.dma_id]
        assert set(out.patterns) & temporal.TAG_TO_PATTERN[row.ground_truth_tag], (row.dma_id, row.ts, out.patterns)


def test_holdout_injection_self_test(engine, settings):
    """Holdout rows are partial: fill the missing fields from that DMA's last known row, then compare patterns."""
    hold = pd.read_csv(PACK / "samples/holdout_injection.csv")
    st = load_state(engine, settings.data_pack)
    for _, h in hold.iterrows():
        last = st.metrics[(st.metrics.dma_id == h.dma_id) & (st.metrics.ts < pd.Timestamp(h.ts))].sort_values("ts").iloc[-1]
        row = {"dma_id": h.dma_id, "ts": h.ts, "night_flow_kl_h": h.night_flow_kl_h, "data_quality_flags": "ok",
               "metered_consumption_kl": last.metered_consumption_kl, "inflow_kl": last.inflow_kl}
        assert ingest_rows(engine, "dma_metrics", [row], "holdout", "holdout_injection.csv").accepted == 1
        db.reset_as_of(engine, (pd.Timestamp(h.ts) + pd.Timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        out = temporal.run(load_state(engine, settings.data_pack))[h.dma_id]
        assert h.ground_truth_tag in temporal.TAG_TO_PATTERN, f"add a mapping for holdout tag {h.ground_truth_tag!r}"
        expected = temporal.TAG_TO_PATTERN[h.ground_truth_tag]
        if expected:
            assert set(out.patterns) & expected, (h.dma_id, h.ts, h.ground_truth_tag, out.patterns)
        else:
            assert not set(out.patterns) & LOSS, (h.dma_id, h.ts, h.ground_truth_tag, out.patterns)
