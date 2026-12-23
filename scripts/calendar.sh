#!/usr/bin/env bash
# Ouvre / ferme le calendrier popup (clic sur l'horloge de waybar).
# gtk4-layer-shell doit être chargé avant libwayland-client, d'où LD_PRELOAD.
LD_PRELOAD=/usr/lib/libgtk4-layer-shell.so exec python3 "$HOME/hyprland-fr/scripts/calendar-popup.py" "$@"
