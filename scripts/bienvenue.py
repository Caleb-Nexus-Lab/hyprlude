#!/usr/bin/env python3
"""Fenêtre d'accueil : les raccourcis à connaître pour ne pas rester bloqué.
Les touches affichées sont lues dans Hyprland : elles suivent les changements faits dans
Paramètres → Raccourcis clavier."""
import os
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

RACINE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "settings"))
from common import charger_css, hyprctl_json, taille_fenetre  # noqa: E402
from panels.shortcuts import bind_parts, keycaps  # noqa: E402

# (description du raccourci dans hyprland.lua, explication affichée)
ESSENTIELS = [
    ("Pour commencer", [
        ("Lanceur d'applications", "Chercher et ouvrir une application"),
        ("Ouvrir un terminal", "Ouvrir un terminal"),
        ("Gestionnaire de fichiers", "Ouvrir ses fichiers"),
        ("Paramètres", "Wi-Fi, écrans, son, apparence, clavier…"),
    ]),
    ("Les fenêtres", [
        ("Fermer la fenêtre", "Fermer la fenêtre"),
        ("Fenêtre de droite", "Passer à la fenêtre de droite (ou de gauche avec ←)"),
        ("Fenêtre flottante / en mosaïque", "Détacher la fenêtre de la mosaïque, ou l'y remettre"),
        ("Déplacer la fenêtre (glisser)", "Déplacer une fenêtre à la souris"),
        ("Bureau du dessous", "Bureau suivant (précédent avec ↑)"),
    ]),
    ("Au quotidien", [
        ("Fond d'écran suivant", "Changer de fond : les couleurs du bureau suivent"),
        ("Capture d'une zone de l'écran", "Capturer une partie de l'écran"),
        ("Historique du presse-papier", "Retrouver ce qui a été copié"),
        ("Verrouiller l'écran", "Verrouiller"),
        ("Se déconnecter", "Se déconnecter (et revenir à ton ancien bureau)"),
        ("Aide : les raccourcis essentiels", "Revoir cette fenêtre"),
    ]),
]


def activer(app):
    charger_css()
    binds = {b.get("description"): b for b in hyprctl_json("binds") or []}
    fen = Adw.ApplicationWindow(application=app, title="Bienvenue")
    fen.set_default_size(*taille_fenetre(680, 780))
    page = Adw.PreferencesPage()

    tete = Adw.PreferencesGroup()
    tete.add(Gtk.Label(label="Bienvenue sur Hyprland", css_classes=["title-1"], margin_bottom=8))
    tete.add(Gtk.Label(label="Les fenêtres se rangent toutes seules, et presque tout se fait au clavier "
                             "avec la touche Super (celle avec le logo Windows).",
                       wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label"]))
    page.add(tete)

    for titre, lignes in ESSENTIELS:
        g = Adw.PreferencesGroup(title=titre)
        for desc, texte in lignes:
            b = binds.get(desc)
            if not b:                   # raccourci désactivé par l'utilisateur
                continue
            row = Adw.ActionRow(title=texte)
            row.add_suffix(keycaps(bind_parts(b["modmask"], b["key"], b.get("keycode", 0))))
            g.add(row)
        page.add(g)

    vue = Adw.ToolbarView(content=page)
    vue.add_top_bar(Adw.HeaderBar())
    bas = Gtk.Box(spacing=10, halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=12)
    regl = Gtk.Button(label="Ouvrir les Paramètres", css_classes=["pill"])
    regl.connect("clicked", lambda *_: (subprocess.Popen([os.path.join(RACINE, "scripts", "settings.sh")],
                                                         start_new_session=True), fen.close()))
    fini = Gtk.Button(label="C'est parti", css_classes=["pill", "suggested-action"])
    fini.connect("clicked", lambda *_: fen.close())
    bas.append(regl)
    bas.append(fini)
    vue.add_bottom_bar(bas)
    fen.set_content(vue)

    touches = Gtk.EventControllerKey()
    touches.connect("key-pressed", lambda _c, k, *_: k == Gdk.KEY_Escape and (fen.close() or True))
    fen.add_controller(touches)
    fen.present()
    fini.grab_focus()


app = Adw.Application(application_id="dev.hyprlude.Bienvenue")
app.connect("activate", activer)
sys.exit(app.run([]))
