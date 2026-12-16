#!/usr/bin/env bash
# Cartoon folder icons (Documents, Downloads, Music, ... plus smiley plain folders).
# Only folder icons change; app icons and dark mode stay. Undo: apply-folders.sh --remove
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
THEME="$HOME/.local/share/icons/Wibblet"
SAVE="$HOME/.wibblet/icon-theme.before"
KEY="org.gnome.desktop.interface icon-theme"

if [ "$1" = "--remove" ]; then
  before="$(cat "$SAVE" 2>/dev/null || echo "'Yaru-magenta-dark'")"
  gsettings set $KEY "$before"
  rm -rf "$THEME"
  echo "Folder icons back to $before."; exit 0
fi
# remember the look before Wibblet (only the first time) so uninstall can put it back
python3 "$HOME/.wibblet/app/bin/snapshot.py" save >/dev/null 2>&1 || true

current="$(gsettings get $KEY)"
base="$(echo "$current" | tr -d "'")"
if [ "$base" = "Wibblet" ]; then
  base="$(cat "$SAVE" 2>/dev/null | tr -d "'")"; base="${base:-Yaru-magenta-dark}"
else
  mkdir -p "$HOME/.wibblet" && echo "$current" > "$SAVE"
fi
rm -rf "$THEME"
python3 "$SRC/folders.py" "$THEME" "$base" >/dev/null
gtk-update-icon-cache -q -f -t "$THEME" 2>/dev/null || true
gsettings set $KEY "'Wibblet'"
echo "📁 Cartoon folders on (built on $base)."
