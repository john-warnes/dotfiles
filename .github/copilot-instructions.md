# DotSetup - Dotfiles Management System

This is a cross-platform dotfiles management system for Linux and macOS, written in Python 3.8+ with a sophisticated backup/restore system.

## Core Architecture

### Main Entry Point: DotSetup.py
- **Purpose**: Python-based dotfiles installer with backup/restore capabilities
- **Key Features**: Symlink management, version checking, user configuration, timestamped backups
- **Design Pattern**: Single monolithic script (~1400 lines) with clear function separation
- **Global state**: `SYSTEM` (`SystemData` dataclass, filled by `collect_system_data()`) and the `SETTINGS` dict
- **Dependencies**: `requirements.txt` (`packaging` for version comparison), installed into a private `.venv/` by the `DotSetup` wrapper, never into the system Python

### Wrapper: DotSetup
- Bash script that checks/creates `.venv/` (rebuilds it if the system Python was upgraded), installs `requirements.txt` when it changes, activates the venv, then runs `DotSetup.py` with all arguments passed through
- Always run the installer via `./DotSetup <args>` rather than `python3 DotSetup.py`

### Installation Flow
1. `collect_system_data()` - Detect OS, shell, installed tool versions
2. `ask_user_data()` - Collect name, email, company (unless `--skip-user`)
3. `backup_all()` - Back up every path in `managed_files()` to `backup/YYYYMMDD_HHMMSS/` BEFORE any change (symlinks saved as symlinks, MANIFEST.txt records absent files)
4. `ensure_dotfiles_symlink()` - Make `~/dotfiles` point at the script directory
5. `create_user_env()` - Write `user.env` (`--install`), keep it (`--skip-user`), or migrate a legacy `vim/user.vim`
6. `create_user_git()` - Regenerate `git/gitconfig` (keeps existing name/email/editor with `--skip-user`)
7. `link_user_git()` - Link `~/.gitconfig`, or update a user's own `~/.gitconfig` in place via `git config`
8. `create_folders()` - Ensure `~/.config/nvim/`, `~/.ssh` (700), `~/.ssh/controlmasters/` (700) exist
9. `configure_ssh_multiplexing()` - Prepend missing ControlMaster/ControlPath/ControlPersist to `~/.ssh/config`
10. `install_minpac()` - Clone minpac plugin manager to `vim/pack/minpac/opt/minpac` (skipped with `--skip-plugins`)
11. `create_sys_links()` - Create symlinks: `~/dotfiles/vim → ~/.vim`, `vim/vimrc → ~/.vimrc`, etc.
12. `install_plugins()` - Headless `minpac#update()` in Vim (`-es`, waits for the `do` callback because Ex mode exits at end of input), falling back to `nvim --headless`; returns False if the user must run `:PackUpdate`
13. `export_dot_files()` - Add `export DOT_FILES=<script dir>` to the rc files: Linux `~/.bashrc`/`~/.zshrc` (an existing one, or created for the login shell in `$SHELL`); macOS `~/.bash_profile` + `~/.zshrc`

### Critical Symlinks Created
```
~/dotfiles/vim → ~/.vim
~/dotfiles/vim/vimrc → ~/.vimrc
~/dotfiles/tmux/tmux.conf → ~/.tmux.conf
~/dotfiles/git/gitconfig → ~/.gitconfig   (only if ~/.gitconfig is not the user's own file)
~/dotfiles/nvim/init.vim → ~/.config/nvim/init.vim
```

## Development Commands

### Testing/Running Setup
```bash
# Full install (asks for user info)
./DotSetup --install

# Quick install (skips user prompts, preserves existing configs)
./DotSetup --skip-user

# System status (check installed versions)
./DotSetup --status

# Create backup without changes
./DotSetup --backup

# List backups
./DotSetup --backup-list

# Restore (auto-restores if only one backup exists, otherwise lists them)
./DotSetup --restore

# Restore from specific backup (by index from --backup-list)
./DotSetup --restore 2
```

### Shell Installation (Simplified)
```bash
./install.sh  # Shortcut for ./DotSetup --skip-user
```

## Project-Specific Conventions

### Version Handling
- `SETTINGS["versions"]` holds, per tool, `minimum` (oldest version that works, tested where the comment says so), `recommended`, and `required` (missing tool is an error)
- `--status` (`display_system_data()`): `✓` >= recommended, yellow `!` >= minimum, red `✗` below minimum or required tool missing, dim `-` optional tool not installed, `?` unparsable
- The version shown/compared is the first dotted number in the tool's output (`9.6p1` -> 9.6, `next-3.6` -> 3.6), compared with `packaging.version.parse()`
- The shell row uses the running login shell's entry (`bash` or `zsh`)

