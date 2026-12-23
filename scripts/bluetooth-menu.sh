#!/usr/bin/env bash
# =============================================================================
# Menu Bluetooth via bluetoothctl + wofi (même esprit que wifi-menu.sh)
#   - activer / désactiver le Bluetooth
#   - rechercher des appareils (10 s), puis le menu se rouvre avec les résultats
#   - clic sur un appareil connu : connecter / déconnecter / oublier
#   - clic sur un nouvel appareil : appairer + faire confiance + connecter
# Les demandes de code PIN / confirmation sont affichées par blueman-applet
# (agent d'appairage lancé au démarrage de Hyprland).
# =============================================================================

SCAN_SECONDS=10
ADVANCED="󰒓  Paramètres Bluetooth avancés"

notify() { notify-send -a "Bluetooth" -i bluetooth "$@" 2>/dev/null; }
menu()   { wofi --dmenu --cache-file /dev/null --insensitive --width 440 "$@"; }
bt()     { bluetoothctl "$@" 2>/dev/null; }

command -v bluetoothctl >/dev/null || {
    notify -u critical "bluetoothctl introuvable" "Installer : sudo pacman -S bluez-utils"; exit 1; }

# Pas d'adaptateur (ou service arrêté)
if ! bt show | grep -q "Controller"; then
    notify "Aucun adaptateur Bluetooth" "Service arrêté ou pas de matériel (sudo systemctl enable --now bluetooth)"
    exit 1
fi

# Icône selon le type d'appareil (champ « Icon » de bluetoothctl info)
icon_for() {
    case "$1" in
        audio-headset|audio-headphones) echo "󰋋" ;;
        audio-card|audio-speaker*)      echo "󰓃" ;;
        input-mouse)                    echo "󰍽" ;;
        input-keyboard)                 echo "󰌌" ;;
        input-gaming)                   echo "󰊴" ;;
        input-tablet)                   echo "󰓶" ;;
        phone)                          echo "󰏲" ;;
        computer)                       echo "󰌢" ;;
        *)                              echo "󰂯" ;;
    esac
}

device_menu() {   # $1 = MAC, $2 = nom
    local mac=$1 name=$2 info choice
    info=$(bt info "$mac")
    local connected=no; grep -q "Connected: yes" <<<"$info" && connected=yes
    local opts
    if [ "$connected" = yes ]; then opts="󰂲  Déconnecter"; else opts="󰂱  Connecter"; fi
    opts+=$'\n'"󰆴  Oublier cet appareil"$'\n'"󰁍  Retour"
    choice=$(menu --prompt "$name" --height 180 <<<"$opts")
    case "$choice" in
        *Déconnecter*) bt disconnect "$mac" >/dev/null && notify "Déconnecté : $name" ;;
        *Connecter*)   bt connect "$mac" | grep -q "successful" && notify "Connecté : $name" \
                           || notify -u critical "Échec de connexion à $name" "Allumé et à portée ?" ;;
        *Oublier*)     bt remove "$mac" >/dev/null && notify "Appareil oublié : $name" ;;
        *Retour*)      exec "$0" ;;
    esac
}

pair_device() {   # $1 = MAC, $2 = nom
    local mac=$1 name=$2
    notify "Appairage avec $name…" "Accepte la demande sur l'appareil si besoin"
    if bt --timeout 30 pair "$mac" | grep -qE "Pairing successful|AlreadyExists"; then
        bt trust "$mac" >/dev/null
        if bt connect "$mac" | grep -q "successful"; then
            notify "Connecté : $name" "L'appareil se reconnectera automatiquement"
        else
            notify "Appairé : $name" "Appairé mais pas connecté : réessaie depuis le menu"
        fi
    else
        notify -u critical "Échec de l'appairage avec $name" "Mets l'appareil en mode appairage et réessaie"
    fi
}

scan() {
    notify -t $((SCAN_SECONDS * 1000)) "Recherche d'appareils…" "Pendant ${SCAN_SECONDS} s : mets l'appareil en mode appairage"
    bt --timeout "$SCAN_SECONDS" scan on >/dev/null
    exec "$0"
}

# --- Menu principal ----------------------------------------------------------
powered=no; bt show | grep -q "Powered: yes" && powered=yes

declare -A mac_of name_of
lines=()

if [ "$powered" = yes ]; then
    lines+=("󰂲  Désactiver le Bluetooth" "󰂰  Rechercher des appareils")
    paired=$(bt devices Paired | awk '{print $2}')
    while read -r _ mac name; do
        [ -z "$mac" ] && continue
        info=$(bt info "$mac")
        icon=$(icon_for "$(sed -n 's/^\s*Icon: //p' <<<"$info")")
        batt=$(sed -n 's/^\s*Battery Percentage: .*(\([0-9]*\)).*/\1/p' <<<"$info")
        if grep -qx "$mac" <<<"$paired"; then
            if grep -q "Connected: yes" <<<"$info"; then
                label="$icon  $name  (connecté${batt:+ · $batt %})"
            else
                label="$icon  $name"
            fi
        else
            # appareils découverts sans nom réel (juste l'adresse) : inutiles
            [ "$name" = "${mac//:/-}" ] && continue
            label="$icon  $name  (nouveau)"
        fi
        lines+=("$label"); mac_of[$label]=$mac; name_of[$label]=$name
    done < <(bt devices)
else
    lines+=("󰂯  Activer le Bluetooth")
fi
lines+=("$ADVANCED")

choice=$(printf '%s\n' "${lines[@]}" | menu --prompt "Bluetooth" --height 400)
[ -z "$choice" ] && exit 0

case "$choice" in
    *"Activer le Bluetooth"*)    rfkill unblock bluetooth; bt power on >/dev/null; exec "$0" ;;
    *"Désactiver le Bluetooth"*) bt power off >/dev/null; exit ;;
    *"Rechercher des appareils"*) scan ;;
    "$ADVANCED")                 blueman-manager & exit ;;
esac

mac=${mac_of[$choice]}
[ -z "$mac" ] && exit 0
if [[ "$choice" == *"(nouveau)" ]]; then
    pair_device "$mac" "${name_of[$choice]}"
else
    device_menu "$mac" "${name_of[$choice]}"
fi
