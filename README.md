# Token Effort: NeuraHack 2026 Final

**Fri 4 Dec 2026 · North South University, Bashundhara · competition 9:30 AM – 4:30 PM**

Team **Token Effort**: Md. Meherab Hossain Talukder (leader), Saikat, Md Arif Shekh.
We don't know the problem yet. This repo is set up so that we can start the moment it is announced.

## On the morning (in this order)

1. **[docs/CHECKLIST.md](docs/CHECKLIST.md)**: what to finish tonight, what to bring, and what to check when we sit down.
2. **[docs/GAMEPLAN.md](docs/GAMEPLAN.md)**: the minute-by-minute plan for 9:30–16:30 and the rules for decisions.
3. When the problem arrives, all three of us fill in **[docs/PROBLEM.md](docs/PROBLEM.md)** and **[docs/RULES.md](docs/RULES.md)** together (first 20 minutes).
4. Pick the matching section of **[docs/PLAYBOOKS.md](docs/PLAYBOOKS.md)** and start building.

## All documents

| File | Use it for |
|---|---|
| [docs/CHECKLIST.md](docs/CHECKLIST.md) | Tonight, morning, bag list, and the end-of-day submission check |
| [docs/GAMEPLAN.md](docs/GAMEPLAN.md) | Timeline, checkpoints, feature freeze, decision rules |
| [docs/TEAM.md](docs/TEAM.md) | Who does what, how we talk, how we share code |
| [docs/PROBLEM.md](docs/PROBLEM.md) | Fill-in sheet: problem, data, deliverables, how we are judged |
| [docs/RULES.md](docs/RULES.md) | Fill-in sheet for the day's rules + our standing red lines + judging self-score |
| [docs/PLAYBOOKS.md](docs/PLAYBOOKS.md) | What to do first for each kind of problem (prediction, few labels, LLM app, vision, open product) |
| [docs/TOOLS.md](docs/TOOLS.md) | Command cheat sheet: toolkit, Kaggle, Claude API, Puku, git, demo |
| [docs/OPTIMIZATION.md](docs/OPTIMIZATION.md) | GPU and token optimisations to choose from once we have analysed the problem |
| [docs/PRESENTATION.md](docs/PRESENTATION.md) | Slide outline, demo script, Q&A preparation |
| [docs/LESSONS.md](docs/LESSONS.md) | What the preliminary taught us, turned into rules for today |
| [docs/LOG.md](docs/LOG.md) | Every experiment, submission and decision, as it happens |
| [docs/DECLARATIONS.md](docs/DECLARATIONS.md) | Every model, dataset, API and tool we use (judges check this) |
| [AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md) | Instructions for AI coding agents (Claude Code, Puku) working in this repo |

## Setup (each laptop, tonight)

```bash
git clone https://github.com/arifshekhk8/neurahack-final.git && cd neurahack-final
bash setup.sh                      # Python 3.11 venv + core libraries; creates .env from .env.example
.venv/bin/python -m pytest -q      # 5 tests, ~10 s, no internet or API needed
```

Then put the API key in `.env` (only on the laptop that runs API calls). Never commit `.env`.

## What is ready to use

| Tool | Command | What it gives us |
|---|---|---|
| Text baseline | `python -m toolkit.baseline_text --train ... --test ... --text-col text --target label` | TF-IDF + logistic regression, cross-validated score, submission, saved model |
| Tabular baseline | `python -m toolkit.baseline_tabular --train ... --test ... --target y` | Gradient boosting, handles missing values and categories, classification or regression |
| Scoring | `python -m toolkit.evaluate --truth ... --pred ... --target label` | Macro-F1, accuracy, per-class report, confusion matrix (or RMSE/MAE/R²) |
| Submission check | `python -m toolkit.validate_submission sub.csv --sample sample_submission.csv` | Columns, ids, row count, empty cells, allowed values → VALID / INVALID |
| Blending | `python -m toolkit.blend --probs a.csv:0.5 b.csv:0.5 ...` | Weighted average of model probabilities |
| Claude | `python -m toolkit.llm classify ... --limit 20` | Label rows with Claude (cached prompt, JSON answers, cost printout); `batch-submit` for half price |
| Demo app | `.venv/bin/streamlit run app/streamlit_app.py` | Web demo that loads our saved model; add the day's features |
| GPU fine-tune | `toolkit/gpu_train.py` (via `torch.distributed.run` on Kaggle) | Transformer classifier on both T4s: DDP, fp16, LoRA, grad checkpointing, per-epoch eval |
| Open-LLM classifier | `toolkit/vllm_classify.py` | vLLM, 4-bit models, prefix caching, 1-token answers with probabilities, sharding |
| Kaggle (3 accounts) | `kaggle/push.sh`, `kaggle/fanout.sh`, `kaggle/fetch.sh`, `kaggle/kaggle_as.sh` | Run jobs on any account, split work across all three (up to 6 GPU jobs at once) |

Details and examples: [docs/TOOLS.md](docs/TOOLS.md); working Kaggle examples in `kaggle/examples/`.

## Layout

```
docs/        plans, fill-in sheets, log            toolkit/   tested helper code (baselines, scoring, Claude)
scripts/     the day's own code goes here           prompts/   prompt templates for Claude
app/         Streamlit demo                         kaggle/    GPU job template + push/upload scripts
notebooks/   exploration                            tests/     smoke tests for the toolkit
data/ artifacts/ submissions/   git-ignored (competition data is never committed)
```
