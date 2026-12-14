#!/usr/bin/env bash
# Funbox extras: cartoon cursor theme + Super+Alt+D doodle hotkey.
#   apply-extras.sh           set them up
#   apply-extras.sh --remove  put the old cursor back and drop the hotkey
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
THEME="$HOME/.local/share/icons/Funbox-cursors"
SAVE="$HOME/.funbox/cursor-theme.before"
KB=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/funbox-doodle/
SCHEMA=org.gnome.settings-daemon.plugins.media-keys
KSCHEMA=org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:$KB

if [ "$1" = "--remove" ]; then
  [ -f "$SAVE" ] && gsettings set org.gnome.desktop.interface cursor-theme "$(cat "$SAVE")" && rm -f "$SAVE"
  list="$(gsettings get $SCHEMA custom-keybindings)"
  new="$(echo "$list" | sed "s#'$KB'##; s#, ,#,#; s#\[, #[#; s#, \]#]#")"
  [ "$new" = "[]" ] && new="@as []"
  gsettings set $SCHEMA custom-keybindings "$new"
  echo "Cursor and doodle hotkey removed."
  exit 0
fi

# remember the look before Funbox (only the first time) so uninstall can put it back
python3 "$HOME/.funbox/app/snapshot.py" save >/dev/null 2>&1 || true
if command -v xcursorgen >/dev/null; then
  python3 "$HERE/cursor.py" "$THEME" >/dev/null
  cur="$(gsettings get org.gnome.desktop.interface cursor-theme | tr -d "'")"
  [ "$cur" != "Funbox-cursors" ] && [ ! -f "$SAVE" ] && echo "$cur" > "$SAVE"
  gsettings set org.gnome.desktop.interface cursor-theme Funbox-cursors
else
  echo "xcursorgen missing: skipping the cartoon cursor (sudo apt install x11-apps)"
fi

list="$(gsettings get $SCHEMA custom-keybindings)"
if ! echo "$list" | grep -q funbox-doodle; then
  case "$list" in
    "@as []"|"[]") new="['$KB']" ;;
    *) new="${list%]}, '$KB']" ;;
  esac
  gsettings set $SCHEMA custom-keybindings "$new"
fi
gsettings set "$KSCHEMA" name "Funbox doodle mode"
gsettings set "$KSCHEMA" command "$HOME/.local/bin/fun doodle"
gsettings set "$KSCHEMA" binding "<Super><Alt>d"
