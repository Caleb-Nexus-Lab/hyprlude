"""Date et heure : heure automatique (NTP), fuseau horaire, horloge de la barre, langue.

Le fuseau et l'heure automatique passent par timedatectl : l'agent polkit demande le
mot de passe administrateur (règle « auth_admin_keep » de systemd).
L'horloge de la barre est réglée dans waybar/config.jsonc (ligne « format » du module
clock, « interval » ajouté pour les secondes), puis waybar est rechargé (SIGUSR2)."""
import os
import re

from gi.repository import Adw, GLib, Gtk

from common import RACINE, group, info_row, page, run, run_async, switch_row, toast
from panels import Panel

WAYBAR = os.path.join(RACINE, "waybar", "config.jsonc")
LANGUES = {"fr": "Français", "en": "Anglais", "de": "Allemand", "es": "Espagnol",
           "it": "Italien", "pt": "Portugais", "nl": "Néerlandais", "C": "Aucune (C)"}


def timedate():
    info = {}
    for line in run(["timedatectl", "show"]).splitlines():
        k, _, v = line.partition("=")
        info[k] = v
    return info


# --- horloge de waybar ------------------------------------------------------------
def clock_block(text):
    """(début, fin) du bloc « "clock": { … } » dans config.jsonc."""
    m = re.search(r'^(\s*)"clock":\s*\{\n(.*?)^\1\}', text, re.M | re.S)
    return (m.start(2), m.end(2)) if m else None


def clock_get():
    try:
        text = open(WAYBAR).read()
    except OSError:
        return True, False
    span = clock_block(text)
    fmt = re.search(r'"format":\s*"([^"]*)"', text[span[0]:span[1]]) if span else None
    fmt = fmt.group(1) if fmt else ""
    return "%d" in fmt, "%S" in fmt


def clock_set(show_date, seconds):
    text = open(WAYBAR).read()
    span = clock_block(text)
    if not span:
        return False
    block = text[span[0]:span[1]]
    fmt = ("%a %d %b   " if show_date else "") + ("%H:%M:%S" if seconds else "%H:%M")
    block = re.sub(r'("format":\s*)"[^"]*"', lambda m: m.group(1) + '"{:L' + fmt + '}"', block, count=1)
    block = re.sub(r'^\s*"interval":.*\n', "", block, flags=re.M)
    if seconds:                    # sinon waybar ne redessine l'horloge qu'une fois par minute
        indent = re.match(r"\s*", block).group(0)
        block = f'{indent}"interval": 1,\n' + block
    with open(WAYBAR, "w") as f:
        f.write(text[:span[0]] + block + text[span[1]:])
    run(["pkill", "-USR2", "-x", "waybar"])
    return True


class DateTimePanel(Panel):
    id = "dateheure"
    title = "Date et heure"
    icon = "preferences-system-time-symbolic"

    def build(self):
        self.updating = False

        self.now = info_row("Date et heure", "", selectable=False)
        self.ntp = switch_row("Heure automatique", "Synchronisée par Internet (NTP)",
                              False, self.set_ntp)
        zones = [z for z in run(["timedatectl", "list-timezones"]).split() if z]
        self.zones = zones or ["UTC"]
        model = Gtk.StringList.new([z.replace("_", " ") for z in self.zones])
        self.tz = Adw.ComboRow(title="Fuseau horaire", model=model, enable_search=True)
        self.tz.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
        self.tz.connect("notify::selected", self.on_tz)
        g_time = group("Date et heure")
        for r in (self.now, self.ntp, self.tz):
            g_time.add(r)

        show_date, seconds = clock_get()
        self.c_date = switch_row("Afficher la date", "Jour, numéro et mois avant l'heure",
                                 show_date, lambda _v: self.set_clock())
        self.c_sec = switch_row("Afficher les secondes", None, seconds,
                                lambda _v: self.set_clock())
        g_clock = group("Horloge de la barre")
        g_clock.add(self.c_date)
        g_clock.add(self.c_sec)

        lang = (run(["localectl", "status"]).split("LANG=")[-1].split()[:1] or ["?"])[0]
        code = lang.split("_")[0].split(".")[0]
        g_lang = group("Langue", "Changer de langue demande de générer la langue "
                                 "(/etc/locale.gen, locale-gen) puis de se reconnecter.")
        g_lang.add(info_row("Langue du système", f"{LANGUES.get(code, code)} ({lang})"))

        self.timer = 0
        return page(g_time, g_clock, g_lang)

    def refresh(self):
        info = timedate()
        self.updating = True
        self.ntp.set_active(info.get("NTP") == "yes")
        tz = info.get("Timezone", "")
        if tz in self.zones:
            self.tz.set_selected(self.zones.index(tz))
        self.updating = False
        self.tick()
        if not self.timer:          # l'heure affichée avance tant que le panneau existe
            self.timer = GLib.timeout_add_seconds(1, self.tick)

    def tick(self):
        now = GLib.DateTime.new_now_local()
        label = self._value_label()
        if label:
            label.set_label(now.format("%A %d %B %Y, %H:%M:%S").capitalize())
        return True

    def _value_label(self):
        # info_row ajoute un Gtk.Label en suffixe : on le retrouve une fois pour toutes
        if not hasattr(self, "_lbl"):
            self._lbl = None
            stack = [self.now]
            while stack:
                w = stack.pop()
                if isinstance(w, Gtk.Label) and "dim-label" in w.get_css_classes():
                    self._lbl = w
                    break
                child = w.get_first_child()
                while child:
                    stack.append(child)
                    child = child.get_next_sibling()
        return self._lbl

    # --- réglages ---------------------------------------------------------------
    def set_ntp(self, on):
        if self.updating:
            return

        def done(success):
            if not success:
                toast(self.tz, "Changement refusé")
            self.refresh()
        run_async(["timedatectl", "set-ntp", "true" if on else "false"], done, timeout=120, check=True)

    def on_tz(self, row, _p):
        if self.updating:
            return
        zone = self.zones[row.get_selected()]

        def done(success):
            if success:
                run(["pkill", "-USR2", "-x", "waybar"])   # l'horloge garde l'ancien fuseau sinon
                toast(self.tz, f"Fuseau horaire : {zone.replace('_', ' ')}")
            else:
                toast(self.tz, "Changement refusé")
            self.refresh()
        run_async(["timedatectl", "set-timezone", zone], done, timeout=120, check=True)

    def set_clock(self):
        if not clock_set(self.c_date.get_active(), self.c_sec.get_active()):
            toast(self.c_date, "Module horloge introuvable dans waybar/config.jsonc")
