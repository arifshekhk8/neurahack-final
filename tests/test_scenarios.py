"""Acceptance tests: one per row of ARCHITECTURE §7, with its exact values."""
import pytest
from conftest import count, item

from nrw import cases, db
from nrw.fusion import run_pipeline
from nrw.ingest import scenarios
from nrw.state import load_state


def run(engine, settings):
    res = run_pipeline(load_state(engine, settings.data_pack))
    cases.sync_cases(engine, res.items)
    return res


def top2(res):
    return {res.items[0].dma_id, res.items[1].dma_id}


def test_scenario_a_billing_not_leak(engine, settings):
    before = item(run(engine, settings), "DMA-JTR-002").rank
    scenarios.replay(engine, "A", settings)
    res = run(engine, settings)
    jtr = item(res, "DMA-JTR-002")
    assert res.as_of == "2025-12-02T00:00:00Z"
    assert "billing_artifact" in jtr.patterns and "physical_loss_suspected" not in jtr.patterns
    assert jtr.roles["temporal"].score < 0.3 and "R2_billing_artifact" in jtr.rules_fired
    alt = " ".join(jtr.alternatives)
    assert "462" in alt and "-150" in alt
    assert jtr.rank >= before and jtr.next_step.startswith("Meter/billing data review")


def test_scenario_b_report_flood(engine, settings):
    scenarios.replay(engine, "B", settings)
    res = run(engine, settings)
    dhn = item(res, "DMA-DHN-003")
    assert res.as_of == "2025-12-01T18:00:00Z"
    assert dhn.review_required and dhn.confidence_band == "low"
    assert "R1_reports_without_hydraulic" in dhn.rules_fired and "(3 unique complaints)" in " ".join(dhn.conflicts)
    assert dhn.next_step.startswith("Verify")
    assert not (dhn.crew_plan or "").startswith("CREW-N1")
    assert top2(res) == {"DMA-MDP-007", "DMA-GUL-014"}


def test_scenario_c_stale_pressure(engine, settings):
    scenarios.replay(engine, "C", settings)
    res = run(engine, settings)
    gul, mdp, dhn = (item(res, d) for d in ("DMA-GUL-014", "DMA-MDP-007", "DMA-DHN-003"))
    assert res.global_ingest_status == "degraded" and res.as_of == "2025-12-01T18:00:00Z"
    assert gul.confidence <= 0.60 and gul.frozen_since == "2025-12-01T14:32:00Z" and "14:32" in " ".join(gul.caveats)
    assert mdp.confidence <= 0.45 and "10:05" in " ".join(mdp.caveats)
    assert gul.review_required and mdp.review_required and "R3_stale_feed" in gul.rules_fired
    assert "stale" not in " ".join(dhn.caveats).lower()
    with engine.connect() as c:
        row = c.exec_driver_sql("select night_flow_kl_h, obs_ts, flags, flags_applied_at from dma_metrics where dma_id = "
                                "'DMA-GUL-014' order by ts desc limit 1").mappings().one()
    assert row["night_flow_kl_h"] == 21.5 and row["obs_ts"] == "2025-12-01T00:00:00Z"
    assert {"stale", "estimated"} <= set(eval(row["flags"])) and row["flags_applied_at"] == "2025-12-01T18:00:00Z"


def test_scenario_d_multi_cause(engine, settings):
    scenarios.replay(engine, "D", settings)
    mdp = item(run(engine, settings), "DMA-MDP-007")
    assert {"physical_loss_suspected", "demand_surge"} <= set(mdp.patterns)
    assert "R4_demand_plus_leak" in mdp.rules_fired
    assert "heat demand" in " ".join(mdp.alternatives)


def test_scenario_e_case_closure(engine, settings):
    before = item(run(engine, settings), "DMA-GUL-014").rank
    scenarios.replay(engine, "E", settings)
    res = run(engine, settings)
    gul = item(res, "DMA-GUL-014")
    case = cases.get_case(engine, "CASE-DMA-GUL-014-1")
    assert case["status"] == "closed" and case["audit"][-1]["actor"] == "system:wo_update WO-8831"
    assert gul.rank > before and gul.roles["temporal"].score < 0.3
    assert "R8_resolved" in gul.rules_fired and gul.next_step.startswith("Monitor")


def test_replay_twice_is_idempotent(engine, settings):
    scenarios.replay(engine, "B", settings)
    n, t = count(engine, "citizen_reports"), db.get_as_of(engine)
    scenarios.replay(engine, "B", settings)
    assert count(engine, "citizen_reports") == n and db.get_as_of(engine) == t


def _snapshot(engine, settings):
    return [(i.dma_id, i.rank, i.review_required, i.confidence) for i in run(engine, settings).items]


def test_c_then_b_same_result_as_b_then_c(engine, settings):
    scenarios.reset(engine, settings)
    scenarios.replay(engine, "B", settings)
    scenarios.replay(engine, "C", settings)
    bc = _snapshot(engine, settings)
    scenarios.reset(engine, settings)
    scenarios.replay(engine, "C", settings)
    scenarios.replay(engine, "B", settings)
    assert _snapshot(engine, settings) == bc


def test_reset_restores_baseline(engine, settings):
    base = _snapshot(engine, settings)
    for s in "ABCDE":
        scenarios.replay(engine, s, settings)
    scenarios.reset(engine, settings)
    assert db.get_as_of(engine) == settings.baseline_as_of and db.get_global_status(engine) == "ok"
    assert _snapshot(engine, settings) == base
    assert count(engine, "cases") == len([1 for _ in cases.list_cases(engine)])


def test_unknown_scenario(engine, settings):
    with pytest.raises(KeyError):
        scenarios.replay(engine, "Z", settings)
