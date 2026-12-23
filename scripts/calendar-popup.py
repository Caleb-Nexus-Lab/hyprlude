#!/usr/bin/env python3
# =============================================================================
# Calendrier en popup sous l'horloge de waybar (GTK4 + gtk4-layer-shell)
# Lancé par scripts/calendar.sh (clic sur l'horloge). Relancer = fermer.
#
#   Clic sur un jour        : le sélectionner (détails en bas)
#   Clic sur « mois année »  : vue des 12 mois / clic sur l'année : vue décennie
#   Molette                 : mois (ou année) précédent / suivant
#   Flèches                 : jour (←→) / semaine (↑↓) — PageUp/PageDown : mois
#   T ou Origine            : revenir à aujourd'hui      Échap : fermer
# Couleurs : celles de waybar (générées par matugen depuis le fond d'écran)
# Jours fériés français marqués d'un point.
# =============================================================================
import calendar
import datetime as dt
import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402
from gi.repository import Gtk4LayerShell as LayerShell  # noqa: E402

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
COLORS = os.path.expanduser("~/hyprland-fr/waybar/colors.css")
FALLBACK_COLORS = """
@define-color bg #1a1b26; @define-color bg_alt #1f2335; @define-color bg_hi #292e42;
@define-color bg_hi2 #3b4261; @define-color border #3b4261; @define-color muted #565f89;
@define-color text #c0caf5; @define-color subtext #a9b1d6; @define-color accent #7aa2f7;
@define-color on_accent #1a1b26; @define-color accent2 #bb9af7; @define-color red #f7768e;
"""

CSS = """
window { background: transparent; }
/* fond « cliquer ailleurs » : 100 % transparent, GTK ne dessine rien et la couche n'existe pas */
window.dim { background: rgba(0, 0, 0, 0.01); }
.popup {
    background: alpha(@bg, 0.55);
    backdrop-filter: blur(20px);               /* GTK 4.24 : sans ça, pas de flou (voir swaync/style.css) */
    border: 1px solid alpha(@text, 0.12);
    box-shadow: inset 0 1px alpha(@text, 0.06);
    border-radius: 20px;
    padding: 16px;
    color: @text;
    font-family: "Inter", "JetBrainsMono Nerd Font", "Noto Sans", sans-serif;
}
.big-day   { font-size: 30px; font-weight: 800; color: @accent; }
.weekday   { font-size: 15px; font-weight: 700; }
.fulldate  { font-size: 12px; color: @subtext; }
.clock     { font-size: 26px; font-weight: 700; color: @text; }

.nav button, button.flat-btn {
    background: alpha(@text, 0.08); color: @text; border: none; border-radius: 10px;
    min-height: 30px; min-width: 30px; padding: 0 8px; font-weight: 700;
    box-shadow: none;
}
.nav button:hover, button.flat-btn:hover { background: alpha(@text, 0.14); }
.nav .title { font-size: 14px; background: transparent; }
.nav .title:hover { background: alpha(@text, 0.08); }
button.today-btn { background: alpha(@accent, 0.18); color: @accent; }
button.today-btn:hover { background: alpha(@accent, 0.30); }

.head      { font-size: 11px; font-weight: 700; color: @muted; }
.weeknum   { font-size: 10px; color: @muted; }

button.day {
    background: transparent; border: none; box-shadow: none; color: @text;
    border-radius: 10px; min-width: 36px; min-height: 34px; padding: 0;
    font-size: 13px; font-weight: 600;
}
button.day:hover        { background: alpha(@text, 0.10); }
button.day.weekend      { color: @subtext; }
button.day.other        { color: alpha(@muted, 0.6); }
button.day.holiday      { color: @accent2; }
button.day.today        { background: @accent; color: @on_accent; font-weight: 800; }
button.day.selected     { box-shadow: inset 0 0 0 2px @accent; }
button.day.today.selected { box-shadow: inset 0 0 0 2px @on_accent; }
.dot { font-size: 6px; color: @accent2; margin-top: -4px; }
button.day.today .dot { color: @on_accent; }

button.cell {
    background: alpha(@text, 0.05); border: none; box-shadow: none; color: @text;
    border-radius: 12px; min-height: 52px; font-weight: 700;
}
button.cell:hover   { background: alpha(@text, 0.12); }
button.cell.current { background: @accent; color: @on_accent; }
button.cell.shown   { box-shadow: inset 0 0 0 2px @accent; }

.info {
    background: alpha(@text, 0.05); border-radius: 12px; padding: 10px 12px;
    font-size: 12px; color: @subtext;
}
.info .title { font-size: 13px; font-weight: 700; color: @text; }
.info .holiday-name { color: @accent2; font-weight: 700; }
.hint { font-size: 10px; color: @muted; }
"""


