#!/usr/bin/env bash
# Couvercle du portable (appelé par Hyprland)
#   lid.sh close : si un écran externe est actif -> éteint l'écran intégré
#                  (sinon rien : systemd-logind gère la mise en veille)
#   lid.sh open  : rallume l'écran intégré (recharge les règles de monitors.lua)
# Aucun verrouillage automatique, volontairement.

internal=$(hyprctl monitors all -j | python3 -c '
import json, sys
names = [m["name"] for m in json.load(sys.stdin)]
print(next((n for n in names if n.startswith(("eDP", "LVDS", "DSI"))), ""))')
[ -z "$internal" ] && exit 0   # pas de portable (ex. VM)

active_externals=$(hyprctl monitors -j | python3 -c "
import json, sys
print(sum(1 for m in json.load(sys.stdin) if m['name'] != '$internal'))")

case "$1" in
    close) [ "$active_externals" -gt 0 ] && hyprctl eval "hl.monitor({ output = \"$internal\", disabled = true })" >/dev/null ;;
    open)  hyprctl reload >/dev/null; sleep 0.5; ~/hyprland-fr/scripts/wallpaper.sh restore >/dev/null 2>&1 ;;
esac
