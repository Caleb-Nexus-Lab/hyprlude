"""Raccourcis clavier : liste (lue dans Hyprland), modification, désactivation, ajout de
raccourcis personnels qui lancent une commande.

Enregistré dans hypr/binds.json -> hypr/binds.lua, lu par hyprland.lua : chaque
raccourci y est repéré par sa description (option « description » de hl.bind)."""
import json
import os
import re

from gi.repository import Adw, Gdk, GLib, Gtk

from common import RACINE, hyprctl_json, run, toast
from panels import Panel

BINDS_JSON = os.path.join(RACINE, "hypr", "binds.json")
BINDS_LUA = os.path.join(RACINE, "hypr", "binds.lua")

# bits de modificateurs Hyprland (modmask) -> nom Hyprland, nom affiché
MODS = [(64, "SUPER", "Super"), (4, "CTRL", "Ctrl"), (8, "ALT", "Alt"), (1, "SHIFT", "Maj")]
MOD_BITS = {name: bit for bit, name, _ in MODS}
KEYS = {"Return": "Entrée", "Escape": "Échap", "left": "←", "right": "→", "up": "↑",
        "down": "↓", "Left": "←", "Right": "→", "Up": "↑", "Down": "↓",
        "mouse_down": "Molette ↓", "mouse_up": "Molette ↑", "mouse:272": "Clic gauche",
        "mouse:273": "Clic droit", "space": "Espace", "Tab": "Tab", "BackSpace": "Retour arr.",
        "Delete": "Suppr", "Print": "Impr écran", "Home": "Début", "End": "Fin",
        "Page_Up": "Page ↑", "Page_Down": "Page ↓",
        "XF86AudioRaiseVolume": "Volume +", "XF86AudioLowerVolume": "Volume −",
        "XF86AudioMute": "Muet", "XF86AudioMicMute": "Micro muet",
        "XF86MonBrightnessUp": "Luminosité +", "XF86MonBrightnessDown": "Luminosité −",
        "XF86AudioNext": "Suivant ⏭", "XF86AudioPrev": "Précédent ⏮",
        "XF86AudioPlay": "Lecture ⏯", "XF86AudioPause": "Pause ⏯"}
DIGITS = "&é\"'(-è_çà"           # rangée des chiffres AZERTY (codes 10 à 19)
MODIFIER_KEYS = {"Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L",
                 "Super_R", "Meta_L", "Meta_R", "ISO_Level3_Shift", "Hyper_L", "Hyper_R",
                 "Caps_Lock", "Num_Lock"}
# Super (+ Maj) + rangée des chiffres : un raccourci par écran, regroupés en une ligne
WORKSPACE_RE = re.compile(r"(Aller à l'écran|Envoyer la fenêtre sur l'écran) (\d+)$")
SECTIONS = [("Applications", ("terminal", "fichiers", "lanceur", "paramètres", "presse-papier",
                              "capture", "affichage", "verrouiller", "déconnecter")),
            ("Fenêtres", ("fenêtre", "mosaïque", "découpe", "scratchpad")),
            ("Écrans et bureaux", ("bureau", "l'écran")),
            ("Fond d'écran", ("fond",)),
            ("Son, luminosité et lecture", ("volume", "son", "micro", "luminosité", "piste",
                                             "lecture"))]


# --- Fichier des modifications -----------------------------------------------------
def load():
    try:
        with open(BINDS_JSON) as f:
            d = json.load(f)
    except (OSError, json.JSONDecodeError):
        d = {}
    d.setdefault("changed", {})
    d.setdefault("custom", [])
    return d


