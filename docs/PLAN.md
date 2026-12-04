# Water Loss & Leak Prioritization Command Platform: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task by task. Steps use checkboxes (`- [ ]`) for tracking. Read [ARCHITECTURE.md](ARCHITECTURE.md) first: it holds every formula, threshold and contract this plan refers to by section (§).

**Goal:** a deployed, observable operator platform that ingests the Data_Pack, runs four intelligence roles, fuses them into a ranked investigation queue with confidence and `review_required`, supports human-owned cases with audit, and replays scenarios A–E correctly (B and C live).

**Architecture:** Python package `nrw/` (FastAPI + PostgreSQL via SQLAlchemy + pandas/scikit-learn; SQLite only for fast local tests) holds ingest, roles, fusion, cases and explanations. Streamlit `ui/` talks only to the API. Docker Compose runs api + ui + Postgres + Prometheus. A replay clock (`as_of`) drives all freshness logic.

**Tech stack:** Python 3.11, FastAPI, Uvicorn, Pydantic, SQLAlchemy 2 (Core), PostgreSQL 16 (psycopg 3), SQLite (tests), jsonschema, pandas, numpy, scikit-learn, scipy, prometheus-client, Streamlit, Anthropic SDK (optional wording), pytest, Locust, Docker Compose, Prometheus.

**Spec:** [docs/problem_statement.pdf](problem_statement.pdf) (organisers), [ARCHITECTURE.md](ARCHITECTURE.md) (our design), [PROBLEM.md](PROBLEM.md) (our reading of it).

**Who and when:** owners and checkpoints are in [GAMEPLAN.md](GAMEPLAN.md). Critical path: Tasks 1 → 2 → 3 → 4 → 8 → 11 (thin slice by 12:15).

## Global constraints

- CPU only. Python 3.11. `docker compose up --build` starts everything: API on 8000, UI on 8501, Prometheus on 9090, Postgres inside the compose network only.
- Database access only through SQLAlchemy Core with portable SQL (TEXT timestamps and JSON, REAL, INTEGER; `ON CONFLICT` upserts). Docker runs PostgreSQL 16; tests run on SQLite unless `NRW_TEST_DATABASE_URL` is set (CI sets it to Postgres).
- All timestamps are UTC ISO-8601 with `Z`. Show Bangladesh local time (UTC+6) next to them in the UI and the cards.
- Freshness and shift checks use the replay clock `as_of`, **never** `datetime.now()`.
- Original Data_Pack rows are never changed. Generated rows carry `source="generated"`, scenario rows `source="scenario_<ID>"`.
- `ground_truth_tag` and `holdout_injection.csv` are for tests and validation only. Roles and fusion never see them (`load_state` drops the column).
- The system never assigns a case or dispatches a crew. Crew lines end with "suggested, awaiting human assignment".
- Wording: "suspected loss", "needs verification", "unusual pattern". Banned in generated text: theft, illegal, fraud, stolen, culprit, confirmed leak.
- LLM text must pass the number guard (ARCHITECTURE §12) and is labelled "AI wording from evidence fields". Otherwise use the template.
- No secret in code or logs; keys only from `.env`. `redact()` every report text before logging.
- `policy_version` (`fusion-policy-1.0`) and `model_version` (`roles-1.0`) appear in `/health` and `/api/queue`.
- Local runs: `OMP_NUM_THREADS=4 nice -n 10`. Tests: `.venv/bin/python -m pytest -q`.
- Commits: small, imperative subject, no AI-attribution lines; `git pull --rebase` before `git push`.

## Review focus

The five things a judge or operator is most likely to hit that the main tests don't cover. Each has a test in the owning task.

1. **The judge clicks "Replay B" twice, or runs C before B.** Nothing is duplicated and the clock never goes backwards. → Task 10 `test_replay_twice_is_idempotent`, `test_c_then_b_same_result_as_b_then_c`.
2. **The laptop clock says 2026 but the data is from 2025.** The baseline must not look stale. → Task 5 `test_freshness_uses_as_of_not_wall_clock`.
3. **No API key, or no internet, during the demo.** Everything works on templates and `/health` says `llm: disabled`. → Task 12 `test_no_key_uses_template`.
4. **A malformed upload** (empty file, wrong columns, non-UTF-8 bytes). Clear 400 with a reason, no crash, rejection logged. → Task 11 `test_upload_empty_wrong_columns_non_utf8`.
5. **Two operators act on the same case, or someone acts on a closed case.** 409, audit unchanged. → Task 9 `test_action_on_closed_case_is_refused`.

---

### Task 1: Foundation (config, store, contracts, world state)
**Owner:** Arif · **Timebox:** 25 min

