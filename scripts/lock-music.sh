#!/usr/bin/env python3
"""Carte musique de l'écran de verrouillage (hyprlock), via playerctl (MPRIS).

  lock-music.sh pochette      chemin de la pochette (image transparente si rien ne joue)
  lock-music.sh titre         titre (gras)            ┐
  lock-music.sh sous-titre    artiste · album         │ vides si rien ne joue :
  lock-music.sh precedent     icône ⏮                │ la carte disparaît
  lock-music.sh lecture       icône ⏯ selon l'état    │
  lock-music.sh suivant       icône ⏭                ┘
  lock-music.sh action <previous|play-pause|next>   (clic sur un bouton, même lecteur)

Lecteur choisi : le premier qui joue, sinon le premier en pause. Pochettes distantes
(Spotify…) téléchargées une fois dans ~/.cache/lock-music/.
"""
import hashlib, html, os, subprocess, sys, urllib.parse

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "lock-music")
VIDE = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "hypr", "vide.png")


def pc(*args):
    try:
        return subprocess.run(["playerctl", *args], capture_output=True, text=True, timeout=2).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def lecteur():
    """(nom, état) du lecteur à afficher, ou (None, None)."""
    joueurs = [p for p in pc("-l").splitlines() if p]
    etats = {p: pc("-p", p, "status") for p in joueurs}
    for voulu in ("Playing", "Paused"):
        for p in joueurs:
            if etats[p] == voulu and pc("-p", p, "metadata", "xesam:title"):
                return p, voulu
    return None, None


def court(t, n):
    return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def image_vide():
    return VIDE   # PNG 8×8 transparent versionné (hyprlock en a besoin dès le démarrage)


def pochette(p):
    url = pc("-p", p, "metadata", "mpris:artUrl")
    if url.startswith("file://"):
        chemin = urllib.parse.unquote(url[7:])
        return chemin if os.path.exists(chemin) else image_vide()
    if url.startswith(("http://", "https://")):
        os.makedirs(CACHE, exist_ok=True)
        chemin = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest()[:16] + ".jpg")
        if os.path.exists(chemin):
            return chemin
        # téléchargement en arrière-plan : affiché au rafraîchissement suivant
        subprocess.Popen(["sh", "-c", 'curl -sfm 8 "$0" -o "$1.part" && mv "$1.part" "$1"', url, chemin],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, close_fds=True)
    return image_vide()


def main():
    champ = sys.argv[1] if len(sys.argv) > 1 else ""
    p, etat = lecteur()
    if champ == "action":
        if p and len(sys.argv) > 2 and sys.argv[2] in ("previous", "play-pause", "next"):
            pc("-p", p, sys.argv[2])
        return
    if champ == "pochette":
        print(pochette(p) if p else image_vide())
        return
    if not p:
        print("")
        return
    if champ == "titre":
        t = court(pc("-p", p, "metadata", "xesam:title"), 42)
        print(f"<b>{html.escape(t, quote=False)}</b>")
    elif champ == "sous-titre":
        artiste = pc("-p", p, "metadata", "--format", "{{artist}}")
        album = pc("-p", p, "metadata", "xesam:album")
        print(html.escape(court(" · ".join(x for x in (artiste, album) if x), 56), quote=False))
    elif champ == "precedent":
        print("\U000F04AE")                                          # 󰒮
    elif champ == "lecture":
        print("\U000F03E4" if etat == "Playing" else "\U000F040A")   # 󰏤 pause / 󰐊 lecture
    elif champ == "suivant":
        print("\U000F04AD")                                          # 󰒭


main()