def save(d):
    with open(BINDS_JSON, "w") as f:
        json.dump(d, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")

    def lua_str(s):
        return json.dumps(s, ensure_ascii=False)
    lines = ["-- Généré par l'appli Paramètres (panneau Raccourcis clavier) depuis binds.json.",
             "-- Lu par hyprland.lua. Ne pas éditer à la main.", "return {", "    changed = {"]
    for desc, keys in sorted(d["changed"].items()):
        lines.append(f"        [{lua_str(desc)}] = {'false' if keys is False else lua_str(keys)},")
    lines += ["    },", "    custom = {"]
    for c in d["custom"]:
        lines.append(f"        {{ keys = {lua_str(c['keys'])}, command = {lua_str(c['command'])}, "
                     f"description = {lua_str(c['description'])} }},")
    lines += ["    },", "}", ""]
    with open(BINDS_LUA, "w") as f:
        f.write("\n".join(lines))
    run(["hyprctl", "reload"])


# --- Touches : format Hyprland <-> affichage --------------------------------------
def key_display(key, keycode=0):
    if keycode and not key:
        i = keycode - 10
        return f"{DIGITS[i]}" if 0 <= i < 10 else f"code {keycode}"
    if key.startswith("code:"):
        return key_display("", int(key[5:]))
    if key in KEYS:
        return KEYS[key]
    kv = Gdk.keyval_from_name(key)
    ch = chr(Gdk.keyval_to_unicode(kv)) if kv and Gdk.keyval_to_unicode(kv) else ""
    if ch.isprintable() and ch.strip():
        return ch.upper()
    return key


def bind_parts(modmask, key, keycode=0):
    return [label for bit, _, label in MODS if modmask & bit] + [key_display(key, keycode)]


def parse_keys(s):
    """« SUPER + SHIFT + T » -> (modmask, touche)."""
    parts = [p.strip() for p in s.split("+")]
    mask = 0
    for p in parts[:-1]:
        mask |= MOD_BITS.get(p.upper(), 0)
    return mask, parts[-1]


def keycode_name(keycode):
    """Nom de la touche (sans Maj) pour un code de touche xkb, ex. 10 -> « ampersand »."""
    ok, kv, *_ = Gdk.Display.get_default().translate_key(keycode, 0, 0)
    return Gdk.keyval_name(kv) if ok and kv else ""


def same_key(bind, key):
    name = bind["key"] or keycode_name(bind["keycode"])
    if key.startswith("code:"):
        return bind["keycode"] == int(key[5:]) or name.lower() == keycode_name(int(key[5:])).lower()
    return name.lower() == key.lower()


def keycaps(parts, dim=False):
    box = Gtk.Box(spacing=4, valign=Gtk.Align.CENTER)
    if dim:
        box.add_css_class("dim-label")
    for i, p in enumerate(parts):
        if i:
            box.append(Gtk.Label(label="+", css_classes=["dim-label"]))
        box.append(Gtk.Label(label=p, css_classes=["keycap"]))
    return box


# --- Fenêtre de saisie d'un raccourci ----------------------------------------------
class CaptureDialog(Adw.Dialog):
    """Attend une combinaison de touches. Pendant la saisie, les raccourcis de Hyprland
    sont suspendus (protocole keyboard-shortcuts-inhibit), sinon Super+Q fermerait
    la fenêtre au lieu d'être enregistré."""

    def __init__(self, title, on_done, allow_disable=True):
        super().__init__(title="Nouveau raccourci", content_width=440)
        self.on_done = on_done
        self.keys = None
        self.toplevel = None

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_top=12,
                      margin_bottom=24, margin_start=24, margin_end=24)
        box.append(Gtk.Label(label=f"Appuie sur la nouvelle combinaison pour\n« {title} »",
                             justify=Gtk.Justification.CENTER, wrap=True,
                             css_classes=["title-4"]))
        self.preview = Gtk.Box(halign=Gtk.Align.CENTER, height_request=36)
        self.preview.append(Gtk.Image(icon_name="input-keyboard-symbolic", pixel_size=32,
                                      css_classes=["dim-label"]))
        box.append(self.preview)
        self.msg = Gtk.Label(label="Échap pour annuler · Retour arrière pour désactiver"
                             if allow_disable else "Échap pour annuler",
                             css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER)
        box.append(self.msg)
        btns = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        cancel = Gtk.Button(label="Annuler", css_classes=["pill"])
        cancel.connect("clicked", lambda *_: self.close())
        self.ok = Gtk.Button(label="Valider", css_classes=["pill", "suggested-action"],
                             sensitive=False)
        self.ok.connect("clicked", lambda *_: self.finish(self.keys))
        btns.append(cancel)
        btns.append(self.ok)
        box.append(btns)
        tb = Adw.ToolbarView(content=box)
        tb.add_top_bar(Adw.HeaderBar(show_end_title_buttons=False))
        self.set_child(tb)
        self.allow_disable = allow_disable

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        self.add_controller(keys)
        self.connect("closed", lambda *_: self.release())

    def present_on(self, parent):
        self.present(parent)
        surf = parent.get_root().get_surface()
        if isinstance(surf, Gdk.Toplevel):
            self.toplevel = surf
            surf.inhibit_system_shortcuts(None)
        self.grab_focus()

    def release(self):
        if self.toplevel:
            self.toplevel.restore_system_shortcuts()
            self.toplevel = None

    def on_key(self, _c, keyval, keycode, state):
        name = Gdk.keyval_name(keyval) or ""
        mods = [m for m, flag in (("SUPER", Gdk.ModifierType.SUPER_MASK),
                                  ("CTRL", Gdk.ModifierType.CONTROL_MASK),
                                  ("ALT", Gdk.ModifierType.ALT_MASK),
                                  ("SHIFT", Gdk.ModifierType.SHIFT_MASK)) if state & flag]
        if name in MODIFIER_KEYS:
            return True
        if not mods and name == "Escape":
            self.close()
            return True
        if not mods and name in ("Return", "KP_Enter") and self.keys:
            self.finish(self.keys)
            return True
        if not mods and name == "BackSpace" and self.allow_disable:
            self.finish(False)
            return True
        # touche « de base » (sans Maj) : Super+Maj+& doit donner « ampersand », pas « 1 »
        display = Gdk.Display.get_default()
        ok, base, *_ = display.translate_key(keycode, 0, 0)
        key = Gdk.keyval_name(base) if ok and base else name
        if len(key) == 1:
            key = key.upper()
        if not mods and not key.startswith("XF86") and not re.match(r"F\d+$", key):
            self.msg.set_label("Il faut au moins une touche Super, Ctrl ou Alt")
            return True
        self.keys = " + ".join(mods + [key])
        mask, k = parse_keys(self.keys)
        self.preview.remove(self.preview.get_first_child())
        self.preview.append(keycaps(bind_parts(mask, k)))
        self.ok.set_sensitive(True)
        self.msg.set_label("Entrée pour valider · ou appuie sur une autre combinaison")
        return True

    def finish(self, keys):
        self.release()
        self.close()
        self.on_done(keys)


