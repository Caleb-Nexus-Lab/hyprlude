#!/usr/bin/env bash
# Salutation de l'écran de verrouillage : nom complet du compte (GECOS), sinon
# l'identifiant avec une majuscule. Dans un script : hyprlock interprète les accolades.
nom=$(getent passwd "$USER" | cut -d: -f5 | cut -d, -f1)
[ -n "$nom" ] || nom=${USER^}
h=$(date +%-H)
if [ "$h" -ge 5 ] && [ "$h" -lt 18 ]; then echo "Bonjour, $nom"; else echo "Bonsoir, $nom"; fi
