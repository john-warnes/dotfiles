#!/usr/bin/env bash
# Export the variables of one or more .env files into the CURRENT shell.
#
# Must be sourced (a script cannot change its parent shell's environment):
#     source ExportEnv.sh .env [more.env ...]     (bash or zsh)
#
# Each line: KEY=value, optionally prefixed with `export`. Blank lines and
# lines starting with # are skipped. Values may be quoted with '...' or "..."
# (the quotes are removed, nothing inside is expanded); a ` # comment` after an
# unquoted value is removed. Windows line endings and a missing final newline
# are handled.

_export_env_help() {
    cat <<'HELP'
    Usage: source ExportEnv.sh [env file]...

    -h|--help                    Display this text.
HELP
}

_export_env_run() {
    # (not `status`: read-only in zsh)
    local file line key value count rc=0
    if [ $# -lt 1 ]; then
        _export_env_help
        return 1
    fi
    for file in "$@"; do
        case "$file" in
        -h | --help) _export_env_help; return 0 ;;
        -*) echo "Error: Unsupported flag $file" >&2; _export_env_help; return 1 ;;
        esac
        if [ ! -r "$file" ]; then
            echo "Error: cannot read $file" >&2
            rc=1
            continue
        fi
        count=0
        while IFS= read -r line || [ -n "$line" ]; do
            line=${line%$'\r'}
            # trim leading whitespace and an `export ` prefix
            line=${line#"${line%%[![:space:]]*}"}
            case "$line" in '' | '#'*) continue ;; esac
            line=${line#export }
            key=${line%%=*}
            case "$key" in
            "$line" | '' | [0-9]* | *[!A-Za-z0-9_]*)
                echo "Warning: skipping invalid line in $file: $line" >&2
                continue
                ;;
            esac
            value=${line#*=}
            case "$value" in
            \"*\") value=${value#\"}; value=${value%\"} ;;
            \'*\') value=${value#\'}; value=${value%\'} ;;
            *) value=${value%%[[:space:]]#*} ;;
            esac
            export "$key=$value"
            count=$((count + 1))
        done <"$file"
        echo "Exported $count variable(s) from \`$file\`"
    done
    return $rc
}

# Runs the export, then removes these helpers from the caller's shell
_export_env() {
    _export_env_run "$@"
    local rc=$?
    unset -f _export_env_run _export_env_help _export_env
    return $rc
}

# Executed instead of sourced: the exports would be lost when this script exits
if ! (return 0 2>/dev/null); then
    echo "Error: source this script so it can change your shell:" >&2
    echo "    source $0 $*" >&2
    exit 1
fi

_export_env "$@"