**Files:** fill `nrw/config.py`, `nrw/db.py`, `nrw/contracts.py`, `nrw/state.py`. Create `tests/conftest.py`, `tests/test_foundation.py`.

**Interfaces (produces):**
- `config.Settings` (dataclass): `data_pack: Path, runtime: Path, database_url: str, history_csv: Path, baseline_as_of: str, history_days: int, seed: int, llm_enabled: bool, llm_model: str`. `config.get_settings(**overrides) -> Settings` reads the environment variables in ARCHITECTURE §3 (`DATABASE_URL` defaults to `sqlite:///data/runtime/nrw.db`).
- `db.make_engine(url: str) -> sqlalchemy.Engine` (`pool_pre_ping=True`; on start, retry the first connection 5 times, 2 s apart), `db.metadata` (SQLAlchemy Core `Table`s of §4, portable types only), `db.init_schema(engine) -> None` (`metadata.create_all`), `db.get_as_of(engine) -> str`, `db.set_as_of(engine, ts: str) -> str` (forward only, returns the effective value), `db.set_global_status(engine, status: str)`, `db.upsert(engine, table: str, rows: list[dict], keys: list[str]) -> int` (`INSERT ... ON CONFLICT (keys) DO UPDATE`, the same SQL on Postgres and SQLite).
- `faults.set_fault(target: str, down: bool) -> None`, `faults.active() -> set[str]`, `faults.TARGETS = ("temporal", "hydraulic", "reports", "impact", "fusion", "llm", "db")`. Kept in process memory so they work while the DB is down.
- `contracts`: `Evidence, RoleOutput, QueueItem, QueueResult, Rejection, IngestReport`, exactly as in §6.
- `state.WorldState` (dataclass): `as_of: pd.Timestamp, global_ingest_status: str, faults: set[str]`, DataFrames `dma_master, metrics, reports, work_orders, pressure_events, sensors, critical_sites, crews, landmarks`, `polygons: dict[str, list[tuple[float, float]]]`. `state.load_state(engine, pack_dir: Path) -> WorldState` (reads with `pd.read_sql` on the engine, takes `faults.active()`), with `ground_truth_tag` dropped from `metrics`.
- `tests/conftest.py` fixtures: `settings` (tmp runtime; `database_url = os.environ.get("NRW_TEST_DATABASE_URL", f"sqlite:///{tmp_path}/t.db")`, so CI can run the same tests on Postgres), `engine` (schema + baseline loaded, from Task 2), `state` (`load_state` at the baseline clock), `state_at` (factory: `state_at("2025-11-30T12:00:00Z") -> WorldState` with `as_of` set), `result` (pipeline output, from Task 8), helper `item(result, dma_id) -> QueueItem`.

- [ ] **Step 1: Write the failing tests**
```python
def test_schema_creates_all_tables(settings):          # set(tables) >= {"dma_master","dma_metrics","citizen_reports","work_orders",
    ...                                                  #   "wo_history","pressure_events","sensors","critical_sites","crews","landmarks",
                                                         #   "cases","case_audit","ingest_rejections","state"}
def test_as_of_moves_forward_only(settings):            # set_as_of("2025-12-01T18:00:00Z"); set_as_of("2025-12-01T10:00:00Z") == "2025-12-01T18:00:00Z"
def test_queue_item_contract_round_trips():             # QueueItem(**example).model_dump() round-trips; factors is dict[str, float]
```
- [ ] **Step 2:** `pytest tests/test_foundation.py -q` → FAIL (names not defined)
- [ ] **Step 3:** implement the interfaces above. The `state` row starts with `as_of = settings.baseline_as_of`, `global_ingest_status="ok"`, `faults=[]`.
- [ ] **Step 4:** `pytest tests/test_foundation.py -q` → PASS
- [ ] **Step 5:** commit `Add store, contracts and world state`

### Task 2: Ingest, validation and baseline load
**Owner:** Arif · **Timebox:** 35 min

**Files:** fill `nrw/ingest/validate.py`, `nrw/ingest/loaders.py`. Test: `tests/test_ingest.py`.

**Interfaces:**
- Consumes: Task 1 `db`, `contracts`.
- Produces: `validate.ENTITIES: dict[str, str]` (entity → schema file name), `validate.validate_rows(entity: str, rows: list[dict], known_dmas: set[str]) -> tuple[list[dict], list[Rejection]]` using the reason codes of §5. `loaders.read_rows(path: Path) -> list[dict]` (CSV or JSON, raises `ValueError` on empty or undecodable input), `loaders.normalise(entity: str, row: dict) -> dict`, `loaders.ingest_rows(engine, entity: str, rows: list[dict], source: str, source_file: str) -> IngestReport` (upsert, rejections logged), `loaders.load_baseline(engine, settings) -> list[IngestReport]` (8 sample files, sensors from pressure events, then `history_csv`).