### Backup System
- **Single list**: `managed_files()` returns `(backup name, path)` for every file/link the installer may create or change; `backup_all()` and `restore()` both use it. Backup names are stable (old backups are restored by name)
- **Location**: `backup/YYYYMMDD_HHMMSS[_N]/` in the dotfiles directory, mode 700 (contains `~/.ssh/config`); a new directory every time (`_N` suffix within the same second)
- **MANIFEST.txt**: `saved|absent|skipped <name> <path>` per managed path. Restore removes files/links that were `absent` (created later, e.g. by the install), never directories; backups without a manifest (DotSetup < 4.5) only restore what they contain
- **Never touched**: the real dotfiles directory when `~/dotfiles` is not a link (`skipped`); `vim/pack`
- **Order**: `install()` backs up before `ensure_dotfiles_symlink()` and any write, so restoring the backup an install made undoes all of it
- **Restore safety**: `restore()` makes a backup of the current state first (prints its path); an invalid index exits 1 without changes

### User-Specific Files (Git-ignored)
- `user.env` - User information, the single source for scripts and plugins. Shell syntax, always single-quoted (`'` written as `'\''`):
  ```bash
  DOT_USER_NAME='John Smith'
  DOT_USER_USER='jsmith'
  DOT_USER_COMPANY='Example Corp'
  DOT_USER_EMAIL='jsmith@example.com'
  DOT_USER_EDITOR='vim'
  ```
  Readers: `read_user_env()` (Python, `USER_ENV_KEYS` maps fields to keys), `shell/autorun.sh` (exports `DOT_USER_*`), `vim/vimrc` (`g:dot_user`). Keep all readers in sync when adding a field
- `git/gitconfig` - Generated by `create_user_git()`
- `vim/undo/` - Vim persistent undo files
- `vim/view/` - Vim view files (fold states)
- `vim/pack/minpac/start/` - Installed vim plugins

### Platform Detection Pattern
```python
SYSTEM.os_kind  # platform.system(): "Linux", "Darwin", "Windows"
# OS-specific logic:
if SYSTEM.os_kind == "Darwin":
    # macOS: export_dot_files() writes ~/.bash_profile and ~/.zshrc
    ...
```

### Shell Compatibility (bash 3.2, bash 5, zsh)
- `shell/` files and the `DotSetup`/`install.sh` wrappers must work in **bash 3.2** (macOS system bash) and **zsh** (macOS default shell); `autorun.sh` is sourced by both
- Detect the running shell with `$DOT_SHELL` (set by `DetectShell()` from `$ZSH_VERSION`/`$BASH_VERSION`), never `$SHELL` (that is the login shell)
- The autorun guard `_DOT_FILES_LOADED` must stay non-exported: aliases/functions/prompt are not inherited, so every shell (tmux panes, nested shells) must run setup. Make anything that changes inherited state (e.g. `PATH`) idempotent
- Avoid in bash 3.2: `source <(...)` (silently does nothing, use `eval "$(...)"`), `declare -A`, `mapfile`, `${var,,}`, `readlink -f` (also missing on macOS < 12.3)
- zsh: add prompt logic with `add-zsh-hook precmd`, not by defining `precmd()`
- Test zsh/bash 3.2 changes in a container (e.g. `docker run bash:3.2`)

### Shell Configuration Chain
1. Shell reads `~/.bashrc` (Linux; also `~/.zshrc` if present or zsh is the shell) or `~/.bash_profile`/`~/.zshrc` (macOS)
2. Those files export `DOT_FILES=<dotfiles dir>` and `CLICOLOR=1` (written by `export_dot_files()`)
3. Then source `$DOT_FILES/shell/autorun.sh`
4. `autorun.sh` sources `scripts/colors.sh`, `scripts/detectOS.sh`, `user.env` (exports `DOT_USER_*`), `shell/shell_aliases`, `secure/personal_aliases` (if present), completion (bash-completion or zsh `compinit`), the git-prompt script (distro, Xcode CLT, Homebrew) and flutter completion (bash only); it also sets history, SSH-session TERM/COLORTERM/locale, and the prompt

## Key Files & Their Roles

