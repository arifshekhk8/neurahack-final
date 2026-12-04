# Architecture: Water Loss & Leak Prioritization Command Platform

How the platform is built: data flow, services, store, the four intelligence roles, the fusion policy, cases, explanations, API and resilience. Every threshold and weight below is the one in the code. For a short overview start with the [README](../README.md); for a click-by-click tour see [WALKTHROUGH.md](WALKTHROUGH.md).

## 1. What the platform does

A control-room coordinator opens one screen and sees a **ranked list of areas (DMAs) to investigate**. For each area it shows why, how sure the system is, what is still unknown, and the safe next step. Four intelligence roles read different data. A fusion policy combines them, handles disagreement and emits a confidence and a `review_required` flag. Humans own every case: the system suggests, it never dispatches. When a feed is late or a role fails, the platform says so and lowers its confidence instead of guessing.

## 2. Data flow

```mermaid
flowchart LR
  subgraph Sources
    P[Data_Pack/samples<br/>8 CSV + geojson]
    G[Generated history<br/>source=generated]
    S[Scenario bundles A-E]
    U[Upload / API ingest]
  end
  P & G & S & U --> V[Ingest + schema validation<br/>reject + log bad rows]
  V --> DB[(PostgreSQL store<br/>+ audit tables)]
  DB --> W[WorldState at replay clock as_of]
  W --> R1[Role 1 Temporal / NRW anomaly]
  W --> R2[Role 2 Hydraulic / stress]
  W --> R3[Role 3 Citizen reports NLP]
  W --> R4[Role 4 Impact ranker]
  R1 & R2 & R3 & R4 --> F[Fusion policy<br/>rules R1-R8, confidence, review_required]
  F --> Q[Ranked queue + crew plan<br/>cached snapshot]
  Q --> X[Explain: EN card, Bangla alert,<br/>optional Claude wording]
  Q & X --> API[FastAPI]
  API --> UI[Streamlit operator app]
  UI -- human actions --> C[Cases + audit]
  C --> DB
  API --> M[/health, /metrics, JSON event log/]
  M --> PR[Prometheus]
```

Fusion runs whenever data, the clock or a fault switch changes. `GET /api/queue` reads the cached result, which keeps the load-tested path fast.

## 3. Runtime and deployment

| Service | Port | Image / command | Notes |
|---|---|---|---|
| `api` | 8000 | `deploy/Dockerfile`, `uvicorn nrw.api:app` | On start: create DB, load baseline + generated history, run fusion. Healthcheck `GET /health` |
| `ui` | 8501 | same image, `streamlit run ui/app.py` | Reads `API_URL=http://api:8000`. Talks to the API only |
| `db` | 5432 (compose network only) | `postgres:16-alpine`, named volume `pgdata` | Healthcheck `pg_isready`. `api` waits for it to be healthy, then retries its first connection 5 × 2 s |
| `grafana` | 3000 | `grafana/grafana-oss` + `deploy/grafana/` | Provisioned Prometheus data source and a 12-panel operations dashboard; viewable without login |
| `prometheus` | 9090 | `prom/prometheus` + `deploy/prometheus.yml` | Scrapes `api:8000/metrics` every 5 s |

One command: `docker compose up --build`. Local fallback without Docker: `make dev` (uvicorn + streamlit from `.venv`).

Settings (`nrw/config.py`, from the environment): `DATABASE_URL` (compose: `postgresql+psycopg://nrw:$POSTGRES_PASSWORD@db:5432/nrw`; default without Docker and in tests: `sqlite:///data/runtime/nrw.db`), `POSTGRES_PASSWORD` (compose default `nrw_local_only`, override in `.env`), `NRW_DATA_PACK=data/Data_Pack`, `NRW_RUNTIME=data/runtime`, `NRW_BASELINE_AS_OF=2025-12-01T16:30:00Z`, `NRW_HISTORY_DAYS=42`, `NRW_SEED=42`, `NRW_LLM_ENABLED=1`, `NRW_LLM_MODEL=claude-haiku-5-5`, `ANTHROPIC_API_KEY` (optional).

## 4. Store (PostgreSQL 16 in Docker; SQLite for local tests)

