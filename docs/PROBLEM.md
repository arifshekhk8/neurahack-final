# Problem sheet (filled 4 Dec, 10:00–10:30)

Source: [problem_statement.pdf](problem_statement.pdf) (9 pages) and `data/Data_Pack/README.md`. Quotes are word for word.

## 1. The problem in one sentence

Build a **Water Loss & Leak Prioritization Command Platform** for a city water utility's control room. It ingests imperfect signals (meter metrics, pressure, work orders, citizen reports), runs at least 3 intelligence roles, fuses them into a ranked investigation queue with confidence, supports human-owned cases, and stays deployed, observable and honest when data or models fail.

> "Help a coordinator choose the next crew safely, with evidence, while the system is still running."

## 2. Type of problem

- [x] C + E: build an AI decision-support **application** (operator UI + backend + intelligence + deployment).
- No leaderboard, no hidden test set, no accuracy metric. Judged on a 100-point rubric plus a **live demo: the judge picks Scenario B or C to replay**. If teams tie, judges may ask for B and C together on the same baseline.
- CPU only ("GPU not required"). No organiser simulator.

## 3. Inputs we get (`data/Data_Pack/`, all synthetic)

| File | Rows | Contents | Notes |
|---|---|---|---|
| `samples/dma_master.csv` | 8 | DMA id, name, zone, centroid, population, pipe km | Zone codes are invented; don't read them as area names |
| `samples/dma_metrics.csv` | 16 | daily consumption, night flow, inflow, flags, ground_truth_tag | 4 days for GUL/DHN/MDP, 1 day for the rest |
| `samples/citizen_reports.csv` | 5 | text (BN/EN/Banglish), channel, landmark, hint, lat/lon, duplicate_of | Language labels sometimes wrong |
| `samples/work_orders.csv` | 4 | type, status, priority, SLA hours left, assignee role | Missing assignee written as the text `null` |
| `samples/pressure_events.csv` | 3 | severity, kPa, sensor, feed status | |
| `samples/critical_sites.csv` | 5 | 2 clinics + diagnostic centre, school ×2, hospital | |
| `samples/crews.csv` | 5 | crew type, shift, status, capacity | Evening of 1 Dec: only CREW-N1 (acoustic, 2 jobs) is free |
| `samples/landmark_gazetteer.csv` | 8 | landmark → DMA with BN/EN/Banglish aliases | Not complete; "Mirpur" alone is ambiguous |
| `samples/dma_boundaries.geojson` | 2 | polygons for GUL-014 and MDP-007 | Others have centroids only |
| `samples/invalid_ingest.csv` | 6 | one broken rule per row | Must be rejected and logged |
| `samples/holdout_injection.csv` | 2 | partial rows with ground truth | Optional self-test; we use it only inside a test |
| `scenarios/` A–E | small | replay bundles | See §5 |
| `schemas/` | 10 | JSON Schema per entity | We validate against them directly |

### What the data says ("now" ≈ 1 Dec 2025, evening UTC)

