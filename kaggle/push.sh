#!/usr/bin/env bash
# Push a Kaggle GPU job folder (run.py + kernel-metadata.json) as a given account, optionally wait and download outputs.
# usage: bash kaggle/push.sh kaggle/<job-folder> [account|default] [--wait]
# "OWNER/" in kernel-metadata.json (id and dataset_sources) is replaced by the account's username,
# so the same job folder runs on any saved account. Code dataset: push it first with kaggle/upload_code.sh <account>.
# Sharding: SHARD=k NSHARDS=n bash kaggle/push.sh ... replaces __SHARD__ / __NSHARDS__ in run.py and adds -s<k> to the
# kernel id (kaggle/fanout.sh does this for you across several accounts).
set -euo pipefail
dir=${1:?job folder}; acct=${2:-default}; wait=${3:-}
[ "$acct" = "--wait" ] && { acct=default; wait=--wait; }
K="bash $(dirname "$0")/kaggle_as.sh $acct"
user=$($K config view 2>/dev/null | sed -n 's/^- username: //p' | head -1)
[ -n "$user" ] || { echo "cannot resolve account $acct"; exit 1; }
stage=$(mktemp -d); cp -r "$dir"/. "$stage"/
sed -i '' "s#OWNER/#$user/#g" "$stage/kernel-metadata.json"
if [ -n "${SHARD:-}" ]; then
  sed -i '' "s#__SHARD__#$SHARD#g; s#__NSHARDS__#${NSHARDS:?NSHARDS needed with SHARD}#g" "$stage/run.py"
  python3 - "$stage/kernel-metadata.json" "$SHARD" <<'PY'
import json, sys
p, k = sys.argv[1], sys.argv[2]; m = json.load(open(p))
m["id"] += f"-s{k}"; m["title"] += f"-s{k}"; json.dump(m, open(p, "w"), indent=2)
PY
fi
id=$(python3 -c "import json; print(json.load(open('$stage/kernel-metadata.json'))['id'])")
$K kernels push -p "$stage" 2>&1 | grep -v -i outdated
rm -rf "$stage"
echo "pushed $id as $user -> https://www.kaggle.com/code/$id"
if [ "$wait" = "--wait" ]; then
  while true; do
    s=$($K kernels status "$id" 2>/dev/null | grep -o 'KernelWorkerStatus\.[A-Z_]*' | tail -1 || true)
    echo "$(date +%H:%M:%S) $s"
    case "$s" in *COMPLETE*) break;; *ERROR*|*CANCEL*) echo "FAILED: bash kaggle/kaggle_as.sh $acct kernels logs $id"; exit 1;; esac
    sleep 60
  done
  out="artifacts/kaggle_$(basename "$id")"; mkdir -p "$out"
  $K kernels output "$id" -p "$out" 2>&1 | grep -v -i outdated | tail -2; echo "outputs in $out"
fi
