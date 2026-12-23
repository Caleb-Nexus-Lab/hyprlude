-- Échelle de départ d'un écran, d'après sa définition et sa taille réelle (chargé par monitors.lua).
-- L'échelle « auto » d'Hyprland met par exemple un portable 14" Full HD à 1,5 : il ne reste que
-- 1280x720 de place, trop peu pour le bureau. Ici : la plus grande échelle confortable qui laisse
-- au moins 860 points de haut. Un réglage fait dans Paramètres → Écrans reste prioritaire.
local CANDIDATES = { {3,1}, {5,2}, {9,4}, {2,1}, {7,4}, {5,3}, {8,5}, {3,2}, {4,3}, {5,4}, {1,1} }
local PPP_CONFORT, HAUTEUR_MIN = 110, 860

function echelle_ideale(l, h, mm_l, mm_h)
    local vise
    if (mm_l or 0) > 0 and (mm_h or 0) > 0 then
        local ppp = math.sqrt(l * l + h * h) / (math.sqrt(mm_l * mm_l + mm_h * mm_h) / 25.4)
        vise = ppp / PPP_CONFORT
    else                                  -- taille inconnue (certains adaptateurs, projecteurs)
        vise = h >= 2160 and 1.5 or 1
    end
    vise = math.min(vise + 0.03, math.min(l, h) / HAUTEUR_MIN)
    for _, c in ipairs(CANDIDATES) do     -- taille logique entière, sinon Hyprland refuse
        if c[1] / c[2] <= vise and l * c[2] % c[1] == 0 and h * c[2] % c[1] == 0 then return c[1] / c[2] end
    end
    return 1
end
