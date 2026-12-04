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

## Milestones and checkpoints

| Time | Checkpoint | State | Tag |
|---|---|---|---|
| | CP1: thin slice in Docker | | |
| | CP2: B and C replay + case flow | | |
| | CP3: checklist §1 showable | | |
| | Freeze 15:30 | | |
| | Submitted | | |

## Validation runs

| # | Time | What | Result | Takeaway |
|---|---|---|---|---|
| V1 | | | | |

## Load-test runs

| # | Time | Users | p50 / p95 / p99 (ms) | RPS | Errors | Notes |
|---|---|---|---|---|---|---|
| L1 | 11:19 | 10 | 3 / 24 / 54 | 10.2 | 0% | compose stack, main 8e7a437 + meherab; 2 of 4 roles merged |
| L2 | 11:20 | 25 | 3 / 29 / 83 | 25.5 | 0% | target p95 < 300 ms met |
| L3 | 11:21 | 50 | 5 / 78 / 170 | 50.5 | 0% | /api/dma p99 380 ms (DB reads), queue p99 110 ms |

## API spending

| Time | Model | Calls | What for | Cost | Running total |
|---|---|---|---|---|---|
| | | | | | |
