# Log (newest at the bottom; times are BST, UTC+6)

Write a line after every milestone, validation run and decision. The README, documents and slides take their numbers from here.

## Decisions

| Time | Decision | Why | Who |
|---|---|---|---|
| 10:00 | Problem received: Water Loss & Leak Prioritization Command Platform (7 h, deadline 17:00) | Organisers' email + PDF | All |
| 10:20 | Deadline 17:00 today; demo on our laptop (judges may re-run); internet on; LLM API allowed | Organisers / team | Arif |
| 10:25 | Docker Desktop app had been deleted (only broken links in `/usr/local/bin`); reinstalled with `brew install --cask --no-binaries docker-desktop` | Deployment is 15 rubric points | Arif |
| 10:30 | Repo rebuilt for this problem: removed the Kaggle scripts, the old toolkit, prompts, notebooks, the playbooks and the optimisation, tools, lessons and team docs; added the `nrw/` package skeleton, `ui/`, the data pack under `data/Data_Pack/` (committed, synthetic, needed for a clean-clone run) and the brief PDF | CPU-only app build; nothing from the ML prep applies | Arif |
| 10:45 | Stack: FastAPI + pandas/scikit-learn backend, Streamlit UI, Docker Compose + Prometheus, Locust | Fastest for 3 Python people; covers every rubric line | Arif |
| 11:05 | Database: **PostgreSQL 16** in Docker (SQLAlchemy Core, portable SQL; SQLite only for fast local tests) instead of SQLite everywhere | Lets us show the "DB issue" resilience case live (`docker compose stop db` → read-only snapshot → auto-reconnect), safe concurrent case actions, production-like stack for the deployment marks | Arif |
| 11:05 | Teammates work on their own branches (`meherab`, `saikat`) with briefs in `team/<name>/`; Arif reviews and merges into `main` | Keeps `main` always runnable; one integrator | Arif |
| 11:05 | Build method: native (Arif + Claude Code builds Tasks 1–11 in one session, one review at the end) | Tasks share contracts; fastest to CP1 | Arif |
| 10:45 | Design and plan written: [ARCHITECTURE.md](ARCHITECTURE.md), [PLAN.md](PLAN.md), [GAMEPLAN.md](GAMEPLAN.md) | | Arif |
| 11:45 | Task 16 (validation report) moved from Saikat to Arif; backend finished early and the UI is the biggest risk | Saikat focuses on UI + demo | Arif |
| 11:50 | Full test suite verified on Postgres 16 as well as SQLite (102/102 each) | CI can run on Postgres | Arif |
| 11:56 | Meherab's load test (Task 17) and documents + CI (Task 18) reviewed and cherry-picked onto main; CI green on main (tests on Postgres + compose build) | Keeps main's history free of duplicate commits | Arif |
| 12:20 | Arif built a second operator console (`ui_arif/`, port 8502) while Saikat finishes `ui/`; both will be compared on the same data and the better one kept | UI is 20 rubric points and the live demo; removes the single point of failure | Arif |
| 12:35 | Saikat's operator console (PR #1, 8 commits) reviewed and merged: owned files only, CI green, 118 tests with main, checked live on B+C. Both consoles now on main (ui :8501, ui_arif :8502) for the comparison | Keep his work in history; compare on equal terms | Arif |
| 12:38 | Fixed Bangla alert showing four pattern names in English (both UIs use it) | Found while reviewing Saikat's case page | Arif |
| 12:58 | Fresh-clone test passed: new clone in /tmp/fresh, no .env, `docker compose up --build` → health ok (4 roles, llm disabled), same queue, console 8501, Prometheus ready, replay C degraded, CLI works in the container | Judges can re-run it from the repo | Arif |
| 13:40 | Requirements trace written (docs/REQUIREMENTS_TRACE.md); 4 gaps found: false-positive outcomes, Banglish alert, written end-to-end flows, Grafana | Check the build against every line of the brief | Arif |
| 13:48 | Console simplified: no sidebar, five big tabs, tonight's plan first, one card per important area with a plain headline and an Open button, case page led by a plain summary and a simple action box; resolve/close ask for an outcome incl. false positives | User feedback: the UI was hard to use | Arif |
| 14:26 | Grafana added with a provisioned 12-panel dashboard (:3000, no login) | Brief recommends Prometheus/Grafana-style tooling | Arif |
| 14:40 | All four gaps closed; screenshots, demo script, README refreshed | | Arif |
| 14:36 | Fresh-clone test repeated with Grafana: no .env, health ok, console 8501, Grafana dashboard provisioned, Prometheus ready, replay B → DHN low + review, Banglish alert served | Compose changed, so re-verified | Arif |
| 15:00 | Real Claude calls verified: the explanation silently fell back to the template because Haiku 5.5 used the whole 400-token budget on thinking; fixed (effort low, 2000 tokens, no cached failures, prompt tweak). GUL and DHN explanations in 5-7 s, grounded and guard-checked | Found while answering 'are we using the API key?' | Arif |

