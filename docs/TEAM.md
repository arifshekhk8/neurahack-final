# Team: roles and how we work

## Roles (proposal: agree tonight, change freely)

| Person | Role | Owns |
|---|---|---|
| **Meherab** (leader) | **Problem owner and voice of the team** | Reads the rules closely; talks to the organisers; fills [PROBLEM.md](PROBLEM.md)/[RULES.md](RULES.md); builds the validation set or judging checklist; final call on scope, time and submissions; leads the presentation |
| **Arif** | **Builder (models and AI)** | Pipeline end to end; baselines; LLM benchmark and API spending; Kaggle GPU jobs; making the final output reproducible from a fresh clone |
| **Saikat** | **Data, demo and quality** | Data checks (aggregates only); rule/feature ideas; error analysis on validation data; the Streamlit demo; slides visuals; runs the fresh-clone test at 15:00 (someone who didn't write the code) |

Everyone: log results in [LOG.md](LOG.md), declare resources in [DECLARATIONS.md](DECLARATIONS.md), and say early when blocked.

## How we talk

- **One group chat** for links, files and decisions. Decisions get one line in [LOG.md](LOG.md) too.
- **Stand-up every 45 minutes** (5 minutes, standing): my result, my blocker, my next step. The leader keeps time.
- Interrupt immediately for: a rule question, a possible leak, a broken submission, anything costing money.
- If two people disagree for more than 3 minutes, the leader decides and we move on.

## How we share code (avoid merge pain)

- Shared, tested helpers live in `toolkit/`. The day's pipeline goes in `scripts/` (one file per step, numbered: `scripts/01_prepare.py`, `02_train.py`, ...).
- Exploration goes in `notebooks/<name>/` so nobody edits someone else's notebook.
- Before pushing: `git pull --rebase`, then `git push`. Commit small, with clear messages, no AI-attribution lines.
- Big files (data, models, predictions) never go in git: `data/`, `artifacts/`, `submissions/` are ignored. Share them through Kaggle datasets or Google Drive.
- Tag every good state: `git tag good-HHMM && git push --tags`.

## Using AI coding agents (Claude Code, Puku)

- They read [AGENTS.md](../AGENTS.md) for the rules. Give them one clear task at a time with the file names involved.
- Review what they change before committing; run the tests (`.venv/bin/python -m pytest -q`).
- Don't let an agent print test data, submit, spend money or delete files without a human saying yes.
