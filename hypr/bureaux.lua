-- Écrans et bureaux (chargé par hyprland.lua, avant les raccourcis) ; défilement vertical avec
-- plusieurs écrans, horizontal avec l'écran du portable seul (voir animer)
-- Super + & é " … : aller sur l'écran 1, 2, 3… (Maj : y envoyer la fenêtre).
-- Chaque écran a sa propre pile de bureaux, parcourue avec Super + ↑/↓ (Maj : en emportant
-- la fenêtre). Écran 1 = celui du portable (eDP/LVDS/DSI), puis les autres de gauche à droite.
-- Nouveaux bureaux de l'écran n pris dans la tranche (n-1)*10+1 à n*10 (écran 1 : 1–10…).
-- Fonctions globales : appelées par les raccourcis, la molette de waybar (« hyprctl eval »)
-- et testables dans un Hyprland imbriqué.
local BUREAUX_PAR_ECRAN = 10

function ecrans_ordonnes()
    local liste = hl.get_monitors()
    local function interne(m) return m.name:match("^eDP") or m.name:match("^LVDS") or m.name:match("^DSI") end
    local function x(m) local p = m.position; return type(p) == "table" and (p.x or p[1]) or 0 end
    table.sort(liste, function(a, b)
        if (interne(a) ~= nil) ~= (interne(b) ~= nil) then return interne(a) ~= nil end
        return x(a) < x(b)
    end)
    return liste
end

local function plage(nom)        -- premier et dernier numéro de bureau de l'écran « nom »
    for i, m in ipairs(ecrans_ordonnes()) do
        if m.name == nom then return (i - 1) * BUREAUX_PAR_ECRAN + 1, i * BUREAUX_PAR_ECRAN end
    end
    return 1, BUREAUX_PAR_ECRAN
end

local function seul_ecran() return #ecrans_ordonnes() <= 1 end

