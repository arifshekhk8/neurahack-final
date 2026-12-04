# Meherab's brief: deploy, proof and documents (+ team lead)

**Branch:** `meherab` · **Flow:** [team/README.md](../README.md) (push to your branch, open a PR, Arif merges) · **Deadline:** submit by 16:40, hard stop 17:00
**Updated 11:58** after Arif reviewed and merged all five of your commits (cherry-picked onto `main`, your name kept as author).

You own 40 of the 100 rubric points directly: deployment, observability and load test (15), most of resilience (15) and documentation (10). You also own the leader jobs: talking to the organisers, scope and time calls, self-scoring, submitting.

## Status (12:55)
All remaining items in the table below were finished by Arif: demo script with exact numbers, screenshots in the responsible-design note, load-test re-run on the final code, self-score, README. What is left for the team: confirm the submission method with the organisers, submit, and the presentation.

## ✅ Done and merged into `main`

| Task | What | Review result |
|---|---|---|
| 15 Docker Compose | api + ui + Postgres + Prometheus, healthchecks, Makefile | **Verified live on Arif's Mac at 11:28**: all 4 containers healthy, Prometheus target `api` UP, Scenario C works. **DB outage demo works:** `docker compose stop db` → queue served read-only, `/health` degraded, case action 503; `docker compose start db` → back in about 1 s |
| 13 Observability | redaction, JSON event log, Prometheus metrics, middleware | Good. Arif wired the 3 gauges you defined (`nrw_db_up`, `nrw_review_required_items`, `nrw_stale_dmas`) from the API |
| 12 Explanations | EN card, Bangla alert, guarded Claude wording | Good. Available at `GET /api/dma/{id}` (`card_en`, `alert_bn`); Claude wording only on request with `?llm=1` (it can cost money) |
| 17 Load test | Locust 10/25/50 users, CSVs, Prometheus screenshot, LOADTEST.md | Good and honest. 0% errors, p95 29 ms at 25 users. Needs one re-run on the final code (see below) |
| 18 Documents + CI | DATA_NOTE, RESPONSIBLE_DESIGN, DEMO_SCRIPT, CI with Postgres + compose build | Good. **CI is green on `main`** (tests on Postgres + `docker compose build`). Your branch's red run was the Postgres test-isolation bug Arif fixed at 11:42 |

Nothing to fix in those. Thank you.

## Do now (5 minutes)
1. **Sync your branch** (your 3 commits are on `main` with new IDs; this merge is clean):
   ```bash
   git fetch origin && git checkout meherab && git merge origin/main && bash setup.sh
   ```
2. **Still open: ask the organisers how and where we submit** (GitHub link? Drive? form? Private repo OK or add a judge account?) and whether the top-10 presentation is on today. Post the answers in the chat; Arif records them in `docs/PROBLEM.md` §7.

## Your remaining tasks, in this order

| Order | What | Target time | Done when |
|---|---|---|---|
| 1 | **Sync** (first commit or `git stash` anything not pushed yet, because reset discards it): `git fetch origin && git checkout meherab && git reset --hard origin/main` (everything you pushed is on `main` now; this gives you a clean branch) | now | `git log -1` shows `c21da0a` or later |
| 2 | **Tighten `docs/DEMO_SCRIPT.md` with the exact numbers** in the "Task 18a" section below: B gives exactly **3** unique complaints (not "2–5"), GUL confidence **0.60**, MDP **0.45**; add the "B + C together" and resilience-extras parts | 12:00–12:20 | Saikat rehearses from it without asking you anything |
| 3 | **Rubric self-score** in `docs/RULES.md` §3 (first column) | 12:15 | Weakest line named in the chat |
| 4 | **Screenshots for RESPONSIBLE_DESIGN** (billing spike A, heat D, viral reports B) from Saikat's UI, once his pages are merged; until then use the API JSON (`curl -s localhost:8000/api/dma/DMA-JTR-002`) | after the UI merges | 3 images in `docs/img/`, linked from the note |
| 5 | **Re-run the load test on the final code** (`make reset && make loadtest`) and update `docs/LOADTEST.md` + `docs/LOG.md` (the detail page now runs the report NLP too; Arif measured ~24 ms per call, so it should stay well under target) | 14:30–15:00 | New table, "code under test" line updated |
| 6 | Architecture diagram PNG for slides (mermaid.live → `docs/architecture.png`) | after 15:30 | File committed |
| 7 | Second self-score + **submission** (method still to confirm with the organisers!) | 15:15 / by 16:40 | Confirmation screenshot in the chat |

