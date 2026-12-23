-- lua tests/echelle.lua : échelle obtenue pour des écrans courants
dofile((arg[0]:match("^(.*)/tests/") or ".") .. "/hypr/echelle.lua")
local cas = {   -- nom, largeur, hauteur, mm, mm, échelle attendue
    { '15,6" HD',        1366,  768, 344, 194, 1 },     { '14" Full HD',   1920, 1080, 309, 174, 1.25 },
    { '15,6" Full HD',   1920, 1080, 344, 194, 1.25 },  { '24" Full HD',   1920, 1080, 531, 299, 1 },
    { '14" 1920x1200',   1920, 1200, 302, 189, 4/3 },  { '27" QHD',       2560, 1440, 597, 336, 1 },
    { '14" QHD',         2560, 1440, 309, 174, 5/3 },   { '13" 2560x1600', 2560, 1600, 286, 179, 5/3 },
    { '27" 4K',          3840, 2160, 597, 336, 1.5 },   { '32" 4K',        3840, 2160, 708, 398, 1.25 },
    { '15,6" 4K',        3840, 2160, 344, 194, 2.5 },   { '34" ultra-large', 3440, 1440, 800, 335, 1 },
    { 'Full HD, taille inconnue', 1920, 1080, 0, 0, 1 }, { '4K, taille inconnue', 3840, 2160, 0, 0, 1.5 },
}
local rates = 0
for _, c in ipairs(cas) do
    local e = echelle_ideale(c[2], c[3], c[4], c[5])
    local bon = math.abs(e - c[6]) < 0.001 and c[3] / e >= math.min(c[3], 860)
    if not bon then rates = rates + 1 end
    print(("%s %-26s %dx%d -> %.4g  (place : %dx%d)"):format(bon and "ok   " or "ECHEC", c[1], c[2], c[3], e, c[2] / e, c[3] / e))
end
os.exit(rates == 0)
