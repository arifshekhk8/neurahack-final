# Rules: the brief's rules, our red lines, and a rubric self-score

## 1. The day's rules (from the problem statement)

| Topic | What the brief says (quote) | What it means for us |
|---|---|---|
| Must not | "prove illegal use; change billing or service automatically; control physical valves; show high confidence on stale or missing data" (§3) | Suggest only. Confidence caps on stale data (fusion R3). `illegal_connection_review` is a category, never a finding |
| Out of scope | "production SCADA/CIS; real customer PII; autonomous shutoffs or billing action; fraud/theft verdicts" (§5) | Synthetic IDs only; no theft language anywhere |
| Intelligence | "≥3 intelligence roles ... All of them feed a single fusion + ranking outcome" (§7) | 4 roles, each visible in the UI factors and the architecture |
| Not sufficient | "a single global anomaly score; static dashboard colors that do not reflect real signals; a chatbot that has nothing to do with the queue" (§7) | Colours come from fused scores; the LLM only rewords queue evidence |
| Explanations | "LLM text must cite evidence fields or be labeled generic guidance" (§15); "do not invent readings" (§7) | Number guard + template fallback (ARCHITECTURE §12) |
| Wording | "suspected loss, needs verification, unusual pattern" (§15) | Banned-word test on every generated text |
| Ground truth | "`ground_truth_tag`, when present, is for your offline validation only – do not feed it into production ranking logic" (§12) | Dropped in `load_state`; used only in tests and validation |
| History | "You are required to extend the history ... clearly labelled ... Keep original rows unchanged; mark generated rows as such" (§12) | 42-day generated history, `source="generated"`, documented in DATA_NOTE |
| Invalid data | "invalid_ingest.csv contains rows that must be rejected and logged" (§12) | Reason codes + rejection table + event log + metric |
| Scenarios | "Prepare both B and C. The judge picks one for the live demo" (§9) | Rehearse both from a fresh reset; B+C together for a tie-break |
| Deploy | "docker compose up, Kubernetes ... or an equivalent. Document prerequisites, how to load the Data_Pack, and how to confirm health" (§11) | `docker compose up --build`; README covers all three |
| Hygiene | "No hard-coded secrets; validate input; redact PII in logs" (§11) | `.env` only; pydantic + schema validation; `redact()` |
| Public data | "You may use public weather/OSM data with citation" (§12) | Optional; declare and cite if used |
| Guardrails | "No punitive automation"; "Document false positives (e.g. billing spike, demand surge) and limitations honestly" (§15) | RESPONSIBLE_DESIGN.md lists them with screenshots |

**Clarifications** (from Arif, 10:20, relayed from the organisers' email and the team):
- The deadline is **17:00 today**; "December 5" in the email is a typo.
- The live demo runs on **our laptop**. Judges may re-run it themselves. Internet is on.
- A hosted LLM API is **allowed**; the key is in `.env`.
- Still open: **how and where to submit** (ask the organisers; note the answer here).

## 2. Our standing red lines

1. **Suggest, never act.** The code never assigns a case, dispatches a crew, changes a bill or touches a valve. Only a named human action changes a case.
2. **Never fake certainty.** Stale, offline, estimated or conflicting data lowers confidence and sets `review_required`.
3. **Ground truth stays out of the engine.** `ground_truth_tag` and `holdout_injection.csv` are read only by tests and the validation report. No thresholds are tuned on them.
4. **Everything re-runs from code.** No hand-edited outputs, screenshots of fake states or numbers typed into documents. Documents quote numbers from LOG.md, the validation report or the load-test CSVs.
5. **Declare everything** in [DECLARATIONS.md](DECLARATIONS.md) the moment we use it.
6. **Keys only in `.env`.** Never committed, never printed, never logged.
7. **No sharing with other teams** (code, data, keys).
8. **Get unusual permissions in writing** and paste them into §1.

### Lessons from the prelim that still apply
- The review decides more than the build. Self-score against the rubric at 12:15 and 15:15 (§3).
- What judges run must **recompute live**. If they re-run with our key, leave credit on it.
- Write for a stranger: plain words in the README and the UI, no internal names.
- Timebox. Stop polishing when it no longer moves a rubric line.

## 3. Rubric self-score (fill at 12:15 and 15:15)

| Criterion (weight) | What a judge must see | 12:50 (0–5) | 15:15 (0–5) | Fix next |
|---|---|---|---|---|
| Intelligence and fusion (25) | 4 roles visibly changing rank; a rule firing on conflict (B); confidence + `review_required` | 5 | | Keep: validation report shows before/after; demo B shows R1 live |
| Operator app and cases (20) | Queue with factor bars; evidence card; assign → acknowledge → close with audit | 5 | | Rehearse B, C and B+C from a reset on the final console |
| Ingest and scenarios (15) | Invalid rows rejected with reasons; B and C replay; generated history labelled | 5 | | — |
| Resilience and safety (15) | Per-DMA degraded mode (C); fallback ranker; no auto-dispatch; safe wording | 5 | | Practise the real `docker compose stop db` moment |
| Deploy, observability, load (15) | `docker compose up` on a fresh clone; `/health`; Prometheus; load-test table | 4 | | Re-run the load test on the final code; fresh-clone test |
| Documentation (10) | Architecture diagram, data note, responsible design, setup, limitations | 4 | | Final README with results and declarations; screenshots in the responsible-design note |
