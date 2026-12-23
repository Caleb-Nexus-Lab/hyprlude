#!/usr/bin/env python3
"""Citation du jour pour l'écran de verrouillage (hyprlock), tirée de hypr/citations.txt.

Même citation toute la journée ; ordre mélangé une fois pour toutes, parcouru en
entier avant de recommencer (pas de répétition avant d'avoir tout vu). Les longues sont coupées en deux lignes équilibrées.
Test : LOCK_QUOTE_DATE=2026-12-01 lock-quote.sh
"""
import datetime, html, os, pathlib, random

fichier = pathlib.Path(__file__).resolve().parent.parent / "hypr" / "citations.txt"
lignes = [l.split("|", 1) for l in fichier.read_text().splitlines()
          if l.strip() and not l.startswith("#") and "|" in l]
if not lignes:
    raise SystemExit
jour = os.environ.get("LOCK_QUOTE_DATE")
jour = datetime.date.fromisoformat(jour) if jour else datetime.date.today()
ordre = list(range(len(lignes)))
random.Random(1789).shuffle(ordre)
texte, auteur = lignes[ordre[jour.toordinal() % len(lignes)]]

def couper(t):
    """Deux lignes de longueurs proches, coupées sur une espace."""
    if len(t) <= 60:
        return [t]
    espaces = [i for i, c in enumerate(t) if c == " "]
    i = min(espaces, key=lambda i: abs(i - len(t) / 2))
    return [t[:i], t[i + 1:]]

lignes_texte = [html.escape(l, quote=False) for l in couper(texte.strip())]
lignes_texte[0] = "« " + lignes_texte[0]
lignes_texte[-1] += " »"
print("<i>" + "\n".join(lignes_texte) + "</i>")
print(f'<span size="smaller">— {html.escape(auteur.strip(), quote=False)}</span>')
