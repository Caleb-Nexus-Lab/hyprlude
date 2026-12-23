#!/usr/bin/env bash
# Menu d'extinction (remplace wlogout, qui n'est que dans l'AUR)

choice=$(printf '%s\n' \
    "󰌾  Verrouiller" \
    "󰤄  Veille" \
    "󰍃  Se déconnecter" \
    "󰜉  Redémarrer" \
    "󰐥  Éteindre" |
    wofi --dmenu --prompt "Session" --cache-file /dev/null --width 260 --height 270 --insensitive)

case "$choice" in
    *Verrouiller*)    ~/hyprland-fr/scripts/lock.sh ;;
    *Veille*)         systemctl suspend ;;
    *déconnecter*)    hyprctl dispatch 'hl.dsp.exit()' ;;
    *Redémarrer*)     systemctl reboot ;;
    *Éteindre*)       systemctl poweroff ;;
esac
