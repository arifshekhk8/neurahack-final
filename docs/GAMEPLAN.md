# Game plan: Fri 4 Dec 2026, 10:00–17:00 (deadline 17:00 sharp)

What we build is in [ARCHITECTURE.md](ARCHITECTURE.md). The tasks, with tests, are in [PLAN.md](PLAN.md). This page is who, when, and how we decide.

## Who does what

| Person | Stream | Tasks in [PLAN.md](PLAN.md) | Also owns |
|---|---|---|---|
| **Arif** (+ Claude Code, 2 sessions) | Backend and intelligence (critical path) | 1–11: store, ingest, history, 4 roles, fusion, cases, scenarios, API, CLI | Integration; keeps `main` green; answers API contract questions |
| **Saikat** (+ agent) | Operator app and validation | 14 UI (queue, case, map, scenarios, health), 16 validation report | Demo driver; rehearses B and C; fresh-clone test at 15:30 |
| **Meherab** (leader, + agent) | Deploy, proof and docs | 12 explanations + Bangla, 13 observability module, 15 Docker Compose, 17 load test, 18 documents + CI | Talks to the organisers; scope and time calls; self-scores against the rubric; submits |

Each stream works in its own files (see the File lines in PLAN.md), so merges stay easy. The contracts in ARCHITECTURE §6 are the handshake: the UI and the explanations build against them with mock data until the API is up.

## Time plan

| Time | Phase | Done when (checkpoint) |
|---|---|---|
| 10:00–10:50 | Read, analyse, plan, restructure the repo, reinstall Docker | ✅ Plan agreed, roles confirmed |
| 10:50–12:15 | **Thin slice end to end.** Arif: Tasks 1, 2, 3, 4, a thin 8 (temporal + impact), then `/health` and `/api/queue` by **11:45**. Saikat: queue page on mock JSON, then live. Meherab: Dockerfile + compose (api, ui, Postgres, Prometheus) against the API; Task 13; DATA_NOTE draft | **CP1 12:15:** `docker compose up` shows a ranked queue with factors in the UI. Tag `good-1215` |
| 12:15–13:45 | **Scenarios and cases.** Arif: Tasks 5, 6, 7, full 8, 9, 10, rest of 11. Saikat: case page + scenario page. Meherab: Task 12, Prometheus, RESPONSIBLE_DESIGN draft | **CP2 13:45:** B and C replay correctly in the UI; one case goes assign → acknowledge → close with audit. Tag `good-1345` |
| 13:00–14:00 | Lunch in shifts (never all away; one person always has the stack running) | |
| 13:45–15:30 | **Resilience, proof, polish.** Fault switches and fallback demo; A, D, E; map; Bangla alert in the UI; LLM wording (if time); Task 16 validation numbers; Task 17 load test; CI | **CP3 15:15:** every line of [CHECKLIST.md](CHECKLIST.md) §1 can be shown live. Tag `good-1515` |
| **15:30** | **FEATURE FREEZE.** From here: fixes, documents, rehearsal only | |
| 15:30–16:15 | Fresh-clone test (Saikat, in `/tmp/fresh`, `docker compose up --build`, no `.env`). Final docs: architecture diagram, data note, responsible design, validation, load test, demo script. Rehearse B and C twice, and B+C together once | Package re-runs from scratch |
| 16:15–16:40 | Final pass of [CHECKLIST.md](CHECKLIST.md) §2–3. Push, tag `final`. Submit (method: still to confirm with the organisers) | **Submitted by 16:40** (20 min margin) |
| 16:40–17:00 | Buffer. Keep the stack running for the live demo; record a 2-minute backup video of B and C | |

Presentation: planned later (after submission), see [PRESENTATION.md](PRESENTATION.md).

## Rules for decisions

1. **The leader decides** scope and timing when we disagree. Discuss for at most 3 minutes.
2. **The rubric is the scoreboard.** Intelligence + fusion 25, app + cases 20, ingest + scenarios 15, resilience 15, deploy + load test 15, docs 10. Before adding anything, ask which line it moves.
3. **Valid first, clever later.** Never be more than 30 minutes away from a working `docker compose up`. Tag good states: `git tag good-HHMM && git push --tags`.
4. **Timebox every task** (PLAN.md shows the box). Over the box with no result → cut list, then move on.
5. **B and C are sacred.** The judge picks one live. Rehearse both from a fresh reset.
6. **Nothing manual in what judges see.** Every number in the UI and the documents comes from code that re-runs.
7. **Ask the organisers in writing** about anything unclear; note the answer in [RULES.md](RULES.md).

## How we work

- **Stand-up every 45 minutes** (5 min): what works now, the blocker, the next task. The leader keeps time.
- **One group chat** for links and decisions; each decision also gets a line in [LOG.md](LOG.md).
- **Interrupt at once for:** an API contract change, a broken `main`, a rule question, anything costing money.
- **Git:** Arif works on `main` and is the only one who merges into it. Meherab and Saikat work on branches `meherab` and `saikat` and open pull requests; Arif reviews and merges within about 15 minutes (flow in [team/README.md](../team/README.md)). Small commits with clear messages; no AI-attribution lines. Run `.venv/bin/python -m pytest -q` before pushing.
- **AI agents** (Claude Code, Puku) read [AGENTS.md](../AGENTS.md). Give each one task from PLAN.md with its file names, and review the diff before committing.

## Checkpoint questions (every stand-up)

- Does `docker compose up` still work on `main`? Is the last good state tagged?
- Can we replay B and C right now?
- What is the single most valuable next step for the rubric?
- Are we on time for the 15:30 freeze? If not, what do we cut (PLAN.md cut list)?
