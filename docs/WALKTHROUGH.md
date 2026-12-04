# Walkthrough: every feature, click by click

This tour takes about 10 minutes. Each step says what to click and what you should see. All numbers come from the organisers' data and are reproduced on every fresh start.

**Before you start:** run `docker compose up --build` and open **http://localhost:8501**. Go to the **Practice scenarios** tab and click **Reset to the start**. Keep a terminal open in the repo folder for step 6. When the console asks for your name, use a role name such as `coordinator-1`.

**Time in the data.** The data is from 2025, so the platform runs on a *replay clock*: it starts at **16:30 UTC (22:30 Dhaka) on 1 Dec 2025**, inside the night shift, and moves forward only when a scenario is replayed. All "how old is this reading" checks use this clock, not today's date.

## 1. Tonight's priorities (tab **Priorities**)

- Top bar: green dot **All systems normal**, and the time in the data.
- **Tonight's plan:** crew job 1 of 2 → **DMA-GUL-014**; crew job 2 of 2 → **DMA-MDP-007**. Both use CREW-N1, an acoustic check before any digging, and wait for a coordinator. The data says only one night crew is free, and it can do two jobs.
- **#1 GUL-014:** "Likely leak: night-time flow is +17% above normal", high confidence, priority 67. The coloured bar shows how much each check added: night flow 29.4, pressure 12.4, reports 8.0, impact 16.9. All four checks agree.
- **#2 MDP-007:** night flow +57% above normal, the biggest loss. A hot-weather day on 29 Nov was correctly *not* called a leak.
- The other six areas are folded into "6 other areas look normal".

## 2. Scenario B: a flood of copied complaints

**Practice scenarios → Run scenario B.** The clock moves to 18:00 UTC. Go back to **Priorities**:

- **#3 DHN-003:** "Many complaints, but meters and pressure look normal: check before sending anyone". It has **low confidence** (striped bar) and the tag **Needs a human check**.
- Both crew jobs stay on GUL and MDP: a viral post does not take the only night crew.
- Click **Open** on DHN-003 and read **What's happening**: "3 separate citizen complaints recently. Many of them are copies of the same social post." Then read **What we're not sure about**: the reports say there is a problem, but night flow is 12.4 against a normal 12.36 kL/h and the live pressure feed is normal (rule R1).
- Tab **Citizen reports:** the 10 raw reports. The copies share one "same complaint as" id, and one wrong language label is corrected (`en -> banglish`).
- Tab **Alerts (Bangla / Banglish):** the same case as an English evidence card, a Bangla alert and a Banglish alert.

## 3. Scenario C: pressure sensors stop updating

**Practice scenarios → Reset to the start → Run scenario C.** The top bar turns amber, **Some data is late**, and a banner explains it.

- **Priorities:** crew job 1 → GUL; crew job 2 is **empty**, because MDP needs a human check first. "Needs a human check: 2 areas".
- GUL shows **medium confidence** and MDP **low**. DHN is unaffected because its feed is live: the safe mode applies area by area, not to everything.
- **Open GUL-014 → What we're not sure about:** "Pressure feed SNS-GUL-14A stale since **14:32 UTC (20:32 local)**, 3 h 28 min before the replay clock". Tab **Data and charts → Latest measurements**: night flow **21.5**, observed at **00:00 UTC**, flags **estimated, stale**. The last good reading is kept with its real time.
- **MDP-007:** feed **offline since 10:05 UTC**; "Human review first: confirm the data feeds"; no crew suggested.

**B and C together:** **Practice scenarios → Run B and C together.** Both behaviours appear in one list: GUL 0.60 (stale), MDP 0.45 (offline), DHN 0.45 check-first with no crew.

## 4. Working a case (tab **Case details**)

Reset to the start and open **GUL-014**. The progress steps run New → Assigned → Accepted by crew → Work started → Resolved → Closed.

1. **Assign to a crew:** your name `coordinator-1`, owner `crew_lead_night`, crew `CREW-N1`.
2. **Crew accepts → Start work → Mark resolved.** Resolving asks for an **outcome**, for example *Leak found and repaired*, or *False positive: billing mistake* for an alarm that was not a leak.
3. Tab **History:** every step with the name and the time. **Download the full history (CSV)** exports it.
4. Back on **Priorities**, the area is marked as handled. No new case opens for it until new readings arrive.

If someone else changed the case first, the console says so instead of overwriting their change.

**Explain this area in plain words:** with an API key in `.env`, this button asks Claude to reword the evidence card. Every number in the reply is checked against the data; if one does not match, the console shows the template card instead. Without a key the template card is shown.

## 5. A screen for each user (switch **View as** at the top)

