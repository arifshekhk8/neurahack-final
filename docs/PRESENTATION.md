# Presentation (17:30–19:30, top 10 only)

> **Not planned yet.** This is the generic outline from before the problem was known. We rewrite it for the water-loss platform after submitting (team decision, 10:20). Until then, don't spend time here.

About 2 hours for 10 teams → roughly **12 minutes each**. Plan a **6–7 minute talk + live demo**, leaving time for questions. Confirm the exact format with the organisers in the morning and update this line: ______

Start the slides at **15:45** (after the freeze), finish by 16:30, rehearse twice before 17:30. Use Google Slides so all three can edit; download a PDF copy as backup.

## Slide outline (7 slides)

| # | Slide | Content | Time |
|---|---|---|---|
| 1 | **The problem** | One sentence + why it matters in Bangladesh (who is affected, one number) | 30 s |
| 2 | **Our approach** | One diagram: input → steps → output. Name the key idea that makes it work | 1 min |
| 3 | **How we know it works** | Validation method in one line (and why it has no leakage); headline score; baseline vs ours | 1 min |
| 4 | **Live demo** | 2 prepared examples + 1 tricky one (a case that looks like X but is Y) | 2 min |
| 5 | **Where it fails and why** | Confusion matrix or 2–3 honest failure examples from validation data; robustness results (languages, noise, new cases) | 45 s |
| 6 | **Cost, speed, reproducibility** | Time per item, cost per 1,000 items, "fresh clone → same result", resources declared | 30 s |
| 7 | **What's next + team** | 2–3 concrete next steps; names and roles | 15 s |

## Demo script

1. Have the app already open and warmed up (first call done) before walking on stage.
2. Example 1: easy, shows the main feature. Example 2: shows the clever part. Example 3: a tricky case we handle correctly.
3. If the network or app fails: switch to the **backup video** without apologising at length ("here is the same run recorded an hour ago").
4. Keep the font large (Cmd + plus in the browser) and close notifications (Focus mode).

## Who says what

| Part | Speaker |
|---|---|
| Problem, approach, results | Meherab |
| Demo | Saikat (drives) / Arif (explains) |
| Technical questions | Arif |
| Next steps and close | Meherab |

## Likely questions (prepare one-line answers)

- How did you validate? How do you know there is no leakage from the test data?
- Why this model / approach instead of a simpler one? What did you try that didn't work?
- How much does it cost per 1,000 items, and how fast is it?
- Could someone else re-run it and get the same result? (Answer: fresh-clone test at 15:00, seeds, declared resources.)
- What happens with Bangla / Banglish / noisy / unseen inputs?
- If you used an LLM: what if the API is down or gives a different answer next time?
- What are the ethical risks (false positives, privacy) and how do you handle them?
- What would you do with one more week?

## Rehearsal checklist
- [ ] Timed run under 7 minutes, twice
- [ ] Every number on the slides matches [LOG.md](LOG.md)
- [ ] Laptop charged, HDMI/USB-C adapter tested, app open, backup video on the desktop, PDF of slides on a USB stick / Drive
