#!/usr/bin/env bash
# Surveille le branchement du chargeur : sur batterie, le fond animé passe en image fixe et le
# dégradé de la bordure s'arrête de tourner ; sur secteur, la vidéo revient (si le fond animé est
# activé) et le dégradé tourne à nouveau. Lancé par hyprland.lua.
# Sans adaptateur secteur (VM, PC fixe) : rien à surveiller.
grep -qx Mains /sys/class/power_supply/*/type 2>/dev/null || exit 0

exec 9>"${XDG_RUNTIME_DIR:-/tmp}/power-watch.lock"
flock -n 9 || exit 0

# dégradé tournant de la bordure : fonction bordure_animee() de hyprland.lua
bordure() {
    local secteur=false d
    for d in /sys/class/power_supply/*; do
        [ "$(cat "$d/type" 2>/dev/null)" = Mains ] && [ "$(cat "$d/online" 2>/dev/null)" = 1 ] && secteur=true
    done
    hyprctl eval "bordure_animee($secteur)" >/dev/null 2>&1
}

"$HOME/hyprland-fr/scripts/wallpaper.sh" power 9>&-
bordure
udevadm monitor --kernel --subsystem-match=power_supply 9>&- | while read -r line; do
    case $line in *change*)
        sleep 1     # laisser /sys se mettre à jour ; plusieurs événements arrivent d'un coup
        while read -r -t 0.5 _; do :; done
        "$HOME/hyprland-fr/scripts/wallpaper.sh" power 9>&-
        bordure ;;
    esac
done
