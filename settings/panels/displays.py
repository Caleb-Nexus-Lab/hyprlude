"""Écrans : résolution, fréquence et échelle de chaque écran, appliquées tout de suite
avec une confirmation (retour automatique au bout de 15 s, comme sous GNOME).

Enregistré dans hypr/monitors-saved.json -> hypr/monitors-saved.lua, chargé à la fin
de monitors.lua (donc prioritaire sur ses règles). Les écrans externes sont repérés par
leur description (« desc:… ») : le réglage les suit quel que soit le port."""
import json
import os
from fractions import Fraction

from gi.repository import Adw, Gdk, GLib, Gtk, Pango, PangoCairo

from common import RACINE, button_row, group, have, hyprctl_json, info_row, page, run, spawn, toast
from panels import Panel, RowList

SAVED_JSON = os.path.join(RACINE, "hypr", "monitors-saved.json")
SAVED_LUA = os.path.join(RACINE, "hypr", "monitors-saved.lua")
REVERT_SECONDS = 15
INTERNAL_PREFIXES = ("eDP", "LVDS", "DSI")


def valid_scales(w, h):
    """Échelles acceptées par Hyprland : taille logique entière dans les deux sens,
    et multiple de 1/120 (protocole fractional-scale)."""
    res = set()
    for q in range(1, 9):
        for p in range(q, 3 * q + 1):
            s = Fraction(p, q)
            if (w / s).denominator == 1 and (h / s).denominator == 1 and (s * 120).denominator == 1:
                res.add(s)
    return sorted(res)


def scale_label(s):
    pct = f"{float(s) * 100:.0f} %"
    return pct


def lua_scale(s):
    return str(s.numerator) if s.denominator == 1 else f"{s.numerator}/{s.denominator}"


def parse_mode(m):              # "3000x1876@120.00Hz" -> (3000, 1876, 120.0)
    res, hz = m.rstrip("Hz").split("@")
    w, h = res.split("x")
    return int(w), int(h), float(hz)


def key_for(mon):
    if mon["name"].startswith(INTERNAL_PREFIXES) or not mon.get("description"):
        return mon["name"]
    return "desc:" + mon["description"]


def load_saved():
    try:
        with open(SAVED_JSON) as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}


def write_saved(saved):
    with open(SAVED_JSON, "w") as f:
        json.dump(saved, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    with open(SAVED_LUA, "w") as f:
        f.write("-- Généré par l'appli Paramètres (panneau Écrans) depuis monitors-saved.json.\n"
                "-- Chargé à la fin de monitors.lua. Ne pas éditer à la main.\n")
        for out, r in sorted(saved.items()):
            pos = f', position = "{r["position"]}"' if r.get("position") else ""
            f.write(f'hl.monitor({{ output = {json.dumps(out)}, mode = "{r["mode"]}", '
                    f'scale = {r["scale"]}{pos} }})\n')


def apply_rule(name, mode=None, scale_lua=None, position=None):
    # signale à monitor-hotplug.sh que le changement vient de nous (pas de notification)
    stamp = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "display-menu.stamp")
    open(stamp, "w").close()
    fields = [f'output = "{name}"']
    if mode:
        fields.append(f'mode = "{mode}"')
    if scale_lua:
        fields.append(f"scale = {scale_lua}")
    if position:
        fields.append(f'position = "{position}"')
    run(["hyprctl", "eval", f"hl.monitor({{ {', '.join(fields)} }})"])


def mode_of(mon):
    return f'{mon["width"]}x{mon["height"]}@{mon["refreshRate"]:.2f}'


def scale_of(mon):
    return lua_scale(Fraction(mon["scale"]).limit_denominator(120))


def logical(mon):
    """Taille de l'écran dans la disposition (tient compte de l'échelle et de la rotation)."""
    w, h = round(mon["width"] / mon["scale"]), round(mon["height"] / mon["scale"])
    return (h, w) if mon.get("transform", 0) % 2 else (w, h)