# --- Jours fériés français -----------------------------------------------------
def easter(year):
    """Dimanche de Pâques (algorithme de Meeus/Jones/Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7  # noqa: E741
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(year, month, day)


_holiday_cache = {}


def holidays(year):
    if year not in _holiday_cache:
        p = easter(year)
        _holiday_cache[year] = {
            dt.date(year, 1, 1): "Jour de l'an",
            p: "Pâques",
            p + dt.timedelta(days=1): "Lundi de Pâques",
            dt.date(year, 5, 1): "Fête du Travail",
            dt.date(year, 5, 8): "Victoire 1945",
            p + dt.timedelta(days=39): "Ascension",
            p + dt.timedelta(days=49): "Pentecôte",
            p + dt.timedelta(days=50): "Lundi de Pentecôte",
            dt.date(year, 7, 14): "Fête nationale",
            dt.date(year, 8, 15): "Assomption",
            dt.date(year, 11, 1): "Toussaint",
            dt.date(year, 11, 11): "Armistice 1918",
            dt.date(year, 12, 25): "Noël",
        }
    return _holiday_cache[year]


def add_months(d, n):
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def relative(d, today):
    n = (d - today).days
    if n == 0:
        return "aujourd'hui"
    if n == 1:
        return "demain"
    if n == -1:
        return "hier"
    return f"dans {n} jours" if n > 0 else f"il y a {-n} jours"


# --- Fenêtre -------------------------------------------------------------------
class CalendarPopup(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Calendrier")
        self.today = dt.date.today()
        self.selected = self.today
        self.shown = self.today.replace(day=1)   # mois affiché
        self.view = "month"                      # month | year | decade

        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "calendar-popup")
        LayerShell.set_layer(self, LayerShell.Layer.OVERLAY)
        LayerShell.set_anchor(self, LayerShell.Edge.TOP, True)
        LayerShell.set_margin(self, LayerShell.Edge.TOP, 6)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.ON_DEMAND)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.add_css_class("popup")
        self.set_child(root)

        # En-tête : grande date + heure
        head = Gtk.Box(spacing=12)
        self.big_day = Gtk.Label(css_classes=["big-day"])
        names = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.weekday = Gtk.Label(xalign=0, css_classes=["weekday"])
        self.fulldate = Gtk.Label(xalign=0, css_classes=["fulldate"])
        names.append(self.weekday)
        names.append(self.fulldate)
        self.clock = Gtk.Label(hexpand=True, xalign=1, css_classes=["clock"])
        for w in (self.big_day, names, self.clock):
            head.append(w)
        root.append(head)

        # Navigation
        nav = Gtk.Box(spacing=6, css_classes=["nav"])
        prev = Gtk.Button(label="󰅁", tooltip_text="Précédent (PageUp)")
        nxt = Gtk.Button(label="󰅂", tooltip_text="Suivant (PageDown)")
        self.title = Gtk.Button(hexpand=True, css_classes=["title"],
                                tooltip_text="Changer de vue")
        today_btn = Gtk.Button(label="Aujourd'hui", css_classes=["today-btn"],
                               tooltip_text="Revenir à aujourd'hui (T)")
        prev.connect("clicked", lambda *_: self.step(-1))
        nxt.connect("clicked", lambda *_: self.step(1))
        self.title.connect("clicked", lambda *_: self.zoom_out())
        today_btn.connect("clicked", lambda *_: self.go_today())
        for w in (prev, self.title, nxt, today_btn):
            nav.append(w)
        root.append(nav)

        # Zone principale (grille des jours / des mois / des années)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                               transition_duration=120, vhomogeneous=False,
                               interpolate_size=True)
        root.append(self.stack)

        # Détails du jour sélectionné
        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["info"])
        self.info_title = Gtk.Label(xalign=0, css_classes=["title"])
        self.info_holiday = Gtk.Label(xalign=0, css_classes=["holiday-name"])
        self.info_line = Gtk.Label(xalign=0)
        for w in (self.info_title, self.info_holiday, self.info_line):
            info.append(w)
        root.append(info)

        root.append(Gtk.Label(label="Molette : naviguer · Flèches : jours · Échap : fermer",
                              css_classes=["hint"]))

        # Molette
        scroll = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL
                                           | Gtk.EventControllerScrollFlags.DISCRETE)
        scroll.connect("scroll", self.on_scroll)
        self.stack.add_controller(scroll)

        # Clavier
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)


        self.tick()
        GLib.timeout_add_seconds(1, self.tick)
        self.render()

    # --- Rendu -----------------------------------------------------------------
    def render(self):
        old = self.stack.get_visible_child()
        child = {"month": self.month_grid, "year": self.year_grid,
                 "decade": self.decade_grid}[self.view]()
        self.stack.add_child(child)
        self.stack.set_visible_child(child)
        if old is not None:
            GLib.timeout_add(200, lambda: (self.stack.remove(old), False)[1])
        self.update_info()

    def month_grid(self):
        y, m = self.shown.year, self.shown.month
        self.title.set_label(f"{MOIS[m - 1].capitalize()} {y}")
        grid = Gtk.Grid(column_spacing=2, row_spacing=2, halign=Gtk.Align.CENTER)
        grid.attach(Gtk.Label(label="S", css_classes=["head"]), 0, 0, 1, 1)
        for i, j in enumerate("LMMJVSD"):
            grid.attach(Gtk.Label(label=j, css_classes=["head"]), i + 1, 0, 1, 1)

        first = dt.date(y, m, 1)
        start = first - dt.timedelta(days=first.weekday())
        for row in range(6):
            monday = start + dt.timedelta(weeks=row)
            grid.attach(Gtk.Label(label=str(monday.isocalendar()[1]),
                                  css_classes=["weeknum"]), 0, row + 1, 1, 1)
            for col in range(7):
                d = monday + dt.timedelta(days=col)
                grid.attach(self.day_button(d, m), col + 1, row + 1, 1, 1)
        return grid

    def day_button(self, d, month):
        hol = holidays(d.year).get(d)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        box.append(Gtk.Label(label=str(d.day)))
        box.append(Gtk.Label(label="●" if hol else " ", css_classes=["dot"]))
        b = Gtk.Button(child=box, css_classes=["day"], tooltip_text=hol)
        if d.month != month:
            b.add_css_class("other")
        if d.weekday() >= 5:
            b.add_css_class("weekend")
        if hol:
            b.add_css_class("holiday")
        if d == self.today:
            b.add_css_class("today")
        if d == self.selected:
            b.add_css_class("selected")
        b.connect("clicked", lambda *_: self.select(d))
        return b

    def cells(self, items):
        grid = Gtk.Grid(column_spacing=6, row_spacing=6, column_homogeneous=True,
                        row_homogeneous=True, hexpand=True)
        for i, (label, cls, cb) in enumerate(items):
            b = Gtk.Button(label=label, css_classes=["cell", *cls])
            b.connect("clicked", lambda _b, cb=cb: cb())
            grid.attach(b, i % 3, i // 3, 1, 1)
        return grid

    def year_grid(self):
        y = self.shown.year
        self.title.set_label(str(y))
        items = []
        for m in range(1, 13):
            cls = []
            if (y, m) == (self.today.year, self.today.month):
                cls.append("current")
            if m == self.shown.month:
                cls.append("shown")
            items.append((MOIS[m - 1][:4].rstrip(".").capitalize(), cls,
                          lambda m=m: self.open_month(y, m)))
        return self.cells(items)

    def decade_grid(self):
        base = self.shown.year - self.shown.year % 10 - 1
        self.title.set_label(f"{base + 1} – {base + 10}")
        items = []
        for y in range(base, base + 12):
            cls = ["current"] if y == self.today.year else []
            if y == self.shown.year:
                cls.append("shown")
            items.append((str(y), cls, lambda y=y: self.open_year(y)))
        return self.cells(items)

    def update_info(self):
        d = self.selected
        self.info_title.set_label(f"{JOURS[d.weekday()].capitalize()} {d.day} "
                                  f"{MOIS[d.month - 1]} {d.year}")
        hol = holidays(d.year).get(d)
        self.info_holiday.set_label(f"󰃰  {hol}" if hol else "")
        self.info_holiday.set_visible(bool(hol))
        self.info_line.set_label(f"Semaine {d.isocalendar()[1]} · jour {d.timetuple().tm_yday}"
                                 f" · {relative(d, self.today)}")

    def tick(self):
        now = dt.datetime.now()
        if now.date() != self.today:          # minuit passé pendant l'affichage
            self.today = now.date()
            self.render()
        t = self.today
        self.big_day.set_label(str(t.day))
        self.weekday.set_label(JOURS[t.weekday()].capitalize())
        self.fulldate.set_label(f"{MOIS[t.month - 1]} {t.year}")
        self.clock.set_label(now.strftime("%H:%M"))
        return True

    # --- Actions ---------------------------------------------------------------
    def select(self, d):
        self.selected = d
        if (d.year, d.month) != (self.shown.year, self.shown.month):
            self.shown = d.replace(day=1)
        self.view = "month"
        self.render()

    def step(self, n):
        if self.view == "month":
            self.shown = add_months(self.shown, n)
        elif self.view == "year":
            self.shown = self.shown.replace(year=self.shown.year + n)
        else:
            self.shown = self.shown.replace(year=self.shown.year + 10 * n)
        self.render()

    def zoom_out(self):
        self.view = {"month": "year", "year": "decade", "decade": "decade"}[self.view]
        self.render()

    def open_year(self, y):
        self.shown = self.shown.replace(year=y)
        self.view = "year"
        self.render()

    def open_month(self, y, m):
        self.shown = dt.date(y, m, 1)
        self.view = "month"
        self.render()

    def go_today(self):
        self.select(self.today)

    def on_scroll(self, _ctl, _dx, dy):
        self.step(1 if dy > 0 else -1)
        return True

    def on_key(self, _ctl, keyval, _code, _state):
        k = Gdk.keyval_name(keyval)
        moves = {"Left": -1, "Right": 1, "Up": -7, "Down": 7}
        if k == "Escape":
            if self.view != "month":
                self.view = "month"
                self.render()
            else:
                self.close()
        elif k in moves:
            self.select(self.selected + dt.timedelta(days=moves[k]))
        elif k == "Page_Up":
            self.select(add_months(self.selected, -1))
        elif k == "Page_Down":
            self.select(add_months(self.selected, 1))
        elif k in ("t", "T", "Home"):
            self.go_today()
        else:
            return False
        return True


class Backdrop(Gtk.Window):
    """Fond transparent plein écran sous le popup : un clic ailleurs le ferme.
    (Hyprland ne retire pas le focus clavier d'un layer, donc pas de « perte de
    focus » exploitable.) Il laisse la barre libre, pour que l'horloge reste
    cliquable."""

    def __init__(self, app):
        super().__init__(application=app)
        self.add_css_class("dim")
        LayerShell.init_for_window(self)
        LayerShell.set_namespace(self, "calendar-backdrop")
        LayerShell.set_layer(self, LayerShell.Layer.TOP)
        for edge in (LayerShell.Edge.TOP, LayerShell.Edge.BOTTOM,
                     LayerShell.Edge.LEFT, LayerShell.Edge.RIGHT):
            LayerShell.set_anchor(self, edge, True)
        LayerShell.set_keyboard_mode(self, LayerShell.KeyboardMode.NONE)
        self.set_child(Gtk.Box(hexpand=True, vexpand=True))   # sans contenu, rien n'est affiché
        click = Gtk.GestureClick(button=0)
        click.connect("pressed", lambda *_: app.quit())
        self.add_controller(click)


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="dev.hyprlandfr.CalendarPopup")
        self.win = None

    def do_activate(self):
        if self.win:                 # 2e clic sur l'horloge : on ferme
            self.quit()
            return
        provider = Gtk.CssProvider()
        try:
            colors = open(COLORS).read()
        except OSError:
            colors = FALLBACK_COLORS
        provider.load_from_string(colors + CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        self.backdrop = Backdrop(self)
        self.backdrop.present()
        self.win = CalendarPopup(self)
        self.win.connect("close-request", lambda *_: self.quit())
        self.win.present()


if __name__ == "__main__":
    App().run(None)
