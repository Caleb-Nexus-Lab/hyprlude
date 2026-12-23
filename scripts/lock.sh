#!/usr/bin/env bash
# Verrouille la session (une seule instance de hyprlock à la fois), avec la disposition adaptée au
# plus petit écran allumé : hypr/verrou-grand.conf ou hypr/verrou-compact.conf.
pidof hyprlock >/dev/null && exit 0
etat="$HOME/.local/state/hyprlude"; mkdir -p "$etat"
haut=$(hyprctl monitors -j 2>/dev/null | python3 -c '
import json, sys
print(min(int((m["width"] if m["transform"] % 2 else m["height"]) / m["scale"]) for m in json.load(sys.stdin)))' 2>/dev/null)
[ "${haut:-0}" -ge 1250 ] && taille=grand || taille=compact
ln -sfn "$HOME/hyprlude/hypr/verrou-$taille.conf" "$etat/verrou.conf"
exec hyprlock
