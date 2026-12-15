#!/usr/bin/env bash
# Funbox installer. Pick how much fun you want:
#
#   ./install.sh            asks you (or reuses your last choice)
#   ./install.sh --pet      Just Ricky: the pet, chat, to-dos, quests, `fun` command
#   ./install.sh --widgets  Ricky + desktop widgets, the fun terminal prompt and app-grid games
#   ./install.sh --full     Everything: + Ricky Land wallpaper, cartoon cursor and folder icons,
#                           bubbly dock, VS Code buddy, Chrome new tab
#
# Uninstall any time: ~/.funbox/app/uninstall.sh  (puts your desktop back exactly as it was)
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="$HOME/.funbox/app"
MODE_FILE="$HOME/.funbox/install-mode"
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
  echo "Ricky needs one package first:  sudo apt install python3-gi-cairo   (Fedora: python3-gobject, Arch: python-gobject)"
  exit 1; }

# Which desktop? The full makeover (wallpaper, theme, dock, cursor) is made for GNOME; everything else works anywhere.
case "${XDG_CURRENT_DESKTOP:-}" in *GNOME*|*gnome*|*Unity*|*ubuntu*) GNOME=1 ;; *) GNOME="" ;; esac
if [ "${XDG_SESSION_TYPE:-}" = wayland ] && ! command -v Xwayland >/dev/null && [ ! -x /usr/bin/Xwayland ]; then
  echo "⚠️  Ricky floats on your desktop through XWayland, which isn't installed."
  echo "   Ubuntu/Debian: sudo apt install xwayland   Fedora: sudo dnf install xorg-x11-server-Xwayland"
  echo "   Arch: sudo pacman -S xorg-xwayland   (then log out and in)"
fi

if [ -z "$MODE" ]; then
  if [ -t 0 ]; then
    def="${OLD_MODE:-widgets}"
    echo "🫧 How much Funbox do you want?"
    echo "   1) Just Ricky        the pet, chat, to-dos and quests. Your desktop stays as it is."
    echo "   2) Ricky + widgets   adds desktop cards, the fun terminal prompt and games in the app grid"
    echo "   3) Full fun desktop  adds the Ricky Land wallpaper, cartoon cursor and folders, bubbly dock,"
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
cp -r "$SRC"/core.py "$SRC"/fun.py "$SRC"/pet.py "$SRC"/arcade.py "$SRC"/widgets.py "$SRC"/world.py "$SRC"/brain.py \
  "$SRC"/providers.py "$SRC"/characters.py "$SRC"/voice.py "$SRC"/voice_dsp.py "$SRC"/wake_listener.py "$SRC"/plugins.py "$SRC"/friends.py "$SRC"/sorter.py "$SRC"/ricky_mcp.py "$SRC"/claude_hook.py "$SRC"/agent_hook.py "$SRC"/agents.py "$SRC"/connect_agents.py "$SRC"/doer.py "$SRC"/study.py "$SRC"/review.py "$SRC"/phone.py \
  "$SRC"/connect_claude.py "$SRC"/gallery_sync.py "$SRC"/snapshot.py "$SRC"/funbox.bash "$SRC"/startpage \
  "$SRC"/ui "$SRC"/ricky "$SRC"/uninstall.sh "$SRC"/VERSION "$SRC"/launcher.py "$APP/"
