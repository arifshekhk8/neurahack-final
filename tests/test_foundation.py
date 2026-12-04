from sqlalchemy import inspect

from nrw import db, faults
from nrw.contracts import QueueItem, QueueResult

EXPECTED_TABLES = {"dma_master", "dma_metrics", "citizen_reports", "work_orders", "wo_history", "pressure_events",
                   "sensors", "critical_sites", "crews", "landmarks", "cases", "case_audit", "ingest_rejections", "state"}


def make(settings):
    engine = db.make_engine(settings.database_url)
    db.init_schema(engine, settings.baseline_as_of)
    return engine


def test_schema_creates_all_tables(settings):
    engine = make(settings)
    assert EXPECTED_TABLES <= set(inspect(engine).get_table_names())


def test_as_of_starts_at_baseline_and_moves_forward_only(settings):
    engine = make(settings)
    assert db.get_as_of(engine) == "2025-12-01T16:30:00Z"
    assert db.set_as_of(engine, "2025-12-01T18:00:00Z") == "2025-12-01T18:00:00Z"
    assert db.set_as_of(engine, "2025-12-01T10:00:00Z") == "2025-12-01T18:00:00Z"
    assert db.get_as_of(engine) == "2025-12-01T18:00:00Z"


def test_reset_clock_can_go_back_to_baseline(settings):
    engine = make(settings)
    db.set_as_of(engine, "2025-12-03T00:00:00Z")
    db.reset_as_of(engine, "2025-12-01T16:30:00Z")
    assert db.get_as_of(engine) == "2025-12-01T16:30:00Z"


def test_upsert_is_idempotent(settings):
    engine = make(settings)
    row = {"dma_id": "DMA-GUL-014", "name": "x", "zone_code": "GUL", "centroid_lat": 1.0, "centroid_lon": 2.0,
           "population_est": 1, "pipe_km_est": 1.0, "parent_dma_id": None}
    db.upsert(engine, "dma_master", [row], ["dma_id"])
    db.upsert(engine, "dma_master", [{**row, "name": "y"}], ["dma_id"])
    with engine.connect() as c:
        rows = c.exec_driver_sql("select name from dma_master").fetchall()
    assert [r[0] for r in rows] == ["y"]


def test_queue_item_contract_round_trips(queue_sample):
    item = QueueItem(**queue_sample["items"][1])
    assert QueueItem(**item.model_dump()) == item
    assert isinstance(item.factors["temporal"], float)
    assert QueueResult(**queue_sample).items[0].dma_id == "DMA-MDP-007"


def test_fault_switches_live_in_memory():
    faults.set_fault("reports", True)
    assert "reports" in faults.active()
    faults.set_fault("reports", False)
    assert "reports" not in faults.active()