Why Postgres: a real database service in the compose stack, so the "DB issue" resilience case can be shown live (`docker compose stop db`), case actions are safe with two operators at once (transactions + conditional updates), and the load test hits a production-like path. All access goes through **SQLAlchemy Core** with portable SQL only (TEXT for ISO-8601 timestamps and JSON lists, REAL, INTEGER; upserts with `INSERT ... ON CONFLICT ... DO UPDATE`, which both databases accept), so the test suite runs on SQLite locally and on Postgres in CI. Roles read through `pd.read_sql` on the engine. `pool_pre_ping=True` reconnects after a DB restart.

| Table | Key columns | Notes |
|---|---|---|
| `dma_master`, `critical_sites`, `crews`, `landmarks` | as in the CSVs | `landmarks.aliases` kept pipe-separated |
| `dma_metrics` | `dma_id, ts, metered_consumption_kl, night_flow_kl_h, inflow_kl, flags (JSON list), ground_truth_tag, source, obs_ts, ingested_at` | `source` ∈ `original`, `generated`, `scenario_A`…`scenario_E`, `holdout`. `obs_ts` = original observation time (kept when Scenario C re-flags a row) |
| `citizen_reports` | CSV columns + `source` | Derived fields (language, resolved DMA, cluster) are computed by role 3, not stored |
| `work_orders` | CSV columns + `closed_at, resolution_code, notes` | |
| `wo_history` | `wo_id, ts, field, old, new, actor` | Scenario E merge writes here |
| `pressure_events` | CSV columns | |
| `sensors` | `sensor_id, dma_id, feed_status, last_live_at` | Baseline: from `pressure_events.feed_status`, `last_live_at = NULL` (live) |
| `cases`, `case_audit` | see §11 | Audit is append-only |
| `case_reviews` | `case_id, status, reviewer, note, requested_at, revision` | Control-room manual-review task for a case that needs a human check (§11) |
| `ingest_rejections` | `ts, entity, source_file, row_number, reason, field, raw_redacted` | |
| `state` | `as_of, global_ingest_status` | One row. Fault switches live in API memory (`nrw/faults.py`), so they work while the DB is down |

## 5. Ingest and validation

Validation uses the organisers' JSON schemas in `data/Data_Pack/schemas/` (library `jsonschema`) after quirk fixes, plus business checks. Every rejected row gets one **reason code**:

| Reason code | Example in `invalid_ingest.csv` |
|---|---|
| `missing_dma_id` | empty `dma_id` |
| `unknown_dma` | `DMA-XXX-999` (not in `dma_master`) |
| `bad_timestamp` | `not-a-timestamp` |
| `not_a_number` | `abc` in `metered_consumption_kl` |
| `negative_value` | `-50.0` |
| `unknown_flag` | `unknown_flag` |
| `schema_violation` | anything else the schema rejects |

Quirk fixes before validation: split `data_quality_flags` on `|` into a list; the literal string `null` and empty cells become `None`; numbers parsed as floats; timestamps parsed as UTC (`Z`). `ground_truth_tag` is stored but **never reaches the roles** (`load_state` drops it). Rejections go to the `ingest_rejections` table, the event log and the metric `nrw_ingest_rows_total{result="rejected"}`. Re-ingesting the same rows is idempotent (upsert on natural keys: `dma_id+ts+source` for metrics, `report_id`, `wo_id`, `event_id`).

## 6. Shared contracts (`nrw/contracts.py`)

