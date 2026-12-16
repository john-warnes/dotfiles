#!/usr/bin/env python3

# =rev=======================================================================
#  File:      DotSetup.py
#  Brief:     Install Dot files
#  Version:   4.5.0
#
#  Author:    John Warnes
#  Created:   2018 January 04, Thursday
#
#  Modified:  Friday, 6 February 2026
#  Revision:  769
#
#  License:   Copyright (c) 2026, John Warnes
# ===========================================================================

# Requires Python 3.8+ and the packages in requirements.txt.
# Run via install.sh, which creates a private venv for them.

from __future__ import annotations

import argparse
import configparser
import datetime
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    from packaging.version import InvalidVersion
    from packaging.version import parse as parse_version
except ImportError:
    sys.exit(
        "Error: the 'packaging' module is missing.\n"
        "Run ./install.sh (it creates a venv with the requirements), or:\n"
        "  python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
    )


@dataclass
class UserData:
    name: str
    user: str
    company: str
    email: str
    editor: str


# user.env keys for each UserData field. user.env lives in the dotfiles root and is
# plain shell syntax, so bash/zsh can `source` it, Python can parse it with
# read_user_env(), and vim/vimrc reads it into g:dot_user.
USER_ENV_KEYS: Dict[str, str] = {
    "name": "DOT_USER_NAME",
    "user": "DOT_USER_USER",
    "company": "DOT_USER_COMPANY",
    "email": "DOT_USER_EMAIL",
    "editor": "DOT_USER_EDITOR",
}


@dataclass
class SystemData:
    home: Path
    nvim_config: Path
    script_dir: Path
    script_file: str
    os_kind: str
    os_release: str
    arch: str
    os_name: str
    os_version: str
    os_codename: Optional[str]
    shell: Optional[str]
    version: Dict[str, Optional[str]] = field(
        default_factory=lambda: {
            "python": None, "git": None, "shell": None, "vim": None,
            "nvim": None, "tmux": None, "ssh": None, "gpg": None,
        }
    )


SYSTEM: SystemData = SystemData(
    home=Path.home(),
    nvim_config=Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))),
    script_dir=Path(os.path.realpath(sys.argv[0])).parent,
    script_file=Path(__file__).name,
    os_kind=platform.system(),
    os_release=platform.release(),
    arch=platform.machine(),
    os_name="",
    os_version="",
    os_codename=None,
    shell=None,
)


SETTINGS: Dict[str, Any] = {
    # DotSetup Script Version
    "version": "4.5.0",
    # Directories
    # Note: the dotfiles directory is wherever this script lives (SYSTEM.script_dir);
    # that path is what gets exported as DOT_FILES.
    # Note: backup_path will be set dynamically in collect_system_data() to use script_dir
    "backup_path": None,
    # Tool versions checked by --status.
    #   minimum:     oldest version these dotfiles work with (tested where noted);
    #                below it --status shows a red ✗
    #   recommended: suggested version; between minimum and recommended --status
    #                shows a yellow ! (works, upgrade suggested), at or above it ✓
    #   required:    missing tool is an error (others are optional)
    # Keep README "Prerequisites" and the Python check in DotSetup in sync.
    "versions": {
        # DotSetup.py itself; 3.11 is the oldest Python still receiving security fixes
        "python": {"minimum": "3.8", "recommended": "3.11", "required": True},
        # minpac clones, `git config --file`, git prompt; tested 2.17
        "git": {"minimum": "2.17", "recommended": "2.17", "required": True},
        # Plugins need +job +packages (8.0); tested 8.0.1453, 8.1, 8.2, 9.1
        "vim": {"minimum": "8.0", "recommended": "9.0"},
        # Tested 0.2.2, 0.4.3, 0.6.1, 0.11; 0.9 is the oldest in current LTS distros
        "nvim": {"minimum": "0.2.2", "recommended": "0.9.0"},
        # Tested 2.6, 3.0a, 3.2a, 3.6; 3.2+ uses the RGB terminal feature for true color
        "tmux": {"minimum": "2.6", "recommended": "3.2"},
        # Shell setup works in macOS bash 3.2 (tested 3.2, 4.4, 5.0, 5.1, 5.3)
        "bash": {"minimum": "3.2", "recommended": "5.0"},
        # Tested 5.4.2, 5.8, 5.9; 5.8 is the macOS default
        "zsh": {"minimum": "5.4", "recommended": "5.8"},
        # ControlPersist (multiplexing) needs 5.6; 9.6 fixes the Terrapin attack
        "ssh": {"minimum": "5.6", "recommended": "9.6"},
        # lock.sh/unlock.sh symmetric encryption; tested 2.2.4+; 2.2 is end-of-life
        "gpg": {"minimum": "2.2", "recommended": "2.4"},
    },
}


class Colors:
    # Regular colors
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Bright colors
    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    # Styles
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"
    BLINK = "\033[5m"
    REVERSE = "\033[7m"
    HIDDEN = "\033[8m"
    STRIKETHROUGH = "\033[9m"

    # Reset
    RESET = "\033[0m"


def strip_color_codes(text: str) -> str:
    """
    Remove all ANSI escape codes (color/style codes) from a string.
    """
    ansi_escape = re.compile(r"\033\[[0-9;]*m")
    return ansi_escape.sub("", text)


def box_draw(
    text: Union[str, List[str]],
    title: str = "",
    width: int = 0,
    align: str = "<",
    l_pad: int = 1,
    r_pad: int = 1,
    pad: str = " ",
) -> None:
    """
    Draw a fancy box around text with optional title and section dividers.

    Args:
        text: Content to display. Can be:
              - A string with newlines: "Line1\\nLine2"
              - A list of strings: ["Line1", "Line2"]
              Prefix a line with '\\x01 ' to create a section divider.
        title: Optional title displayed in the top border
        width: Minimum width (auto-calculated if 0)
        align: Text alignment: '<' (left), '^' (center), '>' (right)
        l_pad: Left padding inside box (spaces)
        r_pad: Right padding inside box (spaces)
        pad: Padding character (default space)

    Example:
        box_draw("Hello\\nWorld", title="Greeting", align="^")
        box_draw(["Hello", "World"], title="Greeting", align="^")
        box_draw("Data\\n\\x01 Section\\nMore data")  # Creates divider
    """
    # Normalize input to list of strings
    if isinstance(text, str):
        texts = text.split("\n") if "\n" in text else [text]
    else:
        texts = list(text)

    if title:
        title = f"{pad}{title}{pad}"

    # Calculate the maximum width needed
    width = max(len(strip_color_codes(t)) for t in texts) if texts else width
    width = max(width, len(title))

    # Top border with optional title
    print(f"╔═{title}{'═' * (width - len(title))}═╗")

    # Content lines with optional section dividers
    for t in texts:
        if t and t[0] == "\x01":  # Section divider
            section_text = t[2:]
            if len(section_text) > 0:
                print(f"╠═{pad}{section_text}{pad}{'═' * (width - len(section_text) - 1)}╣")
            else:
                print(f"╠═{'═' * width}═╣")
        else:
            color_len = len(t)
            strip_len = len(strip_color_codes(t))
            color_extra = color_len - strip_len
            print(f"║{pad * l_pad}{t:{align}{width + color_extra}}{pad * r_pad}║")

    # Bottom border
    print(f"╚═{'═' * width}═╝")


