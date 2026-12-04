#!/usr/bin/env bash
# Run the Kaggle CLI as a saved account (token never printed).
# usage: bash kaggle/kaggle_as.sh <username|default> <kaggle args...>
#   default  = the account in ~/.kaggle (the main one)
#   others   = saved with kaggle/save_token.sh in ~/.kaggle-accounts/<username>/
#   bash kaggle/kaggle_as.sh --list    shows saved accounts
set -euo pipefail
u=${1:?username, default, or --list}; shift || true
if [ "$u" = "--list" ]; then
  echo "default: $(kaggle config view 2>/dev/null | sed -n 's/^- username: //p' | head -1)"
  { ls "$HOME/.kaggle-accounts" 2>/dev/null || true; } | sed 's/^/saved:   /'
  exit 0
fi
if [ "$u" = "default" ]; then exec kaggle "$@"; fi
d="$HOME/.kaggle-accounts/$u"
[ -f "$d/access_token" ] || { echo "no saved token for $u: run bash kaggle/save_token.sh"; exit 2; }
KAGGLE_CONFIG_DIR="$d" KAGGLE_API_TOKEN="$(tr -d '[:space:]' < "$d/access_token")" exec kaggle "$@"
