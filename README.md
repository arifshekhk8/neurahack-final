# Water Loss & Leak Prioritization Command Platform

**Team Token Effort** (Md. Meherab Hossain Talukder, Saikat, Md Arif Shekh) · NeuraHack 2026 Final, NSU · 4 Dec 2026

**Result: 4th place in the NeuraHack 2026 Final** (prize BDT 5,000). The slides and speaking scripts we presented are in [presentation/](presentation/).

A decision-support console for a city water utility's control room. Every night it answers one question: **where should our few crews look first for lost water, and how sure are we?**

It reads imperfect signals: district meter (DMA) readings, pressure events, work orders, and citizen reports in Bangla, English and Banglish. Four independent checks judge each area, and a fusion policy turns their answers into a **ranked list with evidence, a confidence level and a "needs a human check" flag**. People own every decision: the platform suggests and never dispatches. When a sensor goes quiet, a check fails or the database stops, the platform says so and lowers its confidence instead of guessing.

![The console during Scenario B: a flood of copied complaints goes "check first", while the two real leaks keep the only night crew](docs/img/scenario_b_viral_reports.png)

## Run it

You need Docker Desktop (Compose v2) and about 2 GB of free disk. No API key is needed.

```bash
git clone https://github.com/arifshekhk8/neurahack-final.git
cd neurahack-final
docker compose up --build
```

The first build takes a few minutes. When it is up, open:

| What | Where |
|---|---|
| **Operator console** | http://localhost:8501 |
| API (health, queue, cases) | http://localhost:8000/health · http://localhost:8000/docs |
| Monitoring dashboard (Grafana, no login) | http://localhost:3000 |
| Prometheus | http://localhost:9090 |

On start the API loads the organisers' Data_Pack (`data/Data_Pack/`, unchanged) and our 42-day generated history (`data/generated/`), then ranks every area. `curl -s localhost:8000/health` should show every component as `ok`.

*Optional:* copy `.env.example` to `.env` and add an `ANTHROPIC_API_KEY` to enable the "Explain this area in plain words" button. Without a key the console uses its built-in template text, and everything else works the same.

## A five-minute tour

1. **Priorities** tab: tonight's plan (one free night crew, two jobs) and the ranked areas. Each bar shows which checks pushed the area up; stripes mean the system is unsure.
2. **Practice scenarios** tab: click **Run scenario B** (a viral flood of copied complaints), then go back to Priorities. The flooded area is marked "check before sending anyone", and the crew stays on the real leaks.
3. Click **Reset to the start**, then **Run scenario C** (pressure sensors stop updating). Confidence drops for the affected areas only, and the case page says exactly which feed is late and since when.
4. **Case details** tab: assign a crew, then accept, start and resolve the job with an outcome such as *False positive: billing mistake*. The History tab records every step.
5. Database outage: run `docker compose stop db`. The console keeps showing the last saved list in safe mode. Run `docker compose start db` and it recovers by itself.

The full tour, with the numbers you should see at each step, is in **[docs/WALKTHROUGH.md](docs/WALKTHROUGH.md)**. The **View as** switch at the top opens separate screens for the control room, the crew lead and the NRW analyst.

## How it works

```
Data_Pack + generated history + scenario replays + file uploads
  → ingest: checked against the organisers' JSON schemas; bad rows rejected with a reason
  → PostgreSQL
  → 4 checks (roles), each on its own data
  → fusion policy: weights, rules R1–R8 for conflicts and missing data → priority, confidence, needs-review flag
  → API → operator console · case workflow with audit trail · /health · /metrics → Prometheus → Grafana
```

| Check (role) | What it looks at |
|---|---|
| **Night flow / water loss** | Compares each area with its own normal 28 days. Tells a **billing mistake** (consumption up, inflow flat) from **hot-weather demand** (both up) from **suspected physical loss** (night flow and loss up). CUSUM catches slow leaks; an isolation forest gives a second opinion |
| **Pressure / stress** | Pressure events and the age of open repair jobs. If a sensor goes quiet it keeps the last good view, shows its age and lowers its confidence |
| **Citizen reports** | Reads Bangla, English and Banglish, fixes wrong language labels, maps landmarks to areas (Bangla digits included) and flags unclear places such as "Mirpur" alone. Groups copies across languages, so 10 viral posts become 3 complaints |
| **Impact and crew plan** | Hospitals, clinics and schools within 500 m, population, repair deadlines and water lost. Suggests the crews actually on shift, within their job limits, and never assigns them |

Design details (formulas, thresholds, rules, API): **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Results

- **All five scenarios (A–E)** behave as the brief asks. The automatic acceptance tests are in `tests/test_scenarios.py`:
  - A: a billing mistake is not called a leak.
  - B: a report flood without meter support gets **"check first", confidence 0.45, and no crew**.
  - C: stale or offline feeds cap confidence at **0.60** and **0.45**, and the last readings keep their original times.
  - D: a leak plus hot weather gets both explanations.
  - E: a repair closes the case in the audit trail and the area drops down the list.
