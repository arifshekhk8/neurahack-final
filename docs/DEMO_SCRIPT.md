# Demo script (live, about 5 minutes; the judge picks B or C)

**Setup (before the judges arrive):** `docker compose up -d` → open **http://localhost:8501** → top tab **Scenarios** → **Reset to the baseline** → type your name in the sidebar (open it with **»** at the top left if it is closed). Keep a terminal open in the repo folder for the database outage. Browser zoom 110–125%.

Opening line: *"The system ranks where tonight's only free crew should look first, shows the evidence and says how sure it is. It never dispatches or changes anything; a coordinator decides."*

## 1. Baseline (40 s), tab **Queue**

- Clock: **16:30 UTC (22:30 local), 1 Dec 2025**.
- **#1 DMA-GUL-014**, priority **66.6**, confidence **high 0.84**: night-flow drift, suspected physical loss, pressure drop, old work order (WO-8831 open 13 days), report cluster. Points under the bar: night flow 29.4, pressure 12.4, reports 8.0, impact 16.9. *"Four roles agree, and you can see each one's share."*
- **#2 DMA-MDP-007**, priority **42.5**, confidence **high 0.85**: the largest loss (night flow 23.4 vs about 14.9 kL/h). The heat surge on 29 Nov is *not* called a leak.
- **Tonight's crews**: CREW-N1 has **two slots**, suggested for GUL-014 and MDP-007, "awaiting human assignment". CREW-N2 is busy and the day crews are off shift.
- *"Solid bars mean the system is confident. Watch what happens when it is not."*

## 2. Scenario B: report flood (60 s)

**Scenarios → Replay B** (clock moves to **18:00 UTC, 00:00 local**). Back to **Queue**:

- **#3 DMA-DHN-003**: priority **7.9**, confidence **low 0.45** with a hatched bar, **Needs review**, patterns *report cluster, viral repetition*.
- **Next:** "Verify first: call back reporters and check the pressure logger before sending a crew". **Crew:** none tonight. GUL and MDP keep the two crew slots.
- Open the case (**Case** tab, DHN-003). The evidence card says **"10 reports in 18 min → 3 unique complaints; 8 of 10 from social media"**. Under **Where signals disagree**: the reports say "no water", but night flow is **12.4 vs 12.36 kL/h** and the live pressure feed is normal. Rule **R1** applied.
- Scroll to **Citizen reports**: languages are corrected (Banglish labelled `en` shows `en -> banglish`), and copies point to the same complaint.
- *"Ten posts are one complaint. We don't let a viral post take the only night crew."*

## 3. Scenario C: stale and offline pressure (60 s)

**Scenarios → Reset to the baseline → Replay C**. An amber **Ingest degraded** banner appears.

- **Queue:** GUL-014 confidence **medium 0.60** (hatched) and MDP-007 **low 0.45** (sparser hatch), both **Needs review**. DHN-003 is unaffected because its feed is live: degraded mode applies per DMA, not to everything.
- **Case → GUL-014:** the **What we don't know** box says "Pressure feed SNS-GUL-14A stale since **14:32 UTC (20:32 local)**, 3 h 28 min before the replay clock; hydraulic view frozen at 14:32". **Latest measurements** opens by itself: night flow **21.5**, observed **00:00 UTC**, flags **estimated, stale**, flags set at 18:00.
- **Case → MDP-007:** feed **offline since 10:05 UTC (16:05 local)**. Next step "Human review first: confirm the data feeds"; no crew suggested.
- *"We keep the last good reading, show its age, and never show high confidence on old data."*

## 4. B + C together (tie-break, 30 s)

**Scenarios → Reset, then replay B and C together.** Both behaviours appear in one queue: GUL 0.60 (stale), MDP 0.45 (offline), DHN 0.45 verify-first with no crew.

## 5. Case workflow (45 s), tab **Case**, GUL-014

**Assign** (owner `crew_lead_night`, crew `CREW-N1`) → **Acknowledge** → **Start work** → **Mark resolved** (or **Escalate**). The audit table grows with each step, showing your name and the replay time. **Download the full audit (CSV)**. If someone else changed the case first, the console refuses with a clear message instead of overwriting.

Optional: **Replay E**. WO-8831 closes (`leak_repaired`), the owner is kept, the case is closed in the audit by `system:wo_update WO-8831`, and GUL drops to **#2, priority 9.9**, "Monitor for 48 h".

## 6. Resilience (45 s)

- **Real database outage:** terminal `docker compose stop db` → reload the console. A red **Database unreachable** banner appears, the queue still shows (last snapshot), replay, reset and upload are disabled, and case actions are paused. Then `docker compose start db`: it recovers by itself in about 1 s.
- **Health** tab switches: **Citizen-reports role off** → every item shows "gap: reports role unavailable" and confidence drops; **Fusion service off** → red **Fallback ranking** banner, every item needs review. Switch them back on.

## 7. Evidence for judges (20 s)

- **Health** tab links: `/health`, `/metrics`, the Prometheus graph `sum by (path) (rate(nrw_http_requests_total[1m]))`, `nrw_fusion_runs_total`, `nrw_role_up`, `nrw_db_up`.
- `docs/LOADTEST.md`: 0% errors at 10, 25 and 50 users. `docs/VALIDATION.md`: leak precision 1.00, recall 0.97; billing artifacts and heat days never called leaks.

## Other scenarios (if asked)

- **A:** JTR-002 "billing artifact, not a leak: consumption 612 vs usual 443 while inflow stayed flat (462 vs 457); apparent loss −150". Next step: meter/billing review. Confidence medium 0.66, needs review.
- **D:** MDP-007 "two causes at once: the suspected leak continues (night flow +63%, apparent loss ~167 kL/day) and heat demand adds on top". Rule R4.

## Likely questions

- *Can it prove theft?* No. It flags suspected loss and asks for verification; "connection review" is a category, not a finding.
- *What if the AI invents a number?* The number guard drops the reply and shows the template card.
- *Why is GUL above MDP when MDP loses more water?* Four independent roles agree on GUL, it has a clinic and a school within 250 m, and its work order is 13 days old; MDP's evidence rests mostly on one role. Both get a crew slot tonight.
- *What happens if the leak is never fixed?* Days already judged as suspected loss are kept out of the baseline, so a long leak stays visible (validation run 1 found and fixed this).