def get_script_path() -> Path:
    return Path(os.path.realpath(sys.argv[0])).parent


def safe_symlink(src: Union[str, Path], dest: Union[str, Path]) -> None:
    """
    Safely create a symlink, removing any existing file/directory/link at destination.

    Args:
        src: Source path for the symlink
        dest: Destination path where symlink will be created
    """
    dest_path = Path(dest).expanduser()
    src_path = Path(src).expanduser()

    # Remove existing destination
    if dest_path.is_symlink():
        dest_path.unlink()
    elif dest_path.is_file():
        dest_path.unlink()
    elif dest_path.is_dir():
        shutil.rmtree(dest_path)

    # Create symlink
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.symlink_to(src_path)


def backup_file(file_path: Union[str, Path], backup_dir: Path, name: Optional[str] = None) -> bool:
    """
    Backup a file or directory to the backup session directory before modifying it.
    Returns True if backup was created, False otherwise.

    Args:
        name: file name inside backup_dir (default: the source's own name)
    """
    source = Path(file_path).expanduser()
    if not source.exists() and not source.is_symlink():
        return False

    backup_path = backup_dir / (name or source.name)

    try:
        if source.is_symlink():
            # Record the link itself. Following it would copy the link target
            # (e.g. ~/.vim -> dotfiles/vim with all plugins) into every backup.
            backup_path.symlink_to(os.readlink(source))
            print(f" Backed up symlink: {source} -> {backup_path}")
        elif source.is_dir():
            shutil.copytree(source, backup_path, symlinks=True)
            print(f" Backed up directory: {source} -> {backup_path}")
        else:
            shutil.copy2(source, backup_path)
            print(f" Backed up file: {source} -> {backup_path}")
        return True
    except Exception as e:
        print(f" Warning: Failed to backup {source}: {e}")
        return False


