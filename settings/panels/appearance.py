"""Apparence : fond d'écran (choix, changement automatique, couleurs qui suivent le fond)
et fenêtres (marges, bordures, arrondi, animations)."""
import os
import re

from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk

from common import (RACINE, SCRIPTS, SETTINGS, button_row, combo_row, group, in_thread,
                    page, run, scale_row, spawn, switch_row, toast)
from panels import Panel

_images = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
if not _images or _images == os.path.expanduser("~"):
    _images = os.path.join(os.path.expanduser("~"), "Images")
WALL_DIR = os.path.join(_images, "Fonds")     # même calcul que scripts/wallpaper.sh
CURRENT = os.path.join(GLib.get_user_state_dir(), "wallpaper", "current")
CONF = os.path.join(RACINE, "hypr", "wallpaper.conf")              # base, versionnée
CONF_LOCAL = os.path.join(RACINE, "hypr", "wallpaper.local.conf")  # cette machine, hors git
WALLPAPER = os.path.join(SCRIPTS, "wallpaper.sh")
EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")

# Packs d'icônes et curseurs proposés (nom du thème, libellé) ; seuls ceux installés
# apparaissent (Colloid, Tela et Bibata : à installer soi-même, ex. depuis l'AUR).
ICON_THEMES = [("Colloid-Nord-Dark", "Colloid"), ("Tela-circle-nord-dark", "Tela circle"),
               ("Papirus-Dark", "Papirus"), ("Adwaita", "Adwaita")]
CURSOR_THEMES = [("Bibata-Modern-Classic", "Bibata noir"), ("Bibata-Modern-Ice", "Bibata blanc"),
                 ("Adwaita", "Adwaita")]
CURSOR_SIZES = [(24, "Normale"), (32, "Grande"), (48, "Très grande")]
GTK3_INI = os.path.join(RACINE, "gtk", "settings.ini")
IFACE = Gio.Settings.new("org.gnome.desktop.interface")


def installed(themes):
    dirs = [os.path.join(GLib.get_user_data_dir(), "icons"), os.path.expanduser("~/.icons"),
            *[os.path.join(d, "icons") for d in GLib.get_system_data_dirs()]]
    return [(n, l) for n, l in themes if any(os.path.isdir(os.path.join(d, n)) for d in dirs)]


def set_gtk3_ini(key, value):
    """gtk/settings.ini (GTK3) : même valeur que gsettings, pour les applis qui le lisent."""
    try:
        lines = open(GTK3_INI).read().splitlines()
    except OSError:
        return
    lines = [l for l in lines if not l.startswith(key + "=")] + [f"{key}={value}"]
    with open(GTK3_INI, "w") as f:
        f.write("\n".join(lines) + "\n")


def apply_cursor(theme, size):
    """Tout de suite (Hyprland) + au prochain démarrage (Hyprland relit gsettings)."""
    IFACE.set_string("cursor-theme", theme)
    IFACE.set_int("cursor-size", size)
    set_gtk3_ini("gtk-cursor-theme-name", theme)
    set_gtk3_ini("gtk-cursor-theme-size", size)
    default = os.path.join(GLib.get_user_data_dir(), "icons", "default")
    os.makedirs(default, exist_ok=True)
    with open(os.path.join(default, "index.theme"), "w") as f:
        f.write(f"[Icon Theme]\nInherits={theme}\n")   # applis X11 / XWayland
    spawn(["hyprctl", "setcursor", theme, str(size)])


INTERVALS = [(300, "5 minutes"), (900, "15 minutes"), (1800, "30 minutes"),
             (3600, "1 heure"), (10800, "3 heures")]
CSS = b"""
.wall { border-radius: 10px; padding: 0; background: none; }
.wall picture { border-radius: 10px; }
.wall.current { box-shadow: 0 0 0 3px @accent_bg_color; }
"""


def _lire(chemin, conf):
    try:
        for line in open(chemin):
            m = re.match(r"\s*(\w+)=(\S+)", line)
            if m:
                conf[m.group(1)] = m.group(2)
    except OSError:
        pass
    return conf


def read_base():
    return _lire(CONF, {"AUTO": "1", "INTERVAL": "300", "RECOLOR_MIN_INTERVAL": "0", "ANIME": "0"})


def read_conf():
    """Base versionnée (wallpaper.conf) + réglages de cette machine (wallpaper.local.conf)."""
    return _lire(CONF_LOCAL, read_base())


