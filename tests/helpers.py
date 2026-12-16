"""
Shared helpers for the dotfiles test suite (Python standard library only).

Every test runs in a Sandbox: a temporary HOME plus a private copy of this
repository, so tests never read or change the real home directory or checkout.

Environment variables:
    DOT_TEST_NETWORK=1   also run tests that download (minpac, vim plugins, fresh venv)
    DOT_TEST_KEEP=1      keep sandbox directories after the tests (paths are printed)
"""

from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Dict, List, Optional, Sequence

REPO = Path(__file__).resolve().parent.parent
NETWORK = os.environ.get("DOT_TEST_NETWORK") == "1"
KEEP = os.environ.get("DOT_TEST_KEEP") == "1"
IS_MAC = sys.platform == "darwin"

# Never copied into a sandbox: VCS data, venvs, user data, backups, secrets.
# vim/pack (downloaded plugins) is copied only when a test asks for plugins.
_SKIP_TOP = {".git", ".venv", "venv", "backup", "secure", "user.env"}
_SKIP_ANY = {"__pycache__", ".pytest_cache"}
_SKIP_REL = {"vim/pack", "vim/user.vim", "git/gitconfig", "vim/.netrwhist"}

# Variables from the developer's own shell that would leak into the tests
_ENV_DROP_PREFIXES = ("DOT_", "_DOT_", "TMUX", "XDG_", "VIRTUAL_ENV", "GIT_", "NVIM", "GNUPG")
_ENV_DROP = {"MYVIMRC", "VIMINIT", "VIM", "VIMRUNTIME", "ZDOTDIR", "BASH_ENV", "ENV", "PROMPT_COMMAND", "PS1"}

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def strip_ansi(text: str) -> str:
    return ANSI.sub("", text)


def have(tool: str) -> bool:
    return shutil.which(tool) is not None


def require(*tools: str):
    """Skip a test (or class) unless every tool is installed."""
    missing = [t for t in tools if not have(t)]
    return unittest.skipIf(bool(missing), f"not installed: {', '.join(missing)}")


def require_network():
    return unittest.skipUnless(NETWORK, "needs network: set DOT_TEST_NETWORK=1")


