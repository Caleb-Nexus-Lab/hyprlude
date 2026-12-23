#!/usr/bin/env bash
# =============================================================================
# Fonds d'écran + couleurs du bureau (awww + matugen)
#
#   wallpaper.sh init          au démarrage : restaure le dernier fond + génère les couleurs
#   wallpaper.sh next          fond suivant (aléatoire) ; la palette suit selon RECOLOR_MIN_INTERVAL
#   wallpaper.sh next --color  fond suivant + palette forcée            (Super+W)
#   wallpaper.sh recolor       régénère la palette depuis le fond actuel (Super+Maj+W)
#   wallpaper.sh set <image>   applique une image précise (+ palette)
#   wallpaper.sh restore [écran] réaffiche le fond actuel (ex. sur un écran qui vient d'être branché)
#   wallpaper.sh loop          change de fond toutes les INTERVAL secondes (lancé par Hyprland)
#   wallpaper.sh anime <on|off|toggle|status>  fonds animés (vidéos de ANIM_DIR, mpvpaper)
#   wallpaper.sh preparer      choisit un premier fond et génère les couleurs, sans rien afficher (install.sh)
#   wallpaper.sh power         applique le fond selon l'alimentation (lancé par power-watch)
# =============================================================================

# --- Réglages ----------------------------------------------------------------
IMAGES=$(xdg-user-dir PICTURES 2>/dev/null); [ -n "$IMAGES" ] && [ "$IMAGES" != "$HOME" ] || IMAGES="$HOME/Images"
WALL_DIR="${WALLPAPER_DIR:-$IMAGES/Fonds}"
INTERVAL=300                 # secondes entre deux fonds (300 = 5 min)
RECOLOR_MIN_INTERVAL=0       # 0 = la palette suit chaque fond ; 3600 = au plus 1 fois/heure ;
                             # -1 = jamais automatiquement (seulement Super+W / Super+Maj+W)
MATUGEN_MODE=dark
MATUGEN_PREFER=saturation    # quelle couleur choisir quand l'image en propose plusieurs
TRANSITION_DURATION=2
TRANSITION_FPS=60
TRANSITIONS=(fade grow outer wipe wave)
AUTO=1                       # 0 = pas de changement automatique (la boucle attend)
ANIME=0                      # 1 = fonds animés : vidéos de ANIM_DIR (mpvpaper), à couper sur batterie
ANIM_DIR="$WALL_DIR/Animés"  # .mp4 .webm .mkv .mov .gif
# -----------------------------------------------------------------------------
# Les valeurs ci-dessus peuvent être remplacées par hypr/wallpaper.conf (base versionnée),
# puis par hypr/wallpaper.local.conf (réglages de CETTE machine, hors git, écrits par l'appli
# Paramètres et par « wallpaper.sh anime »)
# (écrit par l'appli Paramètres, panneau Apparence)
CONF="$HOME/hyprland-fr/hypr/wallpaper.conf"
CONF_LOCAL="$HOME/hyprland-fr/hypr/wallpaper.local.conf"
load_conf() { [ -f "$CONF" ] && . "$CONF"; [ -f "$CONF_LOCAL" ] && . "$CONF_LOCAL"; return 0; }
load_conf

STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/wallpaper"
CURRENT="$STATE_DIR/current"
LAST_RECOLOR="$STATE_DIR/last-recolor"
MATUGEN_CONFIG="$HOME/hyprland-fr/matugen/config.toml"
mkdir -p "$STATE_DIR"

log() { echo "[wallpaper] $*" >&2; }
CURRENT_ANIM="$STATE_DIR/current-anim"
FRAME="$STATE_DIR/image-video.jpg"     # image tirée de la vidéo : couleurs + écran de verrouillage

ensure_daemon() {
    awww query >/dev/null 2>&1 && return
    setsid -f awww-daemon >/dev/null 2>&1
    for _ in $(seq 50); do awww query >/dev/null 2>&1 && return; sleep 0.1; done
    log "awww-daemon ne répond pas"; return 1
}

list_images() {
    find -L "$WALL_DIR" -maxdepth 2 -type f \
        -not -path "$ANIM_DIR/*" \
        \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.webp' -o -iname '*.gif' \) 2>/dev/null
}

pick_random() {
    local cur; cur=$(cat "$CURRENT" 2>/dev/null)
    local imgs; imgs=$(list_images | grep -vxF "$cur")
    [ -z "$imgs" ] && imgs=$(list_images)
    [ -z "$imgs" ] && { log "aucune image dans $WALL_DIR"; return 1; }
    shuf -n1 <<<"$imgs"
}

