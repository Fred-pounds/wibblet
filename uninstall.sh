#!/usr/bin/env bash
# Removes Wibblet and puts your desktop back exactly as it was before.
#
#   uninstall.sh                     remove everything, keep your data (XP, diary, to-dos) in ~/.wibblet
#   uninstall.sh --purge             also move ~/.wibblet (data and saved keys) to the Trash
#   uninstall.sh --parts desktop     only undo the fun desktop (wallpaper, theme, dock, cursor, VS Code)
#   uninstall.sh --parts widgets     only remove the widgets, terminal prompt and app-grid games
#
# Nothing is deleted for good: your data stays, or goes to the Trash with --purge.
APP="$HOME/.wibblet/app"
D="$HOME/.wibblet/desktop"
PARTS="desktop,widgets,pet"
PURGE=""
QUIET=""
while [ $# -gt 0 ]; do
  case "$1" in
    --parts) PARTS="$2"; shift ;;
    --purge) PURGE=1 ;;
    --quiet) QUIET=1 ;;
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  esac
  shift
done
has() { case ",$PARTS," in *",$1,"*) return 0 ;; *) return 1 ;; esac; }
say() { [ -n "$QUIET" ] || echo "$@"; }

if has desktop; then
  [ -x "$D/apply-extras.sh" ] && "$D/apply-extras.sh" --remove >/dev/null 2>&1     # cursor + doodle hotkey
  [ -x "$D/apply-folders.sh" ] && "$D/apply-folders.sh" --remove >/dev/null 2>&1   # folder icons
  rm -rf "$HOME/.local/share/icons/Wibblet-cursors" "$HOME/.local/share/icons/Wibblet"
  # wallpaper, theme, dark/light, dock, cursor: exactly as recorded before Wibblet changed them
  [ -f "$APP/snapshot.py" ] && python3 "$APP/snapshot.py" restore >/dev/null 2>&1
  command -v code >/dev/null && code --uninstall-extension wibblet.buddy >/dev/null 2>&1
  say "🎨 Desktop look restored (wallpaper, theme, dock, cursor, folder icons)."
  if [ -d "$HOME/.wibblet/chrome" ]; then
    say "   If you loaded the Wibblet Chrome new tab or theme, remove them at chrome://extensions"
  fi
  if update-alternatives --query gdm-theme.gresource 2>/dev/null | grep -q wibblet; then
    say "   The Wibblet login screen is still on. Undo it with: sudo $HOME/.wibblet/system/login-screen.sh --undo"
  fi
  if update-alternatives --query default.plymouth 2>/dev/null | grep -q wibblet; then
    say "   The Wibblet boot animation is still on. Undo it with: sudo $HOME/.wibblet/system/boot-animation.sh --undo"
  fi
fi

if has widgets; then
  pkill -f "^(/usr/bin/)?python3 $APP/widgets.py$" 2>/dev/null
  rm -f "$HOME/.config/autostart/wibblet-widgets.desktop" "$HOME/.local/bin/fun-widgets"
  [ -f "$HOME/.bashrc" ] && sed -i '/# wibblet$/d' "$HOME/.bashrc"
  [ -x "$D/add-launchers.sh" ] && "$D/add-launchers.sh" --remove >/dev/null 2>&1
  say "🧩 Widgets, terminal prompt and app-grid games removed."
fi

if has pet; then
  [ -f "$APP/connect_agents.py" ] && python3 "$APP/connect_agents.py" --undo >/dev/null 2>&1  # agent hooks + MCP
  [ -f "$APP/connect_agents.py" ] || { [ -f "$APP/connect_claude.py" ] && python3 "$APP/connect_claude.py" --undo >/dev/null 2>&1; }
  pkill -f "^(/usr/bin/)?python3 $APP/pet.py$" 2>/dev/null
  pkill -f "$APP/wake_listener.py" 2>/dev/null                                    # the wake-word listener
  [ -f "$APP/wibblet/voice.py" ] && (cd "$APP" && python3 -c "from wibblet import voice; voice.set_hotkey(False)") >/dev/null 2>&1
  rm -f "$HOME/.local/bin/fun" "$HOME/.local/bin/fun-pet" "$HOME/.config/autostart/wibblet-pet.desktop"
  gnome-extensions disable wibblet-tracker@wibblet.local 2>/dev/null
  rm -rf "$HOME/.local/share/gnome-shell/extensions/wibblet-tracker@wibblet.local"
  rm -rf "$APP" "$D" "$HOME/.wibblet/system" "$HOME/.wibblet/chrome" "$HOME/.wibblet/install-mode"
  if [ -n "$PURGE" ]; then
    gio trash "$HOME/.wibblet" 2>/dev/null && say "🗑️ Your Wibblet data is in the Trash (restore it from there if you change your mind)."
  else
    say "💾 Your XP, diary and to-dos are kept in ~/.wibblet in case you come back (remove with --purge)."
  fi
  say "Wibblet removed. Bye bye 👋"
fi
exit 0
