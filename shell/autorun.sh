#!/usr/bin/env bash

# =rev=======================================================================
#          File: autorun.sh
#        Author: John Warnes, johnw@gurutechnologies.net
#       Created: 08/30/2022 03:09:00 PM
#      Revision: 0172
#      Modified: Friday, 20 March 2026
#       Version: 2.0.0
# ===========================================================================

# ============================================================================
# Setup colors in the shell
# ============================================================================
Colors() {
    if [[ -f $DOT_FILES/scripts/colors.sh ]]; then
        source "$DOT_FILES/scripts/colors.sh"
    fi
}
# } ===

# ============================================================================
# Detect the running shell {
# ============================================================================
# Use the running shell, not $SHELL: $SHELL is the login shell, so it is wrong
# when e.g. bash is started from zsh (the macOS default) or vice versa.
DetectShell() {
    if [ -n "$ZSH_VERSION" ]; then
        DOT_SHELL=zsh
    elif [ -n "$BASH_VERSION" ]; then
        DOT_SHELL=bash
    else
        DOT_SHELL=sh
    fi
}
# } ===

# ============================================================================
# Check if this has already been run {
# ============================================================================
# The guard is a NON-exported variable: aliases, functions, prompt and shell
# options are not inherited by child shells (new tmux panes, nested shells),
# so each shell must run the setup once. An exported guard skipped them all.
RunCheck() {
    if [[ $_DOT_FILES_LOADED == 1 ]]; then
        echo 1
    else
        echo 0
    fi
}
# } ===

# ============================================================================
# Detect OS {
# ============================================================================
DetectOS() {
    if [[ -f $DOT_FILES/scripts/detectOS.sh ]]; then
        source "$DOT_FILES/scripts/detectOS.sh"
    fi
}
# } ===

# ============================================================================
# SSH Terminal Configuration {
# ============================================================================
SSHConfiguration() {
    # Check if we're in an SSH session
    if [ -n "$SSH_CLIENT" ] || [ -n "$SSH_TTY" ] || [ -n "$SSH_CONNECTION" ]; then
        # Ensure proper TERM for colors over SSH
        case "$TERM" in
            xterm|xterm-color|xterm-256color)
                export TERM=xterm-256color
                ;;
            screen|screen-256color)
                export TERM=screen-256color
                ;;
            tmux|tmux-256color)
                export TERM=tmux-256color
                ;;
        esac

        # Enable true color support if terminal supports it
        if [ -z "$COLORTERM" ]; then
            export COLORTERM=truecolor
        fi

        # Set locale for proper character encoding
        export LC_ALL=en_US.UTF-8
        export LANG=en_US.UTF-8

        printf "${RESET}${GREEN}SSH Session$RESET|"
    fi
}
# } ===

# ============================================================================
# Script Path {
# ============================================================================
ScriptsPath() {
    if [[ -d $DOT_FILES/scripts ]]; then
        case ":$PATH:" in
            *":$DOT_FILES/scripts:"*) ;;
            *) export PATH="$PATH:$DOT_FILES/scripts" ;;
        esac
        printf "${RESET}${GREEN}Scripts Path$RESET|"
    else
        printf "${RESET}${YELLOW}!! Scripts Path !!$RESET "
    fi
}
# } ===

# ============================================================================
# Shell Aliases {
# ============================================================================
ShellAliases() {
    if [[ -f $DOT_FILES/shell/shell_aliases ]]; then
        source "$DOT_FILES/shell/shell_aliases"
    fi
}
# } ===

# ============================================================================
# Personal Aliases {
# ============================================================================
PersonalAliases() {
    if [[ -f $DOT_FILES/secure/personal_aliases ]]; then
        source "$DOT_FILES/secure/personal_aliases"
    fi
}
# } ===

# ============================================================================
# User Information {
# ============================================================================
# $DOT_FILES/user.env is written by DotSetup.py (--install). Export it so any
# script or program can use DOT_USER_NAME, DOT_USER_EMAIL, etc.
UserInfo() {
    if [[ -f $DOT_FILES/user.env ]]; then
        . "$DOT_FILES/user.env"
        export DOT_USER_NAME DOT_USER_USER DOT_USER_COMPANY DOT_USER_EMAIL DOT_USER_EDITOR
    fi
}
# } ===

# ============================================================================
# Set Cursor {
# ============================================================================
SetCursor() {
    if [[ -f $DOT_FILES/shell/set_cursor.sh ]]; then
        source "$DOT_FILES/shell/set_cursor.sh"
        printf "${RESET}${GREEN}SetCursor$RESET|"
    fi
}
# } ===

