-- =============================================================================
-- Écrans — règles PERMANENTES (chargées par hyprland.lua)
--
-- Les choix faits avec Super+P (étendre, dupliquer…) sont temporaires :
-- ils sont oubliés quand on débranche l'écran ou qu'on rouvre le couvercle.
--
-- Diagnostic : hyprctl monitors all
-- =============================================================================

-- Règle par défaut pour tout écran inconnu : résolution native, placé à droite
-- du précédent, échelle calculée automatiquement.
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto-right",
    scale    = "auto",
})

-- Échelle calculée pour chaque écran sans réglage enregistré (echelle.lua). Refait ici, pendant la
-- lecture de la config, pour qu'un « hyprctl reload » ne repasse pas par une autre échelle.
dofile(os.getenv("HOME") .. "/.config/hypr/echelle.lua")
local echelles = {}                       -- nom -> échelle déjà appliquée

local function ecran_enregistre(m)        -- réglé dans Paramètres → Écrans
    local f = io.open(os.getenv("HOME") .. "/.config/hypr/monitors-saved.json")
    if not f then return false end
    local t = f:read("a"); f:close()
    return t:find('"' .. m.name .. '"', 1, true) ~= nil
        or (m.description or "") ~= "" and t:find('"desc:' .. m.description .. '"', 1, true) ~= nil
end

function ajuster_echelles()
    for _, m in ipairs(hl.get_monitors()) do
        -- Virtual-* : machine virtuelle, gérée à la fin de hyprland.lua
        if not echelles[m.name] and not m.name:match("^Virtual") and not ecran_enregistre(m) and m.width > 0 then
            echelles[m.name] = echelle_ideale(m.width, m.height, m.physical_width, m.physical_height)
            hl.monitor({ output = m.name, mode = "preferred", position = "auto-right", scale = echelles[m.name] })
        end
    end
end
function echelle_de(nom) return echelles[nom] or "auto" end    -- pour le menu Super+P
ajuster_echelles()
for _, evenement in ipairs({ "hyprland.start", "monitor.added" }) do
    hl.on(evenement, function() ajuster_echelles() end)
end

-- Exemple pour un écran que tu branches souvent (repéré par sa description,
-- voir « hyprctl monitors » ; marche quel que soit le port utilisé) :
-- hl.monitor({
--     output   = "desc:Dell Inc. DELL U2720Q XXXXXX",
--     mode     = "3840x2160@60",
--     position = "auto-right",
--     scale    = 1.5,
-- })

-- Réglages choisis dans l'appli Paramètres (panneau Écrans) : chargés en dernier,
-- donc prioritaires sur les règles ci-dessus. Fichier généré, absent au départ.
pcall(dofile, os.getenv("HOME") .. "/.config/hypr/monitors-saved.lua")

-- Fréquence impossible pour la liaison : un écran réglé en direct (ex. 144 Hz, règle enregistrée
-- par sa description) puis branché par un dock qui propose moins. Si la fréquence demandée n'est
-- pas dans les modes de l'écran, on prend la meilleure de la même définition.
local function frequence_possible()
    for _, m in ipairs(hl.get_monitors()) do
        local actuel, meilleur, existe = m.mode, nil, false
        if type(actuel) == "table" and type(m.available_modes) == "table" then
            for _, mode in ipairs(m.available_modes) do
                if mode.width == actuel.width and mode.height == actuel.height then
                    if math.abs(mode.refresh_rate - actuel.refresh_rate) < 0.5 then existe = true end
                    if not meilleur or mode.refresh_rate > meilleur.refresh_rate then meilleur = mode end
                end
            end
            if not existe and meilleur then
                hl.monitor({ output = m.name, mode = string.format("%dx%d@%.3f",
                    meilleur.width, meilleur.height, meilleur.refresh_rate) })
            end
        end
    end
end
for _, evenement in ipairs({ "hyprland.start", "config.reloaded", "monitor.added" }) do
    hl.on(evenement, function()
        hl.timer(frequence_possible, { timeout = 500, type = "oneshot" })
    end)
end
