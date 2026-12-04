# Water Loss & Leak Prioritization Command Platform

**Team Token Effort** (Md. Meherab Hossain Talukder, Saikat, Md Arif Shekh) · NeuraHack 2026 Final, NSU · 4 Dec 2026

A decision-support platform for a city water utility's control room. It reads imperfect signals (DMA meter metrics, pressure events, work orders, and citizen reports in Bangla, English and Banglish). Four intelligence roles judge where water is probably being lost, and a fusion policy turns their outputs into a **ranked investigation queue** with evidence, a confidence level and a `review_required` flag. Humans own every case: the platform suggests and never dispatches. When a feed goes stale, a role fails or the database stops, it says so and lowers its confidence instead of guessing.

![The console during Scenario B: a viral report flood goes "verify first" while the two real leaks keep the only night crew](docs/img/scenario_b_viral_reports.png)

## Run it (one command)

Prerequisites: Docker Desktop with Compose v2 and about 2 GB free. No API key is needed; an optional Claude key in `.env` adds plain-language wording on request.

```bash
git clone https://github.com/arifshekhk8/neurahack-final.git && cd neurahack-final
docker compose up --build          # console :8501 · API :8000 · Grafana :3000 · Prometheus :9090 · Postgres (internal)
```

On start the API loads the organisers' Data_Pack from `data/Data_Pack/` and our labelled 42-day history from `data/generated/`, then runs the fusion.

- **Use it:** open http://localhost:8501. The tabs are Priorities, Case details, Map, Practice scenarios and System health. Monitoring dashboard: http://localhost:3000 (no login).
- **Check health:** `curl -s localhost:8000/health` (all components `ok`).
- **Replay a scenario:** in the console open **Practice scenarios** and click **Run scenario B** or **Run scenario C** (or **Run B and C together**). From a terminal: `make replay S=C`, or `docker compose exec api python -m nrw.cli replay C`. **Reset** returns to the baseline.
- **Database outage demo:** `docker compose stop db`, watch the read-only banner, then `docker compose start db`.
- **Without Docker:** `bash setup.sh && make dev`. **Tests:** `.venv/bin/python -m pytest -q` (121 tests; CI also runs them on Postgres). **Load test:** `make loadtest`. **Validation report:** `python -m nrw.validation`.