# ============================================================================
# Completion (bash: Linux + OSX, zsh: everywhere) {
# ============================================================================
Completion() {
    if [[ $DOT_SHELL == zsh ]]; then
        # macOS ships zsh without completion enabled; skip if a framework
        # (oh-my-zsh, prezto, ...) already ran compinit.
        if (( ! ${+functions[compdef]} )); then
            if command -v brew &>/dev/null; then
                fpath=("$(brew --prefix)/share/zsh/site-functions" $fpath)
            fi
            autoload -Uz compinit && compinit -i
        fi
        printf "${RESET}${GREEN}Zsh Complete$RESET|"
        return
    fi

    [[ $DOT_SHELL == bash ]] || return
    shopt -oq posix && return

    local f
    for f in /usr/share/bash-completion/bash_completion \
             /etc/bash_completion \
             "${HOMEBREW_PREFIX:-/opt/homebrew}/etc/profile.d/bash_completion.sh" \
             /usr/local/etc/profile.d/bash_completion.sh \
             "${HOMEBREW_PREFIX:-/opt/homebrew}/etc/bash_completion" \
             /usr/local/etc/bash_completion; do
        if [ -f "$f" ]; then
            . "$f"
            printf "${RESET}${GREEN}Bash Complete$RESET|"
            return
        fi
    done
    printf "${RESET}${YELLOW}!! Bash Completion !!$RESET "
}
#} ===

# ============================================================================
# Bash Git Prompt {
# ============================================================================
checkvenv() {
    if [[ -n "$VIRTUAL_ENV" ]]; then
        echo "($(basename "$VIRTUAL_ENV")) "
    fi
}