def tool_version(cmd: Sequence[str], pattern: str = r"(\d+)\.(\d+)") -> Optional[tuple]:
    """(major, minor) from a tool's version output, or None."""
    try:
        out = subprocess.run(list(cmd), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(pattern, out.stdout + out.stderr)
    return (int(m.group(1)), int(m.group(2))) if m else None


def _ignore(src: str, names: List[str]) -> List[str]:
    rel_dir = Path(src).resolve().relative_to(REPO)
    skipped = []
    for name in names:
        rel = (rel_dir / name).as_posix()
        if name in _SKIP_ANY or rel in _SKIP_REL or (rel_dir == Path(".") and name in _SKIP_TOP):
            skipped.append(name)
    return skipped


class Sandbox:
    """
    A throwaway HOME and repository copy.

        root/home              -> $HOME
        root/src/dotfiles      -> repository copy (DotSetup.py's script_dir)

    The copy lives outside HOME on purpose, so the installer has to create the
    ~/dotfiles link like it does for a checkout anywhere else.
    """

    def __init__(self, plugins: bool = False, shell: Optional[str] = None):
        self.root = Path(tempfile.mkdtemp(prefix="dottest.")).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.repo = self.root / "src" / "dotfiles"
        shutil.copytree(REPO, self.repo, ignore=_ignore, symlinks=True)
        # $SHELL must exist: Vim runs system() through it (some images have
        # bash in /usr/local/bin only)
        self.shell = shell or shutil.which("bash") or "/bin/bash"
        if plugins:
            self.copy_plugins()

    # ----------------------------------------------------------------- setup
    def copy_plugins(self) -> bool:
        """Copy the developer's installed vim plugins, if any. True if copied."""
        src = REPO / "vim" / "pack"
        if not (src / "minpac" / "start").is_dir():
            return False
        dest = self.repo / "vim" / "pack"
        if not dest.exists():
            shutil.copytree(src, dest, symlinks=True)
        return True

    def cleanup(self) -> None:
        if KEEP:
            print(f"\n  kept sandbox: {self.root}", file=sys.stderr)
            return
        shutil.rmtree(self.root, ignore_errors=True)

    def env(self, **extra: str) -> Dict[str, str]:
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(_ENV_DROP_PREFIXES) and k not in _ENV_DROP
        }
        env.update(
            HOME=str(self.home),
            SHELL=self.shell,
            TERM=os.environ.get("TERM", "xterm-256color") or "xterm-256color",
            GIT_CONFIG_NOSYSTEM="1",
            GNUPGHOME=str(self.home / ".gnupg"),
            LANG=os.environ.get("LANG", "C.UTF-8") or "C.UTF-8",
            PYTHONIOENCODING="utf-8",
            TMUX_TMPDIR=str(self.root),
        )
        env.update(extra)
        return env

    # ------------------------------------------------------------- running
    def run(self, cmd: Sequence[str], input: Optional[str] = None, timeout: int = 120,
            cwd: Optional[Path] = None, env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
        """Run a command in the sandbox; stdout and stderr are combined in .out (ANSI stripped)."""
        proc = subprocess.run(
            list(cmd),
            input=input,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=None if input is not None else subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            cwd=str(cwd or self.home),
            env=env or self.env(),
        )
        proc.out = strip_ansi(proc.stdout)  # type: ignore[attr-defined]
        return proc

    def dotsetup(self, *args: str, input: Optional[str] = None, timeout: int = 600, **env: str) -> subprocess.CompletedProcess:
        """Run the sandbox's DotSetup.py with the test runner's Python (which has `packaging`)."""
        return self.run([sys.executable, str(self.repo / "DotSetup.py"), *args],
                        input=input, timeout=timeout, env=self.env(**env))

    def install(self, user: Optional[Sequence[str]] = None, plugins: bool = False, **env: str) -> subprocess.CompletedProcess:
        """
        Run --install. user: answers to the prompts (name, username, company,
        email, editor) or None for --skip-user.
        """
        args = ["--install"] if user is not None else ["--skip-user"]
        if not plugins:
            args.append("--skip-plugins")
        answers = "\n".join(user) + "\n" if user is not None else None
        return self.dotsetup(*args, input=answers, **env)

    # ------------------------------------------------------------- helpers
    def backups(self) -> List[Path]:
        base = self.repo / "backup"
        return sorted(d for d in base.iterdir() if d.is_dir()) if base.is_dir() else []

    def write(self, rel: str, text: str) -> Path:
        """Write a file relative to HOME (creating parents)."""
        path = self.home / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def read(self, rel: str) -> str:
        return (self.home / rel).read_text(encoding="utf-8")

    def snapshot(self, rels: Sequence[str]) -> Dict[str, object]:
        """Comparable state of paths under HOME: link target, file text, dir listing or None."""
        state: Dict[str, object] = {}
        for rel in rels:
            p = self.home / rel
            if p.is_symlink():
                state[rel] = ("link", os.readlink(p))
            elif p.is_file():
                state[rel] = ("file", p.read_text(encoding="utf-8", errors="replace"))
            elif p.is_dir():
                state[rel] = ("dir", sorted(x.relative_to(p).as_posix() for x in p.rglob("*")))
            else:
                state[rel] = None
        return state

    def load_module(self):
        """
        Import the sandbox's DotSetup.py in-process with HOME pointing at the
        sandbox (for tests that need to patch internals). Restore os.environ
        with the returned cleanup().
        """
        saved_env = dict(os.environ)
        saved_argv = list(sys.argv)
        os.environ.clear()
        os.environ.update(self.env())
        sys.argv = [str(self.repo / "DotSetup.py")]
        spec = importlib.util.spec_from_file_location(f"dotsetup_{id(self)}", self.repo / "DotSetup.py")
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        sys.modules[spec.name] = module  # dataclasses look the module up by name
        spec.loader.exec_module(module)
        module.collect_system_data()

        def cleanup():
            sys.modules.pop(spec.name, None)
            os.environ.clear()
            os.environ.update(saved_env)
            sys.argv = saved_argv

        return module, cleanup


class SandboxTestCase(unittest.TestCase):
    """A fresh Sandbox per test as self.sb."""

    plugins = False
    shell: Optional[str] = None  # login shell ($SHELL): default bash from PATH

    def setUp(self) -> None:
        self.sb = Sandbox(plugins=self.plugins, shell=self.shell)
        self.addCleanup(self.sb.cleanup)

    def assertOk(self, proc: subprocess.CompletedProcess, msg: str = "") -> None:
        if proc.returncode != 0:
            self.fail(f"{msg or proc.args!r} exited {proc.returncode}:\n{proc.out[-4000:]}")

    def assertNoTraceback(self, proc: subprocess.CompletedProcess) -> None:
        self.assertNotIn("Traceback", proc.out, proc.out[-4000:])


class InstalledTestCase(unittest.TestCase):
    """
    One installed Sandbox shared by every test in the class (as cls.sb), for
    read-only checks of the installed configuration (vim, tmux, shells...).
    """

    plugins = False
    shell: Optional[str] = None  # login shell ($SHELL): default bash from PATH
    sb: Sandbox

    @classmethod
    def setUpClass(cls) -> None:
        cls.sb = Sandbox(shell=cls.shell)
        # Plugins: reuse the developer's downloaded ones, else download if allowed
        copied = cls.plugins and cls.sb.copy_plugins()
        download = cls.plugins and not copied and NETWORK
        proc = cls.sb.install(user=["Test O'Brien", "", "Acme Corp", "", "vim"], plugins=download)
        if proc.returncode != 0:
            cls.sb.cleanup()
            raise RuntimeError(f"install failed in setUpClass:\n{strip_ansi(proc.stdout)[-4000:]}")
        start = cls.sb.repo / "vim" / "pack" / "minpac" / "start"
        cls.plugins_installed = start.is_dir() and any(start.iterdir())

    @classmethod
    def tearDownClass(cls) -> None:
        cls.sb.cleanup()