# --- Disposition des écrans à la souris ------------------------------------------------
class Arrangement(Gtk.DrawingArea):
    """Rectangles des écrans, à faire glisser. Au lâcher, l'écran se colle contre le plus
    proche (bord à bord, aligné s'il est près d'un alignement)."""

    PAD = 24

    def __init__(self, mons, on_change):
        super().__init__(content_height=300, hexpand=True)
        self.on_change = on_change
        self.set_cursor(Gdk.Cursor.new_from_name("grab"))
        self.rects = []
        for m in mons:
            w, h = logical(m)
            self.rects.append({"name": m["name"], "x": m["x"], "y": m["y"], "w": w, "h": h,
                               "label": "Intégré" if m["name"].startswith(INTERNAL_PREFIXES)
                               else (m.get("model") or m["name"]), "id": m["id"]})
        self.drag = None
        self.set_draw_func(self.draw)
        g = Gtk.GestureDrag()
        g.connect("drag-begin", self.begin)
        g.connect("drag-update", self.update)
        g.connect("drag-end", self.end)
        self.add_controller(g)

    def positions(self):
        return {r["name"]: (r["x"], r["y"]) for r in self.rects}

    # conversion logique <-> pixels de la zone de dessin
    def view(self):
        if self.drag:              # vue figée pendant le glissement : l'écran suit la souris
            return self.drag["view"]
        x0 = min(r["x"] for r in self.rects)
        y0 = min(r["y"] for r in self.rects)
        x1 = max(r["x"] + r["w"] for r in self.rects)
        y1 = max(r["y"] + r["h"] for r in self.rects)
        # de la place autour pour pouvoir poser un écran au-dessus / en dessous / à côté
        mx = max(r["w"] for r in self.rects) * 0.45
        my = max(r["h"] for r in self.rects) * 0.45
        x0, y0, x1, y1 = x0 - mx, y0 - my, x1 + mx, y1 + my
        W, H = self.get_width() - 2 * self.PAD, self.get_height() - 2 * self.PAD
        k = min(W / max(x1 - x0, 1), H / max(y1 - y0, 1))
        ox = self.PAD + (W - (x1 - x0) * k) / 2 - x0 * k
        oy = self.PAD + (H - (y1 - y0) * k) / 2 - y0 * k
        return k, ox, oy

    def draw(self, _a, cr, _w, _h):
        k, ox, oy = self.view()
        ctx = self.get_style_context()
        ok, accent = ctx.lookup_color("accent_bg_color")
        fg = self.get_color()
        for r in self.rects:
            x, y, w, h = ox + r["x"] * k, oy + r["y"] * k, r["w"] * k, r["h"] * k
            dragging = self.drag and self.drag["rect"] is r
            rounded(cr, x + 2, y + 2, w - 4, h - 4, 8)
            a = accent if ok else fg
            cr.set_source_rgba(a.red, a.green, a.blue, 0.55 if dragging else 0.30)
            cr.fill_preserve()
            cr.set_source_rgba(a.red, a.green, a.blue, 1)
            cr.set_line_width(2)
            cr.stroke()
            cr.set_source_rgba(fg.red, fg.green, fg.blue, 1)
            layout = self.create_pango_layout(f'{r["label"]}\n{r["w"]} × {r["h"]}')
            layout.set_alignment(Pango.Alignment.CENTER)
            tw, th = layout.get_pixel_size()
            cr.move_to(x + (w - tw) / 2, y + (h - th) / 2)
            PangoCairo.show_layout(cr, layout)

    def hit(self, px, py):
        k, ox, oy = self.view()
        for r in reversed(self.rects):
            if ox + r["x"] * k <= px <= ox + (r["x"] + r["w"]) * k and \
               oy + r["y"] * k <= py <= oy + (r["y"] + r["h"]) * k:
                return r
        return None

    def begin(self, _g, px, py):
        r = self.hit(px, py)
        if not r or len(self.rects) < 2:
            self.drag = None
            return
        self.drag = {"rect": r, "start": (r["x"], r["y"]), "view": self.view()}
        self.set_cursor(Gdk.Cursor.new_from_name("grabbing"))

    def update(self, _g, dx, dy):
        if not self.drag:
            return
        k, _, _ = self.view()
        r = self.drag["rect"]
        r["x"] = round(self.drag["start"][0] + dx / k)
        r["y"] = round(self.drag["start"][1] + dy / k)
        self.queue_draw()

    def end(self, _g, _dx, _dy):
        if not self.drag:
            return
        r = self.drag["rect"]
        start = self.drag["start"]
        self.drag = None
        self.set_cursor(Gdk.Cursor.new_from_name("grab"))
        snap(r, [q for q in self.rects if q is not r])
        dx, dy = min(q["x"] for q in self.rects), min(q["y"] for q in self.rects)
        for q in self.rects:          # la disposition commence toujours en 0,0
            q["x"] -= dx
            q["y"] -= dy
        self.queue_draw()
        if (r["x"], r["y"]) != start or dx or dy:
            self.on_change()


