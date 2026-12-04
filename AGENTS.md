# Instructions for AI coding agents (Claude Code, Puku CLI, others)

You are helping team Token Effort in the NeuraHack 2026 Final (Fri 4 Dec 2026, **10:00–17:00 BST, deadline 17:00 sharp**). We are building a **Water Loss & Leak Prioritization Command Platform**. Time is short and mistakes are expensive.

## Read first
- `docs/ARCHITECTURE.md`: the design. Every formula, threshold, contract and endpoint is there. Follow it; if you must change a decision, update the file in the same commit and tell the team.
- `docs/PLAN.md`: the tasks. Work on **one task at a time**, test first, using its Files and Interfaces blocks.
- `docs/PROBLEM.md` and `docs/RULES.md`: the brief and its rules. The organisers' PDF is `docs/problem_statement.pdf`.
- `docs/GAMEPLAN.md`: owners and timeline. **Feature freeze at 15:30**: after that, only fixes, documents and rehearsal.
- **Working for Meherab or Saikat?** Read `team/<name>/README.md` first. Work on branch `<name>` only, touch only the files listed there, and open a pull request. **Never push to `main`**; Arif reviews and merges.

## Hard rules (breaking these costs marks or the demo)
1. **Suggest, never act.** No code may assign a case, dispatch a crew, change billing or control anything automatically. Only a named human action through the API changes a case.
2. **Never show high confidence on stale, offline, estimated or conflicting data.** Follow the fusion caps (ARCHITECTURE §10).
3. **`ground_truth_tag` and `data/Data_Pack/samples/holdout_injection.csv` are for tests and validation only.** Never use them in roles, fusion or ranking, and never tune thresholds on them.
4. **Use the replay clock `as_of`, never `datetime.now()`,** for freshness, shifts and ages.
5. **Wording:** "suspected loss", "needs verification", "unusual pattern". Never: theft, illegal, fraud, stolen, culprit, confirmed leak. LLM text must pass the number guard or fall back to the template.
6. **Never modify `data/Data_Pack/`.** Generated rows are labelled `source="generated"`.
7. **API keys live only in `.env`** (git-ignored). Never hard-code, print, log or commit a key. Redact report text before logging (`observability.redact`).
8. **Declare every external resource** (library, model, API, dataset, tool) in `docs/DECLARATIONS.md` the moment it is used.

## How to work
- Plain English, short sentences. In the UI and documents, explain what a result means, not only the number.
- **Ask before:** any paid API run expected to cost more than $2, deleting files, changing an API contract in ARCHITECTURE §6/§13, or changing the plan in `docs/GAMEPLAN.md`.
- Log milestones, validation runs, load-test runs and decisions in `docs/LOG.md` right away.
- Tests: `.venv/bin/python -m pytest -q` must pass before every push. Write the failing test first (PLAN.md steps).
- Commit small and often with a clear imperative message; `git pull --rebase` before `git push`. **Do not add `Co-Authored-By` or any AI-attribution line to commits.**
- Keep each laptop under ~70% CPU: run local jobs with `nice -n 10` and `OMP_NUM_THREADS=4`.
- Prefer the simplest thing that works end to end, then improve. A working `docker compose up` at 12:15 beats a perfect one at 16:50.
- Everything the judges see must re-run from a clean clone with `docker compose up --build`: no hidden manual steps, no files that only exist on one laptop.
