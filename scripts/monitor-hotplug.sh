#!/usr/bin/env bash
# Appelé par Hyprland quand un écran est branché / débranché
#   monitor-hotplug.sh added <nom>
#   monitor-hotplug.sh removed <nom>

event=$1 name=$2

# Réactiver un écran depuis le menu Super+P déclenche aussi « added » :
# on ne notifie pas dans les 5 s qui suivent une action du menu.
marker="${XDG_RUNTIME_DIR:-/tmp}/display-menu.stamp"
from_menu() { [ -f "$marker" ] && [ $(( $(date +%s) - $(stat -c %Y "$marker") )) -lt 5 ]; }

case "$event" in
    added)
        sleep 1   # laisser Hyprland configurer l'écran
        ~/hyprland-fr/scripts/wallpaper.sh restore "$name" >/dev/null 2>&1
        from_menu && exit 0
        # Écran présent dès l'ouverture de la session : rien à annoncer
        age=$(ps -o etimes= -p "$(pgrep -xo Hyprland)" 2>/dev/null); [ "${age:-99}" -lt 15 ] && exit 0
        desc=$(hyprctl monitors all -j | python3 -c "
import json, sys
for m in json.load(sys.stdin):
    if m['name'] == '$name': print(m['description'] or m['name'])")
        # Notification avec bouton : un clic ouvre le menu d'affichage
        action=$(notify-send -a "Affichage" -i video-display \
            -A "menu=Choisir l'affichage" \
            "Écran branché : ${desc:-$name}" \
            "Étendu à droite par défaut — Super+P pour changer")
        [ "$action" = menu ] && ~/hyprland-fr/scripts/display-menu.sh
        ;;
    removed)
        # Écran simplement désactivé (toujours connecté, ex. via Super+P) : rien à faire
        hyprctl monitors all -j | python3 -c "
import json, sys
sys.exit(0 if any(m['name'] == '$name' for m in json.load(sys.stdin)) else 1)" && exit 0
        # Oublie les choix temporaires (ex. « écran externe uniquement ») pour
        # garantir que l'écran intégré se rallume
        hyprctl reload >/dev/null
        sleep 0.5
        ~/hyprland-fr/scripts/wallpaper.sh restore >/dev/null 2>&1
        notify-send -a "Affichage" -i video-display "Écran débranché : $name" 2>/dev/null
        ;;
esac