show() {  # show <image> [transition]
    local img=$1 type=${2:-${TRANSITIONS[RANDOM % ${#TRANSITIONS[@]}]}}
    awww img "$img" --transition-type "$type" \
        --transition-duration "$TRANSITION_DURATION" --transition-fps "$TRANSITION_FPS" \
        --transition-pos "$(printf '0.%02d,0.%02d' $((RANDOM % 100)) $((RANDOM % 100)))" \
        || { log "awww n'a pas pu afficher $img"; return 1; }
    echo "$img" > "$CURRENT"
    ln -sfn "$img" "$STATE_DIR/fond-actuel"   # lu par hyprlock (fond de l'écran de verrouillage)
    # historique (consultable avec : tail ~/.local/state/wallpaper/history.log)
    echo "$(date '+%F %T')  $(basename "$img")" >> "$STATE_DIR/history.log"
    tail -n 200 "$STATE_DIR/history.log" > "$STATE_DIR/history.tmp" && mv "$STATE_DIR/history.tmp" "$STATE_DIR/history.log"
}

recolor() {  # recolor <image>
    matugen -c "$MATUGEN_CONFIG" -m "$MATUGEN_MODE" --prefer "$MATUGEN_PREFER" -q image "$1" \
        && date +%s > "$LAST_RECOLOR"
}

recolor_due() {
    [ "$RECOLOR_MIN_INTERVAL" -lt 0 ] && return 1
    local last; last=$(cat "$LAST_RECOLOR" 2>/dev/null || echo 0)
    [ $(( $(date +%s) - last )) -ge "$RECOLOR_MIN_INTERVAL" ]
}

# --- Fonds animés (mpvpaper) ---------------------------------------------------------
list_videos() {
    find -L "$ANIM_DIR" -maxdepth 1 -type f \( -iname '*.mp4' -o -iname '*.webm' -o -iname '*.mkv' \
        -o -iname '*.mov' -o -iname '*.gif' \) 2>/dev/null
}

# Sur batterie, pas de vidéo (le réglage ANIME est gardé : elle revient sur secteur).
# Secteur = un adaptateur (type Mains) branché ; pas d'adaptateur (VM, PC fixe) = secteur.
# WALLPAPER_ON_BATTERY=1 simule la batterie (tests).
on_battery() {
    [ -n "$WALLPAPER_ON_BATTERY" ] && { [ "$WALLPAPER_ON_BATTERY" = 1 ]; return; }
    local s found=0
    for s in /sys/class/power_supply/*; do
        [ "$(cat "$s/type" 2>/dev/null)" = Mains ] || continue
        found=1; [ "$(cat "$s/online" 2>/dev/null)" = 1 ] && return 1
    done
    [ "$found" = 1 ]
}

anim_ok() { [ "$ANIME" = 1 ] && command -v mpvpaper >/dev/null && [ -n "$(list_videos)" ] && ! on_battery; }

stop_video() { pkill -x mpvpaper 2>/dev/null; }

show_video() {  # show_video <vidéo>
    local v=$1
    # image de la vidéo (à 1 s) pour matugen et hyprlock
    ffmpeg -v error -y -ss 1 -i "$v" -frames:v 1 -q:v 2 "$FRAME" </dev/null || cp -f "$(cat "$CURRENT")" "$FRAME"
    stop_video
    # -p : pause quand le fond est caché (fenêtre plein écran) ; hwdec : décodage par le GPU
    local opts="no-audio loop hwdec=auto panscan=1.0 really-quiet"
    # VM : pas de décodage matériel (virgl ne transmet pas le décodeur vidéo) → décodage
    # logiciel allégé (~-30 % de CPU, image à peine moins fine)
    systemd-detect-virt -q --vm && opts+=" vd-lavc-skiploopfilter=all vd-lavc-fast"
    setsid -f mpvpaper -p -o "$opts" ALL "$v" >/dev/null 2>&1
    echo "$v" > "$CURRENT_ANIM"
    ln -sfn "$FRAME" "$STATE_DIR/fond-actuel"
    echo "$(date '+%F %T')  [animé] $(basename "$v")" >> "$STATE_DIR/history.log"
}

next_video() {  # next_video [--color]
    local cur; cur=$(cat "$CURRENT_ANIM" 2>/dev/null)
    local vids; vids=$(list_videos | grep -vxF "$cur"); [ -z "$vids" ] && vids=$(list_videos)
    show_video "$(shuf -n1 <<<"$vids")"
    if [ "$1" = "--color" ] || recolor_due; then recolor "$FRAME"; fi
}

set_conf() {  # set_conf CLÉ valeur : réglage de cette machine (wallpaper.local.conf, hors git)
    if grep -q "^$1=" "$CONF_LOCAL" 2>/dev/null; then sed -i "s/^$1=[^ ]*/$1=$2/" "$CONF_LOCAL"
    else echo "$1=$2" >> "$CONF_LOCAL"; fi
}

next() {  # next [--color]
    if anim_ok; then next_video "$1"; return; fi
    stop_video
    local img; img=$(pick_random) || return 1
    ensure_daemon || return 1
    show "$img"
    if [ "$1" = "--color" ] || recolor_due; then recolor "$img"; fi
}

case "$1" in
    init)
        ensure_daemon
        img=$(cat "$CURRENT" 2>/dev/null)
        vid=$(cat "$CURRENT_ANIM" 2>/dev/null)
        [ -f "$img" ] && show "$img" none          # image fixe dessous, même en mode animé
        if anim_ok; then
            if [ -f "$vid" ]; then show_video "$vid"; recolor "$FRAME"; else next_video --color; fi
        elif [ -f "$img" ]; then
            recolor "$img"
        else
            next --color
        fi ;;
    next)     next "$2" ;;
    recolor)  img=$(cat "$CURRENT" 2>/dev/null); [ -f "$img" ] && recolor "$img" ;;
    preparer) # install.sh, hors session : premier fond + palette, pour que tout ait ses couleurs au 1er démarrage
              img=$(cat "$CURRENT" 2>/dev/null); [ -f "$img" ] || img=$(pick_random) || exit 1
              echo "$img" > "$CURRENT"; ln -sfn "$img" "$STATE_DIR/fond-actuel"; recolor "$img" ;;
    restore)  img=$(cat "$CURRENT" 2>/dev/null); [ -f "$img" ] || exit 0
              ensure_daemon || exit 1
              awww img "$img" ${2:+--outputs "$2"} --transition-type fade --transition-duration 1 ;;
    set)      [ -f "$2" ] || { log "fichier introuvable : $2"; exit 1; }
              ensure_daemon && show "$(realpath "$2")" && recolor "$(realpath "$2")" ;;
    anime)
        case $2 in
            on)     want=1 ;;
            off)    want=0 ;;
            toggle) [ "$ANIME" = 1 ] && want=0 || want=1 ;;
            status) anim_ok && echo true || echo false; exit 0 ;;
            *)      echo "usage: $0 anime <on|off|toggle|status>" >&2; exit 1 ;;
        esac
        set_conf ANIME "$want"; ANIME=$want
        if [ "$want" = 1 ]; then
            if ! command -v mpvpaper >/dev/null; then
                notify-send -a "Fond d'écran" "Fond animé indisponible" "mpvpaper n'est pas installé"; exit 1
            elif [ -z "$(list_videos)" ]; then
                notify-send -a "Fond d'écran" "Aucune vidéo" "Mets des vidéos dans ${ANIM_DIR/#$HOME/\~}"; exit 1
            fi
            if on_battery; then
                notify-send -a "Fond d'écran" "Fond animé sur secteur" "Il démarrera quand le chargeur sera branché"; exit 0
            fi
            next_video --color
        else
            stop_video
            img=$(cat "$CURRENT" 2>/dev/null)
            [ -f "$img" ] && { ln -sfn "$img" "$STATE_DIR/fond-actuel"; recolor "$img"; }
        fi ;;
    power)   # après un changement d'alimentation : vidéo si permise, sinon image fixe
        if anim_ok; then
            pgrep -x mpvpaper >/dev/null || { vid=$(cat "$CURRENT_ANIM" 2>/dev/null)
                if [ -f "$vid" ]; then show_video "$vid"; recolor "$FRAME"; else next_video --color; fi; }
        elif pgrep -x mpvpaper >/dev/null; then
            stop_video
            img=$(cat "$CURRENT" 2>/dev/null)
            [ -f "$img" ] && { ln -sfn "$img" "$STATE_DIR/fond-actuel"; recolor "$img"; }
        fi ;;
    loop)
        # une seule boucle à la fois
        exec 9>"$STATE_DIR/loop.lock"; flock -n 9 || { log "boucle déjà lancée"; exit 0; }
        # « 9>&- » : les programmes lancés ne doivent pas hériter du verrou,
        # sinon un « sleep » orphelin bloquerait la boucle suivante
        while true; do
            load_conf
            if [ "$AUTO" = 0 ]; then sleep 60 9>&-; continue; fi
            sleep "$INTERVAL" 9>&-
            load_conf; [ "$AUTO" = 0 ] || next 9>&-
        done ;;
    *)  sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
