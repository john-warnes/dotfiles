#!/usr/bin/env bash
# Take screenshots of an Android device with adb (PNG files in the current directory).
PREFIX=screenshot_
CONTINUOUS=false
DEVICE=""
SLEEPMS=0.1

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

    -s | --select-device <serial>  Select device by serial (see: adb devices)
    -c | --continuous              Take a screenshot every ${SLEEPMS}s until Ctrl+C
    -h | --help                    Display this text.
HELP
    exit
}

while (("$#")); do
    case "$1" in
    -'?' | -h | --help)
        help
        ;;
    -c | --continuous)
        CONTINUOUS=true
        shift 1
        echo "Taking a screenshot every ${SLEEPMS}s"
        ;;
    -s | --select-device)
        if [[ -z ${2-} ]]; then
            echo "Error: $1 needs a device serial" >&2
            exit 1
        fi
        DEVICE=$2
        shift 2
        echo "Selecting device $DEVICE"
        ;;
    *) # unsupported flags
        echo "Error: Unsupported argument $1" >&2
        help
        ;;
    esac
done

ADB=$(find_adb) || exit 1
ADB_ARGS=()
[[ -n $DEVICE ]] && ADB_ARGS=(-s "$DEVICE")

# Sub-second timestamps where date supports %N (GNU); BSD/macOS date does not
if [[ $(date +%N) == *N* ]]; then
    stamp() { date +"%Y-%m-%dT%H-%M-%S"; }
else
    stamp() { date +"%Y-%m-%dT%H-%M-%S.%N"; }
fi

trap 'echo; echo "** Exiting **"; exit 0' INT

echo "Saving to '$PWD/'"

count=0
while true; do
    count=$((count + 1))
    FILE=$PREFIX$(stamp)_$(printf '%04d' "$count").png
    if "$ADB" ${ADB_ARGS[@]+"${ADB_ARGS[@]}"} exec-out screencap -p >"$FILE" && [[ -s $FILE ]]; then
        echo "$FILE"
    else
        rm -f "$FILE"   # no empty or partial files when adb fails
        echo "Error: screenshot failed (is a device connected? see: $ADB devices)" >&2
        exit 1
    fi

    if [[ $CONTINUOUS != true ]]; then
        break
    fi

    sleep $SLEEPMS
done
