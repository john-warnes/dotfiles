# Changelog

All notable changes to the DotSetup project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [4.7.0] - 2026-12-16

### Added
- `24-bit-color.sh --colon`: test the ITU T.416 colon form, with the color space field
  (`48:2::R:G:B`) the old colon version left out, so strict terminals misread it

### Changed
- `24-bit-color.sh` uses the semicolon form (`48;2;R;G;B`) by default and numbers its rows
- `showColors.sh` renamed to `showPalette.sh`; fills the terminal width (as many
  entries per line as fit) unless a column count is given
- `create_sh_user.sh` renamed to `create_ssh_user.sh`
- `open_ports.sh` shows full details only for network-accessible ports by default and
  lists local-only ports (`127.x`, `::1`, loopback) compactly after them; `--all`,
  `--local` and `--net` choose the details. One table, one row per program and port
  with its addresses merged (replaces the separate ss, lsof and summary tables)

### Fixed
- `open_ports.sh` with `lsof` (macOS) never listed UDP ports: lsof drops UDP sockets
  when `-sTCP:LISTEN` is in the same run

### Removed
- `24-bit-color_2.sh`: merged into `24-bit-color.sh`

## [4.6.0] - 2026-12-16

### Added
- README: a description of every script in `scripts/`
- `tests/test_scripts.py`: tests for the scripts (user creation only in containers)
- `clean_dups.sh -n` (dry run); `create_sh_user.sh --no-sudo`; `RandomMAC_OSX.sh [interface]`
- `.gitignore`: Python bytecode caches (`__pycache__/`, `*.py[cod]`)

### Fixed
- `clean_dups.sh`: deleted the real file and kept the symlink when a file had a symlink
  to it; failed on macOS (bash 3.2, no `sha256sum`); compared empty files; broke on file
  names starting with `-`
- `create_sh_user.sh -f`: reset an existing user's password and replaced their
  `authorized_keys`; it now only adds the key. A failed `adduser` no longer continues.
  Works on Fedora/Arch (`useradd`, `wheel` group)
- `CreateUsersLinux.sh`: list mode gave every user the same password and never showed
  it; gave sudo when `sudo` was the last group; created a user named after you if you
  had only one group; failed outside `scripts/` (colors.sh path); blank lines and
  comments were treated as user names
- `recurse.sh`: skipped the current directory; quoted wildcards ran each word as a
  separate command; arguments with spaces were split; directory names with spaces
- `parallel_commands`: Ctrl+C stopped nothing (the trap was set with an empty PID list
  and background commands ignore SIGINT); the exit status ignored failures
- `git-stats`: counted deletions as insertions in commits without insertions
- `ExportEnv.sh`: did nothing when executed (now explains it must be sourced); `-h`
  closed the shell when sourced; skipped the last line without a newline; kept quotes
  and comments in values; leaked variables; did not work in zsh or on macOS
- `colors.sh`: unset the color variables without a terminal, so `set -u` scripts
  crashed; printed its banner whenever the sourcing script had arguments
- `24-bit-color.sh`: four of its eight gradients were empty (`seq 255 128`)
- `ssmontage.sh`: an option without a value looped forever; file names with spaces;
  help showed the wrong crop default; ImageMagick 7 (`magick montage`)
- `adb_ss.sh`/`adb_tool.sh`: only found adb in `~/Android/Sdk` (now PATH,
  `$ANDROID_HOME`, macOS SDK folder); a failed screenshot left an empty file; `-s`
  without a serial; arguments to logcat/shell were split; no help without arguments.
  Screenshot names no longer contain `:` and work with macOS `date`
- `showColors.sh`: division by zero for `0`, terminal left colored afterwards
- `RandomMAC_OSX.sh`: could generate a multicast (invalid) MAC; no shebang
- `manhtml.sh`: never opened anything outside `scripts/` (ran `./detectOS.sh` in a
  subshell); no usage message
- `open_ports.sh`: table header did not match its columns; macOS (no `ss`) now shows the
  `lsof` part
- `lock.sh`: archive names on macOS (no `date +%N`); `unlock.sh`: error message named a
  command that does not exist

