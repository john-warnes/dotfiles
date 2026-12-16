#!/usr/bin/env bash

# =rev================================================================
#          FILE  colors.sh
#         USAGE  ./colors.sh
#
#        AUTHOR  John Warnes (), john@warnes.email
#      Revision  023
#      Modified  Wednesday, 4 February 2026
# ====================================================================

# Use colors
# If connected to a terminal [ -t 1 ] and the CLICOLOR env set set
if [ -t 1 ] && [ "${CLICOLOR:-0}" = "1" ]; then

    # Output an ANSI escape sequence
    esc() {
        printf '\033%s' "$1"
    }

    # Reset
    RESET=$(esc '[0m')  # Reset all modes and colors

    # Foreground
    BLACK=$(esc '[30m')
    RED=$(esc '[31m')
    GREEN=$(esc '[32m')
    YELLOW=$(esc '[33m')
    BLUE=$(esc '[34m')
    MAGENTA=$(esc '[35m')
    CYAN=$(esc '[36m')
    WHITE=$(esc '[37m')
    DEFAULT=$(esc '[39m')

    # Background
    BACK_BLACK=$(esc '[40m')
    BACK_RED=$(esc '[41m')
    BACK_GREEN=$(esc '[42m')
    BACK_YELLOW=$(esc '[43m')
    BACK_BLUE=$(esc '[44m')
    BACK_MAGENTA=$(esc '[45m')
    BACK_CYAN=$(esc '[46m')
    BACK_WHITE=$(esc '[47m')
    BACK_DEFAULT=$(esc '[49m')

    # Modes
    BOLD=$(esc '[1m')
    NORMAL=$(esc '[22m')
    DIM=$(esc '[2m')

    # Advanced Modes
    ITALIC=$(esc '[3m')
    UNDERLINE=$(esc '[4m')
    BLINK=$(esc '[5m')
    INVERSE=$(esc '[7m')
    HIDDEN=$(esc '[8m')
    STRIKETHROUGH=$(esc '[9m')

    # Reset Modes (Only unsets the mode)
    BOLD_RESET=$(esc '[22m')
    DIM_RESET=$(esc '[22m')
    ITALIC_RESET=$(esc '[23m')
    UNDERLINE_RESET=$(esc '[24m')
    BLINK_RESET=$(esc '[25m')
    INVERSE_RESET=$(esc '[27m')
    HIDDEN_RESET=$(esc '[28m')
    STRIKETHROUGH_RESET=$(esc '[29m')
else
    # Empty (not unset) so scripts using `set -u` still work without colors
    RESET='' BLACK='' RED='' GREEN='' YELLOW='' BLUE='' MAGENTA='' CYAN='' WHITE=''
    DEFAULT='' BACK_BLACK='' BACK_RED='' BACK_GREEN='' BACK_YELLOW='' BACK_BLUE=''
    BACK_MAGENTA='' BACK_CYAN='' BACK_WHITE='' BACK_DEFAULT='' BOLD='' NORMAL='' DIM=''
    ITALIC='' UNDERLINE='' BLINK='' INVERSE='' HIDDEN='' STRIKETHROUGH='' BOLD_RESET=''
    DIM_RESET='' ITALIC_RESET='' UNDERLINE_RESET='' BLINK_RESET='' INVERSE_RESET=''
    HIDDEN_RESET='' STRIKETHROUGH_RESET=''
fi

# Banner only when run directly (./colors.sh), not when sourced: a sourcing
# script's own arguments would otherwise trigger it
if [ -n "${BASH_VERSION:-}" ] && [ "${BASH_SOURCE[0]}" = "$0" ]; then
    echo "$BOLD${RED}C${GREEN}O${YELLOW}L${BLUE}O${RED}R${GREEN}S$RESET$BOLD support$GREEN ON$RESET"
fi
