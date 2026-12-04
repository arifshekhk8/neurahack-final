# Declarations: every external resource we use

Add or update a row **the moment** something is used. Mark the status `planned` → `used`, or move the row to "tried, not used". This table is copied into the README before submitting.

| Resource | Type | Source / provider | Licence | What we use it for | Status |
|---|---|---|---|---|---|
| NeuraHack 2026 Final Data_Pack (schemas, samples, scenarios A–E) | dataset (synthetic) | NSUCEC organisers | competition rules | Baseline load, scenario replay, validation | used |
| Generated 42-day metric history (`data/generated/`) | dataset (ours, synthetic) | our generator `nrw/datagen.py`, seed 42 | ours | Temporal baselines; labelled `source=generated` | planned |
| Synthetic validation set | dataset (ours, synthetic) | `nrw/datagen.py`, seed 7 | ours | Role and fusion validation (never loaded into the live store) | planned |
| Python 3.11, numpy, pandas, scipy, scikit-learn | libraries | PyPI | BSD | Baselines, CUSUM, isolation forest, TF-IDF clustering | planned |
| FastAPI, Uvicorn, Pydantic, python-multipart | libraries | PyPI | MIT / BSD | Backend API and validation of request bodies | planned |
| jsonschema | library | PyPI | MIT | Validating ingest against the organisers' schemas | planned |
| Streamlit, pydeck, Altair, requests | libraries | PyPI | Apache-2.0 / BSD-3 / MIT | Operator UIs, map and history charts | used |
| prometheus-client | library | PyPI | Apache-2.0 | `/metrics` endpoint | planned |
| Prometheus (`prom/prometheus` image) | tool | prometheus.io | Apache-2.0 | Scraping and showing metrics | planned |
| PostgreSQL 16 (`postgres:16-alpine` image) | database | postgresql.org | PostgreSQL Licence | Store for metrics, reports, work orders, cases and audit in the Docker deployment | planned |
| SQLAlchemy 2, psycopg 3 | libraries | PyPI | MIT / LGPL-3.0 | Portable database access (Postgres in Docker, SQLite in tests) | planned |
| Docker Desktop + Docker Compose | tool | Docker Inc. | Docker subscription terms (personal/education use) | Reproducible deployment | used (installed 10:35) |
| Locust | tool | PyPI | MIT | Load test | planned |
| pytest, httpx | libraries | PyPI | MIT / BSD | Tests | planned |
| python-dotenv | library | PyPI | BSD | Reading `.env` | planned |
| Anthropic API: Claude Haiku 5.5 (`claude-haiku-5-5`) | hosted LLM API | Anthropic (paid) | provider terms | Optional plain-language wording of the evidence card, guarded by a number check; templates otherwise | planned |
| Claude Code | AI coding assistant | Anthropic | provider terms | Help writing code and documents | used |
| Puku CLI / Puku Editor | AI coding tools | puku.sh (provided by the organisers) | provider terms | Help writing code (if used) | planned |

## Tried, not used in the final output

| Resource | Why dropped |
|---|---|
| | |

## Random seeds

| Component | Seed |
|---|---|
| Generated history | 42 |
| Isolation forest | 42 |
| Validation set | 7 |