After 15:30 (freeze): final numbers into the documents, fresh-clone check with Saikat, submission.

## Files you own (only touch these)

```
docker-compose.yml   Makefile   .dockerignore   deploy/*
nrw/observability.py   tests/test_observability.py   nrw/explain.py   tests/test_explain.py
loadtest/locustfile.py   loadtest/results/
docs/DATA_NOTE.md   docs/RESPONSIBLE_DESIGN.md   docs/DEMO_SCRIPT.md   docs/LOADTEST.md   docs/architecture.png
docs/RULES.md (§3 self-score only)   .github/workflows/ci.yml
```

## Task 17: load test (exact steps)

1. `make up` (or reuse a running stack), then `make reset`.
2. Write `loadtest/locustfile.py`: one `HttpUser` with `wait_time = between(0.1, 0.5)`. In `on_start`, read the DMA ids from `GET /api/queue`. Tasks: `GET /api/queue` (weight 8) and `GET /api/dma/{random id}` (weight 2). Name the detail request `/api/dma/[id]` so Locust groups it.
3. `make loadtest` runs 10, 25 and 50 users for 60 s each and writes `loadtest/results/u10_stats.csv` and the rest. Watch Docker Desktop CPU; close other apps first.
4. Take one Prometheus screenshot during the 50-user run (query: `rate(nrw_http_requests_total[30s])`, Graph tab).
5. `docs/LOADTEST.md`: method (tool, endpoints, weights, duration, machine: MacBook, 16 GB RAM, Docker Desktop default resources), a results table per level (p50, p95, p99 in ms, requests/s, failures %), the screenshot, and one paragraph on what it means. Target: 0% errors and p95 < 300 ms at 25 users. Copy the numbers into the load-test table in `docs/LOG.md`.
6. If p95 is bad, tell Arif (the queue is served from a cache, so `/api/queue` should be fast; the detail page reads the DB).

## Task 18a: DEMO_SCRIPT (real numbers from the system at 11:40)

Write it as numbered clicks for Saikat plus one line to say at each step. Always start from **Reset** (Scenarios page) so numbers match.

**Baseline (clock 1 Dec 2025 16:30 UTC = 22:30 local)**
- #1 DMA-GUL-014 priority 66.6, confidence 0.85 (high): night-flow drift + suspected physical loss + pressure drop + aged work order (WO-8831 open 13.4 days) + report cluster. Crew plan: CREW-N1 slot 1/2, acoustic survey, verify before excavation.
- #2 DMA-MDP-007 priority 42.5, confidence 0.85: biggest loss (night flow 23.4 vs about 14.9 kL/h). CREW-N1 slot 2/2. The heat surge on 29 Nov is correctly *not* called a leak.
- Everything else is near 0. "Only one night crew is free, so the two slots go to the two real leaks."

**Scenario B (report flood)**: Replay B → clock 18:00 UTC.
- DHN-003 moves up to #3 but with confidence **0.45 (low)**, **REVIEW REQUIRED**, rule **R1** (reports without hydraulic support).
- Evidence: "10 reports in 18 min → 3 unique complaints; 8 of 10 from social media", pattern *viral repetition*.
- Conflict shown: reports say "no water", but night flow is 12.4 vs a 12.36 baseline and the live pressure feed is normal.
- Next step: **Verify first** (call back reporters, check the pressure logger). Crew: none tonight. Top 2 stay GUL and MDP.
- Say: "We don't let a viral post take the only crew."

**Scenario C (stale pressure)**: Reset, then Replay C → banner **ingest degraded**.
- GUL: confidence 0.60 (medium), REVIEW REQUIRED, caveat "Pressure feed SNS-GUL-14A stale since 14:32 UTC (20:32 local), 3 h 28 min…; hydraulic view frozen at 14:32", last known metrics kept (observed 1 Dec 00:00).
- MDP: confidence 0.45 (low), feed offline since 10:05 UTC → "Human review first; no crew suggested".
- DHN: unaffected (its feed is live). Say: "Degraded per DMA, not globally, and no false certainty."

**B + C together (tie-break)**: Reset → Replay B → Replay C. Both behaviours appear in the same queue.