## [4.5.0] - 2026-12-16

### Added
- Test suite in `tests/` (stdlib `unittest`, ~100 tests): backup/restore, install,
  `--status`, the venv wrapper, Vim, Neovim, tmux, bash, zsh, ssh, git and the gpg
  lock/unlock scripts. Every test runs in a temporary HOME with a copy of the repository.
  `tests/run.sh` runs it locally (Linux, macOS); `tests/docker/run.sh` runs it in Ubuntu
  18.04-24.04, Debian, Fedora, Arch, Alpine and bash 3.2 containers
- Backups also save `~/.ssh/config` and the `~/dotfiles` link
- `MANIFEST.txt` in each backup: restore removes files and links that did not exist at
  backup time, so restoring the backup an install made undoes the whole install
- `--skip-plugins`: install without cloning minpac or downloading plugins

### Changed
- Backup and restore use one list (`managed_files()`), so they cannot drift apart
- Backup directories are mode 700 and never reused (`_N` suffix within the same second)
- `--install` backs up before creating the `~/dotfiles` link (restore can remove it)
- `--restore` prints where the pre-restore state was saved; an invalid backup number
  exits with status 1
- Linux: `~/.bashrc` is created when bash is the login shell and it is missing (like
  `~/.zshrc` for zsh), so a minimal account still gets the shell setup
- bash: flutter completion is generated once into `~/.cache/dotfiles/` instead of
  running flutter in every new shell

### Fixed
- A restore could not remove anything the install had created (`~/.ssh/config`,
  `~/.config/nvim/init.vim`, `~/.vimrc`... stayed)
- Restoring a backup containing a real `~/.vim` directory copied the targets of links
  inside it instead of the links
- A fresh install created `~/.ssh` with mode 755 instead of 700
- bash: flutter's first-run/upgrade banner was evaluated as shell code ("command not
  found" and syntax errors in a new shell)
- Shell: git prompt on Alpine Linux (`/usr/share/git-core/git-prompt.sh`)

## [4.4.0] - 2026-12-16

### Added
- `SETTINGS["versions"]`: separate `minimum` (oldest working, tested on Ubuntu
  18.04/20.04/22.04, bash 3.2 and Python 3.8 containers) and `recommended` version per tool
- `--status` checks Python and git (required) as well; shows `✓` recommended, `!` works
  but upgrade suggested, `✗` below minimum or required tool missing, `-` optional tool
  not installed

### Changed
- Recommended versions: Vim 9.0 (was 8.0), Neovim 0.9 (was 0.7), tmux 3.2 (was 3.0),
  bash 5.0 (was 5.2.1), GnuPG 2.4 (was 2.4.4), Python 3.11 (new); OpenSSH stays 9.6
- Minimums: Python 3.8, git 2.17, Vim 8.0, Neovim 0.2.2, tmux 2.6, bash 3.2, zsh 5.4,
  OpenSSH 5.6, GnuPG 2.2
- Versions are read as the first dotted number (`next-3.6` -> 3.6, `9.6p1` -> 9.6)

