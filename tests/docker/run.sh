#!/usr/bin/env bash
# Run the test suite in Linux containers, one per image, with each distro's own
# packages (vim, neovim, tmux, zsh, ssh, gpg, python).
#
# Usage:
#   tests/docker/run.sh                         the default images (below)
#   tests/docker/run.sh ubuntu:24.04 alpine     only these images
#   tests/docker/run.sh -- -k backup            extra arguments for tests/run.sh
#
# Options:
#   -j N          containers at a time (default 3)
#   --offline     skip the tests that download (venv, plugins); packages are
#                 still installed from the distro mirrors
#   --engine E    docker (default) or podman
#   -h, --help    show this help
#
# Only files git would commit are copied in (no .git, venvs, backups, secure/,
# user.env or downloaded plugins). Logs: tests/docker/logs/<image>.log
set -euo pipefail

DEFAULT_IMAGES=(
    ubuntu:18.04   # the minimum versions: vim 8.0, nvim 0.2, tmux 2.6, zsh 5.4, gpg 2.2
    ubuntu:20.04
    ubuntu:22.04
    ubuntu:24.04
    debian:12
    fedora:latest
    archlinux:latest
    alpine:latest
    bash:3.2       # macOS's bash 3.2 (Alpine based)
)

script_dir() {
    local src="${BASH_SOURCE[0]}" dir
    while [[ -L "$src" ]]; do
        dir="$(cd -P "$(dirname "$src")" && pwd)"
        src="$(readlink "$src")"
        [[ "$src" == /* ]] || src="$dir/$src"
    done
    cd -P "$(dirname "$src")" && pwd
}

DOCKER_DIR="$(script_dir)"
ROOT="$(cd "$DOCKER_DIR/../.." && pwd)"
LOG_DIR="$DOCKER_DIR/logs"
ENGINE=docker
JOBS=3
TEST_ARGS="--network -v"  # -v: the log lists every test and skip reason
images=()

while (($#)); do
    case "$1" in
    -j) JOBS="$2"; shift 2 ;;
    --offline) TEST_ARGS="-v"; shift ;;
    --engine) ENGINE="$2"; shift 2 ;;
    -h | --help)
        sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d; s/^# \{0,1\}//'
        exit 0
        ;;
    --) shift; TEST_ARGS="$TEST_ARGS $*"; break ;;
    -*) echo "Unknown option: $1" >&2; exit 2 ;;
    *) images+=("$1"); shift ;;
    esac
done
[[ ${#images[@]} -gt 0 ]] || images=("${DEFAULT_IMAGES[@]}")

command -v "$ENGINE" >/dev/null || { echo "$ENGINE is not installed" >&2; exit 2; }

# Stage the files git would commit (tracked + new, minus ignored and deleted)
STAGE="$(mktemp -d "${TMPDIR:-/tmp}/dottest-stage.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
(
    cd "$ROOT"
    git ls-files -co --exclude-standard | while IFS= read -r file; do
        [[ -e "$file" || -L "$file" ]] && printf '%s\n' "$file"
    done | tar -cf - -T - | tar -xf - -C "$STAGE"
)
mkdir -p "$LOG_DIR"

run_image() {
    local image="$1" log="$LOG_DIR/${1//[:\/]/_}.log" start=$SECONDS status
    if "$ENGINE" run --rm -v "$STAGE:/src:ro" -e DOT_TEST_ARGS="$TEST_ARGS" \
        --entrypoint /bin/sh "$image" /src/tests/docker/provision.sh >"$log" 2>&1; then
        status=PASS
    else
        status=FAIL
    fi
    # Summary: unittest's last result line (e.g. "OK (skipped=3)" or "FAILED (failures=1)")
    local result
    result="$(grep -E '^(OK|FAILED)' "$log" | tail -1)"
    printf '%-18s %s  %4ss  %s\n' "$image" "$status" "$((SECONDS - start))" "${result:-see $log}"
    [[ $status == PASS ]]
}

echo "Running ${#images[@]} image(s), $JOBS at a time; logs in $LOG_DIR"
echo
failed=0
pids=()
for image in "${images[@]}"; do
    run_image "$image" &
    pids+=($!)
    if ((${#pids[@]} >= JOBS)); then
        wait "${pids[0]}" || failed=$((failed + 1))
        pids=("${pids[@]:1}")
    fi
done
for pid in ${pids[@]+"${pids[@]}"}; do
    wait "$pid" || failed=$((failed + 1))
done

echo
if ((failed)); then
    echo "$failed image(s) failed"
    exit 1
fi
echo "All images passed"
