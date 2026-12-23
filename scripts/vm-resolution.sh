#!/usr/bin/env bash
# VM seulement : l'écran virtuel suit la taille de la fenêtre de la visionneuse de l'hôte
# (fenêtrée ou plein écran), à l'échelle de l'hôte, pour que tout ait sa taille réelle.
# Hyprland ne relit pas la liste des modes quand l'hôte en annonce un nouveau : on écoute
# les événements DRM et on applique le mode préféré du noyau (1re ligne de « modes »).
# Lancé par hyprland.lua uniquement si systemd-detect-virt détecte une VM.
#   vm-resolution.sh apply : appliquer une fois.
# Échelle : l'hôte (écran 5K à 200 %) annonce sa taille tantôt en pixels réels
# (5120x…, via virtio-gpu), tantôt en pixels logiques (2560x…, via spice-vdagent, la
# visionneuse agrandit alors l'image). Dans les deux cas « taille réelle » = échelle 2
# si largeur ≥ 3840, sinon 1. VM_SCALE=… pour imposer une échelle.
systemd-detect-virt -q --vm || exit 0

apply() {
    for c in /sys/class/drm/card*-Virtual-*; do
        [ "$(cat "$c/status" 2>/dev/null)" = connected ] || continue
        name=${c##*/}; out=${name#card*-}      # card1-Virtual-1 -> Virtual-1
        mode=$(head -1 "$c/modes" 2>/dev/null)
        [ -n "$mode" ] || continue
        w=${mode%x*}; h=${mode#*x}
        scale=${VM_SCALE:-$([ "$w" -ge 3840 ] && echo 2 || echo 1)}
        # Hyprland refuse une taille logique non entière : arrondir au multiple de l'échelle
        if [ "$scale" = 2 ]; then w=$((w / 2 * 2)); h=$((h / 2 * 2)); fi
        cur=$(hyprctl monitors -j | python3 -c "import json,sys
m=[x for x in json.load(sys.stdin) if x['name']=='$out']
print(f\"{m[0]['width']}x{m[0]['height']}@{m[0]['scale']:g}\" if m else '')")
        [ "$cur" = "${w}x${h}@${scale}" ] && continue
        hyprctl eval "hl.monitor({ output = \"$out\", mode = \"${w}x${h}\", position = \"0x0\", scale = $scale })" >/dev/null
        # awww garde l'image à l'ancienne taille (fond réduit à un coin après un changement
        # d'échelle, logo Hyprland autour) : réafficher le fond actuel
        sleep 0.5; ~/hyprland-fr/scripts/wallpaper.sh restore "$out" >/dev/null 2>&1
    done
}

# « apply » : une seule fois
[ "$1" = apply ] && { apply; exit 0; }

# une seule instance (le script est relancé à chaque rechargement de la config)
exec 9>"${XDG_RUNTIME_DIR:-/tmp}/vm-resolution.lock"
flock -n 9 || exit 0

apply
udevadm monitor --kernel --subsystem-match=drm 9>&- | while read -r line; do
    case $line in *change*) sleep 0.3; apply ;; esac
done