| DMA | Signals | What the system should conclude |
|---|---|---|
| **MDP-007** Mirpur-10 | 29 Nov heat: consumption and inflow +38 together, loss flat at 10, so **not a leak**. From 30 Nov inflow +150 with flat consumption, loss 10 → 155–160 kL/day, night flow +52–56%: **real leak**. High-severity pressure event on 30 Nov; pressure survey WO with a day crew (off shift); a school | Largest physical loss; top 2 |
| **GUL-014** Mohammadpur | Night flow 18.2 → 21.5 (+18%) over 4 days, loss 35 → 72; open medium pressure event since 14:00; 3 reports in 9 min (2 unique); WO-8831 suspected leak open 13 days, high priority, 36 h SLA; clinic + school | Many agreeing signals; top 2 (the brief's sample card is built from it) |
| **DHN-003** Dhanmondi 27 | Healthy (loss ~10, night flow flat). Billing batch on 30 Nov: consumption +140, inflow flat, loss −129, an **artifact**; meter-audit WO; a clinic | Low. Scenario B makes it "verify first" |
| **JTR-002** Jatrabari | One normal day; open suspected-leak WO, unassigned, 48 h SLA; a **hospital** | Medium from impact; the Scenario A billing spike must not raise it |
| UTT-011, BRD-005, MOT-012, MDP-019 | One normal day each | Background |

The brief's sample card matches the data exactly: "+18% vs 28d baseline" = 21.5 vs 18.2; "NRW band 42–55" = GUL's loss on 29–30 Nov; "WO-8831 open 13d"; "rank frozen 14:32" = Scenario C last live time. **Judges expect cards like this, computed from real fields.**

### Data quirks we must handle in ingest
Flags are a string in CSV and an array in the schema (split on `|`). `null` is written as text. `duplicate_of` is set on only some duplicates. Language labels are wrong in places (Banglish labelled `en`, pure Bangla labelled `mixed`). Some reports have no hint or location. Scenario C overlays carry flags but no values. A billing batch makes apparent loss negative (artifact, not a leak). `invalid_ingest.csv` breaks one rule per row (negative value, bad timestamp, unknown DMA, unknown flag, text in a number field, empty DMA). The README says Scenario A is DHN on 30 Nov, but the file is JTR on 2 Dec: we handle both.

## 4. What we must hand in (§13 of the brief)

| # | Deliverable | Where in our repo |
|---|---|---|
| 1 | Working end-to-end application | `docker compose up` → UI on :8501 |
| 2 | Setup and deployment instructions | `README.md` |
| 3 | Architecture diagram: ingest → roles → fusion → app → monitoring | `docs/ARCHITECTURE.md` |
| 4 | Evidence for ≥3 intelligence roles and validation approach | `docs/VALIDATION.md` + tests + UI factor bars |
| 5 | Operator UI: queue and/or map, cases, explanations | `ui/` |
| 6 | Data note and responsible-design note | `docs/DATA_NOTE.md`, `docs/RESPONSIBLE_DESIGN.md` |
| 7 | Observability evidence | `/metrics`, Prometheus, `events.jsonl`, screenshots |
| 8 | Resilience demonstration | Health page fault switches + Scenario C |
| 9 | Load-test method and results | `docs/LOADTEST.md` + `loadtest/results/` |
| 10 | Live demonstration ready | `docs/DEMO_SCRIPT.md` |

Recommended: automated ingest tests, model/policy version in the API, case audit export (all in the plan).
**Deadline: 17:00 today.** **Submission method: not stated in the brief or the email → ask the organisers.**

## 5. How we are judged (§16)

| Criterion | Weight | What is judged | Our plan to score well |
|---|---|---|---|
| Intelligence and fusion | **25** | ≥3 distinct roles that all affect rank; fusion handles conflict; confidence or `review_required` | 4 roles with visible factor bars; named rules R1–R8 shown on the card; validation report |
| Operator app and case workflow | **20** | Ranked queue with visible factors; evidence and explanations; assign → act → resolve/escalate with audit | Queue + case page + EN card + Bangla alert + audit export |
| Data ingest and scenarios | **15** | ≥2 source types; schema validation; invalid rows rejected and logged; B and C replay correctly; extended history labelled | 8 source types, JSON-schema validation, rejection log, A–E replay buttons, labelled 42-day history |
| Resilience and safe behaviour | **15** | Per-DMA degraded mode on stale data; fallback ranker; human review, no auto-dispatch; safe wording | R3 caps, fault switches, fallback ranker, banned-word test |
| Deployment, observability, load test | **15** | Reproducible launch (compose or Kubernetes); health, logs or metrics; latency and errors reported | `docker compose up` with Prometheus; `/health`; JSON events; Locust report |
| Documentation and problem understanding | **10** | Operational challenges, architecture and data flow, assumptions, limitations, setup | ARCHITECTURE, DATA_NOTE, RESPONSIBLE_DESIGN, README |

## 6. Constraints

- **Time:** 10:00–17:00 today (7 hours). Feature freeze 15:30.
- **Compute:** CPU only. Our Macs: keep under ~70% CPU.
- **Tools:** LLM API allowed (key in `.env`). Public weather/OSM data allowed with citation. Declare everything in [DECLARATIONS.md](DECLARATIONS.md).
- **Internet:** on during the competition and the demo.
- **Demo machine:** our laptop. Judges may re-run it themselves, so it must work from a clean clone with one command.

## 7. Questions for the organisers

- [x] Deadline: **17:00 today** (the "5 Dec" in the email is a typo). Source: Arif, 10:20.
- [x] Demo runs on our laptop; judges may re-run; internet is on. Source: Arif, 10:20.
- [x] Hosted LLM API allowed. Source: Arif, 10:20.
- [ ] **How and where do we submit?** (GitHub link, Drive, form?) Is a private repo OK, or must we add a judge account?
- [ ] Is the top-10 presentation still on today, and how long is it? (We plan it after submitting.)
- [ ] Scenario A: README says DHN-003 on 30 Nov, the file says JTR-002 on 2 Dec. We handle both; confirm nothing else is expected.

## 8. Our plan (one paragraph)

Python FastAPI backend with PostgreSQL (SQLAlchemy; SQLite only for fast local tests). Four roles (temporal NRW anomaly, hydraulic stress, citizen-report NLP, impact ranker) feed a named-rule fusion policy that emits priority, confidence, `review_required`, the next safe step and a crew suggestion. A Streamlit operator app gives queue, case, map, scenarios and health pages. Docker Compose with Prometheus; Locust load test. Validation on a seeded synthetic set with injected events; the starter tags and the holdout are used only in tests. Details: [ARCHITECTURE.md](ARCHITECTURE.md), tasks: [PLAN.md](PLAN.md), timeline: [GAMEPLAN.md](GAMEPLAN.md). "Done" at 12:15 = `docker compose up` shows a ranked queue with factors.
