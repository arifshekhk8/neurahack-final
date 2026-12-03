#!/usr/bin/env bash
# One-time setup on each laptop: Python 3.11 virtual environment + core libraries.
# Usage: bash setup.sh            (add --torch to also install CPU PyTorch + transformers, ~1 GB)
set -euo pipefail
cd "$(dirname "$0")"
PY=$(command -v python3.11 || command -v python3.12 || command -v python3)
echo "Using $($PY --version)"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
if [ "${1:-}" = "--torch" ]; then .venv/bin/pip install -q torch transformers; fi
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example: fill in your keys"; }
.venv/bin/python -c "import pandas, sklearn, anthropic, streamlit; print('OK: pandas', pandas.__version__, '| sklearn', sklearn.__version__, '| anthropic', anthropic.__version__, '| streamlit', streamlit.__version__)"
