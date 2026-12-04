# Rules: the day's rules, our standing red lines, and a judging self-score

## 1. The day's rules (fill in from the organisers' brief, 9:30–9:50)

| Topic | What the rules say (quote) | What it means for us |
|---|---|---|
| Allowed models / APIs / tools | | |
| External data | | |
| Use of test data | | |
| Team / accounts | | |
| Submission format and limits | | |
| Code / reproducibility requirements | | |
| Disqualification triggers | | |
| Anything unusual | | |

Clarifications we received (who, when, exact words):

## 2. Our standing red lines (apply unless the day's rules explicitly allow otherwise)

1. **No learning from test data.** No training, pseudo-labelling, self-training, clustering or threshold-picking on test inputs. Test rows only go through finished models, or an LLM at prediction time.
2. **Never print or read raw test rows.** Aggregates only. (In the prelim, printing 38 test rows forced a rewrite and cost us review marks.)
3. **No manual labels or hand-edited predictions.** No pasting chatbot answers into files. Every prediction comes from code we can re-run.
4. **Declare everything** in [DECLARATIONS.md](DECLARATIONS.md) the moment we use it: models, datasets, APIs, libraries, AI tools.
5. **Kaggle accounts** (team decision, 4 Dec): the main account (default in `~/.kaggle`) for competition data and submissions; extra saved accounts for GPU compute ([TOOLS.md](TOOLS.md)).
6. **Keys only in `.env`.** Never committed, never in a notebook, never printed.
7. **No private sharing with other teams** (code, data, predictions, keys).
8. **Verbal permissions don't count.** If an organiser allows something unusual, get it in writing (chat message, email, forum post) and paste it into section 1 above.
9. **Stricter rule wins** when two documents disagree, until the organisers answer.

## 3. Judging self-score (fill at 12:30 and again at 15:00)

The prelim review judged: reproducibility, validation without leakage, compliance, generalisation analysis and clear documentation. Replace these rows with the day's criteria if they are announced.

| Criterion | What a judge needs to see | 12:30 (0–5) | 15:00 (0–5) | Fix |
|---|---|---|---|---|
| Result quality (metric / demo works) | A number on honest validation data; a demo that does not break | | | |
| Reproducibility | Fresh clone → same output with our README; no hidden files | | | |
| Validation without leakage | Validation set kept separate; no test-data choices | | | |
| Compliance | Every resource declared; rules followed; keys handled properly | | | |
| Generalisation / analysis | Errors by class, language, group, noise; failure cases shown honestly | | | |
| Clarity | README and slides a stranger understands in 2 minutes; no internal jargon | | | |
| Novelty / usefulness | Why our approach is smart for this problem, who benefits | | | |
| Presentation | Clear story, live demo, confident Q&A | | | |
