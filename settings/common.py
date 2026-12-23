"""Outils partagés par les panneaux de l'appli Paramètres."""
import json
import os
import shlex
import subprocess
import threading

from gi.repository import Adw, Gdk, GLib, Gtk, Pango

HOME = os.path.expanduser("~")
RACINE = os.path.join(HOME, "hyprlude")
SCRIPTS = os.path.join(RACINE, "scripts")


# --- Commandes -----------------------------------------------------------------
def run(cmd, timeout=5):
    """Lance une commande (liste ou chaîne shell) et renvoie sa sortie ('' si échec)."""
    try:
        r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def ok(cmd, timeout=10):
    """Vrai si la commande réussit."""
    try:
        return subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True,
                               timeout=timeout).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def run_async(cmd, callback=None, timeout=30, check=False):
    """Commande en arrière-plan ; callback(sortie) [ou callback(réussite) si check]
    appelé dans le thread de l'interface."""
    def work():
        res = ok(cmd, timeout) if check else run(cmd, timeout)
        if callback:
            GLib.idle_add(lambda: (callback(res), False)[1])
    threading.Thread(target=work, daemon=True).start()


def in_thread(func, callback=None):
    """Exécute func() hors de l'interface, puis callback(résultat) dans l'interface."""
    def work():
        res = func()
        if callback:
            GLib.idle_add(lambda: (callback(res), False)[1])
    threading.Thread(target=work, daemon=True).start()


def spawn(cmd):
    """Lance un programme détaché (il survit à la fermeture de l'appli)."""
    if isinstance(cmd, str):
        cmd = ["sh", "-c", cmd]
    try:
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    except OSError:
        pass


def have(prog):
    return GLib.find_program_in_path(prog) is not None


def hyprctl_json(what):
    try:
        return json.loads(run(["hyprctl", what, "-j"]) or "null")
    except json.JSONDecodeError:
        return None


# --- Réglages Hyprland enregistrés par l'appli -----------------------------------
class HyprSettings:
    """Réglages Hyprland modifiés depuis l'appli.

    Source : hypr/settings.json (clés « à plat » : "input.touchpad.natural_scroll").
    Généré : hypr/settings.lua, chargé à la fin de hyprland.lua (il a donc le dernier
    mot sur les valeurs par défaut). Chaque changement est aussi appliqué tout de suite
    avec « hyprctl eval »."""

    JSON = os.path.join(RACINE, "hypr", "settings.json")
    LUA = os.path.join(RACINE, "hypr", "settings.lua")

    def __init__(self):
        try:
            with open(self.JSON) as f:
                self.values = json.load(f)
        except (OSError, json.JSONDecodeError):
            self.values = {}

    def get(self, key, default=None):
        if key in self.values:
            return self.values[key]
        out = run(["hyprctl", "getoption", key.replace(".", ":"), "-j"])
        try:
            d = json.loads(out)
        except json.JSONDecodeError:
            return default
        if "css" in d:                       # marges : "5 5 5 5" -> 5
            try:
                return int(str(d["css"]).split()[0])
            except (ValueError, IndexError):
                return default
        for k in ("int", "float", "bool", "str"):
            if k in d:
                v = d[k]
                if v == "[[EMPTY]]":
                    v = ""
                if k == "int" and isinstance(default, bool):
                    v = bool(v)
                return v
        return default

    def set(self, key, value):
        self.set_many({key: value})

    def set_many(self, values):
        """Plusieurs réglages appliqués d'un coup (ex. disposition + variante du clavier)."""
        self.values.update(values)
        run(["hyprctl", "eval", f"hl.config({lua_table(nest(values))})"])
        self.save()

    def save(self):
        with open(self.JSON, "w") as f:
            json.dump(self.values, f, indent=2, sort_keys=True, ensure_ascii=False)
            f.write("\n")
        with open(self.LUA, "w") as f:
            f.write("-- Généré par l'appli Paramètres (settings/) depuis settings.json.\n"
                    "-- Ne pas éditer à la main : modifier settings.json ou passer par l'appli.\n")
            if self.values:
                f.write(f"hl.config({lua_table(nest(self.values), 0)})\n")


def nest(flat):
    out = {}
    for key, value in flat.items():
        d = out
        *parents, last = key.split(".")
        for p in parents:
            d = d.setdefault(p, {})
        d[last] = value
    return out


