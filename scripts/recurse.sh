#!/usr/bin/env bash

if [[ -z "${1-}" ]] || [[ "$1" == "-h" ]] || [[ "$1" == "--help" ]]; then
  echo "USAGE: recurse.sh <command>"
  echo "  Will run <command> in the current working directory and also in all sub directories"
  echo "  (hidden directories are skipped)"
  echo ""
  echo "  Wildcard support: quote glob patterns so the shell does not expand them early."
  echo "    Example: recurse.sh ls '*.txt'"
  echo "    Example: recurse.sh grep -l 'pattern' '*.log'"
  exit 0
fi

set -o nounset         # Treat unset variables as an error

# Arguments with glob characters (quoted by the user) are expanded in each
# directory; every other argument is passed through exactly, spaces included
has_glob=false
command_line=""
for arg in "$@"; do
  if [[ "$arg" == *[\*\?\[]* ]]; then
    has_glob=true
    command_line+=" $arg"
  else
    command_line+=" $(printf '%q' "$arg")"
  fi
done

status=0
# NUL-separated so directory names with spaces or newlines work; "." first
while IFS= read -r -d '' dir; do
  echo ""
  echo "$dir"
  if $has_glob; then
    # nullglob: a pattern with no match in this directory expands to nothing
    ( cd "$dir" && bash -O nullglob -c "$command_line" )
  else
    ( cd "$dir" && "$@" )
  fi || { echo "ERROR: Command failed in: $dir" >&2; status=1; }
done < <(find . -type d -not -path '*/.*' -print0 | sort -z)

exit $status
