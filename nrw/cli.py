"""CLI: python -m nrw.cli load | replay <A-E> | reset | queue | status (Task 11).

Works directly on the database named by DATABASE_URL. If the API is running (API_URL, default
http://localhost:8000) it is asked to refresh its cached queue afterwards.
Inside Docker: docker compose exec api python -m nrw.cli replay B
"""
from __future__ import annotations

import argparse
import os
import sys

from sqlalchemy import text

from nrw import db
from nrw.config import get_settings


def _engine(settings):
    engine = db.make_engine(settings.database_url, retries=3, wait_s=1.0)
    db.init_schema(engine, settings.baseline_as_of)
    return engine


def _ensure_loaded(engine, settings) -> None:
    from nrw.ingest.loaders import load_baseline
    with engine.connect() as c:
        if c.execute(text("select count(*) from dma_master")).scalar_one() == 0:
            if not settings.history_csv.exists():
                from nrw.datagen import write_history
                write_history(settings)
            load_baseline(engine, settings)


def _ping_api() -> None:
    try:
        import requests
        requests.post(os.environ.get("API_URL", "http://localhost:8000") + "/api/refresh", timeout=2)
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m nrw.cli", description="Water-loss command platform CLI")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("load", help="create the schema and load the baseline (if empty)")
    r = sub.add_parser("replay", help="replay a scenario bundle")
    r.add_argument("scenario", help="A, B, C, D or E")
    sub.add_parser("reset", help="back to the baseline")
    sub.add_parser("queue", help="print the ranked queue")
    sub.add_parser("status", help="print the replay clock and ingest status")
    a = p.parse_args(argv)
    settings = get_settings()
    try:
        engine = _engine(settings)
        _ensure_loaded(engine, settings)
        if a.cmd == "replay":
            from nrw.ingest import scenarios
            reps = scenarios.replay(engine, a.scenario, settings)
            print(f"Replayed {a.scenario.upper()}: as_of {db.get_as_of(engine)}; "
                  + "; ".join(f"{x.entity}: {x.accepted} accepted, {x.rejected} rejected" for x in reps))
            _ping_api()
        elif a.cmd == "reset":
            from nrw.ingest import scenarios
            scenarios.reset(engine, settings)
            print(f"Reset to baseline: as_of {db.get_as_of(engine)}")
            _ping_api()
        elif a.cmd == "queue":
            from nrw.fusion import run_pipeline
            from nrw.state import load_state
            res = run_pipeline(load_state(engine, settings.data_pack))
            print(f"as_of {res.as_of} | ingest {res.global_ingest_status} | {res.policy_version}")
            for i in res.items:
                print(f"#{i.rank} {i.dma_id:12} priority {i.priority:6.2f} | confidence {i.confidence:.2f} "
                      f"({i.confidence_band}){' | REVIEW' if i.review_required else ''} | {i.next_step}")
        elif a.cmd in ("status", "load"):
            print(f"as_of {db.get_as_of(engine)} | global_ingest_status {db.get_global_status(engine)}")
    except KeyError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
