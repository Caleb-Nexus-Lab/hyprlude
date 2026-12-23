"""Panneaux de l'appli Paramètres (dans l'ordre de la barre latérale)."""
from gi.repository import Gtk


class Panel:
    id = ""
    title = ""
    icon = "preferences-system-symbolic"

    def build(self) -> Gtk.Widget:
        raise NotImplementedError

    def refresh(self):
        """Appelé à chaque affichage du panneau."""


class RowList:
    """Lignes d'un Adw.PreferencesGroup qu'on remplace en bloc à chaque mise à jour."""

    def __init__(self, group):
        self.group = group
        self.rows = []

    def set(self, rows):
        for r in self.rows:
            self.group.remove(r)
        self.rows = list(rows)
        for r in self.rows:
            self.group.add(r)


from .network import NetworkPanel        # noqa: E402
from .bluetooth import BluetoothPanel    # noqa: E402
from .sound import SoundPanel            # noqa: E402
from .notifications import NotificationsPanel  # noqa: E402
from .displays import DisplaysPanel      # noqa: E402
from .appearance import AppearancePanel  # noqa: E402
from .input import InputPanel            # noqa: E402
from .power import PowerPanel            # noqa: E402
from .datetime import DateTimePanel      # noqa: E402
from .apps import AppsPanel              # noqa: E402
from .shortcuts import ShortcutsPanel    # noqa: E402
from .about import AboutPanel            # noqa: E402

PANELS = [NetworkPanel, BluetoothPanel, SoundPanel, NotificationsPanel, DisplaysPanel, AppearancePanel,
          InputPanel, PowerPanel, DateTimePanel, AppsPanel, ShortcutsPanel, AboutPanel]
