#!/usr/bin/env bash
# Upload this repo's code (toolkit/, scripts/, prompts/) as a PRIVATE Kaggle dataset so GPU jobs can use it.
# usage: bash kaggle/upload_code.sh "message"     (first run creates arifshekh/neurahack-final-code)
set -euo pipefail
cd "$(dirname "$0")/.."
stage=$(mktemp -d)
cp -r toolkit scripts prompts requirements.txt "$stage"/
find "$stage" -name __pycache__ -prune -exec rm -rf {} +
cat > "$stage/dataset-metadata.json" <<EOF
{"title": "neurahack-final-code", "id": "arifshekh/neurahack-final-code", "licenses": [{"name": "other"}]}
EOF
if kaggle datasets status arifshekh/neurahack-final-code >/dev/null 2>&1; then
  kaggle datasets version -p "$stage" -m "${1:-update}" -r zip -q
else
  kaggle datasets create -p "$stage" -r zip -q     # private by default
fi
rm -rf "$stage"
echo "code dataset updated: arifshekh/neurahack-final-code"
