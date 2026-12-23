-- =============================================================================
-- hyprland-fr : configuration principale d'Hyprland (Lua, Hyprland ≥ 0.57)
-- Tes réglages à toi : perso/hyprland.lua (chargé en dernier, jamais écrasé).
-- Documentation : https://wiki.hypr.land/configuring/
-- =============================================================================

------------------
---- MONITORS ----
------------------

-- Règles permanentes des écrans : voir monitors.lua (propre à chaque machine)
dofile(os.getenv("HOME") .. "/.config/hypr/monitors.lua")

-- Branchement / débranchement d'un écran : fond d'écran + notification (+ menu Super+P)
hl.on("monitor.added", function(m)
    hl.exec_cmd("~/hyprland-fr/scripts/monitor-hotplug.sh added " .. m.name)
end)
hl.on("monitor.removed", function(m)
    hl.exec_cmd("~/hyprland-fr/scripts/monitor-hotplug.sh removed " .. m.name)
end)


---------------------
---- MY PROGRAMS ----
---------------------

-- Set programs that you use
local terminal    = "kitty"
local fileManager = "thunar"
local menu        = "wofi --show drun"


-------------------
---- AUTOSTART ----
-------------------

hl.on("hyprland.start", function ()
    -- fond d'écran + génération des couleurs AVANT de lancer la barre et les notifications
    hl.exec_cmd("~/hyprland-fr/scripts/wallpaper.sh init; waybar & swaync &")
    hl.exec_cmd("~/hyprland-fr/scripts/wallpaper.sh loop")   -- nouveau fond toutes les 5 min
    hl.exec_cmd("~/hyprland-fr/scripts/power-watch.sh")     -- fond animé coupé sur batterie
    hl.exec_cmd("~/hyprland-fr/scripts/battery-alert.sh")   -- alerte batterie faible (20 / 10 / 5 %)
    hl.exec_cmd("~/hyprland-fr/scripts/bienvenue.sh premiere-fois")   -- fenêtre d'accueil, une seule fois
    hl.exec_cmd("swayosd-server")
    hl.exec_cmd("udiskie --tray --notify")   -- clés USB : montage auto + icône
    hl.exec_cmd("systemctl --user start hyprpolkitagent")
    hl.exec_cmd("blueman-applet")            -- agent d'appairage Bluetooth (PIN / confirmation) + icône
    hl.exec_cmd("wl-paste --type text --watch cliphist store")
    hl.exec_cmd("wl-paste --type image --watch cliphist store")
end)


-------------------------------
---- ENVIRONMENT VARIABLES ----
-------------------------------

-- See https://wiki.hypr.land/configuring/core/environment-variables/

-- Curseur : thème et taille lus dans gsettings (seule source, réglée par l'appli
-- Paramètres → Apparence) ; Adwaita par défaut.
local function gsetting(key, default)
    local f = io.popen("gsettings get org.gnome.desktop.interface " .. key .. " 2>/dev/null")
    local v = f and f:read("*l") or nil
    if f then f:close() end
    v = v and v:gsub("^'", ""):gsub("'$", ""):gsub("^uint32 ", "") or ""
    return (v ~= "" and v ~= "default") and v or default
end
local cursor_theme = gsetting("cursor-theme", "Adwaita")
local cursor_size  = gsetting("cursor-size", "24")
hl.env("XCURSOR_THEME", cursor_theme)
hl.env("XCURSOR_SIZE", cursor_size)
hl.env("HYPRCURSOR_THEME", cursor_theme)
hl.env("HYPRCURSOR_SIZE", cursor_size)
-- Applis Qt : thème qt6ct, palette matugen (qt6ct/, install.sh)
hl.env("QT_QPA_PLATFORMTHEME", "qt6ct")
-- Bureau en français même si le système est réglé dans une autre langue (cette session seulement)
if not (os.getenv("LANG") or ""):match("^fr") then
    hl.env("LANG", "fr_FR.UTF-8")
