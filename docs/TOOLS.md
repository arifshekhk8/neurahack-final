# Tools cheat sheet

Run everything from the repo root. `py` below means `.venv/bin/python` (or activate it: `source .venv/bin/activate`).

## Our toolkit (tested: `py -m pytest -q`)

```bash
# Look at data without printing rows
py -c "from toolkit.common import read_table, profile; profile(read_table('data/train.csv'), 'train')"

# Baselines (cross-validated score + submission + saved model in --out-dir)
py -m toolkit.baseline_text    --train data/train.csv --test data/test.csv --text-col text --target label --id-col id --out-dir artifacts/tfidf
py -m toolkit.baseline_tabular --train data/train.csv --test data/test.csv --target y --id-col id --drop free_text --out-dir artifacts/gbm

# Score predictions on OUR labelled data
py -m toolkit.evaluate --truth data/dev.csv --pred artifacts/tfidf/submission.csv --id-col id --target label

# Check a submission before uploading (last line VALID / INVALID)
py -m toolkit.validate_submission submissions/sub.csv --sample data/sample_submission.csv --allowed label=0,1,2

# Blend model probabilities (weights picked on validation, then reused on test)
py -m toolkit.blend --probs artifacts/tfidf/oof_probs.csv:0.4 artifacts/gbm/oof_preds.csv:0.6 --truth data/train.csv --target label
```

Outputs per baseline: `metrics.json`, `oof_probs.csv` (honest cross-validated probabilities), `test_probs.csv`, `submission.csv`, `model.joblib`.

## Claude API

Key in `.env` as `ANTHROPIC_API_KEY`. Check it: `py -m toolkit.llm ping`.

| Model | ID | $ per 1M input / output | Use for |
|---|---|---|---|
| Claude Opus 5.5 | `claude-opus-5-5` | 4 / 20 | Default: hardest judgments, best accuracy |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | 2 / 10 | Half the price, close in quality |
| Claude Haiku 5.5 | `claude-haiku-5-5` | 0.10 / 0.50 | Very cheap bulk work; check accuracy first |

- **Batch API halves the price** (results in minutes to hours). **Prompt caching**: a repeated system prompt costs ~10% after the first call (on by default in `toolkit.llm`).
- Claude Opus 5.5 always thinks; control depth and cost with `effort`: `low` for classification, `medium` default, `high` for hard reasoning.
- In the prelim, Opus via the Batch API cost about **$1.3 per 1,000 short messages** (6k-token cached prompt). Measure on 20 rows before any big run.

```bash
# Label rows (answers cached in a .jsonl; rerun continues where it stopped)
py -m toolkit.llm classify --input data/dev.csv --id-col id --text-col text --labels "a,b,c" \
   --prompt prompts/classify.md --out artifacts/llm/dev_opus.jsonl --limit 20
py -m toolkit.llm classify ... --dry-run                      # show the request, send nothing
py -m toolkit.llm classify ... --model claude-sonnet-5-5      # compare models on the same rows
py -m toolkit.llm batch-submit --input data/test.csv ... --tag test_v1     # half price
py -m toolkit.llm batch-collect --tag test_v1 --out artifacts/llm/test_v1.jsonl
```

In Python (notebook or app):

```python
from toolkit.llm import ask, get_client, build_params, call, text_of
print(ask("Summarise this brief in 5 bullets: ...", effort="low"))

client = get_client()
msg = call(client, build_params(system="You are ...", user="...", effort="medium", max_tokens=16000))
print(text_of(msg), msg.stop_reason)       # check stop_reason: "refusal" means declined
```

`call()` turns on the server-side fallback (if a request is declined for safety reasons, another model answers in the same call). Turn it off with `fallback=False` or `--no-fallback`.

## Kaggle

```bash
kaggle competitions download -c <slug> -p data && (cd data && unzip -o -q '*.zip' && rm -f *.zip)
kaggle competitions submit -c <slug> -f submissions/sub.csv -m "what changed"     # leader says yes first
kaggle competitions submissions -c <slug>                                        # scores so far

# Accounts: the main account is the one in ~/.kaggle ("default"). Extra accounts are for GPU compute.
bash kaggle/save_token.sh                      # copy a token on kaggle.com first; saves it under its username (never printed)
bash kaggle/kaggle_as.sh --list                # which accounts are saved
bash kaggle/kaggle_as.sh <user> kernels list --mine     # any kaggle command as that account

bash kaggle/upload_code.sh <user|default> "msg"         # toolkit/scripts/prompts -> private dataset <user>/neurahack-final-code
cp -r kaggle/template kaggle/train_x                    # new GPU job: edit run.py (+ data sources in kernel-metadata.json)
bash kaggle/push.sh kaggle/train_x <user|default> --wait   # "OWNER/" becomes that account; waits; outputs -> artifacts/kaggle_<name>/
bash kaggle/kaggle_as.sh <user> kernels logs <user>/<kernel>   # if it failed
```

GPU: T4 ×2, at most ~12 h per run, 2 GPU sessions at once per account, ~30 GPU hours per week per account.

## Puku (provided by the organisers)

- CLI: `npm install -g @puku/puku-cli` (Node 20+) or the native installer on https://puku.sh/docs/puku-cli/introduction. A terminal agent like Claude Code: it reads/edits files, runs commands, and asks before each tool call. Useful commands: `/help`, `/review`, `/compact`, `/agents`, `/mcp`.
- Editor: a VS Code fork with AI chat and completions: https://puku.sh/docs/puku-editor/introduction
- If it doesn't read `AGENTS.md` automatically, paste it in at the start of a session.

## Git

```bash
git pull --rebase && git add -A && git commit -m "Add X" && git push    # small commits, no AI-attribution lines
git tag good-1130 && git push --tags                                   # mark a state we can return to
git log --oneline -10                                                  # what happened
git restore --source good-1130 -- path/to/file                         # get a file back from a good state
```

## Demo

```bash
.venv/bin/streamlit run app/streamlit_app.py                           # http://localhost:8501
.venv/bin/streamlit run app/streamlit_app.py --server.address 0.0.0.0  # teammates on the same Wi-Fi open http://<laptop-ip>:8501
ipconfig getifaddr en0                                                 # this Mac's IP on Wi-Fi
```

Record a backup demo video: **Cmd + Shift + 5** → "Record selected portion". Keep it under 2 minutes.

## Keeping the Mac responsive

`OMP_NUM_THREADS=4 nice -n 10 .venv/bin/python ...` for local jobs; anything heavy (transformers, big LLMs) goes to Kaggle. Watch CPU in Activity Monitor; keep it under ~70%.
