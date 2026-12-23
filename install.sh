#!/usr/bin/env bash
# =============================================================================
# install.sh — installe hyprland-fr à côté du bureau existant (GNOME, KDE…)
#
#   ~/hyprland-fr/install.sh            installation (demande le mot de passe sudo)
#   ~/hyprland-fr/install.sh --essai    montre ce qui serait fait, sans rien changer
#   ~/hyprland-fr/install.sh --maj      après une mise à jour du dépôt (scripts/mettre-a-jour.sh)
# Sans questions (tests) :  --oui [--clavier fr:bepo] [--ville Lille] [--connexion]
#
# Peut être relancé sans risque. Une configuration existante est mise de côté
# (<nom>.avant-hyprland-fr) et remise en place par desinstaller.sh.
# Ne touche ni au pare-feu, ni à PAM, ni à l'écran de connexion s'il y en a déjà un.
# =============================================================================
set -euo pipefail

RACINE=$(dirname "$(realpath "$0")")
ETAT=${XDG_STATE_HOME:-$HOME/.local/state}/hyprland-fr      # ce que desinstaller.sh doit défaire
ESSAI=0; MAJ=0; OUI=0; CLAVIER=""; VILLE=""; CONNEXION=""
while (($#)); do
    case $1 in
        --essai) ESSAI=1 ;;
        --maj) MAJ=1 ;;
        --oui) OUI=1 ;;
        --clavier) CLAVIER=${2:?disposition manquante}; shift ;;
        --ville) VILLE=${2:?ville manquante}; shift ;;
        --connexion) CONNEXION=1 ;;
        -h|--help|--aide) sed -n '3,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "option inconnue : $1 (voir --aide)" >&2; exit 1 ;;
    esac
    shift
done

info() { printf '\n\e[1;34m==> %s\e[0m\n' "$*"; }
ok()   { printf '    \e[32m✓\e[0m %s\n' "$*"; }
warn() { printf '    \e[1;33m! %s\e[0m\n' "$*"; }
die()  { printf '\n\e[1;31mERREUR : %s\e[0m\n' "$*" >&2; exit 1; }
run()  { if ((ESSAI)); then printf '    \e[2m+ %s\e[0m\n' "$*"; else "$@"; fi; }
noter() { ((ESSAI)) || printf '%s\n' "$2" >> "$ETAT/$1"; }    # noter <liste> <ligne>
question() {   # question <texte> <o|n par défaut>
    local r
    if ((OUI || ESSAI)); then r=$2; else read -rp "    $1 [$([[ $2 == o ]] && echo O/n || echo o/N)] " r; r=${r:-$2}; fi
    [[ ${r,,} == o* || ${r,,} == y* ]]
}

# --- 0. Vérifications -------------------------------------------------------------
[[ $EUID -ne 0 ]] || die "à lancer en utilisateur normal (le script appelle sudo lui-même)"
command -v pacman >/dev/null && grep -qE '^ID(_LIKE)?=.*\barch\b' /etc/os-release ||
    die "ce bureau est prévu pour Arch Linux (ou un dérivé proche comme EndeavourOS)"
! grep -q '^ID=manjaro' /etc/os-release || warn "Manjaro : non testé, ses paquets ont du retard sur Arch"
[[ $RACINE == "$HOME/hyprland-fr" ]] || die "le dépôt doit être dans ~/hyprland-fr (ici : $RACINE)"

if ! ((MAJ)); then
    info "Installation de hyprland-fr"
    cat <<TXT
    Ce qui va se passer :
      • mise à jour du système et installation des paquets (dépôts officiels seulement) ;
      • liens dans ~/.config vers ce dépôt (tes fichiers existants sont mis de côté) ;
      • thème sombre, icônes et polices des applis GTK (visibles aussi dans GNOME ; les
        réglages actuels sont gardés pour la désinstallation).
    Ton bureau actuel reste là : tu choisis à l'écran de connexion.
TXT
    ((ESSAI)) && warn "mode essai : rien ne sera modifié"
    question "Continuer ?" o || exit 0
fi
run mkdir -p "$ETAT"

