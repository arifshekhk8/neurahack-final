# Game plan for Fri 4 Dec

## The day (from the organisers' email)

| Time | What happens |
|---|---|
| 8:00–8:30 | Check-in (bring student IDs) |
| 9:00 | Seated in the competition arena |
| **9:30** | **Competition starts** |
| **16:30** | **Competition ends** |
| 17:00 | Top 10 announced (after evaluation) |
| 17:30–19:30 | Presentations by the top 10 (≈ 12 minutes per team, so plan ~6–7 min talk + Q&A; confirm the format on the day) |
| 20:00 | Top 5 announced, prize-giving |

We have **7 hours**. The top 10 is chosen by an evaluation we don't know yet. In the prelim, a hand review decided more than the leaderboard did ([LESSONS.md](LESSONS.md)), so plan for both: a strong result **and** a package that judges can verify and understand.

## Time plan

| Time | Phase | Output by the end |
|---|---|---|
| 9:30–9:50 | **Read and decide (all three, no code).** Read the whole brief twice. Fill [PROBLEM.md](PROBLEM.md) and [RULES.md](RULES.md). Write down how we are judged. Collect questions for the organisers and ask them at once. Choose the playbook in [PLAYBOOKS.md](PLAYBOOKS.md) | Filled sheets, a one-paragraph plan, roles confirmed |
| 9:50–10:40 | **Skeleton end to end.** Data loads; the simplest possible approach produces a valid deliverable (a baseline submission, or a demo that runs on one example). In parallel: a validation set and judging checklist (leader), a quick benchmark of 2–3 LLMs on 20–50 labelled rows if an LLM could help (Arif) | **Checkpoint 1 (10:40): something valid exists**, logged in [LOG.md](LOG.md) |
| 10:40–12:30 | **Build sprint 1.** The approach most likely to win, measured on our validation set. Stand-up every 45 minutes (5 min: result, blocker, next) | **Checkpoint 2 (12:30): pick the final approach.** Drop dead ends |
| 12:30–13:00 | Lunch in shifts (never all three away; something keeps running) | |
| 13:00–15:00 | **Build sprint 2.** Improve the chosen approach, add robustness, add the analysis judges want (errors, languages/groups, failure cases), and polish the demo | Best result + analysis |
| **15:00** | **FEATURE FREEZE.** No new ideas, models or features after this. Only fixes, packaging, slides | |
| 15:00–15:45 | **Make it verifiable.** Fresh-clone run, final output from code, README, declarations, select final submission(s) | Package that re-runs from scratch |
| 15:45–16:15 | **Package and present.** End-of-day checklist in [CHECKLIST.md](CHECKLIST.md). Slides draft, demo backup video | Ready to hand in |
| 16:15–16:20 | **Submit** (target 16:20, hard stop 16:30). Screenshot the confirmation, push to GitHub | Submitted |
| 16:30–17:30 | Rehearse the presentation twice, timed. Prepare Q&A answers | Ready if we are top 10 |

If the organisers announce a different schedule or extra milestones, rewrite this table first.

## Rules for decisions

1. **The leader decides** scope, submissions and timing when we disagree. Discuss for at most 3 minutes, then decide.
2. **Validation, not intuition.** A change goes in only if it beats the current best on *our* validation set (or the judging checklist, for product tasks). Log the number.
3. **Valid first, clever later.** Never be more than 30 minutes away from a valid, submittable state. Keep the last good version tagged (`git tag good-HHMM`).
4. **Timebox experiments.** Each idea gets a time budget (usually 30–45 min). Over budget with no gain → drop it.
5. **Spend money on coverage first.** If an LLM is the strongest tool, use a cheap, accurate model on everything before an expensive one on a few hard cases. Cost-check on 20 rows before any big run.
6. **Submissions** (if there is a leaderboard): only after the validator says VALID, the change is logged, and the leader says yes. Keep at least one submission in reserve until the last hour.
7. **Nothing manual in the output.** If a step can't be re-run from code by a stranger, it is not done.
8. **Ask the organisers in writing** (or in front of witnesses) about anything unclear; note the answer in [RULES.md](RULES.md).

## Checkpoint questions (every stand-up)

- What is our current best result, and is it saved, logged and reproducible?
- What is the single most valuable next step?
- Is anyone blocked? Does anyone need a second pair of eyes?
- Are we on time for the 15:00 freeze? If not, what do we cut?
