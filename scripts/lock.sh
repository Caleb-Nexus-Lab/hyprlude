#!/usr/bin/env bash
# Verrouille la session (une seule instance de hyprlock à la fois)
pidof hyprlock >/dev/null || exec hyprlock
