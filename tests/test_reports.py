import pytest
from conftest import PACK

from nrw import db
from nrw.ingest.loaders import ingest_rows, read_rows
from nrw.roles import reports
from nrw.state import load_state


@pytest.fixture
def state_b(engine, settings):
    ingest_rows(engine, "citizen_reports", read_rows(PACK / "scenarios/scenario_b_report_flood/citizen_reports_burst.csv"),
                "scenario_B", "citizen_reports_burst.csv")
    db.set_as_of(engine, "2025-12-01T18:00:00Z")
    return load_state(engine, settings.data_pack)


def ev(out, field):
    return next(e for e in out.evidence if e.field == field)


def test_bangla_digits():
    assert "27" in reports.normalise_text("ধানমন্ডি ২৭-এ পানি নেই")


def test_language_fix():
    assert reports.detect_language("Mirpur 10 e shower e pani kom") == "banglish"
    assert reports.detect_language("Dhanmondi road e matro trickle") == "banglish"
    assert reports.detect_language("বেড়িবাধে পানি আসে না পুরো রাত") == "bn"
    assert reports.detect_language("low pressure dhanmondi") == "en"


def test_resolve_dma(state):
    lm, dm, poly = state.landmarks, state.dma_master, state.polygons
    assert reports.resolve_dma({"text": "low pressure dhanmondi", "landmark": None, "dma_id_hint": None}, lm, dm, poly) \
        == ("DMA-DHN-003", "landmark")
    assert reports.resolve_dma({"text": "Mirpur e pani nai", "landmark": None, "dma_id_hint": None}, lm, dm, poly) \
        == (None, "ambiguous_location")
    assert reports.resolve_dma({"text": "ধানমন্ডি ২৭-এ পানি নেই", "landmark": None, "dma_id_hint": None}, lm, dm, poly) \
        == ("DMA-DHN-003", "landmark")
    assert reports.resolve_dma({"text": "pani nai", "landmark": None, "dma_id_hint": None, "lat": 23.8070, "lon": 90.3685},
                               lm, dm, poly) == ("DMA-MDP-007", "geo")


def test_issue_types_and_negation():
    assert reports.issue_type("ধানমন্ডি ২৭ জলাবদ্ধতা না পানি নেই") == "no_water"
    assert reports.issue_type("মোহাম্মদপুর বেড়িবাধে পানির চাপ খুব কম") == "low_pressure"
    assert reports.issue_type("WASA line dry Dhanmondi 27") == "no_water"
    assert reports.issue_type("help dhanmondi water") == "other"


def test_gul_baseline_reports(state):
    out = reports.run(state)["DMA-GUL-014"]
    assert ev(out, "unique_complaints").value == 2
    assert "3 reports" in ev(out, "unique_complaints").label


def test_scenario_b_clusters(state_b):
    out = reports.run(state_b)["DMA-DHN-003"]
    uniq = ev(out, "unique_complaints")
    assert 2 <= uniq.value <= 5 and "10 reports" in uniq.label and "8 of 10" in uniq.label
    assert out.confidence <= 0.5 and out.score >= 0.5
    assert "viral_repetition" in out.patterns


def test_enrich_marks_corrected_language(state):
    df = reports.enrich(state).set_index("report_id")
    assert df.loc["RPT-1010", "language_detected"] == "banglish" and df.loc["RPT-1010", "language"] == "en"
    assert df.loc["RPT-1003", "dma_resolved"] == "DMA-GUL-014"