def collect_system_data() -> None:
    """
    Collect and populate system information into SYS_DATA global.

    Detects OS (Linux/macOS/Windows), architecture, shell type/version,
    and installed tool versions (vim, nvim, tmux, ssh, gpg).
    """
    global SYSTEM
    home = Path.home()
    nvim_config = Path(os.environ.get("XDG_CONFIG_HOME", str(home / ".config")))
    script_dir = get_script_path()
    script_file = Path(__file__).name
    os_kind = platform.system()  # Linux, Darwin, Windows
    os_release = platform.release()
    arch = platform.machine()  # x86_64, i686, armv7l, aarch64, etc.

    # Get OS-specific information
    if os_kind == "Linux":
        try:
            # Read /etc/os-release file (standard on most modern Linux distros)
            with open("/etc/os-release") as f:
                os_release_data = {}
                for line in f:
                    if "=" in line:
                        key, value = line.strip().split("=", 1)
                        # Remove quotes from value
                        os_release_data[key] = value.strip('"')

                os_name = os_release_data.get("NAME", "Linux")
                os_version = os_release_data.get("VERSION_ID", platform.release())
                os_codename = os_release_data.get("VERSION_CODENAME", os_release_data.get("CODENAME", None))
        except (FileNotFoundError, PermissionError):
            os_name = "Linux"
            os_version = platform.release()
            os_codename = None

    elif os_kind == "Darwin":
        # macOS
        mac_ver = platform.mac_ver()[0]  # e.g., '12.6.0' or '13.0.1'
        os_version = mac_ver
        os_name = "macOS"
        os_codename = None

    elif os_kind == "Windows":
        # Windows
        win_ver = platform.win32_ver()
        release, version, csd, _ = win_ver
        os_version = version  # e.g., '10.0.19041'

        # Distinguish Windows 11 from Windows 10 by build number
        try:
            version_parts = version.split(".")
            major = int(version_parts[0])
            build = int(version_parts[2]) if len(version_parts) > 2 else 0

            if major == 10 and build >= 22000:
                os_name = "Windows 11"
            else:
                os_name = f"Windows {release}" if release else "Windows"
        except (ValueError, IndexError):
            os_name = f"Windows {release}" if release else "Windows"
        os_codename = csd if csd else None  # Service pack info

    else:
        # Unknown/Other OS
        os_name = os_kind
        os_version = platform.release()
        os_codename = None

    # Initialize SystemData
    SYSTEM = SystemData(
        home=home,
        nvim_config=nvim_config,
        script_dir=script_dir,
        script_file=script_file,
        os_kind=os_kind,
        os_release=os_release,
        arch=arch,
        os_name=os_name,
        os_version=os_version,
        os_codename=os_codename,
        shell=None,
    )

    # Get current shell
    shell_path = os.environ.get("SHELL", "")
    if shell_path:
        SYSTEM.shell = shell_path.split("/")[-1] if shell_path else None
    else:
        try:
            # Get parent process (the shell that launched this script)
            ppid = os.getppid()
            SYSTEM.shell = subprocess.check_output(f"ps -p {ppid} -o comm=", shell=True).decode("utf-8", "replace").strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            SYSTEM.shell = None

    # Get shell version
    try:
        if SYSTEM.shell in ["bash", "zsh"]:
            version_output = subprocess.check_output(f"{SYSTEM.shell} --version", shell=True).decode("utf-8", "replace").strip()
            # Extract version number from first line
            SYSTEM.version["shell"] = (
                version_output.split("\n")[0].split()[3] if SYSTEM.shell == "bash" else version_output.split()[1]
            )
        else:
            SYSTEM.version["shell"] = None
    except (subprocess.CalledProcessError, FileNotFoundError, IndexError):
        SYSTEM.version["shell"] = None

    # Vim version
    try:
        SYSTEM.version["vim"] = (
            subprocess.check_output("vim --version | head -1 | cut -d ' ' -f 5", shell=True).decode("utf-8", "replace").strip()
            or None
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        SYSTEM.version["vim"] = None

    # Neovim version
    try:
        SYSTEM.version["nvim"] = (
            subprocess.check_output("nvim --version | head -1 | cut -d ' ' -f 2", shell=True)
            .decode("utf-8", "replace")
            .strip()[1:]
            or None
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        SYSTEM.version["nvim"] = None

    # tmux version
    try:
        SYSTEM.version["tmux"] = (
            subprocess.check_output("tmux -V | cut -d ' ' -f 2", shell=True).decode("utf-8", "replace").strip() or None
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        SYSTEM.version["tmux"] = None

    # SSH version
    try:
        ssh_output = subprocess.check_output("ssh -V 2>&1 | head -1", shell=True).decode("utf-8", "replace").strip()
        # SSH version is like "OpenSSH_8.2p1 Ubuntu-4ubuntu0.5, OpenSSL 1.1.1f  31 Mar 2020"
        # If ssh is missing the output is a shell error, so require the OpenSSH_ prefix
        first = ssh_output.split()[0] if ssh_output else ""
        SYSTEM.version["ssh"] = first.replace("OpenSSH_", "").split(",")[0] if first.startswith("OpenSSH_") else None
    except (subprocess.CalledProcessError, FileNotFoundError, IndexError):
        SYSTEM.version["ssh"] = None

    # Python (the interpreter running DotSetup.py, i.e. the venv's)
    SYSTEM.version["python"] = platform.python_version()

    # git version: "git version 2.43.0" (Apple: "git version 2.39.3 (Apple Git-146)")
    try:
        git_output = subprocess.check_output(["git", "--version"]).decode("utf-8", "replace").split()
        SYSTEM.version["git"] = git_output[2] if len(git_output) > 2 else None
    except (subprocess.CalledProcessError, FileNotFoundError):
        SYSTEM.version["git"] = None

    # GPG version
    try:
        SYSTEM.version["gpg"] = (
            subprocess.check_output("gpg --version | head -1 | cut -d ' ' -f 3", shell=True).decode("utf-8", "replace").strip()
            or None
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        SYSTEM.version["gpg"] = None

    # Set backup path to script directory (not ~/dotfiles which may not exist yet)
    SETTINGS["backup_path"] = str(SYSTEM.script_dir / "backup")


def display_system_data() -> None:
    """
    Display current system information in a formatted box.

    Shows OS details, architecture, script version, installed tools,
    and version compliance checks against recommended versions.
    """

    # Build OS info display with optional codename
    if SYSTEM is None:
        return

    def version_line(label: str, tool: str, version: Optional[str]) -> str:
        """✓ >= recommended, yellow ! >= minimum, red ✗ below minimum or missing (if required)."""
        spec = SETTINGS["versions"].get(tool)
        if spec is None:
            return f"  {label}:  {version or 'Not detected'}"
        minimum, recommended = spec["minimum"], spec["recommended"]

        if not version:
            if spec.get("required"):
                return f"{Colors.RED}✗{Colors.RESET} {label}:  {'Not found':6}{Colors.RED} ! Required >= {minimum}{Colors.RESET}"
            return f"{Colors.DIM}- {label}:  not installed (optional){Colors.RESET}"

        # First dotted number: "9.6p1" -> 9.6, "5.2.21(1)-release" -> 5.2.21,
        # tmux "next-3.6" -> 3.6, "3.3a" -> 3.3
        match = re.search(r"\d+(?:\.\d+)*", version)
        clean = match.group(0) if match else version
        try:
            parsed = parse_version(clean)
        except InvalidVersion:
            # e.g. tmux "next-3.4": can't compare, don't claim it is too old
            return f"{Colors.YELLOW}?{Colors.RESET} {label}:  {clean:6}{Colors.YELLOW} ! Unknown version format{Colors.RESET}"

        if parsed >= parse_version(recommended):
            return f"{Colors.GREEN}✓{Colors.RESET} {label}:  {clean:6}"
        if parsed >= parse_version(minimum):
            return f"{Colors.YELLOW}!{Colors.RESET} {label}:  {clean:6}{Colors.YELLOW} ! Recommended >= {recommended}{Colors.RESET}"
        return f"{Colors.RED}✗{Colors.RESET} {label}:  {clean:6}{Colors.RED} ! Unsupported, needs >= {minimum}{Colors.RESET}"

    # Build lines as a list for cleaner code
    lines = [
        f"Type   :  {SYSTEM.os_kind}",
        f"Arch   :  {SYSTEM.arch}",
    ]

    # OS line with optional codename
    os_line = f"OS     :  {SYSTEM.os_name} {SYSTEM.os_version}"
    if SYSTEM.os_codename:
        os_line += f" ({SYSTEM.os_codename})"
    lines.append(os_line)

    if SYSTEM.os_release:
        lines.append(f"Release:  {SYSTEM.os_release}")

    # DotSetup.py section
    lines.extend([
        "\x01 DotSetup.py",
        f"Version  :  {SETTINGS['version']}",
        f"File     :  {SYSTEM.script_file}",
        f"Directory:  {str(SYSTEM.script_dir)}",
    ])

    # Locations section
    # DOT_FILES as seen by the current shell vs. the path an install would export
    env_dot_files = os.environ.get("DOT_FILES")
    if not env_dot_files:
        dot_files_line = f"{Colors.RED}✗{Colors.RESET} DOT_FILES:  not set {Colors.YELLOW}! Run --install{Colors.RESET}"
    elif Path(env_dot_files).expanduser().resolve() == SYSTEM.script_dir.resolve():
        dot_files_line = f"{Colors.GREEN}✓{Colors.RESET} DOT_FILES:  {env_dot_files}"
    else:
        dot_files_line = (
            f"{Colors.RED}✗{Colors.RESET} DOT_FILES:  {env_dot_files}"
            f"{Colors.YELLOW} ! Expected {SYSTEM.script_dir}{Colors.RESET}"
        )

    saved_user = read_user_env()
    if saved_user.get("name"):
        user_line = f"User     :  {saved_user['name']}" + (f" <{saved_user['email']}>" if saved_user.get("email") else "")
    else:
        user_line = f"User     :  {Colors.YELLOW}not set (./DotSetup --install){Colors.RESET}"

    lines.extend([
        "\x01 LOCATIONS",
        user_line,
        f"Home     :  {str(SYSTEM.home)}",
        f"Dotfiles :  {str(SYSTEM.script_dir)}",
        f"Backup   :  {SETTINGS['backup_path']}",
        dot_files_line,
    ])

    # Versions section
    lines.extend([
        "\x01 VERSIONS",
        f"Shell Name:  {SYSTEM.shell}",
        version_line(f"{(SYSTEM.shell or 'shell'):8}", SYSTEM.shell or "", SYSTEM.version["shell"]),
        version_line("Python  ", "python", SYSTEM.version["python"]),
        version_line("Git     ", "git", SYSTEM.version["git"]),
        version_line("Vim     ", "vim", SYSTEM.version["vim"]),
        version_line("NeoVim  ", "nvim", SYSTEM.version["nvim"]),
        version_line("Tmux    ", "tmux", SYSTEM.version["tmux"]),
        version_line("SSH     ", "ssh", SYSTEM.version["ssh"]),
        version_line("GPG     ", "gpg", SYSTEM.version["gpg"]),
    ])

    box_draw(lines, title="OS")


def flat_string(text: str) -> str:
    """
    Convert string to lowercase and remove all spaces.

    Used for generating email domains from company names.
    Example: "Example Corp" -> "examplecorp"
    """
    text = text.replace(" ", "")
    text = text.lower()
    return text


def ask_user_data() -> UserData:
    """
    Interactively collect user information for dotfiles configuration.

    Prompts for full name, username, company, email, and default editor.
    Provides intelligent defaults based on name/company inputs.

    Returns:
        Dictionary with keys: name, user, company, email, vim

    Raises:
        SystemExit: If user doesn't provide a valid name
    """
    user: Dict[str, str] = {}
    print()
    box_draw("User information")
    print()
    user["name"] = input("Full Name 'John Smith': ")
    if user["name"] == "":
        print("Error! Must enter a name. example: John Smith")
        sys.exit(1)

    # Parse name - handle single name or multiple names
    name_parts = user["name"].split()
    if len(name_parts) == 1:
        # Single name - use it as both first and last
        first = last = name_parts[0]
    else:
        # Multiple names - first and last
        first, *mid, last = name_parts

    user["user"] = input(f"Username '{first[0].lower()}{last.lower()}' [Enter] for default: ")
    if user["user"] == "":
        user["user"] = first[0].lower() + last.lower()

    user["company"] = input("Company Name: ")

    if user["company"]:
        user["email"] = input(
            "Email '{}{}@{}.net [Enter] for default': ".format(
                first.lower(), last[0].lower(), flat_string(user["company"])
            )
        )
        if user["email"] == "":
            user["email"] = "{}{}@{}.net".format(first.lower(), last[0].lower(), flat_string(user["company"]))
    else:
        user["email"] = input("Email: ")

    user["vim"] = input("Default console editor '{}' [Enter] for default: ".format("[vim], nvim, nano, code"))
    if user["vim"] == "":
        user["vim"] = "vim"

    print("")
    return UserData(
        name=user["name"],
        user=user["user"],
        company=user["company"],
        email=user["email"],
        editor=user["vim"],
    )


def user_env_path() -> Path:
    return SYSTEM.script_dir / "user.env"


def read_user_env(path: Optional[Path] = None) -> Dict[str, str]:
    """
    Read user.env into {field: value} (fields as in UserData). Missing file -> {}.

    Other Python scripts can do the same with:
        shlex.split(line.split("=", 1)[1])[0]   for each DOT_USER_*= line
    """
    path = path or user_env_path()
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    fields = {v: k for k, v in USER_ENV_KEYS.items()}
    for line in path.read_text(encoding="utf-8").splitlines():
        key, sep, raw = line.partition("=")
        if not sep or key.strip() not in fields:
            continue
        try:
            parts = shlex.split(raw, comments=True)
        except ValueError:
            continue
        values[fields[key.strip()]] = parts[0] if parts else ""
    return values


def read_legacy_user_vim() -> Dict[str, str]:
    """Read the old vim/user.vim (let g:_NAME_ = '...') format, for migration."""
    path = SYSTEM.script_dir / "vim" / "user.vim"
    names = {"_NAME_": "name", "_USER_": "user", "_COMPANY_": "company", "_EMAIL_": "email", "_VIM_": "editor"}
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\s*let\s+g:(\w+)\s*=\s*'(.*)'\s*$", line)
        if m and m.group(1) in names:
            values[names[m.group(1)]] = m.group(2).replace("''", "'")
    return values


def write_user_env(values: Dict[str, str]) -> None:
    def sh_quote(value: str) -> str:
        # Always single-quote (simple for every reader); ' becomes '\''
        return "'" + value.replace("'", "'\\''") + "'"

    lines = [
        "# User information collected by DotSetup.py (--install). Shell syntax:",
        "#   bash/zsh: source it (shell/autorun.sh exports DOT_USER_* for every shell)",
        "#   Python:   DotSetup.read_user_env(), or shlex.split() each value",
        "#   Vim:      g:dot_user (see vim/vimrc)",
    ]
    for field, key in USER_ENV_KEYS.items():
        lines.append(f"{key}={sh_quote(values.get(field, ''))}")
    user_env_path().write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_user_env(user: Optional[UserData]) -> None:
    """
    Write user.env with the collected user information.

    Without new user data (--skip-user) an existing user.env is kept; if there is
    none, an old vim/user.vim is migrated to user.env and removed (it was backed up).

    Args:
        user: User data, or None to keep/migrate existing data
    """
    if user:
        print("Creating user.env")
        write_user_env({field: getattr(user, field) for field in USER_ENV_KEYS})
        return

    if user_env_path().is_file():
        return

    legacy = read_legacy_user_vim()
    if legacy:
        print("Migrating vim/user.vim -> user.env")
        write_user_env(legacy)
        (SYSTEM.script_dir / "vim" / "user.vim").unlink()


def create_user_git(user: Optional[UserData]) -> None:
    """
    Create git/gitconfig with user information and standard configuration.

    Includes user name/email, aliases (s, logpretty, logshort),
    fast-forward-only pulls, and 8-hour credential caching.

    Args:
        user: User data dictionary with name, email, vim keys
    """
    print("Creating gitconfig")

    git_config_path = SYSTEM.script_dir / "git" / "gitconfig"

    # Without new user data (--skip-user), keep the identity already in the file;
    # otherwise regenerating it would wipe user.name/user.email/core.editor.
    if user:
        name, email, editor = user.name, user.email, user.editor
    else:
        saved = read_user_env()
        name = git_config_get(git_config_path, "user.name") or saved.get("name")
        email = git_config_get(git_config_path, "user.email") or saved.get("email")
        editor = git_config_get(git_config_path, "core.editor") or saved.get("editor")

    git_config_path.parent.mkdir(parents=True, exist_ok=True)
    with open(git_config_path, "w", encoding="utf-8") as f:
        f.write(
            "\n".join(
                [
                    "[user]",
                    f"	name  = {name}" if name else "",
                    f"	email = {email}" if email else "",
                    "[core]",
                    f"	editor = {editor}" if editor else "",
                    "	autocrlf = input",
                    "[help]",
                    "	autocorrect = 1",
                    "[color]",
                    "	ui          = auto",
                    "	branch      = auto",
                    "	diff        = auto",
                    "	interactive = auto",
                    "	status      = auto",
                    "	grep        = auto",
                    "	pager       = true",
                    "	decorate    = auto",
                    "	showbranch  = auto",
                    "[push]",
                    "	default     = simple",
                    "[credential]",
                    "	helper      = cache --timeout=28800",  # Don't ask for a password for 8 hours
                    "[alias]",
                    "	s             = status",
                    "	export        = archive -o latest.tar.gz -9 --prefix=latest/",
                    "	details       = log -n1 -p --format=fuller",
                    r"	logpretty    = log --graph --decorate --pretty=format:'%C(yellow)%h%Creset%C(auto)%d%n%Creset %s %C(green)(%cr) %C(blue)<%an>%Creset'",
                    r"	logshort     = log --graph --decorate --pretty=format:'%C(yellow)%h%Creset -%C(auto)%h %d%Creset %s %C(green)(%cr) %C(blue)<%an>%Creset' --abbrev-commit",
                    "	stats-commits = shortlog -sn --no-merges",  # Shows number of lines / commit by author for the current branch
                    "[pull]",
                    "	ff = only",
                    "[init]",
                    "\tdefaultBranch = main",
                    "",  # Ends in newline
                ]
            )
        )


def git_config_get(config_file: Path, key: str) -> Optional[str]:
    """Read one key from a git config file, or None if unset/unreadable/git missing."""
    if not config_file.exists():
        return None
    try:
        result = subprocess.run(
            ["git", "config", "--file", str(config_file), "--get", key],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return None
    value = result.stdout.strip()
    return value if result.returncode == 0 and value else None


def git_config_set(config_file: Path, key: str, value: str) -> None:
    """Set one key in a git config file (keeps the file's other content/format)."""
    try:
        subprocess.run(["git", "config", "--file", str(config_file), key, value], check=True)
    except (FileNotFoundError, subprocess.CalledProcessError) as e:
        print(f" Warning: could not set {key} in {config_file}: {e}")


def link_user_git(user: Optional[UserData]) -> None:
    """
    Link or update ~/.gitconfig with dotfiles configuration.

    If ~/.gitconfig is already a link to {dotfiles}/git/gitconfig, nothing to do.
    If it is the user's own file, update it in place with user info and key settings.
    Otherwise, create a symlink to {dotfiles}/git/gitconfig.

    Uses `git config` rather than configparser: git config syntax (duplicate keys,
    include paths, [section "sub"], comments) is not INI and configparser can crash
    on it or drop content when rewriting.

    Args:
        user: User data, or None to skip user info updates
    """
    print("linking or editing users gitconfig")
    src = SYSTEM.script_dir / "git" / "gitconfig"
    config_file = SYSTEM.home / ".gitconfig"

    if config_file.is_symlink() and config_file.resolve() == src.resolve():
        print("~/.gitconfig already links to dotfiles gitconfig")
        return

    if config_file.is_file():
        print("~/.gitconfig Already exists updating")
        if user:
            git_config_set(config_file, "user.name", user.name)
            git_config_set(config_file, "user.email", user.email)
        git_config_set(config_file, "alias.s", "status")
        git_config_set(config_file, "pull.ff", "only")
        git_config_set(config_file, "init.defaultBranch", "main")
        if git_config_get(config_file, "credential.helper") is None:
            git_config_set(config_file, "credential.helper", "cache --timeout=28800")
        return

    # Missing, or a link pointing elsewhere / broken: link to ours
    safe_symlink(src, config_file)


def create_folders() -> None:
    """
    Create required directories for dotfiles operation.

    Creates:
    - ~/.config/nvim/ for neovim configuration
    - ~/.ssh/controlmasters/ (mode 700) for SSH connection multiplexing
    """
    # Neovim config directory
    nvim_dir = (SYSTEM.home / ".config" / "nvim").expanduser()
    if not nvim_dir.exists():
        nvim_dir.mkdir(parents=True, exist_ok=True)
        print(f"Created {nvim_dir}")

    # SSH controlmasters directory for SSH connection multiplexing
    ssh_dir = SYSTEM.home / ".ssh"
    if not ssh_dir.exists():
        # Create it here (not as a parent of controlmasters) so it gets mode 700
        ssh_dir.mkdir(mode=0o700)
        ssh_dir.chmod(0o700)  # mkdir's mode is reduced by the umask
        print(f"Created {ssh_dir} with mode 700")

    ssh_control_dir = ssh_dir / "controlmasters"
    if not ssh_control_dir.exists():
        ssh_control_dir.mkdir(parents=True, exist_ok=True)
        ssh_control_dir.chmod(0o700)  # Secure permissions
        print(f"Created {ssh_control_dir} with mode 700")


def ensure_dotfiles_symlink() -> None:
    """
    Ensure ~/dotfiles symlink points to the actual script directory.
    
    If the script is running from a location other than ~/dotfiles,
    creates a symlink ~/dotfiles -> {actual_script_location}.
    This allows the dotfiles to be located anywhere while maintaining
    the expected ~/dotfiles path for exports and references.
    """
    dotfiles_path = (SYSTEM.home / "dotfiles").expanduser()
    script_dir = SYSTEM.script_dir.resolve()

    # If ~/dotfiles doesn't exist, create symlink
    # (is_symlink check: a dangling link reports exists() == False)
    if not dotfiles_path.exists() and not dotfiles_path.is_symlink():
        print(f"\nCreating symlink: ~/dotfiles -> {script_dir}")
        dotfiles_path.symlink_to(script_dir)
        return

    # If it's a symlink, check if it points to the right place
    if dotfiles_path.is_symlink():
        current_target = dotfiles_path.resolve()
        if current_target != script_dir:
            print(f"\nUpdating ~/dotfiles symlink")
            print(f"  Old target: {current_target}")
            print(f"  New target: {script_dir}")
            dotfiles_path.unlink()
            dotfiles_path.symlink_to(script_dir)
        else:
            print(f"\n~/dotfiles symlink already points to correct location")
        return

    # If it's a directory and matches script_dir, we're running from ~/dotfiles
    if dotfiles_path.is_dir():
        if dotfiles_path.resolve() == script_dir:
            print(f"\n~/dotfiles is already the script directory")
        else:
            print(f"\nWarning: ~/dotfiles exists as a directory but is not the script location")
            print(f"  Expected: {script_dir}")
            print(f"  Found:    {dotfiles_path.resolve()}")
            print(f"  Please manually resolve this conflict")
            sys.exit(1)
        return

    # Anything else (e.g. a regular file) is a conflict we should not clobber
    print(f"\nError: {dotfiles_path} exists but is not a directory or symlink")
    print(f"  Please move it aside so ~/dotfiles can link to {script_dir}")
    sys.exit(1)


def configure_ssh_multiplexing() -> None:
    """
    Configure SSH connection multiplexing in ~/.ssh/config.

    Adds ControlMaster, ControlPath, and ControlPersist settings if not already present.
    Creates ~/.ssh/config if it doesn't exist.
    """
    ssh_config_path = (SYSTEM.home / ".ssh" / "config").expanduser()

    # Ensure .ssh directory exists with proper permissions
    ssh_dir = ssh_config_path.parent
    if not ssh_dir.exists():
        ssh_dir.mkdir(mode=0o700, parents=True)
        print(f"Created {ssh_dir} with mode 700")

    # Settings to add (key -> value)
    settings = {
        "ControlMaster": "auto",
        "ControlPath": "~/.ssh/controlmasters/%r@%h:%p",
        "ControlPersist": "10m",
    }
    header = "# SSH Connection Multiplexing (added by DotSetup.py)\n"

    # Create file if it doesn't exist
    if not ssh_config_path.exists():
        print("Creating ~/.ssh/config with SSH multiplexing settings")
        with open(ssh_config_path, "w") as f:
            f.write(header)
            f.writelines(f"{k} {v}\n" for k, v in settings.items())
            f.write("\n")
        ssh_config_path.chmod(0o600)  # Secure permissions
        return

    # Read existing config
    with open(ssh_config_path) as f:
        existing_content = f.read()

    # Only add keys not already set anywhere (ssh keywords are case-insensitive)
    missing = {
        k: v
        for k, v in settings.items()
        if not re.search(rf"^\s*{k}\b", existing_content, re.IGNORECASE | re.MULTILINE)
    }

    if not missing:
        print("SSH multiplexing already configured in ~/.ssh/config")
        return

    # Prepend, don't append: options after a `Host`/`Match` line only apply to
    # that block, so appended lines would silently become part of the last Host.
    print("Adding SSH multiplexing settings to ~/.ssh/config")
    block = header + "".join(f"{k} {v}\n" for k, v in missing.items()) + "\n"
    with open(ssh_config_path, "w") as f:
        f.write(block + existing_content)

    for k, v in missing.items():
        print(f" Added: {k} {v}")


def install_minpac() -> None:
    """
    Install minpac plugin manager if not already present
    """
    minpac_dir = (SYSTEM.script_dir / "vim" / "pack" / "minpac" / "opt" / "minpac").expanduser()

    if minpac_dir.exists() and (minpac_dir / ".git").exists():
        print("minpac already installed")
        return

    if minpac_dir.exists() and any(minpac_dir.iterdir()):
        print(f"Warning: {minpac_dir} exists but is not a git checkout; skipping minpac install")
        return

    print("\nInstalling minpac plugin manager...")
    minpac_dir.parent.mkdir(parents=True, exist_ok=True)

    try:
        subprocess.run(
            [
                "git",
                "clone",
                "--depth=1",
                "https://github.com/k-takata/minpac.git",
                str(minpac_dir),
            ],
            check=True,
            capture_output=True,
        )
        print("minpac installed successfully")
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        # FileNotFoundError: git itself is not installed
        print(f"Warning: Failed to install minpac: {e}")
        print("You can manually install it later with:")
        print(f"  git clone --depth=1 https://github.com/k-takata/minpac.git {minpac_dir}")


def install_plugins() -> bool:
    """
    Install/update the vim plugins listed in vim/plugins.vim (headless :PackUpdate).

    Runs minpac#update() in Vim (silent Ex mode) or, if that fails, Neovim
    (--headless). minpac clones in background jobs, so Vim waits for the "do"
    callback before quitting; Ex mode would otherwise exit at end of input.
    Needs ~/.vim, so call it after create_sys_links().

    Returns:
        True if plugins are installed, False if the user must run :PackUpdate
    """
    start_dir = SYSTEM.script_dir / "vim" / "pack" / "minpac" / "start"
    done = "packloadall! | silent! helptags ALL | let g:dot_done = 1"
    update = [
        "-c", f'call minpac#update("", {{"do": "{done}"}})',
        "-c", 'while !get(g:, "dot_done", 0) | sleep 100m | endwhile',
        "-c", "qa!",
    ]
    editors = [
        ["vim", "-N", "-u", str(SYSTEM.script_dir / "vim" / "vimrc"), "-i", "NONE", "-es", *update],
        ["nvim", "--headless", *update],
    ]

    print("\nInstalling vim plugins (:PackUpdate)...")
    for cmd in editors:
        if not shutil.which(cmd[0]):
            continue
        try:
            subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        except subprocess.TimeoutExpired:
            print(f" Warning: {cmd[0]} plugin install timed out")
            continue
        if start_dir.is_dir() and any(start_dir.iterdir()):
            installed = sorted(d.name for d in start_dir.iterdir() if d.is_dir())
            print(f" Plugins installed with {cmd[0]}: {', '.join(installed)}")
            return True

    print(" Warning: could not install plugins automatically; run `vim +PackUpdate`")
    return False


def create_sys_links() -> None:
    """
    Create symlinks from dotfiles to standard home directory locations.

    Removes any existing files/links/directories at destination before linking.
    Creates these symlinks:
    - {DOT_FILES}/vim -> ~/.vim
    - {DOT_FILES}/vim/vimrc -> ~/.vimrc
    - {DOT_FILES}/tmux/tmux.conf -> ~/.tmux.conf
    - {DOT_FILES}/nvim/init.vim -> ~/.config/nvim/init.vim
    """
    home = SYSTEM.home
    dot_files = SYSTEM.script_dir
    symlinks = {
        dot_files / "vim": home / ".vim",
        dot_files / "vim" / "vimrc": home / ".vimrc",
        dot_files / "tmux" / "tmux.conf": home / ".tmux.conf",
        # ~/.gitconfig is handled by link_user_git(), which keeps a user's own file
        dot_files / "nvim" / "init.vim": home / ".config" / "nvim" / "init.vim",
    }
    print("\nCreating symlinks")

    for src, dest in symlinks.items():
        print(f" {str(src)} -> {str(dest)}")
        safe_symlink(src, dest)


def export_dot_files() -> None:
    """
    Export DOT_FILES environment variable to shell configuration files.

    Appends to ~/.bashrc, ~/.bash_profile, and/or ~/.zshrc depending on OS.
    Adds three lines:
    - export DOT_FILES={script_dir}
    - export CLICOLOR=1
    - source $DOT_FILES/shell/autorun.sh

    Safely handles existing lines to avoid duplicates, and updates
    DOT_FILES path if it has changed.
    """

    def safe_append(fileName: Union[str, Path], exportLines: List[str]) -> None:
        if not exportLines:
            # No lines to export
            return

        file_path = Path(fileName).expanduser()
        print(f"\n Processing: {file_path}")

        if not (file_path.is_file() or file_path.is_symlink()):
            with open(file_path, "a"):
                # Create file if does not exist
                pass

        # Read existing file content
        with open(file_path) as readFile:
            lines = readFile.readlines()
        original = list(lines)

        # Make sure anything appended starts on its own line
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"

        dotfiles_line = exportLines[0]  # export DOT_FILES=...
        other_lines = exportLines[1:]  # CLICOLOR, autorun, and any extras (zsh prompt)
        autorun_line = exportLines[2]  # source $DOT_FILES/shell/autorun.sh

        def index_of(match) -> Optional[int]:
            return next((i for i, line in enumerate(lines) if match(line)), None)

        # DOT_FILES: fix in place so it stays above the autorun `source` line
        dot_idx = index_of(lambda line: line.startswith("export DOT_FILES="))
        if dot_idx is None:
            autorun_idx = index_of(lambda line: line.rstrip("\n") == autorun_line.rstrip("\n"))
            insert_at = autorun_idx if autorun_idx is not None else len(lines)
            lines.insert(insert_at, dotfiles_line)
            print(f"   + Adding: {dotfiles_line.strip()}")
        elif lines[dot_idx].rstrip("\n") != dotfiles_line.rstrip("\n"):
            print(f"   → Updating DOT_FILES from {lines[dot_idx].strip()} to {dotfiles_line.strip()}")
            lines[dot_idx] = dotfiles_line
        else:
            print(f"   ✓ DOT_FILES already set correctly: {dotfiles_line.strip()}")

        for export_line in other_lines:
            if any(line.rstrip("\n") == export_line.rstrip("\n") for line in lines):
                print(f"   ✓ Already exists: {export_line.strip()}")
            else:
                print(f"   + Adding: {export_line.strip()}")
                lines.append(export_line)

        if lines != original:
            with open(file_path, "w") as writeFile:
                writeFile.writelines(lines)
        else:
            print(f"   ✓ All lines already present")

    print("\nExporting DOT_FILES environment variable")
    exportLines = [
        f"export DOT_FILES={str(SYSTEM.script_dir)}\n",
        "export CLICOLOR=1\n",
        "source $DOT_FILES/shell/autorun.sh\n",
    ]

    if SYSTEM.os_kind == "Darwin":
        print(" Darwin detected: Appending files '~/.bash_profile' and '~/.zshrc'")

        # ~/.bash_profile
        safe_append(SYSTEM.home / ".bash_profile", exportLines)

        # ~/.zshrc with zsh-specific prompt
        safe_append(
            SYSTEM.home / ".zshrc",
            [*exportLines, "prompt='%F{028}%n@%m %F{025}%~%f %% '\n"],
        )
    else:
        # Linux and other systems: support both bash and zsh
        print(" Appending to '~/.bashrc' and '~/.zshrc'")

        # ~/.bashrc for bash (if it exists)
        # Create the rc file of the login shell if missing (e.g. a minimal
        # account without /etc/skel files); only edit the other one if it exists
        login_shell = os.environ.get("SHELL", "")
        bashrc_path = SYSTEM.home / ".bashrc"
        if bashrc_path.is_file() or bashrc_path.is_symlink() or login_shell.endswith("bash"):
            safe_append(bashrc_path, exportLines)

        # ~/.zshrc for zsh (if it exists or user uses zsh)
        zshrc_path = SYSTEM.home / ".zshrc"
        if zshrc_path.is_file() or zshrc_path.is_symlink() or login_shell.endswith("zsh"):
            safe_append(zshrc_path, exportLines)


MANIFEST_NAME = "MANIFEST.txt"


def managed_files() -> List[Tuple[str, Path]]:
    """
    Every file or link the installer may create or change, as (backup name, path).

    backup_all() and restore() both use this table, so a new file the installer
    touches only needs adding here. Backup names must stay stable: older backups
    are restored by name.
    """
    home = SYSTEM.home
    dot_files = SYSTEM.script_dir
    return [
        # Dotfiles directory configs
        ("user.env", dot_files / "user.env"),
        ("user.vim", dot_files / "vim" / "user.vim"),  # legacy, migrated to user.env
        ("gitconfig", dot_files / "git" / "gitconfig"),
        # ~/dotfiles (only when it is a symlink; never the dotfiles directory itself)
        ("dotfiles", home / "dotfiles"),
        # Home directory configs
        (".vim", home / ".vim"),
        (".vimrc", home / ".vimrc"),
        (".tmux.conf", home / ".tmux.conf"),
        (".gitconfig", home / ".gitconfig"),
        ("init.vim", home / ".config" / "nvim" / "init.vim"),
        ("ssh_config", home / ".ssh" / "config"),
        # Shell RC files
        (".bashrc", home / ".bashrc"),
        (".bash_profile", home / ".bash_profile"),
        (".zshrc", home / ".zshrc"),
    ]


def new_backup_dir() -> Path:
    """Create a private, uniquely named backup directory (YYYYMMDD_HHMMSS[_N])."""
    backup_base = Path(SETTINGS["backup_path"]).expanduser()
    backup_base.mkdir(parents=True, exist_ok=True)
    backup_base.chmod(0o700)  # backups include ~/.ssh/config

    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = backup_base / stamp
    n = 1
    # Never reuse a directory: a same-second --backup then --restore would
    # otherwise overwrite the backup that is about to be restored
    while backup_dir.exists():
        backup_dir = backup_base / f"{stamp}_{n}"
        n += 1
    backup_dir.mkdir(mode=0o700)
    return backup_dir


def backup_all() -> Path:
    """
    Create a backup of all managed files without making any changes.

    Writes MANIFEST.txt recording, for every managed path, whether it was saved,
    absent (so restore can remove it again) or skipped.

    Returns:
        The new backup directory
    """
    backup_dir = new_backup_dir()

    print()
    box_draw("Creating Backup")
    print(f"\nBackup directory: {backup_dir}\n")

    manifest = ["# DotSetup backup manifest: <saved|absent|skipped> <name> <path>"]
    backed_up_count = 0
    for name, path in managed_files():
        if not path.exists() and not path.is_symlink():
            manifest.append(f"absent {name} {path}")
            continue
        if name == "dotfiles" and not path.is_symlink():
            # The real dotfiles directory: never copy (or later delete) it
            manifest.append(f"skipped {name} {path}")
            continue
        if backup_file(path, backup_dir, name):
            backed_up_count += 1
            manifest.append(f"saved {name} {path}")
        else:
            manifest.append(f"skipped {name} {path}")

    (backup_dir / MANIFEST_NAME).write_text("\n".join(manifest) + "\n", encoding="utf-8")

    print(f"\nBackup complete! {backed_up_count} file(s)/directory(ies) backed up.")
    print(f"Backup location: {backup_dir}\n")
    return backup_dir


def read_manifest(backup_dir: Path) -> Dict[str, str]:
    """{backup name: state} from a backup's MANIFEST.txt ({} for older backups)."""
    states: Dict[str, str] = {}
    manifest = backup_dir / MANIFEST_NAME
    if manifest.is_file():
        for line in manifest.read_text(encoding="utf-8").splitlines():
            parts = line.split(" ", 2)
            if len(parts) == 3 and not line.startswith("#"):
                states[parts[1]] = parts[0]
    return states


def list_backups() -> list[Path]:
    """
    List all available backups sorted by timestamp (oldest first).

    Scans backup directory for subdirectories matching YYYYMMDD_HHMMSS format.

    Returns:
        List of Path objects for backup directories, sorted oldest to newest
    """
    backup_base = Path(SETTINGS["backup_path"]).expanduser()
    if not backup_base.exists():
        return []

    # Get all directories that match timestamp format YYYYMMDD_HHMMSS[_N]
    backups = [d for d in backup_base.iterdir() if d.is_dir() and d.name.replace("_", "").isdigit()]
    # Sort by name (which is timestamp) - oldest first
    backups.sort()
    return backups


def display_backups() -> None:
    """
    Display all available backups in a human-readable format.
    """
    backups = list_backups()

    if not backups:
        print("\nNo backups found.")
        print(f"Backup directory: {Path(SETTINGS['backup_path']).expanduser()}\n")
        return

    # Build lines as a list
    lines = [f"Backup directory: {Path(SETTINGS['backup_path']).expanduser()}"]

    # AVAILABLE section
    lines.append("\x01 AVAILABLE")
    for i, backup_dir in enumerate(backups, 1):
        timestamp = backup_dir.name
        # Parse timestamp for human-readable format
        try:
            dt = datetime.datetime.strptime(timestamp[:15], "%Y%m%d_%H%M%S")
            formatted = dt.strftime("%B %d, %Y at %I:%M:%S %p") + (f" ({timestamp[16:]})" if len(timestamp) > 15 else "")
        except ValueError:
            formatted = timestamp

        # Count files in backup
        file_count = sum(1 for f in backup_dir.iterdir() if f.name != MANIFEST_NAME)
        lines.append(f"{i}: {formatted} ({file_count} items)")

    # Footer section
    lines.extend([
        "\x01 ",
        f"Total backups: {len(backups)}",
    ])

    box_draw(lines, title="BACKUPS")

    print(f"To restore a backup, use: --restore <number>\n")


def restore(backup_index: Optional[int] = None) -> None:
    """
    Restore files from a backup.

    Args:
        backup_index: Which backup to restore (1=oldest, 2=second oldest, etc.)
                     If None, auto-restore single backup or list all backups.
    """
    backups = list_backups()

    if not backups:
        print("\nNo backups found.")
        print(f"Directory: {Path(SETTINGS['backup_path']).expanduser()}\n")
        return

    # If no index specified
    if backup_index is None:
        if len(backups) == 1:
            # Auto-restore the only backup
            backup_index = 1
            print(f"\nFound 1 backup. Auto-restoring...\n")
        else:
            # List all backups
            display_backups()
            return

    # Validate index
    if backup_index < 1 or backup_index > len(backups):
        print(f"\nError: Invalid backup index {backup_index}.")
        print(f"Available backups: 1 to {len(backups)}\n")
        sys.exit(1)

    # Get the selected backup (1-indexed)
    backup_dir = backups[backup_index - 1]

    # Create a backup of current state before restoring
    print("\nCreating backup of current state before restoring...")
    safety_backup = backup_all()

    print()
    box_draw("Restoring Backup", title="Restore")
    print(f"\nRestoring from: {backup_dir}\n")

    states = read_manifest(backup_dir)
    restored_count = 0
    removed_count = 0
    for backup_name, dest in managed_files():
        backup_file_path = backup_dir / backup_name
        saved = backup_file_path.exists() or backup_file_path.is_symlink()

        if backup_name == "dotfiles" and dest.exists() and not dest.is_symlink():
            continue  # never replace the real dotfiles directory

        if not saved:
            # Created after the backup (e.g. by an install): remove it again so the
            # result matches the backup. Only files and links, never directories;
            # older backups without a manifest are left alone.
            if states.get(backup_name) == "absent" and (dest.is_symlink() or dest.is_file()):
                dest.unlink()
                removed_count += 1
                print(f" Removed (not present in backup): {dest}")
            continue

        # Remove existing file/link/directory at destination
        if dest.is_symlink() or dest.is_file():
            dest.unlink()
        elif dest.is_dir():
            shutil.rmtree(dest)

        # Restore from backup
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if backup_file_path.is_symlink():
                dest.symlink_to(os.readlink(backup_file_path))
                print(f" Restored symlink: {dest}")
            elif backup_file_path.is_dir():
                shutil.copytree(backup_file_path, dest, symlinks=True)
                print(f" Restored directory: {dest}")
            else:
                shutil.copy2(backup_file_path, dest)
                print(f" Restored file: {dest}")
            restored_count += 1
        except Exception as e:
            print(f" Warning: Failed to restore {dest}: {e}")

    print(f"\nRestore complete! {restored_count} restored, {removed_count} removed.")
    print(f"The state before this restore was saved in: {safety_backup}\n")


def install(skipUser: bool = False, skip_plugins: bool = False) -> None:
    """
    Execute the full dotfiles installation workflow.

    Steps:
    1. Collect user information (unless skipUser=True)
    2. Backup existing configurations (before anything is changed)
    3. Ensure ~/dotfiles symlink is correctly set up
    4. Create user.env (user information) and git config
    5. Link/update ~/.gitconfig
    6. Create required directories
    7. Configure SSH connection multiplexing
    8. Install minpac vim plugin manager
    9. Create symlinks to home directory
    10. Install vim plugins (headless :PackUpdate)
    11. Export DOT_FILES to shell configs

    Args:
        skipUser: If True, skip user data collection and use existing configs
    """
    user = None
    if not skipUser:
        user = ask_user_data()

    # Complete backup before making any change (so --restore can undo all of it)
    backup_all()

    # Ensure ~/dotfiles points to the script directory
    ensure_dotfiles_symlink()
    create_user_env(user)
    create_user_git(user)
    link_user_git(user)
    create_folders()
    configure_ssh_multiplexing()
    if not skip_plugins:
        install_minpac()
    create_sys_links()
    plugins_ok = skip_plugins or install_plugins()
    export_dot_files()

    steps = []
    if not plugins_ok:
        steps.append("Install vim plugins: run `vim +PackUpdate` (needs Vim 8.0+ or Neovim)")
    steps.append("Open a new terminal (or run `exec $SHELL -l`) to load the shell changes")
    steps.append("Check the result with `./DotSetup --status`")

    print()
    box_draw("Final Steps")
    print()
    for number, step in enumerate(steps, 1):
        print(f" {number}. {step}")
    print()


def main() -> None:
    """
    Main entry point for DotSetup.py script.

    Parses command-line arguments and dispatches to appropriate functions:
    - --install / --skip-user: Install dotfiles
    - --status: Display system information
    - --backup: Create backup of current configuration
    - --backup-list: List all available backups
    - --restore [N]: Restore from backup
    """
    # Processor for command line arguments
    parser = argparse.ArgumentParser()

    # Group
    xorgroup = parser.add_mutually_exclusive_group()
    xorgroup.add_argument("-i", "--install", help="Install Files", action="store_true", default=False)
    xorgroup.add_argument(
        "-b",
        "--backup",
        help="Backup current configuration without making changes",
        action="store_true",
        default=False,
    )
    xorgroup.add_argument(
        "--backup-list",
        help="List all available backups",
        action="store_true",
        default=False,
    )
    xorgroup.add_argument(
        "--restore",
        help="Restore from backup (use --restore <number> to select specific backup)",
        nargs="?",
        type=int,
        const=0,
        metavar="N",
    )
    xorgroup.add_argument(
        "-s",
        "--status",
        help="Display system information and versions",
        action="store_true",
        default=False,
    )

    # parser.add_argument('-', help="Column to show", type=int, default=16, dest="col")
    parser.add_argument(
        "--skip-user",
        help="Install, Skipping user setup",
        action="store_true",
        default=False,
        dest="skipUser",
    )

    parser.add_argument(
        "--skip-plugins",
        help="Install without cloning minpac or installing vim plugins (offline/tests)",
        action="store_true",
        default=False,
        dest="skipPlugins",
    )

    # Parse the given args
    args = parser.parse_args()

    # If no arguments provided, display help
    if not (
        args.install or args.skipUser or args.backup or args.backup_list or args.restore is not None or args.status
    ):
        parser.print_help()
        sys.exit(0)

    collect_system_data()

    if args.status:
        display_system_data()

    elif args.backup:
        backup_all()

    elif args.backup_list:
        display_backups()

    elif args.restore is not None:
        # args.restore is 0 if --restore with no argument, or the number if provided
        restore(args.restore if args.restore > 0 else None)

    elif args.install or args.skipUser:
        # Checked last so `--backup --skip-user` etc. does not trigger an install
        display_system_data()
        install(skipUser=args.skipUser, skip_plugins=args.skipPlugins)


if __name__ == "__main__":
    main()
    sys.exit(0)  # Normal