- [ ] **Step 1: Write the failing tests**
```python
def test_invalid_ingest_rejects_all_six(engine, settings):
    rep = ingest_rows(engine, "dma_metrics", read_rows(PACK/"samples/invalid_ingest.csv"), "upload", "invalid_ingest.csv")
    assert rep.accepted == 0 and rep.rejected == 6
    assert {r.reason for r in rep.rejections} == {"negative_value","bad_timestamp","unknown_dma","unknown_flag","not_a_number","missing_dma_id"}
    assert count(engine, "ingest_rejections") == 6
def test_baseline_counts(engine):          # dma_master 8, original metrics 17, reports 5, work_orders 4, pressure 3, sites 5, crews 5, landmarks 8
def test_flags_split_and_null_literal(engine):  # normalise(...,"stale|estimated") -> ["stale","estimated"]; WO-9100 assignee_role is None
def test_reingest_is_idempotent(engine, settings):  # ingest samples/dma_metrics.csv again -> original metric count still 16
def test_state_drops_ground_truth(engine, settings):  # "ground_truth_tag" not in load_state(engine, PACK).metrics.columns
```
- [ ] **Step 2:** run → FAIL
- [ ] **Step 3:** implement. Validate with `jsonschema.Draft202012Validator` on the schema in `data/Data_Pack/schemas/`, after `normalise`. Business checks happen before the schema check, so the specific reason wins over `schema_violation`.
- [ ] **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add schema-validated ingest with rejection log`

### Task 3: Extended history generator
**Owner:** Arif · **Timebox:** 20 min

**Files:** fill `nrw/datagen.py` (history part). Create `data/generated/dma_metrics_history.csv`. Test: `tests/test_datagen.py`.

**Interfaces:** `generate_history(original: pd.DataFrame, days: int = 42, seed: int = 42) -> pd.DataFrame`; `write_history(settings) -> Path`. Rules in §8.

- [ ] **Step 1: Write the failing tests**
```python
def test_history_window_and_labels():   # GUL: 42 rows, first 2025-10-17, last 2025-11-27; UTT last 2025-11-30; all source=="generated", flags==["ok"]
def test_history_physics():             # all night_flow < inflow/24; per-DMA median(inflow-consumption) within 15% of anchor L0; same seed -> identical frame
def test_originals_unchanged(engine):     # DB rows with source=="original" equal samples/dma_metrics.csv values
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement, then run `python -m nrw.datagen` to write the CSV · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Generate labelled 42-day metric history`

### Task 4: Role 1, temporal / NRW anomaly
**Owner:** Arif · **Timebox:** 40 min

**Files:** fill `nrw/roles/temporal.py`. Test: `tests/test_temporal.py`.

**Interfaces:** `run(state: WorldState) -> dict[str, RoleOutput]` plus `classify_day(row: pd.Series, baseline: pd.DataFrame, prev: pd.Series | None) -> list[str]` (exposed for tests). Patterns, score and confidence as in §9.1. Export `TAG_TO_PATTERN = {"physical_leak_onset": {"physical_loss_suspected", "night_flow_drift"}, "billing_batch_artifact": {"billing_artifact"}, "heat_demand_surge": {"demand_surge"}}`.

- [ ] **Step 1: Write the failing tests**
```python
def test_gul_leak_detected(state):      # score >= 0.6; patterns & {"physical_loss_suspected","night_flow_drift"}; evidence night flow value 21.5, baseline ~18.2 (±0.5)
def test_mdp_leak(state):               # MDP-007 "physical_loss_suspected" in patterns, score >= 0.8
def test_billing_day_is_artifact(state_at):   # as_of 2025-11-30T12:00Z -> DHN patterns contain "billing_artifact", score <= 0.1
def test_quiet_dmas_low(state):         # UTT-011, BRD-005, MOT-012, MDP-019, JTR-002, DHN-003 score < 0.3
def test_ground_truth_agreement(engine, settings):  # each original row with a tag: at that day, patterns & TAG_TO_PATTERN[tag] is non-empty
def test_holdout_injection_self_test(engine, settings):
    # fill missing fields of each holdout row from that DMA's last known row (flags ["ok"], source "holdout"),
    # ingest, run at its ts, and check the patterns against TAG_TO_PATTERN for its ground_truth_tag
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement (CUSUM by hand in numpy; `IsolationForest(random_state=42)` fitted on generated rows) · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add temporal NRW anomaly role`

### Task 5: Role 2, hydraulic / stress
**Owner:** Arif · **Timebox:** 30 min

**Files:** fill `nrw/roles/hydraulic.py`. Test: `tests/test_hydraulic.py`.

**Interfaces:** `run(state: WorldState) -> dict[str, RoleOutput]` per §9.2. Sets `frozen_since`, `status="degraded"` and notes for stale or offline sensors. Uses role 1's demand-surge test through `temporal.classify_day`.

- [ ] **Step 1: Write the failing tests**
```python
def test_gul_pressure_and_old_wo(state):        # score >= 0.4; evidence contains "PE-4401" and WO-8831 age between 13.0 and 14.0 days
def test_stale_sensor_freezes_view(state_c):    # GUL status "degraded", confidence == 0.5, frozen_since == "2025-12-01T14:32:00Z", a note contains "14:32" and "20:32"
def test_offline_sensor(state_c):               # MDP-007 confidence == 0.3, a note contains "10:05"
def test_freshness_uses_as_of_not_wall_clock(state):  # baseline: every DMA status "ok" although the data is from 2025
```
`state_c` = baseline with sensors set as in `scenario_c_stale_pressure/pressure_feed_status.json` and `as_of=2025-12-01T18:00:00Z` (a direct DB write is fine here; Task 10 adds the real replay).
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add hydraulic stress role with frozen view`

