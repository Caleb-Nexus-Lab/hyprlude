#!/usr/bin/env bash
# =============================================================================
# Captures d'écran : screenshot.sh [area|full]
#   area : sélection d'une zone à la souris (Super+Maj+S) — Échap pour annuler
#   full : écran entier
# La capture est copiée dans le presse-papier ET enregistrée dans le dossier Captures de tes images
# =============================================================================
images=$(xdg-user-dir PICTURES 2>/dev/null); [ -n "$images" ] && [ "$images" != "$HOME" ] || images="$HOME/Images"
dir="$images/Captures"
mkdir -p "$dir"
file="$dir/$(date '+%Y-%m-%d_%H-%M-%S').png"

case "${1:-area}" in
    area)
        pkill -x slurp && exit 0            # raccourci pressé deux fois = annuler
        geom=$(slurp -d -b '#00000066' -c '#ffffffcc' -w 2) || exit 0   # Échap -> on abandonne
        grim -g "$geom" "$file" ;;
    full)
        grim "$file" ;;
    *)  echo "usage: $0 [area|full]" >&2; exit 1 ;;
esac || { notify-send -a "Capture d'écran" -u critical "La capture a échoué"; exit 1; }

wl-copy --type image/png < "$file"

# Notification avec aperçu ; le bouton ouvre le dossier des captures
(
    action=$(notify-send -a "Capture d'écran" -i "$file" \
        -A "folder=Ouvrir le dossier" \
        "Capture enregistrée" \
        "Copiée dans le presse-papier"$'\n'"${file/#$HOME/\~}")
    [ "$action" = folder ] && thunar "$dir"
) &
