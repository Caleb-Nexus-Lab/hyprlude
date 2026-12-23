"""Son : sortie et entrée (périphérique, volume, muet), volume par application.
Se met à jour tout seul (pactl subscribe) quand le son change ailleurs."""
import json

from gi.repository import Adw, Gio, GLib, Gtk

from common import button_row, group, page, run, spawn
from panels import Panel, RowList


def pactl_json(*args):
    try:
        return json.loads(run(["pactl", "-f", "json", *args]) or "[]")
    except json.JSONDecodeError:
        return []


def percent(vol):
    try:
        vals = [int(c["value_percent"].rstrip("%")) for c in vol.values()]
        return round(sum(vals) / len(vals))
    except (AttributeError, KeyError, ValueError, ZeroDivisionError):
        return 0


def recently(t, seconds=0.8):
    return GLib.get_monotonic_time() - t < seconds * 1_000_000


class Device:
    """Ligne périphérique (liste déroulante) + volume + muet, pour sink ou source."""

    def __init__(self, kind, title, icon):
        self.kind = kind            # "sink" | "source"
        self.touched = 0
        self.names = []
        self.updating = False
        self.group = group(title)

        self.combo = Adw.ComboRow(title="Périphérique", model=Gtk.StringList())
        self.combo.connect("notify::selected", self.on_select)
        self.group.add(self.combo)

        self.vol_row = Adw.ActionRow(title="Volume")
        self.mute = Gtk.ToggleButton(icon_name=icon, valign=Gtk.Align.CENTER,
                                     css_classes=["flat"], tooltip_text="Couper / rétablir")
        self.mute.connect("toggled", self.on_mute)
        self.vol_row.add_prefix(self.mute)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.scale.set_hexpand(True)
        self.scale.set_draw_value(True)
        self.scale.set_value_pos(Gtk.PositionType.RIGHT)
        self.scale.set_format_value_func(lambda _s, v: f"{v:.0f} %")
        self.scale.connect("value-changed", self.on_volume)
        self.vol_row.add_suffix(self.scale)
        self.group.add(self.vol_row)
        self.icon = icon

    def update(self, devs, default):
        self.updating = True
        names = [d["name"] for d in devs]
        if names != self.names:
            self.names = names
            self.combo.set_model(Gtk.StringList.new([d["description"] for d in devs]))
        cur = next((d for d in devs if d["name"] == default), devs[0] if devs else None)
        self.group.set_visible(cur is not None)
        if cur:
            self.combo.set_selected(names.index(cur["name"]))
            if not recently(self.touched):        # ne pas contrarier un glissement en cours
                self.scale.set_value(percent(cur["volume"]))
            self.mute.set_active(cur["mute"])
            self.mute.set_icon_name(f"{self.icon.rsplit('-', 1)[0]}-muted-symbolic"
                                    if cur["mute"] and self.kind == "sink" else
                                    "microphone-disabled-symbolic" if cur["mute"] else self.icon)
            self.current = cur["name"]
        self.updating = False

    def on_select(self, row, _p):
        if self.updating or not self.names:
            return
        i = row.get_selected()
        if 0 <= i < len(self.names):
            run(["pactl", f"set-default-{self.kind}", self.names[i]])

    def on_volume(self, s):
        if not self.updating:
            self.touched = GLib.get_monotonic_time()
            run(["pactl", f"set-{self.kind}-volume", f"@DEFAULT_{self.kind.upper()}@",
                 f"{int(s.get_value())}%"])

    def on_mute(self, b):
        if not self.updating:
            run(["pactl", f"set-{self.kind}-mute", f"@DEFAULT_{self.kind.upper()}@",
                 "1" if b.get_active() else "0"])


class SoundPanel(Panel):
    id = "son"
    title = "Son"
    icon = "audio-speakers-symbolic"

    def build(self):
        self.out = Device("sink", "Sortie", "audio-volume-high-symbolic")
        self.inp = Device("source", "Entrée", "audio-input-microphone-symbolic")
        self.apps_group = group("Applications", "Volume de chaque application qui joue du son")
        self.app_rows = RowList(self.apps_group)
        adv = group("Avancé")
        adv.add(button_row("Mixeur détaillé", "pavucontrol : profils de la carte son, balance…",
                           lambda: spawn("pavucontrol"), "external-link-symbolic"))
        self.pending = 0
        self.app_scales = None
        self.watch()
        return page(self.out.group, self.inp.group, self.apps_group, adv)

    def refresh(self):
        sinks = pactl_json("list", "sinks")
        sources = [s for s in pactl_json("list", "sources")
                   if not s["name"].endswith(".monitor")]
        self.out.update(sinks, run(["pactl", "get-default-sink"]).strip())
        self.inp.update(sources, run(["pactl", "get-default-source"]).strip())
        self.update_apps()

    def update_apps(self):
        streams = pactl_json("list", "sink-inputs")
        indices = [si["index"] for si in streams]
        if self.app_scales is not None and indices == list(self.app_scales):           # mêmes flux : on met juste à jour
            for si in streams:
                scale, touched = self.app_scales[si["index"]]
                if not recently(touched[0]):
                    scale.set_value(percent(si.get("volume", {})))
            return
        rows, self.app_scales = [], {}
        for si in streams:
            props = si.get("properties", {})
            name = props.get("application.name") or props.get("media.name") or "Application"
            row = Adw.ActionRow(title=GLib.markup_escape_text(name),
                                subtitle=GLib.markup_escape_text(props.get("media.name", "")))
            row.add_prefix(Gtk.Image(icon_name=props.get("application.icon_name",
                                                         "audio-x-generic-symbolic"),
                                     pixel_size=24))
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
            scale.set_value(percent(si.get("volume", {})))
            scale.set_hexpand(True)
            scale.set_size_request(200, -1)
            touched = [0]

            def changed(s, i=si["index"], t=touched):
                t[0] = GLib.get_monotonic_time()
                run(["pactl", "set-sink-input-volume", str(i), f"{int(s.get_value())}%"])
            scale.connect("value-changed", changed)
            row.add_suffix(scale)
            rows.append(row)
            self.app_scales[si["index"]] = (scale, touched)
        if not rows:
            rows = [Adw.ActionRow(title="Aucune application ne joue de son")]
        self.app_rows.set(rows)

    # Mise à jour automatique : « pactl subscribe » signale chaque changement
    def watch(self):
        try:
            self.proc = Gio.Subprocess.new(["pactl", "subscribe"], Gio.SubprocessFlags.STDOUT_PIPE)
        except GLib.Error:
            return
        self.stream = Gio.DataInputStream.new(self.proc.get_stdout_pipe())
        self.stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self.on_event)

    def on_event(self, stream, res):
        try:
            line, _ = stream.read_line_finish_utf8(res)
        except GLib.Error:
            return
        if line is None:
            return
        if any(k in line for k in ("sink", "source", "server")) and not self.pending:
            # plusieurs événements arrivent d'un coup : un seul rafraîchissement
            self.pending = GLib.timeout_add(150, self.debounced)
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self.on_event)

    def debounced(self):
        self.pending = 0
        self.refresh()
        return False
