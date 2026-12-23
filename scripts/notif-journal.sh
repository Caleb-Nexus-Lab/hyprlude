#!/usr/bin/env bash
# Lancé par swaync pour chaque notification (swaync/config.json → "scripts").
# Retient les applis qui ont envoyé des notifications, pour que le panneau
# Paramètres → Notifications puisse les lister (comme GNOME).
# Format : une ligne par appli, « nom<TAB>desktop-entry ».
# Toujours terminer avec succès : sinon swaync afficherait une notification d'erreur.
app=${SWAYNC_APP_NAME:-}
[ -n "$app" ] || exit 0
dir="${XDG_STATE_HOME:-$HOME/.local/state}/notifications"
file="$dir/applis.tsv"
mkdir -p "$dir" 2>/dev/null || exit 0
grep -qF -- "$app	" "$file" 2>/dev/null && exit 0
printf '%s\t%s\n' "$app" "${SWAYNC_DESKTOP_ENTRY:-}" >>"$file" 2>/dev/null
exit 0
