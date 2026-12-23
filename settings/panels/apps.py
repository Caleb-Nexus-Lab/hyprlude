"""Applications par défaut (même liste de types que scripts/set-default-apps.sh)."""
from gi.repository import Adw, Gio, Gtk

from common import group, page, run, toast
from panels import Panel

# (titre, icône, type « représentatif », tous les types concernés)
GROUPS = [
    ("Navigateur web", "web-browser-symbolic", "x-scheme-handler/https",
     "x-scheme-handler/http x-scheme-handler/https x-scheme-handler/about "
     "x-scheme-handler/unknown text/html application/xhtml+xml"),
    ("Fichiers et dossiers", "folder-symbolic", "inode/directory", "inode/directory"),
    ("Images", "image-x-generic-symbolic", "image/png",
     "image/png image/jpeg image/gif image/webp image/bmp image/tiff image/svg+xml "
     "image/avif image/x-icon image/heif"),
    ("Vidéos", "video-x-generic-symbolic", "video/mp4",
     "video/mp4 video/x-matroska video/webm video/quicktime video/x-msvideo video/mpeg "
     "video/ogg video/x-flv video/3gpp"),
    ("Musique", "audio-x-generic-symbolic", "audio/mpeg",
     "audio/mpeg audio/flac audio/ogg audio/x-vorbis+ogg audio/opus audio/wav audio/x-wav "
     "audio/aac audio/mp4 audio/x-m4a"),
    ("PDF et livres", "x-office-document-symbolic", "application/pdf",
     "application/pdf application/epub+zip application/x-cbz application/vnd.comicbook+zip"),
    ("Texte et code", "text-x-generic-symbolic", "text/plain",
     "text/plain text/markdown text/x-log text/csv application/json application/xml "
     "application/x-shellscript text/x-python text/x-csrc text/x-chdr text/x-c++src "
     "text/x-rust text/x-lua application/x-yaml application/toml text/css text/javascript "
     "application/javascript"),
    ("Archives", "package-x-generic-symbolic", "application/zip",
     "application/zip application/x-7z-compressed application/x-tar application/gzip "
     "application/x-compressed-tar application/x-xz application/x-xz-compressed-tar "
     "application/x-bzip2 application/x-zstd-compressed-tar application/vnd.rar application/x-rar"),
]


class AppsPanel(Panel):
    id = "applis"
    title = "Applications par défaut"
    icon = "application-x-executable-symbolic"

    def build(self):
        g = group("Ouvrir avec", "Utilisé par Thunar, les liens, xdg-open…")
        for title, icon, rep, mimes in GROUPS:
            g.add(self.row(title, icon, rep, mimes.split()))
        return page(g)

    def row(self, title, icon, rep, mimes):
        apps = Gio.AppInfo.get_all_for_type(rep)
        # garder l'ordre mais sans doublons ni applis cachées
        seen, uniq = set(), []
        default = Gio.AppInfo.get_default_for_type(rep, False)
        for a in ([default] if default else []) + list(apps):
            if a.get_id() not in seen and (a.should_show() or a is default):
                seen.add(a.get_id())
                uniq.append(a)
        row = Adw.ComboRow(title=title)
        row.add_prefix(Gtk.Image(icon_name=icon))
        if not uniq:
            row.set_subtitle("Aucune application installée pour ce type")
            row.set_sensitive(False)
            return row
        row.set_model(Gtk.StringList.new([a.get_display_name() for a in uniq]))
        if default:
            idx = next((i for i, a in enumerate(uniq) if a.get_id() == default.get_id()), None)
            if idx is not None:
                row.set_selected(idx)

        def changed(r, _p):
            app = uniq[r.get_selected()]
            for m in mimes:
                try:
                    app.set_as_default_for_type(m)
                except Exception:   # type inconnu du système : ignoré
                    pass
            if rep.startswith("x-scheme-handler/http"):
                run(["xdg-settings", "set", "default-web-browser", app.get_id()])
            toast(row, f"{title} : {app.get_display_name()}")
        row.connect("notify::selected", changed)
        return row