end
-- Ici et pas dans le bloc AUTOSTART : les variables « local » ci-dessus n'existent pas
-- plus haut (elles y valaient nil → erreur → tout le démarrage auto était annulé).
hl.on("hyprland.start", function ()
    hl.exec_cmd("hyprctl setcursor " .. cursor_theme .. " " .. cursor_size)
end)


-----------------------
---- LOOK AND FEEL ----
-----------------------

-- Refer to https://wiki.hypr.land/configuring/core/config-options/
-- Couleurs générées depuis le fond d'écran (matugen -> colors.lua) ; repli si absent
local ok, colors = pcall(dofile, os.getenv("HOME") .. "/.config/hypr/colors.lua")
if not ok or type(colors) ~= "table" then
    colors = { accent = "rgba(7aa2f7ee)", accent2 = "rgba(bb9af7ee)", inactive = "rgba(565f89aa)" }
end

hl.config({
    general = {
        gaps_in  = 5,
        gaps_out = 10,

        border_size = 2,

        col = {
            -- dégradé aux couleurs du fond, qui tourne en boucle (animation « borderangle »)
            -- partie presque transparente (edge) : une traînée de lumière fait le tour
            active_border   = { colors = { colors.accent, colors.accent2, colors.edge or "rgba(ffffff14)",
                                           colors.edge or "rgba(ffffff14)", colors.accent3 or colors.accent2, colors.accent }, angle = 45 },
            inactive_border = colors.edge or "rgba(ffffff14)",
        },

        -- Redimensionner en tirant sur les bords des fenêtres (et les espaces entre elles), sans touche ;
        -- zone de prise élargie de 15 px hors de la fenêtre, curseur « redimensionner » au survol
        resize_on_border = true,
        extend_border_grab_area = 15,
        hover_icon_on_border = true,

        -- Please see https://wiki.hypr.land/configuring/extra/tearing/ before you turn this on
        allow_tearing = false,

        layout = "dwindle",
    },

    decoration = {
        -- Style « verre dépoli » : coins doux, ombre diffuse, flou du fond derrière
        -- tout ce qui est translucide (terminal, barre, panneaux, lanceur)
        rounding       = 14,
        rounding_power = 2.4,          -- coins « squircle » (plus doux qu'un arc de cercle)

        -- Verre dépoli pour toutes les fenêtres : un peu transparentes, flou derrière (texte
        -- compris). Exceptions (transparence propre, médias) : règle « sans-verre » plus bas.
        active_opacity   = 0.92,
        inactive_opacity = 0.85,
        dim_inactive     = true,
        dim_strength     = 0.06,       -- fenêtres inactives à peine estompées

        shadow = {
            enabled      = true,
            range        = 28,
            render_power = 3,
            offset       = "0 8",
            color        = 0x55000000,
            color_inactive = 0x33000000,
        },

        blur = {
            enabled   = true,
            size      = 7,
            passes    = 3,
            noise     = 0.015,         -- léger grain : évite l'effet « plastique »
            contrast  = 1.0,
            brightness = 0.9,
            vibrancy  = 0.22,
            vibrancy_darkness = 0.1,
            popups    = true,
            new_optimizations = true,
            xray      = false,
        },
    },

    animations = {
        enabled = true,
    },
})

-- Mouvements : un seul « langage » pour tout le bureau.
--  - ce qui apparaît se pose en douceur (ressort à amortissement critique : aucun rebond)
--  - ce qui disparaît part plus vite qu'il n'est venu
--  - les bureaux glissent verticalement (une pile par écran, voir bureaux.lua)
--  - rien ne bouge au repos, sauf le dégradé de la bordure, et seulement sur secteur
-- Ressorts : amortissement critique = 2 × √raideur (masse 1) ; en dessous, ça rebondit.
hl.curve("arrivee", { type = "spring", mass = 1, stiffness = 170, damping = 27 })  -- ouverture (~0,2 s)
hl.curve("ferme",   { type = "spring", mass = 1, stiffness = 340, damping = 37 })  -- déplacements (~0,15 s)
hl.curve("pose",   { type = "spring", mass = 1, stiffness = 260, damping = 33 })   -- tiroirs
hl.curve("souple", { type = "spring", mass = 1, stiffness = 180, damping = 22 })   -- bureaux
hl.curve("sortie", { type = "bezier", points = { {0.3, 0},  {0.8, 0.15} } })       -- accélère en partant
hl.curve("doux",   { type = "bezier", points = { {0.22, 1}, {0.36, 1}   } })       -- décélère en arrivant
hl.curve("linear", { type = "bezier", points = { {0, 0},    {1, 1}      } })

hl.animation({ leaf = "global",          enabled = true, speed = 8,   bezier = "doux" })
-- Fenêtres : pop 88 % + fondu (un léger glissement vertical n'existe pas pour les fenêtres :
-- « slide bottom N% » ignore N et fait traverser tout l'écran).
hl.animation({ leaf = "windowsIn",       enabled = true, speed = 3,   spring = "arrivee", style = "popin 88%" })
hl.animation({ leaf = "windowsOut",      enabled = true, speed = 1.5, bezier = "sortie", style = "popin 94%" })
hl.animation({ leaf = "windowsMove",     enabled = true, speed = 3,   spring = "ferme" })
hl.animation({ leaf = "fadeIn",          enabled = true, speed = 2,   bezier = "doux" })
hl.animation({ leaf = "fadeOut",         enabled = true, speed = 1.5, bezier = "sortie" })
hl.animation({ leaf = "fadeSwitch",      enabled = true, speed = 3,   bezier = "doux" })
hl.animation({ leaf = "fadeShadow",      enabled = true, speed = 3,   bezier = "doux" })
hl.animation({ leaf = "fadeDim",         enabled = true, speed = 3,   bezier = "doux" })
hl.animation({ leaf = "border",          enabled = true, speed = 2,   bezier = "doux" })   -- changement de focus : 0,2 s
-- Dégradé tournant autour de la fenêtre active (un tour en ~6 s) : seulement sur secteur. Il force
-- un redessin permanent à 120 Hz (≈ 3 % d'un cœur, et surtout plus de mise au repos de l'écran
-- et du GPU) ; sur batterie, le dégradé reste fixe. Appelée aussi par scripts/power-watch.sh.
function bordure_animee(actif)
    hl.animation({ leaf = "borderangle", enabled = actif, speed = 60, bezier = "linear", style = "loop" })
end
local function sur_secteur()   -- pas d'adaptateur secteur (VM, PC fixe) = secteur
    local f = io.popen('n=0; for d in /sys/class/power_supply/*; do [ "$(cat "$d/type" 2>/dev/null)" = Mains ] || continue; n=1; [ "$(cat "$d/online" 2>/dev/null)" = 1 ] && { echo 1; exit; }; done; [ $n = 0 ] && echo 1 || echo 0')
    local r = f and f:read("*l"); if f then f:close() end
    return r ~= "0"
end
bordure_animee(sur_secteur())
hl.animation({ leaf = "layersIn",        enabled = true, speed = 3.5, bezier = "doux",   style = "popin 96%" })
hl.animation({ leaf = "layersOut",       enabled = true, speed = 2.2, bezier = "sortie", style = "fade" })
hl.animation({ leaf = "fadeLayersIn",    enabled = true, speed = 2.5, bezier = "doux" })
hl.animation({ leaf = "fadeLayersOut",   enabled = true, speed = 1.8, bezier = "sortie" })
hl.animation({ leaf = "workspaces",      enabled = true, speed = 4,   spring = "souple", style = "slidevert" })   -- défaut ; bureaux.lua : horizontal si écran seul, vertical sinon
hl.config({ animations = { workspace_wraparound = true } })   -- rebouclage (bureaux.lua) : glisse dans le bon sens
hl.animation({ leaf = "specialWorkspace",enabled = true, speed = 4,   spring = "pose",    style = "slidefadevert 20%" })
hl.animation({ leaf = "zoomFactor",      enabled = true, speed = 6,   bezier = "doux" })

-- Ref https://wiki.hypr.land/configuring/core/rules/workspace-rules/
-- See https://wiki.hypr.land/configuring/layouts/dwindle-layout/ for more
hl.config({
    dwindle = {
        preserve_split = true, -- You probably want this
    },
})

-- See https://wiki.hypr.land/configuring/layouts/master-layout/ for more
hl.config({
    master = {
        new_status = "master",
    },
})

-- See https://wiki.hypr.land/configuring/layouts/scrolling-layout/ for more
hl.config({
    scrolling = {
        fullscreen_on_one_column = true,
    },
})

-- Applis X11 (XWayland) : rendu en taille réelle plutôt qu'agrandi et flou
-- quand l'échelle n'est pas 1. Sans effet à l'échelle 1.
hl.config({
    xwayland = {
        force_zero_scaling = true,
    },
})

----------------
----  MISC  ----
----------------

hl.config({
    misc = {
        -- pas de fond ni de logo Hyprland derrière awww : si le fond est mal dimensionné un
        -- instant (changement de résolution), on voit un fond uni et pas « To rice… »
        force_default_wallpaper = 0,
        disable_hyprland_logo   = true,
        background_color        = 0x111111,
        -- synchro adaptative (FreeSync) seulement en plein écran (jeux) : avec la puce Intel,
        -- uniquement en DisplayPort / USB-C
        vrr                     = 2,
    },
})


----------------
---- LAYERS ----
----------------

hl.config({
    layers = {
        allow_new_top_layers_over_existing_fullscreen = true, -- Set to false to make newly mapped top layers render below existing covering fullscreen window
    },
})


---------------
---- INPUT ----
---------------

hl.config({
    input = {
        kb_layout  = "fr",      -- remplacé par le choix fait à l'installation (settings.lua)
        kb_variant = "",
        kb_model   = "",
        kb_options = "",
        kb_rules   = "",

        follow_mouse = 1,

        sensitivity = 0, -- -1.0 - 1.0, 0 means no modification.

        touchpad = {
            natural_scroll = false,
        },
    },
})

hl.gesture({
    fingers = 3,
    direction = "horizontal",
    action = "workspace"
})

-- Glisser à 4 doigts (dans tous les sens) = redimensionner la fenêtre sous le curseur
hl.gesture({
    fingers = 4,
    direction = "swipe",
    action = "resize",
    scale = -1   -- sens inversé : les doigts tirent le bord dans leur direction
})

---------------------
---- KEYBINDINGS ----
---------------------

local mainMod = "SUPER" -- Sets "Windows" key as main modifier

-- Raccourcis modifiés dans l'appli Paramètres (panneau Raccourcis clavier) :
-- hypr/binds.lua, généré depuis hypr/binds.json. Chaque raccourci est repéré par sa
-- description : « changed » donne ses nouvelles touches (ou false = désactivé),
-- « custom » ajoute des raccourcis qui lancent une commande.
local ok_binds, user_binds = pcall(dofile, os.getenv("HOME") .. "/.config/hypr/binds.lua")
if not ok_binds or type(user_binds) ~= "table" then user_binds = {} end
local changed_binds = user_binds.changed or {}

local function bind(keys, dispatcher, opts)
    local new = opts and opts.description and changed_binds[opts.description]
    if new == false then return nil end
    if type(new) == "string" then keys = new end
    return hl.bind(keys, dispatcher, opts)
end

bind(mainMod .. " + Return", hl.dsp.exec_cmd(terminal), { description = "Ouvrir un terminal" })
bind(mainMod .. " + Q", hl.dsp.window.close(), { description = "Fermer la fenêtre" })
bind(mainMod .. " + M", hl.dsp.exec_cmd("command -v hyprshutdown >/dev/null 2>&1 && hyprshutdown || hyprctl dispatch 'hl.dsp.exit()'"), { description = "Se déconnecter" })
bind(mainMod .. " + F", hl.dsp.exec_cmd(fileManager), { description = "Gestionnaire de fichiers" })
bind(mainMod .. " + Escape", hl.dsp.exec_cmd("~/hyprland-fr/scripts/lock.sh"), { description = "Verrouiller l'écran" })  -- verrouiller
bind(mainMod .. " + W", hl.dsp.exec_cmd("~/hyprland-fr/scripts/wallpaper.sh next --color"), { description = "Fond d'écran suivant" })       -- fond suivant
bind(mainMod .. " + P", hl.dsp.exec_cmd("~/hyprland-fr/scripts/display-menu.sh"), { description = "Menu d'affichage (écrans)" })                  -- menu affichage
bind(mainMod .. " + SHIFT + S", hl.dsp.exec_cmd("~/hyprland-fr/scripts/screenshot.sh area"), { description = "Capture d'une zone de l'écran" })       -- capture d'une zone
bind(mainMod .. " + I", hl.dsp.exec_cmd("~/hyprland-fr/scripts/settings.sh"), { description = "Paramètres" })
bind(mainMod .. " + F1", hl.dsp.exec_cmd("~/hyprland-fr/scripts/bienvenue.sh"), { description = "Aide : les raccourcis essentiels" })
bind(mainMod .. " + V", hl.dsp.exec_cmd("~/hyprland-fr/scripts/clipboard.sh"), { description = "Historique du presse-papier" })                     -- historique presse-papier

-- Couvercle : écran externe branché -> l'écran intégré s'éteint (sans verrouiller)
bind("switch:on:Lid Switch",  hl.dsp.exec_cmd("~/hyprland-fr/scripts/lid.sh close"), { locked = true, description = "Couvercle fermé" })
bind("switch:off:Lid Switch", hl.dsp.exec_cmd("~/hyprland-fr/scripts/lid.sh open"),  { locked = true, description = "Couvercle ouvert" })
bind(mainMod .. " + SHIFT + W", hl.dsp.exec_cmd("~/hyprland-fr/scripts/wallpaper.sh recolor"), { description = "Recalculer les couleurs depuis le fond" })    -- recalculer la palette
bind(mainMod .. " + SHIFT + V", hl.dsp.window.float({ action = "toggle" }), { description = "Fenêtre flottante / en mosaïque" })   -- fenêtre flottante
bind(mainMod .. " + R", hl.dsp.exec_cmd(menu), { description = "Lanceur d'applications" })
bind(mainMod .. " + SHIFT + P", hl.dsp.window.pseudo(), { description = "Pseudo-mosaïque" })   -- pseudo-tiling (dwindle)
bind(mainMod .. " + J", hl.dsp.layout("togglesplit"), { description = "Changer le sens de la découpe" })    -- dwindle only

-- Move focus with mainMod + arrow keys
bind(mainMod .. " + left",  hl.dsp.focus({ direction = "left" }), { description = "Fenêtre de gauche" })
bind(mainMod .. " + right", hl.dsp.focus({ direction = "right" }), { description = "Fenêtre de droite" })
-- (Super+↑/↓ servent aux bureaux de l'écran : fenêtre du dessus / dessous avec Ctrl)
bind(mainMod .. " + CTRL + up",   hl.dsp.focus({ direction = "up" }), { description = "Fenêtre du dessus" })
bind(mainMod .. " + CTRL + down", hl.dsp.focus({ direction = "down" }), { description = "Fenêtre du dessous" })

-- ÉCRANS ET BUREAUX VERTICAUX : fonctions dans bureaux.lua (Super+& é "… = écrans,
-- Super+↑/↓ = bureaux de l'écran actif ; Maj = emporter la fenêtre)
dofile(os.getenv("HOME") .. "/.config/hypr/bureaux.lua")

bind(mainMod .. " + up",           function() bureau_vertical(-1) end,      { description = "Bureau du dessus" })
bind(mainMod .. " + down",         function() bureau_vertical(1) end,       { description = "Bureau du dessous" })
bind(mainMod .. " + SHIFT + up",   function() bureau_vertical(-1, true) end, { description = "Emporter la fenêtre au bureau du dessus" })
bind(mainMod .. " + SHIFT + down", function() bureau_vertical(1, true) end,  { description = "Emporter la fenêtre au bureau du dessous" })

-- AZERTY : codes physiques des touches (code:10 = touche « 1/& » … code:19 = « 0/à »)
for i = 1, 10 do
    local key = "code:" .. (9 + i)
    bind(mainMod .. " + " .. key,             function() aller_ecran(i) end,   { description = "Aller à l'écran " .. i })
    bind(mainMod .. " + SHIFT + " .. key,     function() envoyer_ecran(i) end, { description = "Envoyer la fenêtre sur l'écran " .. i })
end

-- Pas de verre dépoli global (decoration.active_opacity) pour :
--  - kitty : il a déjà sa propre transparence (sinon elles se cumulent) ;
--  - les médias et écrans distants (mpv, imv, console des VM) : vraies couleurs.
-- « override » = opacité exacte au lieu de multiplier celle de decoration.
hl.window_rule({
    name    = "sans-verre",
    match   = { class = "^(kitty|mpv|imv)$" },
    opacity = "1.0 override 1.0 override",
})
hl.window_rule({
    name    = "sans-verre-vm",
    match   = { class = "^virt-manager$", title = ".* on QEMU/KVM.*" },
    opacity = "1.0 override 1.0 override",
})

-- Toujours flottantes, centrées :
--  - petits outils ouverts quelques secondes, mal étirés en mosaïque ; sélecteur de fichiers du
--    portail (fenêtre à part de l'appli qui l'ouvre, donc pas reconnue comme boîte de dialogue) et
--    demande de mot de passe polkit (ces deux classes-là : non relevées, noms usuels) ;
--  - virt-manager : seulement la liste des VM (la console « … on QEMU/KVM » reste en mosaïque) ;
--  - imv, mpv (taille de l'image / de la vidéo, limitée par mpv.conf), Paramètres, trousseau.
-- Outils : taille de départ fixe (ouverts sinon minuscules, ex. Bluetooth en 534×156).
hl.window_rule({
    name   = "flottantes-outils",
    match  = { class = "^(org\\.pulseaudio\\.pavucontrol|blueman-manager|nm-connection-editor|system-config-printer|org\\.gnome\\.FileRoller|org\\.gnome\\.seahorse\\.Application)$" },
    float  = true,
    size   = "(monitor_w*0.4) (monitor_h*0.5)",
    center = true,
})
hl.window_rule({
    name   = "flottante-saisie-vpn",     -- mot de passe / code à usage unique (scripts/vpn-secret.py)
    match  = { class = "^dev\\.hyprlandfr\\.vpn-secret$" },
    float  = true,
    center = true,
    opacity = "1.0 override 1.0 override",   -- verre : le texte de la fenêtre derrière gênait la lecture
})
hl.window_rule({
    name   = "flottante-virt-manager",
    match  = { class = "^virt-manager$", title = "^(Gestionnaire de machines virtuelles|Virtual Machine Manager)$" },
    float  = true,
    size   = "(monitor_w*0.4) (monitor_h*0.5)",
    center = true,
})
-- Steam (XWayland, classe « steam ») : fenêtres annexes (paramètres, amis, connexion, propriétés
-- d'un jeu…) flottantes ; seule la fenêtre principale (titre « Steam ») reste en mosaïque. Les
-- jeux ont leur propre classe (steam_app_<n°>) : pas concernés.
hl.window_rule({
    name   = "flottantes-steam",
    match  = { class = "^steam$", title = "negative:^Steam$" },
    float  = true,
    center = true,
})
-- Taille choisie par l'appli : boîtes de dialogue, images / vidéos, Paramètres.
hl.window_rule({
    name   = "flottantes",
    match  = { class = "^(xdg-desktop-portal-gtk|hyprpolkitagent|imv|mpv|dev\\.hyprlandfr\\.(Settings|Bienvenue))$" },
    float  = true,
    center = true,
})

-- Scroll through existing workspaces with mainMod + scroll
bind(mainMod .. " + mouse_down", function() bureau_vertical(1) end,  { description = "Bureau suivant" })
bind(mainMod .. " + mouse_up",   function() bureau_vertical(-1) end, { description = "Bureau précédent" })

-- Move/resize windows with mainMod + LMB/RMB and dragging
bind(mainMod .. " + mouse:272", hl.dsp.window.drag(),   { mouse = true, description = "Déplacer la fenêtre (glisser)" })
bind(mainMod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true, description = "Redimensionner la fenêtre (glisser)" })

-- Touches volume / luminosité : swayosd change la valeur et affiche la bulle (swayosd/)
bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("swayosd-client --output-volume +5"),         { locked = true, repeating = true, description = "Monter le volume" })
bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("swayosd-client --output-volume -5"),         { locked = true, repeating = true, description = "Baisser le volume" })
bind("XF86AudioMute",        hl.dsp.exec_cmd("swayosd-client --output-volume mute-toggle"), { locked = true, repeating = true, description = "Couper le son" })
bind("XF86AudioMicMute",     hl.dsp.exec_cmd("swayosd-client --input-volume mute-toggle"),  { locked = true, repeating = true, description = "Couper le micro" })
bind("XF86MonBrightnessUp",  hl.dsp.exec_cmd("swayosd-client --brightness +5"),            { locked = true, repeating = true, description = "Augmenter la luminosité" })
bind("XF86MonBrightnessDown",hl.dsp.exec_cmd("swayosd-client --brightness -5"),            { locked = true, repeating = true, description = "Baisser la luminosité" })

-- Requires playerctl
bind("XF86AudioNext",  hl.dsp.exec_cmd("playerctl next"),       { locked = true, description = "Piste suivante" })
bind("XF86AudioPause", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true, description = "Lecture / pause (touche Pause)" })
bind("XF86AudioPlay",  hl.dsp.exec_cmd("playerctl play-pause"), { locked = true, description = "Lecture / pause (touche Lecture)" })
bind("XF86AudioPrev",  hl.dsp.exec_cmd("playerctl previous"),   { locked = true, description = "Piste précédente" })

-- Raccourcis personnels ajoutés dans l'appli Paramètres
for _, c in ipairs(user_binds.custom or {}) do
    if c.keys and c.command then
        hl.bind(c.keys, hl.dsp.exec_cmd(c.command), { description = c.description })
    end
end


--------------------------------
---- WINDOWS AND WORKSPACES ----
--------------------------------

-- See https://wiki.hypr.land/configuring/core/rules/

-- Example window rules that are useful

local suppressMaximizeRule = hl.window_rule({
    -- Ignore maximize requests from all apps. You'll probably like this.
    name  = "suppress-maximize-events",
    match = { class = ".*" },

    suppress_event = "maximize",
})
-- suppressMaximizeRule:set_enabled(false)

hl.window_rule({
    -- Fix some dragging issues with XWayland
    name  = "fix-xwayland-drags",
    match = {
        class      = "^$",
        title      = "^$",
        xwayland   = true,
        float      = true,
        fullscreen = false,
        pin        = false,
    },

    no_focus = true,
})

-- Verre dépoli : flou du fond derrière la barre, les panneaux et le lanceur.
-- ignore_alpha : seules les parties réellement dessinées sont floutées (pas les marges
-- transparentes, ni la couche quasi invisible qui ferme le calendrier au clic ailleurs).
for _, ns in ipairs({ "waybar", "swaync-control-center", "swaync-notification-window",
                      "wofi", "calendar-popup", "swayosd" }) do
    hl.layer_rule({
        name  = "verre-" .. ns,
        match = { namespace = "^" .. ns .. "$" },
        blur  = true,
        blur_popups  = true,
        ignore_alpha = 0.2,
    })
end
hl.layer_rule({ name = "lanceur-anim",    match = { namespace = "^wofi$" },     animation = "popin 94%" })
hl.layer_rule({ name = "panneau-anim",    match = { namespace = "^swaync-control-center$" }, animation = "slide right" })
hl.layer_rule({ name = "notif-anim",      match = { namespace = "^swaync-notification-window$" }, animation = "slide right" })
hl.layer_rule({ name = "fond-sans-anim",  match = { namespace = "^awww-daemon$" }, no_anim = true })

-- Hyprland-run windowrule
hl.window_rule({
    name  = "move-hyprland-run",
    match = { class = "hyprland-run" },

    move  = "20 monitor_h-120",
    float = true,
})


---------------
---- VM ----
---------------

-- Curseur logiciel : sinon le curseur est souvent invisible en VM (virtio/virgl).
-- Seulement en VM : sur une vraie machine, le curseur logiciel est redessiné dans
-- l'image à chaque mouvement → retard et saccades ; 2 = automatique (plan matériel du GPU).
local en_vm = os.execute("systemd-detect-virt -q --vm") == true
hl.config({
    cursor = {
        no_hardware_cursors = en_vm and 1 or 2,
    },
})

-- Écran de la VM à la taille de la fenêtre de l'hôte (s'arrête tout seul hors VM)
hl.on("hyprland.start", function ()
    hl.exec_cmd("~/hyprland-fr/scripts/vm-resolution.sh")
end)
-- Au chargement (et à chaque rechargement), prendre directement la taille annoncée par
-- l'hôte : sinon un rechargement repasse par le mode d'origine (1280x800) puis le script
-- remet la bonne taille juste après, et ce double changement désoriente awww et les
-- fenêtres (contenu réduit au quart de l'écran). Même calcul que vm-resolution.sh.
do
    local f = io.popen("for c in /sys/class/drm/card*-Virtual-*; do [ \"$(cat $c/status)\" = connected ] && echo ${c##*/} $(head -1 $c/modes) && break; done 2>/dev/null")
    local line = f and f:read("*l")
    if f then f:close() end
    local name, w, h = (line or ""):match("^card%d+%-(%S+) (%d+)x(%d+)")
    if name then
        w, h = tonumber(w), tonumber(h)
        local scale = w >= 3840 and 2 or 1
        if scale == 2 then w, h = w // 2 * 2, h // 2 * 2 end
        hl.monitor({ output = name, mode = w .. "x" .. h, position = "0x0", scale = scale })
    end
end


---------------------------------
---- RÉGLAGES DE L'APPLI ----
---------------------------------

-- Choix faits dans l'appli Paramètres (Super+I) : chargés en dernier, ils ont le
-- dernier mot. Fichier généré depuis hypr/settings.json, absent au départ.
pcall(dofile, os.getenv("HOME") .. "/.config/hypr/settings.lua")

-- Tes réglages personnels, jamais touchés par les mises à jour (exemples : perso/LISEZMOI.md).
-- Absent = rien à charger ; une erreur dedans est signalée sans bloquer le bureau.
do
    local perso = os.getenv("HOME") .. "/hyprland-fr/perso/hyprland.lua"
    local f = io.open(perso)
    if f then
        f:close()
        local ok, err = pcall(dofile, perso)
        if not ok then
            hl.on("hyprland.start", function()
                hl.exec_cmd("notify-send -u critical 'hyprland-fr' 'Erreur dans perso/hyprland.lua'")
            end)
            print(err)
        end
    end
end