shortpwd() {
    local pwd_str
    if [[ "$PWD" == "$HOME" ]]; then
        pwd_str="~"
    elif [[ "$PWD" == "$HOME/"* ]]; then
        pwd_str="~${PWD#"$HOME"}"
    else
        pwd_str="$PWD"
    fi

    local max_len=30
    if [[ ${#pwd_str} -le $max_len ]]; then
        printf '%s' "$pwd_str"
        return
    fi
    # Preserve leading ~ so home paths show as ~.../tail instead of .../tail
    local prefix=""
    local trimmed="$pwd_str"
    if [[ "$trimmed" == '~/'* ]]; then
        prefix="~"
        trimmed="${trimmed#\~}"  # e.g. /a/b/c/d
    fi
    while [[ ${#trimmed} -gt $max_len ]]; do
        local next="${trimmed#*/}"
        [[ "$next" == "$trimmed" ]] && break
        trimmed="$next"
    done
    printf $'\001\033[90m\002%s...\001\033[01;34m\002/%s' "$prefix" "$trimmed"
}

# Find git's prompt script: distro packages, Apple Command Line Tools / Xcode,
# and Homebrew git
FindGitPrompt() {
    local f
    for f in /usr/lib/git-core/git-sh-prompt \
             /usr/share/git-core/contrib/completion/git-prompt.sh \
             /usr/share/git/completion/git-prompt.sh \
             /usr/share/git-core/git-prompt.sh \
             /etc/bash_completion.d/git-prompt \
             /Library/Developer/CommandLineTools/usr/share/git-core/git-prompt.sh \
             /Applications/Xcode.app/Contents/Developer/usr/share/git-core/git-prompt.sh \
             "${HOMEBREW_PREFIX:-/opt/homebrew}/etc/bash_completion.d/git-prompt.sh" \
             /usr/local/etc/bash_completion.d/git-prompt.sh; do
        if [ -f "$f" ]; then
            echo "$f"
            return 0
        fi
    done
    return 1
}

# zsh prompt: [venv] user@host:path (branch)%
_dot_zsh_prompt() {
    __git_ps1 "$(checkvenv)%F{green}%B%n@%m%b%f:%F{blue}%B%30<...<%~%<<%b%f" "%f%# "
}

GitPrompt() {
    if [[ $DOT_SHELL != bash && $DOT_SHELL != zsh ]]; then
        printf "${RESET}${YELLOW}!! Unknown shell: skip git-prompt !!$RESET|"
        return
    fi

    local git_prompt
    if ! git_prompt=$(FindGitPrompt); then
        printf "${RESET}${YELLOW}!! git-prompt not found !!$RESET|"
        return
    fi
    source "$git_prompt"
    export GIT_PS1_SHOWCOLORHINTS=1

    if [[ $DOT_SHELL == bash ]]; then
        PROMPT_COMMAND='__git_ps1 "$(checkvenv)${debian_chroot:+($debian_chroot)}\[\033[01;32m\]\u@\h\[\033[00m\]:\[\033[01;34m\]$(shortpwd)\\[\033[00m\]" "\\[\033[00m\]\$ "' # virtual env on pre line if using one
    else
        # Use a precmd hook rather than defining precmd(), which would replace
        # hooks from other tools (VS Code, frameworks)
        autoload -Uz add-zsh-hook
        add-zsh-hook precmd _dot_zsh_prompt
    fi
    printf "${RESET}${GREEN}Git Prompt$RESET|"
}
#} ===

# ============================================================================
# flutter completion {
# ============================================================================
FlutterBashCompletion() {
    # flutter writes the completion script to a cache file that is sourced from
    # there. Never eval flutter's stdout: first-run and upgrade banners go to
    # stdout and would run as shell code. Caching also avoids running flutter
    # (slow) in every new shell. Regenerated when the flutter script changes.
    [[ $DOT_SHELL == bash ]] || return
    local flutter_bin cache
    flutter_bin=$(command -v flutter) || return
    cache="${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles/flutter-completion.bash"
    if [[ ! -s "$cache" || "$flutter_bin" -nt "$cache" ]]; then
        mkdir -p "${cache%/*}" && flutter bash-completion "$cache" >/dev/null 2>&1
    fi
    # Only source an actual completion script
    if [[ -s "$cache" ]] && grep -q 'complete -F' "$cache" 2>/dev/null; then
        . "$cache"
        printf "${RESET}${GREEN}Flutter Completion$RESET|"
    fi
}
#} ===

# ============================================================================
# History Configuration {
# ============================================================================
HistoryConfig() {
    if [[ $DOT_SHELL == bash ]]; then
        export HISTSIZE=200000
        export HISTFILESIZE=1000000

        # Enable history appending instead of overwriting
        shopt -s histappend

        # Append new commands to history file on every prompt (no cross-session sync)
        PROMPT_COMMAND="history -a${PROMPT_COMMAND:+; $PROMPT_COMMAND}"

    elif [[ $DOT_SHELL == zsh ]]; then
        export HISTSIZE=200000
        export SAVEHIST=200000
        export HISTFILE="$HOME/.zsh_history"

        # Zsh history sharing in tmux
        if [ -n "$TMUX" ]; then
            setopt SHARE_HISTORY        # Share history across all sessions
            setopt INC_APPEND_HISTORY   # Append immediately
            setopt HIST_IGNORE_DUPS     # Don't record duplicates
            printf "${RESET}${GREEN}Tmux history sharing enabled$RESET\n"
        fi
    fi
}
# } ===

# ============================================================================
# VSCode Terminal Optimizations {
# ============================================================================
VSCodeOptimizations() {
    if [[ "$TERM_PROGRAM" = "vscode" ]]; then
        export VSCODE_TERMINAL=1

        # Manual Fallback for Shell Integration
        # We check for the VSCODE_INJECTION var or the specific function
        if [[ -z "$VSCODE_INJECTION" ]] && ! declare -f __vsc_prompt_command > /dev/null; then
            # Use 'command -v code' to ensure the binary exists before calling it
            if command -v code >/dev/null 2>&1; then
                # Detect shell name for integration script lookup
                local shell_name
                shell_name=$(basename "$SHELL")
                local SCRIPT_PATH
                SCRIPT_PATH=$(code --locate-shell-integration-path "$shell_name" 2>/dev/null)
                if [[ -f "$SCRIPT_PATH" ]]; then
                    . "$SCRIPT_PATH"
                fi
            fi
        fi

        printf " ${RESET}${GREEN}|VSCode Terminal$RESET"
    fi
}
# } ===

# ============================================================================
# main {
# ============================================================================
main() {
    # Check if DOT_FILES is set and valid
    if [[ -z "$DOT_FILES" ]]; then
        echo "ERROR: DOT_FILES environment variable is not set!" >&2
        echo "Please set DOT_FILES to your dotfiles directory path." >&2
        echo "Example: export DOT_FILES=~/dotfiles" >&2
        return 1
    fi

    if [[ ! -d "$DOT_FILES" ]]; then
        echo "ERROR: DOT_FILES directory does not exist: $DOT_FILES" >&2
        return 1
    fi

    Colors
    DetectShell
    DetectOS

    HAS_RUN=$(RunCheck)
    _DOT_FILES_LOADED=1     # per shell, intentionally not exported
    export DOT_FILES_AUTO=1 # "dotfiles are installed" marker for other tools

    if [[ $# -gt 0 ]]; then
        echo "auto run exec from: $1"
    fi

    if [[ $HAS_RUN -eq 1 ]]; then
        printf "%s[autorun skipped: already loaded]\n" "$RESET"
        return 0
    else
        printf "["

        SSHConfiguration

        # Colors already loaded at top of file
        if [[ -f $DOT_FILES/scripts/colors.sh ]]; then
            printf "${RESET}${GREEN}Colors$RESET|"
        fi
        UserInfo
        ShellAliases
        PersonalAliases
        ScriptsPath

        if [[ -z "$VSCODE_SHELL_INTEGRATION" && "$TERM_PROGRAM" != "vscode" ]]; then
            # SetCursor
            Completion
            FlutterBashCompletion
            GitPrompt
        fi

        HistoryConfig
        VSCodeOptimizations

        echo "]"

        echo "${RESET}DOT_FILES${GREEN} Ready$RESET"
    fi

}
#} ===
main "$@" #remember to pass all command line args