# --- 1. Matériel et choix -----------------------------------------------------------
PILOTES=()
for v in /sys/class/drm/card*/device/vendor; do
    [[ -r $v ]] || continue
    case $(<"$v") in
        0x8086) PILOTES+=(vulkan-intel) ;;
        0x1002) PILOTES+=(vulkan-radeon) ;;
        0x10de) NVIDIA=1 ;;
    esac
done
if [[ -n ${NVIDIA:-} ]] && ! ((MAJ)); then
    warn "carte NVIDIA détectée : non testé avec ce bureau, des réglages peuvent manquer"
    warn "voir https://wiki.hypr.land/Nvidia/ (ton bureau actuel n'est pas touché)"
    question "Continuer quand même ?" n || { ((OUI || ESSAI)) || exit 0; }
fi

DISPOS=("fr:|France (AZERTY)" "fr:oss|France (AZERTY, plus de caractères avec AltGr)"
        "fr:afnor|France (AZERTY AFNOR)" "fr:bepo|France (BÉPO)" "fr:bepo_afnor|France (BÉPO AFNOR)"
        "be:|Belgique (AZERTY)" "ch:fr|Suisse romande (QWERTZ)" "ca:|Canada (français, QWERTY)"
        "ca:multix|Canada (multilingue, CSA)" "us:intl|États-Unis (international)" "us:|États-Unis (QWERTY)")
