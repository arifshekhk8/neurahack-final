# Load test

## Method

- Tool: Locust 2.48 headless (`loadtest/locustfile.py`), run with `make loadtest` against the full `docker compose up --build` stack (api + db + ui + prometheus), not the dev server.
- Users: 10, 25 and 50, 60 s each, wait 0.5–1.5 s between requests.
- Tasks (ARCHITECTURE §15): `GET /api/queue` (weight 8) and `GET /api/dma/{random DMA}` (weight 2).
- Raw CSVs: `loadtest/results/u10_stats.csv`, `u25_stats.csv`, `u50_stats.csv` (plus `_stats_history`, `_failures`, `_exceptions`).
- Machine: 8 vCPU Intel Xeon, 31 GB RAM, Linux, Docker 29.10, no CPU or memory limits on the containers. Locust ran on the same machine.
- Code under test: `main` at `8e7a437` (API, fusion, temporal and impact roles; hydraulic and reports roles were not merged yet, so they show as down) plus this branch.
- Run: 4 Dec 2026, 11:19–11:22 BST. Spawn rate was equal to the user count (all users start in the first second). `make loadtest` now uses spawn rate 10/s as in §15.

## Results

| Users | Endpoint | Requests | p50 (ms) | p95 (ms) | p99 (ms) | RPS | Errors |
|---|---|---|---|---|---|---|---|
| 10 | all | 602 | 3 | 24 | 54 | 10.2 | 0 (0%) |
| 10 | `/api/queue` | 491 | 3 | 10 | 32 | 8.3 | 0 |
| 10 | `/api/dma/{id}` | 111 | 18 | 38 | 64 | 1.9 | 0 |
| **25** | **all** | **1523** | **3** | **29** | **83** | **25.5** | **0 (0%)** |
| 25 | `/api/queue` | 1200 | 3 | 17 | 36 | 20.1 | 0 |
| 25 | `/api/dma/{id}` | 323 | 17 | 82 | 130 | 5.4 | 0 |
| 50 | all | 2426 | 5 | 78 | 170 | 50.5 | 0 (0%) |
| 50 | `/api/queue` | 1925 | 3 | 51 | 110 | 40.0 | 0 |
| 50 | `/api/dma/{id}` | 501 | 31 | 160 | 380 | 10.4 | 0 |

**Target met:** at 25 users p95 is 29 ms (target < 300 ms) with 0% errors. At 50 users there are still no errors and p95 is 78 ms.

## What the numbers mean

- The queue is served from the cached fusion snapshot, so it stays at about 3 ms median even at 50 users.
- The DMA detail page reads metrics, reports and work orders from Postgres on each call, so it is slower (p99 380 ms at 50 users). It is the first thing to cache if load grows.
- The run used 2 of the 4 roles (the others were not merged yet). Fusion runs only on ingest or replay, not per request, so adding them should not change request latency much. Re-run `make loadtest` after the final merge to confirm.

## Prometheus during the run

Requests per second per route (`sum by (path) (rate(nrw_http_requests_total[30s]))`), taken during the 50-user stage. The three steps are the 10, 25 and 50-user stages.

![Prometheus during the load test](../loadtest/results/prometheus_during_run.png)
