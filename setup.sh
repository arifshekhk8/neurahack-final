#!/usr/bin/env bash
# Local setup without Docker: Python 3.11 venv + all libraries. Usage: bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
PY=$(command -v python3.11 || command -v python3.12 || command -v python3)
echo "Using $($PY --version)"
[ -d .venv ] || "$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements-dev.txt
[ -f .env ] || { cp .env.example .env; echo "Created .env from .env.example (the LLM key is optional)"; }
.venv/bin/python -c "import fastapi, pandas, sklearn, streamlit, jsonschema; print('OK: fastapi', fastapi.__version__, '| pandas', pandas.__version__, '| sklearn', sklearn.__version__, '| streamlit', streamlit.__version__)"
