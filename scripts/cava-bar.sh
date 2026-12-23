#!/usr/bin/env bash
# Visualiseur audio pour waybar (module custom/cava, sortie continue).
# cava lit le son en cours (PipeWire) et sort 12 niveaux 0-7 par image ; on les traduit
# en barres ▁▂▃▄▅▆▇█. Silence → ligne vide → waybar masque le module.
command -v cava >/dev/null || exit 0

conf="${XDG_RUNTIME_DIR:-/tmp}/cava-waybar.conf"
cat >"$conf" <<'EOF'
[general]
bars = 12
framerate = 30
sleep_timer = 1
[input]
method = pipewire
source = auto
[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 7
bar_delimiter = 59
frame_delimiter = 10
[smoothing]
noise_reduction = 66
EOF

# « ; » sépare les barres, une ligne par image. Seules les lignes de niveaux passent : cava écrit
# parfois une séquence de contrôle (« ␛]…cava␇ ») que
# waybar affichait telle quelle, figée. Si cava s'arrête, on vide le module et on le relance.
trap 'echo; exit 0' TERM INT
while :; do
    cava -p "$conf" 2>/dev/null | stdbuf -oL sed -u \
        -e '/^[0-7;]*$/!d' -e 's/;$//' -e 's/^\(0;\)*0$//' \
        -e 's/;//g' -e 'y/01234567/▁▂▃▄▅▆▇█/'
    echo
    sleep 2
done
