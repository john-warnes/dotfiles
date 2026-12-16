# DotSetup - Dotfiles Management System

This is a cross-platform dotfiles management system for Linux and macOS, written in Python 3.8+ with a sophisticated backup/restore system.

## Core Architecture

### Main Entry Point: DotSetup.py
- **Purpose**: Python-based dotfiles installer with backup/restore capabilities
- **Key Features**: Symlink management, version checking, user configuration, timestamped backups
- **Design Pattern**: Single monolithic script (~1000 lines) with clear function separation
- **Dependencies**: `requirements.txt` (`packaging` for version comparison), installed into a private `.venv/` by the `DotSetup` wrapper, never into the system Python

### Wrapper: DotSetup
- Bash script that checks/creates `.venv/` (rebuilds it if the system Python was upgraded), installs `requirements.txt` when it changes, activates the venv, then runs `DotSetup.py` with all arguments passed through
- Always run the installer via `./DotSetup <args>` rather than `python3 DotSetup.py`

### Installation Flow
1. `collect_system_data()` - Detect OS, shell, installed tool versions
2. `ensure_dotfiles_symlink()` - Make `~/dotfiles` point at the script directory
3. `ask_user_data()` - Collect name, email, company (unless `--skip-user`)
4. `backup_all()` - Create timestamped backup in `backup/YYYYMMDD_HHMMSS/` (symlinks are saved as symlinks)
5. `create_user_vim()` - Generate `vim/user.vim` with user variables
6. `create_user_git()` - Regenerate `git/gitconfig` (keeps existing name/email/editor with `--skip-user`)
7. `link_user_git()` - Link `~/.gitconfig`, or update a user's own `~/.gitconfig` in place via `git config`
8. `create_folders()` - Ensure `~/.config/nvim/`, `~/.ssh/controlmasters/` exist
9. `configure_ssh_multiplexing()` - Prepend missing ControlMaster/ControlPath/ControlPersist to `~/.ssh/config`
10. `install_minpac()` - Clone minpac plugin manager to `vim/pack/minpac/opt/minpac`
11. `create_sys_links()` - Create symlinks: `~/dotfiles/vim → ~/.vim`, `vim/vimrc → ~/.vimrc`, etc.
12. `export_dot_files()` - Add `export DOT_FILES=<script dir>` to `~/.bashrc`/`~/.zshrc`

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
- **Recommended versions** defined in `SETTINGS["recommended"]` dict
- Version comparison uses `packaging.version.parse()` for semantic versioning
- Visual indicators: `✓` (meets/exceeds), `✗` (below recommendation)
- Example: vim 8.2 vs recommended 8.0 → ✓

### Backup System
- **Location**: `~/dotfiles/backup/YYYYMMDD_HHMMSS/`
- **Auto-backup**: Before install and restore operations
- **Contents**: gitconfig, init.vim, user.vim, .bashrc, .zshrc, etc.
- **Restore safety**: Creates backup before restoring (prevent data loss)

### User-Specific Files (Git-ignored)
- `vim/user.vim` - Generated during install, contains:
  ```vim
  let g:_NAME_    = 'John Smith'
  let g:_USER_    = 'jsmith'
  let g:_COMPANY_ = 'Example Corp'
  let g:_EMAIL_   = 'jsmith@example.com'
  ```
- `vim/undo/` - Vim persistent undo files
- `vim/view/` - Vim view files (fold states)
- `vim/pack/minpac/start/` - Installed vim plugins

### Platform Detection Pattern
```python
SYS_DATA["os_kind"] = platform.system()  # "Linux", "Darwin", "Windows"
# OS-specific logic:
if SYS_DATA["os_kind"] == "Darwin":
    # macOS uses ~/.bash_profile instead of ~/.bashrc
    # ls uses -G flag instead of --color=auto
```

### Shell Configuration Chain
1. User sources `~/.bashrc` (Linux) or `~/.bash_profile` (macOS)
2. Those files export `DOT_FILES=~/dotfiles` and `CLICOLOR=1`
3. Then source `$DOT_FILES/shell/autorun.sh`
4. `autorun.sh` sources: `shell_aliases`, `git-prompt.sh`, `flutter_bash_completion.sh`, etc

## Key Files & Their Roles

### git/gitconfig
- Template with placeholders replaced during install
- Includes custom aliases: `git s`, `git logpretty`, `git logshort`
- Fast-forward only pulls, `main` as default branch

### vim/vimrc
- Main vim config (shared between vim 8 and neovim)
- Sources `vim/user.vim` for user-specific variables
- Plugin management via minpac (`:PackUpdate` to install)

### nvim/init.vim
- Thin wrapper: `source ~/dotfiles/vim/vimrc`
- Symlinked to `~/.config/nvim/init.vim`

### tmux/tmux.conf
- Version detection for tmux 2.9+ vs 3.0+
- True color support (`set-option -sa terminal-overrides ',xterm-256color:RGB'`)
- Custom prefix indicator in status bar: `[^A]` when prefix active

### scripts/git-stats
- Custom tool for commit statistics by author
- Usage: `git-stats --author "John" --days 60`

## Common Tasks

### Adding a New Configuration File
1. Add file to appropriate directory (`shell/`, `vim/`, `git/`, etc.)
2. If it needs to be symlinked to home, update `create_sys_links()` function
3. If user-specific, add to `.gitignore` and backup list in `backup_all()`

### Modifying System Detection
Edit `collect_system_data()` function to:
- Detect new tools: Add version check similar to existing patterns
- Update OS detection: Modify OS-specific blocks (Linux/Darwin/Windows)

### Updating Recommended Versions
Modify `SETTINGS["recommended"]` dict at top of DotSetup.py:
```python
"recommended": {
    "vim": "8.0",
    "nvim": "0.7.0",
    "tmux": "3.0",
    ...
}
```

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
- **Vim**: Supports 7.4+, recommends 8.0+
- **Neovim**: Supports 0.2.0+, recommends 0.7.0+
- **Tmux**: Handles 2.9+ and 3.0+ (different theme syntax)

## Important Patterns

### Box Drawing (Terminal UI)
`box_draw()` function creates bordered text boxes with ANSI colors:
```python
box_draw("System Information", title="OS", width=60, align="<")
```

### Safe File Appending
`safe_append()` in `export_dot_files()` checks if lines already exist before appending to prevent duplicates in `.bashrc`/`.zshrc`.

### Symlink Management
Always check if destination exists before creating symlink:
```python
if os.path.islink(dest): os.unlink(dest)
elif os.path.isfile(dest): os.remove(dest)
elif os.path.isdir(dest): shutil.rmtree(dest)
os.symlink(src, dest)
```

## Gotchas

- **Don't run from arbitrary directories**: Script uses `os.path.dirname(__file__)` to find dotfiles root
- **Git operations**: Script modifies `git/gitconfig` directly, then symlinks to `~/.gitconfig`
- **Shell reload required**: After install, user must close terminal or `source ~/.bashrc` to activate
- **Vim plugins**: Manual step after install: `:PackUpdate` in vim to download plugins
- **macOS vs Linux**: Different shell config files (`.bash_profile` vs `.bashrc`)
