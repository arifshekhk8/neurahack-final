# Demo script (live, about 5 minutes; the judge picks B or C)

**Setup (before the judges arrive):** `docker compose up -d` → open **http://localhost:8501** → tab **Practice scenarios** → **Reset to the start**. Open **http://localhost:3000** (Grafana) in a second browser tab. Keep a terminal open in the repo folder for the database outage. Browser zoom 110–125%. Use role names, not people's names, when acting (e.g. `coordinator-1`).

Opening line: *"The system ranks where tonight's only free crew should look first, shows the evidence in plain words and says how sure it is. It never dispatches or changes anything; a person decides."*

## 1. Baseline (40 s), tab **Priorities**

- Top line: green dot **All systems normal**, time in the data **16:30 UTC (22:30 Dhaka), 1 Dec 2025**.
- **Tonight's plan:** crew job 1 of 2 → **DMA-GUL-014**; crew job 2 of 2 → **DMA-MDP-007** (CREW-N1, acoustic check before digging, waiting for a coordinator). *"Only one crew is free, and it can do two jobs."*
- **#1 GUL-014**, "Likely leak: night-time flow is +17% above normal", high confidence, priority 67. The bar's colours show which checks pushed it up: night flow 29.4, pressure 12.4, reports 8.0, impact 16.9. *"Four checks agree, and you can see each one's share."*
- **#2 MDP-007**, "+57% above normal", the biggest loss; the heat on 29 Nov was *not* called a leak.
- The other 6 areas fold into "6 other areas look normal".

## 2. Scenario B: flood of copied complaints (60 s)

**Practice scenarios → Run scenario B** (time moves to **18:00 UTC, 00:00 Dhaka**). Back to **Priorities**:

- **#3 DHN-003**: *"Many complaints, but meters and pressure look normal: check before sending anyone"*, **low confidence** (striped bar), **Needs a human check**. The "Needs a human check" box at the top lists it.
- Both crew jobs stay on GUL and MDP. *"We don't let a viral post take the only night crew."*
- **Open** DHN-003 → **What's happening**: "3 separate citizen complaints recently. Many of them are copies of the same social post." **What we're not sure about**: reports say there's a problem, but night flow is **12.4 vs 12.36 kL/h** and the live pressure feed is normal (rule R1).
- Tab **Citizen reports**: the 10 reports, copies sharing one "same complaint as" id, and a wrong language label corrected (`en -> banglish`).

## 3. Scenario C: pressure sensors stop updating (60 s)

**Practice scenarios → Reset to the start → Run scenario C**. Amber dot **Some data is late** plus a banner.

- **Priorities:** crew job 1 → GUL; crew job 2 is **empty**, because MDP needs a human check first. "Needs a human check: 2 areas".
- GUL **medium confidence** (striped), MDP **low** (more open stripes). DHN is unaffected because its feed is live: degraded mode applies per area, not to everything.
- **Open GUL-014 → What we're not sure about**: "Pressure feed SNS-GUL-14A stale since **14:32 UTC (20:32 local)**, 3 h 28 min before the replay clock". Tab **Data and charts → Latest measurements**: night flow **21.5**, observed **00:00 UTC**, flags **estimated, stale**.
- MDP-007: feed **offline since 10:05 UTC**; "Human review first: confirm the data feeds"; no crew suggested.
- *"We keep the last good reading, show its age, and never show high confidence on old data."*

## 4. B + C together (tie-break, 30 s)

**Practice scenarios → Run B and C together.** Both behaviours appear in one queue: GUL 0.60 (stale), MDP 0.45 (offline), DHN 0.45 check-first with no crew.

## 5. Case workflow (45 s), tab **Case details**, GUL-014

The progress steps run New → Assigned → Accepted by crew → Work started → Resolved → Closed.
**Assign to a crew** (your role `coordinator-1`, owner `crew_lead_night`, crew `CREW-N1`) → **Crew accepts** → **Start work** → **Mark resolved** with an **outcome** (e.g. *False positive: billing mistake* for an alarm that was not a leak). Tab **History** shows every step with the role name and the time; **download the full history (CSV)**. If someone else changed the case first, the console says so instead of overwriting.

## 6. Resilience (45 s)

- **Real database outage:** terminal `docker compose stop db` → reload the console. Red dot **Running in safe mode** and a red **Database unreachable** banner; the list still shows (last saved), and scenarios, reset, upload and actions are paused. `docker compose start db` → it recovers by itself in about 1 s.
- **System health** tab: **Turn off the citizen-report reader** → every area shows "gap: reports role unavailable" and confidence drops. **Turn off the decision service** → red "Backup ranking in use", every area needs a human check. Turn them back on.

## 7. Monitoring (20 s), Grafana tab (http://localhost:3000)

Status tiles (database, the checks: UP; areas needing review; stale feeds), requests per second and p95 latency per endpoint, errors, ingested rows accepted vs rejected, fusion runs, case actions. Load test: `docs/LOADTEST.md` (0% errors at 50 users). Validation: `docs/VALIDATION.md`.

## 8. The two end-to-end flows the brief asks for

**Flow 1: real leak → repaired.** *Detect:* GUL-014 night flow +17%, loss up (baseline). *Explain:* Case details, What's happening + evidence card. *Prioritise:* #1 with crew job 1. *Assign:* coordinator assigns CREW-N1; crew accepts and starts. *Monitor:* the History tab grows. *Recover:* **Run scenario E**: work order WO-8831 closes (`leak_repaired`, owner kept), the case closes in the history by `system:wo_update WO-8831`, night flow back to 18.9, and GUL drops to **#2, priority 10, "Back to normal after the repair"**.

**Flow 2: data goes bad → back to normal.** *Detect:* **Run scenario C**: two pressure feeds stale/offline. *Explain:* What we're not sure about (stale since 14:32, offline since 10:05). *Prioritise:* confidence capped (0.60 / 0.45), crew job 2 withheld. *Assign:* human check first. *Monitor:* System health and Grafana show the stale feeds. *Recover:* **Reset to the start** (feeds live again) → confidence back to high and both crew jobs return. The database version of the same loop: `docker compose stop db` → safe mode → `start db` → normal in about 1 s.

## Other scenarios (if asked)

- **A:** JTR-002 "Billing mistake, not a leak: the meters did not show more water going in" (consumption 612 vs usual 443, inflow flat 462 vs 457, apparent loss −150). Next step: meter/billing review.
- **D:** MDP-007 "Likely leak, plus extra hot-weather use on top" (night flow +63%, loss about 167 kL/day). Rule R4.

## Likely questions

- *Can it prove theft?* No. It flags suspected loss and asks for verification; "connection review" is a category, not a finding.
- *What if the AI invents a number?* The number guard drops the reply and shows the template card. Alerts in Bangla and Banglish are templates, so their numbers always come from the data.
- *Why is GUL above MDP when MDP loses more water?* Four independent checks agree on GUL, a clinic and a school are within 250 m, and its repair job is 13 days old; MDP's evidence rests mostly on one check. Both get a crew job tonight.
- *What happens if a leak is never fixed?* Days already judged as a suspected leak are kept out of the baseline, so a long leak stays visible (validation run 1 found and fixed this).
- *How do analysts record false alarms?* Resolve or close with a "False positive: ..." outcome; it goes into the history and the CSV export.
