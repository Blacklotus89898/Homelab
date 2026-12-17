#!/usr/bin/env bash
# Menu of the rotation scripts: read the script on the right, press Enter to run it.
set -euo pipefail
cd "$(dirname "$0")"
view='cat {1}'
command -v bat >/dev/null && view='bat --color=always --style=numbers {1}'

pick=$(for f in *.sh; do
  case $f in rotate.sh | lib.sh) continue ;; esac
  printf '%s\t%s\n' "$f" "$(sed -n '2s/^# //p' "$f")"
done | fzf --delimiter='\t' --layout=reverse --header='Enter or double-click: run. Esc: quit.' \
  --preview="$view" --preview-window='right,65%,wrap') || exit 0
script=${pick%%$'\t'*}

read -rp "Run $script? [y/N] " yes
[ "$yes" = y ] || { echo "Nothing was run."; exit 0; }
bash "$script"
