# Declarations: every external resource we use

Add a row **the moment** something is used. Copy this table into the README / notebook we hand in. Delete rows we end up not using (or move them to "tried, not used").

| Resource | Type | Source / provider | Licence | What we use it for |
|---|---|---|---|---|
| Competition data | dataset | NSUCEC (organisers) | per competition rules | training / validation / prediction |
| Python 3.11, numpy, pandas, scikit-learn, scipy, matplotlib, streamlit | libraries | PyPI | BSD / Apache-2.0 | modelling, analysis, demo |
| Anthropic API: Claude Opus 5.5 (`claude-opus-5-5`) | hosted LLM API | Anthropic (paid) | provider terms | _fill in if used (e.g. classification at prediction time)_ |
| Puku CLI / Puku Editor | AI coding tools | puku.sh (provided by organisers) | provider terms | help writing code |
| Claude Code | AI coding assistant | Anthropic | provider terms | help writing code |
| Kaggle notebooks (GPU T4 ×2) | compute | Kaggle | Kaggle terms | training / inference |
| | | | | |

## Tried, not used in the final output

| Resource | Why dropped |
|---|---|
| | |

## Random seeds

| Component | Seed |
|---|---|
| Baselines (toolkit) | 42 |
| | |
