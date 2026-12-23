#!/usr/bin/env bash
# Menu VPN (NetworkManager) via wofi, même esprit que wifi-menu.sh.
#   vpn-menu.sh          menu : clic sur un VPN = le monter (ou le couper s'il est déjà monté)
#   vpn-menu.sh status   état pour waybar (module custom/vpn : visible seulement si un VPN est monté)
# Secrets « à demander à chaque fois » (mot de passe, code à usage unique) :
# pas d'agent de secrets graphique (nm-applet coupé) → demandés par vpn-secret.py (GTK4) et passés à nmcli par un
# passwd-file anonyme (<(…), rien n'est écrit sur le disque).

ICONE_ON="󰦝"; ICONE_OFF="󰦞"
notify() { notify-send -a "VPN" -i network-vpn "$@" 2>/dev/null; }
rafraichir_barre() { pkill -RTMIN+9 -x waybar 2>/dev/null; }

# VPN connus : « nom:type » (vpn = greffon NetworkManager, wireguard)
vpns() { nmcli -t -f NAME,TYPE connection show | awk -F: '$2=="vpn" || $2=="wireguard" {print $1}'; }
actifs() { nmcli -t -f NAME,TYPE connection show --active | awk -F: '$2=="vpn" || $2=="wireguard" {print $1}'; }

if [[ ${1:-} == status ]]; then
    mapfile -t on < <(actifs)
    if ((${#on[@]})); then
        liste=$(printf '%s\\n' "${on[@]}")
        printf '{"text":"%s","tooltip":"VPN monté :\\n%s\\nClic : VPN","class":"connected"}\n' "$ICONE_ON" "${liste%\\n}"
    else
        echo '{"text":""}'
    fi
    exit 0
fi

pkill -x wofi && exit 0     # deuxième clic = fermer le menu
mapfile -t on < <(actifs)
lignes=$(vpns | while IFS= read -r nom; do
    if printf '%s\n' "${on[@]}" | grep -Fxq "$nom"; then printf '%s  %s  (connecté)\n' "$ICONE_ON" "$nom"
    else printf '%s  %s\n' "$ICONE_OFF" "$nom"; fi
done)
[[ -z $lignes ]] && lignes="(aucun VPN configuré)"

choix=$(printf '%s\n%s\n' "$lignes" "󰒓  Modifier les VPN" |
    wofi --dmenu --prompt "VPN" --cache-file /dev/null --width 420 --height 190 --insensitive)
[[ -z $choix || $choix == "(aucun"* ]] && exit 0
[[ $choix == *"Modifier les VPN" ]] && { nm-connection-editor & exit 0; }

nom=$(sed -E 's/^[^ ]+  //; s/  \(connecté\)$//' <<<"$choix")

if [[ $choix == *"(connecté)" ]]; then
    if err=$(nmcli connection down id "$nom" 2>&1); then notify "$nom coupé"
    else notify -u critical "Impossible de couper $nom" "$err"; fi
    rafraichir_barre; exit 0
fi

# Secret à demander ? (drapeau 1 = gardé par un agent, absent ici ; 2 = jamais enregistré)
drapeau() { nmcli -g vpn.data connection show id "$nom" | tr ',' '\n' | sed -n "s/^ *$1-flags = //p"; }
identifiant() { nmcli -g vpn.data connection show id "$nom" | tr ',' '\n' | sed -n 's/^ *user = //p'; }
SAISIE=$(dirname "$(realpath "$0")")/vpn-secret.py    # fenêtre GTK4 avec texte d'aide (wofi l'efface)
a_demander() { local f; f=$(drapeau "$1"); [[ -n $f ]] && (( f & 3 )); }

secrets=()
if a_demander password; then
    mdp=$("$SAISIE" "$nom" "Mot de passe de ton compte ($(identifiant)) pour ce VPN." --masque) || exit 0
    [[ -z $mdp ]] && exit 0
    secrets+=("vpn.secrets.password:$mdp")
fi
if a_demander otp; then
    otp=$("$SAISIE" "$nom" "Code à usage unique (application ou SMS) demandé par ce VPN.") || exit 0
    [[ -z $otp ]] && exit 0
    secrets+=("vpn.secrets.otp:$otp")
fi

notify "Connexion à $nom…"
if ((${#secrets[@]})); then
    err=$(nmcli --wait 60 connection up id "$nom" passwd-file <(printf '%s\n' "${secrets[@]}") 2>&1); rc=$?
else
    err=$(nmcli --wait 60 connection up id "$nom" 2>&1); rc=$?
fi
if ((rc == 0)); then notify "$nom monté"
else notify -u critical "Échec de connexion à $nom" "$(tail -n 3 <<<"$err")"; fi
rafraichir_barre
