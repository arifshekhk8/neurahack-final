# Responsible design

The platform **suggests**; people decide. It ranks where to look first, shows the evidence and says how sure it is.

## What the system never does

- Never assigns a case, dispatches a crew, changes billing or service, or moves a valve. Crew lines always end with "suggested, awaiting human assignment". Only a named person acting through the API (case actions, crew actions, manual reviews) changes a case, and every change is written to the audit trail.
- Never says anyone is stealing or using water illegally. The category `illegal_connection_review` is shown as "connection review (category only)", never as a finding.
- Never calls a leak "confirmed". The words we use are **suspected loss**, **needs verification** and **unusual pattern**.
- Never shows high confidence on stale, offline, estimated or conflicting data (caps below).

## When it asks for human review

`review_required` is set when any of these is true:

| Trigger | Why | Example |
|---|---|---|
| confidence < 0.60 (R7) | too uncertain to act on | any low-band item; the crew line says "human review first" |
| R1: many reports but flat meters and pressure | could be a viral or duplicate flood | Scenario B, DHN-003: confidence capped at 0.45, next step "Verify first: call back reporters and check the pressure logger" |
| R2: billing artifact | consumption jump with flat inflow is a billing batch, not a loss | Scenario A, JTR-002 and DHN-003 on 30 Nov |
| R3: stale or offline feed | we keep the last good values but freeze the hydraulic view | Scenario C: GUL capped at 0.60 (stale), MDP at 0.45 (offline), with times in the caveat |
| R6: a role is down | the rest is fused, confidence × 0.8, caveat "gap: <role> role unavailable" | Health page fault switch |
| fallback ranker in use | fusion failed; a simple rule ranker is used | every item gets `fallback=True` and a banner |

## Known false positives (shown as alternatives on the card)

1. **Billing spike.** A billing batch makes consumption jump while inflow stays flat, so the apparent loss turns negative (DHN-003 on 30 Nov: −129 kL). We label it `billing_artifact`, exclude that day from baselines and send it to meter/billing review, not to a crew.
2. **Demand surge (heat).** Hot days raise consumption and inflow together (MDP-007 on 29 Nov). Night flow stays flat, so it is not a leak. When a leak and heat happen together (Scenario D) the card tells both stories and the demand part is not counted as loss.
3. **Viral or duplicate reports.** Ten posts about one complaint, several without `duplicate_of` and some without an area hint (Scenario B). We cluster them into unique complaints, give social media a lower weight, and with flat meters ask for verification first.

### What the operator sees (screenshots from the console)

**Billing spike (Scenario A):** JTR-002 reads *"Billing mistake, not a leak"*, needs a human check, and goes to a meter/billing data review with no crew.

![Scenario A: billing artifact, no crew](img/scenario_a_billing_artifact.png)

**Viral reports (Scenario B):** DHN-003 reads *"Many complaints, but meters and pressure look normal: check before sending anyone"*, low confidence (striped bar), and gets no crew. The only night crew's two jobs stay on the two real leaks.

![Scenario B: report flood goes verification-first](img/scenario_b_viral_reports.png)

**Stale feed (Scenario C):** GUL-014's case page explains what is happening in plain words, keeps its last readings, caps confidence at 0.60 and lists *what we're not sure about* (feed stale since 14:32 UTC, 3 h 28 min old).

![Scenario C: stale pressure feed, capped confidence](img/scenario_c_stale_feed.jpg)

### Documenting false positives (NRW analyst)

The **NRW Analyst** view records a finding on any case (for example *false positive: copied or viral reports*) with an evidence note, and a false-positive finding cannot be saved without that note. When a case is resolved or closed, the console also asks for an **outcome**: leak found and repaired, no leak found, *false positive: billing mistake*, *false positive: hot-weather demand*, *false positive: copied or viral reports*, data problem, or other. The outcome is written into the audit trail (`note` starts with `Outcome: ...`) and exported with it, so false positives are counted, not forgotten. The analyst view shows the running count of documented false positives.

## Personal data

- Report text can hold phone numbers or emails. `observability.redact()` masks phone numbers (`01XXXXXXXXX`, `+880…`, also in Bangla digits) and emails before anything is logged.
- Event logs keep only the first 40 characters of report text, after redaction.
- Rejected ingest rows are stored redacted.
- API keys live only in `.env` (git-ignored) and are never logged.

## Limits of the optional AI wording

- Off unless `ANTHROPIC_API_KEY` is set and `NRW_LLM_ENABLED=1`. The template card always works without it.
- The model sees only the queue item JSON, nothing else.
- **Number guard:** every number in the reply (Bangla digits converted first) must appear in the item. One invented number means the reply is thrown away and the template is shown.
- A reply with any banned word (theft, illegal, fraud, stolen, culprit, confirmed leak, and their Bangla forms) is thrown away too.
- Low effort, 20 s timeout, and one retry if the number guard rejects the first reply; any other failure falls back to the template. Every call is logged as `llm_call` with its result.
- The prompt forbids computed numbers (sums, differences, percentages that are not in the data) and markdown.
- The UI labels it "AI wording from evidence fields" so nobody mistakes it for a finding.

## Tests that protect these rules

- `tests/test_explain.py`: no banned word in any card, Bangla alert or Banglish alert; number guard rejects invented numbers; fallback on no key, bad reply or error.
- `tests/test_observability.py`: phone numbers and emails are masked; report text is cut to 40 characters.
- Fusion tests check the R1/R3/R6 caps and `review_required`.