# --- Panneau -------------------------------------------------------------------------
class ShortcutsPanel(Panel):
    id = "raccourcis"
    title = "Raccourcis clavier"
    icon = "preferences-desktop-keyboard-shortcuts-symbolic"

    def build(self):
        self.search = Gtk.SearchEntry(placeholder_text="Rechercher un raccourci",
                                      margin_start=12, margin_end=12, margin_top=12,
                                      hexpand=True)
        self.search.connect("search-changed", lambda *_: self.fill())
        self.pref = Adw.PreferencesPage(vexpand=True)
        self.groups = []
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(Adw.Clamp(child=self.search, maximum_size=600))
        box.append(self.pref)
        return box

    def refresh(self):
        self.fill()

    def add_group(self, g):
        self.pref.add(g)
        self.groups.append(g)

    def fill(self):
        for g in self.groups:
            self.pref.remove(g)
        self.groups = []
        q = self.search.get_text().strip().lower()
        data = load()
        custom_desc = {c["description"] for c in data["custom"]}
        self.binds = [b for b in (hyprctl_json("binds") or [])
                      if b.get("description") and not b["key"].startswith("switch:")]

        # Raccourcis personnels
        mine = Adw.PreferencesGroup(title="Mes raccourcis",
                                    description="Lancer une commande ou une application")
        add = Gtk.Button(icon_name="list-add-symbolic", css_classes=["flat"],
                         tooltip_text="Ajouter un raccourci", valign=Gtk.Align.CENTER)
        add.connect("clicked", lambda *_: self.edit_custom(None))
        mine.set_header_suffix(add)
        for i, c in enumerate(data["custom"]):
            if q and q not in c["description"].lower() and q not in c["command"].lower():
                continue
            mask, k = parse_keys(c["keys"])
            row = Adw.ActionRow(title=GLib.markup_escape_text(c["description"]),
                                subtitle=GLib.markup_escape_text(c["command"]), activatable=True)
            row.add_suffix(keycaps(bind_parts(mask, k)))
            rm = Gtk.Button(icon_name="user-trash-symbolic", css_classes=["flat"],
                            tooltip_text="Supprimer", valign=Gtk.Align.CENTER)
            rm.connect("clicked", lambda *_, i=i: self.remove_custom(i))
            row.add_suffix(rm)
            row.connect("activated", lambda *_, i=i: self.edit_custom(i))
            mine.add(row)
        if not data["custom"]:
            mine.add(Adw.ActionRow(title="Aucun pour l'instant",
                                   subtitle="Exemple : Super+B pour ouvrir le navigateur"))
        self.add_group(mine)

        # Raccourcis du bureau (hors écrans 1, 2, 3…, regroupés)
        rows, ws = [], {}
        for b in self.binds:
            if b["description"] in custom_desc:
                continue
            m = WORKSPACE_RE.match(b["description"])
            if m:
                ws.setdefault(m.group(1), b)
                continue
            rows.append(b)
        # raccourcis désactivés : absents de Hyprland, mais à montrer pour les réactiver
        disabled = [d for d, k in data["changed"].items() if k is False]

        seen = set()
        for title, words in SECTIONS + [("Autres", ())]:
            g = Adw.PreferencesGroup(title=title)
            n = 0
            items = [(b["description"], b) for b in rows] + [(d, None) for d in disabled] + \
                    [(f"{d} 1, 2, 3…", ("ws", b)) for d, b in ws.items()]
            for desc, b in items:
                if desc in seen or (words and not any(w in desc.lower() for w in words)):
                    continue
                if q and q not in desc.lower():
                    continue
                seen.add(desc)
                g.add(self.bind_row(desc, b, data))
                n += 1
            if n:
                self.add_group(g)

        reset = Adw.PreferencesGroup()
        if data["changed"]:
            btn = Gtk.Button(label="Rétablir tous les raccourcis d'origine",
                             css_classes=["destructive-action", "pill"], halign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.reset_all())
            reset.add(btn)
            self.add_group(reset)

    def bind_row(self, desc, b, data):
        row = Adw.ActionRow(title=GLib.markup_escape_text(desc))
        if isinstance(b, tuple):                     # écrans 1, 2, 3… : non modifiable ici
            mods = [label for bit, _, label in MODS if b[1]["modmask"] & bit]
            row.add_suffix(keycaps(mods + ["&é\"'(-è_çà"]))
            row.set_subtitle("Touches de la rangée des chiffres (non modifiable ici)")
            return row
        row.set_activatable(True)
        if b is None:
            row.set_subtitle("Désactivé")
            row.add_suffix(Gtk.Label(label="—", css_classes=["dim-label"]))
        else:
            row.add_suffix(keycaps(bind_parts(b["modmask"], b["key"], b["keycode"])))
            if b.get("mouse"):
                row.set_subtitle("Souris (non modifiable ici)")
                row.set_activatable(False)
                return row
        if desc in data["changed"]:
            undo = Gtk.Button(icon_name="edit-undo-symbolic", css_classes=["flat"],
                              tooltip_text="Rétablir le raccourci d'origine", valign=Gtk.Align.CENTER)
            undo.connect("clicked", lambda *_: self.reset_one(desc))
            row.add_suffix(undo)
            if b is not None:
                row.set_subtitle("Modifié")
        row.connect("activated", lambda *_: self.edit_bind(desc))
        return row

    # --- Modifications ---------------------------------------------------------------
    def conflict(self, keys, ignore_desc):
        mask, k = parse_keys(keys)
        for b in self.binds:
            if b["description"] != ignore_desc and b["modmask"] == mask and same_key(b, k):
                return b["description"]
        return None

    def confirm_conflict(self, keys, other, apply):
        mask, k = parse_keys(keys)
        dlg = Adw.AlertDialog(heading="Raccourci déjà utilisé",
                              body=f"{' + '.join(bind_parts(mask, k))} sert déjà à « {other} ».\n"
                                   "Le remplacer ? L'autre action n'aura plus de raccourci.")
        dlg.add_response("cancel", "Annuler")
        dlg.add_response("replace", "Remplacer")
        dlg.set_response_appearance("replace", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.connect("response", lambda _d, r: apply() if r == "replace" else None)
        dlg.present(self.pref.get_root())

    def edit_bind(self, desc):
        def done(keys):
            data = load()
            if keys is False:
                data["changed"][desc] = False
                save(data)
                toast(self.pref, f"« {desc} » désactivé")
                self.fill()
                return
            other = self.conflict(keys, desc)

            def apply():
                d = load()
                d["changed"][desc] = keys
                if other:
                    if any(c["description"] == other for c in d["custom"]):
                        d["custom"] = [c for c in d["custom"] if c["description"] != other]
                    else:
                        d["changed"][other] = False
                save(d)
                toast(self.pref, f"« {desc} » : {' + '.join(bind_parts(*parse_keys(keys)))}")
                GLib.timeout_add(400, lambda: (self.fill(), False)[1])
            self.confirm_conflict(keys, other, apply) if other else apply()
        CaptureDialog(desc, done).present_on(self.pref)

    def reset_one(self, desc):
        data = load()
        data["changed"].pop(desc, None)
        save(data)
        GLib.timeout_add(400, lambda: (self.fill(), False)[1])

    def reset_all(self):
        data = load()
        data["changed"] = {}
        save(data)
        toast(self.pref, "Raccourcis d'origine rétablis")
        GLib.timeout_add(400, lambda: (self.fill(), False)[1])

    def remove_custom(self, i):
        data = load()
        c = data["custom"].pop(i)
        save(data)
        toast(self.pref, f"Raccourci supprimé : {c['description']}")
        GLib.timeout_add(400, lambda: (self.fill(), False)[1])

    def edit_custom(self, i):
        data = load()
        cur = data["custom"][i] if i is not None else {"description": "", "command": "", "keys": ""}
        state = {"keys": cur["keys"]}

        name = Adw.EntryRow(title="Nom", text=cur["description"])
        cmd = Adw.EntryRow(title="Commande", text=cur["command"])
        keys_row = Adw.ActionRow(title="Raccourci", activatable=True)
        keys_box = Gtk.Box(valign=Gtk.Align.CENTER)
        keys_row.add_suffix(keys_box)

        def show_keys():
            while keys_box.get_first_child():
                keys_box.remove(keys_box.get_first_child())
            if state["keys"]:
                keys_box.append(keycaps(bind_parts(*parse_keys(state["keys"]))))
            else:
                keys_box.append(Gtk.Label(label="Cliquer pour choisir", css_classes=["dim-label"]))
        show_keys()

        # applis installées : en choisir une remplit nom + commande
        from gi.repository import Gio
        all_apps = sorted((a for a in Gio.AppInfo.get_all() if a.should_show()),
                          key=lambda a: a.get_display_name().lower())
        apps_combo = Adw.ComboRow(title="Ou choisir une application",
                                  model=Gtk.StringList.new(["—"] + [a.get_display_name() for a in all_apps]))

        def pick(r, _p):
            j = r.get_selected() - 1
            if j >= 0:
                a = all_apps[j]
                name.set_text(a.get_display_name())
                cmd.set_text(f"gtk-launch {a.get_id().removesuffix('.desktop')}")
        apps_combo.connect("notify::selected", pick)

        lst = Gtk.ListBox(css_classes=["boxed-list"], selection_mode=Gtk.SelectionMode.NONE)
        for w in (name, cmd, apps_combo, keys_row):
            lst.append(w)

        dlg = Adw.Dialog(title="Modifier le raccourci" if i is not None else "Nouveau raccourci",
                         content_width=480)
        save_btn = Gtk.Button(label="Enregistrer", css_classes=["suggested-action"])
        cancel_btn = Gtk.Button(label="Annuler")
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        header.pack_start(cancel_btn)
        header.pack_end(save_btn)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=12, margin_bottom=24,
                       margin_start=18, margin_end=18, spacing=12)
        body.append(lst)
        tb = Adw.ToolbarView(content=body)
        tb.add_top_bar(header)
        dlg.set_child(tb)

        def validate(*_):
            save_btn.set_sensitive(bool(name.get_text().strip() and cmd.get_text().strip()
                                        and state["keys"]))
        name.connect("changed", validate)
        cmd.connect("changed", validate)
        validate()

        def choose(*_):
            def done(keys):
                if keys:
                    state["keys"] = keys
                    show_keys()
                    validate()
            CaptureDialog(name.get_text() or "nouveau raccourci", done,
                          allow_disable=False).present_on(self.pref)
        keys_row.connect("activated", choose)
        cancel_btn.connect("clicked", lambda *_: dlg.close())

        def do_save(*_):
            entry = {"description": name.get_text().strip(), "command": cmd.get_text().strip(),
                     "keys": state["keys"]}
            other = self.conflict(entry["keys"], cur["description"])

            def apply():
                d = load()
                if other:
                    if any(c["description"] == other for c in d["custom"]):
                        d["custom"] = [c for c in d["custom"] if c["description"] != other]
                    else:
                        d["changed"][other] = False
                d["custom"] = [c for c in d["custom"] if c["description"] != cur["description"]]
                d["custom"].append(entry)
                save(d)
                dlg.close()
                toast(self.pref, f"Raccourci enregistré : {entry['description']}")
                GLib.timeout_add(400, lambda: (self.fill(), False)[1])
            self.confirm_conflict(entry["keys"], other, apply) if other else apply()
        save_btn.connect("clicked", do_save)
        dlg.present(self.pref.get_root())
