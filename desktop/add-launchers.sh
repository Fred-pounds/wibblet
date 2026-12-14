#!/usr/bin/env bash
# Puts Funbox activities in the app grid (the desktop Arcade widget opens them too).
# Remove with: ~/.funbox/desktop/add-launchers.sh --remove
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
ICONS="$HOME/.funbox/icons"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
APPS="$HOME/.local/share/applications"

#        id       name             icon     command                                   comment
ITEMS=(
  "funzone|Fun Zone|funzone|fun-play index|All Funbox games and toys"
  "bubble|Bubble Pop|bubble|fun-play bubble|Pop bubbles, chain combos"
  "hop|Ricky Hop|hop|fun-play hop|Run and jump with Ricky"
  "memory|Memory Match|memory|fun-play memory|Find the emoji pairs"
  "blaster|Word Blaster|blaster|fun-play blaster|Type words to zap aliens"
  "doodle|Doodle Pad|doodle|fun-play doodle|Rainbow drawing toy"
  "wheel|Break Wheel|wheel|fun-play wheel|Spin for a healthy break"
  "fortune|Fortune Cookie|fortune|fun-play fortune|Crack a cookie"
  "stars|Star Catcher|stars|python3 $HOME/.funbox/app/arcade.py|Terminal arcade game"
  "quests|Quest Board|quests|fun-play start|Your level, quests and start page"
  "album|Sticker Album|album|fun-play album|Your stickers, weekly boss and wallpaper scenes"
  "diary|Ricky's Diary|diary|fun-play diary|Ricky writes about your day every night"
  "trophies|Trophy Room|trophies|fun-play trophies|Every trophy you've won"
  "fishing|Harbour Fishing|fishing|fun-play fishing|Story game: catch fish at Sunny Harbour"
  "sled|Peak Sled Dash|sled|fun-play sled|Story game: race down Frosty Peaks"
)

if [ "$1" = "--remove" ]; then
  for it in "${ITEMS[@]}"; do id=${it%%|*}; rm -f "$DESK/funbox-$id.desktop" "$APPS/funbox-$id.desktop"; done
  rm -f "$HOME/.local/bin/fun-play"
  echo "Removed Funbox launchers."; exit 0
fi

mkdir -p "$ICONS" "$APPS" "$DESK" "$HOME/.local/bin"
python3 "$SRC/icons.py" "$ICONS"

cat > "$HOME/.local/bin/fun-play" <<'EOF'
#!/usr/bin/env bash
# Opens a Funbox activity in its own app window.
page="${1:-index}"
url="http://127.0.0.1:7777/play/${page}.html"
[ "$page" = "start" ] && url="http://127.0.0.1:7777/"
up() { python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7777/api/state', timeout=1)" 2>/dev/null; }
if ! up; then  # the web server lives inside Ricky: wake Ricky up
  nohup python3 "$HOME/.funbox/app/pet.py" >/dev/null 2>&1 &
  for _ in $(seq 20); do sleep 0.25; up && break; done
fi
if command -v google-chrome >/dev/null; then
  exec google-chrome --app="$url" --window-size=1120,780 >/dev/null 2>&1
fi
exec xdg-open "$url"
EOF
chmod +x "$HOME/.local/bin/fun-play"

for it in "${ITEMS[@]}"; do
  IFS='|' read -r id name icon cmd comment <<<"$it"
  [[ "$cmd" == fun-play* ]] && cmd="$HOME/.local/bin/$cmd"
  f="$APPS/funbox-$id.desktop"
  cat > "$f" <<EOF
[Desktop Entry]
Type=Application
Name=$name
Comment=$comment
Exec=$cmd
Icon=$ICONS/$icon.png
Terminal=$([ "$id" = stars ] && echo true || echo false)
Categories=Game;
StartupNotify=true
EOF
  chmod +x "$f"
  rm -f "$DESK/funbox-$id.desktop"  # games live in the Arcade widget now, not as desktop icons
done
update-desktop-database "$APPS" 2>/dev/null || true
echo "🎮 Added ${#ITEMS[@]} activities to your app grid (and the Arcade widget)."
