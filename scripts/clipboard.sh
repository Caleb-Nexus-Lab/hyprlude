#!/usr/bin/env bash
# =============================================================================
# Historique du presse-papier (Super+V) — texte ET images, avec miniatures
# Enregistrement : wl-paste --watch cliphist store (lancé au démarrage de Hyprland)
#
#   clipboard.sh          ouvre l'historique, l'élément choisi est recopié
#   clipboard.sh delete   ouvre l'historique, l'élément choisi est supprimé
#   clipboard.sh wipe     vide tout l'historique
# =============================================================================

THUMBS="${XDG_RUNTIME_DIR:-/tmp}/cliphist-thumbs"
mkdir -p "$THUMBS"

notify() { notify-send -a "Presse-papier" -i edit-paste "$@" 2>/dev/null; }

# Construit les lignes du menu. L'identifiant cliphist est gardé en tête du
# texte affiché pour pouvoir retrouver l'élément quel que soit ce que renvoie wofi.
build_menu() {
    cliphist list | while IFS=$'\t' read -r id preview; do
        if [[ $preview =~ ^\[\[\ binary\ data\ (.+)\ (png|jpeg|jpg|webp|bmp|gif)\ ([0-9]+x[0-9]+)\ \]\]$ ]]; then
            size=${BASH_REMATCH[1]} fmt=${BASH_REMATCH[2]} dims=${BASH_REMATCH[3]}
            thumb="$THUMBS/$id.png"
            if [ ! -s "$thumb" ]; then
                raw="$THUMBS/$id.raw.$fmt"
                printf '%s\t%s\n' "$id" "$preview" | cliphist decode > "$raw" 2>/dev/null
                # vraie miniature (rapide à afficher) ; sinon l'image d'origine
                ffmpegthumbnailer -i "$raw" -o "$thumb" -s 192 -c png >/dev/null 2>&1 || cp "$raw" "$thumb"
                rm -f "$raw"
            fi
            printf 'img:%s:text:%s  󰋩  Image %s · %s\n' "$thumb" "$id" "$dims" "$size"
        else
            # une ligne par élément : retours à la ligne remplacés, longueur limitée
            printf '%s  %s\n' "$id" "$(tr '\n\t' '  ' <<<"$preview" | cut -c1-90)"
        fi
    done
}

# Récupère l'identifiant depuis la ligne renvoyée par wofi
selected_id() { sed -E 's/^img:.*:text://; s/^([0-9]+).*/\1/'; }

pick() {  # pick <titre>
    build_menu | wofi --dmenu --allow-images --prompt "$1" --cache-file /dev/null \
        --width 640 --height 520 --insensitive \
        --define image_size=96 --define dmenu-parse_action=false 2>/dev/null
}

case "${1:-copy}" in
    copy)
        choice=$(pick "Presse-papier") || exit 0
        id=$(selected_id <<<"$choice")
        [ -z "$id" ] && exit 0
        cliphist list | grep -m1 "^$id"$'\t' | cliphist decode | wl-copy
        ;;
    delete)
        choice=$(pick "Supprimer de l'historique") || exit 0
        id=$(selected_id <<<"$choice")
        [ -z "$id" ] && exit 0
        cliphist list | grep -m1 "^$id"$'\t' | cliphist delete
        rm -f "$THUMBS/$id".*
        notify "Élément supprimé de l'historique"
        ;;
    wipe)
        cliphist wipe && rm -f "$THUMBS"/*
        notify "Historique du presse-papier vidé"
        ;;
    *)  sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
