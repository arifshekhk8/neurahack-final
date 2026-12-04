#!/usr/bin/env bash
# Run one job as N shards spread over several Kaggle accounts (2 GPU sessions per account at a time).
# usage: bash kaggle/fanout.sh kaggle/<job-folder> <nshards> <acct1> [acct2 ...]
#   run.py must read its shard from the placeholders __SHARD__ and __NSHARDS__.
#   Shard k goes to account k mod (number of accounts). Then fetch with:  bash kaggle/fetch.sh <job-folder> <nshards> <accts...>
set -euo pipefail
dir=${1:?job folder}; n=${2:?nshards}; shift 2
accts=("$@"); [ ${#accts[@]} -gt 0 ] || accts=(default)
for ((k=0; k<n; k++)); do
  acct=${accts[$((k % ${#accts[@]}))]}
  echo "== shard $k/$n -> $acct"
  SHARD=$k NSHARDS=$n bash "$(dirname "$0")/push.sh" "$dir" "$acct"
done
