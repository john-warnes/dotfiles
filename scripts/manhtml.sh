#!/usr/bin/env bash
#=================================================================
#  Revision  066
#  Modified  Wednesday, 11 March 2020
#=================================================================

# Open the w3schools reference page for an HTML tag, e.g. `manhtml.sh div`
if [[ $# -ne 1 || $1 == -h || $1 == --help ]]; then
    echo "Usage: $(basename "$0") <html tag>    e.g. $(basename "$0") div"
    exit 1
fi

url="https://www.w3schools.com/tags/tag_$1.asp"

case "$OSTYPE" in
darwin*) open "$url" ;;
*)
    if command -v xdg-open >/dev/null; then
        xdg-open "$url"
    else
        echo "$url"
    fi
    ;;
esac
