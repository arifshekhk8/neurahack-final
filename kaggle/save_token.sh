#!/usr/bin/env bash
# Save a Kaggle API token from the clipboard under its account name. The token is never printed.
# usage: copy the token on kaggle.com (Settings -> API -> Create New Token), then: bash kaggle/save_token.sh
# Saved to ~/.kaggle-accounts/<username>/access_token (outside the repo). Clears the clipboard afterwards.
set -euo pipefail
t=$(pbpaste | tr -d '[:space:]')
[ -n "$t" ] || { echo "clipboard is empty: copy the token first"; exit 1; }
if printf '%s' "$t" | grep -q '[^A-Za-z0-9_.-]' || [ ${#t} -lt 20 ]; then echo "clipboard does not look like a Kaggle token"; exit 1; fi
tmp=$(mktemp -d)
u=$(KAGGLE_CONFIG_DIR="$tmp" KAGGLE_API_TOKEN="$t" kaggle config view 2>/dev/null | sed -n 's/^- username: //p' | head -1)
rm -rf "$tmp"
if [ -z "$u" ] || [ "$u" = "None" ]; then unset t; echo "Kaggle did not accept this token"; exit 1; fi
d="$HOME/.kaggle-accounts/$u"
mkdir -p "$d"; chmod 700 "$HOME/.kaggle-accounts" "$d"
printf '%s' "$t" > "$d/access_token"; chmod 600 "$d/access_token"
unset t; pbcopy < /dev/null
echo "saved token for: $u"
echo "use it with:     bash kaggle/kaggle_as.sh $u <kaggle command>"