chmod +x "$APP"/*.sh "$APP"/*.py 2>/dev/null || true  # a wheel or zip may not keep the executable bits
chmod +x "$APP/uninstall.sh"
# desktop helpers (wallpaper sky, sounds, launchers): copied always, applied only by the choices that use them
mkdir -p "$HOME/.funbox/desktop" && cp "$SRC"/desktop/*.py "$SRC"/desktop/*.sh "$HOME/.funbox/desktop/"
chmod +x "$HOME"/.funbox/desktop/*.sh 2>/dev/null || true
echo "$MODE" > "$MODE_FILE"
python3 -c "import sys; sys.path.insert(0, '$APP'); import core; core.set_setting('install_mode', '$MODE'); core.api_token()"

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
  nohup python3 "$APP/widgets.py" >"$HOME/.funbox/widgets.log" 2>&1 &
fi
EOF
chmod +x "$HOME/.local/bin/fun" "$HOME/.local/bin/fun-pet"
cat > "$HOME/.config/autostart/funbox-pet.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Ricky (Funbox pet)
Exec=python3 $APP/pet.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF

# GNOME Shell helper: tells Ricky which *kind* of app is in front (for quests). GNOME only.
if [ -n "$GNOME" ] && command -v gnome-extensions >/dev/null && gsettings get org.gnome.shell enabled-extensions >/dev/null 2>&1; then
  EXT="$HOME/.local/share/gnome-shell/extensions/funbox-tracker@funbox.local"
  mkdir -p "$EXT" && cp "$SRC"/extension/* "$EXT/"
  if ! gsettings get org.gnome.shell enabled-extensions | grep -q funbox-tracker; then
    gnome-extensions enable funbox-tracker@funbox.local 2>/dev/null || \
    gsettings set org.gnome.shell enabled-extensions \
      "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, 'funbox-tracker@funbox.local']/; s/\[, /[/; s/@as \[, /[/")"
  fi
fi
[ -f "$HOME/.funbox/sounds/pop.wav" ] || python3 "$HOME/.funbox/desktop/sounds.py" "$HOME/.funbox/sounds"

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
nohup python3 "$APP/widgets.py" >"\$HOME/.funbox/widgets.log" 2>&1 &
EOF
  chmod +x "$HOME/.local/bin/fun-widgets"
  cat > "$HOME/.config/autostart/funbox-widgets.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Funbox desktop widgets
Exec=env FUNBOX_LOGIN=1 python3 $APP/widgets.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=6
EOF
  LINE='[ -f "$HOME/.funbox/app/funbox.bash" ] && source "$HOME/.funbox/app/funbox.bash"  # funbox'
  if ! grep -q "# funbox$" "$HOME/.bashrc" 2>/dev/null; then
    [ -f "$HOME/.bashrc" ] && cp "$HOME/.bashrc" "$HOME/.bashrc.before-funbox"
    printf '\n%s\n' "$LINE" >> "$HOME/.bashrc"
  fi
  # Ricky pictures (app-grid icons, VS Code, Chrome, top bar)
  python3 "$HOME/.funbox/desktop/ricky_art.py" "$HOME/.funbox/art" \
    "$(ls "$HOME"/.funbox/desktop/scenes/village-*/day.png 2>/dev/null | head -1)" >/dev/null || true
  "$HOME/.funbox/desktop/add-launchers.sh"
fi

# ---------------------------------------------------------------- the full fun desktop
if [ "$MODE" = "full" ]; then
  if [ -n "$GNOME" ]; then
    python3 "$APP/snapshot.py" save >/dev/null   # remember your look first, so uninstall restores it
    [ -f "$HOME/.funbox/desktop/bloopland.xml" ] || "$HOME/.funbox/desktop/apply-desktop.sh"
    "$HOME/.funbox/desktop/apply-extras.sh"
  else
    echo "ℹ️  The wallpaper, theme, dock and cursor makeover is made for GNOME, so it's skipped on"
    echo "   ${XDG_CURRENT_DESKTOP:-this desktop}. You still get Ricky, the widgets, VS Code buddy and Chrome new tab."
  fi
  # login screen + boot animation (they need sudo, so you run them yourself)
  mkdir -p "$HOME/.funbox/system" && cp "$SRC"/system/* "$HOME/.funbox/system/" && chmod +x "$HOME"/.funbox/system/*.sh
  # Chrome: new tab page + Rickyland theme (load them from chrome://extensions → "Load unpacked")
  mkdir -p "$HOME/.funbox/chrome" && cp -r "$SRC"/chrome/* "$HOME/.funbox/chrome/"
  cp "$HOME"/.funbox/art/ricky-{16,48,128}.png "$HOME/.funbox/chrome/newtab/" 2>/dev/null || true
  cp "$(ls "$HOME"/.funbox/desktop/scenes/village-*/night.png 2>/dev/null | head -1)" \
     "$HOME/.funbox/chrome/theme/ntp.png" 2>/dev/null || true
  if command -v code >/dev/null; then
    python3 "$SRC/vscode/build_vsix.py" "$HOME/.funbox/ricky-buddy.vsix" >/dev/null &&
      code --install-extension "$HOME/.funbox/ricky-buddy.vsix" --force >/dev/null 2>&1 || true
  fi
fi

# ---------------------------------------------------------------- (re)start
pkill -f "^(/usr/bin/)?python3 $APP/pet.py$" 2>/dev/null || true
pkill -f "^(/usr/bin/)?python3 $APP/widgets.py$" 2>/dev/null || true
sleep 0.5
nohup python3 "$APP/pet.py" >/dev/null 2>&1 &
if [ "$MODE" != "pet" ]; then
  sleep 0.3
  nohup python3 "$APP/widgets.py" >"$HOME/.funbox/widgets.log" 2>&1 &
fi

case "$MODE" in
  pet) echo "✨ Ricky is on your desktop (just Ricky: your desktop is unchanged)." ;;
  widgets) echo "✨ Ricky and the desktop widgets are ready." ;;
  full) echo "✨ The full fun desktop is ready!" ;;
esac
echo "   Try:  fun   •   fun brain   •   start page http://127.0.0.1:7777"
[ "$MODE" != "pet" ] && echo "   Open a new terminal to see the fun prompt."
if [ -n "${FUNBOX_VIA_LAUNCHER:-}" ]; then
  echo "   Change your mind any time: funbox setup --pet | --widgets | --full    Remove: funbox uninstall"
else
  echo "   Change your mind any time: ./install.sh --pet | --widgets | --full    Remove: ~/.funbox/app/uninstall.sh"
fi
