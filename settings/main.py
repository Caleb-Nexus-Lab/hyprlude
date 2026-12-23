#!/usr/bin/env python3
# =============================================================================
# Paramètres — panneau de réglages façon GNOME pour le bureau Hyprland
#   settings.sh [panneau]     ex. settings.sh son   (Super+I sans argument)
# Panneaux : reseau bluetooth son notifications ecrans apparence clavier energie dateheure applis
#            raccourcis apropos
# Thème : celui de GTK4 (couleurs matugen), comme les autres applis.
# =============================================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from panels import PANELS  # noqa: E402

APP_ID = "dev.hyprlandfr.Settings"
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


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Paramètres")
        self.set_default_size(980, 700)
        self.set_size_request(360, 400)
        self.panels = {}       # id -> instance
        self.pages = {}        # id -> widget construit (à la demande)

        # Barre latérale
        self.sidebar_list = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.sidebar_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        for cls in PANELS:
            p = cls()
            self.panels[p.id] = p
            box = Gtk.Box(spacing=12, margin_top=6, margin_bottom=6, margin_start=6)
            box.append(Gtk.Image(icon_name=p.icon))
            box.append(Gtk.Label(label=p.title, xalign=0))
            row = Gtk.ListBoxRow(child=box)
            row.panel_id = p.id
            self.sidebar_list.append(row)
        self.sidebar_list.connect("row-activated", lambda _l, r: self.show(r.panel_id))

        side_view = Adw.ToolbarView()
        side_view.add_top_bar(Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Paramètres")))
        side_view.set_content(Gtk.ScrolledWindow(child=self.sidebar_list,
                                                 hscrollbar_policy=Gtk.PolicyType.NEVER))
        sidebar = Adw.NavigationPage(title="Paramètres", child=side_view)

        # Contenu
        self.content_title = Adw.WindowTitle()
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE,
                               transition_duration=120)
        self.toasts = Adw.ToastOverlay(child=self.stack)
        content_view = Adw.ToolbarView()
        content_view.add_top_bar(Adw.HeaderBar(title_widget=self.content_title))
        content_view.set_content(self.toasts)
        self.content = Adw.NavigationPage(title="", child=content_view)

        self.split = Adw.NavigationSplitView(sidebar=sidebar, content=self.content)
        self.split.set_min_sidebar_width(220)
        self.set_content(self.split)

        # Fenêtre étroite : la barre latérale et le contenu deviennent deux pages
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        bp.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(bp)

        # Échap ferme, Ctrl+F n'existe pas (encore)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)

    def show(self, panel_id):
        p = self.panels.get(panel_id) or next(iter(self.panels.values()))
        if p.id not in self.pages:
            w = p.build()
            self.pages[p.id] = w
            self.stack.add_named(w, p.id)
        self.stack.set_visible_child_name(p.id)
        if isinstance(self.pages[p.id], Adw.PreferencesPage):
            GLib.idle_add(lambda: (self.pages[p.id].scroll_to_top(), False)[1])
        self.content_title.set_title(p.title)
        self.content.set_title(p.title)
        p.refresh()
        for row in self.sidebar_list:
            if getattr(row, "panel_id", None) == p.id:
                self.sidebar_list.select_row(row)
        self.split.set_show_content(True)

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=3))

    def on_key(self, _c, keyval, _code, state):
        from gi.repository import Gdk
        if keyval == Gdk.KEY_Escape:
            if self.split.get_collapsed() and self.split.get_show_content():
                self.split.set_show_content(False)
            else:
                self.close()
            return True
        if keyval in (Gdk.KEY_q, Gdk.KEY_w) and state & Gdk.ModifierType.CONTROL_MASK:
            self.close()
            return True
        return False


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None

    def do_command_line(self, cmdline):
        args = cmdline.get_arguments()[1:]
        if self.win is None:
            from gi.repository import Gdk
            prov = Gtk.CssProvider()
            prov.load_from_string(CSS)
            Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                      Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            self.win = Window(self)
            self.win.show(args[0] if args else "reseau")
        elif args:
            self.win.show(args[0])
        self.win.present()
        return 0


if __name__ == "__main__":
    GLib.set_prgname("hyprland-fr-parametres")
    sys.exit(App().run(sys.argv))
