#!/usr/bin/env python3
"""Petite fenêtre de saisie (GTK4 + libadwaita) pour vpn-menu.sh : titre, explication, un champ.

    vpn-secret.py <titre> <explication> [--masque]

Affiche la valeur saisie sur la sortie standard (code 0), rien et code 1 si annulé.
wofi ne convient pas ici : son texte d'aide disparaît dès que le champ a le focus.
Fenêtre flottante et centrée : règle « flottante-saisie-vpn » de hyprland.lua (classe dev.hyprlandfr.vpn-secret).
"""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

titre, explication = sys.argv[1], sys.argv[2]
masque = "--masque" in sys.argv[3:]
resultat = None


def activer(app):
    fen = Adw.ApplicationWindow(application=app, title=titre, default_width=440, resizable=False)

    boite = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14,
                    margin_top=22, margin_bottom=22, margin_start=22, margin_end=22)
    entete = Gtk.Label(label=titre, xalign=0, css_classes=["title-2"])
    texte = Gtk.Label(label=explication, xalign=0, wrap=True, css_classes=["dim-label"])

    liste = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
    ligne = (Adw.PasswordEntryRow if masque else Adw.EntryRow)(title="Mot de passe" if masque else "Code")
    liste.append(ligne)

    boutons = Gtk.Box(spacing=10, halign=Gtk.Align.END, margin_top=6)
    annuler = Gtk.Button(label="Annuler")
    valider = Gtk.Button(label="Se connecter", css_classes=["suggested-action"])
    boutons.append(annuler)
    boutons.append(valider)

    for w in (entete, texte, liste, boutons):
        boite.append(w)
    fen.set_content(boite)

    def ok(*_):
        global resultat
        if ligne.get_text():
            resultat = ligne.get_text()
            fen.close()

    ligne.connect("entry-activated", ok)          # Entrée dans le champ
    valider.connect("clicked", ok)
    annuler.connect("clicked", lambda *_: fen.close())
    echap = Gtk.ShortcutController()
    echap.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string("Escape"),
                                    action=Gtk.CallbackAction.new(lambda *_: fen.close() or True)))
    fen.add_controller(echap)

    fen.present()
    ligne.grab_focus()


app = Adw.Application(application_id="dev.hyprlandfr.vpn-secret")
app.connect("activate", activer)
app.run([])
if resultat is None:
    sys.exit(1)
print(resultat)
