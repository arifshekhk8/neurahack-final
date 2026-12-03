#!/usr/bin/env bash
# Push a Kaggle job folder (with run.py + kernel-metadata.json), wait for it, download its outputs.
# usage: bash kaggle/push.sh kaggle/<job-folder> [--wait]
# Uses ONLY the account logged in to the Kaggle CLI (one account per person: rulebook).
set -euo pipefail
dir=${1:?folder}; id=$(python3 -c "import json,sys; print(json.load(open('$dir/kernel-metadata.json'))['id'])")
kaggle kernels push -p "$dir"
echo "pushed $id  ->  https://www.kaggle.com/code/$id"
if [ "${2:-}" = "--wait" ]; then
  while true; do
    s=$(kaggle kernels status "$id" 2>/dev/null | grep -o 'KernelWorkerStatus\.[A-Z_]*\|complete\|error\|running\|queued' | tail -1 || true)
    echo "$(date +%H:%M:%S) $s"
    case "$s" in *COMPLETE*|complete) break;; *ERROR*|error|*CANCEL*) echo "FAILED: see kaggle kernels logs $id"; exit 1;; esac
    sleep 60
  done
  out="artifacts/kaggle_$(basename "$id")"; mkdir -p "$out"
  kaggle kernels output "$id" -p "$out" && echo "outputs in $out"
fi
