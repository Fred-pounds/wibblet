#!/usr/bin/env bash
# Cartoon folder icons (Documents, Downloads, Music, ... plus smiley plain folders).
# Only folder icons change; app icons and dark mode stay. Undo: apply-folders.sh --remove
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
THEME="$HOME/.local/share/icons/Funbox"
SAVE="$HOME/.funbox/icon-theme.before"
KEY="org.gnome.desktop.interface icon-theme"

if [ "$1" = "--remove" ]; then
  before="$(cat "$SAVE" 2>/dev/null || echo "'Yaru-magenta-dark'")"
  gsettings set $KEY "$before"
  rm -rf "$THEME"
  echo "Folder icons back to $before."; exit 0
fi
# remember the look before Funbox (only the first time) so uninstall can put it back
python3 "$HOME/.funbox/app/snapshot.py" save >/dev/null 2>&1 || true

current="$(gsettings get $KEY)"
base="$(echo "$current" | tr -d "'")"
if [ "$base" = "Funbox" ]; then
  base="$(cat "$SAVE" 2>/dev/null | tr -d "'")"; base="${base:-Yaru-magenta-dark}"
else
  mkdir -p "$HOME/.funbox" && echo "$current" > "$SAVE"
fi
rm -rf "$THEME"
python3 "$SRC/folders.py" "$THEME" "$base" >/dev/null
gtk-update-icon-cache -q -f -t "$THEME" 2>/dev/null || true
gsettings set $KEY "'Funbox'"
echo "📁 Cartoon folders on (built on $base)."
