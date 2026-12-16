#!/usr/bin/env bash
# Wibblet desktop makeover: Wibblet Land wallpaper that follows the time of day,
# a bright magenta theme and a bubbly floating dock.
# Undo with: ~/.wibblet/app/scripts/uninstall.sh --parts desktop
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
D="$HOME/.wibblet/desktop"
mkdir -p "$D"
# remember the look before Wibblet (only the first time) so uninstall can put it back
python3 "$HOME/.wibblet/app/bin/snapshot.py" save >/dev/null 2>&1 || true

read -r W H < <(python3 -c "
import gi; gi.require_version('Gdk','3.0'); from gi.repository import Gdk
d=Gdk.Display.get_default(); m=d.get_primary_monitor() or d.get_monitor(0)
g=m.get_geometry(); s=m.get_scale_factor(); print(g.width*s, g.height*s)" 2>/dev/null || echo "1920 1080")
python3 "$SRC/wallpaper.py" "$D" "$W" "$H"

# Day/night cycle: night -> morning (06:30) -> day (10:30) -> sunset (17:30) -> night (19:30)
cat > "$D/bloopland.xml" <<EOF
<background>
  <starttime><year>2026</year><month>1</month><day>1</day><hour>0</hour><minute>0</minute><second>0</second></starttime>
  <static><duration>19800</duration><file>$D/bloopland-night.png</file></static>
  <transition type="overlay"><duration>3600</duration><from>$D/bloopland-night.png</from><to>$D/bloopland-morning.png</to></transition>
  <static><duration>10800</duration><file>$D/bloopland-morning.png</file></static>
  <transition type="overlay"><duration>3600</duration><from>$D/bloopland-morning.png</from><to>$D/bloopland-day.png</to></transition>
  <static><duration>21600</duration><file>$D/bloopland-day.png</file></static>
  <transition type="overlay"><duration>3600</duration><from>$D/bloopland-day.png</from><to>$D/bloopland-sunset.png</to></transition>
  <static><duration>3600</duration><file>$D/bloopland-sunset.png</file></static>
  <transition type="overlay"><duration>3600</duration><from>$D/bloopland-sunset.png</from><to>$D/bloopland-night.png</to></transition>
  <static><duration>16200</duration><file>$D/bloopland-night.png</file></static>
</background>
EOF

gsettings set org.gnome.desktop.background picture-uri "file://$D/bloopland.xml"
gsettings set org.gnome.desktop.background picture-uri-dark "file://$D/bloopland.xml"
gsettings set org.gnome.desktop.background picture-options 'zoom'
gsettings set org.gnome.desktop.screensaver picture-uri "file://$D/bloopland-night.png"
# your journey's place and dark mode (on by default: the night sky all day)
python3 "$(dirname "$0")/wallpaper.py" --apply >/dev/null 2>&1 || true

# Dark theme with a magenta accent (built into Ubuntu, nothing to download)
gsettings set org.gnome.desktop.interface color-scheme 'prefer-dark'
gsettings set org.gnome.desktop.interface gtk-theme 'Yaru-magenta-dark'
gsettings set org.gnome.desktop.interface icon-theme 'Yaru-magenta-dark'
"$(dirname "$0")/apply-folders.sh" || true

# Bubbly floating dock at the bottom, like a game hotbar
DOCK=org.gnome.shell.extensions.dash-to-dock
gsettings set $DOCK dock-position 'BOTTOM'
gsettings set $DOCK extend-height false
gsettings set $DOCK dash-max-icon-size 52
gsettings set $DOCK custom-theme-shrink true
gsettings set $DOCK transparency-mode 'FIXED'
gsettings set $DOCK custom-background-color true
gsettings set $DOCK background-color '#2b2340'
gsettings set $DOCK background-opacity 0.82
gsettings set $DOCK running-indicator-style 'DOTS'
gsettings set $DOCK show-apps-at-top false

echo "🌈 Desktop makeover applied! Undo any time: ~/.wibblet/app/scripts/uninstall.sh --parts desktop"
