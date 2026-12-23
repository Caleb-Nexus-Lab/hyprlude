#!/usr/bin/env bash
# Météo pour l'écran de verrouillage (wttr.in) : « 󰖗  3 °C · Pluie éparse à proximité ».
# Cache de 30 min dans ~/.cache/lock-weather.json, rafraîchi en arrière-plan (hyprlock
# n'attend jamais le réseau). Hors ligne : la dernière météo si elle a moins de 6 h, sinon rien.
# Ville : première ligne de perso/meteo. Pas de ville = pas de météo et aucune requête envoyée.
ville=${LOCK_WEATHER_CITY:-$(head -n1 "$HOME/hyprland-fr/perso/meteo" 2>/dev/null)}
[ -n "$ville" ] || exit 0
cache=${XDG_CACHE_HOME:-$HOME/.cache}/lock-weather.json
age() { echo $(( $(date +%s) - $(stat -c %Y "$cache" 2>/dev/null || echo 0) )); }

if [ "$(age)" -gt 1800 ]; then
    (
        tmp=$(mktemp "$cache.XXXX") || exit
        if curl -sfm 10 "https://wttr.in/${ville// /+}?format=j1&lang=fr" -o "$tmp" \
           && python3 -c 'import json,sys; json.load(open(sys.argv[1]))["current_condition"]' "$tmp" 2>/dev/null; then
            mv "$tmp" "$cache"
        else
            rm -f "$tmp"
        fi
    ) 9>&- >/dev/null 2>&1 &
fi
[ -f "$cache" ] && [ "$(age)" -lt 21600 ] || exit 0

python3 - "$cache" <<'PY'
import json, sys, datetime
d = json.load(open(sys.argv[1]))
c = d["current_condition"][0]
code = int(c["weatherCode"])
desc = (c.get("lang_fr") or c["weatherDesc"])[0]["value"].strip()

# Nuit : entre le coucher et le lever du soleil du jour
astro = d["weather"][0]["astronomy"][0]
def heure(s):
    return datetime.datetime.strptime(s, "%I:%M %p").time()
try:
    now = datetime.datetime.now().time()
    nuit = not (heure(astro["sunrise"]) <= now < heure(astro["sunset"]))
except (KeyError, ValueError):
    nuit = False

# Codes météo WWO → icônes Material (Nerd Font)
groupes = [
    ({113}, "\U000F0594" if nuit else "\U000F0599"),                       # dégagé
    ({116}, "\U000F0F31" if nuit else "\U000F0595"),                       # éclaircies
    ({119, 122}, "\U000F0590"),                                            # nuageux
    ({143, 248, 260}, "\U000F0591"),                                       # brouillard
    ({200, 386, 389, 392, 395}, "\U000F067E"),                             # orage
    ({227, 230, 323, 326, 329, 332, 335, 338, 368, 371}, "\U000F0598"),     # neige
    ({179, 182, 185, 281, 284, 311, 314, 317, 350, 362, 365, 374, 377}, "\U000F067F"),  # pluie et neige
    ({299, 302, 305, 308, 356, 359}, "\U000F0596"),                        # forte pluie
]
icone = next((i for codes, i in groupes if code in codes), "\U000F0597")   # pluie (défaut)
print(f"{icone}  {c['temp_C']} °C · {desc}")
PY
