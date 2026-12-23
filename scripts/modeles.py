#!/usr/bin/env python3
"""Crée ou met à jour les fichiers que l'appli Paramètres (ou toi) peut modifier.

Le dépôt contient « config.modele.jsonc », le bureau lit « config.jsonc » (hors git). À une mise
à jour du modèle, tes changements sont gardés : fusion à trois entre ta copie, l'ancien modèle
(.modeles-installes/) et le nouveau. En cas de conflit, ta copie reste telle quelle et le nouveau
modèle est posé à côté, en « .nouveau »."""
import json
import os
import subprocess

RACINE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
FICHIERS = {"waybar/config.modele.jsonc": "waybar/config.jsonc",
            "swaync/config.modele.json": "swaync/config.json",
            "gtk/settings.modele.ini": "gtk/settings.ini"}


def adapter(modele, texte):
    """Ce qui dépend de la machine : nom du rétroéclairage (intel_backlight, amdgpu_bl1…)."""
    if not modele.startswith("swaync/"):
        return texte
    try:
        ecrans = sorted(os.listdir("/sys/class/backlight"))
    except OSError:
        ecrans = []
    conf = json.loads(texte)
    if ecrans:
        conf["widget-config"]["backlight"]["device"] = ecrans[0]
    else:                                   # PC fixe, VM : pas de curseur de luminosité
        conf["widgets"].remove("backlight")
        del conf["widget-config"]["backlight"]
    return json.dumps(conf, indent=2, ensure_ascii=False) + "\n"


def lire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)


for modele, cible in FICHIERS.items():
    nouveau = adapter(modele, lire(os.path.join(RACINE, modele)))
    chemin = os.path.join(RACINE, cible)
    base = os.path.join(RACINE, ".modeles-installes", cible)
    actuel, ancien = lire(chemin), lire(base)
    if ancien == nouveau and actuel is not None:
        continue                                        # modèle inchangé
    if actuel is None or actuel == ancien:
        ecrire(chemin, nouveau)
        print(f"    {cible} : à jour")
    elif actuel != nouveau:
        fusion = None
        if ancien is not None:
            ecrire(base + ".tmp", nouveau)
            r = subprocess.run(["git", "merge-file", "-p", chemin, base, base + ".tmp"],
                               capture_output=True, text=True)
            os.remove(base + ".tmp")
            fusion = r.stdout if r.returncode == 0 else None
        if fusion is not None:
            ecrire(chemin, fusion)
            print(f"    {cible} : à jour, tes changements sont gardés")
        else:
            ecrire(chemin + ".nouveau", nouveau)
            print(f"    ! {cible} : gardé tel quel ; nouvelle version dans {cible}.nouveau")
    ecrire(base, nouveau)
