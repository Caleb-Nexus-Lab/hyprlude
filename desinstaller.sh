#!/usr/bin/env bash
# =============================================================================
# desinstaller.sh — remet la configuration d'avant hyprland-fr
#
#   desinstaller.sh            retire les liens, remet les anciens fichiers et réglages
#   desinstaller.sh --essai    montre ce qui serait fait
#   desinstaller.sh --oui      sans questions (les paquets sont gardés)
# Le dossier ~/hyprland-fr et tes fonds d'écran ne sont pas supprimés.
# À lancer de préférence depuis ton autre bureau.
# =============================================================================
set -euo pipefail
RACINE=$(dirname "$(realpath "$0")")
ETAT=${XDG_STATE_HOME:-$HOME/.local/state}/hyprland-fr
ESSAI=0; OUI=0
for a in "$@"; do case $a in --essai) ESSAI=1 ;; --oui) OUI=1 ;; *) echo "option inconnue : $a" >&2; exit 1 ;; esac; done
run() { if ((ESSAI)); then printf '    + %s\n' "$*"; else "$@"; fi; }
question() { local r; ((OUI || ESSAI)) && return 1; read -rp "    $1 [o/N] " r; [[ ${r,,} == o* ]]; }

[[ $EUID -ne 0 ]] || { echo "à lancer en utilisateur normal" >&2; exit 1; }
[[ -d $ETAT ]] || { echo "Rien à désinstaller ($ETAT absent)."; exit 0; }
if ! ((OUI || ESSAI)); then question "Désinstaller hyprland-fr et remettre ta configuration d'avant ?" || exit 0; fi

remettre() {   # remettre <chemin> <sauvegarde ou vide>
    [[ -n $2 && ( -e $2 || -L $2 ) ]] || return 0
    if [[ -e $1 || -L $1 ]]; then echo "    ! $1 a été recréé : ta sauvegarde reste dans $2"
    else run mv -T "$2" "$1"; echo "    ✓ $1 remis"; fi
}
if [[ -f $ETAT/liens ]]; then
    while IFS=$'\t' read -r dst cote; do
        [[ -L $dst && $(readlink "$dst") == "$RACINE"/* ]] && run rm "$dst"    # seulement nos liens
        ((ESSAI)) && [[ -n $cote ]] && { echo "    + mv $cote $dst"; continue; }
        remettre "$dst" "$cote"
    done < "$ETAT/liens"
fi
if [[ -f $ETAT/fichiers ]]; then
    while IFS=$'\t' read -r dst cote; do
        [[ -f $dst ]] && run rm "$dst"
        remettre "$dst" "$cote"
    done < "$ETAT/fichiers"
fi
if [[ -f $ETAT/gsettings ]]; then
    while IFS=$'\t' read -r cle valeur; do
        [[ -n $valeur ]] && run gsettings set org.gnome.desktop.interface "$cle" "$valeur"
    done < "$ETAT/gsettings"
    echo "    ✓ thème, icônes, curseur et polices d'avant remis"
fi

if [[ -s $ETAT/clavier-x11 ]]; then
    x=$(head -n1 "$ETAT/clavier-x11")
    [[ -n $x ]] && run sudo localectl --no-convert set-x11-keymap "${x%%:*}" "" "${x#*:}" && echo "    ✓ clavier de l'écran de connexion remis ($x)"
fi

if [[ -s $ETAT/services ]]; then
    echo "    Services activés par l'installation : $(sort -u "$ETAT/services" | xargs)"
    if question "Les désactiver au prochain démarrage ? (SDDM : tu n'auras plus d'écran de connexion)"; then
        sort -u "$ETAT/services" | xargs sudo systemctl disable
    fi
fi
if [[ -s $ETAT/paquets ]]; then
    mapfile -t P < <(sort -u "$ETAT/paquets" | pacman -Qq - 2>/dev/null || true)
    if ((${#P[@]})); then
        echo "    Paquets ajoutés par l'installation : ${P[*]}"
        # sans --noconfirm : pacman montre la liste et refuse ce dont d'autres paquets dépendent
        if question "Les supprimer ? (pacman redemandera confirmation)"; then sudo pacman -Rs "${P[@]}" || echo "    ! suppression annulée : paquets gardés"; fi
    fi
fi
((ESSAI)) || mv "$ETAT" "$ETAT.desinstalle-$(date +%Y%m%d-%H%M%S)"
echo "    Terminé. Le dossier $RACINE peut être supprimé."
