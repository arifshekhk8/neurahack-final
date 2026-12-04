# Requirements trace: every point of the brief and where the platform meets it

Section numbers refer to the organisers' problem statement. ✅ = built and visible in the console or the repo; ⬜ = optional and not built. Click-by-click proof for most rows is in [WALKTHROUGH.md](WALKTHROUGH.md).

## Users (§4)

| User and need | How we meet it | Status |
|---|---|---|
| Control-room coordinator: ranked priorities, confidence, assign cases | Priorities page: tonight's crew plan, ranked list with confidence and "needs a human check"; Case page: assign with owner and crew. **Control Room** view: inbox of cases that need a manual review, then hand-off to a crew | ✅ |
| Crew / leak-detection lead: why this site, where, update status | **Crew** view: my jobs, "why this area was selected", map with nearby sites, accept / start / resolve with what was found, or return with a reason. Also on the Case page | ✅ |
| NRW analyst: validate signals, **document false positives** | **NRW Analyst** view: evidence card and measurements, then a recorded finding (false positive: billing / hot weather / copied reports, data problem, needs more evidence). Resolve/close also asks for an outcome. Both go into the audit and the CSV export | ✅ |
| Show ownership on a high-priority case (sent to, owner, next step, status) | Case panel shows owner, crew, next step, status and the audit trail | ✅ |

## Functional expectations (§6)