| View | Who it is for | Try this |
|---|---|---|
| **Operator** | Control-room coordinator | The five tabs used above |
| **Control Room** | Reviewer of uncertain cases | After scenario B, DHN-003 is in the **review inbox**. Accept it, start it, then resolve it with an **outcome** such as *Signals look real: send a crew* or *False positive: copied or viral reports*. Back on Priorities, DHN-003 now shows **Human check done** and the "Needs a human check" box is empty. A resolved review can be handed to a crew |
| **Crew** | Crew / leak-detection lead | Pick `CREW-N1` to see **my jobs**: why this area was chosen, where it is on the map with nearby schools and clinics, and buttons to accept, start, resolve with **what was found** (for example *No leak found*) or **return it with a reason** |
| **NRW Analyst** | Analyst who checks the signals | Pick a case, read the evidence and the measurements, and **record a finding** such as *False positive: copied or viral reports*. The finding goes into the audit trail; the page counts every documented false positive, including those from the crew and the control room |

## 6. When things break

- **Database outage:** in the terminal run `docker compose stop db`, then reload the console. A red dot shows **Running in safe mode** with a **Database unreachable** banner. The list still shows the last saved state, and scenarios, reset, uploads and case actions are paused. Run `docker compose start db` and the console recovers by itself in about a second.
- **System health** tab: **Turn off the citizen-report reader** and every area shows "gap: reports role unavailable" with lower confidence. **Turn off the decision service** and a red "Backup ranking in use" banner appears; every area then needs a human check. Turn both back on.
- **Bad data:** on the **Practice scenarios** tab, open **Upload a data file and see rejected rows** and upload `data/Data_Pack/samples/invalid_ingest.csv` as `dma_metrics`. All 6 rows are rejected, each with its own reason (missing area, unknown area, bad time, not a number, negative value, unknown flag).

## 7. Monitoring

Open **http://localhost:3000** (Grafana, no login). The dashboard shows status tiles (database and each check up or down, areas needing review, stale feeds), requests per second and p95 latency per endpoint, errors, ingested rows accepted against rejected, fusion runs and case actions. Raw metrics are at http://localhost:8000/metrics.

## 8. The two end-to-end flows the brief asks for

**Flow 1: a real leak, found and repaired.**

| Stage | What you see |
|---|---|
| Detect | GUL-014 night flow +17% above normal, loss up |
| Explain | Case details: What's happening and the evidence card |
| Prioritise | Rank #1, crew job 1 |
| Assign | The coordinator assigns CREW-N1; the crew accepts and starts |
| Monitor | The History tab grows with each step |
| Recover | **Run scenario E.** Work order WO-8831 closes as `leak_repaired` and its owner is kept. The case closes in the history by `system:wo_update WO-8831`, night flow returns to 18.9, and GUL drops to **#2, priority 10, "Back to normal after the repair"** |

**Flow 2: data goes bad, then comes back.**

| Stage | What you see |
|---|---|
| Detect | **Run scenario C.** Two pressure feeds go stale or offline |
| Explain | What we're not sure about: stale since 14:32, offline since 10:05 |
| Prioritise | Confidence capped at 0.60 and 0.45; crew job 2 withheld |
| Assign | A human check comes first |
| Monitor | The System health tab and Grafana show the stale feeds |
| Recover | **Reset to the start.** The feeds are live again, confidence returns to high and both crew jobs come back. The database version of the same loop: `docker compose stop db` → safe mode → `docker compose start db` → normal |

## Other scenarios

- **A, billing mistake:** JTR-002 reads "Billing mistake, not a leak: the meters did not show more water going in". Consumption is 612 against a usual 443, while inflow stays flat (462 against 457), so the apparent loss is −150. Next step: a meter/billing review, with no crew.
- **D, leak plus hot weather:** MDP-007 reads "Likely leak, plus extra hot-weather use on top" (night flow +63%, loss about 167 kL/day). Rule R4 keeps the heat demand out of the leak volume.

## Questions you may have

- **Can it prove theft?** No. It flags suspected loss and asks for verification. "Connection review" is a category, not a finding.
- **What if the AI invents a number?** The number guard drops the reply and shows the template card. The Bangla and Banglish alerts are templates, so their numbers always come from the data.
- **Why is GUL above MDP when MDP loses more water?** Four independent checks agree on GUL, a clinic and a school are within 250 m, and its repair job is 13 days old. MDP's evidence rests mostly on one check. Both get a crew job tonight.
- **What if a leak is never fixed?** Days already judged as suspected loss are kept out of the baseline, so a long leak stays visible. Our validation found this weakness and we fixed it (see [VALIDATION.md](VALIDATION.md)).
- **How are false alarms recorded?** Resolve or close a case with a "False positive: ..." outcome, or record an analyst finding. Both go into the audit trail and the CSV export.
