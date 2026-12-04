import pytest

from nrw import db
from nrw.roles import hydraulic
from nrw.state import load_state


@pytest.fixture
def state_c(engine, settings):
    """Baseline with Scenario C's sensor statuses written directly (Task 10 adds the real replay)."""
    db.upsert(engine, "sensors", [
        {"sensor_id": "SNS-GUL-14A", "dma_id": "DMA-GUL-014", "feed_status": "stale", "last_live_at": "2025-12-01T14:32:00Z"},
        {"sensor_id": "SNS-MDP-07B", "dma_id": "DMA-MDP-007", "feed_status": "offline", "last_live_at": "2025-12-01T10:05:00Z"},
        {"sensor_id": "SNS-DHN-03", "dma_id": "DMA-DHN-003", "feed_status": "live", "last_live_at": "2025-12-01T18:00:00Z"},
    ], ["sensor_id"])
    db.set_as_of(engine, "2025-12-01T18:00:00Z")
    return load_state(engine, settings.data_pack)


def test_gul_pressure_and_old_wo(state):
    out = hydraulic.run(state)["DMA-GUL-014"]
    assert out.score >= 0.4
    labels = " ".join(e.label for e in out.evidence)
    assert "PE-4401" in labels
    wo = next(e for e in out.evidence if "WO-8831" in e.label)
    assert 13.0 <= wo.value <= 14.0


def test_stale_sensor_freezes_view(state_c):
    out = hydraulic.run(state_c)["DMA-GUL-014"]
    assert out.status == "degraded" and out.confidence == 0.5
    assert out.frozen_since == "2025-12-01T14:32:00Z"
    assert any("14:32" in n and "20:32" in n for n in out.notes)


def test_offline_sensor(state_c):
    out = hydraulic.run(state_c)["DMA-MDP-007"]
    assert out.confidence == 0.3 and any("10:05" in n for n in out.notes)


def test_live_sensor_unaffected(state_c):
    out = hydraulic.run(state_c)["DMA-DHN-003"]
    assert out.status == "ok" and out.confidence == 0.85 and out.frozen_since is None


def test_freshness_uses_as_of_not_wall_clock(state):
    """The data is from 2025; with the replay clock nothing is stale even though the wall clock says 2026."""
    assert all(o.status == "ok" for o in hydraulic.run(state).values())


def test_events_after_last_live_are_ignored(state_c, engine, settings):
    db.upsert(engine, "pressure_events", [{"event_id": "PE-X", "dma_id": "DMA-GUL-014", "ts_start": "2025-12-01T15:00:00Z",
                                           "ts_end": None, "severity": "high", "pressure_kpa": 90, "sensor_id": "SNS-GUL-14A",
                                           "feed_status": "live", "source": "test"}], ["event_id"])
    out = hydraulic.run(load_state(engine, settings.data_pack))["DMA-GUL-014"]
    assert "PE-X" not in " ".join(e.label for e in out.evidence)