def lua_table(d, indent=None):
    """dict -> table Lua (une ligne si indent est None)."""
    def val(v, lvl):
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return repr(round(v, 4)) if isinstance(v, float) else str(v)
        if isinstance(v, dict):
            return tbl(v, lvl + 1)
        return json.dumps(v, ensure_ascii=False)

    def tbl(t, lvl):
        items = [f"{k} = {val(v, lvl)}" for k, v in sorted(t.items())]
        if indent is None:
            return "{ " + ", ".join(items) + " }"
        pad, end = "    " * (lvl + 1), "    " * lvl
        return "{\n" + "".join(f"{pad}{i},\n" for i in items) + end + "}"

    return tbl(d, indent or 0)


SETTINGS = HyprSettings()


# --- Petits constructeurs d'interface --------------------------------------------
def group(title=None, description=None, suffix=None):
    g = Adw.PreferencesGroup()
    if title:
        g.set_title(title)
    if description:
        g.set_description(description)
    if suffix:
        g.set_header_suffix(suffix)
    return g


def switch_row(title, subtitle, active, on_change):
    row = Adw.SwitchRow(title=title, subtitle=subtitle or "")
    row.set_active(bool(active))
    row.connect("notify::active", lambda r, _p: on_change(r.get_active()))
    return row


def button_row(title, subtitle, on_click, icon="go-next-symbolic"):
    row = Adw.ActionRow(title=title, subtitle=subtitle or "", activatable=True)
    row.add_suffix(Gtk.Image(icon_name=icon))
    row.connect("activated", lambda *_: on_click())
    return row


def info_row(title, value, selectable=True):
    row = Adw.ActionRow(title=title)
    lbl = Gtk.Label(label=value or "—", selectable=selectable, xalign=1, justify=Gtk.Justification.RIGHT,
                    css_classes=["dim-label"], ellipsize=Pango.EllipsizeMode.END)
    row.add_suffix(lbl)
    return row


def combo_row(title, subtitle, labels, selected, on_change):
    row = Adw.ComboRow(title=title, subtitle=subtitle or "",
                       model=Gtk.StringList.new(labels))
    if selected is not None and 0 <= selected < len(labels):
        row.set_selected(selected)
    row.connect("notify::selected", lambda r, _p: on_change(r.get_selected()))
    return row


def scale_row(title, subtitle, lo, hi, step, value, on_change, digits=0, marks=None):
    """Ligne avec un curseur ; on_change appelé à la fin du glissement (léger délai)."""
    row = Adw.ActionRow(title=title, subtitle=subtitle or "")
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
    scale.set_value(value)
    scale.set_digits(digits)
    scale.set_draw_value(True)
    scale.set_value_pos(Gtk.PositionType.LEFT)
    scale.set_hexpand(True)
    scale.set_size_request(220, -1)
    for m in marks or []:
        scale.add_mark(m, Gtk.PositionType.BOTTOM, None)
    pending = {"id": 0}

    def changed(s):
        if pending["id"]:
            GLib.source_remove(pending["id"])
        pending["id"] = GLib.timeout_add(250, lambda: (on_change(s.get_value()),
                                                       pending.update(id=0), False)[2])
    scale.connect("value-changed", changed)
    row.add_suffix(scale)
    row.scale = scale
    return row


def page(*groups):
    p = Adw.PreferencesPage()
    for g in groups:
        p.add(g)
    return p


def toast(widget, text):
    """Affiche un message temporaire en bas de la fenêtre."""
    root = widget.get_root()
    if root and hasattr(root, "toast"):
        root.toast(text)


def shell_quote(s):
    return shlex.quote(s)


# --- Style des touches (raccourcis, fenêtre d'accueil) -------------------------------
CSS = """
.keycap {
    background: alpha(currentColor, 0.08);
    border: 1px solid alpha(currentColor, 0.15);
    border-bottom-width: 2px;
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 0.9em;
    font-weight: bold;
    min-width: 16px;
}
"""


def taille_fenetre(largeur, hauteur):
    """Taille voulue, limitée à 80 % du plus petit écran (portables 1366x768)."""
    ecrans = [m.get_geometry() for m in Gdk.Display.get_default().get_monitors()]
    return (min([largeur] + [int(g.width * 0.9) for g in ecrans]),
            min([hauteur] + [int(g.height * 0.8) for g in ecrans]))


def charger_css():
    prov = Gtk.CssProvider()
    prov.load_from_string(CSS)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
