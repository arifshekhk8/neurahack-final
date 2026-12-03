# Playbooks: what to do first, by type of problem

Pick the section that matches [PROBLEM.md](PROBLEM.md) §2. Each playbook has the first 70 minutes spelled out, because that is where most teams lose time. Commands are in [TOOLS.md](TOOLS.md).

---

## A. Prediction with labelled data (tabular, text or image), maybe a leaderboard

**First 70 minutes**
1. Download the data into `data/`. Profile it (aggregates only): `profile(read_table('data/train.csv'))`.
2. Find the metric and the submission format. Validate the organisers' sample submission with `toolkit.validate_submission` to learn the format.
3. Build an honest validation split. Use cross-validation by default. Group by user/session if rows from one entity repeat; split by time if test is in the future. **The split must look like train → test.**
4. Run the baseline in one command:
   - text: `python -m toolkit.baseline_text --train data/train.csv --test data/test.csv --text-col text --target label --id-col id --out-dir artifacts/tfidf`
   - tabular: `python -m toolkit.baseline_tabular --train data/train.csv --test data/test.csv --target y --id-col id --out-dir artifacts/gbm`
5. Validate and (if allowed) submit the baseline, so a valid submission exists by 10:40. Log CV vs leaderboard.

**Then, in order of usual payoff**
- Text: a fine-tuned multilingual transformer on Kaggle GPU (XLM-R large was our best single model in the prelim; mmBERT-based models were close). The prelim trainer is in `arifshekhk8/neurahack` → `arif/scripts/05_train_transformer.py`.
- Text with nuance: **an LLM as classifier** on the rows our model is unsure of (cascade), or on all rows if budget allows. Benchmark it on validation first.
- Tabular: feature engineering from domain sense (ratios, counts per group, date parts), then tune boosting lightly. Target leakage check: no feature should be "too good".
- Blend 2–4 different models (`toolkit.blend`) with simple weights picked on validation.

**Traps:** a CV score that disagrees with the leaderboard (check the split); tuning on the public leaderboard; forgetting the class balance in macro-F1 (`class_weight="balanced"` is on in the baselines).

---

## B. Text task with few or no labels (like the prelim)

**First 70 minutes**
1. Read the label definitions closely. Write the priority rules down (which label wins when two fit).
2. **Build a labelled validation set by hand** (leader + one more): 100–200 examples written from the guide, *not* copied from test. Keep a second small set blind for the final choice.
3. **Benchmark LLMs on it at once** (20–50 rows each, minutes and cents): Claude Opus 5.5, Claude Sonnet 5.5, Claude Haiku 5.5, and any free option allowed. Put the label guide and examples in `prompts/classify.md`, then run `python -m toolkit.llm classify --input data/dev.csv --labels "a,b,c" --out artifacts/llm/dev_opus.jsonl --limit 50`.
4. Decide from that table how to spend the budget (see below).

**Choosing the approach** (prelim lesson: the LLM was our biggest gain, and we found it too late)
- If an LLM is clearly the most accurate and the budget covers the test set → **LLM on all rows** (Batch API = half price), with a trained model as a fallback.
- If the budget covers only part → train a fast model (TF-IDF / transformer on synthetic + given data) and send the **least confident rows** to the LLM.
- Synthetic training data: write it with an LLM from *specifications* (label, style, language), labels come from the spec, never from test text (`prompts/generate_data.md`).

**Traps:** printing test rows "just to see the format"; picking a threshold by looking at test predictions; spending the whole budget before checking cost per 1,000 rows.

---

## C. Build an AI app / chatbot / RAG / agent

**First 70 minutes**
1. Write the user story in one sentence and three example inputs with the ideal outputs. These become the demo script **and** a mini test set.
2. Make the thinnest version that works end to end: Streamlit (`app/streamlit_app.py`) calling Claude with one good system prompt (`toolkit.llm.ask` or the SDK directly). Run it on the three examples.
3. Only then add parts: retrieval over the given documents (start simple: split into chunks, keyword/TF-IDF search, pass the top chunks to Claude; embeddings only if needed), tools, memory, a nicer UI.

**What usually wins**
- It works live on the judges' own example. Handle bad input gracefully.
- It is grounded: answers cite the source passage; it says "I don't know" when the documents don't cover it.
- Measured: a small eval table (10–30 cases, pass/fail) shown in the slides.
- Clear value for a real user in Bangladesh (language: Bangla/Banglish support is a plus if relevant).

**Traps:** building a big UI before the core works; no backup if the venue internet fails (record a demo video by 16:00); API key in the code; slow responses on stage (use `effort="low"` for chatty parts, stream long answers).

---

## D. Computer vision or audio

**First 70 minutes**
1. Look at class balance and image/audio sizes (aggregates). Check the submission format.
2. Zero-shot or pretrained baseline: a pretrained backbone (timm / Hugging Face) as a feature extractor + logistic regression, run on Kaggle GPU (`kaggle/template/run.py`). Claude can also read images (vision) for small sets or for labelling help on *training* data.
3. Then fine-tune the backbone with augmentations; use 2 GPUs with `torch.distributed.run`.

**Traps:** training on the Mac (too slow; stays under 70% CPU only for small jobs); forgetting test-time resizing must match training; data loaders that read every file every epoch from slow storage (cache once).

---

## E. Open-ended product / social-impact solution

**First 70 minutes**
1. Pick one user, one painful problem, one measurable outcome. Write it as: "For ___ who ___, our app ___, unlike ___."
2. Sketch the 3 screens of the demo on paper. Decide what is real (working AI) and what is mocked (be honest in the slides).
3. Build the AI core first (the part that would impress a technical judge), then the screens.

**Judges usually reward:** a working demo, clear impact (who, how many, why now), feasibility (cost per user, data available), and honesty about limits. Bring numbers: even a quick test on 20 examples beats none.

---

## Always (every type)

- Log every result in [LOG.md](LOG.md); declare every resource in [DECLARATIONS.md](DECLARATIONS.md).
- Keep the deliverable valid at all times; tag good states (`git tag good-1130`).
- Analysis for judges: confusion matrix, errors by group (language, length, source), 3–5 honest failure examples **from validation data**, and what we would do next.
