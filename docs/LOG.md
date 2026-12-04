# Log (newest at the bottom; times are BST, UTC+6)

Write a line after every milestone, validation run and decision. The README, documents and slides take their numbers from here.

## Decisions

| Time | Decision | Why | Who |
|---|---|---|---|
| 10:00 | Problem received: Water Loss & Leak Prioritization Command Platform (7 h, deadline 17:00) | Organisers' email + PDF | All |
| 10:20 | Deadline 17:00 today; demo on our laptop (judges may re-run); internet on; LLM API allowed | Organisers / team | Arif |
| 10:25 | Docker Desktop app had been deleted (only broken links in `/usr/local/bin`); reinstalled with `brew install --cask --no-binaries docker-desktop` | Deployment is 15 rubric points | Arif |
| 10:30 | Repo rebuilt for this problem: removed the Kaggle scripts, the old toolkit, prompts, notebooks, the playbooks and the optimisation, tools, lessons and team docs; added the `nrw/` package skeleton, `ui/`, the data pack under `data/Data_Pack/` (committed, synthetic, needed for a clean-clone run) and the brief PDF | CPU-only app build; nothing from the ML prep applies | Arif |
| 10:45 | Stack: FastAPI + SQLite + pandas/scikit-learn backend, Streamlit UI, Docker Compose + Prometheus, Locust | Fastest for 3 Python people; covers every rubric line | Arif |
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
| L1 | | | | | | |

## API spending

| Time | Model | Calls | What for | Cost | Running total |
|---|---|---|---|---|---|
| | | | | | |