**Resilience extras** (Health page or terminal):
- Reports role switched off → every item says "gap: citizen reports role unavailable", confidence drops.
- Fusion switched off → fallback ranker banner, every item review required.
- `docker compose stop db` → read-only snapshot banner; `start db` → recovers.

**Other scenarios** (if asked):
- A: JTR-002 "billing artifact, not a leak: consumption 612 vs usual 443 while inflow stayed flat (462 vs 457); apparent loss −150", next step meter/billing review.
- D: MDP "two causes at once: leak continues (night flow +63%, loss ~167 kL/day) and heat demand adds on top".
- E: WO-8831 closed (leak_repaired), GUL case closed in the audit by `system:wo_update WO-8831`, GUL drops to priority 9.9 with "monitor 48 h".

## Task 18b: DATA_NOTE (what it must say)
- **Extended history:** 42 days per DMA before its first real row (GUL/DHN/MDP 17 Oct–27 Nov 2025; others 20 Oct–30 Nov), seed 42. Anchored on each DMA's first real row. Weekday factor (Fri 0.96, Sat 0.98), noise 1.5% on consumption, 8% on loss, 2% on night flow, night flow always below inflow/24. Labelled `source=generated`, `ground_truth_tag=generated_normal`. File: `data/generated/dma_metrics_history.csv` (336 rows). Code: `nrw/datagen.py`.
- **Original rows unchanged** (a test checks it); scenario rows are labelled `scenario_A`…`scenario_E`.
- **Quirks handled:** pipe-separated flags, literal `null`, partial `duplicate_of`, wrong language labels (RPT-1010 and RPT-1020 are Banglish marked `en`), missing hints/locations, flags-only overlays in C, negative apparent loss on billing days, the 6 invalid rows (one reason each).
- **Ground truth:** `ground_truth_tag` and `holdout_injection.csv` are used only in tests (all 5 starter tags and both holdout rows agree with our patterns); no threshold was tuned on them.
- **Limitations:** synthetic data; 4 real days at most; only 2 polygons; no hydraulic model; reports have no history to learn a normal rate; weekday factors are assumptions; the README says Scenario A is DHN on 30 Nov while the file is JTR on 2 Dec (we handle both).
- **Public data:** none used.

## Task 18c: RESPONSIBLE_DESIGN (what it must say)
- **Never:** dispatch crews, assign cases, change bills, control valves, claim theft or fraud. `illegal_connection_review` appears only as "connection review (category only)".
- **Human review fires when:** confidence < 0.60, or any of R1 (reports without hydraulic support), R2 (billing artifact), R3 (stale/offline feed), R6 (role down), or the fallback ranker is in use.
- **Wording:** "suspected loss", "needs verification", "unusual pattern"; a test scans every card and alert for banned words.
- **LLM:** optional; it only rewords stored evidence. Every number must exist in the evidence or the template is shown instead; the UI labels it "AI wording from evidence fields".
- **False positives we catch** (screenshots from the UI once Saikat's pages are merged): billing spike (A), heat demand (MDP 29 Nov, D), viral reports (B).
- **Privacy:** synthetic IDs only; phone numbers and emails are masked in logs; report text in logs is cut to 40 characters.

## Task 18d: CI
`.github/workflows/ci.yml` on push and pull request:
- Service `postgres:16` with `POSTGRES_USER=nrw`, `POSTGRES_PASSWORD=nrw_ci`, `POSTGRES_DB=nrw`, port 5432, health option `pg_isready`.
- Steps: checkout, `actions/setup-python` 3.11, `pip install -r requirements-dev.txt`, `pytest -q` with env `NRW_TEST_DATABASE_URL=postgresql+psycopg://nrw:nrw_ci@localhost:5432/nrw`.
- The same tests run on SQLite locally and on Postgres in CI. Checked by Arif at 11:50: all 102 tests pass on Postgres 16 and on SQLite.

## Prompt to paste into your agent (Claude Code or Puku)

```
You are helping Meherab (team Token Effort) in the NeuraHack 2026 Final. Read AGENTS.md, team/meherab/README.md,
docs/ARCHITECTURE.md and docs/PLAN.md. We are on branch `meherab`. Do the task I name from the "remaining tasks"
table only, touching only the files under "Files you own". Never push to main. Commit messages: imperative subject,
no Co-Authored-By or AI-attribution lines. Ask before spending money on the API.
```
