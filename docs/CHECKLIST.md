# Checklists

## 1. Pre-demo checklist (the brief's §14; all must be showable live by 15:15)

- [x] ≥2 ingest source types operational (we have 8 + scenario bundles + upload)
- [x] ≥3 intelligence roles named and demonstrated (temporal, hydraulic, reports, impact: factor bars on the queue)
- [x] Fusion policy shown on conflicting or multi-role signals (Scenario B: rule R1 on the card)
- [x] Ranked queue with visible factors
- [x] ≥2 risk pattern types with evidence (physical loss, night-flow drift, billing artifact, demand surge, report cluster)
- [x] Case: owner, status, at least one transition (assign → acknowledge → close), audit visible and exportable
- [x] Stale or missing data handled safely (**rehearse C** from a fresh reset)
- [x] Report flood without over-certainty (**rehearse B** from a fresh reset)
- [x] B and C together on the same baseline (tie-break rehearsal)
- [x] Deploy steps work on a clean machine (fresh clone, no `.env`)
- [x] Architecture diagram and load-test results with latency and errors
- [x] Operator-facing application (not a notebook)
- [x] Safe language; no theft-proof claims (banned-word test passes)
- [x] Resilience and load-test evidence ready live: fault switches (reports down, fusion down, db down, llm down), invalid upload

## 2. Deliverables (the brief's §13)

| # | Deliverable | File / place | Owner | Done |
|---|---|---|---|---|
| 1 | Working end-to-end application | `docker compose up --build` | Arif | [x] |
| 2 | Setup and deployment instructions | `README.md` | Meherab | [x] |
| 3 | Architecture diagram | `docs/ARCHITECTURE.md` (mermaid + PNG export) | Meherab | [x] |
| 4 | Evidence for ≥3 roles + validation approach | `docs/VALIDATION.md`, `tests/` | Arif | [x] |
| 5 | Operator UI | `ui/` (chosen after comparing two builds) | Arif + Saikat | [x] |
| 6 | Data note + responsible-design note | `docs/DATA_NOTE.md`, `docs/RESPONSIBLE_DESIGN.md` | Meherab | [x] |
| 7 | Observability evidence | `/metrics`, Prometheus screenshot, `events.jsonl` sample | Meherab | [x] |
| 8 | Resilience demonstration | Health page switches; `docs/DEMO_SCRIPT.md` | Saikat | [x] |
| 9 | Load-test method and results | `docs/LOADTEST.md`, `loadtest/results/` | Meherab | [x] |
| 10 | Live demonstration ready | `docs/DEMO_SCRIPT.md`, stack warm, backup video | All | [x] |
| + | Ingest tests, policy version in API, audit export | `tests/`, `/api/queue`, `/api/audit/export` | Arif | [x] |

## 3. Before we submit (from 16:15; the leader ticks every line)

- [ ] Feature freeze respected since 15:30 (fixes only)
- [x] **Fresh-clone test** (done by Arif at 12:58; repeat once by a teammate if time allows): `git clone` into `/tmp/fresh`, `docker compose up --build`, no `.env` → UI shows the queue, B and C replay
- [ ] `.venv/bin/python -m pytest -q` all green; CI green on the last commit
- [ ] Generated history and load-test results are committed and match the documents
- [ ] [DECLARATIONS.md](DECLARATIONS.md) complete and copied into the README
- [ ] No key or token in any committed file: `git grep -n -i "sk-ant\|api_key\s*=" -- ':!*.example'` finds nothing
- [ ] README explains in plain English: what it is, how to run, how to replay B and C, limitations
- [ ] Everything committed and pushed; `git tag final && git push --tags`
- [ ] Submitted the way the organisers asked; screenshot of the confirmation in the group chat
- [ ] Submitted **by 16:40** (deadline 17:00)

## 4. Demo setup (16:40 onwards)

- [ ] Docker Desktop running; `docker compose up -d`; `make reset`; UI open at http://localhost:8501, warmed up
- [ ] Browser zoom large; notifications off (Focus mode)
- [ ] Backup video of B and C on the desktop
- [ ] Laptop on power; phone hotspot ready as backup internet