| Requirement | Where | Status |
|---|---|---|
| Ingest ≥2 source types | 8 sample files + scenario bundles + upload; `nrw/ingest/` | ✅ |
| ≥2 risk pattern types with evidence | Suspected physical loss, night-flow drift, billing artifact, demand surge, report cluster, viral repetition, pressure drop, old work order | ✅ |
| Ranked queue with explicit ranking factors | Per-role points on every row + factor chart | ✅ |
| Lower confidence / safe fallback on missing, late or conflicting data | Fusion rules R1, R3, R6, R7, fallback ranker | ✅ |
| Case workflow assign → act → resolve/escalate with visible status | `nrw/cases.py`, Case page progress steps, role views, audit export | ✅ |
| Operator-facing application | `ui/app.py` on :8501 | ✅ |
| Meaningful AI / ML / NLP / statistics / optimisation | Robust baselines, CUSUM, isolation forest, TF-IDF clustering, multilingual NLP, capacity-limited crew plan | ✅ |
| Reproducible deploy, observability, resilience demo, load test | `docker compose up`, `/health`, `/metrics`, Prometheus, live DB outage, Locust | ✅ |
| Recommended: map or ward context | Map page (CARTO basemap, 2 boundaries, sites, reports) | ✅ |
| Recommended: citizen report NLP (BN/EN) | Reports role (BN, EN, Banglish; language fix; landmark mapping; dedup) | ✅ |
| Recommended: Bengali/**Banglish** alert sample | Bangla and Banglish alerts on the Case page (Alerts tab) | ✅ |
| Optional: crew scheduling sketch | Capacity-limited crew plan (CREW-N1, 2 slots) | ✅ |
| Optional: rainfall context, asset graph | Not built (no rainfall or pipe-network data in the pack; not needed by the scenarios) | ⬜ |

## Intelligence and fusion (§7, §8)

| Requirement | Where | Status |
|---|---|---|
| ≥3 roles, each identifiable, all feeding one fusion + ranking | 4 roles in `nrw/roles/`; shown separately on the Case page | ✅ |
| Fusion handles conflict (reports spike, SCADA flat → verification first, lower confidence, review_required) | Rule R1 (Scenario B) | ✅ |
| Emits confidence or review_required | Every queue item has both | ✅ |
| Explanations bound to stored metrics (no invented readings) | Template card; optional Claude wording with a number guard | ✅ |
| Evidence card like the brief's example (pattern, evidence, impact, next step, caveat) | Case page evidence card | ✅ |
| Show where signals disagree, alternatives considered, what humans decide | Case page sections | ✅ |
| Illustrative Bangla alert | Case page | ✅ |
| Not sufficient: single global anomaly score, static colours, unrelated chatbot | We have 4 roles + rules; colours come from fused confidence; the LLM only rewords queue evidence | ✅ |

## Scenarios (§9)

| Requirement | Where | Status |
|---|---|---|
| Ingest scenario files via CLI, API or file watcher (documented) | `python -m nrw.cli replay X`, `POST /api/scenarios/X/replay`, console buttons; README | ✅ |
| A: artifact vs physical loss, adjust confidence | R2, JTR-002 | ✅ |
| B: report-driven suspicion, verification first, dedup | R1, DHN-003 (10 reports → 3 complaints) | ✅ |
| C: degraded mode, timestamps, no false certainty; overlay flags keep last readings and original times | R3, GUL 0.60 / MDP 0.45, Latest measurements table | ✅ |
| D: multi-cause narrative | R4, MDP-007 | ✅ |
| E: WO merged by wo_id, owner kept, audit records closure; ranking refreshed | `merge_wo_update`, R8 | ✅ |
| B and C together on the same baseline | "Reset, then replay B and C together" button; test | ✅ |
| ≥2 end-to-end flows (detect → explain → prioritize → assign → monitor → recover) | Two flows written out step by step in [WALKTHROUGH.md](WALKTHROUGH.md) §8 | ✅ |

## Resilience (§10)

| Condition | Behaviour | Status |
|---|---|---|
| Model service unavailable | Fallback ranker + every item "needs review" + banner | ✅ |
| Invalid ingest | Rejected and logged with a reason (6/6) | ✅ |
| Low confidence | Human review; no auto-dispatch ever | ✅ |
| DB/cache issue | Last snapshot served read-only; writes blocked; auto-reconnect (live `docker compose stop db`) | ✅ |
| One role down | Remaining roles fused; "gap" caveat | ✅ |

## Deployment and testing (§11)

| Requirement | Where | Status |
|---|---|---|
| One-command reproducible launch; prerequisites, loading the Data_Pack, confirming health documented | `docker compose up --build`; README | ✅ (fresh-clone test passed) |
| Health and logs/metrics for API, ingest, intelligence; fusion/case events logged | `/health`, `/metrics`, `events.jsonl` (ingest, fusion_run, case_transition, role_failure…) | ✅ |
| Load test of one meaningful path with latency and errors | `docs/LOADTEST.md` (0% errors, p95 57 ms at 25 users) | ✅ |
| Hygiene: no hard-coded secrets, validated input, PII redacted in logs | `.env` only (Postgres has a local-only default password); schema + pydantic validation; `redact()` | ✅ |
| Recommended: CI/CD and Prometheus/Grafana-style tooling | GitHub Actions (tests on Postgres + image build); Prometheus; provisioned Grafana dashboard on :3000 | ✅ |

## Data (§12) and deliverables (§13)

| Requirement | Where | Status |
|---|---|---|
| Load all baseline files; invalid_ingest separately; holdout as an optional documented test | `load_baseline`; ingest tests; holdout self-test | ✅ |
| Ingest matches the schemas; extensions documented | jsonschema validation; ARCHITECTURE §4 (source, obs_ts…) | ✅ |
| Extend history, originals unchanged, generated rows marked | 42 days, `source=generated`; test checks originals | ✅ |
| Data note (method, assumptions, limitations) | `docs/DATA_NOTE.md` | ✅ |
| Deliverables 1–10 (app, setup, architecture diagram, evidence for roles + validation, UI, data + responsible notes, observability, resilience, load test, live demo) | README, ARCHITECTURE, VALIDATION, DATA_NOTE, RESPONSIBLE_DESIGN, LOADTEST, WALKTHROUGH | ✅ |
| Recommended: ingest tests, model/policy version in API, case audit export | tests, `/api/queue` versions, `/api/audit/export` | ✅ |

## Guardrails (§15)

| Guardrail | Where | Status |
|---|---|---|
| Synthetic or anonymised identities in demos | All IDs synthetic; demo actor names are roles (e.g. `coordinator-1`) | ✅ |
| Wording: suspected loss, needs verification, unusual pattern | Banned-word test on every card and alert | ✅ |
| No punitive automation; LLM text cites evidence or is labelled | Suggest-only; number guard; "AI wording from evidence fields" label | ✅ |
| Document false positives and limitations honestly | RESPONSIBLE_DESIGN (with screenshots), DATA_NOTE, VALIDATION, ARCHITECTURE §14 | ✅ |
