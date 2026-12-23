#!/usr/bin/env python3
"""Enregistre la disposition du clavier dans les réglages de l'appli (hypr/settings.json + .lua).
Usage : reglages-initiaux.py <disposition> [variante]   ex. « fr bepo », « be »"""
import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "settings"))
from common import SETTINGS  # noqa: E402

SETTINGS.values["input.kb_layout"] = sys.argv[1]
SETTINGS.values["input.kb_variant"] = sys.argv[2] if len(sys.argv) > 2 else ""
SETTINGS.save()
