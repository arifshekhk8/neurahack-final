# Lessons from the preliminary, turned into rules for today

Full analysis: [POSTMORTEM.md in the prelim repo](https://github.com/arifshekhk8/neurahack/blob/main/arif/docs/POSTMORTEM.md).

**What happened:** rank 30 / 214 on the leaderboard and a private score (0.968) that held up perfectly. But the organisers' hand review took **0.07** off, which dropped us to the waiting list. We only reached the Final because a place opened up. The model was fine; we lost marks on how verifiable and clean our package was, and we were too close to the cut.

| # | Lesson | Rule for today |
|---|---|---|
| 1 | The review decided more than the leaderboard | Treat the judging criteria as half the contest. Self-score at 12:30 and 15:00 ([RULES.md](RULES.md) §3) |
| 2 | Our default run replayed saved LLM answers, and the API key had no credit left for the organisers' re-run | The output judges see must **recompute live** from code. If they will re-run with our key, **leave credit for that run** |
| 3 | We printed 38 test rows early on and had to disclose it | **Never print test rows.** Aggregates only |
| 4 | One choice in the pipeline was made using test rows (model agreement), and we disclosed it | Every threshold, weight and selection rule comes from our validation data only |
| 5 | The package was hard to read: 48 cells, internal names like "S11", "blend A" | README and slides in plain words for a stranger; a short, ordered pipeline (`scripts/01_…`, `02_…`) |
| 6 | The LLM steps were our two biggest gains (+0.025 Qwen, +0.028 Claude), but we first tried an LLM 7 hours in and Claude 17 hours in | **Benchmark LLMs in the first hour** when the task involves language |
| 7 | We spent the budget on the priciest model for 15% of rows; a ~10× cheaper model was as accurate | Measure accuracy *and* cost per 1,000 rows for 2–3 models before spending; coverage first |
| 8 | Extra model seeds and architectures took hours and added nothing | Timebox experiments; stop when the gain is smaller than the noise |
| 9 | We used extra Kaggle accounts on a verbal OK we never got in writing | One account per person. Get unusual permissions in writing |
| 10 | Our validation sets were small (≈150 rows) and AI-written | Bigger, balanced validation (≥ 50 per class if we write it), one part kept blind |
| 11 | What worked: no overfitting to the leaderboard, steady logging, a notebook that reproduced 99.999% | Keep doing it: blind validation, [LOG.md](LOG.md) after every step, submit only clear improvements |
