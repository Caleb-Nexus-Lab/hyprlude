#!/usr/bin/env bash
# =============================================================================
# Menu d'affichage (Super+P) — façon Windows : étendre / dupliquer / un seul écran
# Les choix sont temporaires (oubliés au débranchement), les règles permanentes
# sont dans ~/.config/hypr/monitors.lua
# =============================================================================

notify() { notify-send -a "Affichage" -i video-display "$@" 2>/dev/null; }

# Écrans connectés (actifs ou non) : "nom|description|désactivé"
monitors=$(hyprctl monitors all -j | python3 -c '
import json, sys
for m in json.load(sys.stdin):
    print("|".join([m["name"], m["description"], str(int(m["disabled"]))]))')

# Écran interne : eDP/LVDS/DSI sur un portable, sinon le premier (ex. VM)
internal=$(cut -d'|' -f1 <<<"$monitors" | grep -m1 -E '^(eDP|LVDS|DSI)')
[ -z "$internal" ] && internal=$(head -1 <<<"$monitors" | cut -d'|' -f1)
externals=$(cut -d'|' -f1 <<<"$monitors" | grep -vxF "$internal")

if [ -z "$externals" ]; then
    notify "Aucun écran externe" "Branche un écran puis réessaie (Super+P)."
    exit 0
fi

ext_desc=$(grep -m1 -F "$(head -1 <<<"$externals")|" <<<"$monitors" | cut -d'|' -f2)
[ -z "$ext_desc" ] && ext_desc=$(head -1 <<<"$externals")

options="󰍺  Étendre à droite
󰍺  Étendre à gauche
󰍺  Étendre au-dessus
󰍹  Dupliquer l'écran
󰶐  Écran externe uniquement
󰌢  Écran intégré uniquement"
command -v nwg-displays >/dev/null && options+="
󰒓  Disposition avancée…"

choice=$(wofi --dmenu --prompt "Affichage — $ext_desc" --cache-file /dev/null \
              --width 460 --height 290 --insensitive <<<"$options")
[ -z "$choice" ] && exit 0

# Signale à monitor-hotplug.sh que les événements qui suivent viennent du menu
touch "${XDG_RUNTIME_DIR:-/tmp}/display-menu.stamp"

# Applique une règle d'écran à chaud (Lua évalué par Hyprland)
rule() { hyprctl eval "hl.monitor({ $1 })" >/dev/null; }
internal_on() { rule "output = \"$internal\", disabled = false, mode = \"preferred\", position = \"0x0\", scale = echelle_de(\"$internal\"), mirror = \"\""; }

case "$choice" in
    *"à droite"*|*"à gauche"*|*"au-dessus"*)
        case "$choice" in
            *droite*)  pos=auto-right ;;
            *gauche*)  pos=auto-left ;;
            *dessus*)  pos=auto-up ;;
        esac
        internal_on
        for e in $externals; do
            rule "output = \"$e\", disabled = false, mode = \"preferred\", position = \"$pos\", scale = echelle_de(\"$e\"), mirror = \"\""
        done
        msg="Écran étendu" ;;
    *Dupliquer*)
        internal_on
        for e in $externals; do
            rule "output = \"$e\", disabled = false, mode = \"preferred\", position = \"auto\", scale = echelle_de(\"$e\"), mirror = \"$internal\""
        done
        msg="Écran dupliqué" ;;
    *"externe uniquement"*)
        for e in $externals; do
            rule "output = \"$e\", disabled = false, mode = \"preferred\", position = \"0x0\", scale = echelle_de(\"$e\"), mirror = \"\""
        done
        rule "output = \"$internal\", disabled = true"
        msg="Écran externe uniquement" ;;
    *"intégré uniquement"*)
        internal_on
        for e in $externals; do rule "output = \"$e\", disabled = true"; done
        msg="Écran intégré uniquement" ;;
    *avancée*)
        exec nwg-displays ;;
esac

sleep 0.5
~/hyprlude/scripts/wallpaper.sh restore >/dev/null 2>&1   # fond d'écran sur les écrans (ré)activés
notify "$msg" "Super+P pour changer · réglages permanents : ~/.config/hypr/monitors.lua"
