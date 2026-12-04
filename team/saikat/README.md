# Saikat's brief: operator app and the live demo

**Branch:** `saikat` · **Flow:** [team/README.md](../README.md) (push to your branch, open a PR, Arif merges) · **Deadline:** UI complete by the 15:30 freeze

The judges score the operator app and case workflow at **20 points**, and they watch you drive the **live demo of Scenario B or C**. The UI is the face of everything Arif builds: if a signal isn't visible on screen, the judges won't count it.

## Status (12:55)
The team chose the leak priority console (option A). It is now the single UI in `ui/` on port 8501 and includes three ideas from your version (latest-measurements table, per-role points on each row, disabled writes while the DB is down). Your PR #1 is merged, so your commits stay in the history (merge `117bcd3`). All build work is finished; the demo is in `docs/DEMO_SCRIPT.md`.

## Note (12:20): a second console exists for comparison
Arif built an operator console in `ui_arif/` (Docker: http://localhost:8502) so the team is not blocked. **Keep building yours in `ui/`**; when you are done we compare both on the same live data and keep the better one (or the best parts of each). Its tests are in `tests/test_ui_arif.py` if you want ideas for yours (AppTest against a live API server).

## Do first (10:55–11:05)
`git fetch origin && git checkout saikat && bash setup.sh`, then read ARCHITECTURE §1, §6 (data shapes), §7 (scenarios and their expected outcomes) and §13 (endpoints).

## Your tasks, in this order

| Order | What | Target time | Done when |
|---|---|---|---|
| 1 | **Queue page** on mock data (`MOCK=1` reads `tests/fixtures/queue_sample.json`) | 11:05–11:45 | Ranked table with priority, confidence badge, review flag, patterns, factor bars, crew plan box, clock banner |
| 2 | Switch the queue page to the **live API** (`git merge origin/main`, run the API locally) | 11:45–12:15 | **CP1:** the queue page shows the real queue |
| 3 | **Case page**: EN card, Bangla alert, conflicts, alternatives, caveats, night-flow/loss chart, **action buttons**, audit table | 12:15–13:15 | Assign → acknowledge → close works and the audit shows it |
| 4 | **Scenarios & ingest page**: Replay A–E, Reset, upload, rejection log | 13:15–13:45 | **CP2:** B and C replay from the UI and the queue changes as ARCHITECTURE §7 says |
| 5 | **Health page**: `/health` components, fault switches (reports, fusion, llm, db), the snapshot/fallback banners | 13:45–14:30 | Turning "reports down" shows the gap caveat; "fusion down" shows the fallback banner |
| 6 | **Map page** (pydeck): centroids sized by priority, coloured by band; 2 polygons; critical sites; reports | 14:30–15:00 | Map renders from `/api/map` |
| 7 | ~~Task 16: validation report~~ **moved to Arif (11:45)** so you can focus on the UI | — | — |
| 8 | **Fresh-clone test** and **rehearse B, C, and B+C** from a fresh reset | 15:30–16:15 | You can run each in under 2 minutes without notes |

Full page requirements: PLAN.md Task 14. Validation details: PLAN.md Task 16.

## Files you own (only touch these)

```
ui/app.py   ui/pages/*.py   ui/*.py          (split pages into files if app.py grows)
tests/test_ui_smoke.py
(nrw/validation.py and docs/VALIDATION.md moved to Arif at 11:45)
```

## Notes

- **The UI talks to the API only** (`API_URL`, default `http://localhost:8000`). Never import from `nrw/` in the UI; that keeps the "app + backend" split real for the judges.
- **Show uncertainty loudly.** `review_required` is a red badge; `confidence_band` is a coloured chip; `frozen_since` and `caveats` show in a yellow box at the top of the case. `global_ingest_status != "ok"`, `fallback` and `read_only` each get a full-width banner. This is what scenarios B and C are judged on.
- **Factor bars** come from `item.factors` (temporal / hydraulic / reports / impact_uplift; they sum to `priority`). This is how judges see "≥3 roles that all affect rank".
- **Times:** show UTC and local (UTC+6) side by side, e.g. `14:32 UTC (20:32 local)`.
- **Actions:** every case action sends an `actor` name (a text box at the top of the sidebar, e.g. "coordinator: Meherab"). The UI never assigns anything by itself.
- **Chart:** colour points by `source` (generated = grey, original = blue, scenario = orange) so judges see the labelled extended history.
- **Running the backend locally** (after the API merges, about 11:45): `.venv/bin/uvicorn nrw.api:app --port 8000`, then `API_URL=http://localhost:8000 .venv/bin/streamlit run ui/app.py`.
- **Validation report (Task 16)** is now Arif's. Your whole focus is the UI and the live demo.

## Prompt to paste into your agent (Claude Code or Puku)

```
You are helping Saikat (team Token Effort) in the NeuraHack 2026 Final. Read AGENTS.md, team/saikat/README.md,
docs/ARCHITECTURE.md (sections 6, 7, 13) and docs/PLAN.md Task 14. We are on branch `saikat`. Build the Streamlit
operator app in ui/ against the API contract; until the API is live, read tests/fixtures/queue_sample.json when MOCK=1.
Touch only the files listed under "Files you own". Never push to main. Commit messages: imperative subject,
no Co-Authored-By or AI-attribution lines.
```
