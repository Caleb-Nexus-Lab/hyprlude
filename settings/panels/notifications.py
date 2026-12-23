"""Notifications : ne pas déranger, durée d'affichage, position des bulles, et réglage
par application (afficher / centre de contrôle seulement / bloquer).

Tout est écrit dans swaync/config.json (versionné), puis « swaync-client -R » recharge.
La liste des applis vient de ~/.local/state/notifications/applis.tsv, tenu par
scripts/notif-journal.sh (lancé par swaync à chaque notification)."""
import json
import os
import re

from gi.repository import Adw, Gio, Gtk

from common import RACINE, combo_row, group, page, run, scale_row, switch_row, toast
from panels import Panel, RowList

CONFIG = os.path.join(RACINE, "swaync", "config.json")
JOURNAL = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
                       "notifications", "applis.tsv")

# (positionX, positionY, libellé) — pas de positions en bas : swaync n'a pas de marge
# pour les bulles, elles y sont collées au bord de l'écran et coupées.
POSITIONS = [("right", "top", "En haut à droite"), ("center", "top", "En haut au centre"),
             ("left", "top", "En haut à gauche")]
# état swaync, libellé, explication
STATES = [("enabled", "Afficher", ""),
          ("muted", "Centre seulement", "pas de bulle, reste dans le centre de contrôle"),
          ("ignored", "Bloquer", "aucune trace")]
PREFIX = "appli: "        # clés de notification-visibility gérées par ce panneau


def load():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def save(cfg):
    tmp = CONFIG + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, CONFIG)       # CONFIG est dans le dépôt (pas un lien) : remplacement sûr
    run(["swaync-client", "-R", "-sw"])


def journal():
    """[(nom, desktop-entry)] des applis ayant déjà notifié, dans l'ordre d'arrivée."""
    apps = []
    try:
        with open(JOURNAL) as f:
            for line in f:
                name, _, entry = line.rstrip("\n").partition("\t")
                if name and name not in (a for a, _ in apps):
                    apps.append((name, entry))
    except OSError:
        pass
    return apps


def app_icon(name, entry):
    """Icône de l'appli, via son fichier .desktop si on le trouve."""
    for cand in filter(None, (entry, entry.lower(), name.lower().replace(" ", "-"))):
        try:
            info = Gio.DesktopAppInfo.new(cand + ".desktop")
        except TypeError:
            info = None
        if info and info.get_icon():
            return info.get_icon()
    return Gio.ThemedIcon.new("preferences-system-notifications-symbolic")


class NotificationsPanel(Panel):
    id = "notifications"
    title = "Notifications"
    icon = "preferences-system-notifications-symbolic"

    def build(self):
        self.updating = False
        cfg = load()

        self.dnd = switch_row("Ne pas déranger",
                              "Masque les bulles ; les notifications restent dans le centre de contrôle",
                              False, self.set_dnd)
        timeout = int(cfg.get("timeout", 8))
        self.duration = scale_row("Durée d'affichage", "En secondes (les urgentes restent jusqu'à leur fermeture)",
                                  2, 30, 1, timeout, self.set_timeout, marks=[8])
        cur = (cfg.get("positionX", "right"), cfg.get("positionY", "top"))
        idx = next((i for i, p in enumerate(POSITIONS) if p[:2] == cur), 0)
        self.position = combo_row("Position des bulles", "Le centre de contrôle reste en haut à droite",
                                  [p[2] for p in POSITIONS], idx, self.set_position)
        general = group("Général")
        for r in (self.dnd, self.duration, self.position):
            general.add(r)

        self.apps_group = group("Applications",
                                "Les applis apparaissent ici après leur première notification.")
        self.app_rows = RowList(self.apps_group)
        return page(general, self.apps_group)

    def refresh(self):
        self.updating = True
        self.dnd.set_active(run(["swaync-client", "-D", "-sw"]).strip() == "true")
        self.updating = False

        cfg = load()
        vis = cfg.get("notification-visibility", {})
        names = [a for a in journal()]
        # applis réglées mais absentes du journal (autre machine, journal effacé)
        for key, rule in vis.items():
            if key.startswith(PREFIX) and key[len(PREFIX):] not in (n for n, _ in names):
                names.append((key[len(PREFIX):], ""))
        rows = []
        for name, entry in sorted(names, key=lambda a: a[0].lower()):
            state = vis.get(PREFIX + name, {}).get("state", "enabled")
            idx = next((i for i, s in enumerate(STATES) if s[0] == state), 0)
            row = combo_row(name, STATES[idx][2], [s[1] for s in STATES], idx,
                            lambda i, n=name: self.set_app(n, i))
            row.connect("notify::selected",
                        lambda r, _p: r.set_subtitle(STATES[r.get_selected()][2]))
            row.add_prefix(Gtk.Image(gicon=app_icon(name, entry), pixel_size=32))
            rows.append(row)
        if not rows:
            rows.append(Adw.ActionRow(title="Aucune notification reçue pour l'instant"))
        self.app_rows.set(rows)

    # --- réglages ---------------------------------------------------------------
    def set_dnd(self, on):
        if not self.updating:
            run(["swaync-client", "-dn" if on else "-df", "-sw"])

    def set_timeout(self, value):
        cfg = load()
        cfg["timeout"] = int(value)
        cfg["timeout-low"] = max(2, int(value) // 2)
        save(cfg)

    def set_position(self, i):
        x, y, label = POSITIONS[i]
        cfg = load()
        cfg["positionX"], cfg["positionY"] = x, y
        # positionX/Y déplacent aussi le centre de contrôle : on le garde à sa place
        cfg.setdefault("control-center-positionX", "right")
        cfg.setdefault("control-center-positionY", "top")
        save(cfg)
        toast(self.apps_group, f"Bulles : {label.lower()}")

    def set_app(self, name, i):
        state = STATES[i][0]
        cfg = load()
        vis = cfg.get("notification-visibility", {})
        vis.pop(PREFIX + name, None)
        if state != "enabled":
            vis[PREFIX + name] = {"state": state, "app-name": "^" + re.escape(name) + "$"}
        if vis:
            cfg["notification-visibility"] = vis
        else:
            cfg.pop("notification-visibility", None)
        save(cfg)
