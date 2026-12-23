#!/usr/bin/env bash
# Relance swayosd-server (il ne relit pas son style quand matugen change les couleurs).
# Détaché : matugen n'attend pas, et le verrou flock de wallpaper.sh (fd 9) n'est pas hérité.
pgrep -x swayosd-server >/dev/null || exit 0     # pas lancé (ex. avant le démarrage du bureau)
pkill -x swayosd-server
for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -x swayosd-server >/dev/null || break; sleep 0.1; done
setsid -f swayosd-server >/dev/null 2>&1 9>&- </dev/null