```python
class Evidence(BaseModel):
    label: str                  # "night flow vs 28-day baseline"
    value: float | str | None   # 21.5
    baseline: float | None = None   # 18.2
    unit: str = ""              # "kL/h"
    ts: str | None = None       # observation time of the value (UTC Z)
    source: str                 # table or file, e.g. "dma_metrics"
    field: str                  # e.g. "night_flow_kl_h"

class RoleOutput(BaseModel):
    role: Literal["temporal", "hydraulic", "reports", "impact"]
    dma_id: str
    score: float                # 0..1, how strongly this role points to a problem
    confidence: float           # 0..1, how much to trust that score
    patterns: list[str]         # e.g. ["physical_loss_suspected", "night_flow_drift"]
    evidence: list[Evidence]
    status: Literal["ok", "degraded", "down"] = "ok"
    notes: list[str] = []       # caveats in plain words
    frozen_since: str | None = None  # hydraulic only: last live feed time

class QueueItem(BaseModel):
    rank: int; dma_id: str; dma_name: str
    priority: float             # 0..100
    confidence: float; confidence_band: Literal["low", "medium", "high"]
    review_required: bool
    patterns: list[str]
    factors: dict[str, float]   # contribution per role + "impact_uplift"; sums to priority
    evidence: list[Evidence]
    rules_fired: list[str]      # e.g. ["R1_reports_without_hydraulic"]
    conflicts: list[str]; alternatives: list[str]; caveats: list[str]
    next_step: str
    crew_plan: str | None       # suggestion only, e.g. "CREW-N1 slot 1/2 - awaiting human assignment"
    human_decides: list[str]
    data_as_of: dict[str, str]  # latest observation per source
    frozen_since: str | None
    roles: dict[str, RoleOutput]
    policy_version: str; model_version: str
    fallback: bool = False

class QueueResult(BaseModel):
    as_of: str; global_ingest_status: str
    policy_version: str; model_version: str
    fallback: bool; read_only: bool = False   # read_only: served from snapshot (DB down)
    items: list[QueueItem]; crew_plan: list[str]

class Rejection(BaseModel): entity: str; row_number: int; reason: str; field: str | None
class IngestReport(BaseModel): entity: str; accepted: int; rejected: int; rejections: list[Rejection]
```

## 7. Replay clock and scenarios

The data is from 2025, so **all freshness is measured against the replay clock `as_of`, never the wall clock**. The baseline starts at `2025-12-01T16:30:00Z`: after the last baseline report (16:14), inside the night shift (16:00–02:00). Each replay moves `as_of` forward to the latest timestamp in its bundle and never backwards. Replaying the same bundle twice changes nothing. `POST /api/reset` restores the baseline. For the tie-break, B and C must work together: reset → B → C.

| ID | Files | `as_of` after | Expected outcome (acceptance tests) |
|---|---|---|---|
| A | `dma_metrics_overlay.csv` (JTR-002, 2 Dec) | 2025-12-02T00:00Z | JTR pattern `billing_artifact`, not `physical_loss_suspected`; temporal score < 0.3; alternatives say "physical loss ruled out: inflow flat (462 vs 457), apparent loss −150"; next step: meter/billing data review |
| B | `citizen_reports_burst.csv` + flat overlay (DHN-003) | 2025-12-01T18:00Z | 10 reports → 2–5 unique complaints; rule R1 fires; DHN `review_required`, band `low`, next step starts with "Verify"; DHN gets **no** CREW-N1 slot; top 2 stay MDP-007 and GUL-014 |
| C | `pressure_feed_status.json` | 2025-12-01T18:00Z | `global_ingest_status=degraded` banner; GUL confidence ≤ 0.60 with caveat "stale since 14:32", `frozen_since=2025-12-01T14:32:00Z`; MDP ≤ 0.45 with "offline since 10:05"; both `review_required`; DHN unchanged; GUL keeps its last values (night flow 21.5, `obs_ts` 2025-12-01T00:00Z) and its flags gain `stale`,`estimated` |
| D | `dma_metrics_overlay.csv` (MDP-007, 2–3 Dec) | 2025-12-03T00:00Z | MDP patterns include `physical_loss_suspected` and `demand_surge`; narrative: "leak continues (night flow +63%, loss ~167 kL/day) and heat demand adds on top" |
| E | `work_order_update.json` + `dma_metrics_normalize.csv` | 2025-12-02T00:00Z | WO-8831 merged: status `closed`, `closed_at` 20:15Z, `resolution_code=leak_repaired`, notes kept, `assignee_role=crew_lead_night` preserved; `wo_history` and case audit record it; GUL case `closed`; GUL temporal score < 0.3 and its rank drops |

Scenario C detail: apply each sensor's `feed_status` and `last_live_at`. For `dma_metric_overlay` rows, set the flags on the DMA's **latest metric row**. Keep its values and its original `obs_ts`, and record the overlay `ts` as the time the flags apply.

## 8. Extended history (required) and validation data

`nrw/datagen.py`, seed 42, writes `data/generated/dma_metrics_history.csv` (committed so judges can inspect it):

