#!/usr/bin/env bash
# Funbox installer: copies the app to ~/.funbox/app, adds `fun` + `fun-pet`,
# starts Ricky on login, and adds the fun terminal to ~/.bashrc.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="$HOME/.funbox/app"

python3 -c "import gi; gi.require_foreign('cairo')" 2>/dev/null || {
  echo "Ricky needs one package first:  sudo apt install python3-gi-cairo"; exit 1; }

mkdir -p "$APP" "$HOME/.local/bin" "$HOME/.config/autostart"
cp -r "$SRC"/core.py "$SRC"/fun.py "$SRC"/pet.py "$SRC"/arcade.py "$SRC"/widgets.py "$SRC"/world.py "$SRC"/brain.py "$SRC"/providers.py "$SRC"/friends.py "$SRC"/sorter.py "$SRC"/ricky_mcp.py "$SRC"/claude_hook.py "$SRC"/connect_claude.py "$SRC"/gallery_sync.py "$SRC"/funbox.bash "$SRC"/startpage "$SRC"/ui "$SRC"/ricky "$SRC"/uninstall.sh "$APP/"

cat > "$HOME/.local/bin/fun" <<EOF
#!/usr/bin/env bash
exec python3 "$APP/fun.py" "\$@"
EOF
cat > "$HOME/.local/bin/fun-pet" <<EOF
#!/usr/bin/env bash
nohup python3 "$APP/pet.py" >/dev/null 2>&1 &
pkill -f "^(/usr/bin/)?python3 $APP/widgets.py" 2>/dev/null || true
sleep 0.3
nohup python3 "$APP/widgets.py" >"$HOME/.funbox/widgets.log" 2>&1 &
EOF
cat > "$HOME/.local/bin/fun-widgets" <<EOF
#!/usr/bin/env bash
nohup python3 "$APP/widgets.py" >"\$HOME/.funbox/widgets.log" 2>&1 &
EOF
cat > "$HOME/.config/autostart/funbox-widgets.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Funbox desktop widgets
Exec=env FUNBOX_LOGIN=1 python3 $APP/widgets.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=6
EOF
chmod +x "$HOME/.local/bin/fun" "$HOME/.local/bin/fun-pet" "$HOME/.local/bin/fun-widgets"

cat > "$HOME/.config/autostart/funbox-pet.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Ricky (Funbox pet)
Exec=python3 $APP/pet.py
X-GNOME-Autostart-enabled=true
X-GNOME-Autostart-Delay=5
EOF

EXT="$HOME/.local/share/gnome-shell/extensions/funbox-tracker@funbox.local"
mkdir -p "$EXT" && cp "$SRC"/extension/* "$EXT/"
if ! gsettings get org.gnome.shell enabled-extensions | grep -q funbox-tracker; then
  gnome-extensions enable funbox-tracker@funbox.local 2>/dev/null || \
  gsettings set org.gnome.shell enabled-extensions \
    "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, 'funbox-tracker@funbox.local']/; s/\[, /[/")"
fi

LINE='[ -f "$HOME/.funbox/app/funbox.bash" ] && source "$HOME/.funbox/app/funbox.bash"  # funbox'
if ! grep -q "# funbox" "$HOME/.bashrc"; then
  cp "$HOME/.bashrc" "$HOME/.bashrc.before-funbox"
  printf '\n%s\n' "$LINE" >> "$HOME/.bashrc"
fi

pkill -f "^(/usr/bin/)?python3 $APP/pet.py" 2>/dev/null || true
sleep 0.5
nohup python3 "$APP/pet.py" >/dev/null 2>&1 &
pkill -f "^(/usr/bin/)?python3 $APP/widgets.py" 2>/dev/null || true
sleep 0.3
nohup python3 "$APP/widgets.py" >"$HOME/.funbox/widgets.log" 2>&1 &

mkdir -p "$HOME/.funbox/desktop" && cp "$SRC"/desktop/*.py "$SRC"/desktop/*.sh "$HOME/.funbox/desktop/"
# Ricky pictures for the top bar, lock screen, VS Code, Chrome, login screen and boot animation
python3 "$HOME/.funbox/desktop/ricky_art.py" "$HOME/.funbox/art" \
  "$(ls "$HOME"/.funbox/desktop/scenes/village-*/day.png 2>/dev/null | head -1)" >/dev/null
# login screen + boot animation scripts (they need sudo, so you run them yourself)
mkdir -p "$HOME/.funbox/system" && cp "$SRC"/system/* "$HOME/.funbox/system/" && chmod +x "$HOME"/.funbox/system/*.sh
# Chrome: new tab page + Rickyland theme (load them from chrome://extensions → "Load unpacked")
mkdir -p "$HOME/.funbox/chrome" && cp -r "$SRC"/chrome/* "$HOME/.funbox/chrome/"
cp "$HOME"/.funbox/art/ricky-{16,48,128}.png "$HOME/.funbox/chrome/newtab/"
cp "$(ls "$HOME"/.funbox/desktop/scenes/village-*/night.png 2>/dev/null | head -1)" "$HOME/.funbox/chrome/theme/ntp.png" 2>/dev/null || true
# VS Code: Ricky Buddy + Rickyland Dark theme
if command -v code >/dev/null; then
  python3 "$SRC/vscode/build_vsix.py" "$HOME/.funbox/ricky-buddy.vsix" >/dev/null &&
    code --install-extension "$HOME/.funbox/ricky-buddy.vsix" --force >/dev/null 2>&1 || true
fi
"$HOME/.funbox/desktop/add-launchers.sh"
[ -f "$HOME/.funbox/sounds/pop.wav" ] || python3 "$HOME/.funbox/desktop/sounds.py" "$HOME/.funbox/sounds"
"$HOME/.funbox/desktop/apply-extras.sh"

echo "✨ Funbox installed! Ricky is on your desktop."
echo "   Open a new terminal to see the fun prompt, then try:  fun   •   fun arcade"
echo "   Start page: http://127.0.0.1:7777"
