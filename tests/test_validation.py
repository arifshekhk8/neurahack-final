"""Task 16: synthetic validation set (never loaded into the live store) and the validation report."""
import pytest

from nrw import validation


@pytest.fixture(scope="module")
def data():
    return validation.generate_validation_set(seed=7)


@pytest.fixture(scope="module")
def report():
    return validation.main(write=False, seed=7)


def test_validation_set_labels(data):
    metrics, reports, labels = data
    counts = labels.event_type.value_counts()
    for event in ("leak", "billing_batch", "heat_surge", "report_flood"):
        assert counts.get(event, 0) >= 5, (event, counts.to_dict())
    assert metrics.dma_id.nunique() == 24 and metrics.groupby("dma_id").size().eq(60).all()
    assert set(metrics.source) == {"generated", "validation"}
    assert not metrics.dma_id.str.startswith("DMA-GUL").any()   # separate from the real pack
    assert (metrics.night_flow_kl_h < metrics.inflow_kl / 24).all()
    assert len(reports) > 0


def test_billing_label_without_flag_exists(data):
    metrics, _, labels = data
    billing_days = labels[labels.event_type == "billing_batch"]
    rows = metrics.merge(billing_days, left_on=["dma_id", "ts"], right_on=["dma_id", "day"])
    assert (rows.data_quality_flags == "ok").any() and (rows.data_quality_flags == "billing_batch").any()


def _rates(d, path=""):
    for k, v in d.items():
        if isinstance(v, dict):
            yield from _rates(v, f"{path}{k}.")
        elif any(w in k for w in ("precision", "recall", "rate", "f1")) and v is not None:
            yield f"{path}{k}", v


def test_report_structure(report):
    assert {"temporal", "reports", "fusion", "counts"} <= set(report)
    rates = dict(_rates(report))
    assert rates and all(0.0 <= v <= 1.0 for v in rates.values()), rates


def test_spec_floors(report):
    """Floors from the spec, fixed before the first run: artifacts and heat are never called leaks,
    report floods without a leak go verification-first, and most leak days are caught."""
    t = report["temporal"]
    assert t["false_leak_on_billing_days"] == 0 and t["false_leak_on_heat_days"] == 0
    assert t["leak"]["recall"] >= 0.6
    assert report["reports"]["r1_rate_no_leak_floods"] >= 0.75
