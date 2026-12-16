#!/bin/bash -
#===============================================================================
#
#          FILE: showColors.sh
#
#         USAGE: ./showColors.sh [columns]
#
#   DESCRIPTION: Print the 256 terminal colors with their tmux names
#                (colour0..colour255), [columns] per line (default 4)
#
#       OPTIONS: ---
#  REQUIREMENTS: ---
#          BUGS: ---
#         NOTES: ---
#        AUTHOR: John Warnes (), john@savagebee.org
#  ORGANIZATION: WSU
#       CREATED: 06/02/2017 02:03:01 AM
#      REVISION:  ---
#===============================================================================

BREAK=${1:-4}
if ! [[ $BREAK =~ ^[1-9][0-9]*$ ]]; then
    echo "Usage: $(basename "$0") [columns]   (a number >= 1, default 4)" >&2
    exit 1
fi
for i in {0..255} ; do
    printf "\x1b[38;5;${i}mcolour${i} \t"
    if [ $(( i % BREAK )) -eq $((BREAK - 1)) ] ; then
        printf "\n"
    fi
done
printf "\x1b[0m"   # back to the default color
(( 256 % BREAK )) && printf "\n"
exit 0