- **Validation** on a separate synthetic set with injected events ([docs/VALIDATION.md](docs/VALIDATION.md)):
  - leak precision **1.00**, recall **0.97**
  - billing mistakes (even without a flag) and heat days were **never called leaks**
  - every real leak ranked in the top 10
- **Load test** on the Docker stack ([docs/LOADTEST.md](docs/LOADTEST.md)): **0% errors** at 10, 25 and 50 users; p95 **57 ms** at 25 users.
- **Resilience:**
  - In a real Postgres outage the console serves the last snapshot read-only, then recovers by itself.
  - If a check or the fusion fails, the console falls back and shows the gap, and every area needs a human check.
- **Tests:** 134 automated tests. GitHub Actions also runs them on PostgreSQL and builds the images on every push.

How each point of the brief is met: **[docs/REQUIREMENTS_TRACE.md](docs/REQUIREMENTS_TRACE.md)**.

## Documents

| File | What it covers |
|---|---|
| [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) | Click-by-click tour of every feature, with the numbers to expect |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Data flow diagram, services, store, roles, fusion rules, cases, API, resilience |
| [docs/REQUIREMENTS_TRACE.md](docs/REQUIREMENTS_TRACE.md) | Every point of the brief and where the platform meets it |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Evidence that the roles and the fusion work (generated by code) |
| [docs/DATA_NOTE.md](docs/DATA_NOTE.md) | How we extended the history, assumptions, data quirks, limitations |
| [docs/RESPONSIBLE_DESIGN.md](docs/RESPONSIBLE_DESIGN.md) | Human-review rules, wording, false positives, privacy, limits of the AI wording |
| [docs/LOADTEST.md](docs/LOADTEST.md) | Load-test method and results |
| [docs/DECLARATIONS.md](docs/DECLARATIONS.md) | Every external resource we used |
| [presentation/](presentation/) | The 5-minute final presentation (PDF, PPTX, HTML) and the speaking scripts |

## Other ways to run

| Task | Command |
|---|---|
| Replay a scenario from a terminal | `make replay S=C` or `docker compose exec api python -m nrw.cli replay C` |
| Reset to the start | **Reset to the start** button, or `make reset` |
| Run without Docker (SQLite) | `bash setup.sh && make dev` |
| Run the tests | `.venv/bin/python -m pytest -q` |
| Load test (stack running) | `make loadtest` |
| Rebuild the validation report | `.venv/bin/python -m nrw.validation` |

## Repository layout

```
nrw/                 backend package (FastAPI + intelligence)
  ingest/            schema validation, loaders, scenario replay A–E
  roles/             temporal.py, hydraulic.py, reports.py, impact.py  (the 4 checks)
  fusion.py          policy: weights, rules R1–R8, confidence, backup ranker
  cases.py           human-owned case workflow, reviews, audit trail
  explain.py         evidence card, Bangla and Banglish alerts, guarded AI wording
  observability.py   redacted JSON event log, Prometheus metrics
  validation.py      synthetic validation set and report
  api.py, cli.py     HTTP API and command line
ui/                  operator console (Streamlit; talks to the API only) and role views
deploy/              Dockerfile, Prometheus config, Grafana provisioning and dashboard
loadtest/            Locust file and results
tests/               134 tests: ingest, roles, fusion, cases, scenarios A–E, API, UI, validation
data/Data_Pack/      organisers' pack, unchanged (synthetic)
data/generated/      our labelled 42-day history (synthetic, seed 42)
docs/                the documents above and screenshots
```

## Responsible design in brief

The platform **suggests and never acts**: it does not dispatch crews, change bills, control valves or accuse anyone. It uses the words "suspected loss", "needs verification" and "unusual pattern". Stale, offline or conflicting data lowers confidence and asks for a human check. AI wording may only restate stored evidence, and every number in it is checked; if one does not match, the template is shown instead. Details: [docs/RESPONSIBLE_DESIGN.md](docs/RESPONSIBLE_DESIGN.md).

## Declarations

- **Data:** the organisers' synthetic Data_Pack, plus two synthetic sets we generated: the 42-day history (seed 42) and the validation set (seed 7). No public or external data.
- **Software:** Python 3.11, FastAPI, Uvicorn, Pydantic, SQLAlchemy, psycopg, PostgreSQL 16, pandas, numpy, scikit-learn, scipy, jsonschema, Streamlit, Altair, pydeck (CARTO / OpenStreetMap basemap), prometheus-client, Prometheus, Grafana, Locust, pytest, Docker Compose, GitHub Actions. Fonts: Atkinson Hyperlegible, IBM Plex Mono, Hind Siliguri (Google Fonts, OFL).
- **AI:** Anthropic API with Claude Haiku 5.5, optional and only on request, for wording the evidence card (number-checked). Claude Code helped write code and documents.

Full table: [docs/DECLARATIONS.md](docs/DECLARATIONS.md).
