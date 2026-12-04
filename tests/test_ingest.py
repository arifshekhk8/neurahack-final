from conftest import PACK, count

from nrw.ingest.loaders import ingest_rows, normalise, read_rows
from nrw.state import load_state


def test_invalid_ingest_rejects_all_six_with_named_reasons(engine):
    rep = ingest_rows(engine, "dma_metrics", read_rows(PACK / "samples/invalid_ingest.csv"), "upload", "invalid_ingest.csv")
    assert rep.accepted == 0 and rep.rejected == 6
    assert {r.reason for r in rep.rejections} == {"negative_value", "bad_timestamp", "unknown_dma", "unknown_flag",
                                                  "not_a_number", "missing_dma_id"}
    assert count(engine, "ingest_rejections") == 6


def test_baseline_counts(engine):
    assert count(engine, "dma_master") == 8
    assert count(engine, "dma_metrics", "where source = 'original'") == 17
    assert count(engine, "citizen_reports") == 5
    assert count(engine, "work_orders") == 4
    assert count(engine, "pressure_events") == 3
    assert count(engine, "sensors") == 3
    assert count(engine, "critical_sites") == 5
    assert count(engine, "crews") == 5
    assert count(engine, "landmarks") == 8
    assert count(engine, "ingest_rejections") == 0


def test_flags_split_and_null_literal(engine, settings):
    row = normalise("dma_metrics", {"dma_id": "DMA-GUL-014", "ts": "2025-12-01T18:00:00Z", "metered_consumption_kl": "1",
                                    "night_flow_kl_h": "2", "inflow_kl": "", "data_quality_flags": "stale|estimated"})
    assert row["data_quality_flags"] == ["stale", "estimated"] and row["inflow_kl"] is None
    wo = load_state(engine, settings.data_pack).work_orders.set_index("wo_id")
    assert wo.loc["WO-9100", "assignee_role"] is None


def test_reingest_is_idempotent(engine):
    ingest_rows(engine, "dma_metrics", read_rows(PACK / "samples/dma_metrics.csv"), "original", "dma_metrics.csv")
    assert count(engine, "dma_metrics", "where source = 'original'") == 17


def test_state_drops_ground_truth_and_parses_flags(engine, settings):
    st = load_state(engine, settings.data_pack)
    assert "ground_truth_tag" not in st.metrics.columns
    dhn = st.metrics[(st.metrics.dma_id == "DMA-DHN-003") & (st.metrics.source == "original")].sort_values("ts")
    assert dhn.iloc[2]["flags"] == ["billing_batch"]
    assert str(st.as_of) == "2025-12-01 16:30:00+00:00"
    assert set(st.polygons) == {"DMA-GUL-014", "DMA-MDP-007"}


def test_unreadable_input_raises_value_error(tmp_path):
    import pytest
    empty = tmp_path / "e.csv"
    empty.write_text("")
    bad = tmp_path / "b.csv"
    bad.write_bytes(b"\xff\xfe\x00bad")
    for p in (empty, bad):
        with pytest.raises(ValueError):
            read_rows(p)