### Task 6: Role 3, citizen reports NLP
**Owner:** Arif (second agent session, runs in parallel with Tasks 4–5) · **Timebox:** 45 min

**Files:** fill `nrw/roles/reports.py`. Test: `tests/test_reports.py`.

**Interfaces:** `normalise_text(s: str) -> str`, `detect_language(text: str) -> str`, `resolve_dma(report: dict, landmarks: pd.DataFrame, dma_master: pd.DataFrame, polygons: dict) -> tuple[str | None, str]` (method ∈ `hint, landmark, geo, ambiguous_location, unresolved`), `issue_type(text: str) -> str`, `cluster_reports(df: pd.DataFrame) -> pd.Series` (cluster id per report), `run(state: WorldState) -> dict[str, RoleOutput]`, and `enrich(state) -> pd.DataFrame` (reports plus derived columns, for the API). Rules in §9.3.

- [ ] **Step 1: Write the failing tests**
```python
def test_bangla_digits():      assert "27" in normalise_text("ধানমন্ডি ২৭-এ পানি নেই")
def test_language_fix():       # detect_language("Mirpur 10 e shower e pani kom") == "banglish"; detect_language("বেড়িবাধে পানি আসে না পুরো রাত") == "bn"
def test_resolve_dma():        # {"text":"low pressure dhanmondi","landmark":None,"dma_id_hint":None} -> ("DMA-DHN-003","landmark")
                               # {"text":"Mirpur e pani nai","landmark":None,"dma_id_hint":None} -> (None,"ambiguous_location")
def test_issue_negation():     assert issue_type("ধানমন্ডি ২৭ জলাবদ্ধতা না পানি নেই") == "no_water"
def test_gul_baseline_reports(state):   # GUL: 3 raw reports -> 2 unique complaints (evidence)
def test_scenario_b_clusters(state_b):  # DHN: 10 raw -> 2..5 unique; evidence text contains "8 of 10"; confidence <= 0.5
```
`state_b` = baseline plus `citizen_reports_burst.csv` ingested, `as_of=2025-12-01T18:00:00Z`.
- [ ] **Step 2:** run → FAIL · **Step 3:** implement (scikit-learn `TfidfVectorizer(analyzer="char_wb", ngram_range=(2,4))`) · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add multilingual citizen report role`

### Task 7: Role 4, impact ranker and crew plan
**Owner:** Arif · **Timebox:** 25 min

**Files:** fill `nrw/roles/impact.py`. Test: `tests/test_impact.py`.

**Interfaces:** `run(state: WorldState, temporal: dict[str, RoleOutput] | None = None) -> dict[str, RoleOutput]` (volume comes from temporal evidence when given); `plan_crews(items: list[QueueItem], state: WorldState, open_case_counts: dict[str, int]) -> tuple[list[QueueItem], list[str]]`. Rules in §9.4.

- [ ] **Step 1: Write the failing tests**
```python
def test_impact_sites(state):          # JTR-002 sites component == 1.0 (hospital); GUL-014 >= 0.9 (clinic + school); UTT-011 == 0
def test_crew_plan_baseline(result):   # exactly 2 items have crew_plan starting "CREW-N1"; both end "awaiting human assignment";
                                       # no plan line mentions CREW-N2, CREW-D1, CREW-D2 or CREW-D3 as available tonight
def test_no_crew_after_shift(state_at):  # as_of 2025-12-03T00:00Z -> no "CREW-N1" suggestion; plan contains "no crew on shift"
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS (`test_crew_plan_baseline` passes once Task 8 exists; mark it `xfail` until then)
- [ ] **Step 5:** commit `Add impact ranker and capacity-limited crew plan`