- **Window:** 42 days ending the day before each DMA's first original row (GUL/DHN/MDP: 2025-10-17 → 2025-11-27; the other five: 2025-10-20 → 2025-11-30).
- **Anchor:** the DMA's first original row (consumption C0, inflow I0, night flow N0, loss L0 = I0 − C0).
- **Daily values:** consumption = C0 × weekday factor (Fri 0.96, Sat 0.98, else 1.00) × (1 + N(0, 0.015)); inflow = consumption + L0 × (1 + N(0, 0.08)); night flow = N0 × (1 + N(0, 0.02)). Always night flow < inflow / 24.
- **Labels:** `flags=["ok"]`, `source="generated"`, `ground_truth_tag="generated_normal"`. Original rows unchanged.

**Validation set (never loaded into the live store):** `nrw/validation.py: generate_validation_set(seed=7)` creates 24 synthetic DMAs × 60 days with injected, labelled events: leak ramp (night flow +8 to +40% over 1–5 days, inflow up, consumption flat), leak step, billing batch (consumption +20 to +40%, inflow flat), heat surge (consumption and inflow +5 to +12% together), report flood with and without a real leak, and stale feed. We report per-role precision and recall and the fusion's top-k hit rate in `docs/VALIDATION.md`. The starter `ground_truth_tag` values and `samples/holdout_injection.csv` are used **only** to score, in tests.

## 9. Intelligence roles

Each role: `run(state: WorldState) -> dict[str, RoleOutput]`, one output per DMA. Each role must work alone if the others are down.

