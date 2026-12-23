# Tes réglages personnels

Rien ici n'est écrasé par les mises à jour. Tous les fichiers sont facultatifs.

| Fichier | Rôle |
|---|---|
| `hyprland.lua` | Chargé en dernier par Hyprland : il a le dernier mot |
| `kitty.conf` | Ajouté à la fin de la configuration du terminal |
| `meteo` | Ta ville (une ligne) : météo sur l'écran de verrouillage, via wttr.in |

Exemple de `hyprland.lua` :

```lua
hl.config({ general = { gaps_out = 20 } })
hl.bind("SUPER + B", hl.dsp.exec_cmd("firefox"), { description = "Navigateur" })
hl.on("hyprland.start", function() hl.exec_cmd("discord") end)
```

Supprimer `meteo` coupe la météo : aucune requête n'est alors envoyée.

Pour un écran (définition, échelle, position), passe plutôt par **Paramètres → Écrans** : ces
réglages-là sont prioritaires sur l'échelle calculée au branchement.