### Task 8: Fusion policy and fallback ranker
**Owner:** Arif · **Timebox:** 40 min (a thin version with roles 1 and 4 goes first for checkpoint 1)

**Files:** fill `nrw/fusion.py`. Test: `tests/test_fusion.py`.

**Interfaces:** `ROLE_WEIGHTS = {"temporal": 0.45, "reports": 0.30, "hydraulic": 0.25}`; `fuse(role_outputs: dict[str, dict[str, RoleOutput]], state: WorldState) -> list[QueueItem]`; `fallback_rank(state: WorldState) -> list[QueueItem]`; `run_pipeline(state: WorldState) -> QueueResult`. `run_pipeline` calls each role in a try block (exception or fault → status `down`, logged `role_failure`), then `fuse`, then `impact.plan_crews`. If `fuse` raises or the fault `fusion` is set, it uses `fallback_rank`. Formulas and rules R1–R8 in §10.

- [ ] **Step 1: Write the failing tests**
```python
def test_baseline_top2(result):            assert {result.items[0].dma_id, result.items[1].dma_id} == {"DMA-MDP-007", "DMA-GUL-014"}
def test_factors_sum_to_priority(result):  # every item: abs(sum(factors.values()) - priority) < 0.01
def test_review_required_rule(result):     # every item with confidence < 0.6 has review_required True
def test_role_down_r6(engine, settings):     # set_fault("reports", True) -> every item caveats contain "gap: reports role unavailable";
                                           # "R6_role_down" in rules_fired; GUL confidence lower than without the fault
def test_fallback_when_fusion_raises(monkeypatch, state):  # fuse raises -> result.fallback; all items review_required
def test_versions(result):                 # result.policy_version == "fusion-policy-1.0"; result.model_version == "roles-1.0"
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add fusion policy with conflict rules and fallback ranker`

### Task 9: Cases, audit and work-order merge
**Owner:** Arif · **Timebox:** 30 min

**Files:** fill `nrw/cases.py`. Test: `tests/test_cases.py`.

**Interfaces:** `TRANSITIONS: dict[str, dict[str, str]]` (action → {from_status: to_status}); `class TransitionError(Exception)`; `sync_cases(engine, items: list[QueueItem]) -> None`; `apply_action(engine, case_id: str, action: str, actor: str, note: str = "", owner: str | None = None, crew_id: str | None = None) -> dict`; `merge_wo_update(engine, update: dict, actor: str) -> None`; `list_cases(engine) -> list[dict]`; `export_audit(engine, fmt: Literal["csv", "json"]) -> str`. States and audit row fields in §11.

- [ ] **Step 1: Write the failing tests**
```python
def test_system_never_assigns(engine, result):   # after sync_cases: every case status "new", owner None
def test_happy_path_audit(engine, result):       # GUL case: assign(owner="crew_lead_night", crew_id="CREW-N1", actor="coordinator") -> acknowledge -> start
                                               # -> resolve -> close; 5 audit rows in order with correct from/to and actor
def test_illegal_transition(engine, result):     # "resolve" on a "new" case raises TransitionError
def test_action_on_closed_case_is_refused(engine, result):  # any action on a closed case raises TransitionError; audit row count unchanged
def test_stale_status_is_refused(engine, result):  # two "assign" calls built from the same "new" status: the second raises TransitionError
                                                   # (conditional UPDATE ... WHERE status = :from matched 0 rows); only 1 audit row
def test_merge_wo_update(engine):                # merge scenario E json: WO-8831 status "closed", closed_at "2025-12-01T20:15:00Z",
                                               # resolution_code "leak_repaired", notes kept, assignee_role "crew_lead_night"; wo_history >= 4 rows
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add case workflow with audit and work-order merge`

### Task 10: Scenario replay A–E, reset and clock
**Owner:** Arif · **Timebox:** 35 min

**Files:** fill `nrw/ingest/scenarios.py`. Test: `tests/test_scenarios.py` (the acceptance tests).

**Interfaces:** `SCENARIOS: dict[str, list[str]]` (ID → files); `replay(engine, scenario_id: str, settings) -> list[IngestReport]` (ingests with `source="scenario_<ID>"`, applies the Scenario C sensor and flag rules, merges the Scenario E WO update through `cases.merge_wo_update`, moves `as_of` forward per §7); `reset(engine, settings) -> None`.

