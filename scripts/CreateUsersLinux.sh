#!/usr/bin/env bash

# =rev=======================================================================
#          File: CreateUsersLinux.sh
#        Author: John Warnes, johnw@gurutechnologies.net
#       Created: 07/27/2022 11:47:06 PM
#      Revision: 003
#      Modified: Wednesday, 4 February 2026
#       Version: 1.0.0
# ===========================================================================

set -o nounset # Treat unset variables as an error

set +x #echo off
set +v #echo off

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/colors.sh"

LIST_FILE="./CreateUsersLinux.list"

usage() {
    cat <<EOF
    Usage: $0 [username]

    username   Create one user. It gets all of your supplementary groups,
               including sudo/adm/wheel.
    (none)     Create every user listed in $LIST_FILE (one name per line,
               # comments allowed) in the CURRENT directory. They get your
               supplementary groups except sudo, adm and wheel.

    Each user gets a random password, printed once, that must be changed at
    first login (users whose name contains "test" keep theirs).
EOF
}

# Your supplementary groups (`id -Gn` lists the primary group first)
SUPPLEMENTARY=$(id -Gn | tr ' ' '\n' | tail -n +2)
GROUP_SUDO=$(printf '%s\n' $SUPPLEMENTARY | paste -sd, -)
GROUP=$(printf '%s\n' $SUPPLEMENTARY | grep -vxE 'sudo|adm|wheel' | paste -sd, -)

new_password() {
    LC_ALL=C tr -cd '[:alnum:]' </dev/urandom | head -c 12
}

# create_user NAME GROUPS
create_user() {
    local name=$1 groups=$2 password
    local group_args=()
    [[ -n $groups ]] && group_args=(-G "$groups")

    if [[ $name == "$USER" ]]; then
        echo "$YELLOW${BOLD}Warning!$RESET$BOLD Attempted to Create $GREEN$name$RESET$BOLD with account $GREEN$USER$YELLOW Skipping$RESET"
        return 1
    fi
    if id "$name" &>/dev/null; then
        echo "$YELLOW${BOLD}Warning!$RESET$BOLD User $GREEN$name$RESET$BOLD already exists$YELLOW Skipping$RESET"
        return 1
    fi

    printf "$BLUE${BOLD}Adding user$GREEN %s$RESET\n" "$name"
    echo "${BOLD}sudo useradd -m -s $SHELL ${group_args[*]-} $name$RESET"
    sudo useradd -m -s "$SHELL" ${group_args[@]+"${group_args[@]}"} "$name" || return 1

    password=$(new_password)
    echo "${BOLD}echo '$name:<password>' | sudo chpasswd$RESET"
    printf '%s:%s\n' "$name" "$password" | sudo chpasswd || return 1
    if [[ $name == *test* ]]; then
        echo "${BOLD}sudo passwd -u $name$RESET"
        sudo passwd -u "$name" >/dev/null
    else
        echo "${BOLD}sudo passwd -e $name$RESET  (must change the password at first login)"
        sudo passwd -e "$name" >/dev/null
    fi
    echo "############################"
    echo " Username: $name"
    echo " Password: $password"
    echo "############################"
}

if [[ $# == 1 && ( $1 == -h || $1 == --help ) ]]; then
    usage
    exit 0
elif [[ $# == 1 ]]; then
    if [[ $1 == "$USER" ]]; then
        echo "$RED${BOLD}Error!$RESET$BOLD Attempted to Create $GREEN$1$RESET$BOLD with account $GREEN$USER$RESET"
        echo "${BOLD}Try running$BLUE whoami$RESET"
        exit 1
    fi
    create_user "$1" "$GROUP_SUDO" || exit 1
elif [[ $# == 0 && -s $LIST_FILE ]]; then
    echo "$BOLD${BLUE}ListFile:$GREEN $LIST_FILE$RESET"
    failed=0
    while IFS= read -r NAME || [[ -n $NAME ]]; do
        NAME=${NAME%%#*}                   # strip comments
        NAME=$(echo "$NAME" | tr -d '[:space:]')
        [[ -z $NAME ]] && continue
        create_user "$NAME" "$GROUP" || failed=$((failed + 1))
    done <"$LIST_FILE"
    ((failed)) && echo "$YELLOW$BOLD$failed user(s) not created$RESET"
else
    usage
    exit 1
fi

echo "${BOLD}${BLUE}-done$RESET"