clavier_x11() {   # « disposition:variante » de X11 (utilisée par SDDM), ou rien
    localectl status 2>/dev/null | awk -F': *' '/X11 Layout/ {l=$2} /X11 Variant/ {v=$2}
        END { sub(/,.*/, "", l); sub(/,.*/, "", v); if (l != "" && l != "(unset)") print l ":" v }'
}
clavier_actuel() {   # d'après X11, sinon la console
    local x k
    x=$(clavier_x11); [[ -n $x ]] && { echo "$x"; return; }
    k=$(sed -n 's/^KEYMAP=//p' /etc/vconsole.conf 2>/dev/null | tr -d '"')
    case $k in
        fr-bepo*) echo fr:bepo ;; fr_CH*) echo ch:fr ;; be-*) echo be: ;; cf) echo ca: ;; *) echo fr: ;;
    esac
}
if ! ((MAJ)); then
    info "Clavier"
    if [[ -z $CLAVIER ]]; then
        defaut=$(clavier_actuel); n=1
        for i in "${!DISPOS[@]}"; do [[ ${DISPOS[i]%%|*} == "$defaut" ]] && n=$((i + 1)); done
        for i in "${!DISPOS[@]}"; do printf '    %2d. %s\n' $((i + 1)) "${DISPOS[i]#*|}"; done
        if ! ((OUI || ESSAI)); then
            while read -rp "    Ta disposition [$n] : " r; r=${r:-$n}; do
                [[ $r =~ ^[0-9]+$ ]] && ((r >= 1 && r <= ${#DISPOS[@]})) && { n=$r; break; }
            done
        fi
        CLAVIER=${DISPOS[n-1]%%|*}
    fi
    ok "clavier : ${CLAVIER%:}"
    if [[ -z $VILLE ]] && ! ((OUI || ESSAI)); then
        read -rp "    Ville pour la météo de l'écran de verrouillage (vide = pas de météo) : " VILLE
    fi
fi
((ESSAI)) || sudo -v || die "sudo refusé"

# --- 2. Paquets -----------------------------------------------------------------------
info "Paquets"
mapfile -t PAQUETS < <(sed 's/#.*//' "$RACINE/install/paquets.txt" | xargs -n1)
PAQUETS+=("${PILOTES[@]}")
# Un seul fournisseur possible : garder celui qui est déjà là
pacman -T jack &>/dev/null || PAQUETS+=(pipewire-jack)
pacman -T org.freedesktop.secrets &>/dev/null || PAQUETS+=(gnome-keyring)
pacman -Q tlp &>/dev/null || pacman -T power-profiles-daemon &>/dev/null || PAQUETS+=(power-profiles-daemon)
compgen -G '/usr/share/applications/*' >/dev/null && grep -lqs 'x-scheme-handler/https' /usr/share/applications/*.desktop ||
    PAQUETS+=(firefox firefox-i18n-fr)
mapfile -t MANQUANTS < <(pacman -T "${PAQUETS[@]}" || true)
if ((${#MANQUANTS[@]})); then
    echo "    à installer : ${MANQUANTS[*]}"
    options=(--needed); ((OUI)) && options+=(--noconfirm)
    run sudo pacman -Syu "${options[@]}" "${MANQUANTS[@]}"
    for p in "${MANQUANTS[@]}"; do noter paquets "$p"; done
else ok "tous présents"; fi

# Français : la barre a besoin de fr_FR.UTF-8 (la langue du système n'est pas changée)
if locale -a 2>/dev/null | grep -qix 'fr_FR\.utf-\?8'; then ok "français disponible"
else
    run sudo sed -i 's/^#\s*\(fr_FR\.UTF-8 UTF-8\)/\1/' /etc/locale.gen
    # Images minimales : la ligne n'existe pas du tout
    grep -qs '^fr_FR\.UTF-8 UTF-8' /etc/locale.gen || run sudo sh -c 'echo "fr_FR.UTF-8 UTF-8" >> /etc/locale.gen'
    run sudo locale-gen
    ((ESSAI)) || locale -a | grep -qix 'fr_FR\.utf-\?8' || die "fr_FR.UTF-8 n'a pas pu être générée"
    ok "français ajouté aux langues du système (langue par défaut inchangée)"
fi

# --- 3. Liens vers le dépôt -----------------------------------------------------------
info "Configuration"
lien() {   # lien <chemin dans le dépôt> <chemin dans ~>
    local src="$RACINE/$1" dst="$HOME/$2" cote=""
    [[ -L $dst && $(readlink "$dst") == "$src" ]] && return
    if [[ -e $dst || -L $dst ]]; then
        cote="$dst.avant-hyprland-fr"
        while [[ -e $cote || -L $cote ]]; do cote+="-bis"; done
        run mv -T "$dst" "$cote"
        warn "~/$2 existait : mis de côté → ${cote/#$HOME/\~}"
    fi
    run mkdir -p "$(dirname "$dst")"
    run ln -s "$src" "$dst"
    noter liens "$dst	$cote"
}
for d in hypr waybar swaync swayosd wofi kitty imv zathura fontconfig; do lien "$d" ".config/$d"; done
lien gtk/gtk3.css      .config/gtk-3.0/gtk.css          # généré par matugen
lien gtk/settings.ini  .config/gtk-3.0/settings.ini
lien gtk/gtk4.css      .config/gtk-4.0/gtk.css          # idem
lien qt6ct/colors      .config/qt6ct/colors
[[ -e $HOME/.config/Thunar/uca.xml ]] || lien thunar/uca.xml .config/Thunar/uca.xml
lien install/mimeapps.list                        .local/share/applications/hyprland-mimeapps.list
lien applications/hyprland-fr-parametres.desktop  .local/share/applications/hyprland-fr-parametres.desktop
ok "liens en place"
run mkdir -p "$RACINE/qt6ct/colors" "$RACINE/imv"
run python3 "$RACINE/scripts/modeles.py"

# qt6ct veut un chemin absolu : fichier écrit, pas lié
QT=$HOME/.config/qt6ct/qt6ct.conf
if ! grep -qs 'colors/matugen.conf' "$QT"; then
    cote=""
    [[ -e $QT ]] && { cote="$QT.avant-hyprland-fr"; run mv "$QT" "$cote"; }
    ((ESSAI)) || sed "/^#/d; s|@HOME@|$HOME|" "$RACINE/qt6ct/qt6ct.conf.modele" > "$QT"
    noter fichiers "$QT	$cote"
fi

if ((MAJ)); then info "Mise à jour terminée"; echo "    Déconnecte-toi puis reconnecte-toi pour tout prendre en compte."; exit 0; fi

# --- 4. Réglages utilisateur -------------------------------------------------------------
info "Réglages"
run python3 "$RACINE/scripts/reglages-initiaux.py" "${CLAVIER%%:*}" "${CLAVIER#*:}"
if [[ -n $VILLE ]] && ! ((ESSAI)); then printf '%s\n' "$VILLE" > "$RACINE/perso/meteo"; ok "météo : $VILLE"; fi

# Apparence GTK : valeurs actuelles gardées, une seule fois
if [[ ! -e $ETAT/gsettings ]]; then
    if ! ((ESSAI)); then
        for c in gtk-theme color-scheme icon-theme cursor-theme cursor-size font-name document-font-name monospace-font-name; do
            printf '%s\t%s\n' "$c" "$(gsettings get org.gnome.desktop.interface "$c")"
        done > "$ETAT/gsettings"
    fi
    run bash "$RACINE/scripts/apply-gtk-settings.sh"
    ok "thème sombre, icônes Papirus, polices Inter et JetBrains Mono"
fi

run xdg-user-dirs-update
images=$(xdg-user-dir PICTURES 2>/dev/null || true); [[ -n $images && $images != "$HOME" ]] || images=$HOME/Images
if ! compgen -G "$images/Fonds/*.[jJpPwW][pPnNeE]*[gGpP]" >/dev/null; then
    run mkdir -p "$images/Fonds"
    ((ESSAI)) || cp /usr/share/hypr/wall[0-9].png "$images/Fonds/"
    ok "fonds d'écran d'Hyprland copiés dans ${images/#$HOME/\~}/Fonds (ajoute les tiens)"
fi

# Délai maximal : une palette manquante ne doit jamais bloquer l'installation (refaite à la connexion)
if run timeout 60 bash "$RACINE/scripts/wallpaper.sh" preparer; then ok "couleurs du bureau générées depuis le fond d'écran"
else warn "couleurs non générées : elles le seront à la première connexion"; fi

# --- 5. Services ----------------------------------------------------------------------------
info "Services"
activer() {   # activer <service> : seulement s'il ne l'est pas déjà, et noté pour la désinstallation
    systemctl cat "$1" &>/dev/null || { ((ESSAI)) || return 0; }
    systemctl is-enabled -q "$1" 2>/dev/null && return
    run sudo systemctl enable --now "$1"; noter services "$1"; ok "$1 activé"
}
activer bluetooth.service
pacman -Q tlp &>/dev/null || activer power-profiles-daemon.service
run systemctl --user enable --now pipewire.socket pipewire-pulse.socket wireplumber.service
if ! systemctl is-active -q NetworkManager; then
    warn "NetworkManager n'est pas actif : le menu Wi-Fi du bureau ne marchera pas."
    warn "Non activé d'office : il pourrait couper ta connexion actuelle (iwd, systemd-networkd…)."
fi

# --- 6. Écran de connexion (seulement s'il n'y en a aucun) --------------------------------------
if [[ -e /etc/systemd/system/display-manager.service ]]; then ok "écran de connexion déjà présent : inchangé"
elif [[ -n $CONNEXION ]] || question "Aucun écran de connexion. Installer SDDM ? (sinon : taper start-hyprland)" "$( ((OUI)) && echo n || echo o)"; then
    options=(--needed); ((OUI)) && options+=(--noconfirm)
    pacman -Q sddm &>/dev/null || noter paquets sddm
    run sudo pacman -S "${options[@]}" sddm
    # Sans cela, SDDM serait en QWERTY : mot de passe refusé sans explication
    if [[ $(clavier_x11) != "$CLAVIER" ]]; then
        noter clavier-x11 "$(clavier_x11)"
        run sudo localectl --no-convert set-x11-keymap "${CLAVIER%%:*}" "" "${CLAVIER#*:}"
    fi
    run sudo systemctl enable sddm.service; noter services sddm.service
    ok "SDDM activé au prochain démarrage"
fi

info "Terminé"
cat <<TXT
    Redémarre (ou déconnecte-toi), puis choisis « Hyprland » à l'écran de connexion.
    Super+F1 : les raccourcis essentiels    Super+I : Paramètres
    Mettre à jour : ~/hyprland-fr/scripts/mettre-a-jour.sh
    Désinstaller  : ~/hyprland-fr/desinstaller.sh
TXT
