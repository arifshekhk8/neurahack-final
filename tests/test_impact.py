from nrw import POLICY_VERSION, MODEL_VERSION
from nrw.contracts import QueueItem
from nrw.roles import impact


def ev(out, field):
    return next(e for e in out.evidence if e.field == field)


def make_item(rank, dma, patterns, confidence=0.8, rules=()):
    return QueueItem(rank=rank, dma_id=dma, dma_name=dma, priority=50.0, confidence=confidence,
                     confidence_band="high" if confidence >= 0.75 else "medium" if confidence >= 0.5 else "low",
                     review_required=confidence < 0.6, patterns=list(patterns), rules_fired=list(rules),
                     policy_version=POLICY_VERSION, model_version=MODEL_VERSION)


def test_impact_sites(state):
    out = impact.run(state)
    assert ev(out["DMA-JTR-002"], "critical_sites_score").value == 1.0
    assert ev(out["DMA-GUL-014"], "critical_sites_score").value >= 0.9
    assert ev(out["DMA-UTT-011"], "critical_sites_score").value == 0.0
    assert out["DMA-GUL-014"].score > out["DMA-UTT-011"].score


def test_crew_plan_gives_only_two_acoustic_slots(state):
    items = [make_item(1, "DMA-MDP-007", ["physical_loss_suspected"]),
             make_item(2, "DMA-GUL-014", ["physical_loss_suspected"]),
             make_item(3, "DMA-JTR-002", ["physical_loss_suspected"]),
             make_item(4, "DMA-DHN-003", ["report_cluster"], confidence=0.4, rules=["R1_reports_without_hydraulic"])]
    planned, lines = impact.plan_crews(items, state, {})
    by = {i.dma_id: i.crew_plan for i in planned}
    assert by["DMA-MDP-007"].startswith("CREW-N1") and "slot 1/2" in by["DMA-MDP-007"]
    assert by["DMA-GUL-014"].startswith("CREW-N1") and "slot 2/2" in by["DMA-GUL-014"]
    assert not by["DMA-JTR-002"].startswith("CREW-N1")
    assert not by["DMA-DHN-003"].startswith("CREW-N1") and "verify" in by["DMA-DHN-003"].lower()
    assert all(p.endswith("awaiting human assignment") for p in by.values() if p)
    suggested = [l for l in lines if "->" in l]
    assert len(suggested) == 2 and all(l.startswith("CREW-N1") for l in suggested)


def test_open_cases_use_up_capacity(state):
    items = [make_item(1, "DMA-MDP-007", ["physical_loss_suspected"]), make_item(2, "DMA-GUL-014", ["physical_loss_suspected"])]
    planned, _ = impact.plan_crews(items, state, {"CREW-N1": 1})
    assert sum(1 for i in planned if i.crew_plan and i.crew_plan.startswith("CREW-N1")) == 1


def test_no_crew_after_shift(state_at):
    st = state_at("2025-12-03T00:00:00Z")
    planned, lines = impact.plan_crews([make_item(1, "DMA-MDP-007", ["physical_loss_suspected"])], st, {})
    assert not planned[0].crew_plan.startswith("CREW-N1")
    assert any("no crew on shift" in l.lower() for l in lines)


def test_crew_plan_respects_assigned_and_handled_cases(state):
    items = [make_item(1, "DMA-GUL-014", ["physical_loss_suspected"]), make_item(2, "DMA-MDP-007", ["physical_loss_suspected"])]
    assigned = {"DMA-GUL-014": {"case_id": "CASE-DMA-GUL-014-1", "status": "assigned", "crew_id": "CREW-N1", "handled": False}}
    planned, lines = impact.plan_crews(items, state, {"CREW-N1": 1}, assigned)
    by = {i.dma_id: i.crew_plan for i in planned}
    assert by["DMA-GUL-014"].startswith("Assigned to CREW-N1") and "slot 2/2" in by["DMA-MDP-007"]
    assert any("assigned by a coordinator" in l for l in lines)
    handled = {"DMA-GUL-014": {"case_id": "CASE-DMA-GUL-014-1", "status": "closed", "crew_id": "CREW-N1",
                               "handled": True, "outcome": "Leak found and repaired"}}
    planned, _ = impact.plan_crews(items, state, {}, handled)
    by = {i.dma_id: i.crew_plan for i in planned}
    assert by["DMA-GUL-014"].startswith("Handled") and "slot 1/2" in by["DMA-MDP-007"]
