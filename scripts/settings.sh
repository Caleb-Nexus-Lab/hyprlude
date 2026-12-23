#!/usr/bin/env bash
# Ouvre l'appli Paramètres (Super+I), éventuellement sur un panneau :
#   settings.sh [reseau|bluetooth|son|notifications|ecrans|apparence|clavier|energie|dateheure|applis|raccourcis|apropos]
exec python3 "$HOME/hyprland-fr/settings/main.py" "$@"
