#!/bin/bash
# Set status-left and status-right based on terminal width
# Called from tmux hooks: client-resized, session-created
# Meters, weather and window labels come from ONE long-running process, status_meters.py.
COLS=$(tmux display-message -p '#{client_width}' 2>/dev/null || echo 200)

PL=$'\ue0b6'  # powerline left half circle
PR=$'\ue0b4'  # powerline right half circle
METERS="~/.claude/popups/.venv/bin/python ~/.claude/popups/status_meters.py"
METER_PILL="#[fg=#374145,bg=default]${PL}#[bg=#374145]"
TIME_PILL="#[fg=#374145,bg=default]${PR} #[fg=#7fbbb3,bg=default]${PL}#[fg=#232a2e,bg=#7fbbb3,bold]"

if (( COLS >= 180 )); then
    tmux set -g status-left \
        "#[fg=#a7c080,bg=default]${PL}#[bg=#a7c080,fg=#232a2e,bold] 🧵 #S #[fg=#a7c080,bg=#374145]${PR}#[fg=#d3c6aa,bg=#374145] 💻 #h #[fg=#374145,bg=default]${PR} "
    tmux set -g status-right \
        "${METER_PILL}#(${METERS} --wide) #[fg=#859289] %d %b ${TIME_PILL} %-I:%M%p #[fg=#7fbbb3,bg=default]${PR} "
else
    tmux set -g status-left \
        "#[fg=#a7c080,bg=default]${PL}#[bg=#a7c080,fg=#232a2e,bold] 🧵 #[fg=#a7c080,bg=default]${PR} "
    tmux set -g status-right \
        "${METER_PILL}#(${METERS}) #[fg=#859289] %d %b ${TIME_PILL} %-I:%M%p #[fg=#7fbbb3,bg=default]${PR} "
fi
