#!/usr/bin/env bash
# Removes Funbox but keeps your XP (~/.funbox/state.json) in case you come back.
"$HOME/.funbox/desktop/add-launchers.sh" --remove 2>/dev/null
"$HOME/.funbox/desktop/apply-extras.sh" --remove 2>/dev/null
pkill -f "^(/usr/bin/)?python3 $HOME/.funbox/app/pet.py" 2>/dev/null
pkill -f "^(/usr/bin/)?python3 $HOME/.funbox/app/widgets.py" 2>/dev/null
rm -f "$HOME/.local/bin/fun" "$HOME/.local/bin/fun-pet" "$HOME/.config/autostart/funbox-pet.desktop" "$HOME/.config/autostart/funbox-widgets.desktop" "$HOME/.local/bin/fun-widgets"
sed -i '/# funbox$/d' "$HOME/.bashrc"
gnome-extensions disable funbox-tracker@funbox.local 2>/dev/null
rm -rf "$HOME/.local/share/gnome-shell/extensions/funbox-tracker@funbox.local"
rm -rf "$HOME/.funbox/app"
echo "Funbox removed. Bye from Ricky 👋 (your XP is saved in ~/.funbox)"
