# Instructions for AI coding agents (Claude Code, Puku CLI, others)

You are helping team Token Effort in the NeuraHack 2026 Final, a one-day competition (9:30 AM – 4:30 PM BST, Fri 4 Dec 2026). Time is short and mistakes are expensive.

## Read first
- `docs/PROBLEM.md` and `docs/RULES.md`: the day's task and rules (filled in by the team when the problem is announced). If they are still empty, ask the team before building anything.
- `docs/GAMEPLAN.md`: the time plan. After 15:00 there is a feature freeze: only fixes, packaging and the presentation.
- `docs/TOOLS.md`: the ready-made toolkit. Reuse `toolkit/` before writing new code.

## Hard rules (breaking these can disqualify the team)
1. **Never print, display or read raw test rows.** For test data use aggregate statistics only (`toolkit.common.profile`). Use training/validation data for error analysis.
2. **Never train, tune, pseudo-label or pick thresholds on test data.** Test rows only pass through a finished model, or an LLM at prediction time. Every choice is made on our own validation data.
3. **No hand-written or hand-edited predictions.** Every prediction comes from code that can be re-run.
4. **Declare every external resource** (model, dataset, API, library, tool) in `docs/DECLARATIONS.md` the moment it is used.
5. **API keys live only in `.env`** (git-ignored). Never hard-code, print or commit a key.
6. **Kaggle accounts:** the main account is the default one in `~/.kaggle`. Extra accounts saved with `kaggle/save_token.sh` are for GPU compute; run commands as them with `kaggle/kaggle_as.sh <user> ...`. Never print tokens.
7. Follow the organisers' written rules in `docs/RULES.md`. If something is unclear, ask the team to get the answer from the organisers in writing.

## How to work
- Write in plain English. Short sentences. Explain what a result means, not only the number.
- **Ask before:** any competition submission, any paid API run expected to cost more than $2, deleting files, or changing the plan in `docs/GAMEPLAN.md`.
- Log every experiment, submission and decision in `docs/LOG.md` right away (time, what changed, validation score, takeaway).
- Commit small and often with a clear imperative message; `git pull --rebase` before `git push`. **Do not add `Co-Authored-By` or any AI-attribution line to commits.**
- Keep each laptop under ~70% CPU: run local jobs with `nice -n 10` and capped threads (`OMP_NUM_THREADS=4`). Heavy training goes to Kaggle GPU (`kaggle/`).
- Prefer the simplest thing that works end to end, then improve. A valid, reproducible result at 11:00 beats a perfect one at 16:40.
- Everything the judges see must re-run from a clean clone: no hidden manual steps, no files that only exist on one laptop.
