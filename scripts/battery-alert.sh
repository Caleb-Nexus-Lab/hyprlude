#!/usr/bin/env bash
# Alerte batterie faible (lancé par hyprland.lua, une seule instance).
#   ≤ 20 % : notification normale « Batterie faible »
#   ≤ 10 % : notification critique (reste affichée jusqu'au branchement)
#   ≤  5 % : rappel critique
# Une alerte par seuil et par décharge ; la notification est retirée dès que le chargeur
# est branché. Sans batterie (VM, PC fixe) : rien à surveiller.
# Test : BATTERY_ALERT_TEST="<capacité> <Discharging|Charging>" battery-alert.sh once
SEUILS=(20 10 5)
INTERVALLE=60

bat=$(grep -lx Battery /sys/class/power_supply/*/type 2>/dev/null | head -1)
[ -z "$bat" ] && [ -z "$BATTERY_ALERT_TEST" ] && exit 0
bat=${bat%/type}

if [ "$1" != once ]; then
    exec 9>"${XDG_RUNTIME_DIR:-/tmp}/battery-alert.lock"
    flock -n 9 || exit 0
fi

id=0          # identifiant de la notification affichée (0 = aucune)
dernier=101   # plus petit seuil déjà signalé pendant cette décharge

fermer() {
    [ "$id" -gt 0 ] && gdbus call --session --dest org.freedesktop.Notifications \
        --object-path /org/freedesktop/Notifications \
        --method org.freedesktop.Notifications.CloseNotification "$id" >/dev/null 2>&1
    id=0
}

verifier() {
    local cap etat
    if [ -n "$BATTERY_ALERT_TEST" ]; then read -r cap etat <<<"$BATTERY_ALERT_TEST"
    else cap=$(<"$bat/capacity"); etat=$(<"$bat/status"); fi

    if [ "$etat" != Discharging ]; then      # branché (en charge, pleine, ou en pause)
        fermer; dernier=101; return
    fi
    local s seuil=
    for s in "${SEUILS[@]}"; do              # du plus haut au plus bas : garder le plus bas atteint
        [ "$cap" -le "$s" ] && [ "$s" -lt "$dernier" ] && seuil=$s
    done
    [ -z "$seuil" ] && return
    dernier=$seuil

    local urgence=normal icone=battery-caution titre="Batterie faible" texte
    texte="Il reste $cap %. Pense à brancher le chargeur."
    if [ "$seuil" -le 10 ]; then
        urgence=critical icone=battery-empty titre="Batterie presque vide"
        texte="Il reste $cap % : branche le chargeur rapidement."
    fi
    id=$(notify-send -p -a Batterie -u "$urgence" -i "$icone" -r "$id" "$titre" "$texte" 9>&-)
}

if [ "$1" = once ]; then verifier; exit 0; fi

# Vérifie toutes les INTERVALLE secondes, et tout de suite au branchement / débranchement
coproc UDEV { exec udevadm monitor --kernel --subsystem-match=power_supply 9>&-; }
while :; do
    verifier
    read -r -t "$INTERVALLE" _ <&"${UDEV[0]}"; r=$?
    if [ "$r" -eq 0 ]; then
        sleep 1                                          # laisser /sys se mettre à jour
        while read -r -t 0.5 _ <&"${UDEV[0]}"; do :; done
    elif [ "$r" -le 128 ]; then
        sleep "$INTERVALLE"                              # udevadm arrêté : simple attente
    fi
done
