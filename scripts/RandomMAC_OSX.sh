#!/usr/bin/env bash
# Give a macOS network interface a random MAC address (until reboot).
#   RandomMAC_OSX.sh [interface]      default: en0 (usually Wi-Fi)
#
# The address is a valid unicast, locally administered one (first byte xxxxxx10).
# On recent macOS, Wi-Fi must be on but not connected to a network, or the
# change is ignored or reverted.
set -euo pipefail

[[ ${1-} == -h || ${1-} == --help ]] && { sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }
[[ $OSTYPE == darwin* ]] || { echo "Error: macOS only" >&2; exit 1; }

interface=${1:-en0}
bytes=$(openssl rand -hex 6)
# Clear the multicast bit and set the locally administered bit of the first byte
first=$(printf '%02x' $(( (0x${bytes:0:2} & 0xfc) | 0x02 )))
mac=$(echo "$first${bytes:2}" | sed 's/\(..\)/\1:/g; s/:$//')

echo "Old: $(ifconfig "$interface" | awk '/ether/ {print $2}')"
sudo ifconfig "$interface" ether "$mac"
echo "New: $(ifconfig "$interface" | awk '/ether/ {print $2}')  (requested $mac)"
