#!/usr/bin/env bash
# Module custom/micro de waybar : icône 󰍭 visible seulement quand le micro par défaut est coupé
# (touche « couper le micro », réglage qui survit au redémarrage : Teams n'entend plus rien
# sans que rien ne le signale). Ligne vide = module masqué par waybar.
# Réagit aux événements PipeWire (pactl subscribe) : changement de micro ou de muet.

etat() {
    local nom muet
    muet=$(pactl get-source-mute @DEFAULT_SOURCE@ 2>/dev/null)
    if [[ $muet == *yes* ]]; then
        nom=$(wpctl inspect @DEFAULT_AUDIO_SOURCE@ 2>/dev/null \
              | sed -n 's/.*node\.description = "\(.*\)"/\1/p' | head -1)
        printf '{"text":"󰍭","class":"muted","tooltip":"Micro coupé : %s\\n\\nClic : réactiver"}\n' \
            "${nom//\"/}"
    else
        echo '{"text":""}'
    fi
}

dernier=$(etat)
echo "$dernier"
# Un événement « source » ou « server » (micro par défaut changé) → nouvel état, sans doublon
pactl subscribe 2>/dev/null | grep --line-buffered -E "'change' on (source|server)" \
    | while read -r _; do
        nouveau=$(etat)
        [[ $nouveau != "$dernier" ]] && echo "$nouveau"
        dernier=$nouveau
    done