## Milestones and checkpoints

| Time | Checkpoint | State | Tag |
|---|---|---|---|
| 11:28 | CP1: thin slice in Docker | ✅ Early (target 12:15). `docker compose up --build` on Arif's Mac: api, ui, Postgres, Prometheus up; `/health` ok with all 4 roles; queue identical on Postgres and SQLite (GUL 66.6, MDP 42.5); Scenario C → GUL 0.60 frozen 14:32, MDP 0.45 frozen 10:05; **live DB outage**: `docker compose stop db` → queue read-only, health degraded, case action 503; `start db` → recovered in 1 s, writes 200. Backend Tasks 1–11 done; Meherab's Tasks 12, 13, 15 reviewed and merged; 102 tests pass | — |
| 11:28 | CP2 (backend part): B and C replay + case flow via API | ✅ API side done (acceptance tests for A–E, case assign → close with audit). UI part pending (Saikat) | — |
| 12:58 | CP3: checklist §1 showable | ✅ Final console chosen (option A), Saikat's ideas folded in, load test re-run (0% errors), screenshots, README, fresh-clone test passed | good-1258 |
| | Freeze 15:30 | | |
| | Submitted | | |

## Validation runs

| # | Time | What | Result | Takeaway |
|---|---|---|---|---|
| V1 | 11:55 | Synthetic validation set (24 DMAs x 60 days, seed 7), production roles + fusion | Leak P 1.00 / R 0.88; billing 1.00 / 1.00 (unflagged too); heat P 0.17 / R 0.33; 0 leak calls on billing/heat days; R1 on 4/4 no-leak floods, 0/2 wrongly with leak; top-10 hit 0.80 | Two weaknesses: long leaks absorbed into baseline; demand surge fooled by weekday swings |
| V2 | 12:05 | Same set after the two logic fixes | Leak P 1.00 / R 0.97; heat P 1.00 / R 0.67; top-10 hit 1.00, 0 false alarms; all 106 tests green incl. starter tags + holdout | Kept. Details in docs/VALIDATION.md |

## Load-test runs

| # | Time | Users | p50 / p95 / p99 (ms) | RPS | Errors | Notes |
|---|---|---|---|---|---|---|
| L1 | 11:19 | 10 | 3 / 24 / 54 | 10.2 | 0% | compose stack, main 8e7a437 + meherab; 2 of 4 roles merged |
| L2 | 11:20 | 25 | 3 / 29 / 83 | 25.5 | 0% | target p95 < 300 ms met |
| L3 | 11:21 | 50 | 5 / 78 / 170 | 50.5 | 0% | /api/dma p99 380 ms (DB reads), queue p99 110 ms |
| L4 | 12:47 | 10 | 7 / 55 / 66 | 10.1 | 0% | final code (all 4 roles, NLP on detail page), Apple M4 Mac |
| L5 | 12:48 | 25 | 6 / 57 / 89 | 24.6 | 0% | target p95 < 300 ms met; queue p95 9 ms, detail p95 87 ms |
| L6 | 12:50 | 50 | 3 / 52 / 89 | 48.3 | 0% | queue p95 8 ms, detail p95 87 ms |

## API spending

| Time | Model | Calls | What for | Cost | Running total |
|---|---|---|---|---|---|
| 15:00 | claude-haiku-5-5 | 5 | debugging + verifying the explanation feature | < $0.01 | < $0.01 |

## Local role dashboard test

- Added a view switch for Operator, Control Room, Crew and NRW Analyst. Manual reviews, field assignments and analyst findings share the case audit. Named users can return tasks with a reason and hand work off to a crew.
- All 129 tests passed. The running Docker console rendered all four views and loaded the pending review from the existing PostgreSQL database.

## Role dashboard integration with `main` at `634f4b8`

- Kept the new console layout, case reopening rules and map zoom alongside the four role dashboards. Returned and resolved work releases crew capacity, and closure summaries continue to show the closure action after later analyst findings.
- All 134 tests passed. The rebuilt Docker console rendered all four views and loaded the saved replay from PostgreSQL. Prometheus and Grafana remained available.
