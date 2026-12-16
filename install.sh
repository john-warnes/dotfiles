#!/usr/bin/env bash
#
# Quick install: run DotSetup.py (via DotSetup, which manages its venv).
#
# Usage:
#   ./install.sh              # same as: ./DotSetup --skip-user
#   ./install.sh --install    # any DotSetup.py arguments are passed through

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")" && pwd)"

if [[ $# -eq 0 ]]; then
    set -- --skip-user
fi

exec "$SCRIPT_DIR/DotSetup" "$@"