### git/gitconfig
- Generated by `create_user_git()` on every install (git-ignored); edit aliases there, not in the file
- With `--skip-user`, existing `user.name`/`user.email`/`core.editor` are read back and kept
- Includes custom aliases: `git s`, `git logpretty`, `git logshort`
- Fast-forward only pulls, `main` as default branch

### vim/vimrc
- Main vim config (shared between Vim 8+ and Neovim); sources `gnometerm.vim`, `gruvbox_options.vim` and `plugins.vim`
- Loads `user.env` into `g:dot_user` (`s:LoadDotUser()`) for plugins and templates
- Never put a trailing `" comment` after a mapping: it becomes part of the mapped keys

### vim/plugins.vim
- The single minpac plugin list for both Vim and Neovim (`:PackUpdate` to install, `:PackClean` to remove unlisted)
- Plugins: minpac, jvim, gruvbox, vim-tmux-navigator, tabular, vim-mucomplete (ALE and Tagbar were removed in 4.1.0)
- jvim (`john-warnes/jvim`) is a separate repo. minpac keeps a **full** clone (`{'depth': 0}`) in `vim/pack/minpac/start/jvim`, fetched over HTTPS; its push URL is the SSH alias `git@github.john-warnes:john-warnes/jvim.git` (same alias as this repo's `origin`). Fix jvim bugs there, commit and push to jvim; this repo does not track those files
- Other plugins are shallow clones (minpac default depth 1); everything under `vim/pack/` is git-ignored

### nvim/init.vim
- Thin wrapper: adds `~/.vim` to runtimepath/packpath, then `source ~/.vimrc`
- Symlinked to `~/.config/nvim/init.vim`

### tmux/tmux.conf
- `TMUX_VERSION` is set by `run-shell` at the very top; every version check must come after it
- Version checks compare `MAJOR*1000+MINOR` as integers (`-ge 3002` means >= 3.2) so 3.10 sorts above 3.2
- `default-terminal` is `tmux-256color` only if `infocmp` finds it (older macOS lacks it), else `screen-256color`
- True color: `terminal-features ',*256col*:RGB'` on 3.2+, `terminal-overrides ',*256col*:Tc'` otherwise
- Themes: `tmux/theme/default.tmuxtheme` (< 2.9) or `default_2.9.tmuxtheme` (>= 2.9); the status bar shows a static `[^A]` prefix reminder
- Pane resize is `prefix + H/J/K/L` so `prefix + l` keeps tmux's default last-window

### scripts/git-stats
- Custom tool for commit statistics by author
- Usage: `git-stats --author "John" --days 60`

## Common Tasks

### Adding a New Configuration File
1. Add file to appropriate directory (`shell/`, `vim/`, `git/`, etc.)
2. If it needs to be symlinked to home, update `create_sys_links()` function
3. Add every path the installer creates or changes to `managed_files()` (backup + restore) and to `HOME_FILES`/`REPO_FILES` in `tests/test_backup.py`
4. If user-specific, add it to `.gitignore`
5. Add a test (see `tests/README.md`) and run `tests/run.sh`

### Tests
- `tests/run.sh [-k pattern | test_module[.Class[.test]]] [--network] [--keep]`: stdlib `unittest`, run with the DotSetup venv's Python
- Every test uses `helpers.Sandbox`: temporary HOME + a copy of the repo (files git would commit only), so tests never touch the real home or checkout. `SandboxTestCase` = fresh sandbox per test; `InstalledTestCase` = one installed sandbox per class
- Missing tools are skipped (`@require("tmux")`), never failed; downloads only with `--network` (`DOT_TEST_NETWORK=1`)
- `tests/docker/run.sh [images] [-j N] [--offline] [-- test args]`: same suite in containers with each distro's packages (`tests/docker/provision.sh`); logs in `tests/docker/logs/`
- Tests must run on Python 3.8 and macOS (bash 3.2, BSD tools): no `readlink -f`, no GNU-only flags in test shell snippets

### Scripts (`scripts/`)
- On `PATH` via `shell/autorun.sh`; every script is described in the README "Scripts" tables: keep them in sync when adding or changing one, and add a test in `tests/test_scripts.py`
- Must run on Linux and macOS where it makes sense: bash 3.2 (no `declare -A`, no `${x,,}`), BSD tools (no `date +%N`, `sha256sum`, `readlink -f`, `sed -i` without a suffix); use arrays, not `eval set --` on joined strings; check that an option's value exists before `shift 2` (a failed shift loops forever)
- Scripts that create users or change the system are tested only in containers (`DOT_TEST_SYSTEM=1`)

### Modifying System Detection
Edit `collect_system_data()` function to:
- Detect new tools: Add version check similar to existing patterns
- Update OS detection: Modify OS-specific blocks (Linux/Darwin/Windows)

### Updating Minimum/Recommended Versions
Edit `SETTINGS["versions"]` at the top of DotSetup.py, keep the comment saying why/what was tested, and update the table in README "Prerequisites":
```python
"tmux": {"minimum": "2.6", "recommended": "3.2"},
```
Only lower a `minimum` after testing that version (e.g. an Ubuntu container with the distro package). Raising it means dropping support: check the Python minimum against `REQUIRED_VERSION` in `DotSetup`.

### Version Management (CRITICAL)
**When updating the version number in DotSetup.py:**
1. Update `SETTINGS["version"]` at the top of DotSetup.py
2. Update the `Version:` in the file header
3. **DO NOT update `Modified:` date or `Revision:` number** - These are automatically updated by a script
4. **ALWAYS update CHANGELOG.md** with:
   - New version section following [Keep a Changelog](https://keepachangelog.com/) format
   - Date in format `[X.Y.Z] - YYYY-MM-DD`
   - Sections: Added, Changed, Fixed, Removed, Deprecated, Security
   - Document ALL changes since the last version
5. **Review and update README.md** if:
   - New features require documentation
   - Commands or usage patterns have changed
   - Prerequisites or installation steps have changed
   - New configuration options are available

## Testing Considerations

### Safe Testing Pattern
```bash
# 1. Create backup first
./DotSetup --backup

# 2. Test changes
./DotSetup --skip-user

# 3. If broken, restore
./DotSetup --restore
```

### Version Compatibility
- **Python**: Requires 3.8+ (`from __future__ import annotations` keeps newer type-hint syntax working on 3.8/3.9)
- **Vim**: 8.0+ (`+job +packages`); 7.4 loads without plugins. Avoid newer Vim functions without a fallback (e.g. `trim()` needs 8.0.1630)
- **Neovim**: 0.2.2+ tested
- **Tmux**: 2.6+ tested; adapts for 2.1 / 2.2 / 2.9 / 3.0 / 3.2 differences. Quote keys containing a backslash (`'\'`, `'C-\'`); `send-keys C-\` escaping differs before/after 3.0
- **Matrix test**: Ubuntu 18.04/20.04/22.04 Docker images cover the minimums (vim 8.0-8.2, nvim 0.2-0.6, tmux 2.6-3.2, zsh 5.4-5.8, gpg 2.2); `bash:3.2` and `python:3.8` images cover macOS bash and the Python minimum

## Important Patterns

### Box Drawing (Terminal UI)
`box_draw()` function creates bordered text boxes with ANSI colors:
```python
box_draw("System Information", title="OS", width=60, align="<")
```

### Safe File Appending
`safe_append()` in `export_dot_files()` only adds missing lines, fixes a changed `DOT_FILES` path in place (it must stay above the `source .../autorun.sh` line), and handles rc files without a trailing newline.

### Symlink Management
Use `safe_symlink(src, dest)`: it removes an existing link/file/directory at `dest`, creates parent directories, then links. Backups (`backup_file()`) record symlinks as symlinks rather than copying their targets.

### Editing User Config Files
- `~/.gitconfig`: use `git config --file ...` (`git_config_get()`/`git_config_set()`), never configparser (git config is not INI: duplicate keys, includes)
- `~/.ssh/config`: global options must be prepended; anything after a `Host`/`Match` line only applies to that block

## Gotchas

- **Run via `./DotSetup`**: `python3 DotSetup.py` only works if `packaging` happens to be installed system-wide
- **Location**: the dotfiles root is `realpath(sys.argv[0])`'s directory (`SYSTEM.script_dir`); it can live anywhere, and `ensure_dotfiles_symlink()` links `~/dotfiles` to it
- **Backup before changing**: `install()` calls `backup_all()` before any file is generated or modified; keep it that way
- **Git operations**: `git/gitconfig` is regenerated, then `~/.gitconfig` is linked to it unless it is the user's own file (then updated in place)
- **Shell reload required**: After install, user must close terminal or `source ~/.bashrc` to activate
- **Vim plugins**: Installed by `install_plugins()`; the "Final Steps" box only lists `vim +PackUpdate` when that failed
- **macOS vs Linux**: Different shell config files (`.bash_profile` vs `.bashrc`)
