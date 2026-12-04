#!/usr/bin/env bash
# Upload this repo's code (toolkit/, scripts/, prompts/) as a PRIVATE Kaggle dataset <user>/neurahack-final-code.
# usage: bash kaggle/upload_code.sh [account|default] ["message"]      (run once per account that runs GPU jobs)
set -euo pipefail
cd "$(dirname "$0")/.."
acct=${1:-default}; msg=${2:-update}
K="bash kaggle/kaggle_as.sh $acct"
user=$($K config view 2>/dev/null | sed -n 's/^- username: //p' | head -1)
[ -n "$user" ] || { echo "cannot resolve account $acct"; exit 1; }
stage=$(mktemp -d)
cp -r toolkit scripts prompts requirements.txt "$stage"/
find "$stage" -name __pycache__ -prune -exec rm -rf {} +
printf '{"title": "neurahack-final-code", "id": "%s/neurahack-final-code", "licenses": [{"name": "other"}]}\n' "$user" > "$stage/dataset-metadata.json"
if $K datasets status "$user/neurahack-final-code" >/dev/null 2>&1; then
  $K datasets version -p "$stage" -m "$msg" -r zip -q
else
  $K datasets create -p "$stage" -r zip -q      # private by default
fi
rm -rf "$stage"
echo "code dataset updated: $user/neurahack-final-code"
