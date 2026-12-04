#!/usr/bin/env bash
# Status + download outputs of a fanned-out job (same arguments as fanout.sh). Re-run until all are COMPLETE.
# usage: bash kaggle/fetch.sh kaggle/<job-folder> <nshards> <acct1> [acct2 ...]
set -uo pipefail
dir=${1:?job folder}; n=${2:?nshards}; shift 2
accts=("$@"); [ ${#accts[@]} -gt 0 ] || accts=(default)
base=$(python3 -c "import json; print(json.load(open('$dir/kernel-metadata.json'))['id'].split('/',1)[1])")
for ((k=0; k<n; k++)); do
  acct=${accts[$((k % ${#accts[@]}))]}
  K="bash $(dirname "$0")/kaggle_as.sh $acct"
  user=$($K config view 2>/dev/null | sed -n 's/^- username: //p' | head -1)
  id="$user/$base-s$k"
  s=$($K kernels status "$id" 2>/dev/null | grep -o 'KernelWorkerStatus\.[A-Z_]*' | tail -1)
  echo "shard $k  $id  ${s:-unknown}"
  if [[ "$s" == *COMPLETE* ]]; then
    out="artifacts/kaggle_$base/s$k"; mkdir -p "$out"
    $K kernels output "$id" -p "$out" >/dev/null 2>&1 && echo "   -> $out"
  fi
done
