#!/bin/sh
# Runs INSIDE a test container (as root): install the tools with the distro's
# own package manager, copy the repository from /src and run the test suite.
# POSIX sh: some images have no bash until it is installed here.
set -eu

log() { printf '\n=== %s\n' "$*"; }

# Optional packages that may not exist on a release (e.g. neovim on Rocky
# without EPEL) are installed separately: the tests skip missing tools.
log "Installing packages"
if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends \
        python3 python3-venv git ca-certificates tar xz-utils procps ncurses-bin ncurses-term \
        vim tmux zsh openssh-client gnupg bash-completion sudo adduser passwd iproute2 >/dev/null
    apt-get install -y -qq --no-install-recommends neovim >/dev/null 2>&1 || echo "(no neovim package)"
    # Ubuntu 18.04 ships Python 3.6; DotSetup needs 3.8+
    if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))'; then
        apt-get install -y -qq --no-install-recommends python3.8 python3.8-venv >/dev/null
        export DOTSETUP_PYTHON=python3.8
    fi
elif command -v dnf >/dev/null; then
    dnf install -y -q python3 git tar xz procps-ng ncurses findutils which \
        vim-enhanced tmux zsh openssh-clients gnupg2 sudo iproute shadow-utils >/dev/null
    dnf install -y -q neovim >/dev/null 2>&1 || echo "(no neovim package)"
elif command -v pacman >/dev/null; then
    pacman -Sy --noconfirm --needed python git tar xz procps-ng ncurses which \
        vim neovim tmux zsh openssh gnupg bash-completion sudo iproute2 >/dev/null
elif command -v apk >/dev/null; then
    # On the bash:3.2 image, /usr/local/bin/bash (3.2) stays first on PATH
    command -v bash >/dev/null || apk add -q bash
    apk add -q python3 git git-prompt tar xz procps ncurses coreutils findutils grep \
        vim neovim tmux zsh openssh-client gnupg
elif command -v zypper >/dev/null; then
    zypper -n -q install python3 git tar xz procps ncurses-utils which \
        vim neovim tmux zsh openssh-clients gpg2 >/dev/null
else
    echo "No supported package manager found" >&2
    exit 2
fi

log "Versions"
for tool in bash python3 git vim nvim tmux zsh ssh gpg; do
    if command -v "$tool" >/dev/null; then
        case "$tool" in
        ssh) printf '%-8s %s\n' "$tool" "$(ssh -V 2>&1)" ;;
        tmux) printf '%-8s %s\n' "$tool" "$(tmux -V)" ;;
        *) printf '%-8s %s\n' "$tool" "$("$tool" --version 2>&1 | head -1)" ;;
        esac
    else
        printf '%-8s %s\n' "$tool" "(not installed)"
    fi
done
[ -n "${DOTSETUP_PYTHON:-}" ] && printf '%-8s %s\n' "python" "$("$DOTSETUP_PYTHON" --version) (DOTSETUP_PYTHON)"

log "Copying repository"
mkdir -p /root/dotfiles
cp -R /src/. /root/dotfiles/
cd /root/dotfiles

log "Running tests"
export TERM=xterm-256color
export DOT_TEST_SYSTEM=1   # throwaway container: tests may create Linux users
exec bash tests/run.sh ${DOT_TEST_ARGS:-}
