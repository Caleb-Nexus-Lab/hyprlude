#!/usr/bin/env bash
# Fenêtre d'accueil : les raccourcis essentiels (Super+F1).
#   bienvenue.sh premiere-fois   au démarrage : ne s'affiche qu'une seule fois
vu="${XDG_STATE_HOME:-$HOME/.local/state}/hyprland-fr/bienvenue-vue"
if [ "${1:-}" = premiere-fois ]; then
    [ -e "$vu" ] && exit 0
    mkdir -p "$(dirname "$vu")" && touch "$vu"
    sleep 3      # laisser la barre et les couleurs se mettre en place
fi
exec python3 "$HOME/hyprland-fr/scripts/bienvenue.py"