-- Animation des bureaux : horizontale avec l'écran du portable seul (ancien fonctionnement),
-- verticale avec plusieurs écrans (piles par écran). Mêmes touches dans les deux cas.
-- sens : +1 = bureau suivant (arrive par la droite / par le bas), -1 = précédent ; imposé
-- plutôt que laissé à Hyprland (qui le déduit des numéros) pour que le rebouclage glisse dans
-- le sens de la touche. Sans sens (changement d'écrans) : Hyprland décide, pour les clics
-- dans la barre.
local function animer(sens)
    local seul = seul_ecran()
    local style = seul and "slide" or "slidevert"
    if sens then
        style = style .. (seul and (sens > 0 and " right" or " left")
                                or (sens > 0 and " bottom" or " top"))
    end
    hl.animation({ leaf = "workspaces", enabled = true, speed = 4, spring = "souple", style = style })
end

-- sens : -1 = bureau du dessus, +1 = bureau du dessous ; emporter : déplacer la fenêtre active.
-- La pile = les bureaux présents sur l'écran, par numéro (y compris ceux arrivés d'un écran
-- débranché). Rebouclage : ↑ sur le premier → le dernier ; ↓ sur le dernier → nouveau bureau
-- (tranche de l'écran, numéros libres) s'il contient des fenêtres, sinon retour au premier.
function bureau_vertical(sens, emporter)
    local m = hl.get_active_monitor()
    local w = m and m.active_workspace
    if not (w and w.id) then return end
    local premier, dernier = plage(m.name)
    local ici, pris, bas = {}, {}, premier - 1
    for _, b in ipairs(hl.get_workspaces()) do
        if b.id and b.id > 0 then
            pris[b.id] = true
            if b.monitor and b.monitor.name == m.name then
                ici[#ici + 1] = b.id
                if b.id >= premier and b.id <= dernier and b.id > bas then bas = b.id end
            end
        end
    end
    table.sort(ici)
    local cible
    for i, id in ipairs(ici) do
        if id == w.id then cible = ici[i + sens] end
    end
    if not cible and sens > 0 and (w.windows > 0 or emporter) then
        for id = bas + 1, dernier do
            if not pris[id] then cible = id; break end
        end
    end
    if not cible and #ici > 1 then                      -- rebouclage
        cible = sens > 0 and ici[1] or ici[#ici]
    end
    if not cible then return end
    -- Sens imposé selon la touche : ↓ = le bureau suivant arrive par le
    -- bas (le contenu monte, comme une page qu'on fait défiler) ; écran seul : par la droite.
    animer(sens)
    if emporter then hl.dispatch(hl.dsp.window.move({ workspace = cible })) end
    hl.dispatch(hl.dsp.focus({ workspace = cible, on_current_monitor = true }))
end

-- Super + & é " … : décidé à chaque appui, suit donc le branchement des écrans.
--   écran du portable seul → ancien fonctionnement : bureau n (numéro fixe, créé s'il n'existe pas) ;
--   plusieurs écrans       → écran n (ordre de ecrans_ordonnes).
local function vers_bureau(n, emporter)
    local m = hl.get_active_monitor()
    local w = m and m.active_workspace
    if w and w.id == n then return end
    animer((w and w.id and n < w.id) and -1 or 1)   -- numéro plus grand = bureau suivant
    if emporter then hl.dispatch(hl.dsp.window.move({ workspace = n })) end
    hl.dispatch(hl.dsp.focus({ workspace = n }))
end

function aller_ecran(n)
    if seul_ecran() then return vers_bureau(n) end
    local m = ecrans_ordonnes()[n]
    if m then hl.dispatch(hl.dsp.focus({ monitor = m.name })) end
end

function envoyer_ecran(n)
    if seul_ecran() then return vers_bureau(n, true) end
    local m = ecrans_ordonnes()[n]
    if m then hl.dispatch(hl.dsp.window.move({ monitor = m.name })) end
end

-- Numéro affiché par waybar : les bureaux de chaque écran sont renommés avec leur rang dans la
-- pile (écran du portable seul : leur vrai numéro, celui de Super + chiffre), en chiffre cerclé (icônes Material de la Nerd Font, centrées par construction) : plein
-- pour le bureau affiché sur l'écran, contour pour les autres (le numéro interne reste caché).
-- Deux écrans peuvent avoir chacun un bureau « 1 » : Hyprland et waybar s'en servent par numéro.
local function chiffre(rang, plein)   -- U+F0CA0 = numeric-1-circle, +1 = sa version contour
    local base = rang <= 9 and 0xF0CA0 + 2 * (rang - 1) or 0xF0CB2   -- au-delà de 9 : « 9+ »
    return utf8.char(plein and base or base + 1)
end

function renumeroter()
    local seul = seul_ecran()
    for _, m in ipairs(hl.get_monitors()) do
        local affiche = m.active_workspace and m.active_workspace.id
        local pile = {}
        for _, b in ipairs(hl.get_workspaces()) do
            if b.id and b.id > 0 and b.monitor and b.monitor.name == m.name then pile[#pile + 1] = b end
        end
        table.sort(pile, function(a, b) return a.id < b.id end)
        for i, b in ipairs(pile) do
            local nom = chiffre(seul and b.id or i, b.id == affiche)   -- seul : vrai numéro
            if b.name ~= nom then
                hl.dispatch(hl.dsp.workspace.rename({ workspace = b.id, name = nom }))
            end
        end
    end
end

-- Écran du portable seul : bureaux 1 à 5 toujours présents (ancien fonctionnement, autrefois
-- « persistent-workspaces » de waybar, incompatible avec le renommage en chiffres cerclés).
-- Règles désactivées dès qu'un autre écran est branché (piles par écran).
local BUREAUX_PERMANENTS = 5
local regles_permanentes = {}
for i = 1, BUREAUX_PERMANENTS do
    regles_permanentes[i] = hl.workspace_rule({ workspace = tostring(i), persistent = true })
end

local function maj_permanents()
    local seul = seul_ecran()
    for _, r in ipairs(regles_permanentes) do r:set_enabled(seul) end
    animer()   -- sens de défilement selon le nombre d'écrans (clics dans la barre compris)
end
maj_permanents()

-- Retour à l'écran du portable seul : les bureaux arrivés d'un écran débranché (11, 12…, hors de
-- portée de Super + chiffre et affichés « 9+ ») sont ramenés sur les premiers bureaux libres de
-- 1 à 10, dans leur ordre. Au-delà de 10 bureaux occupés, le reste ne bouge pas (Super + ↑/↓).
-- Fenêtres déplacées sans les suivre (follow = false) : le bureau affiché ne change pas.
function rapatrier()
    if not seul_ecran() then return end
    local occupe, loin = {}, {}
    for _, b in ipairs(hl.get_workspaces()) do
        if b.id and b.id > 0 and b.windows > 0 then
            if b.id <= BUREAUX_PAR_ECRAN then occupe[b.id] = true else loin[#loin + 1] = b.id end
        end
    end
    table.sort(loin)
    local libre = 1
    for _, id in ipairs(loin) do
        while libre <= BUREAUX_PAR_ECRAN and occupe[libre] do libre = libre + 1 end
        if libre > BUREAUX_PAR_ECRAN then return end
        for _, f in ipairs(hl.get_windows()) do
            if f.workspace and f.workspace.id == id then
                hl.dispatch(hl.dsp.window.move({ workspace = libre, window = f, follow = false }))
            end
        end
        occupe[libre] = true
    end
end

for _, evenement in ipairs({ "hyprland.start", "config.reloaded", "monitor.added", "monitor.removed" }) do
    hl.on(evenement, function() maj_permanents() end)
end
-- Laisser à Hyprland le temps de déplacer les bureaux de l'écran retiré. Au vrai débranchement,
-- monitor-hotplug.sh fait « hyprctl reload », qui remet l'état Lua à zéro et annule la minuterie
-- → rapatrier aussi après chaque rechargement.
hl.on("monitor.removed", function()
    hl.timer(function() rapatrier() end, { timeout = 300, type = "oneshot" })
end)
hl.on("config.reloaded", function() rapatrier() end)

-- Branchement : Hyprland donne au nouvel écran le premier numéro libre (6 si le portable a 1–5),
-- hors de sa tranche ; au débranchement il restait alors entre 1 et 10, sans être rapatrié, et
-- laissait des trous (ex. terminaux sur 3 et 6, bureaux 4 et 5 libres). Le bureau affiché
-- par chaque écran externe est donc renuméroté dans la tranche de l'écran (6 → 11).
local function ranger_ecrans()
    if seul_ecran() then return end
    local pris = {}
    for _, b in ipairs(hl.get_workspaces()) do if b.id then pris[b.id] = true end end
    for i, m in ipairs(ecrans_ordonnes()) do
        local w = m.active_workspace
        local premier, dernier = plage(m.name)
        if i > 1 and w and w.id and w.id > 0 and (w.id < premier or w.id > dernier) then
            for id = premier, dernier do
                if not pris[id] then
                    hl.dispatch(hl.dsp.workspace.change_id({ workspace = w.id, id = id }))
                    pris[id] = true
                    break
                end
            end
        end
    end
    renumeroter()
end
hl.on("monitor.added", function()
    hl.timer(function() ranger_ecrans() end, { timeout = 300, type = "oneshot" })
end)

for _, evenement in ipairs({ "hyprland.start", "config.reloaded", "monitor.added", "monitor.removed",
                             "workspace.created", "workspace.removed", "workspace.move_to_monitor",
                             "workspace.active", "monitor.focused" }) do
    hl.on(evenement, function() renumeroter() end)
end
