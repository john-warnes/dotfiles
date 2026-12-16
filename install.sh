#!/usr/bin/env bash
#
# Quick install: run DotSetup.py (via DotSetup, which manages its venv).
#
# Usage:
#   ./install.sh              # same as: ./DotSetup --skip-user
#   ./install.sh --install    # any DotSetup.py arguments are passed through

set -euo pipefail

# Directory of this script, following symlinks. No `readlink -f`: macOS < 12.3
# does not have it, and macOS runs this with bash 3.2.
script_dir() {
    local path="$1" target
    while [ -L "$path" ]; do
        target="$(readlink "$path")"
        case "$target" in
            /*) path="$target" ;;
            *) path="$(dirname "$path")/$target" ;;
        esac
    done
    cd -P "$(dirname "$path")" && pwd
}
SCRIPT_DIR="$(script_dir "${BASH_SOURCE[0]}")"

if [[ $# -eq 0 ]]; then
    set -- --skip-user
fi

exec "$SCRIPT_DIR/DotSetup" "$@"
