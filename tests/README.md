# Tests

Automated tests for DotSetup and the configuration it installs: backup and
restore, install, `--status`, the venv wrapper, Vim, Neovim, tmux, bash, zsh,
ssh, git and the utility scripts in `scripts/`.

**The tests never touch your real home or this checkout.** Each test runs with a
temporary `HOME` and its own copy of the repository (only the files git would
commit: no backups, `secure/`, `user.env` or venvs).

## Running

```bash
tests/run.sh                          # everything (about 15 seconds)
tests/run.sh test_backup              # one file
tests/run.sh test_backup.RestoreTest  # one class (or ...RestoreTest.test_name)
tests/run.sh -k restore               # names containing "restore"
tests/run.sh -v                       # list every test
tests/run.sh --network                # also the tests that download
tests/run.sh --keep                   # keep the sandbox directories to inspect
```

`tests/run.sh` uses the `.venv` that `./DotSetup` manages (it creates it the
first time). The tests themselves use only the Python standard library.

Tools that are not installed are **skipped**, not failed, so the same suite runs
on a minimal server and a full desktop. `--network` adds a full `./install.sh` on
a fresh checkout (new venv, minpac, plugins from GitHub). Without it, the editor
tests reuse the plugins already downloaded in `vim/pack`, if any.

### macOS

Runs as is with the system bash 3.2 and zsh. For full coverage:

```bash
brew install tmux neovim coreutils   # coreutils: gshred for lock.sh/unlock.sh
tests/run.sh
```

On macOS the shell tests start bash as a login shell (`~/.bash_profile`), like
Terminal does. The macOS-only install paths (`.bash_profile` + `.zshrc`) are also
tested on Linux.

### Linux distributions (Docker)

```bash
tests/docker/run.sh                       # all default images, 3 at a time
tests/docker/run.sh ubuntu:18.04 alpine   # only these
tests/docker/run.sh -j 6 -- -k tmux       # 6 at a time, only tmux tests
tests/docker/run.sh --offline             # skip the download tests
tests/docker/run.sh --engine podman
```

Each container installs the distro's own packages (`tests/docker/provision.sh`:
apt, dnf, pacman, apk, zypper), so every image tests different tool versions.
The default list covers the oldest supported versions (Ubuntu 18.04: Vim 8.0,
Neovim 0.2, tmux 2.6, zsh 5.4, gpg 2.2) and macOS's bash 3.2 (`bash:3.2`).
Output goes to `tests/docker/logs/<image>.log`:

```
ubuntu:18.04       PASS   212s  OK (skipped=2)
alpine:latest      PASS    95s  OK
```

## Files

| File | Tests |
|------|-------|
| `test_backup.py` | `--backup`, `--backup-list`, `--restore`: every managed file, links kept as links, restore undoes an install, safety backup, old backups |
| `test_dotsetup.py` | command line, `--status`, `--install` (links, user info, gitconfig, ssh config, shell rc files, idempotency), `./DotSetup` and `install.sh` |
| `test_vim.py` | Vim and Neovim start without errors, plugins load, `user.env` is read, persistent undo, mapping rules |
| `test_tmux.py` | config loads on this tmux version, key bindings, Vim-aware navigation, theme, true color |
| `test_shell.py` | interactive bash and zsh after install: user info, aliases, PATH, git prompt, nested shells, zsh completion |
| `test_tools.py` | ssh options (`ssh -G`), git config and aliases, `scripts/lock.sh` / `unlock.sh` round trip |
| `test_scripts.py` | the other scripts in `scripts/`; the two that create Linux users only run in the Docker containers (`DOT_TEST_SYSTEM=1` as root) |
| `helpers.py` | `Sandbox` (temporary HOME + repository copy) and base test classes |

## Writing tests

```python
from helpers import SandboxTestCase, InstalledTestCase, require

class MyTest(SandboxTestCase):          # fresh sandbox per test: self.sb
    def test_something(self):
        self.sb.write(".bashrc", "# mine\n")         # file under the sandbox HOME
        self.assertOk(self.sb.install())             # --skip-user --skip-plugins
        self.assertOk(self.sb.dotsetup("--backup"))  # any DotSetup.py arguments
        proc = self.sb.run(["bash", "-i", "-c", "alias"])
        self.assertIn("ll=", proc.out)               # stdout+stderr, no colors

@require("tmux")                        # skipped if tmux is not installed
class MyToolTest(InstalledTestCase):    # one installed sandbox per class: cls.sb
    ...
```

`self.sb.install(user=[...])` answers the install prompts (name, username,
company, email, editor). Use `self.sb.load_module()` to call DotSetup.py functions
directly, e.g. to pretend to be macOS.

When the installer starts creating or changing a new file, add it to
`managed_files()` in DotSetup.py (so it is backed up and restored) and to
`HOME_FILES` / `REPO_FILES` in `test_backup.py`.