### 9.1 Temporal / NRW anomaly (`roles/temporal.py`)
- **Baseline:** trailing 28 days before the evaluated day, only rows whose flags are exactly `["ok"]`, with non-negative loss, and not already judged as suspected loss (a forward "clean mask", so a leak that is never repaired does not slowly become the new normal). Robust median and MAD (MAD floor = 2% of median).
- **Evaluated day:** latest daily row with `ts ≤ as_of`. An intraday overlay (Scenario B 18:00Z) is a same-day check, not a new day.
- **Features:** `nf_uplift = NF / median_NF − 1`; `loss = inflow − consumption`; `loss_z = (loss − median_loss) / (1.4826·MAD)`; `cons_change`, `inflow_change` vs baseline; day-over-day deltas; one-sided CUSUM on night flow (k = 0.5σ, h = 4σ) → drift onset date.
- **Patterns (from the pack README signatures):**
  - `billing_artifact`: consumption up ≥ 10% with inflow flat (|Δ| < 3%) and loss < 0, **or** flag `billing_batch`. Score ≤ 0.1. The day is excluded from baselines.
  - `demand_surge`: consumption ≥ 5% above the DMA's baseline, and either a day-over-day jump ≥ 5% with inflow up by about the same amount (within 20%) and night flow flat (< 5%), or consumption and inflow both up against baseline by about the same amount (within 25%) with night flow flat (day 2 of a heat wave).
  - `physical_loss_suspected`: night-flow uplift ≥ 10% and loss_z ≥ 3, consumption roughly flat or explained by `demand_surge`.
  - `night_flow_drift`: CUSUM alarm (catches GUL's slow ramp).
  - `recently_normalised`: the previous day was physical loss, the latest is back within baseline (Scenario E).
- **Learned part:** an `IsolationForest` fitted on the generated history (per-DMA ratios: nf, loss, consumption, inflow relative to the DMA's median) gives a second-opinion anomaly score. Final score = 0.7 × rule score + 0.3 × isolation-forest score.
- **Rule score:** `clip(max(nf_uplift / 0.30, loss_z / 8), 0, 1)` when physical loss; ≤ 0.1 for artifact or normal.
- **Confidence:** 0.85; × 0.6 if the latest row is flagged `stale` or `estimated`; × 0.7 on a billing-artifact day.
- **Evidence:** night flow vs baseline, apparent-loss band over the last 3 ok days (e.g. "42–72 kL/day"), drift onset, isolation-forest score.

### 9.2 Hydraulic / stress (`roles/hydraulic.py`)
- **Pressure events:** open (`ts_end` empty or after `as_of`) or ended in the last 24 h. Severity weight low 0.3, medium 0.6, high 0.9, decaying with a 12 h half-life after the end.
- **Pressure vs demand:** an event on a `demand_surge` day counts × 0.6 (demand-driven); with flat consumption and rising night flow it counts in full (supports a leak).
- **Work-order stress:** open `suspected_leak` work orders, `age_factor = min(1, days_open / 14)`, weighted by `priority_hint` (low 0.3, medium 0.6, high 1.0).
- **Score:** `clip(0.6 × pressure + 0.4 × wo_stress, 0, 1)`.
- **Feed freshness (Scenario C):** for a `stale` or `offline` sensor, use only events with `ts_start ≤ last_live_at` (frozen view). Set `frozen_since = last_live_at`, status `degraded`, confidence 0.5 (stale) or 0.3 (offline), and a caveat with the UTC and local time and the age at `as_of`. A `live` sensor gives confidence 0.85.

### 9.3 Citizen reports NLP (`roles/reports.py`)
- **Window:** reports with `ts` in (as_of − 6 h, as_of] count for the score; 24 h for context.
- **Normalise:** Unicode NFC, Bangla digits → ASCII (২৭ → 27), lowercase, strip punctuation.
- **Language fix:** Bengali-script share > 0.5 → `bn`; Latin with Banglish lexicon hits (pani, kom, nai, chap, e, matro, ase, na) → `banglish`; both scripts → `mixed`; else `en`. Show the corrected label next to the given one.
- **Location:** valid `dma_id_hint` → alias match in `landmarks` (normalised, longest alias first, on `landmark` then `text`) → nearest DMA centroid within 1.5 km of lat/lon (point-in-polygon for the 2 polygons) → else unresolved. A token that matches more than one DMA (e.g. "Mirpur" alone) is `ambiguous_location`, needs review, and is never guessed.
- **Issue type** (BN/EN/Banglish lexicon): `no_water` (পানি নেই, পানি আসে না, no water, dry, pani nai), `low_pressure` (চাপ কম, low pressure, pani kom, trickle, chap kom), `leak_visible` (লিক, পাইপ ফাটা, leak, burst), `dirty_water`, `other`. Negation: "জলাবদ্ধতা না" means "not waterlogging" and is ignored.
- **Dedup and cluster:** same cluster if (a) `duplicate_of` links them, or (b) TF-IDF char 2–4-gram cosine ≥ 0.6 on normalised text within 2 h and the same DMA, or (c) same DMA, same issue type, social channel and within 30 min (catches cross-language copies like "Dhanmondi 27 no water" ↔ "ধানমন্ডি ২৭-এ পানি নেই").
- **Credibility:** channel weight app / call_center / ward_booth 1.0, social 0.4. Cluster weight = max channel weight in the cluster (+0.1 if geolocated).
- **Score:** `clip(sum(cluster weights in 6 h) / 4, 0, 1)`.
- **Confidence:** 0.8, × 0.5 if social media is over 60% of raw reports (viral risk), +0.1 if 2 or more channel types.
- **Evidence:** "10 reports in 18 min → 3 unique complaints; 8 of 10 from social media; 3 had no area hint (mapped by landmark)".

### 9.4 Impact ranker and crew plan (`roles/impact.py`)
- **Critical sites** in the DMA or within 500 m of its centroid: hospital 1.0, clinic 0.8, school 0.6, other 0.4 (max + 0.1 per extra site, cap 1). Distance by haversine.
- **Population** = `population_est / max(population_est)`. **SLA urgency** = `1 − clip(min open-WO sla_hours_remaining / 72, 0, 1)`. **Volume** = `clip(excess loss kL/day / 100, 0, 1)` from role 1's evidence.
- **Score:** `0.4 × sites + 0.2 × population + 0.25 × SLA + 0.15 × volume`. Confidence 0.9 (static data).
- **Crew plan:** `plan_crews(items, state, open_case_counts)` runs after fusion, greedy by rank. Crews count only if on shift (`shift_start ≤ as_of < shift_end`) with status `available`; capacity = `max_jobs_per_shift` minus their open cases. Needed crew type comes from the next step: physical loss with confidence ≥ 0.5 → `acoustic_survey` ("verify before excavation"); `billing_artifact` → `meter_audit` (next day shift); R1 verification-first → no crew tonight (control room phone-back, then `pressure_survey` next shift). Baseline answer: CREW-N1 has 2 slots, which go to the top two physical-loss items. Every line ends with "suggested, awaiting human assignment".

## 10. Fusion policy (`nrw/fusion.py`, version `fusion-policy-1.0`)

**Weights:** temporal 0.45, reports 0.30, hydraulic 0.25 (renormalised over roles that are up).

```
evidence    = Σ w_r · s_r / Σ w_r                  (roles that are up)
priority    = 100 · min(1, evidence · (1 + 0.5 · impact.score) / 1.5)
confidence  = Σ w_r · c_r / Σ w_r over roles with s_r ≥ 0.2 (else plain mean), then rules, then caps
band        = high ≥ 0.75, medium ≥ 0.50, else low
review_required = confidence < 0.60 or any of R1, R2, R3, R6 fired or fallback
factors     = each role's share of priority + "impact_uplift"; they sum to priority
```

| Rule | Condition | Effect |
|---|---|---|
| `R1_reports_without_hydraulic` | reports ≥ 0.5 while temporal < 0.3 and hydraulic < 0.3 with a live feed | Reports contribution × 0.5; confidence cap 0.45; next step "Verify first: call back reporters and check the pressure logger before sending a crew"; conflict text names both sides (Scenario B) |
| `R2_billing_artifact` | temporal pattern `billing_artifact` | Alternative "physical loss ruled out" with the numbers; next step "Meter/billing data review (meter audit team, next day shift)"; logged as a documented false positive (Scenario A) |
| `R3_stale_feed` | any sensor of the DMA stale or offline, or a metric flagged stale/estimated | Hydraulic stays at its frozen view; confidence cap 0.60 (stale) or 0.45 (offline); caveat with times; `frozen_since` set (Scenario C) |
| `R4_demand_plus_leak` | `physical_loss_suspected` and `demand_surge` on the same DMA | Multi-cause narrative; the demand part is not counted as leak volume (Scenario D) |
| `R5_corroboration` | 2 or more of temporal / hydraulic / reports have score ≥ 0.5 | Confidence + 0.10 (before caps) |
| `R6_role_down` | a role is down (fault switch or exception) | Fuse the rest; confidence × 0.8; caveat "gap: <role> role unavailable" |
| `R7_low_confidence` | confidence < 0.60 | `review_required`; crew plan says "human review first" |
| `R8_resolved` | linked WO closed with a resolution and the temporal pattern is `recently_normalised` | Case closed in audit; item drops; note "recently resolved: monitor 48 h" (Scenario E) |

**Fallback ranker** (`fallback_rank(state)`): used if fusion raises or every role is down. Rules only: WO priority + SLA urgency + critical sites + the latest loss ratio. Every item gets `fallback=True` and `review_required=True`, with a banner in the UI.

Every fusion run writes a `fusion_run` event (as_of, role statuses, rules fired, top 5, latency) and bumps `nrw_fusion_runs_total`.

## 11. Cases and audit (`nrw/cases.py`)

- One open case per DMA. Fusion opens it as `new`, with no owner, when priority ≥ 40 or `review_required`. **The system never assigns.** After a case is closed, no new case opens for that DMA until the replay clock moves past the close time (new readings are needed first).
- **States:** `new → assigned → acknowledged → in_progress → resolved → closed`. `escalated` is reachable from assigned, acknowledged or in_progress, and goes back to assigned. Any other transition is refused with HTTP 409.
- **Outcomes:** resolve and close record an outcome in the note (`Outcome: False positive: billing mistake.` and so on), so the NRW analyst can document false positives.
- **Actions** `POST /api/cases/{id}/actions {action, actor, note, owner?, crew_id?, expected_status?}`: `assign` (needs owner and optional crew), `acknowledge`, `start`, `escalate`, `resolve`, `close`.
- **Two operators at once:** each transition is one transaction: `UPDATE cases SET status=:to, owner=... WHERE case_id=:id AND status=:from`. If it matches 0 rows (or the status is not the `expected_status` the screen showed), someone else changed the case first, so we answer 409 and write no audit row.
- **Manual review (control room):** when fusion sets `review_required`, the case also gets a `case_reviews` task (`pending → accepted → in_progress → resolved`, or `rejected`). Each update names the reviewer and sends the `expected_revision`, so two reviewers cannot overwrite each other. Resolving a review records an outcome (signals look real, a false-positive type, data problem, needs more evidence). After the review is resolved, the reviewer can hand the case to a crew.
- **Crew actions:** `POST /api/cases/{id}/crew-actions` lets the assigned crew accept, start, resolve (with what was found on site, the same outcome list as the Case page) or reject. A reject needs a reason and returns the case to the control room for reassignment; returned and resolved cases free the crew slot in the crew plan.
- **Analyst findings:** `POST /api/cases/{id}/analyst-findings` appends a named finding (signals support suspected loss, needs more evidence, false positive: billing mistake / hot-weather demand / copied reports, data problem) with an evidence note to the audit, without changing the case status.
- **Audit row** per change: `case_id, ts (as_of), wall_ts, actor, action, from_status, to_status, note, policy_version, evidence_hash`. Export as CSV or JSON from `GET /api/audit/export`.
- **Work-order update** (Scenario E): merge by `wo_id` and keep all other fields. Write each changed field to `wo_history`. If the DMA's open case is linked, close it with actor `system:wo_update WO-8831` and the resolution in the note; the owner is kept.

## 12. Explanations (`nrw/explain.py`)

**English card** (always available, template):
```
PRIORITY CASE: DMA-GUL-014 | Rank #2 | Confidence: medium (0.58) | REVIEW REQUIRED
Pattern: Night-flow uplift + report cluster
Evidence: night flow +18% vs 28-day baseline (21.5 vs 18.2 kL/h); 2 unique reports in 6 h; WO-8831 open 13 d
Impact: apparent loss 42-72 kL/day; clinic 150 m from DMA centre
Next step: Acoustic crew (CREW-N1) - verify before excavation. Suggested only; a coordinator assigns.
Caveat: Pressure feed stale since 14:32 UTC (20:32 local); hydraulic view frozen at 14:32
Signals disagree: ... | Alternatives considered: demand surge (ruled out: consumption flat) ...
Humans decide: dispatch tonight or not; excavate or not.
```
**Bangla alert:** a template in the style of the brief's sample, with Bangla digits and the confidence word (উচ্চ / মাঝারি / কম). **Banglish alert:** the same message in Bangla written with Latin letters (`alert_banglish`), as many people text it; every number passes the number guard.

**Optional Claude wording:** the input is the QueueItem JSON only. The prompt rules: use only numbers present in it; cite field names; say "suspected loss" or "needs verification"; never mention theft or illegal use. **Number guard:** every number in the reply (after Bangla→ASCII digits) must appear in the evidence, otherwise discard the reply and use the template. Model call: effort `low`, `max_tokens` 2000, 20 s timeout, one retry if the guard rejects the first reply. A good reply is cached per (dma_id, fusion run); a failure is not cached, so the next click tries again. The UI labels the text "AI wording from evidence fields". With no key, the LLM switched off or an error, the template is used and `/health` shows `llm: disabled|down`.

**Banned words** in any generated text: theft, illegal, fraud, stolen, culprit, confirmed leak. A test scans every template output.

## 13. API (`nrw/api.py`)

| Method and path | Returns |
|---|---|
| `GET /health` | `{status, components: {db, ingest, roles: {temporal, hydraulic, reports, impact}, llm}, as_of, global_ingest_status, policy_version, model_version}` |
| `GET /metrics` | Prometheus text |
| `GET /api/queue` | `QueueResult` |
| `GET /api/dma/{dma_id}` | `{item, metrics (with source), reports (with derived fields), work_orders, pressure_events, sensors, sites, card_en, alert_bn, alert_banglish, llm_text?}` |
| `GET /api/map` | DMA centroids + 2 polygons + sites + geolocated reports, with priority and band |
| `GET /api/cases`, `GET /api/cases/{id}` | cases with audit |
| `POST /api/cases/{id}/actions` | updated case, or 409 on an illegal transition |
| `GET /api/manual-reviews` | Control Room tasks and their review status, reviewer and revision |
| `POST /api/cases/{id}/manual-review` | Accept, reject, start or resolve a review using a named actor and the expected revision |
| `POST /api/cases/{id}/crew-actions` | Accept, reject, start or resolve an assignment for the selected crew and expected case status |
| `POST /api/cases/{id}/analyst-findings` | Append a named finding and evidence note to the case audit |
| `GET /api/audit/export?format=csv\|json` | full audit |
| `POST /api/ingest/{entity}` | multipart CSV or JSON → `IngestReport` (4xx on unreadable file) |
| `GET /api/ingest/rejections` | rejection log |
| `POST /api/scenarios/{A-E}/replay`, `POST /api/reset`, `GET /api/state` | replay clock and status |
| `POST /api/admin/faults` `{target, down}`, `GET /api/admin/faults` | fault switches for the resilience demo (`temporal`, `hydraulic`, `reports`, `impact`, `fusion`, `llm`, `db`) |

**Console views.** The console's **View as** switch gives each user in the brief their own screen, all on the same API: **Operator** (the five main tabs), **Control Room** (manual-review inbox and hand-off to a crew), **Crew** (my jobs, why this area, where on the map, status updates) and **NRW Analyst** (validate signals, record findings and false positives). There is no login in this demo; actors type a role name such as `coordinator-1`.

## 14. Resilience and observability

| Condition | Behaviour | How we demo it |
|---|---|---|
| One role down | Fuse the rest, caveat "gap", confidence × 0.8 (R6) | Health page switch "reports down" |
| Model service / fusion unavailable | Fallback ranker, every item `review_required`, banner | Switch "fusion down" |
| Invalid ingest | Reject and log with a reason code | Upload `invalid_ingest.csv` |
| Low confidence | `review_required`, no crew suggestion, never auto-dispatch | Scenario B |
| Stale feed | Per-DMA degraded mode (R3) | Scenario C |
| DB issue | Serve the last good snapshot read-only with a "snapshot from HH:MM" banner; case actions return 503; `/health` shows `db: down`; reconnects by itself when the DB is back | **Live: `docker compose stop db`**, then `start db` (switch "db down" as a backup) |
| LLM down / no key | Template text | Switch "llm down" |

- **Event log:** JSON lines to stdout and `data/runtime/events.jsonl`. Types: `ingest_accepted`, `ingest_rejected`, `scenario_replayed`, `fusion_run`, `rule_fired`, `case_transition`, `role_failure`, `fallback_used`, `llm_call`. `redact()` masks phone numbers (`01XXXXXXXXX`, `+880…`) and emails. Report text is never logged in full (first 40 characters after redaction).
- **Metrics:** `nrw_http_requests_total{path,status}`, `nrw_http_request_seconds` (histogram), `nrw_ingest_rows_total{entity,result}`, `nrw_fusion_runs_total`, `nrw_fusion_seconds`, `nrw_role_up{role}`, `nrw_review_required_items`, `nrw_stale_dmas`, `nrw_case_transitions_total{action}`, `nrw_llm_calls_total{result}`, `nrw_db_up`.
- **Hygiene:** secrets only from `.env` and never logged; input validated on every endpoint; pydantic models on request bodies.
- **Known limits (demo scope, stated honestly):** there is no login. Actor names on case actions are self-declared, and the fault switches are open to anyone who can reach the API, so it must run on a trusted network. Uploads have no size limit (the whole file is read into memory). A reset while requests are in flight can return a one-off error. A production deployment would add authentication and roles, upload limits and rate limiting.

## 15. Load test (`loadtest/locustfile.py`)

Locust headless against the running compose stack: 10, 25 and 50 users, spawn rate 10/s, 60 s each. Tasks: `GET /api/queue` (weight 8) and `GET /api/dma/{random}` (weight 2). Locust writes CSVs to `loadtest/results/`. `docs/LOADTEST.md` reports p50, p95 and p99 latency, requests per second and error % per level, plus the machine used. Target: p95 < 300 ms at 25 users, 0% errors.

## 16. Guardrails built into the design

- Suggest, never act: no automatic dispatch, billing change or valve control. Crew lines always say "awaiting human assignment".
- Wording: "suspected loss", "needs verification", "unusual pattern". `illegal_connection_review` is shown as "connection review (category only)", never as a finding.
- No high certainty on stale or missing data (R3 caps). Known false positives (billing spike, demand surge, viral reports) are shown as alternatives and listed in `docs/RESPONSIBLE_DESIGN.md`.
