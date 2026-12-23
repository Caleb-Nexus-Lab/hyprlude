#!/usr/bin/env bash
# Apparence des applis GTK (gsettings), appliquée une fois par install.sh. Les valeurs d'avant
# sont gardées par install.sh et remises par desinstaller.sh.
regler() { gsettings set org.gnome.desktop.interface "$1" "$2"; }
regler gtk-theme           adw-gtk3-dark
regler color-scheme        prefer-dark
regler icon-theme          Papirus-Dark
regler cursor-theme        Adwaita
regler cursor-size         24
regler font-name           'Inter 12'
regler document-font-name  'Inter 12'
regler monospace-font-name 'JetBrainsMono Nerd Font 12'
