#!/usr/bin/env bash
# Small helpers around adb (Android Debug Bridge).

# adb: $ADB, then PATH, then the usual Android SDK locations (Linux, macOS)
find_adb() {
    local candidate
    for candidate in "${ADB:-}" "$(command -v adb 2>/dev/null)" \
        "${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}/platform-tools/adb" \
        "$HOME/Android/Sdk/platform-tools/adb" "$HOME/Library/Android/sdk/platform-tools/adb"; do
        if [[ -n $candidate && -x $candidate ]]; then
            echo "$candidate"
            return 0
        fi
    done
    echo "Error: adb not found (install the Android SDK platform-tools or set ADB)" >&2
    return 1
}

function help {
    cat <<HELP
    Usage: $0 [options]

    -h|--help                    Display this text.
    -c|--connect <ip address>    Switch the USB-connected device to Wi-Fi (port 5555) and connect
    -d|--disconnect              Disconnect from all Android devices
    -l|--logcat [logcat params]  Output the logcat for connect Android device
    -s|--shell [command]         Connect to ADB shell on device

HELP
    exit
}

[[ $# -eq 0 ]] && help

case "$1" in
-c | --connect)
    IP=${2-}
    if [[ ! $IP =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
        echo "Error: expected an IPv4 address, got: '$IP'" >&2
        exit 1
    fi
    echo "Ip detected as $IP"
    ADB=$(find_adb) || exit 1
    "$ADB" tcpip 5555 && "$ADB" connect "$IP:5555"
    ;;
-d | --disconnect)
    ADB=$(find_adb) || exit 1
    "$ADB" disconnect
    ;;
-l | --logcat)
    shift
    ADB=$(find_adb) || exit 1
    "$ADB" logcat "$@"
    ;;
-s | --shell)
    shift
    ADB=$(find_adb) || exit 1
    "$ADB" shell "$@"
    ;;
-h | --help)
    help
    ;;
*)
    echo "Error: Unsupported option $1" >&2
    help
    ;;
esac
