"""Bluetooth : activer, appareils appairés (connecter / oublier), recherche + appairage.
Les demandes de code PIN / confirmation sont affichées par blueman-applet."""
import re

from gi.repository import Adw, GLib, Gtk

from common import button_row, group, have, page, run, run_async, spawn, toast
from panels import Panel, RowList

SCAN_SECONDS = 12
ICONS = {
    "audio-headset": "audio-headset-symbolic", "audio-headphones": "audio-headphones-symbolic",
    "audio-card": "audio-speakers-symbolic", "input-mouse": "input-mouse-symbolic",
    "input-keyboard": "input-keyboard-symbolic", "input-gaming": "input-gaming-symbolic",
    "input-tablet": "input-tablet-symbolic", "phone": "phone-symbolic",
    "computer": "computer-symbolic",
}


def devices(filter_=None):
    out = run(["bluetoothctl", "devices"] + ([filter_] if filter_ else []))
    res = []
    for line in out.splitlines():
        m = re.match(r"Device (\S+) (.*)", line)
        if m:
            res.append((m.group(1), m.group(2)))
    return res


def info(mac):
    out = run(["bluetoothctl", "info", mac])
    d = {}
    for line in out.splitlines():
        m = re.match(r"\s*([\w ]+): (.*)", line)
        if m:
            d.setdefault(m.group(1), m.group(2))
    return d