### Fixed
- tmux: `Ctrl-\` (vim-tmux-navigator "previous pane") never reached Vim on tmux 3.x;
  the binding now uses the escaping each tmux version needs
- tmux < 3.0 rejected the `\` split key and the `Ctrl-\` binding (unknown key)
- vim: gnome-terminal font cycling used `trim()`, which needs Vim 8.0.1630+

### Removed
- `SETTINGS["recommended"]` (replaced by `SETTINGS["versions"]`)

## [4.3.0] - 2026-12-16

### Added
- `install_plugins()`: the installer installs the vim plugins itself (headless
  `:PackUpdate` in Vim, Neovim as fallback, 5 minute timeout) and generates their help tags

### Changed
- "Final Steps" only lists what is still needed: open a new terminal and check
  `./DotSetup --status`, plus `vim +PackUpdate` if the plugins could not be installed
- jvim is cloned with full history (`{'depth': 0}`) so it can be worked on in place

### Removed
- Obsolete final steps: "For vim <7.4: run `vim`" and "Ignore any errors in vim" (Vim now
  starts without errors before plugins are installed)

## [4.2.0] - 2026-12-16

### Added
- `user.env`: user information (`DOT_USER_NAME`, `_USER`, `_COMPANY`, `_EMAIL`, `_EDITOR`)
  in shell syntax for scripts and plugins; read by `read_user_env()` (Python),
  exported by `shell/autorun.sh` (bash/zsh) and loaded into `g:dot_user` by `vim/vimrc`
- `--status` shows the saved user name and email
- zsh completion (`compinit`, with Homebrew `site-functions`) unless a framework already ran it
- Git prompt for zsh via an `add-zsh-hook` precmd hook, with virtualenv, colors and path truncation
- Git prompt and bash-completion lookup for macOS (Xcode Command Line Tools, Xcode, Homebrew)
- `zsh` recommended version (5.8) for the `--status` shell check
- tmux: fall back to `screen-256color` when the `tmux-256color` terminfo entry is missing (older macOS)

### Changed
- `vim/user.vim` replaced by `user.env`; an existing `vim/user.vim` is migrated on the next
  install and removed (it is backed up first)
- `--skip-user` fills missing git name/email/editor from `user.env`
- `shell/autorun.sh` detects the running shell (`$ZSH_VERSION`/`$BASH_VERSION`) instead of `$SHELL`
- Flutter completion is loaded only in bash and no longer warns when flutter is not installed
- `DotSetup`/`install.sh` resolve their own path without `readlink -f` (macOS < 12.3)
- `cdmount` alias goes to `/Volumes` on macOS

### Fixed
- Nested shells and new tmux panes skipped all shell setup (aliases, prompt, history,
  completion) because the "already loaded" guard was an exported variable
- `PATH` no longer gets `$DOT_FILES/scripts` added twice in nested shells
- zsh prompt replaced any existing `precmd()` function (e.g. VS Code shell integration)
- Flutter completion did nothing in bash 3.2 (`source <(...)`)
- `jvim`/`jnvim` aliases pointed at the old `~/.vim/bundle/jvim` path

## [4.1.0] - 2026-12-16

### Added
- `DotSetup` wrapper script: creates/validates a private `.venv/`, installs
  `requirements.txt` into it when it changes, rebuilds it after a system Python
  upgrade (falls back to `uv` when `python3 -m venv` is unavailable), then runs
  `DotSetup.py` with all arguments passed through. Nothing is installed into the
  system Python
- `--status` shows the real dotfiles directory and checks the shell's `$DOT_FILES`
  (✓ when correct, ✗ when unset or pointing elsewhere)
- Clear error message when the `packaging` module is missing
- `git_config_get()` / `git_config_set()` helpers that edit git config with `git config`

### Changed
- `install.sh` is now a shortcut for `./DotSetup --skip-user` and passes any arguments through
- Install takes its backup before `vim/user.vim` and `git/gitconfig` are regenerated
- An existing user-owned `~/.gitconfig` is updated in place and no longer replaced by a symlink
- SSH multiplexing settings are prepended to `~/.ssh/config`, and only the missing ones are added
- Backups record symlinks (e.g. `~/.vim`) as symlinks instead of copying their targets,
  and restore recreates them as symlinks
- `DOT_FILES` is updated in place in shell rc files so it stays above the `autorun.sh` line
- tmux: pane resize moved to `prefix + H/J/K/L` so `prefix + l` is last-window again
- vim: one shared plugin list, `vim/plugins.vim`, for Vim 8+ and Neovim
- vim: gnome-terminal font cycling uses the default profile instead of a hard-coded UUID

### Fixed
- `--skip-user` (the default `install.sh` run) wiped `user.name`/`user.email`/`core.editor`
  from `git/gitconfig`
- Editing `~/.gitconfig` with configparser crashed on duplicate keys (e.g. multiple `fetch`)
- SSH settings appended after a `Host` block only applied to that host
- Python 3.8/3.9 crash from `int | None` / `list[Path]` annotations (`from __future__ import annotations`)
- Crash on unparsable tool versions (tmux `next-3.4`, missing `ssh`)
- Crash on non-ASCII tool version output
- Crash when `~/dotfiles` is a dangling symlink; a regular file there is now reported
- Crash in minpac install when `git` is not installed; non-git minpac directory is skipped
- Names with apostrophes (e.g. O'Brien) broke `vim/user.vim`
- Appending to rc files without a trailing newline joined lines; macOS zsh prompt line was dropped
- `--backup --skip-user` (and other flag combinations) started an install
- tmux: `TMUX_VERSION` is detected before the first version check (tmux 3.0/3.1 got 3.2-only options)
- tmux: version checks compare `MAJOR*1000+MINOR` so 3.10 is newer than 3.2
- vim: `<C-t>`, `<C-n>` and `<Leader>t` mappings typed their trailing comments/commands as keys
- vim: `termencoding` is set in Vim only (Neovim errored on every start)

### Removed
- vim: ALE (its `gcc`/`clang` C++ linters no longer existed and its F8 toggle was never mapped)
- vim: Tagbar and the ctags mappings
- vim: `vim/vim8/` and `vim/nvim/` (replaced by `vim/plugins.vim`)
- `SETTINGS["dotfiles"]` hard-coded path

## [4.0.4] - 2026-02-06

### Fixed
- Crash when user enters single name instead of first and last name
- Handle single name input by using it as both first and last name
- Fixed typo in error message ("fist" → "a")

### Changed
- Name parsing now supports single names, two names, or multiple names gracefully

## [4.0.3] - 2026-02-06

### Fixed
- Critical bug where backup path used `~/dotfiles/backup` instead of script directory
- Backup directory creation now uses actual script location, preventing premature `~/dotfiles` directory creation
- `ensure_dotfiles_symlink()` now works correctly when running from alternate installation paths

### Changed
- `backup_path` in SETTINGS now dynamically set to `{script_dir}/backup` during `collect_system_data()`
- Backups always stored with the actual dotfiles location regardless of installation path

## [4.0.2] - 2026-02-06

### Added
- `ensure_dotfiles_symlink()` function to support dotfiles installation from any location
- Automatic creation of `~/dotfiles` symlink when running from alternate paths
- Support for `box_draw()` to accept lists of strings in addition to newline-delimited strings
- Clearer output formatting with indentation and symbols (✓, +, →) in `export_dot_files()`

### Changed
- Refactored `display_system_data()` to use list-based approach for cleaner code
- Refactored `display_backups()` to use list-based approach for consistency
- Improved output clarity in `safe_append()` with per-file processing indicators
- Enhanced symlink handling to verify and update `~/dotfiles` if pointing to wrong location

### Fixed
- Python 3.8 compatibility by replacing union operators (`|`) with `Union[]` from typing
- Python 3.8 compatibility by replacing lowercase generics (`dict`, `list`) with capitalized versions (`Dict`, `List`)
- Confusing output when processing multiple shell config files - now shows which file is being modified

## [4.0.1] - 2026-02-06

### Added
- Comprehensive AI coding agent instructions in `.github/copilot-instructions.md`
- Version management workflow documentation for AI agents
- Critical guidance on updating CHANGELOG.md and README.md during version changes

## [4.0.0] - 2026-02-06

### Added
- Comprehensive backup and restore system with timestamped backups
- `--backup` flag to create backups without making changes
- `--backup-list` flag to list all available backups
- `--restore <N>` flag to restore from specific backup by index
- Automatic backup creation before any restore operation
- `--status` flag to display system information and tool versions
- Enhanced OS detection for Linux distributions, macOS, and Windows
- Version comparison system with visual indicators (✓/✗) for installed tools
- Recommended version checking for vim, nvim, tmux, ssh, gpg, and shell
- Fancy box drawing for formatted output with sections and titles
- Color-coded output using ANSI escape codes
- Support for minpac plugin manager installation
- SSH controlmasters directory creation for connection multiplexing
- Comprehensive type hints for Python 3.8+
- Modern Python dictionary type annotations

### Changed
- **BREAKING**: Upgraded to Python 3.8+ with modern type hints
- Refactored system data collection into dedicated `collect_system_data()` function
- Improved `display_system_data()` with version checking and color-coded status
- Enhanced file backup system with session-based backup directories
- Modernized shell, tmux, and vim configurations
- Updated recommended tool versions to current standards
- Improved error handling and user feedback throughout
- Better symlink management with proper cleanup of existing files/links
- Enhanced `export_dot_files()` to handle existing configurations intelligently

### Fixed
- Backup file path handling for .gitconfig
- Removed unused `expanduser` dependency in backup path
- Support for running setup from any directory
- Updating existing gitconfig instead of only overwriting

### Documentation
- Added inline documentation for complex functions
- Improved docstrings with parameter descriptions and examples
- Better code organization with clear section divisions

## [3.5] - 2022-08-18

### Added
- New `--skip-user` flag to install without prompting for user data
- Automatic .rc file creation if they don't exist
- Support for IDE spellchecker with .vscode/settings
- `git stats-commits` alias to show commit statistics by author

### Changed
- Revamped and updated DotSetup script for reliability
- Cleanup and refactor code with current Python style updates
- Reverted to Type hints compatible with older Python versions

### Fixed
- Bugfix for `git stats-commits` alias

## [3.4] - 2022-09-20

### Added
- Uniform function naming convention

### Changed
- Updated backup system for .gitconfig files

### Fixed
- Bugfix in create SSH user script
- Removed unnecessary sudo access requests
- Fixed backup path dependency issues

## [3.3] - 2022-09-14

### Added
- gitconfig default branch set to `main`
- Support for updating existing gitconfig (not just overwriting)
- Ability to run setup from any directory

### Changed
- Updated install.sh script
- Upgraded git-stats script with help documentation
- Added bash completion to autorun.sh

## [3.2] - 2022-09-13

### Changed
- Vim and NeoVim are no longer required, but still recommended
- Added install.sh for auto-install support with VS Code

## [3.1] - 2022-08-30

### Added
- c_locale file for locale configuration
- Random password support in create-ssh-user script
- Safety check for already existing home folders

### Changed
- Unified create-ssh-user print statements

### Fixed
- Fixed create-ssh-user.sh issues

## [3.0] - 2022-08-19

### Added
- Git prompt support for ash shell
- Improved color support for Alpine Linux in containers
- Basic colors and modes to colors.sh using ESC codes instead of tput

### Changed
- Create .rc files if they don't exist

## [2.9] - 2022-07-15

### Added
- Improved Zsh support
- Improved Neovim support
- recurse.sh script
- 24-bit color detection scripts

### Changed
- Updated git-prompt
- Moved 24-bit-color.sh to scripts directory
- Renamed environment variable: `DOTFILES` → `DOT_FILES`

## [2.8] - 2022-07-01

### Added
- parallel_commands script for running commands in parallel

## [2.7] - 2022-04-14

### Added
- Improved macOS zsh support
- New create-ssh-user script

## [2.6] - 2022-01-13

### Added
- adb_tool with `-s` flag for shell mode

### Changed
- Updated to support new tmux versions

## [2.5] - 2020-12-18

### Added
- Aliases for default Ubuntu mount folders
- Flutter bash completion

### Changed
- Indented and updated default gitconfig

## [2.4] - 2020-12-09

### Added
- Helper script (ExportEnv.sh) for importing .env files into environment
- Scripts path added to autorun

### Changed
- Updated to use bash arrays for argument lists

## [2.3] - 2020-03-31

### Changed
- Changed minimum vim version to 8.0

## [2.2] - 2020-03-18

### Added
- adb_ss.sh script for Android debugging
- cleandups.sh script

### Changed
- Cleaned up various scripts
- Updated Python DotSetup

## [Unreleased]

### Planned
- Additional plugin manager support
- Enhanced cross-platform compatibility
- Automated testing framework
- Configuration validation

---

## Version History

- **4.0.0**: Major overhaul with backup/restore system, modern Python, enhanced UI
- **3.x**: User data management, gitconfig improvements, shell enhancements
- **2.x**: Cross-platform support, script additions, vim/tmux updates

[4.0.0]: https://github.com/yourusername/dotfiles/compare/v3.5...v4.0.0
[3.5]: https://github.com/yourusername/dotfiles/compare/v3.4...v3.5
