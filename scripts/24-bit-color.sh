#!/usr/bin/env bash
# Draw 24-bit (true color) gradients to check that the terminal, and tmux
# inside it, shows true color. Smooth gradients: true color works. Visible
# bands or steps: the colors are reduced to the 256-color palette.
#
#   24-bit-color.sh           ESC[48;2;R;G;Bm   semicolons: what nearly every
#                                               program (Vim, tmux...) sends
#   24-bit-color.sh --colon   ESC[48:2::R:G:Bm  ITU T.416 colon form (the empty
#                                               field is the color space ID)
#
# Based on https://github.com/gnachman/iTerm2/blob/master/tests/24-bit-color.sh

case "${1-}" in
"") FORMAT='\033[48;2;%d;%d;%dm' ;;
--colon) FORMAT='\033[48:2::%d:%d:%dm' ;;
*)
    sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
    [[ $1 == -h || $1 == --help ]] && exit 0
    exit 1
    ;;
esac

setBackgroundColor() {
    # shellcheck disable=SC2059
    printf "$FORMAT" "$1" "$2" "$3"
}

resetOutput() {
    printf '\033[0m\n'
}

# Color $1 (0-255) along the HSV hue circle, as "red green blue" (0-255 each)
rainbowColor() {
    local h=$(($1 / 43)) f t q
    f=$(($1 - 43 * h))
    t=$((f * 255 / 43))
    q=$((255 - t))
    case $h in
    0) echo "255 $t 0" ;;
    1) echo "$q 255 0" ;;
    2) echo "0 255 $t" ;;
    3) echo "0 $q 255" ;;
    4) echo "$t 0 255" ;;
    5) echo "255 0 $q" ;;
    *) echo "0 0 0" ;;
    esac
}

# gradient LABEL COLOR FROM TO: one row of 128 cells, COLOR = red|green|blue|rainbow
gradient() {
    local label=$1 color=$2 from=$3 to=$4 step=1 i
    ((from > to)) && step=-1
    printf '%s: ' "$label"
    for ((i = from; ; i += step)); do
        case $color in
        red) setBackgroundColor "$i" 0 0 ;;
        green) setBackgroundColor 0 "$i" 0 ;;
        blue) setBackgroundColor 0 0 "$i" ;;
        rainbow) setBackgroundColor $(rainbowColor "$i") ;;
        esac
        printf ' '
        ((i == to)) && break
    done
    resetOutput
}

gradient 1 red 0 127
gradient 2 red 255 128
gradient 3 green 0 127
gradient 4 green 255 128
gradient 5 blue 0 127
gradient 6 blue 255 128
gradient 7 rainbow 0 127
gradient 8 rainbow 255 128