The live demo, click by click: [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## How it works

```
Data_Pack + generated history + scenario replays + uploads
  → ingest (JSON-schema validation; bad rows rejected and logged with a reason)
  → PostgreSQL
  → 4 roles: night flow / NRW anomaly · pressure / stress · citizen reports NLP · impact + crew limits
  → fusion policy (rules R1–R8: conflicts, stale feeds, missing roles → confidence, review_required, next safe step)
  → API (cached queue) → operator console · case workflow with audit · /health · /metrics → Prometheus → Grafana
```

| Role | What it does |
|---|---|
| **Night flow / NRW anomaly** | Compares each DMA with its own robust 28-day baseline. Tells a **billing artifact** (consumption up, inflow flat) from a **demand surge** (both up) from **suspected physical loss** (night flow and loss up), with CUSUM drift detection and an isolation-forest second opinion |
| **Pressure / stress** | Pressure events against demand, work-order age. When a sensor goes stale or offline it freezes its view at the last live time and lowers its confidence |
| **Citizen reports** | Fixes wrong language labels, maps landmarks to DMAs (Bangla digits included), and flags "Mirpur" alone as ambiguous. Clusters duplicates across languages, so 10 viral posts become 3 complaints, and weights social posts lower |
| **Impact + crew plan** | Schools, clinics and hospitals within 500 m, population, SLA and loss volume. Suggests the limited crews on shift (CREW-N1 has 2 slots) and never assigns them |

Full design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Results

- **Scenarios A–E** all behave as the brief expects (acceptance tests in `tests/test_scenarios.py`):
  - B: report flood without metric support → **verify first, confidence 0.45**, no crew
  - C: stale/offline feeds → **GUL capped at 0.60, MDP at 0.45**, last readings kept with their original times
- **Validation** on a separate synthetic set with injected events ([docs/VALIDATION.md](docs/VALIDATION.md)):
  - leak precision **1.00**, recall **0.97**
  - billing artifacts (even unflagged) and heat days **never called leaks**
  - all real leaks in the top 10
- **Load test** on the Docker stack ([docs/LOADTEST.md](docs/LOADTEST.md)): **0% errors** at 10, 25 and 50 users; p95 **57 ms** at 25 users.
- **Resilience:** a real Postgres outage is served read-only from the last snapshot and recovers by itself in about 1 s. Role or fusion failures fall back with visible gaps and human review.
- **For every user in the brief:**
  - the coordinator sees tonight's plan and assigns
  - the crew lead sees why, where (map) and updates status
  - the NRW analyst resolves with an outcome such as *"False positive: billing mistake"*, recorded in the audit
- **Alerts** in English (evidence card), Bangla and Banglish. Monitoring on a provisioned Grafana dashboard ([screenshot](docs/img/grafana_dashboard.jpg)).

## Documents

| File | What it is |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Architecture diagram, data flow, roles, fusion rules, API, resilience |
| [docs/DATA_NOTE.md](docs/DATA_NOTE.md) | How we extended the history, assumptions, data quirks, limitations |
| [docs/RESPONSIBLE_DESIGN.md](docs/RESPONSIBLE_DESIGN.md) | Human-review boundaries, wording, false positives (with screenshots), privacy, AI limits |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Evidence for the roles and the fusion |
| [docs/LOADTEST.md](docs/LOADTEST.md) | Load-test method and results |
| [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) | Live demo, click by click, with expected numbers |
| [docs/REQUIREMENTS_TRACE.md](docs/REQUIREMENTS_TRACE.md) | Every point of the brief and where the platform meets it |
| [docs/PROBLEM.md](docs/PROBLEM.md) · [docs/RULES.md](docs/RULES.md) | The brief in our words, its rules, our self-score |
| [docs/PLAN.md](docs/PLAN.md) · [docs/GAMEPLAN.md](docs/GAMEPLAN.md) · [docs/LOG.md](docs/LOG.md) | How we built it: tasks with tests, timeline, decisions and every run |
| [docs/DECLARATIONS.md](docs/DECLARATIONS.md) | Every external resource we used |
| [docs/problem_statement.pdf](docs/problem_statement.pdf) | The organisers' brief |

## Layout

```
nrw/                 backend package (FastAPI + intelligence)
  ingest/            schema validation, loaders, scenario replay A-E
  roles/             temporal.py, hydraulic.py, reports.py, impact.py   (the 4 intelligence roles)
  fusion.py          policy layer: weights, rules R1-R8, confidence, fallback ranker
  cases.py           human-owned case workflow + audit
  explain.py         evidence card, Bangla alert, guarded LLM wording
  observability.py   redacted JSON event log, Prometheus metrics
  validation.py      synthetic validation set + report
  api.py, cli.py     HTTP API and command line
ui/app.py            operator console (Streamlit; talks to the API only)
deploy/              Dockerfile, prometheus.yml, Grafana provisioning + dashboard
loadtest/            Locust file + results
tests/               121 tests: ingest, roles, fusion, cases, scenarios A-E, API, UI, validation
data/Data_Pack/      organisers' pack, unchanged (synthetic)
data/generated/      our labelled extended history (synthetic, seed 42)
docs/                design, judged documents, plan and log
team/                per-person briefs used during the day
```

## Declarations (summary; full table in [docs/DECLARATIONS.md](docs/DECLARATIONS.md))

- **Data:** the organisers' synthetic Data_Pack, plus two synthetic sets we generated ourselves: the 42-day history (seed 42) and the validation set (seed 7). No public or external data.
- **Software:** Python 3.11, FastAPI, Uvicorn, Pydantic, SQLAlchemy, psycopg, PostgreSQL 16, pandas, numpy, scikit-learn, scipy, jsonschema, Streamlit, Altair, pydeck (CARTO/OpenStreetMap basemap), prometheus-client, Prometheus, Grafana, Locust, pytest, Docker Compose, GitHub Actions. Fonts: Atkinson Hyperlegible, IBM Plex Mono, Hind Siliguri (Google Fonts, OFL).
- **AI:** Anthropic API, Claude Haiku 5.5. Optional and only on request, for wording the evidence card; every number is checked against the evidence. Claude Code helped write code and documents.

## Responsible design in one paragraph

The platform **suggests and never acts**. It does not dispatch crews, change bills, control valves or make theft or fraud claims. Its wording is "suspected loss", "needs verification", "unusual pattern". Stale, offline or conflicting data lowers confidence and asks for human review. LLM text may only restate stored evidence and is checked number by number. Details: [docs/RESPONSIBLE_DESIGN.md](docs/RESPONSIBLE_DESIGN.md).
