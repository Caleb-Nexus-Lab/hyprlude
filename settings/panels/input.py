"""Clavier, souris et pavé tactile (options « input » de Hyprland)."""
from common import SETTINGS, combo_row, group, hyprctl_json, page, scale_row, switch_row
from panels import Panel

# (disposition, variante, libellé) ; même liste que le choix proposé par install.sh
DISPOSITIONS = [("fr", "", "France (AZERTY)"),
                ("fr", "oss", "France (AZERTY, plus de caractères avec AltGr)"),
                ("fr", "afnor", "France (AZERTY AFNOR, norme 2019)"),
                ("fr", "bepo", "France (BÉPO)"),
                ("fr", "bepo_afnor", "France (BÉPO AFNOR)"),
                ("be", "", "Belgique (AZERTY)"),
                ("ch", "fr", "Suisse romande (QWERTZ)"),
                ("ca", "", "Canada (français, QWERTY)"),
                ("ca", "multix", "Canada (multilingue, CSA)"),
                ("us", "intl", "États-Unis (international, touches mortes)"),
                ("us", "", "États-Unis (QWERTY)")]
ACCEL = [("", "Adaptative (recommandée)"), ("flat", "Linéaire (jeux)")]


def setter(key, cast=None):
    return lambda v: SETTINGS.set(key, cast(v) if cast else v)


class InputPanel(Panel):
    id = "clavier"
    title = "Clavier et souris"
    icon = "input-keyboard-symbolic"

    def build(self):
        S = SETTINGS
        kb = group("Clavier")
        cur = (S.get("input.kb_layout", "fr"), S.get("input.kb_variant", ""))
        kb.add(combo_row("Disposition", "Les raccourcis Super+1…0 suivent la position des touches",
                         [d[2] for d in DISPOSITIONS],
                         next((i for i, d in enumerate(DISPOSITIONS) if d[:2] == cur), 0),
                         lambda i: S.set_many({"input.kb_layout": DISPOSITIONS[i][0],
                                               "input.kb_variant": DISPOSITIONS[i][1]})))
        kb.add(scale_row("Délai avant répétition", "En millisecondes", 150, 1000, 25,
                         S.get("input.repeat_delay", 600), setter("input.repeat_delay", int)))
        kb.add(scale_row("Vitesse de répétition", "Caractères par seconde", 10, 60, 1,
                         S.get("input.repeat_rate", 25), setter("input.repeat_rate", int)))
        kb.add(switch_row("Pavé numérique activé au démarrage", None,
                          S.get("input.numlock_by_default", False),
                          setter("input.numlock_by_default")))

        mouse = group("Souris")
        mouse.add(scale_row("Vitesse du pointeur", None, -1, 1, 0.05,
                            S.get("input.sensitivity", 0.0), setter("input.sensitivity", float),
                            digits=2, marks=[0]))
        acc = S.get("input.accel_profile", "")
        mouse.add(combo_row("Accélération", None, [l for _, l in ACCEL],
                            next((i for i, (v, _) in enumerate(ACCEL) if v == acc), 0),
                            lambda i: S.set("input.accel_profile", ACCEL[i][0])))
        mouse.add(switch_row("Défilement naturel", "Le contenu suit le mouvement de la molette",
                             S.get("input.natural_scroll", False), setter("input.natural_scroll")))
        mouse.add(switch_row("La fenêtre sous le pointeur devient active", None,
                             S.get("input.follow_mouse", 1) == 1,
                             lambda on: S.set("input.follow_mouse", 1 if on else 0)))

        tp = group("Pavé tactile")
        tp.add(switch_row("Toucher pour cliquer", None,
                          S.get("input.touchpad.tap_to_click", True),
                          setter("input.touchpad.tap_to_click")))
        tp.add(switch_row("Défilement naturel", "Comme sur un téléphone",
                          S.get("input.touchpad.natural_scroll", False),
                          setter("input.touchpad.natural_scroll")))
        tp.add(switch_row("Désactiver pendant la frappe", None,
                          S.get("input.touchpad.disable_while_typing", True),
                          setter("input.touchpad.disable_while_typing")))
        tp.add(switch_row("Clic droit à deux doigts",
                          "Sinon : clic dans le coin inférieur droit",
                          S.get("input.touchpad.clickfinger_behavior", False),
                          setter("input.touchpad.clickfinger_behavior")))
        tp.add(scale_row("Vitesse de défilement", None, 0.2, 2, 0.1,
                         S.get("input.touchpad.scroll_factor", 1.0),
                         setter("input.touchpad.scroll_factor", float), digits=1, marks=[1]))
        devs = hyprctl_json("devices") or {}
        if not any("touchpad" in m.get("name", "").lower() for m in devs.get("mice", [])):
            tp.set_description("Aucun pavé tactile détecté : réglages appliqués quand il y en aura un")
        return page(kb, mouse, tp)
