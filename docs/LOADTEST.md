# Load test

**Result:** 0% errors at 10, 25 and 50 concurrent users. At 25 users, p95 latency is **57 ms**, against a target under 300 ms.

## Method

- **Tool:** Locust 2.48, headless (`loadtest/locustfile.py`), started with `make reset && make loadtest`.
- **Target:** the full `docker compose up --build` stack (API, PostgreSQL, console, Prometheus, Grafana), not a dev server. All four checks (roles) were running.
- **Load:** 10, 25 and 50 users, 60 s per level, spawn rate 10 users/s, and a wait of 0.5–1.5 s between requests per user.
- **Path under test:** the two calls an operator makes most:
  - `GET /api/queue`, the ranked list (weight 8)
  - `GET /api/dma/{random area}`, the case page data, including the citizen-report NLP (weight 2)
- **Machine:** MacBook with Apple M4 (10 cores), 16 GB RAM, Docker Desktop with default resources. Locust ran on the same machine.
- **Raw output:** `loadtest/results/u10_stats.csv`, `u25_stats.csv` and `u50_stats.csv`, plus `_stats_history`, `_failures` and `_exceptions` for each level.

## Results

| Users | Endpoint | Requests | p50 (ms) | p95 (ms) | p99 (ms) | Requests/s | Errors |
|---|---|---|---|---|---|---|---|
| 10 | all | 604 | 7 | 55 | 66 | 10.1 | 0 (0%) |
| 10 | `/api/queue` | 486 | 6 | 9 | 23 | 8.1 | 0 |
| 10 | `/api/dma/{id}` | 118 | 52 | 71 | 81 | 2.0 | 0 |
| **25** | **all** | **1474** | **6** | **57** | **89** | **24.6** | **0 (0%)** |
| 25 | `/api/queue` | 1160 | 4 | 9 | 24 | 19.4 | 0 |
| 25 | `/api/dma/{id}` | 314 | 45 | 87 | 110 | 5.2 | 0 |
| 50 | all | 2894 | 3 | 52 | 89 | 48.3 | 0 (0%) |
| 50 | `/api/queue` | 2282 | 3 | 8 | 22 | 38.1 | 0 |
| 50 | `/api/dma/{id}` | 612 | 36 | 87 | 110 | 10.2 | 0 |

## What the numbers mean

- **The ranked list stays under 10 ms at p95, even at 50 users.** Fusion runs only when data, the replay clock or a fault switch changes, and the API serves the cached result. More users do not mean more fusion work.
- **The case page is the slower call** (p95 87 ms) because it reads metrics, reports and work orders from PostgreSQL and runs the report NLP on every request. It is still well below the target, and it would be the first thing to cache if load grew.
- **No errors at any level**, so the stack has headroom beyond a single control room.

## Earlier run

An earlier run during the build, on a Linux machine (8 vCPU, 31 GB RAM) with only two of the four checks merged, also had 0% errors at every level: p95 was 29 ms at 25 users and 78 ms at 50 users. The final run above replaces it as the result.

## Prometheus during a run

Requests per second per endpoint (`sum by (path) (rate(nrw_http_requests_total[30s]))`) during the earlier run. The three steps are the 10, 25 and 50-user stages. The same metrics feed the Grafana dashboard at http://localhost:3000.

![Prometheus during the load test](../loadtest/results/prometheus_during_run.png)
