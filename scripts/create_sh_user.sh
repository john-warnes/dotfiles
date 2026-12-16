#!/usr/bin/env bash

# Create a Linux user for SSH key login: random or typed password, the given
# public key in ~/.ssh/authorized_keys, sudo rights (group sudo, or wheel on
# Fedora/Arch). Uses Debian's adduser, or useradd elsewhere.

# Script asks for SUDO power
[ "$UID" -eq 0 ] || exec sudo bash "$0" "$@"

function help {
    cat <<EOF
    Usage: $0 [-p] [-f] [--no-sudo] <username> <'full name'> <'SSH public key'>

    -h | --help                  Display this text.
    -p | --password              Asks for user password interactively
                                 else a random one is saved in the new user's ~/password.txt
    -f | --force                 The user already exists: add the key (if missing) and
                                 group, keep the existing password
         --no-sudo               Do not add the user to the sudo group
EOF
}

# If 1 then ask for the password on command line
ask_password=0
force=0
add_sudo=1
password=""

POSITIONAL_ARGS=()

while (("$#")); do
    case "$1" in
    -\? | -h | --help)
        shift 1
        help
        exit 0
        ;;
    -p | --password)
        shift
        ask_password=1
        ;;
    -f | --force)
        shift
        force=1
        ;;
    --no-sudo)
        shift
        add_sudo=0
        ;;
    --) # end argument parsing
        shift
        break
        ;;
    -* | --*) # unsupported flags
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
set -- "${POSITIONAL_ARGS[@]}"
# echo "Positional Args: ${POSITIONAL_ARGS[@]}"

# Check if we have at least three
if [[ ${#POSITIONAL_ARGS[@]} -lt 3 ]]; then
    echo "Error: Invalid arguments" >&2
    help
    exit 1
fi

username=${POSITIONAL_ARGS[0]}
fullname=${POSITIONAL_ARGS[1]//,/}  # strip commas to avoid corrupting GECOS fields
pub_key=${POSITIONAL_ARGS[2]}

# Validate username format (alphanumeric, dash, underscore only)
if [[ ! "$username" =~ ^[a-z_][a-z0-9_-]*$ ]]; then
    echo "Error: Invalid username format. Use lowercase letters, numbers, dash, and underscore only."
    exit 1
fi

# Validate SSH public key format (basic check)
if [[ ! "$pub_key" =~ ^(ssh-rsa|ssh-ed25519|ecdsa-sha2-nistp256|ecdsa-sha2-nistp384|ecdsa-sha2-nistp521|sk-ssh-ed25519@openssh.com|sk-ecdsa-sha2-nistp256@openssh.com)[[:space:]] ]]; then
    echo "Error: Invalid SSH public key format. Must start with ssh-rsa, ssh-ed25519, ecdsa-sha2-* or sk-*"
    exit 1
fi

user_exists=0
id "$username" &>/dev/null && user_exists=1

# Admin group: sudo (Debian/Ubuntu) or wheel (Fedora, Arch, ...)
sudo_group=sudo
getent group sudo >/dev/null || sudo_group=wheel

if [[ $force == 0 ]] && { [[ $user_exists == 1 ]] || [[ -d "/home/$username" ]]; }; then
    echo "Error: User or home directory already exists. (-f to add the key to it)"
    exit 1
fi

if [[ $user_exists == 1 ]]; then
    # -f on an existing user: never touch the password or the existing keys
    home=$(getent passwd "$username" | cut -d: -f6)
    echo "Existing user: $username ($home)"
    sudo mkdir -p "$home/.ssh"
    if ! sudo grep -qxF "$pub_key" "$home/.ssh/authorized_keys" 2>/dev/null; then
        printf '%s\n' "$pub_key" | sudo tee -a "$home/.ssh/authorized_keys" >/dev/null
        echo "Key added to $home/.ssh/authorized_keys"
    else
        echo "Key already in $home/.ssh/authorized_keys"
    fi
    sudo chmod 700 "$home/.ssh"
    sudo chmod 600 "$home/.ssh/authorized_keys"
    sudo chown -R "$username":"$username" "$home/.ssh"
    if [[ $add_sudo == 1 ]]; then
        echo "Sudo-ing user: \`$username\` (group $sudo_group)"
        sudo usermod -a -G "$sudo_group" "$username"
    fi
    echo "Done."
    exit 0
fi

echo "New Username: $username"

if [[ $ask_password == 1 ]]; then
    # Ask for password for new user
    read -s -p "New Password: " password
    echo ""
fi

# If password is empty set it to random
if [ -z "$password" ]; then
    password=$(tr -dc 'A-Za-z0-9' < /dev/urandom | head -c 13)
    echo "Random password generated: \`$password\`"
fi

# Interactively asks for password
# sudo adduser --gecos "$fullname,,,," $username

# Create the new user, then set the password
if adduser --help 2>&1 | grep -q -- '--disabled-password'; then
    # Debian's adduser (newer versions renamed --gecos to --comment)
    if adduser --help 2>&1 | grep -q -- '--comment'; then
        create=(adduser --disabled-password --comment "$fullname,,,," "$username")
    else
        create=(adduser --disabled-password --gecos "$fullname,,,," "$username")
    fi
else
    # Fedora, Arch, ...: adduser is useradd or missing
    create=(useradd -m -s /bin/bash -c "$fullname" "$username")
fi
if ! sudo "${create[@]}"; then
    echo "Error: ${create[0]} failed" >&2
    exit 1
fi
# Use here-string to safely pass password with special characters
printf '%s:%s\n' "$username" "$password" | sudo chpasswd

# Save the users password into password.txt
echo "WARNING: Storing password in plain text file (security risk)"
# Use tee with sudo to safely write password (avoids shell expansion issues)
printf '%s' "$password" | sudo tee "/home/$username/password.txt" > /dev/null
sudo chown "$username":"$username" "/home/$username/password.txt"
sudo chmod 600 "/home/$username/password.txt"
echo "Password saved to \`/home/$username/password.txt\`"

# Make the ssh folder
sudo mkdir -p "/home/$username/.ssh"

# Copy ssh key into authorized keys (safe variable expansion)
printf '%s\n' "$pub_key" | sudo tee "/home/$username/.ssh/authorized_keys" > /dev/null

# Set correct ownership and permissions for .ssh
sudo chmod 700 "/home/$username/.ssh"
sudo chmod 600 "/home/$username/.ssh/authorized_keys"
sudo chown -R "$username":"$username" "/home/$username/.ssh"

if [[ $add_sudo == 1 ]]; then
    echo "Sudo-ing user: \`$username\` (group $sudo_group)"
    sudo usermod -a -G "$sudo_group" "$username"
fi
echo "Done."