class BluetoothPanel(Panel):
    id = "bluetooth"
    title = "Bluetooth"
    icon = "bluetooth-active-symbolic"

    def build(self):
        self.stack = Gtk.Stack()
        self.status = Adw.StatusPage(icon_name="bluetooth-disabled-symbolic")
        self.stack.add_named(self.status, "status")

        self.power = Adw.SwitchRow(title="Bluetooth")
        self.power_handler = self.power.connect("notify::active", self.on_power)
        top = group()
        top.add(self.power)

        self.paired_group = group("Mes appareils")
        self.paired_rows = RowList(self.paired_group)

        self.spinner = Adw.Spinner(visible=False)
        self.scan_btn = Gtk.Button(label="Rechercher", css_classes=["flat"], valign=Gtk.Align.CENTER)
        self.scan_btn.connect("clicked", lambda *_: self.scan())
        suffix = Gtk.Box(spacing=6)
        suffix.append(self.spinner)
        suffix.append(self.scan_btn)
        self.other_group = group("Ajouter un appareil",
                                 "Mets l'appareil en mode appairage, puis lance une recherche",
                                 suffix)
        self.other_rows = RowList(self.other_group)

        adv = group("Avancé")
        adv.add(button_row("Gestionnaire Bluetooth", "Blueman : envoi de fichiers, profils audio…",
                           lambda: spawn("blueman-manager"), "external-link-symbolic"))
        self.adv_status = adv
        self.stack.add_named(page(top, self.paired_group, self.other_group, adv), "main")
        return self.stack

    def refresh(self):
        if not have("bluetoothctl"):
            self.status.set_title("Outils Bluetooth absents")
            self.status.set_description("Installer bluez-utils et démarrer le service :\n"
                                        "<tt>sudo pacman -S bluez-utils\n"
                                        "sudo systemctl enable --now bluetooth</tt>")
            self.stack.set_visible_child_name("status")
            return
        run_async(["bluetoothctl", "show"], self.update)

    def update(self, show):
        if "Controller" not in show:
            self.status.set_title("Aucun adaptateur Bluetooth")
            self.status.set_description("Pas de matériel Bluetooth, ou service arrêté :\n"
                                        "<tt>sudo systemctl enable --now bluetooth</tt>")
            self.stack.set_visible_child_name("status")
            return
        self.stack.set_visible_child_name("main")
        powered = "Powered: yes" in show
        self.power.handler_block(self.power_handler)
        self.power.set_active(powered)
        self.power.handler_unblock(self.power_handler)
        self.paired_group.set_visible(powered)
        self.other_group.set_visible(powered)
        if powered:
            self.list_devices()

    def list_devices(self):
        paired = devices("Paired")
        paired_macs = {m for m, _ in paired}
        rows = [self.paired_row(mac, name) for mac, name in paired]
        if not rows:
            rows = [Adw.ActionRow(title="Aucun appareil appairé")]
        self.paired_rows.set(rows)

        others = []
        for mac, name in devices():
            if mac in paired_macs or name == mac.replace(":", "-"):
                continue      # déjà connu, ou appareil sans nom (inutile)
            others.append(self.new_row(mac, name))
        self.other_rows.set(others)

    def paired_row(self, mac, name):
        d = info(mac)
        connected = d.get("Connected") == "yes"
        sub = "Connecté" if connected else "Non connecté"
        batt = re.search(r"\((\d+)\)", d.get("Battery Percentage", ""))
        if batt:
            sub += f" · batterie {batt.group(1)} %"
        row = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=sub)
        row.add_prefix(Gtk.Image(icon_name=ICONS.get(d.get("Icon", ""), "bluetooth-active-symbolic")))
        sw = Gtk.Switch(active=connected, valign=Gtk.Align.CENTER,
                        tooltip_text="Connecter / déconnecter")
        sw.connect("notify::active", lambda s, _p: self.set_connected(mac, name, s.get_active()))
        forget = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"],
                            tooltip_text="Oublier cet appareil", valign=Gtk.Align.CENTER)
        forget.connect("clicked", lambda *_: self.forget(mac, name))
        row.add_suffix(forget)
        row.add_suffix(sw)
        return row

    def new_row(self, mac, name):
        d = info(mac)
        row = Adw.ActionRow(title=GLib.markup_escape_text(name), subtitle=mac)
        row.add_prefix(Gtk.Image(icon_name=ICONS.get(d.get("Icon", ""), "bluetooth-active-symbolic")))
        btn = Gtk.Button(label="Appairer", css_classes=["suggested-action"], valign=Gtk.Align.CENTER)
        btn.connect("clicked", lambda *_: self.pair(mac, name, btn))
        row.add_suffix(btn)
        return row

    # --- Actions ---------------------------------------------------------------
    def on_power(self, row, _p):
        cmd = "rfkill unblock bluetooth; bluetoothctl power on" if row.get_active() \
            else "bluetoothctl power off"
        run_async(cmd, lambda _o: self.refresh())

    def scan(self):
        self.spinner.set_visible(True)
        self.scan_btn.set_sensitive(False)
        toast(self.other_group, f"Recherche pendant {SCAN_SECONDS} s…")
        # rafraîchit la liste pendant la recherche
        tick = GLib.timeout_add_seconds(3, lambda: (self.list_devices(), True)[1])

        def done(_o):
            GLib.source_remove(tick)
            self.spinner.set_visible(False)
            self.scan_btn.set_sensitive(True)
            self.list_devices()
        run_async(["bluetoothctl", "--timeout", str(SCAN_SECONDS), "scan", "on"], done,
                  timeout=SCAN_SECONDS + 5)

    def pair(self, mac, name, btn):
        btn.set_sensitive(False)
        btn.set_label("Appairage…")
        cmd = (f"bluetoothctl --timeout 30 pair {mac} | grep -qE 'Pairing successful|AlreadyExists' "
               f"&& bluetoothctl trust {mac} >/dev/null && bluetoothctl connect {mac} | grep -q successful")

        def done(success):
            toast(self.other_group, f"Connecté : {name}" if success else
                  f"Échec avec {name} (mode appairage ? code refusé ?)")
            self.list_devices()
        run_async(cmd, done, timeout=60, check=True)

    def set_connected(self, mac, name, on):
        def done(success):
            if not success:
                toast(self.paired_group, f"Impossible de joindre {name} (allumé et à portée ?)")
            self.list_devices()
        cmd = f"bluetoothctl {'connect' if on else 'disconnect'} {mac} | grep -qE 'successful|Successful'"
        run_async(cmd, done, timeout=30, check=True)

    def forget(self, mac, name):
        run_async(["bluetoothctl", "remove", mac],
                  lambda _o: (toast(self.paired_group, f"Appareil oublié : {name}"),
                              self.list_devices()))
