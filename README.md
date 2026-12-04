# Water Loss & Leak Prioritization Command Platform

**Team Token Effort** (Md. Meherab Hossain Talukder, Saikat, Md Arif Shekh) · NeuraHack 2026 Final, NSU · Fri 4 Dec 2026, 10:00–17:00

A decision-support platform for a city water utility's control room. It reads imperfect signals (DMA meter metrics, pressure events, work orders, citizen reports in Bangla, English and Banglish). Four intelligence roles judge where water is probably being lost. A fusion policy turns their outputs into a **ranked investigation queue** with evidence, a confidence level and a `review_required` flag. Humans own every case. When a feed goes stale or a model fails, the platform says so and lowers its confidence instead of guessing.

> 🚧 **Being built today.** Design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Tasks: [docs/PLAN.md](docs/PLAN.md) · Timeline and owners: [docs/GAMEPLAN.md](docs/GAMEPLAN.md)

## Run it (one command)

Prerequisites: Docker Desktop (with Compose v2), about 2 GB free. No API key needed; an optional Claude key in `.env` adds plain-language wording.

```bash
git clone https://github.com/arifshekhk8/neurahack-final.git && cd neurahack-final
docker compose up --build          # API :8000 · operator UI :8501 · Arif's console :8502 · Prometheus :9090 · Postgres (internal)
```

On start the API loads the Data_Pack baseline from `data/Data_Pack/` and the labelled generated history from `data/generated/`, then runs the fusion. Check health with `curl -s localhost:8000/health`, or open http://localhost:8501.

**Replay a scenario:** in the UI, open *Scenarios* and click *Replay B* or *Replay C*. Or use `make replay S=B`, or `curl -X POST localhost:8000/api/scenarios/B/replay`. *Reset* goes back to the baseline.

**Without Docker:** `bash setup.sh && make dev`. **Tests:** `.venv/bin/python -m pytest -q`. **Load test:** `make loadtest`.

## Documents

| File | What it is |
|---|---|
| [docs/PROBLEM.md](docs/PROBLEM.md) | The brief in our words: data, deliverables, rubric, open questions |
| [docs/RULES.md](docs/RULES.md) | The brief's rules, our red lines, rubric self-score |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture diagram, data flow, roles, fusion policy, API |
| [docs/PLAN.md](docs/PLAN.md) | Implementation tasks with tests |
| [docs/GAMEPLAN.md](docs/GAMEPLAN.md) | Who does what, timeline, checkpoints |
| [docs/CHECKLIST.md](docs/CHECKLIST.md) | Pre-demo checklist, deliverables, submission check |
| [docs/DECLARATIONS.md](docs/DECLARATIONS.md) | Every external resource we use |
| [docs/LOG.md](docs/LOG.md) | Decisions, checkpoints, validation and load-test runs |
| [team/](team/README.md) | Briefs for Meherab and Saikat, and how their branches get reviewed and merged |
| `docs/DATA_NOTE.md`, `docs/RESPONSIBLE_DESIGN.md`, `docs/VALIDATION.md`, `docs/LOADTEST.md`, `docs/DEMO_SCRIPT.md` | Judged deliverables (written during the day) |
| [docs/problem_statement.pdf](docs/problem_statement.pdf) | The organisers' brief |

## Layout

```
nrw/                 backend package (FastAPI + intelligence)
  ingest/            schema validation, loaders, scenario replay A-E
  roles/             temporal.py, hydraulic.py, reports.py, impact.py  (the 4 intelligence roles)
  fusion.py          policy layer: weights, conflict rules R1-R8, confidence, fallback ranker
  cases.py           human-owned case workflow + audit
  explain.py         evidence card, Bangla alert, guarded LLM wording
  observability.py   redacted JSON event log, Prometheus metrics
  api.py, cli.py     HTTP API and command line
ui/                  Streamlit operator app by Saikat (talks to the API only)
ui_arif/             Arif's operator console, built in parallel for comparison (port 8502)
deploy/              Dockerfile, prometheus.yml
loadtest/            Locust file + results
tests/               pytest: ingest, roles, fusion, cases, scenarios A-E, API
data/Data_Pack/      organisers' pack, unchanged (synthetic)
data/generated/      our labelled extended history (synthetic, seed 42)
data/runtime/        event log, cached queue snapshot, and the SQLite DB when run without Docker (git-ignored)
docs/                plans, judged documents, log
team/                per-person briefs (meherab/, saikat/) and the branch + review flow
```

## Responsible design in one paragraph

The platform **suggests and never acts**. It does not dispatch crews, change bills, control valves or make theft or fraud claims. Its wording is "suspected loss", "needs verification", "unusual pattern". Stale, offline or conflicting data lowers confidence and asks for human review. LLM text may only restate stored evidence and is checked number by number. Details: `docs/RESPONSIBLE_DESIGN.md`.
