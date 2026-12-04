# Team workspace: how Meherab and Saikat work, and how code reaches `main`

Each teammate has a folder with their own brief:

| Folder | Who | What's inside |
|---|---|---|
| [meherab/](meherab/README.md) | Meherab (leader) | Deploy (Docker + Postgres + Prometheus), observability, explanations + Bangla alert, load test, judged documents |
| [saikat/](saikat/README.md) | Saikat | Operator UI (Streamlit), validation report, demo driving and rehearsal |

Arif (with Claude Code) builds the backend and intelligence on `main` and is the **only one who merges into `main`**.

## The flow (5 commands)

Your branch already exists: `meherab` or `saikat`. You never push to `main`.

```bash
git fetch origin && git checkout <your-name>            # once, at the start
# ... work only in the files your brief lists ...
git add <your files> && git commit -m "Add queue page"  # small commits, imperative message, NO AI co-author line
git fetch origin && git merge origin/main               # pick up the latest contracts and backend (every stand-up)
git push origin <your-name>
```

Then **open a pull request** at `https://github.com/arifshekhk8/neurahack-final/compare/main...<your-name>`, or run `gh pr create --base main --head <your-name> --fill`. Post "PR ready: <what>" in the group chat.

## What happens to your PR

Arif's agent reviews it within about 15 minutes:
1. It reads the diff against your task in [docs/PLAN.md](../docs/PLAN.md) and the contracts in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
2. It runs the full test suite (and `docker compose up` for deploy changes).
3. It either **merges** (you'll see it on `main`; run `git merge origin/main`), or leaves **review comments** on the PR. Fix them on the same branch and push again; the PR updates itself.

Small PRs merge fast. One page or one module per PR is ideal.

## Rules (also in [AGENTS.md](../AGENTS.md))

- **Only touch the files your brief lists.** If you need a change in someone else's file (for example a new API field), ask in the chat. Don't edit it.
- **The contracts are fixed** (ARCHITECTURE §6 data shapes, §13 endpoints). If one is wrong or missing, tell Arif; he changes it on `main` and you merge it in.
- Never commit `.env`, keys or tokens. No `Co-Authored-By` or AI-attribution lines in commits or PRs.
- Run `.venv/bin/python -m pytest -q` before you push.
- Mock data for building before the API is live: [tests/fixtures/queue_sample.json](../tests/fixtures/queue_sample.json).
- The live API is expected on `main` by **11:45**. After `git merge origin/main`, run it with `.venv/bin/uvicorn nrw.api:app --port 8000` (or `make dev` once the Makefile is merged).
