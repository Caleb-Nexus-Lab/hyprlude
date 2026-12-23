#!/usr/bin/env bash
# Boutons « réglages rapides » du centre de contrôle swaync.
#   quick-settings.sh <wifi|bluetooth|nightlight|powersaver|anime> status   -> affiche true/false
#   quick-settings.sh <wifi|bluetooth|nightlight|powersaver> set      -> applique $SWAYNC_TOGGLE_STATE
# (swaync exporte SWAYNC_TOGGLE_STATE=true|false au clic sur un bouton toggle)

NIGHT_TEMP=4500

item=$1 action=$2
want=${SWAYNC_TOGGLE_STATE:-false}

bool() { "$@" >/dev/null 2>&1 && echo true || echo false; }

case "$item:$action" in
    wifi:status)        bool test "$(nmcli radio wifi)" = enabled ;;
    wifi:set)           [ "$want" = true ] && nmcli radio wifi on || nmcli radio wifi off ;;

    bluetooth:status)   bool sh -c 'bluetoothctl show | grep -q "Powered: yes"' ;;
    bluetooth:set)
        if [ "$want" = true ]; then rfkill unblock bluetooth; bluetoothctl power on
        else bluetoothctl power off; fi ;;

    nightlight:status)  bool pgrep -x hyprsunset ;;
    nightlight:set)
        if [ "$want" = true ]; then setsid -f hyprsunset -t "$NIGHT_TEMP" >/dev/null 2>&1
        else pkill -x hyprsunset; fi ;;

    powersaver:status)  bool test "$(powerprofilesctl get)" = power-saver ;;
    powersaver:set)     [ "$want" = true ] && powerprofilesctl set power-saver || powerprofilesctl set balanced ;;

    # fond animé (vidéo) : à couper pour économiser la batterie
    anime:status)       "$HOME/hyprland-fr/scripts/wallpaper.sh" anime status ;;
    anime:set)          [ "$want" = true ] && a=on || a=off
                        setsid -f "$HOME/hyprland-fr/scripts/wallpaper.sh" anime "$a" >/dev/null 2>&1 ;;

    *) echo "usage: $0 <wifi|bluetooth|nightlight|powersaver|anime> <status|set>" >&2; exit 1 ;;
esac
