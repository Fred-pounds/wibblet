#!/usr/bin/env bash
# Wibblet installer. Pick how much fun you want:
#
#   ./install.sh            asks you (or reuses your last choice)
#   ./install.sh --pet      Just the pet: chat, to-dos, quests, `fun` command
#   ./install.sh --widgets  the pet + desktop widgets, the fun terminal prompt and app-grid games
#   ./install.sh --full     Everything: + Wibblet Land wallpaper, cartoon cursor and folder icons,
#                           bubbly dock, VS Code buddy, Chrome new tab
#
# Uninstall any time: ~/.wibblet/app/uninstall.sh  (puts your desktop back exactly as it was)
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="$HOME/.wibblet/app"
MODE_FILE="$HOME/.wibblet/install-mode"

OLD_MODE="$(cat "$MODE_FILE" 2>/dev/null || true)"
MODE=""
for a in "$@"; do
  case "$a" in
    --pet|--widgets|--full) MODE="${a#--}" ;;
    -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option: $a (try --help)"; exit 1 ;;
  esac
done

python3 -c "import gi; gi.require_foreign('cairo')" 2>/dev/null || {
  echo "Wibblet needs one package first:  sudo apt install python3-gi-cairo   (Fedora: python3-gobject, Arch: python-gobject)"
  exit 1; }

# Which desktop? The full makeover (wallpaper, theme, dock, cursor) is made for GNOME; everything else works anywhere.
case "${XDG_CURRENT_DESKTOP:-}" in *GNOME*|*gnome*|*Unity*|*ubuntu*) GNOME=1 ;; *) GNOME="" ;; esac
if [ "${XDG_SESSION_TYPE:-}" = wayland ] && ! command -v Xwayland >/dev/null && [ ! -x /usr/bin/Xwayland ]; then
  echo "⚠️  Your wibblet floats on your desktop through XWayland, which isn't installed."
  echo "   Ubuntu/Debian: sudo apt install xwayland   Fedora: sudo dnf install xorg-x11-server-Xwayland"
  echo "   Arch: sudo pacman -S xorg-xwayland   (then log out and in)"
fi

# ---------------------------------------------------------------- Funbox → Wibblet (the old name)
# Take the old install out cleanly (desktop, agent hooks, shortcuts), keep every bit of your data,
# then put the same things back under the new name below.
OLD="$HOME/.funbox"
REHOOK=""
REKEY=""
if [ -d "$OLD" ] && [ ! -e "$HOME/.wibblet" ]; then
  echo "🫧 Funbox is now called Wibblet: moving your pet, XP, diary and to-dos over…"
  OLD_MODE_FUNBOX="$(cat "$OLD/install-mode" 2>/dev/null || true)"
  for a in claude:.claude/settings.json codex:.codex/hooks.json gemini:.gemini/settings.json; do
    grep -q "\.funbox/app/agent_hook.py\|\.funbox/app/claude_hook.py" "$HOME/${a#*:}" 2>/dev/null && REHOOK="$REHOOK ${a%%:*}"
  done
  grep -q '"ricky"' "$HOME/.cursor/mcp.json" 2>/dev/null && REHOOK="$REHOOK cursor"
  gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings 2>/dev/null | grep -q funbox-talk && REKEY=1
  [ -x "$OLD/app/uninstall.sh" ] && bash "$OLD/app/uninstall.sh" --quiet >/dev/null 2>&1 || true
  pkill -f "$OLD/app/" 2>/dev/null || true
  mv "$OLD" "$HOME/.wibblet"
  [ -n "$OLD_MODE_FUNBOX" ] && echo "$OLD_MODE_FUNBOX" > "$MODE_FILE"
  for f in .bashrc.before-funbox; do [ -f "$HOME/$f" ] && mv "$HOME/$f" "$HOME/.bashrc.before-wibblet"; done
fi
OLD_MODE="$(cat "$MODE_FILE" 2>/dev/null || true)"

if [ -z "$MODE" ]; then
  if [ -t 0 ]; then
    def="${OLD_MODE:-widgets}"
    echo "🫧 How much Wibblet do you want?"
    echo "   1) Just the pet      the pet, chat, to-dos and quests. Your desktop stays as it is."
    echo "   2) Pet + widgets     adds desktop cards, the fun terminal prompt and games in the app grid"
    echo "   3) Full fun desktop  adds the Wibblet Land wallpaper, cartoon cursor and folders, bubbly dock,"
    echo "                        VS Code buddy and Chrome new tab (all undone by the uninstaller)"
    case "$def" in pet) d=1 ;; full) d=3 ;; *) d=2 ;; esac
    read -r -p "   Choose 1, 2 or 3 [$d]: " pick
    case "${pick:-$d}" in 1) MODE=pet ;; 3) MODE=full ;; *) MODE=widgets ;; esac
  else
    MODE="${OLD_MODE:-widgets}"
  fi
fi
rank() { case "$1" in pet) echo 1 ;; widgets) echo 2 ;; full) echo 3 ;; *) echo 0 ;; esac; }

