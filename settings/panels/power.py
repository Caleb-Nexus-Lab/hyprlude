"""Énergie : profil (économie / équilibré / performances) et état de la batterie."""
import glob
import os

from gi.repository import Adw, Gtk

from common import group, info_row, page, run, run_async, toast
from panels import Panel, RowList

PROFILES = [("power-saver", "Économie d'énergie", "Moins de chaleur et plus d'autonomie, mais plus lent",
             "power-profile-power-saver-symbolic"),
            ("balanced", "Équilibré", "Le bon choix la plupart du temps",
             "power-profile-balanced-symbolic"),
            ("performance", "Performances", "Plus rapide, mais chauffe et consomme plus",
             "power-profile-performance-symbolic")]
# Modes de charge (charge_types du pilote ; Long_Life = « conservation » de Lenovo)
CHARGE = [("Fast", "Rapide", "Recharge au plus vite"),
          ("Standard", "Standard", "Recharge normale, jusqu'à 100 %"),
          ("Long_Life", "Préserver la batterie",
           "Charge arrêtée vers 80 % : la batterie s'use moins, utile si le PC reste branché")]
STATES = {"charging": "En charge", "discharging": "Sur batterie", "fully-charged": "Chargée",
          "pending-charge": "Branché, charge en attente", "empty": "Vide"}


def battery():
    """Renvoie (dict upower, chemin sysfs) de la première batterie, ou (None, None)."""
    for dev in run(["upower", "-e"]).split():
        if "battery_" in dev:
            info = {}
            for line in run(["upower", "-i", dev]).splitlines():
                if ":" in line:
                    k, v = line.split(":", 1)
                    info[k.strip()] = v.strip()
            sysfs = next(iter(glob.glob("/sys/class/power_supply/BAT*")), None)
            return info, sysfs
    return None, None


class PowerPanel(Panel):
    id = "energie"
    title = "Énergie"
    icon = "battery-good-symbolic"

    def build(self):
        self.prof_group = group("Mode d'énergie")
        self.checks = {}
        first = None
        available = run(["powerprofilesctl", "list"])
        for pid, title, sub, icon in PROFILES:
            if pid not in available:
                continue
            row = Adw.ActionRow(title=title, subtitle=sub, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon))
            chk = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            if first:
                chk.set_group(first)
            first = first or chk
            chk.connect("toggled", lambda c, p=pid, t=title: c.get_active() and self.set_profile(p, t))
            row.add_suffix(chk)
            row.set_activatable_widget(chk)
            self.prof_group.add(row)
            self.checks[pid] = chk
        if not self.checks:
            self.prof_group.set_description("power-profiles-daemon n'est pas lancé")
        if "performance" not in available and self.checks:
            self.prof_group.set_description("« Performances » n'est pas proposé par ce matériel")

        self.bat_group = group("Batterie")
        self.bat_rows = RowList(self.bat_group)
        return page(self.prof_group, self.bat_group)

    def refresh(self):
        cur = run(["powerprofilesctl", "get"]).strip()
        self.updating = True
        if cur in self.checks:
            self.checks[cur].set_active(True)
        self.updating = False

        info, sysfs = battery()
        rows = []
        if not info:
            rows.append(Adw.ActionRow(title="Pas de batterie", subtitle="Ordinateur sur secteur"))
        else:
            pct = info.get("percentage", "?")
            state = STATES.get(info.get("state", ""), info.get("state", ""))
            row = Adw.ActionRow(title=f"{pct} · {state}")
            row.add_prefix(Gtk.Image(icon_name=info.get("icon-name", "battery-symbolic").strip("'"),
                                     pixel_size=24))
            lvl = Gtk.LevelBar(min_value=0, max_value=100, valign=Gtk.Align.CENTER, hexpand=True)
            try:
                lvl.set_value(float(pct.rstrip("%").replace(",", ".")))
            except ValueError:
                pass
            lvl.set_size_request(180, -1)
            row.add_suffix(lvl)
            rows.append(row)
            for key, label in (("time to empty", "Autonomie restante"),
                               ("time to full", "Charge complète dans")):
                if key in info:
                    rows.append(info_row(label, info[key]))
            if "capacity" in info:
                rows.append(info_row("Santé de la batterie", info["capacity"]))
            if sysfs:
                row = self.charge_row(os.path.join(sysfs, "charge_types"))
                if row:
                    rows.append(row)
        self.bat_rows.set(rows)

    def charge_row(self, path):
        """Menu « Mode de charge » (fichier charge_types : « [Fast] Standard Long_Life »)."""
        try:
            words = open(path).read().split()
        except OSError:
            return None
        modes = [w.strip("[]") for w in words]
        cur = next((w.strip("[]") for w in words if w.startswith("[")), None)
        choix = [c for c in CHARGE if c[0] in modes]
        if not choix:
            return None
        row = Adw.ComboRow(title="Mode de charge", model=Gtk.StringList.new([c[1] for c in choix]))
        ids = [c[0] for c in choix]
        if cur in ids:
            row.set_selected(ids.index(cur))
            row.set_subtitle(choix[ids.index(cur)][2])
        if not os.access(path, os.W_OK):
            row.set_sensitive(False)
            row.set_subtitle("Non modifiable sans les droits administrateur")
            return row
        row.connect("notify::selected", lambda r, _p: self.set_charge(r, choix, path))
        return row

    def set_charge(self, row, choix, path):
        mode, nom, sous_titre = choix[row.get_selected()]
        try:
            with open(path, "w") as f:
                f.write(mode)
        except OSError as e:
            toast(self.bat_group, f"Changement refusé ({e.strerror})")
            return
        row.set_subtitle(sous_titre)
        toast(self.bat_group, f"Mode de charge : {nom}")

    def set_profile(self, pid, title):
        if getattr(self, "updating", False):
            return
        run_async(["powerprofilesctl", "set", pid],
                  lambda success: toast(self.prof_group, f"Mode : {title}" if success
                                        else "Changement refusé"), check=True)
