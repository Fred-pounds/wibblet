#!/bin/bash
# Wibblet boot animation: Ricky bounces while Ubuntu starts (and waves bye on shutdown).
#   sudo ~/.wibblet/system/boot-animation.sh          install (shows on your next boot)
#   sudo ~/.wibblet/system/boot-animation.sh --undo   back to the normal Ubuntu boot logo
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo: sudo $0 ${1:-}"; exit 1; }
DIR=/usr/share/plymouth/themes/wibblet
LINK=/usr/share/plymouth/themes/default.plymouth
if [ "${1:-}" = "--undo" ]; then
  update-alternatives --remove default.plymouth "$DIR/wibblet.plymouth" 2>/dev/null || true
  update-alternatives --auto default.plymouth
  rm -rf "$DIR"
  echo "Updating the boot image (takes a minute)..."
  update-initramfs -u
  echo "✅ Normal Ubuntu boot logo is back."
  exit 0
fi
USER_HOME=$(getent passwd "${SUDO_USER:-$USER}" | cut -d: -f6)
SRC="$USER_HOME/.wibblet/system"
ART="$USER_HOME/.wibblet/art/boot"
[ -f "$ART/ricky-29.png" ] || { echo "No Wibblet frames yet. Run the Wibblet installer first."; exit 1; }
mkdir -p "$DIR"
cp "$SRC/wibblet.plymouth" "$SRC/wibblet.script" "$DIR/"
cp "$ART"/*.png "$DIR/"
update-alternatives --install "$LINK" default.plymouth "$DIR/wibblet.plymouth" 150
update-alternatives --set default.plymouth "$DIR/wibblet.plymouth"
echo "Updating the boot image (takes a minute)..."
update-initramfs -u
echo "✅ The Wibblet boot animation is installed. You'll see it on your next restart."
echo "   To undo: sudo $0 --undo"