def write_conf(conf):
    """N'écrit que ce qui diffère de la base, dans wallpaper.local.conf (hors git) : la base reste
    intacte (nouvelles options, valeurs par défaut) et aucun réglage ne finit en commit."""
    base = read_base()
    diff = {k: v for k, v in conf.items() if base.get(k) != v}
    if not diff:
        try:
            os.remove(CONF_LOCAL)
        except OSError:
            pass
        return
    with open(CONF_LOCAL, "w") as f:
        f.write("# Réglages du fond d'écran de CETTE machine (hors git), écrits par l'appli Paramètres :\n"
                "# ils remplacent ceux de wallpaper.conf (base versionnée).\n")
        for k, v in diff.items():
            f.write(f"{k}={v}\n")


def restart_loop():
    """La boucle dort INTERVAL secondes : on la relance pour appliquer tout de suite."""
    run(["pkill", "-f", "wallpaper.sh loop"])
    spawn([WALLPAPER, "loop"])


class AppearancePanel(Panel):
    id = "apparence"
    title = "Apparence"
    icon = "preferences-desktop-appearance-symbolic"

    def build(self):
        prov = Gtk.CssProvider()
        prov.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        conf = read_conf()

        # --- Fond d'écran ----------------------------------------------------------
        nxt = Gtk.Button(icon_name="media-skip-forward-symbolic", css_classes=["flat"],
                         tooltip_text="Fond suivant (Super+W)", valign=Gtk.Align.CENTER)
        nxt.connect("clicked", lambda *_: self.wall_cmd("next", "--color"))
        folder = Gtk.Button(icon_name="folder-open-symbolic", css_classes=["flat"],
                            tooltip_text="Ouvrir le dossier des fonds", valign=Gtk.Align.CENTER)
        folder.connect("clicked", lambda *_: spawn(["thunar", WALL_DIR]))
        suffix = Gtk.Box(spacing=4)
        suffix.append(nxt)
        suffix.append(folder)
        walls = group("Fond d'écran", f"Images de {WALL_DIR.replace(os.path.expanduser('~'), '~')}"
                      " — les couleurs du bureau en sont tirées", suffix)
        self.flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                min_children_per_line=3, max_children_per_line=4,
                                column_spacing=10, row_spacing=10, margin_top=6)
        walls.add(self.flow)
        self.buttons = {}

        auto = group()
        self.auto_row = switch_row("Changer de fond automatiquement", None,
                                   conf["AUTO"] != "0", self.on_auto)
        auto.add(self.auto_row)
        cur = int(conf["INTERVAL"])
        idx = min(range(len(INTERVALS)), key=lambda i: abs(INTERVALS[i][0] - cur))
        self.interval_row = combo_row("Toutes les", None, [l for _, l in INTERVALS], idx,
                                      self.on_interval)
        self.interval_row.set_sensitive(conf["AUTO"] != "0")
        auto.add(self.interval_row)
        auto.add(switch_row("Couleurs assorties au fond",
                            "Sinon, elles ne changent qu'avec Super+W ou Super+Maj+W",
                            conf["RECOLOR_MIN_INTERVAL"] != "-1", self.on_recolor))
        self.anim_row = switch_row("Fond animé",
                                   "Vidéos du sous-dossier « Animés » — consomme plus de batterie "
                                   "(aussi dans le centre de contrôle)",
                                   conf["ANIME"] == "1", self.on_anime)
        if GLib.find_program_in_path("mpvpaper"):      # AUR, facultatif
            auto.add(self.anim_row)
        auto.add(button_row("Recalculer les couleurs", "Depuis le fond actuel (Super+Maj+W)",
                            lambda: self.wall_cmd("recolor"), "view-refresh-symbolic"))

        # --- Fenêtres --------------------------------------------------------------
        win = group("Fenêtres")
        win.add(scale_row("Espace entre les fenêtres", None, 0, 20, 1,
                          SETTINGS.get("general.gaps_in", 5),
                          lambda v: SETTINGS.set("general.gaps_in", int(v))))
        win.add(scale_row("Marge autour de l'écran", None, 0, 40, 1,
                          SETTINGS.get("general.gaps_out", 10),
                          lambda v: SETTINGS.set("general.gaps_out", int(v))))
        win.add(scale_row("Épaisseur des bordures", None, 0, 6, 1,
                          SETTINGS.get("general.border_size", 2),
                          lambda v: SETTINGS.set("general.border_size", int(v))))
        win.add(scale_row("Arrondi des coins", None, 0, 20, 1,
                          SETTINGS.get("decoration.rounding", 10),
                          lambda v: SETTINGS.set("decoration.rounding", int(v))))
        win.add(switch_row("Animations", "Ouverture, fermeture et déplacement des fenêtres",
                           SETTINGS.get("animations.enabled", True),
                           lambda on: SETTINGS.set("animations.enabled", on)))
        win.add(switch_row("Flou derrière les fenêtres transparentes", "Coûteux en VM",
                           SETTINGS.get("decoration.blur.enabled", True),
                           lambda on: SETTINGS.set("decoration.blur.enabled", on)))

        # --- Icônes et curseur -----------------------------------------------------
        look = group("Icônes et curseur")
        self.icons = installed(ICON_THEMES)
        cur_icon = IFACE.get_string("icon-theme")
        look.add(combo_row("Icônes", "Les applis déjà ouvertes changent à leur relancement",
                           [l for _, l in self.icons],
                           next((i for i, (n, _) in enumerate(self.icons) if n == cur_icon), None),
                           self.on_icons))
        self.cursors = installed(CURSOR_THEMES)
        cur_cursor = IFACE.get_string("cursor-theme")
        look.add(combo_row("Curseur", None, [l for _, l in self.cursors],
                           next((i for i, (n, _) in enumerate(self.cursors) if n == cur_cursor), None),
                           self.on_cursor))
        size = IFACE.get_int("cursor-size")
        look.add(combo_row("Taille du curseur", None, [l for _, l in CURSOR_SIZES],
                           min(range(len(CURSOR_SIZES)), key=lambda i: abs(CURSOR_SIZES[i][0] - size)),
                           self.on_cursor_size))

        gtk = group("Applications")
        gtk.add(button_row("Thème, icônes et police des applis GTK", "nwg-look",
                           lambda: spawn("nwg-look"), "external-link-symbolic")
                if GLib.find_program_in_path("nwg-look") else
                Adw.ActionRow(title="Thème des applis GTK",
                              subtitle="Suit les couleurs du fond d'écran (adw-gtk3, matugen)"))

        self.load_walls()
        return page(walls, auto, win, look, gtk)

    def refresh(self):
        self.mark_current()
        # le fond animé a pu être changé depuis le centre de contrôle
        self.updating_anim = True
        self.anim_row.set_active(read_conf()["ANIME"] == "1")
        self.updating_anim = False

    # --- Fonds ---------------------------------------------------------------------
    def load_walls(self):
        try:
            files = sorted(f for f in os.listdir(WALL_DIR) if f.lower().endswith(EXTS))
        except OSError:
            files = []
        for f in files:
            path = os.path.join(WALL_DIR, f)
            pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, can_shrink=True)
            pic.set_size_request(150, 94)
            btn = Gtk.Button(child=pic, css_classes=["wall"], tooltip_text=f)
            btn.connect("clicked", lambda _b, p=path: self.set_wall(p))
            self.flow.append(btn)
            self.buttons[path] = btn
            in_thread(lambda p=path: GdkPixbuf.Pixbuf.new_from_file_at_scale(p, 300, 188, True),
                      lambda pb, pic=pic: pic.set_paintable(Gdk.Texture.new_for_pixbuf(pb)) if pb else None)
        self.mark_current()

    def mark_current(self):
        try:
            cur = os.path.realpath(open(CURRENT).read().strip())
        except OSError:
            cur = ""
        for path, btn in self.buttons.items():
            if os.path.realpath(path) == cur:
                btn.add_css_class("current")
            else:
                btn.remove_css_class("current")

    def set_wall(self, path):
        self.wall_cmd("set", path)

    def wall_cmd(self, *args):
        proc = Gio.Subprocess.new([WALLPAPER, *args], Gio.SubprocessFlags.NONE)
        proc.wait_async(None, lambda *_: self.mark_current())
        GLib.timeout_add(300, lambda: (self.mark_current(), False)[1])

    # --- Réglages de la boucle -------------------------------------------------------
    def on_auto(self, on):
        conf = read_conf()
        conf["AUTO"] = "1" if on else "0"
        write_conf(conf)
        self.interval_row.set_sensitive(on)
        restart_loop()

    def on_interval(self, i):
        conf = read_conf()
        conf["INTERVAL"] = str(INTERVALS[i][0])
        write_conf(conf)
        restart_loop()
        toast(self.flow, f"Nouveau fond toutes les {INTERVALS[i][1]}")

    def on_anime(self, on):
        if getattr(self, "updating_anim", False):
            return
        self.wall_cmd("anime", "on" if on else "off")
        toast(self.flow, "Fond animé activé" if on else "Fond fixe")

    def on_recolor(self, on):
        conf = read_conf()
        conf["RECOLOR_MIN_INTERVAL"] = "0" if on else "-1"
        write_conf(conf)

    # --- Icônes et curseur -------------------------------------------------------------
    def on_icons(self, i):
        name = self.icons[i][0]
        IFACE.set_string("icon-theme", name)
        set_gtk3_ini("gtk-icon-theme-name", name)
        run(["pkill", "-SIGUSR2", "-x", "waybar"])    # la barre recharge ses icônes

    def on_cursor(self, i):
        apply_cursor(self.cursors[i][0], IFACE.get_int("cursor-size"))

    def on_cursor_size(self, i):
        apply_cursor(IFACE.get_string("cursor-theme"), CURSOR_SIZES[i][0])
