"""Réseau : Wi-Fi (activer, choisir un réseau), connexions filaires, réglages avancés."""
import re

from gi.repository import Adw, GLib, Gtk

from common import button_row, group, ok, page, run, run_async, spawn, toast
from panels import Panel, RowList


def split_terse(line):
    """Découpe une ligne « nmcli -t » (les « : » des valeurs sont échappés en « \\: »)."""
    return [p.replace("\\:", ":") for p in re.split(r"(?<!\\):", line)]


def signal_icon(s):
    level = "excellent" if s > 75 else "good" if s > 50 else "ok" if s > 25 else "weak"
    return f"network-wireless-signal-{level}-symbolic"


class NetworkPanel(Panel):
    id = "reseau"
    title = "Réseau"
    icon = "network-wireless-symbolic"

    def build(self):
        self.wifi_switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.wifi_handler = self.wifi_switch.connect("notify::active", self.on_wifi_toggled)
        self.spinner = Adw.Spinner(visible=False)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", css_classes=["flat"],
                             tooltip_text="Rechercher les réseaux", valign=Gtk.Align.CENTER)
        refresh.connect("clicked", lambda *_: self.scan(rescan=True))
        suffix = Gtk.Box(spacing=6)
        for w in (self.spinner, refresh, self.wifi_switch):
            suffix.append(w)
        self.refresh_btn = refresh

        self.wifi_group = group("Wi-Fi", suffix=suffix)
        self.wifi_rows = RowList(self.wifi_group)
        self.wired_group = group("Filaire")
        self.wired_rows = RowList(self.wired_group)

        adv = group("Avancé")
        adv.add(button_row("Connexions, VPN, adresse IP fixe…",
                           "Éditeur de connexions de NetworkManager",
                           lambda: spawn("nm-connection-editor"), "external-link-symbolic"))
        return page(self.wifi_group, self.wired_group, adv)

    def refresh(self):
        self.scan(rescan=False)

    # --- Lecture de l'état -----------------------------------------------------
    def scan(self, rescan):
        self.spinner.set_visible(True)
        cmd = "nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device; echo ---; nmcli -t radio wifi; echo ---; " \
              f"nmcli -t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list --rescan {'yes' if rescan else 'auto'}"
        run_async(cmd, self.update, timeout=30)

    def update(self, out):
        self.spinner.set_visible(False)
        parts = out.split("---\n")
        devices = [split_terse(l) for l in parts[0].splitlines() if l] if parts else []
        radio_on = len(parts) > 1 and parts[1].strip() == "enabled"
        wifi_devs = [d for d in devices if len(d) > 1 and d[1] == "wifi"]

        # Wi-Fi
        self.wifi_switch.handler_block(self.wifi_handler)
        self.wifi_switch.set_active(radio_on and bool(wifi_devs))
        self.wifi_switch.handler_unblock(self.wifi_handler)
        self.wifi_switch.set_sensitive(bool(wifi_devs))
        self.refresh_btn.set_sensitive(bool(wifi_devs) and radio_on)
        rows = []
        if not wifi_devs:
            self.wifi_group.set_description("Aucune carte Wi-Fi détectée")
        elif not radio_on:
            self.wifi_group.set_description("Wi-Fi désactivé")
        else:
            self.wifi_group.set_description(None)
            seen = set()
            nets = []
            for line in (parts[2].splitlines() if len(parts) > 2 else []):
                f = split_terse(line)
                if len(f) < 4 or not f[3] or f[3] in seen:
                    continue
                seen.add(f[3])
                nets.append((f[0] == "*", int(f[1] or 0), f[2], f[3]))
            nets.sort(key=lambda n: (not n[0], -n[1]))
            known = set(run(["nmcli", "-t", "-f", "NAME", "connection", "show"]).splitlines())
            for in_use, sig, sec, ssid in nets:
                rows.append(self.net_row(in_use, sig, sec, ssid, ssid in known))
            if not nets:
                rows.append(Adw.ActionRow(title="Aucun réseau trouvé",
                                          subtitle="Clique sur ⟳ pour relancer la recherche"))
        self.wifi_rows.set(rows)

        # Filaire
        rows = []
        for d in devices:
            if len(d) < 4 or d[1] != "ethernet":
                continue
            connected = d[2] == "connected"
            ip = ""
            if connected:
                ip = run(["nmcli", "-g", "IP4.ADDRESS", "device", "show", d[0]]).split("|")[0].strip()
            row = Adw.ActionRow(title=f"Filaire ({d[0]})",
                                subtitle=f"Connecté · {ip}" if connected else "Câble débranché"
                                if d[2] == "unavailable" else "Déconnecté")
            row.add_prefix(Gtk.Image(icon_name="network-wired-symbolic"))
            rows.append(row)
        self.wired_group.set_visible(bool(rows))
        self.wired_rows.set(rows)

    def net_row(self, in_use, sig, sec, ssid, known):
        secured = sec not in ("", "--")
        sub = "Connecté" if in_use else ("Enregistré" if known else "")
        if secured:
            sub = (sub + " · " if sub else "") + sec
        row = Adw.ActionRow(title=GLib.markup_escape_text(ssid), subtitle=sub, activatable=not in_use)
        row.add_prefix(Gtk.Image(icon_name=signal_icon(sig)))
        if secured:
            row.add_suffix(Gtk.Image(icon_name="channel-secure-symbolic", css_classes=["dim-label"]))
        if in_use:
            row.add_suffix(Gtk.Image(icon_name="object-select-symbolic"))
            disc = Gtk.Button(label="Déconnecter", css_classes=["flat"], valign=Gtk.Align.CENTER)
            disc.connect("clicked", lambda *_: self.disconnect(ssid))
            row.add_suffix(disc)
        if known and not in_use:
            forget = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"],
                                tooltip_text="Oublier ce réseau", valign=Gtk.Align.CENTER)
            forget.connect("clicked", lambda *_: self.forget(ssid))
            row.add_suffix(forget)
        row.connect("activated", lambda *_: self.connect_to(ssid, secured, known))
        return row

    # --- Actions ---------------------------------------------------------------
    def on_wifi_toggled(self, sw, _p):
        run_async(["nmcli", "radio", "wifi", "on" if sw.get_active() else "off"],
                  lambda _o: self.scan(rescan=False))

    def connect_to(self, ssid, secured, known):
        if known or not secured:
            cmd = ["nmcli", "connection", "up", "id", ssid] if known else \
                  ["nmcli", "device", "wifi", "connect", ssid]
            self.do_connect(ssid, cmd)
            return
        entry = Gtk.PasswordEntry(show_peek_icon=True, activates_default=True)
        dlg = Adw.AlertDialog(heading=f"Connexion à « {ssid} »",
                              body="Mot de passe du réseau Wi-Fi", extra_child=entry)
        dlg.add_response("cancel", "Annuler")
        dlg.add_response("connect", "Se connecter")
        dlg.set_response_appearance("connect", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("connect")

        def resp(_d, r):
            if r == "connect" and entry.get_text():
                self.do_connect(ssid, ["nmcli", "device", "wifi", "connect", ssid,
                                       "password", entry.get_text()])
        dlg.connect("response", resp)
        dlg.present(self.wifi_group.get_root())

    def do_connect(self, ssid, cmd):
        self.spinner.set_visible(True)
        toast(self.wifi_group, f"Connexion à {ssid}…")

        def done(success):
            toast(self.wifi_group, f"Connecté à {ssid}" if success else f"Échec de connexion à {ssid}")
            self.scan(rescan=False)
        run_async(cmd, done, timeout=45, check=True)

    def disconnect(self, ssid):
        run_async(["nmcli", "connection", "down", "id", ssid], lambda _o: self.scan(False))

    def forget(self, ssid):
        if ok(["nmcli", "connection", "delete", "id", ssid]):
            toast(self.wifi_group, f"Réseau oublié : {ssid}")
        self.scan(rescan=False)

