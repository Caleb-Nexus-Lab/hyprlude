#!/usr/bin/env bash
# Sélecteur Wi-Fi via nmcli + wofi

notify() { notify-send -a "Réseau" -i network-wireless "$@" 2>/dev/null; }

lister() {
    nmcli -t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list --rescan "$1" 2>/dev/null |
        awk -F: '$4 != "" && !seen[$4]++ {
            lock = ($3 == "" || $3 == "--") ? " " : "󰌾";
            cur  = ($1 == "*") ? "  (connecté)" : "";
            s = $2+0; icon = (s>75)?"󰤨":(s>50)?"󰤥":(s>25)?"󰤢":"󰤟";
            printf "%s  %s %s%s\n", icon, lock, $4, cur
        }'
}

wifi_state=$(nmcli -t -f WIFI radio 2>/dev/null)

if [ "$wifi_state" = "enabled" ]; then
    toggle="󰖪  Désactiver le Wi-Fi"
    # Liste en cache (instantanée) : « --rescan auto » attendait un nouveau scan dès que
    # le précédent avait plus de 30 s (3 à 8 s selon la carte). Le scan part en
    # arrière-plan pour la prochaine ouverture ; « Actualiser » l'attend et rouvre le menu.
    if [ "${1:-}" = "--actualiser" ]; then
        rescan=yes
    else
        nmcli device wifi rescan >/dev/null 2>&1 &
        rescan=no
    fi
    nets=$(lister "$rescan")
    # Rien en cache (Wi-Fi tout juste activé) : attendre le scan
    [ -z "$nets" ] && [ "$rescan" = no ] && nets=$(lister yes)
    refresh="󰑐  Actualiser la liste"
else
    toggle="󰖩  Activer le Wi-Fi"
    nets=""
    refresh=""
fi

# Entrée VPN seulement si un VPN est configuré dans NetworkManager
vpn=""; nmcli -t -f TYPE connection show 2>/dev/null | grep -qxE "vpn|wireguard" && vpn="󰦝  VPN…"

choice=$(printf '%s\n%s\n%s\n%s\n%s' "$toggle" "$refresh" "$vpn" "󰒓  Paramètres réseau avancés" "$nets" | sed '/^$/d' |
    wofi --dmenu --prompt "Wi-Fi" --cache-file /dev/null --width 420 --height 400 --insensitive)

[ -z "$choice" ] && exit 0

case "$choice" in
    *"Désactiver le Wi-Fi"*) nmcli radio wifi off; exit ;;
    *"Activer le Wi-Fi"*)    nmcli radio wifi on;  exit ;;
    *"Actualiser la liste"*) exec "$0" --actualiser ;;
    *"Paramètres réseau"*)   nm-connection-editor & exit ;;
    "󰦝  VPN…")              exec ~/hyprland-fr/scripts/vpn-menu.sh ;;
esac

# Extraire le SSID : retirer icône + cadenas + suffixe « (connecté) »
ssid=$(echo "$choice" | sed -E 's/^[^ ]+  . //; s/  \(connecté\)$//')

if nmcli -t -f NAME connection show | grep -Fxq "$ssid"; then
    nmcli connection up id "$ssid" && notify "Connecté à $ssid" || notify "Échec de connexion à $ssid"
elif echo "$choice" | grep -q "󰌾"; then
    pass=$(wofi --dmenu --password --prompt "Mot de passe pour $ssid" --cache-file /dev/null --width 420 --height 60 </dev/null)
    [ -z "$pass" ] && exit 0
    nmcli device wifi connect "$ssid" password "$pass" && notify "Connecté à $ssid" || notify "Échec de connexion à $ssid"
else
    nmcli device wifi connect "$ssid" && notify "Connecté à $ssid" || notify "Échec de connexion à $ssid"
fi