- [ ] **Step 1: Write the failing tests**, one per row of the §7 table, using its exact values:
```python
def test_scenario_a_billing_not_leak(...)   # JTR: "billing_artifact" in patterns, "physical_loss_suspected" not; temporal score < 0.3;
                                            # an alternative mentions "462" and "-150"; rank not better than before
def test_scenario_b_report_flood(...)       # DHN: review_required, band "low", "R1_reports_without_hydraulic" in rules_fired,
                                            # next_step starts "Verify", crew_plan not CREW-N1; top-2 still {MDP-007, GUL-014}
def test_scenario_c_stale_pressure(...)     # global "degraded"; GUL confidence <= 0.60, frozen_since "2025-12-01T14:32:00Z", caveat has "14:32";
                                            # MDP <= 0.45 with "10:05"; both review_required; DHN caveats have no "stale";
                                            # GUL latest metric night_flow 21.5 with obs_ts "2025-12-01T00:00:00Z" and flags ⊇ {"stale","estimated"}
def test_scenario_d_multi_cause(...)        # MDP patterns ⊇ {"physical_loss_suspected","demand_surge"}; "R4_demand_plus_leak" in rules_fired
def test_scenario_e_case_closure(...)       # GUL case "closed" with an audit actor "system:wo_update WO-8831"; GUL rank after > before; temporal score < 0.3
def test_replay_twice_is_idempotent(...)    # replay B twice: report count and as_of unchanged after the second run
def test_c_then_b_same_result_as_b_then_c(...)  # reset->B->C and reset->C->B give equal (dma_id, rank, review_required) lists
def test_reset_restores_baseline(...)       # after A..E then reset: queue equals the fresh baseline queue; as_of == baseline
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run the whole suite → PASS
- [ ] **Step 5:** commit `Add scenario replay A-E with forward-only clock`

### Task 11: API and CLI
**Owner:** Arif · **Timebox:** 35 min (`/health` and `/api/queue` first, by 11:45, so the UI and Docker work can integrate)

**Files:** fill `nrw/api.py`, `nrw/cli.py`. Test: `tests/test_api.py`.

**Interfaces:** `create_app(settings: Settings | None = None) -> FastAPI` and module-level `app = create_app()`. Endpoints exactly as in §13. Fusion results are cached in memory and in `data/runtime/snapshot.json`, refreshed after any ingest, replay, reset, fault change or case action. With fault `db`, queue reads come from the snapshot with `read_only=True` and writes return 503. `cli.main(argv: list[str] | None = None) -> int` with `load | replay <ID> | reset | queue | status`.

- [ ] **Step 1: Write the failing tests** (FastAPI `TestClient`)
```python
def test_health(client):        # 200; components has db, ingest, roles(4), llm; policy_version present
def test_queue(client):         # 200; 8 items; ranks 1..8; as_of == "2025-12-01T16:30:00Z"
def test_case_illegal_action_409(client)
def test_ingest_invalid_file(client):        # POST invalid_ingest.csv to /api/ingest/dma_metrics -> rejected == 6
def test_upload_empty_wrong_columns_non_utf8(client):  # empty -> 400; missing required columns -> 400 naming them; b"\xff\xfe" -> 400
def test_replay_and_reset(client):           # POST /api/scenarios/B/replay -> 200 and as_of 18:00Z; POST /api/reset -> as_of baseline
def test_db_down_serves_snapshot(client):    # fault db -> GET /api/queue 200 with read_only True; POST action -> 503
def test_cli_replay(tmp_settings):           assert cli.main(["replay", "B"]) == 0
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add FastAPI service and CLI`

### Task 12: Explanations (EN card, Bangla alert, guarded LLM wording)
**Owner:** Meherab (with an agent) · **Timebox:** 40 min · can start at once against the §6 contract with a hand-made `QueueItem`

**Files:** fill `nrw/explain.py`. Test: `tests/test_explain.py`.

**Interfaces:** `BANNED_WORDS: tuple[str, ...]`; `card_en(item: QueueItem) -> str`; `alert_bn(item: QueueItem) -> str`; `number_guard(text: str, item: QueueItem) -> bool`; `llm_text(item: QueueItem, settings: Settings, client=None) -> tuple[str, str]` (text, source ∈ `llm`, `template`). The prompt rules and caching are in §12; the model comes from `settings.llm_model`. Before writing the Claude call, load the `claude-api` skill for current SDK usage.

- [ ] **Step 1: Write the failing tests**
```python
def test_card_numbers_from_evidence(result):   # card_en(GUL) contains "21.5", "18.2", "WO-8831", "REVIEW REQUIRED" if review_required
def test_bangla_alert(result):                 # alert_bn(GUL) contains "DMA-GUL-014" and Bangla digits (any of "০১২৩৪৫৬৭৮৯")
def test_banned_words_absent(all_results):     # no BANNED_WORDS in card_en/alert_bn of any item after baseline and each scenario
def test_number_guard(result):                 # "night flow up 99%" -> False; "night flow 21.5 kL/h" -> True
def test_no_key_uses_template(result, settings_no_key):   # llm_text(...)[1] == "template"
def test_invented_number_falls_back(result, fake_client_999):  # fake client replies with "999" -> source "template"
```
- [ ] **Step 2:** run → FAIL · **Step 3:** implement · **Step 4:** run → PASS
- [ ] **Step 5:** commit `Add evidence card, Bangla alert and guarded LLM wording`

### Task 13: Observability module
**Owner:** Meherab · **Timebox:** 25 min · independent file; Arif wires it into the API (Task 11)

**Files:** fill `nrw/observability.py`. Test: `tests/test_observability.py`.

**Interfaces:** `redact(text: str) -> str`; `log_event(kind: str, **fields) -> None` (JSON line to stdout and `settings.runtime/events.jsonl`; any `text` field is redacted and cut to 40 characters); the Prometheus metric objects named in §14; `metrics_middleware(app) -> None` (request count and latency per path).

- [ ] **Step 1: Write the failing tests**
```python
def test_redact():                 # redact("call 01712345678 or +8801712345678, mail a@b.com") contains none of the three
def test_log_event_jsonl(tmp_path):  # log_event("fusion_run", top=["DMA-GUL-014"]) -> last line parses, kind == "fusion_run"
def test_report_text_truncated(tmp_path):  # log_event("ingest_rejected", text="x"*200) -> stored text length <= 40
def test_metrics_exposed():        # prometheus_client.generate_latest() contains b"nrw_fusion_runs_total"
```
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS · **Step 5:** commit `Add redacted event log and Prometheus metrics`

### Task 14: Operator UI (Streamlit)
**Owner:** Saikat (with an agent) · **Timebox:** 2 × 60 min · start right away against mock JSON shaped like `QueueResult`, then switch to the live API at 11:45

**Files:** fill `ui/app.py` (split into `ui/pages/*.py` if it grows). Test: `tests/test_ui_smoke.py`.

**Interfaces:** reads `API_URL` (default `http://localhost:8000`) and uses only the endpoints of §13.

**What each page must show:**
- **Queue:** top banner with the replay clock (UTC and local), `global_ingest_status`, and the fallback or read-only banner when set. A ranked table: rank, DMA, priority, confidence band badge, `review_required`, patterns, factor bars (temporal / hydraulic / reports / impact uplift), crew suggestion. A "Crew plan tonight" box.
- **Case:** the EN evidence card and the Bangla alert; signals that disagree; alternatives; caveats with `frozen_since`; what humans decide. A night-flow and apparent-loss chart with generated vs original vs scenario points in different colours. Action buttons (assign with owner and crew, acknowledge, start, escalate, resolve, close) with an actor name field. The audit table. The optional "AI wording" text with its label.
- **Map:** DMA centroids sized by priority and coloured by band, the 2 polygons, critical sites, geolocated reports (`pydeck`).
- **Scenarios & ingest:** buttons Replay A–E and Reset, the file upload, the rejection log table.
- **Health:** `/health` components, fault switches (reports, fusion, llm, db), links to `/metrics` and Prometheus, the latest load-test summary.

- [ ] **Step 1:** write `test_ui_smoke`: `AppTest.from_file("ui/app.py").run()` with `API_URL` pointing at a closed port → no exception, an error message is shown
- [ ] **Step 2:** run → FAIL · **Step 3:** build the pages · **Step 4:** run → PASS, then click through B and C against the live API
- [ ] **Step 5:** commit per page (`Add queue page`, `Add case page`, ...)

### Task 15: Docker Compose deployment
**Owner:** Meherab · **Timebox:** 40 min · start once Task 11 has `/health` (or earlier with a stub app)

**Files:** create `deploy/Dockerfile`, `docker-compose.yml`, `deploy/prometheus.yml`, `.dockerignore`, `Makefile`.

**Decisions:** one image (`python:3.11-slim`, `pip install -r requirements.txt`) used by `api` and `ui`. A `db` service (`postgres:16-alpine`, named volume `pgdata`, healthcheck `pg_isready`, no host port) with `POSTGRES_PASSWORD=${POSTGRES_PASSWORD:-nrw_local_only}`. `api` gets `DATABASE_URL=postgresql+psycopg://nrw:${POSTGRES_PASSWORD:-nrw_local_only}@db:5432/nrw`, depends on `db` being healthy, and has a healthcheck on `/health`; `ui` depends on `api` being healthy. Mount `data/runtime` as a named volume. `env_file: .env` is optional (`required: false`). Makefile targets: `up` (`docker compose up --build -d`), `down`, `logs`, `dev` (local uvicorn + streamlit), `test`, `replay S=B`, `reset`, `loadtest`.

- [ ] **Step 1:** `docker compose up --build -d` → three containers running
- [ ] **Step 2:** verify: `curl -s localhost:8000/health` shows `"status":"ok"`; `curl -s -o /dev/null -w "%{http_code}" localhost:8501` → 200; `curl -s localhost:9090/-/ready` → ready; Prometheus target `api` is UP
- [ ] **Step 3:** `make replay S=C` → `curl -s localhost:8000/api/queue` shows `"global_ingest_status":"degraded"`
- [ ] **Step 4 (real DB outage, the resilience demo):** `docker compose stop db` → `/api/queue` still 200 with `"read_only":true`, `/health` shows `db: down`, case actions return 503, the UI shows the snapshot banner. `docker compose start db` → within 10 s `/health` shows `db: ok` and `read_only` is false again
- [ ] **Step 5:** fresh clone into `/tmp/fresh` and run `docker compose up --build` from there with no `.env` → healthy
- [ ] **Step 6:** commit `Add Docker Compose deployment with Postgres and Prometheus`

### Task 16: Validation set and report
**Owner:** Arif (moved from Saikat at 11:45 so the UI gets his full time) · **Timebox:** 40 min · needs Tasks 4–8

**Files:** create `nrw/validation.py` (holds `generate_validation_set` too, so it never collides with Task 3 in `datagen.py`), `docs/VALIDATION.md`. Test: `tests/test_validation.py`.

**Interfaces:** `generate_validation_set(seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]` (metrics, reports, labels with `dma_id, day, event_type`); `validation.main() -> dict` (per-role precision and recall per event type, fusion top-3 hit rate, false-positive rate on billing and heat days), which writes the tables into `docs/VALIDATION.md`.

- [ ] **Step 1:** tests: each event type appears at least 5 times in the labels; `validation.main()` returns keys `temporal`, `reports`, `fusion` with floats in [0, 1]
- [ ] **Step 2–4:** FAIL, implement, PASS; run `python -m nrw.validation` and read the numbers. If a role is weak, tell Arif with the failing cases. Do **not** tune thresholds on the starter tags or the holdout file.
- [ ] **Step 5:** commit `Add synthetic validation report`

### Task 17: Load test
**Owner:** Meherab · **Timebox:** 30 min · after Task 15

**Files:** create `loadtest/locustfile.py`, `loadtest/results/`, `docs/LOADTEST.md`.

- [ ] **Step 1:** write the locustfile (tasks and weights in §15)
- [ ] **Step 2:** `make loadtest` runs 10, 25 and 50 users for 60 s each against the compose stack, writing `loadtest/results/u10_stats.csv` and the rest
- [ ] **Step 3:** fill `docs/LOADTEST.md`: the method, a table of p50/p95/p99, requests per second and error % per level, the machine and Docker resources, and a Prometheus screenshot during the run
- [ ] **Step 4:** check: 0% errors at 25 users and p95 < 300 ms. If not, tell Arif (queue caching)
- [ ] **Step 5:** commit `Add load test and results`

### Task 18: Required documents and CI
**Owner:** Meherab (drafts start at 11:00; final numbers after the freeze)

**Files:** create `docs/DATA_NOTE.md`, `docs/RESPONSIBLE_DESIGN.md`, `docs/DEMO_SCRIPT.md`, `.github/workflows/ci.yml`; update `README.md`.

- **DATA_NOTE:** what we generated and how (§8), seeds, labels, assumptions (weekday factors, noise levels, anchors), the quirks we handle (§5), how `ground_truth_tag` and the holdout are used, limitations (synthetic, short starter data, 2 polygons only, no real hydraulics).
- **RESPONSIBLE_DESIGN:** human review boundaries (what the system never does), when `review_required` fires, the wording rules, documented false positives (billing spike, demand surge, viral reports) with screenshots, PII handling, the LLM limits.
- **DEMO_SCRIPT:** click-by-click for B and C (and B+C together): what to say, and the expected numbers from the §7 table.
- **CI:** GitHub Actions on push: a `postgres:16` service; set up Python 3.11, `pip install -r requirements-dev.txt`, `pytest -q` with `NRW_TEST_DATABASE_URL=postgresql+psycopg://...` (the same tests then run on Postgres; locally they run on SQLite).
- [ ] Verify: someone who did not write the code follows the README on a fresh clone and gets the queue up. Commit `Add data note, responsible design note, demo script and CI`.

---

## Cut list (in this order, only if a checkpoint is missed)

1. LLM wording (keep the templates). 2. Prometheus container (keep `/metrics` and logs). 3. Map polygons (keep centroids). 4. CI. 5. Isolation forest (keep the robust baseline and CUSUM). 6. Scenario D narrative polish.

**Never cut:** Scenarios B and C, the case workflow with audit, fusion rules R1/R3/R6, `docker compose up`, the load-test numbers, the data note.
