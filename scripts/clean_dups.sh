#!/usr/bin/env bash

# =rev=======================================================================
#          File: clean_dups.sh
#        Author: John Warnes, johnw@savagebee.org
#       Created: 04/25/2024 05:11:20 PM
#      Revision: 003
#      Modified: Wednesday, 4 February 2026
#       Version: 0.0.1
# ===========================================================================


# Use the current working directory by default
DIRECTORY=$(pwd)
ALGORITHM=sha256
DRY_RUN=false
POSITIONAL_ARGS=()

function help {
    cat <<EOF
    Usage: $0 [options] [directory]

        Checks the given directory (or the current one) for files with the same
        content and deletes the newer copies, keeping the oldest one.

        Only regular, non-empty, non-hidden files directly in the directory are
        compared: symlinks, empty files and sub directories are left alone.
        Uses sha256 by default.

    -n | --dry-run                 Only show what would be deleted
         --sha1                    Use sha1 for hash
         --sha256                  Use sha256 for hash
         --sha512                  Use sha512 for hash
         --md5                     Use md5 for hash
    -h | --help                    Display this text.

EOF
    exit
}

while (("$#")); do
    case "$1" in
    -'?' | -h | --help)
        shift
        help
        ;;
    -n | --dry-run)
        DRY_RUN=true
        shift
        ;;
    --sha1 | --sha256 | --sha512 | --md5)
        ALGORITHM=${1#--}
        shift
        ;;
    --) # end argument parsing
        shift
        break
        ;;
    -* | --*=) # unsupported flags
        echo "Error: Unsupported flag $1" >&2
        help
        exit 1
        ;;
    *) # preserve positional arguments
        POSITIONAL_ARGS+=("$1")
        shift
        ;;
    esac
done

# set positional arguments in their proper place
set -- ${POSITIONAL_ARGS[@]+"${POSITIONAL_ARGS[@]}"} "$@"

# Check if a directory path is provided as a command-line argument
if [[ -n "${1-}" ]]; then
    DIRECTORY="$1"
fi

# Move to the directory containing the files
cd "$DIRECTORY" || {
    echo "Directory not found"
    exit 1
}

# Hash command: GNU coreutils (Linux) or shasum/md5 (macOS)
if command -v "${ALGORITHM}sum" &>/dev/null; then
    HASH=("${ALGORITHM}sum")
elif [[ $ALGORITHM == md5 ]] && command -v md5 &>/dev/null; then
    HASH=(md5 -r)
elif command -v shasum &>/dev/null && [[ $ALGORITHM == sha* ]]; then
    HASH=(shasum -a "${ALGORITHM#sha}")
else
    echo "Error: no command found for $ALGORITHM" >&2
    exit 1
fi

echo "Cleaning $DIRECTORY$($DRY_RUN && echo " (dry run: nothing is deleted)")"

remove() {
    if $DRY_RUN; then
        echo "    would delete: $1"
    else
        rm -- "$1"
    fi
}

# "hash<TAB>file" for every candidate, sorted so duplicates are adjacent
# (no associative arrays: they need bash 4, macOS has bash 3.2)
shopt -s nullglob
prev_hash=""
keep=""
while IFS=$'\t' read -r hash file; do
    if [[ $hash != "$prev_hash" ]]; then
        prev_hash=$hash
        keep=$file
        continue
    fi
    echo "Duplicate detected"
    if [[ "$file" -ot "$keep" ]]; then
        echo "    $keep  (Deleted - newer)"
        echo "    $file  (Kept - older)"
        remove "$keep"
        keep=$file
    else
        echo "    $file  (Deleted - newer)"
        echo "    $keep  (Kept - older)"
        remove "$file"
    fi
done < <(
    for file in *; do
        # Regular non-empty files only: deleting the target of a symlink as a
        # "duplicate" of the link would lose the data and leave the link dangling
        [[ -f "$file" && ! -L "$file" && -s "$file" ]] || continue
        [[ $file == *$'\n'* || $file == *$'\t'* ]] && continue
        printf '%s\t%s\n' "$("${HASH[@]}" "./$file" | awk '{print $1}')" "$file"
    done | sort
)