# ---------------------------------------------------------------- Ricky (every choice)
mkdir -p "$APP" "$HOME/.local/bin" "$HOME/.config/autostart"
# Since 1.1 the code lives in the wibblet/ package. Older installs have it loose in $APP: put those copies
# in the Trash (or a dated folder without one) so a stale file can never be imported by mistake.
OLD_LAYOUT=""
for old in core characters plugins friends phone review study sorter world writing agents gallery_sync \
           voice voice_dsp brain providers doer; do
  [ -f "$APP/$old.py" ] && OLD_LAYOUT="$OLD_LAYOUT $APP/$old.py"
done
for old in ricky ui; do [ -d "$APP/$old" ] && OLD_LAYOUT="$OLD_LAYOUT $APP/$old"; done
if [ -n "$OLD_LAYOUT" ]; then
  # shellcheck disable=SC2086  # a list of paths without spaces, split on purpose
  gio trash $OLD_LAYOUT 2>/dev/null || { KEEP="$HOME/.wibblet/old-app-$(date +%Y%m%d-%H%M%S)"; mkdir -p "$KEEP" && mv $OLD_LAYOUT "$KEEP/"; }
fi
# the programs you run sit at the top; everything they import is in wibblet/
cp -r "$SRC"/*.py "$SRC"/wibblet "$SRC"/wibblet.bash "$SRC"/startpage \
  "$SRC"/uninstall.sh "$SRC"/VERSION "$APP/"
chmod +x "$APP"/*.sh "$APP"/*.py 2>/dev/null || true  # a wheel or zip may not keep the executable bits
chmod +x "$APP/uninstall.sh"
# desktop helpers (wallpaper sky, sounds, launchers): copied always, applied only by the choices that use them
mkdir -p "$HOME/.wibblet/desktop" && cp "$SRC"/desktop/*.py "$SRC"/desktop/*.sh "$HOME/.wibblet/desktop/"
chmod +x "$HOME"/.wibblet/desktop/*.sh 2>/dev/null || true
echo "$MODE" > "$MODE_FILE"
python3 -c "import sys; sys.path.insert(0, '$APP'); from wibblet import core; core.set_setting('install_mode', '$MODE'); core.api_token()"

cat > "$HOME/.local/bin/fun" <<EOF
#!/usr/bin/env bash
exec python3 "$APP/fun.py" "\$@"
EOF
cat > "$HOME/.local/bin/fun-pet" <<EOF
#!/usr/bin/env bash
nohup python3 "$APP/pet.py" >/dev/null 2>&1 &
if [ "\$(cat "$MODE_FILE" 2>/dev/null)" != "pet" ]; then
  pkill -f "^(/usr/bin/)?python3 $APP/widgets.py" 2>/dev/null || true
  sleep 0.3
  nohup python3 "$APP/widgets.py" >"$HOME/.wibblet/widgets.log" 2>&1 &
fi
EOF
chmod +x "$HOME/.local/bin/fun" "$HOME/.local/bin/fun-pet"
cat > "$HOME/.config/autostart/wibblet-pet.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Wibblet
Exec=python3 $APP/pet.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF

# GNOME Shell helper: tells Ricky which *kind* of app is in front (for quests). GNOME only.
if [ -n "$GNOME" ] && command -v gnome-extensions >/dev/null && gsettings get org.gnome.shell enabled-extensions >/dev/null 2>&1; then
  EXT="$HOME/.local/share/gnome-shell/extensions/wibblet-tracker@wibblet.local"
  mkdir -p "$EXT" && cp "$SRC"/extension/* "$EXT/"
  if ! gdbus call --session --dest org.gnome.Shell --object-path /org/wibblet/Tracker \
       --method org.wibblet.Tracker.Version >/dev/null 2>&1; then
    NEED_RELOGIN=1
  fi
  if ! gsettings get org.gnome.shell enabled-extensions | grep -q wibblet-tracker; then
    gnome-extensions enable wibblet-tracker@wibblet.local 2>/dev/null || \
    gsettings set org.gnome.shell enabled-extensions \
      "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, 'wibblet-tracker@wibblet.local']/; s/\[, /[/; s/@as \[, /[/")"
  fi
fi
[ -f "$HOME/.wibblet/sounds/pop.wav" ] || python3 "$HOME/.wibblet/desktop/sounds.py" "$HOME/.wibblet/sounds"

# Going down to a smaller choice? Undo the extras first.
if [ "$(rank "$OLD_MODE")" -gt "$(rank "$MODE")" ]; then
  parts="desktop"; [ "$MODE" = "pet" ] && parts="desktop,widgets"
  echo "Removing the extras you no longer want ($parts)..."
  "$APP/uninstall.sh" --parts "$parts" --quiet
fi

# ---------------------------------------------------------------- widgets, terminal, app grid
if [ "$(rank "$MODE")" -ge 2 ]; then
  cat > "$HOME/.local/bin/fun-widgets" <<EOF
#!/usr/bin/env bash
nohup python3 "$APP/widgets.py" >"\$HOME/.wibblet/widgets.log" 2>&1 &
EOF
  chmod +x "$HOME/.local/bin/fun-widgets"
  cat > "$HOME/.config/autostart/wibblet-widgets.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Wibblet desktop widgets
Exec=env WIBBLET_LOGIN=1 python3 $APP/widgets.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=6
EOF
  LINE='[ -f "$HOME/.wibblet/app/wibblet.bash" ] && source "$HOME/.wibblet/app/wibblet.bash"  # wibblet'
  if ! grep -q "# wibblet$" "$HOME/.bashrc" 2>/dev/null; then
    [ -f "$HOME/.bashrc" ] && cp "$HOME/.bashrc" "$HOME/.bashrc.before-wibblet"
    printf '\n%s\n' "$LINE" >> "$HOME/.bashrc"
  fi
  # Ricky pictures (app-grid icons, VS Code, Chrome, top bar)
  python3 "$HOME/.wibblet/desktop/ricky_art.py" "$HOME/.wibblet/art" \
    "$(ls "$HOME"/.wibblet/desktop/scenes/village-*/day.png 2>/dev/null | head -1)" >/dev/null || true
  "$HOME/.wibblet/desktop/add-launchers.sh"