def overlaps(a, b):
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and \
        a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def snap(r, others):
    """Colle r contre l'écran le plus proche, sans chevauchement."""
    best, best_d = None, None
    for o in others:
        for side in ("left", "right", "top", "bottom"):
            if side in ("left", "right"):
                x = o["x"] - r["w"] if side == "left" else o["x"] + o["w"]
                y = min(max(r["y"], o["y"] - r["h"] + 1), o["y"] + o["h"] - 1)
                for target in (o["y"], o["y"] + o["h"] - r["h"], o["y"] + (o["h"] - r["h"]) // 2):
                    if abs(y - target) < max(o["h"], r["h"]) * 0.15:
                        y = target
                        break
            else:
                y = o["y"] - r["h"] if side == "top" else o["y"] + o["h"]
                x = min(max(r["x"], o["x"] - r["w"] + 1), o["x"] + o["w"] - 1)
                for target in (o["x"], o["x"] + o["w"] - r["w"], o["x"] + (o["w"] - r["w"]) // 2):
                    if abs(x - target) < max(o["w"], r["w"]) * 0.15:
                        x = target
                        break
            cand = dict(r, x=x, y=y)
            if any(overlaps(cand, q) for q in others):
                continue
            d = (x - r["x"]) ** 2 + (y - r["y"]) ** 2
            if best_d is None or d < best_d:
                best, best_d = (x, y), d
    if best:
        r["x"], r["y"] = best


def rounded(cr, x, y, w, h, rad):
    import math
    cr.new_sub_path()
    cr.arc(x + w - rad, y + rad, rad, -math.pi / 2, 0)
    cr.arc(x + w - rad, y + h - rad, rad, 0, math.pi / 2)
    cr.arc(x + rad, y + h - rad, rad, math.pi / 2, math.pi)
    cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
    cr.close_path()


class DisplaysPanel(Panel):
    id = "ecrans"
    title = "Écrans"
    icon = "video-display-symbolic"

    def build(self):
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.pref = Adw.PreferencesPage()
        self.groups = []
        tools = group("Disposition")
        tools.add(button_row("Étendre, dupliquer, un seul écran", "Menu d'affichage (Super+P)",
                             lambda: spawn(os.path.join(RACINE, "scripts", "display-menu.sh")),
                             "external-link-symbolic"))
        if have("nwg-displays"):
            tools.add(button_row("Placer les écrans à la souris", "nwg-displays",
                                 lambda: spawn("nwg-displays"), "external-link-symbolic"))
        self.tools = tools
        self.reset_group = group()
        self.reset_group.add(button_row("Revenir aux réglages par défaut",
                                        "Oublie les choix faits ici (règles de monitors.lua)",
                                        self.reset, "edit-undo-symbolic"))
        return self.pref

    def refresh(self):
        for g in self.groups:
            self.pref.remove(g)
        self.groups = []
        mons = hyprctl_json("monitors") or []
        if len(mons) > 1:
            g = self.arrangement_group(mons)
            self.pref.add(g)
            self.groups.append(g)
        for mon in mons:
            g = self.monitor_group(mon, len(mons) > 1)
            self.pref.add(g)
            self.groups.append(g)
        for g in (self.tools, self.reset_group):
            self.pref.add(g)
            self.groups.append(g)
        self.reset_group.set_visible(bool(load_saved()))

    def monitor_group(self, mon, several):
        internal = mon["name"].startswith(INTERNAL_PREFIXES)
        title = "Écran intégré" if internal else (mon.get("model") or mon["name"])
        g = group(title, f'{mon["name"]} · {mon.get("description", "")}')

        # Modes regroupés par résolution
        modes = {}
        for m in mon.get("availableModes", []):
            w, h, hz = parse_mode(m)
            modes.setdefault((w, h), []).append(hz)
        resolutions = sorted(modes, key=lambda r: -r[0] * r[1])
        cur_res = (mon["width"], mon["height"])
        if cur_res not in modes:
            modes[cur_res] = [mon["refreshRate"]]
            resolutions.insert(0, cur_res)

        state = {"res": cur_res, "hz": mon["refreshRate"], "scale": Fraction(mon["scale"]).limit_denominator(120)}
        res_labels = [f"{w} × {h}" + ("  (recommandée)" if i == 0 else "") for i, (w, h) in enumerate(resolutions)]
        res_row = Adw.ComboRow(title="Résolution", model=Gtk.StringList.new(res_labels))
        res_row.set_selected(resolutions.index(cur_res))
        hz_row = Adw.ComboRow(title="Fréquence")
        scale_row = Adw.ComboRow(title="Échelle", subtitle="Taille du texte et des fenêtres")

        def fill_hz():
            hzs = sorted(set(round(x, 2) for x in modes[state["res"]]), reverse=True)
            hz_row.hzs = hzs
            hz_row.set_model(Gtk.StringList.new([f"{x:.2f} Hz".replace(".00", "") for x in hzs]))
            best = min(range(len(hzs)), key=lambda i: abs(hzs[i] - state["hz"]))
            hz_row.set_selected(best)

        def fill_scales():
            scales = valid_scales(*state["res"]) or [Fraction(1)]
            scale_row.scales = scales
            scale_row.set_model(Gtk.StringList.new([scale_label(s) for s in scales]))
            best = min(range(len(scales)), key=lambda i: abs(scales[i] - state["scale"]))
            scale_row.set_selected(best)

        fill_hz()
        fill_scales()
        lock = {"on": False}

        def changed(*_):
            if lock["on"]:
                return
            lock["on"] = True
            new_res = resolutions[res_row.get_selected()]
            if new_res != state["res"]:
                state["res"] = new_res
                fill_hz()
                fill_scales()
            lock["on"] = False
            hz = hz_row.hzs[hz_row.get_selected()]
            scale = scale_row.scales[scale_row.get_selected()]
            self.try_apply(mon, f"{new_res[0]}x{new_res[1]}@{hz:g}", scale)

        for r in (res_row, hz_row, scale_row):
            r.connect("notify::selected", changed)
            g.add(r)

        logical = f'{round(mon["width"] / mon["scale"])} × {round(mon["height"] / mon["scale"])}'
        g.add(info_row("Taille logique", logical))
        if several:
            g.add(info_row("Position", f'{mon["x"]}, {mon["y"]}'))
        return g

    def confirm(self, on_keep, on_revert):
        """« Garder ces paramètres ? » avec retour automatique au bout de 15 s."""
        left = {"n": REVERT_SECONDS}
        dlg = Adw.AlertDialog(heading="Garder ces paramètres d'affichage ?",
                              body=f"Retour aux anciens réglages dans {left['n']} s")
        dlg.add_response("revert", "Annuler")
        dlg.add_response("keep", "Garder")
        dlg.set_response_appearance("keep", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("keep")
        dlg.set_close_response("revert")

        def tick():
            left["n"] -= 1
            if left["n"] <= 0:
                dlg.close()
                return False
            dlg.set_body(f"Retour aux anciens réglages dans {left['n']} s")
            return True
        timer = GLib.timeout_add_seconds(1, tick)

        def response(_d, r):
            if left["n"] > 0:
                GLib.source_remove(timer)
            on_keep() if r == "keep" else on_revert()
            GLib.timeout_add(600, lambda: (self.refresh(), False)[1])
        dlg.connect("response", response)
        dlg.present(self.pref.get_root())

    def try_apply(self, mon, mode, scale):
        name, old_mode, old_scale = mon["name"], mode_of(mon), scale_of(mon)
        apply_rule(name, mode, lua_scale(scale))

        def keep():
            saved = load_saved()
            entry = saved.setdefault(key_for(mon), {})
            entry.update(mode=mode, scale=lua_scale(scale))
            write_saved(saved)
            toast(self.pref, "Réglages d'affichage enregistrés")
        self.confirm(keep, lambda: apply_rule(name, old_mode, old_scale))

    def arrangement_group(self, mons):
        g = group("Disposition", "Fais glisser les écrans pour les placer comme sur ton bureau")
        apply_btn = Gtk.Button(label="Appliquer", css_classes=["suggested-action"],
                               valign=Gtk.Align.CENTER, visible=False)
        g.set_header_suffix(apply_btn)
        frame = Gtk.Frame(css_classes=["view"])
        area = Arrangement(mons, lambda: apply_btn.set_visible(True))
        frame.set_child(area)
        g.add(frame)

        def apply(*_):
            apply_btn.set_visible(False)
            old = {m["name"]: f'{m["x"]}x{m["y"]}' for m in mons}
            new = {n: f"{x}x{y}" for n, (x, y) in area.positions().items()}
            for n, pos in new.items():
                apply_rule(n, position=pos)

            def keep():
                saved = load_saved()
                for m in mons:
                    e = saved.setdefault(key_for(m), {})
                    e.setdefault("mode", mode_of(m))
                    e.setdefault("scale", scale_of(m))
                    e["position"] = new[m["name"]]
                write_saved(saved)
                toast(self.pref, "Disposition enregistrée")

            def revert():
                for n, pos in old.items():
                    apply_rule(n, position=pos)
            self.confirm(keep, revert)
        apply_btn.connect("clicked", apply)
        return g

    def reset(self):
        write_saved({})
        run(["hyprctl", "reload"])
        toast(self.pref, "Réglages d'affichage par défaut rétablis")
        GLib.timeout_add(800, lambda: (self.refresh(), False)[1])
