# Hyprlude

Un prélude à Hyprland : un bureau **Hyprland en français, prêt à l'emploi**, pour essayer sans
tout configurer soi-même et sans abandonner son bureau actuel.

![Le bureau et le centre de contrôle](captures/centre.jpg)

> **Projet jeune**, partagé tel quel, sans garantie. Il n'a été testé qu'en machine virtuelle : si tu
> l'essaies sur un vrai PC, ton retour est le bienvenu dans les *Issues*, même si tout va bien.
>
> Projet imaginé, dirigé et utilisé au quotidien par Caleb (dans sa version personnelle). Le code a
> été écrit en grande partie par Claude (IA d'Anthropic). Relis `install.sh` ou lance-le avec
> `--essai` avant de l'installer.
>
> Projet personnel, sans lien avec l'équipe d'Hyprland.

## Ce que tu obtiens

- Une barre, un centre de contrôle, un lanceur et un écran de verrouillage assortis, en français.
- Des **couleurs tirées du fond d'écran** : barre, menus, terminal et applis GTK et Qt suivent.
- Une appli **Paramètres** (Super+I) : Wi-Fi, Bluetooth, son, écrans, clavier, raccourcis…
- Les claviers francophones : AZERTY, AFNOR, BÉPO, belge, suisse romand, canadien.
- Une fenêtre d'aide avec les raccourcis essentiels (Super+F1), ouverte au premier démarrage.

| Lanceur et fenêtres en mosaïque | Paramètres | Verrouillage |
|---|---|---|
| ![Lanceur](captures/lanceur.jpg) | ![Paramètres](captures/parametres.jpg) | ![Verrouillage](captures/verrou.jpg) |

## Prérequis

- **Arch Linux** à jour, ou un dérivé proche comme EndeavourOS (non testé pour l'instant).
- Un écran d'au moins **1366×768**, jusqu'à la 4K. L'échelle est choisie d'après la taille de
  l'écran, et se change dans Paramètres → Écrans.
- Une carte graphique **Intel ou AMD**. NVIDIA n'est pas testé.
- **NetworkManager** pour le menu Wi-Fi (c'est le cas par défaut avec GNOME ou KDE).

## Installer

```bash
sudo pacman -S --needed git
git clone https://github.com/Caleb-Nexus-Lab/hyprlude.git ~/hyprlude
~/hyprlude/install.sh --essai   # montre tout ce qui serait fait, sans rien changer
~/hyprlude/install.sh
```

Déconnecte-toi, puis choisis **Hyprland** à l'écran de connexion. Pour revenir à ton ancien
bureau : Super+M, puis choisis-le au même endroit.

### Ce que l'installation change

| Quoi | Détail |
|---|---|
| Paquets | Dépôts officiels seulement, rien de l'AUR. Le système est mis à jour au passage |
| `~/.config` | Des liens vers ce dossier. Tes fichiers sont renommés en `.avant-hyprlude` |
| Applis GTK | Thème sombre, icônes Papirus, police Inter : **visible aussi dans GNOME** |
| Services | Bluetooth et profils d'énergie, s'ils ne sont pas déjà actifs |
| Écran de connexion | Aucun changement s'il y en a un ; sinon, SDDM est proposé |

Le pare-feu, les mots de passe et le démarrage ne sont pas touchés.

## Les raccourcis à connaître

Super est la touche avec le logo Windows.

| Raccourci | Action |
|---|---|
| Super+R | Chercher une application |
| Super+Entrée | Terminal |
| Super+F | Fichiers |
| Super+Q | Fermer la fenêtre |
| Super+↑ / ↓ | Bureau précédent / suivant |
| Super+W | Changer de fond et de couleurs |
| Super+Maj+S | Capture d'écran |
| Super+I | Paramètres |
| Super+M | Se déconnecter |
| Super+F1 | Tous les raccourcis essentiels |

## Personnaliser

La plupart des réglages sont dans l'appli Paramètres. Pour le reste, mets tes fichiers dans
[`perso/`](perso/LISEZMOI.md) : les mises à jour n'y touchent jamais. Tes fonds d'écran vont dans
le dossier `Fonds` de tes images.

## Mettre à jour, désinstaller

```bash
~/hyprlude/scripts/mettre-a-jour.sh   # garde tes réglages
~/hyprlude/desinstaller.sh            # remet tes anciens fichiers et réglages
```

La désinstallation propose aussi de retirer les paquets ajoutés, avec ta confirmation.

## Vie privée

La météo de l'écran de verrouillage est **désactivée** tant que tu n'indiques pas de ville. Si tu
le fais, le nom de la ville est envoyé à [wttr.in](https://wttr.in). Quand tu
écoutes de la musique en ligne, l'écran de verrouillage télécharge la pochette à l'adresse donnée
par ton lecteur. Hyprlude ne contient ni statistiques ni télémétrie.

## Tester dans une VM

`tests/vm.sh` crée une machine virtuelle Arch jetable (QEMU/KVM, sans sudo).

## Licence

[MIT](LICENSE). Les fonds d'écran visibles sur les captures sont ceux fournis avec Hyprland.
