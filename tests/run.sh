#!/usr/bin/env bash
# Run the dotfiles test suite (Linux and macOS, bash 3.2+).
#
# Tests never touch your real home or this checkout: each one runs in a
# temporary HOME with its own copy of the repository. Tools that are not
# installed (zsh, nvim, tmux, gpg...) are skipped, not failed.
#
# Usage:
#   tests/run.sh                          all tests
#   tests/run.sh test_backup              one module
#   tests/run.sh test_backup.RestoreTest  one class (or .test_name for one test)
#   tests/run.sh -k restore               tests whose name contains "restore"
#
# Options:
#   --network   also run tests that download (fresh venv, minpac, vim plugins)
#   --keep      keep the sandbox directories (paths are printed)
#   -v          list every test (other unittest options are passed through)
#   -h, --help  show this help
set -euo pipefail

# Portable script directory (macOS before 12.3 has no `readlink -f`)
script_dir() {
    local src="${BASH_SOURCE[0]}" dir
    while [[ -L "$src" ]]; do
        dir="$(cd -P "$(dirname "$src")" && pwd)"
        src="$(readlink "$src")"
        [[ "$src" == /* ]] || src="$dir/$src"
    done
    cd -P "$(dirname "$src")" && pwd
}

TESTS_DIR="$(script_dir)"
ROOT="$(dirname "$TESTS_DIR")"

args=()
named=false
for arg in "$@"; do
    case "$arg" in
    --network) export DOT_TEST_NETWORK=1 ;;
    --keep) export DOT_TEST_KEEP=1 ;;
    -h | --help)
        sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d; s/^# \{0,1\}//'
        exit 0
        ;;
    -*) args+=("$arg") ;;
    *)
        args+=("$arg")
        # `-k pattern` takes a value; anything else not starting with - is a test name
        [[ ${#args[@]} -ge 2 && "${args[${#args[@]}-2]}" == "-k" ]] || named=true
        ;;
    esac
done

# The tests run DotSetup.py, which needs `packaging`: use the DotSetup venv,
# created or updated by the wrapper (no other side effects with --help)
"$ROOT/DotSetup" --help >/dev/null
PYTHON="$ROOT/.venv/bin/python"

echo "Python:  $("$PYTHON" -c 'import sys; print(sys.version.split()[0])')"
echo "Network tests: $([[ "${DOT_TEST_NETWORK:-}" == 1 ]] && echo on || echo "off (--network to enable)")"
echo

cd "$TESTS_DIR"
if $named; then
    exec "$PYTHON" -m unittest ${args[@]+"${args[@]}"}
else
    exec "$PYTHON" -m unittest discover -s . -p 'test_*.py' ${args[@]+"${args[@]}"}
fi
