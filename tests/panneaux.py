#!/usr/bin/env python3
"""Dans la session (ou la VM) : construit chaque panneau de l'appli Paramètres et la fenêtre
principale, et signale ceux qui plantent. Code de sortie 1 s'il y en a."""
import os
import sys
import traceback

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "settings"))
from gi.repository import Adw, GLib  # noqa: E402

from main import Window  # noqa: E402

echecs = []


def activer(app):
    fen = Window(app)
    fen.present()
    for nom in fen.panels:
        try:
            fen.show(nom)
            print("ok   ", nom)
        except Exception:
            echecs.append(nom)
            print("ECHEC", nom)
            traceback.print_exc()
    GLib.timeout_add(1500, app.quit)


app = Adw.Application(application_id="dev.hyprlandfr.Test")
app.connect("activate", activer)
app.run([])
sys.exit(bool(echecs))
