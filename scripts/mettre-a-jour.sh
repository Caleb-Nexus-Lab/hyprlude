#!/usr/bin/env bash
# Met à jour hyprland-fr (pas le système : pour cela, « sudo pacman -Syu »).
# Tes réglages sont gardés : appli Paramètres, dossier perso/, barre et notifications.
set -euo pipefail
cd "$(dirname "$(realpath "$0")")/.."
if [[ -n $(git status --porcelain --untracked-files=no) ]]; then
    echo "Des fichiers du dépôt ont été modifiés à la main :"; git status --short --untracked-files=no
    echo "Déplace ces réglages dans perso/ (voir perso/LISEZMOI.md), puis : git restore <fichier>"; exit 1
fi
avant=$(git rev-parse HEAD)
git pull --ff-only
[[ $avant == "$(git rev-parse HEAD)" ]] && { echo "Déjà à jour."; exit 0; }
echo; git log --format='  • %s' "$avant"..HEAD
exec ./install.sh --maj
