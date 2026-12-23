"""À propos : matériel, système, versions, espace disque."""
import os
import platform
import re
import shutil

from gi.repository import Adw, GLib, Gtk

from common import group, info_row, page, run
from panels import Panel


def read(path):
    try:
        return open(path).read().strip()
    except OSError:
        return ""


def os_name():
    m = re.search(r'^PRETTY_NAME="?([^"\n]*)', read("/etc/os-release"), re.M)
    return m.group(1) if m else platform.system()


def cpu():
    m = re.search(r"^model name\s*:\s*(.*)$", read("/proc/cpuinfo"), re.M)
    name = re.sub(r"\s+", " ", m.group(1)) if m else platform.processor()
    return f"{name} × {os.cpu_count()}"


def ram():
    m = re.search(r"MemTotal:\s*(\d+)", read("/proc/meminfo"))
    return f"{int(m.group(1)) / 1024 / 1024:.1f} Go" if m else "?"


def gpu():
    out = run(["lspci"])
    gpus = [re.sub(r"^.*?: ", "", l) for l in out.splitlines()
            if re.search(r"VGA|3D controller|Display controller", l)]
    return "\n".join(gpus) or "?"


def disk():
    u = shutil.disk_usage("/")
    return f"{(u.total - u.free) / 1e9:.0f} Go utilisés sur {u.total / 1e9:.0f} Go"


def model():
    vendor = read("/sys/class/dmi/id/sys_vendor")
    product = read("/sys/class/dmi/id/product_version") or read("/sys/class/dmi/id/product_name")
    if "QEMU" in vendor or "QEMU" in product:
        return "Machine virtuelle (QEMU/KVM)"
    return f"{vendor} {product}".strip() or "?"


def uptime():
    try:
        s = int(float(read("/proc/uptime").split()[0]))
    except (ValueError, IndexError):
        return "?"
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    return (f"{d} j " if d else "") + f"{h} h {s // 60:02d} min"


class AboutPanel(Panel):
    id = "apropos"
    title = "À propos"
    icon = "help-about-symbolic"

    def build(self):
        head = Adw.PreferencesGroup()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_bottom=12)
        box.append(Gtk.Image(icon_name="archlinux-logo", pixel_size=96)
                   if Gtk.IconTheme.get_for_display(box.get_display()).has_icon("archlinux-logo")
                   else Gtk.Image(icon_name="computer-symbolic", pixel_size=96))
        box.append(Gtk.Label(label=GLib.get_host_name(), css_classes=["title-1"]))
        box.append(Gtk.Label(label=model(), css_classes=["dim-label"]))
        head.add(box)

        hw = group("Matériel")
        for t, v in (("Processeur", cpu()), ("Mémoire", ram()), ("Carte graphique", gpu()),
                     ("Disque", disk())):
            hw.add(info_row(t, v))

        sysg = group("Système")
        hypr = run(["hyprctl", "version"]).splitlines()
        hypr = re.sub(r"^Hyprland\s*", "", hypr[0]).split(" built")[0] if hypr else "?"
        session = os.environ.get("XDG_SESSION_TYPE", "?")
        for t, v in (("Système", os_name()), ("Noyau", platform.release()),
                     ("Bureau", f"Hyprland {hypr} ({session})"),
                     ("Allumé depuis", uptime())):
            sysg.add(info_row(t, v))
        return page(head, hw, sysg)