fi

# ---------------------------------------------------------------- the full fun desktop
if [ "$MODE" = "full" ]; then
  if [ -n "$GNOME" ]; then
    python3 "$APP/snapshot.py" save >/dev/null   # remember your look first, so uninstall restores it
    [ -f "$HOME/.wibblet/desktop/bloopland.xml" ] || "$HOME/.wibblet/desktop/apply-desktop.sh"
    "$HOME/.wibblet/desktop/apply-extras.sh"
  else
    echo "ℹ️  The wallpaper, theme, dock and cursor makeover is made for GNOME, so it's skipped on"
    echo "   ${XDG_CURRENT_DESKTOP:-this desktop}. You still get your wibblet, the widgets, VS Code buddy and Chrome new tab."
  fi
  # login screen + boot animation (they need sudo, so you run them yourself)
  mkdir -p "$HOME/.wibblet/system" && cp "$SRC"/system/* "$HOME/.wibblet/system/" && chmod +x "$HOME"/.wibblet/system/*.sh
  # Chrome: new tab page + Wibblet Land theme (load them from chrome://extensions → "Load unpacked")
  mkdir -p "$HOME/.wibblet/chrome" && cp -r "$SRC"/chrome/* "$HOME/.wibblet/chrome/"
  cp "$HOME"/.wibblet/art/ricky-{16,48,128}.png "$HOME/.wibblet/chrome/newtab/" 2>/dev/null || true
  cp "$(ls "$HOME"/.wibblet/desktop/scenes/village-*/night.png 2>/dev/null | head -1)" \
     "$HOME/.wibblet/chrome/theme/ntp.png" 2>/dev/null || true
  if command -v code >/dev/null; then
    python3 "$SRC/vscode/build_vsix.py" "$HOME/.wibblet/wibblet-buddy.vsix" >/dev/null &&
      code --install-extension "$HOME/.wibblet/wibblet-buddy.vsix" --force >/dev/null 2>&1 || true
  fi
fi

# ---------------------------------------------------------------- (re)start
pkill -f "^(/usr/bin/)?python3 $APP/pet.py$" 2>/dev/null || true
pkill -f "^(/usr/bin/)?python3 $APP/widgets.py$" 2>/dev/null || true
sleep 0.5
nohup python3 "$APP/pet.py" >/dev/null 2>&1 &
if [ "$MODE" != "pet" ]; then
  sleep 0.3
  nohup python3 "$APP/widgets.py" >"$HOME/.wibblet/widgets.log" 2>&1 &
fi

# coming from Funbox: reconnect the agents and the talk shortcut you had
if [ -n "$REHOOK" ]; then
  python3 "$APP/connect_agents.py" $REHOOK >/dev/null 2>&1 && echo "🤖 Reconnected your agents:$REHOOK"
fi
[ -n "$REKEY" ] && (cd "$APP" && python3 -c "from wibblet import voice; voice.set_hotkey(True)") >/dev/null 2>&1

case "$MODE" in
  pet) echo "✨ Your wibblet is on your desktop (your desktop is otherwise unchanged)." ;;
  widgets) echo "✨ Your wibblet and the desktop widgets are ready." ;;
  full) echo "✨ The full fun desktop is ready!" ;;
esac
echo "   Try:  fun   •   fun brain   •   start page http://127.0.0.1:7777"
[ "$MODE" != "pet" ] && echo "   Open a new terminal to see the fun prompt."
[ -n "${NEED_RELOGIN:-}" ] && echo "🔑 Log out and back in once: GNOME switches on the Wibblet helper at login (until then the widgets can't be clicked)."
if [ -n "${WIBBLET_VIA_LAUNCHER:-}" ]; then
  echo "   Change your mind any time: wibblet setup --pet | --widgets | --full    Remove: wibblet uninstall"
else
  echo "   Change your mind any time: ./install.sh --pet | --widgets | --full    Remove: ~/.wibblet/app/uninstall.sh"
fi
