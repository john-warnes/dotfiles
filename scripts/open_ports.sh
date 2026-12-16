#!/usr/bin/env bash
# open_ports.sh - List listening TCP/UDP ports and the programs behind them
#
# Ports reachable from the network are shown in full; ports only reachable from
# this machine (bound to 127.x, ::1 or the loopback interface) are listed in
# one compact block at the end.

set -eu

usage() {
    cat <<HELP
Usage: $(basename "$0") [--all | --local | --net]

List listening TCP/UDP ports with the program and PID behind each.

  (default)  full details of network-accessible ports, plus a compact list of
             ports only reachable from this machine (localhost)
  --all      full details of every port, network-accessible and local-only
  --local    full details of local-only ports
  --net      full details of network-accessible ports only
  -h, --help this help

Uses ss (Linux) or lsof (macOS). Run with sudo to see every program and PID.
HELP
}

MODE=default
for arg in "$@"; do
    case $arg in
    --all) MODE=all ;;
    --local) MODE=local ;;
    --net) MODE=net ;;
    -h | --help) usage; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; usage >&2; exit 1 ;;
    esac
done

# SS / LSOF: the commands to use (set SS=none to use lsof on Linux)
SS=${SS:-ss}
LSOF=${LSOF:-lsof}

# Print "proto<TAB>address<TAB>port<TAB>pid<TAB>program" for each listening socket
list_sockets() {
    if command -v "$SS" >/dev/null 2>&1; then
        "$SS" -tulnp 2>/dev/null | awk '
        NR > 1 {
            local = $5
            n = match(local, /:[^:]*$/)
            if (!n) next
            addr = substr(local, 1, RSTART - 1); port = substr(local, RSTART + 1)
            pid = "-"; prog = "-"
            # users:(("sshd",pid=1234,fd=3),...): the first program
            if (match($0, /users:\(\("[^"]*",pid=[0-9]+/)) {
                s = substr($0, RSTART + 9, RLENGTH - 9)
                q = index(s, "\"")
                prog = substr(s, 1, q - 1)
                pid = substr(s, index(s, "pid=") + 4)
            }
            printf "%s\t%s\t%s\t%s\t%s\n", $1, addr, port, pid, prog
        }'
    elif command -v "$LSOF" >/dev/null 2>&1; then
        # -F: one field per line, p=pid c=command P=protocol n=address. Two runs:
        # with -sTCP:LISTEN in the same run, lsof leaves out every UDP socket
        { "$LSOF" -nP +c 0 -iTCP -sTCP:LISTEN -F pcPn 2>/dev/null
          "$LSOF" -nP +c 0 -iUDP -F pcPn 2>/dev/null; } | awk '
        /^p/ { pid = substr($0, 2); next }
        /^c/ { prog = substr($0, 2); next }
        /^P/ { proto = tolower(substr($0, 2)); next }
        /^n/ {
            name = substr($0, 2)
            if (index(name, "->")) next            # connected UDP socket: not listening
            if (!match(name, /:[^:]*$/)) next
            addr = substr(name, 1, RSTART - 1); port = substr(name, RSTART + 1)
            if (port == "*") next
            printf "%s\t%s\t%s\t%s\t%s\n", proto, addr, port, pid, prog
        }'
    else
        echo "Error: neither 'ss' (iproute2) nor 'lsof' is installed." >&2
        return 1
    fi
}

# Add the scope (net/local) and merge the addresses of one program's port:
# "scope<TAB>proto<TAB>port<TAB>pid<TAB>program<TAB>addr1, addr2", sorted by port
classify() {
    awk -F '\t' '
    {
        proto = $1; addr = $2; port = $3; pid = $4; prog = $5
        gsub(/[][]/, "", addr)
        iface = ""
        if (i = index(addr, "%")) { iface = substr(addr, i + 1); addr = substr(addr, 1, i - 1) }
        local = (addr ~ /^127\./ || addr == "::1" || addr ~ /^::ffff:127\./ || addr == "localhost" \
                 || iface == "lo" || iface == "lo0")
        if (addr == "0.0.0.0") addr = "all IPv4"
        else if (addr == "::") addr = "all IPv6"
        else if (addr == "*") addr = "all"
        key = (local ? "local" : "net") "\t" proto "\t" port "\t" pid "\t" prog
        if (!(key in addrs)) { order[++n] = key; addrs[key] = addr }
        else if (index(", " addrs[key] ", ", ", " addr ", ") == 0) addrs[key] = addrs[key] ", " addr
    }
    END { for (i = 1; i <= n; i++) print order[i] "\t" addrs[order[i]] }' |
        sort -t "$(printf '\t')" -k3,3n -k2,2 -k5,5
}

# table SCOPE TITLE: full details of the sockets with that scope
table() {
    local scope=$1 title=$2 rows
    rows=$(printf '%s\n' "$SOCKETS" | awk -F '\t' -v s="$scope" '$1 == s')
    echo "---- $title ($(printf '%s' "$rows" | grep -c .)) ----"
    if [[ -z $rows ]]; then
        echo "  (none)"
    else
        printf '%-5s %-6s %-22s %-8s %s\n' PROTO PORT PROGRAM PID ADDRESS
        # Long address lists wrap under the ADDRESS column
        printf '%s\n' "$rows" | awk -F '\t' -v w="$WIDTH" '
        {
            line = sprintf("%-5s %-6s %-22s %-8s ", toupper($2), $3, $5, $4)
            pad = sprintf("%" length(line) "s", ""); first = 1
            n = split($6, a, ", ")
            for (i = 1; i <= n; i++) {
                item = a[i] (i < n ? "," : "")
                if (!first && length(line) + 1 + length(item) > w) { print line; line = pad item }
                else line = line (first ? "" : " ") item
                first = 0
            }
            print line
        }'
    fi
    echo
}

# compact_local: "port/proto program" for each local-only port, wrapped to the terminal
compact_local() {
    local rows
    rows=$(printf '%s\n' "$SOCKETS" | awk -F '\t' '$1 == "local" { print $3 "/" $2 " " $5 }' | awk '!seen[$0]++')
    echo "---- Local only: reachable from this machine only ($(printf '%s' "$rows" | grep -c .)) ----"
    if [[ -z $rows ]]; then
        echo "  (none)"
    else
        printf '%s\n' "$rows" | awk -v w="$WIDTH" '
        { item = $0; if (line == "") line = "  " item
          else if (length(line) + 3 + length(item) <= w) line = line "   " item
          else { print line; line = "  " item } }
        END { if (line != "") print line }'
    fi
    echo
}

# Terminal width: tput when writing to a terminal, else $COLUMNS, else 80
WIDTH=""
[[ -t 1 ]] && WIDTH=$(tput cols 2>/dev/null || true)
[[ $WIDTH =~ ^[0-9]+$ ]] || WIDTH=${COLUMNS:-80}
[[ $WIDTH =~ ^[0-9]+$ ]] || WIDTH=80

SOCKETS=$(list_sockets | classify)

if [[ $EUID -ne 0 ]]; then
    echo "Note: not running as root: other users' programs show as '-'. Use sudo for all." >&2
    echo >&2
fi

case $MODE in
default)
    table net "Network accessible"
    compact_local
    echo "Options: --all  full details of every port   --local  local-only ports   --net  network-accessible ports"
    ;;
all)
    table net "Network accessible"
    table local "Local only"
    ;;
local) table local "Local only" ;;
net) table net "Network accessible" ;;
esac
