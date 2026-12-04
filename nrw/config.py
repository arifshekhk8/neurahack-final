"""Settings read from the environment (Task 1). Paths, replay clock start, seeds, LLM switch. See ARCHITECTURE.md §3."""
from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    data_pack: Path
    runtime: Path
    database_url: str
    history_csv: Path
    baseline_as_of: str
    history_days: int
    seed: int
    llm_enabled: bool
    llm_model: str


def get_settings(**overrides) -> Settings:
    """Build settings from env vars (and .env if present, never overriding real env vars); keyword overrides win."""
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env", override=False)
    except ImportError:
        pass
    env = os.environ.get
    runtime = Path(overrides.pop("runtime", env("NRW_RUNTIME", ROOT / "data" / "runtime")))
    base = Settings(
        data_pack=Path(env("NRW_DATA_PACK", ROOT / "data" / "Data_Pack")),
        runtime=runtime,
        database_url=env("DATABASE_URL", f"sqlite:///{runtime / 'nrw.db'}"),
        history_csv=Path(env("NRW_HISTORY_CSV", ROOT / "data" / "generated" / "dma_metrics_history.csv")),
        baseline_as_of=env("NRW_BASELINE_AS_OF", "2025-12-01T16:30:00Z"),
        history_days=int(env("NRW_HISTORY_DAYS", "42")),
        seed=int(env("NRW_SEED", "42")),
        llm_enabled=env("NRW_LLM_ENABLED", "1") == "1",
        llm_model=env("NRW_LLM_MODEL", "claude-haiku-5-5"),
    )
    return replace(base, **overrides)
