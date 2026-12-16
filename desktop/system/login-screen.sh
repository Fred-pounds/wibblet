#!/bin/bash
# Wibblet login screen: Wibblet Land + a waving Ricky behind the GDM login box.
#   sudo ~/.wibblet/system/login-screen.sh          install (shows after your next logout / reboot)
#   sudo ~/.wibblet/system/login-screen.sh --undo   back to the normal Ubuntu login screen
#   ~/.wibblet/system/login-screen.sh --build DIR   just build the theme into DIR (no sudo, changes nothing)
set -euo pipefail
ORIG=/usr/share/gnome-shell/theme/Yaru/gnome-shell-theme.gresource
DEST=/usr/share/gnome-shell/theme/Wibblet/gnome-shell-theme.gresource
LINK=/usr/share/gnome-shell/gdm-theme.gresource
USER_HOME=$(getent passwd "${SUDO_USER:-$USER}" | cut -d: -f6)
BG="$USER_HOME/.wibblet/art/login-bg.png"

if [ "${1:-}" = "--undo" ]; then
  update-alternatives --remove gdm-theme.gresource "$DEST" 2>/dev/null || true
  update-alternatives --auto gdm-theme.gresource
  rm -rf /usr/share/gnome-shell/theme/Wibblet
  echo "✅ Normal Ubuntu login screen is back (after your next logout)."
  exit 0
fi

build() {  # build the patched theme into $1
  local out=$1 work
  if ! command -v glib-compile-resources >/dev/null; then
    [ "$(id -u)" -eq 0 ] || { echo "Needs glib-compile-resources: sudo apt install libglib2.0-dev-bin"; exit 1; }
    echo "Installing glib-compile-resources (package libglib2.0-dev-bin)..."
    apt-get install -y libglib2.0-dev-bin >/dev/null
  fi
  work=$(mktemp -d)
  trap 'rm -rf "$work"' RETURN
  [ -f "$BG" ] || { echo "No $BG yet. Run the Wibblet installer first."; exit 1; }
  local xml="$work/theme.gresource.xml"
  echo '<?xml version="1.0" encoding="UTF-8"?><gresources><gresource prefix="/">' > "$xml"
  while read -r r; do
    mkdir -p "$work/files$(dirname "$r")"
    gresource extract "$ORIG" "$r" > "$work/files$r"
    if [[ "$r" == *.css ]] && grep -q '#lockDialogGroup' "$work/files$r"; then
      cat >> "$work/files$r" <<'CSS'

/* Wibblet: Wibblet Land behind the login box */
#lockDialogGroup {
  background: #1b1530 url("resource:///org/gnome/shell/theme/wibblet-login.png");
  background-size: cover;
  background-position: center;
}
CSS
    fi
    echo "<file>${r#/}</file>" >> "$xml"
  done < <(gresource list "$ORIG")
  cp "$BG" "$work/files/org/gnome/shell/theme/wibblet-login.png"
  echo "<file>org/gnome/shell/theme/wibblet-login.png</file></gresource></gresources>" >> "$xml"
  mkdir -p "$(dirname "$out")"
  glib-compile-resources --sourcedir="$work/files" --target="$out" "$xml"
  local a b
  a=$(gresource list "$ORIG" | wc -l); b=$(gresource list "$out" | wc -l)
  [ "$b" -eq $((a + 1)) ] && gresource extract "$out" /org/gnome/shell/theme/gdm.css | grep -q wibblet-login ||
    { echo "Build check failed ($a vs $b files), nothing changed."; rm -f "$out"; exit 1; }
}

if [ "${1:-}" = "--build" ]; then
  build "$2/gnome-shell-theme.gresource"
  echo "built $2/gnome-shell-theme.gresource"
  exit 0
fi

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo $0"; exit 1; }
build "$DEST"
update-alternatives --install "$LINK" gdm-theme.gresource "$DEST" 50
update-alternatives --set gdm-theme.gresource "$DEST"
echo "✅ The Wibblet login screen is installed. You'll see it after your next logout or reboot."
echo "   To undo: sudo $0 --undo"
