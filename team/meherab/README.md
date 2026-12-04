# Meherab's brief: deploy, proof and documents (+ team lead)

**Branch:** `meherab` · **Flow:** [team/README.md](../README.md) (push to your branch, open a PR, Arif merges) · **Deadline:** submit by 16:40, hard stop 17:00

You own 40 of the 100 rubric points directly: deployment, observability and load test (15), most of resilience (15) and documentation (10). You also own the leader jobs: talking to the organisers, scope and time calls, self-scoring, submitting.

## Do first (10:55–11:05)
1. **Ask the organisers how and where we submit** (GitHub link? Drive? form? Is a private repo OK, or do we add a judge account?). Post the answer in the chat; Arif writes it into `docs/PROBLEM.md` §7 and `docs/RULES.md` §1.
2. Ask whether the top-10 presentation is still on today and how long it is.
3. `git fetch origin && git checkout meherab && bash setup.sh`

## Your tasks, in this order

| Order | Task in [docs/PLAN.md](../../docs/PLAN.md) | Target time | Read first |
|---|---|---|---|
| 1 | **Task 15: Docker Compose** (api, ui, Postgres, Prometheus) | 11:05–12:00 (CP1 at 12:15 needs it) | ARCHITECTURE §3, §4 (why Postgres), §14 |
| 2 | **Task 13: observability module** (redact, JSON event log, Prometheus metrics) | 12:00–12:30 | ARCHITECTURE §14 |
| 3 | **Task 12: explanations** (EN card, **Bangla alert**, guarded Claude wording) | 12:30–13:30 | ARCHITECTURE §12, §16 |
| 4 | **Task 17: load test** (Locust, 10/25/50 users) + `docs/LOADTEST.md` | 13:45–14:30 | ARCHITECTURE §15 |
| 5 | **Task 18: documents + CI** (DATA_NOTE, RESPONSIBLE_DESIGN, DEMO_SCRIPT, GitHub Actions with Postgres) | drafts 14:30–15:30, final numbers 15:30–16:15 | ARCHITECTURE §8, §16; PROBLEM.md |
| — | Rubric self-score in `docs/RULES.md` §3 | 12:15 and 15:15 | |

## Files you own (only touch these)

```
docker-compose.yml   Makefile   .dockerignore   deploy/Dockerfile   deploy/prometheus.yml
nrw/observability.py   tests/test_observability.py
nrw/explain.py         tests/test_explain.py
loadtest/locustfile.py   loadtest/results/
docs/DATA_NOTE.md   docs/RESPONSIBLE_DESIGN.md   docs/DEMO_SCRIPT.md   docs/LOADTEST.md
.github/workflows/ci.yml
```

## Notes per task

**Task 15 (Docker).** The exact decisions are in PLAN.md Task 15. Before Arif's API lands (about 11:45), check that `db` and `prometheus` start and that the image builds. After `git merge origin/main`, the `api` service runs `uvicorn nrw.api:app --host 0.0.0.0 --port 8000`. The Postgres password comes from `${POSTGRES_PASSWORD:-nrw_local_only}`; never write a real secret into the compose file. **The DB-outage demo** (Step 4: `docker compose stop db` → read-only snapshot → `start db` → recovers) is one of our strongest resilience moments, so make sure it works and time it.

**Task 13 (observability).** One self-contained file. Arif wires `metrics_middleware(app)` and `log_event` into the API, so keep exactly the names in PLAN.md Task 13. Metric names are fixed in ARCHITECTURE §14 (Prometheus and the UI health page read them).

**Task 12 (explanations).** Build against `tests/fixtures/queue_sample.json` (load an item with `QueueItem(**data["items"][1])` once `nrw/contracts.py` is on `main`). The Bangla alert should read like the sample in the brief (`docs/problem_statement.pdf` page 4), with Bangla digits and the confidence word (উচ্চ / মাঝারি / কম). Write the wording yourself; you'll do it better than a model. Before writing the Claude call, ask your agent to load the `claude-api` skill. Use `settings.llm_model` (default `claude-haiku-5-5`) and the key from `.env`. The **number guard** is required: any number not in the evidence means falling back to the template. It costs cents; log the cost in `docs/LOG.md`.

**Task 17 (load test).** Run it against the compose stack, not the dev server. Record the numbers in `docs/LOG.md` (load-test table) and `docs/LOADTEST.md`. Take one Prometheus screenshot during the run.

**Task 18 (documents).** Plain English for a judge who has 2 minutes. DATA_NOTE must say exactly how we generated history (ARCHITECTURE §8), that original rows are unchanged, and how `ground_truth_tag` and the holdout are used (tests only). RESPONSIBLE_DESIGN covers what the system never does, when it asks for human review, the wording rules, and known false positives (billing spike, demand surge, viral reports) with screenshots from the UI. DEMO_SCRIPT is click-by-click for B, for C, and for B+C together, with the expected numbers from ARCHITECTURE §7.

## Prompt to paste into your agent (Claude Code or Puku)

```
You are helping Meherab (team Token Effort) in the NeuraHack 2026 Final. Read AGENTS.md, team/meherab/README.md,
docs/ARCHITECTURE.md and docs/PLAN.md. We are on branch `meherab`. Do PLAN.md Task <N> only, test first,
touching only the files listed under "Files you own" in team/meherab/README.md. Never push to main.
Commit messages: imperative subject, no Co-Authored-By or AI-attribution lines. Ask before spending money on the API.
```
