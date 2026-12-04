# Demo script

Start: `docker compose up --build` (or `make up`). Open the UI at http://localhost:8501, the API at http://localhost:8000/health and Prometheus at http://localhost:9090. Before each run press **Reset** (Scenarios page) or `make reset`.

Say at the start: "The system ranks where to look first and says how sure it is. It never dispatches or changes anything; a coordinator decides."

## Baseline (30 s)

1. **Queue page.** Top 2 are **DMA-MDP-007** and **DMA-GUL-014** (suspected physical loss). Point at the factor bars: temporal, hydraulic, reports, impact.
2. Open **GUL-014**. Read the card: night flow 21.5 vs about 18.2 kL/h baseline (+17–18%), apparent loss 42–72 kL/day, WO-8831 open, clinic about 150 m away. Show the Bangla alert.
3. Crew plan: **CREW-N1** has 2 slots, suggested for MDP-007 and GUL-014, "awaiting human assignment".

## Scenario B: duplicate report flood (1 min)

1. Scenarios page → **Replay B** (`make replay S=B`). Clock moves to 2025-12-01 18:00Z.
2. Queue: **DHN-003** gets 10 new reports, but they collapse to **2–5 unique complaints**.
3. Open DHN-003: rule **R1_reports_without_hydraulic** fired, band **low**, **REVIEW REQUIRED**, next step starts with **"Verify first"** (call back reporters, check the pressure logger).
4. Say: "Meters and pressure are flat, so many posts are not enough. We ask for verification instead of sending the only night crew."
5. Crew plan: DHN-003 gets **no** CREW-N1 slot; the top 2 stay MDP-007 and GUL-014.

## Scenario C: stale and offline pressure feeds (1 min)

1. **Replay C** (`make replay S=C`). A **degraded** banner appears (`global_ingest_status=degraded`).
2. Open GUL-014: confidence **≤ 0.60**, caveat "pressure feed **stale since 14:32** UTC (20:32 local)", `frozen_since=2025-12-01T14:32:00Z`. Its last values are kept (night flow 21.5) and flagged `stale`, `estimated`.
3. Open MDP-007: confidence **≤ 0.45**, caveat "**offline since 10:05**". Both are REVIEW REQUIRED.
4. DHN-003 (live feed) is unchanged.
5. Say: "We keep the last good reading, show its age, and lower our confidence. We never show high confidence on old data."

## B + C together (tie-break, 1 min)

**Reset → Replay B → Replay C.** Expected: DHN-003 is still verification-first with no crew slot (B), and GUL/MDP carry the stale/offline caps and caveats (C). The queue top 2 stay MDP-007 and GUL-014, both REVIEW REQUIRED.

## Resilience moment: database outage (45 s)

1. In a terminal: `docker compose stop db`.
2. Refresh the UI: the queue still loads with a **"snapshot from HH:MM"** read-only banner. `/health` shows `db: down`. A case action returns 503 (no silent writes).
3. `docker compose start db`. Within a few seconds `/health` shows `db: ok` and the banner goes away. (Measured: about 1 s after the DB is healthy.)
4. Backup if Docker is slow: Health page → fault switch "db down".

## Case workflow (45 s)

Open GUL-014 → **Assign** (name a coordinator) → **Acknowledge** → **Resolve** or **Escalate**. Show the audit history and **Export audit (CSV)**. Optional: Replay **E**: WO-8831 closes, owner is kept, the audit records it and GUL drops in the queue.

## Observability (20 s)

Prometheus → graph `sum by (path) (rate(nrw_http_requests_total[30s]))`; show `nrw_fusion_runs_total`, `nrw_role_up`, `nrw_db_up`. Load-test numbers are in `docs/LOADTEST.md`.

## If asked

- "Can it prove theft?" No. It flags suspected loss and asks for verification. Connection review is a category, not a finding.
- "What if the AI makes up a number?" The number guard drops the text and shows the template.
