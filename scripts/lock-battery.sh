#!/usr/bin/env bash
# Batterie pour l'écran de verrouillage : icône selon le niveau (paliers de 10 %),
# éclair en charge, rouge (couleur matugen $red) sous 20 %. Rien sans batterie.
# Test : LOCK_BATTERY_TEST="8 Discharging" lock-battery.sh
if [ -n "$LOCK_BATTERY_TEST" ]; then
    read -r n s <<<"$LOCK_BATTERY_TEST"
else
    bat=$(ls -d /sys/class/power_supply/BAT* 2>/dev/null | head -1)
    [ -n "$bat" ] || exit 0
    n=$(<"$bat/capacity"); s=$(<"$bat/status")
fi
if [ "$s" = Charging ]; then
    icone=$'\U000F0084'                       # 󰂄
elif [ "$n" -ge 95 ]; then
    icone=$'\U000F0079'                       # 󰁹 pleine
else
    p=$(( (n + 5) / 10 )); [ "$p" -lt 1 ] && p=1
    icone=$(printf "\\U$(printf '%08X' $((0xF007A + p - 1)))")   # 󰁺 (10 %) … 󰂂 (90 %)
fi
texte="$icone  $n %"
if [ "$s" != Charging ] && [ "$n" -lt 20 ]; then
    rouge=$(sed -n 's/^\$red *= *rgb(\([0-9a-fA-F]*\)).*/\1/p' ~/.config/hypr/hyprlock-colors.conf)
    texte="<span foreground=\"#${rouge:-ff5555}\">$texte</span>"
fi
echo "$texte"
