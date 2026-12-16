#!/usr/bin/env bash
#===============================================================================
#
#          FILE: showPalette.sh
#
#         USAGE: ./showPalette.sh [columns]
#
#   DESCRIPTION: Print the 256-color terminal palette, each entry in its own
#                color and named the way tmux themes use it (colour0..colour255).
#                Fills the terminal width; [columns] sets the number per line.
#
#        AUTHOR: John Warnes (), john@savagebee.org
#  ORGANIZATION: WSU
#       CREATED: 06/02/2017 02:03:01 AM
#===============================================================================

CELL=10 # "colour255" plus a space

if [[ ${1-} == -h || ${1-} == --help ]]; then
    cat <<HELP
Usage: $(basename "$0") [columns]

Print the 256-color terminal palette, each entry in its own color and named
the way tmux themes use it (colour0..colour255). Fills the terminal width;
[columns] sets the number of entries per line instead.
HELP
    exit 0
fi

if [[ -n ${1-} ]]; then
    COLUMNS_PER_LINE=$1
    if ! [[ $COLUMNS_PER_LINE =~ ^[1-9][0-9]*$ ]]; then
        echo "Usage: $(basename "$0") [columns]   (a number >= 1; default: fill the terminal)" >&2
        exit 1
    fi
else
    # Terminal width: tput when writing to a terminal, else $COLUMNS, else 80
    width=""
    [[ -t 1 ]] && width=$(tput cols 2>/dev/null)
    [[ $width =~ ^[0-9]+$ ]] || width=${COLUMNS:-80}
    [[ $width =~ ^[0-9]+$ ]] || width=80
    COLUMNS_PER_LINE=$((width / CELL))
    ((COLUMNS_PER_LINE < 1)) && COLUMNS_PER_LINE=1
fi

for ((i = 0; i < 256; i++)); do
    printf '\033[38;5;%dm%-*s' "$i" "$CELL" "colour$i"
    if ((i % COLUMNS_PER_LINE == COLUMNS_PER_LINE - 1 || i == 255)); then
        printf '\033[0m\n'
    fi
done
