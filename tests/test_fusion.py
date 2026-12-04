import pytest
from conftest import item

from nrw import faults, fusion
from nrw.state import load_state


@pytest.fixture(autouse=True)
def clear_faults():
    yield
    for t in faults.TARGETS:
        faults.set_fault(t, False)


def test_baseline_top2(result):
    assert {result.items[0].dma_id, result.items[1].dma_id} == {"DMA-MDP-007", "DMA-GUL-014"}
    assert [i.rank for i in result.items] == list(range(1, 9))


def test_factors_sum_to_priority(result):
    for it in result.items:
        assert abs(sum(it.factors.values()) - it.priority) < 0.01, (it.dma_id, it.factors, it.priority)
        assert 0 <= it.priority <= 100


def test_review_required_rule(result):
    for it in result.items:
        if it.confidence < 0.6:
            assert it.review_required and "R7_low_confidence" in it.rules_fired


@pytest.mark.parametrize("role", ["temporal", "reports"])
def test_role_down_r6(engine, settings, role):
    before = item(fusion.run_pipeline(load_state(engine, settings.data_pack)), "DMA-GUL-014")
    faults.set_fault(role, True)
    res = fusion.run_pipeline(load_state(engine, settings.data_pack))
    for it in res.items:
        assert f"gap: {role} role unavailable" in " | ".join(it.caveats)
        assert "R6_role_down" in it.rules_fired and it.review_required
    assert item(res, "DMA-GUL-014").confidence < before.confidence


def test_fallback_when_fusion_raises(monkeypatch, state):
    def boom(*a, **k):
        raise RuntimeError("fusion crashed")
    monkeypatch.setattr(fusion, "fuse", boom)
    res = fusion.run_pipeline(state)
    assert res.fallback and len(res.items) == 8
    assert all(i.review_required and i.fallback for i in res.items)


def test_fusion_fault_switch_uses_fallback(engine, settings):
    faults.set_fault("fusion", True)
    assert fusion.run_pipeline(load_state(engine, settings.data_pack)).fallback


def test_versions(result):
    assert result.policy_version == "fusion-policy-1.0" and result.model_version == "roles-1.0"
    assert all(i.policy_version == "fusion-policy-1.0" for i in result.items)


def test_crew_plan_baseline(result):
    planned = [i for i in result.items if i.crew_plan and i.crew_plan.startswith("CREW-N1")]
    assert {i.dma_id for i in planned} == {"DMA-MDP-007", "DMA-GUL-014"}
    assert all(i.crew_plan.endswith("awaiting human assignment") for i in result.items if i.crew_plan)
    suggested = " ".join(l for l in result.crew_plan if "->" in l)
    for other in ("CREW-N2", "CREW-D1", "CREW-D2", "CREW-D3"):
        assert other not in suggested
