"""DotSetup.py command line, --status and --install."""

from __future__ import annotations

import contextlib
import io
import os
import re
import stat
import subprocess
import sys
import unittest

from helpers import NETWORK, REPO, SandboxTestCase, have, require, require_network

APOSTROPHE_USER = ["Test O'Brien", "", "Acme Corp", "", ""]


def settings_version() -> str:
    m = re.search(r'^\s*"version": "([^"]+)"', (REPO / "DotSetup.py").read_text(), re.MULTILINE)
    assert m
    return m.group(1)


class CommandLineTest(SandboxTestCase):

    def test_no_arguments_prints_help(self):
        proc = self.sb.dotsetup()
        self.assertOk(proc)
        self.assertIn("usage:", proc.out)
        self.assertEqual(list(self.sb.home.iterdir()), [], "help must not change anything")

    def test_actions_are_mutually_exclusive(self):
        proc = self.sb.dotsetup("--status", "--backup")
        self.assertEqual(proc.returncode, 2)

    def test_unknown_option(self):
        self.assertEqual(self.sb.dotsetup("--bogus").returncode, 2)

    def test_skip_plugins_alone_does_not_install(self):
        self.assertOk(self.sb.dotsetup("--skip-plugins"))
        self.assertFalse((self.sb.home / ".vimrc").exists())


class StatusTest(SandboxTestCase):

    def test_shows_version_and_locations(self):
        proc = self.sb.dotsetup("--status")
        self.assertOk(proc)
        self.assertNoTraceback(proc)
        self.assertRegex(proc.out, rf"Version\s*:\s*{re.escape(settings_version())}")
        self.assertIn(f"Dotfiles :  {self.sb.repo}", proc.out)
        self.assertIn(f"Home     :  {self.sb.home}", proc.out)
        for row in ("Python", "Git", "Vim", "NeoVim", "Tmux", "SSH", "GPG"):
            self.assertRegex(proc.out, rf"{row}\s*:", f"no {row} row")

    def test_dot_files_check(self):
        out = self.sb.dotsetup("--status").out
        self.assertRegex(out, r"✗ DOT_FILES:\s+not set")
        out = self.sb.dotsetup("--status", DOT_FILES=str(self.sb.repo)).out
        self.assertRegex(out, rf"✓ DOT_FILES:\s+{re.escape(str(self.sb.repo))}")
        out = self.sb.dotsetup("--status", DOT_FILES="/somewhere/else").out
        self.assertIn("! Expected", out)

    def test_user_line(self):
        self.assertIn("not set", re.search(r"User\s*:.*", self.sb.dotsetup("--status").out).group(0))
        self.assertOk(self.sb.install(user=APOSTROPHE_USER))
        self.assertIn("Test O'Brien", self.sb.dotsetup("--status").out)

    def test_version_marks(self):
        module, cleanup = self.sb.load_module()
        self.addCleanup(cleanup)
        module.SYSTEM.shell = "zsh"
        module.SYSTEM.version.update({
            "shell": "5.9", "python": "3.9.6", "git": None, "vim": "7.4",
            "nvim": None, "tmux": "next-3.6", "ssh": "9.6p1", "gpg": "garbage",
        })
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            module.display_system_data()
        out = re.sub(r"\x1b\[[0-9;]*m", "", buf.getvalue())
        self.assertRegex(out, r"✓ zsh\s*:\s*5\.9")
        self.assertRegex(out, r"! Python\s*:\s*3\.9\.6\s*! Recommended")
        self.assertRegex(out, r"✗ Git\s*:\s*Not found ! Required")
        self.assertRegex(out, r"✗ Vim\s*:\s*7\.4\s*! Unsupported")
        self.assertRegex(out, r"- NeoVim\s*:\s*not installed \(optional\)")
        self.assertRegex(out, r"✓ Tmux\s*:\s*3\.6")  # "next-3.6" is read as 3.6
        self.assertRegex(out, r"✓ SSH\s*:\s*9\.6")  # "9.6p1"
        self.assertRegex(out, r"\? GPG\s*:.*Unknown version format")
        # Every line of the box has the same width
        widths = {len(line) for line in out.splitlines() if line.startswith("║")}
        self.assertEqual(len(widths), 1, out)

    def test_versions_settings_are_consistent(self):
        module, cleanup = self.sb.load_module()
        self.addCleanup(cleanup)
        from packaging.version import parse
        for tool, spec in module.SETTINGS["versions"].items():
            self.assertLessEqual(parse(spec["minimum"]), parse(spec["recommended"]), tool)
        # The Python minimum is enforced by the DotSetup wrapper too
        wrapper = (REPO / "DotSetup").read_text()
        major, minor = module.SETTINGS["versions"]["python"]["minimum"].split(".")
        self.assertIn(f"sys.version_info >= ({major}, {minor})", wrapper)


class InstallTest(SandboxTestCase):

    def test_creates_links(self):
        proc = self.sb.install()
        self.assertOk(proc)
        self.assertNoTraceback(proc)
        home, repo = self.sb.home, self.sb.repo
        links = {
            "dotfiles": repo,
            ".vim": repo / "vim",
            ".vimrc": repo / "vim" / "vimrc",
            ".tmux.conf": repo / "tmux" / "tmux.conf",
            ".config/nvim/init.vim": repo / "nvim" / "init.vim",
            ".gitconfig": repo / "git" / "gitconfig",
        }
        for rel, target in links.items():
            path = home / rel
            self.assertTrue(path.is_symlink(), f"~/{rel} is not a link")
            self.assertEqual(path.resolve(), target.resolve(), f"~/{rel}")
        self.assertIn("Final Steps", proc.out)

    def test_install_twice_changes_nothing_more(self):
        self.assertOk(self.sb.install())
        first = self.sb.snapshot([".bashrc", ".ssh/config", ".vimrc", ".gitconfig"])
        self.assertOk(self.sb.install())
        self.assertEqual(self.sb.snapshot([".bashrc", ".ssh/config", ".vimrc", ".gitconfig"]), first)
        bashrc = self.sb.read(".bashrc")
        self.assertEqual(bashrc.count("export DOT_FILES="), 1)
        self.assertEqual(bashrc.count("source $DOT_FILES/shell/autorun.sh"), 1)
        self.assertEqual(self.sb.read(".ssh/config").count("ControlMaster"), 1)
        self.assertEqual(len(self.sb.backups()), 2, "one backup per install")

    def test_user_answers_are_saved(self):
        self.assertOk(self.sb.install(user=APOSTROPHE_USER))
        values = self.sb.run(["bash", "-c",
                              f". '{self.sb.repo}/user.env'; printf '%s|' \"$DOT_USER_NAME\" "
                              "\"$DOT_USER_USER\" \"$DOT_USER_COMPANY\" \"$DOT_USER_EMAIL\" \"$DOT_USER_EDITOR\""]).out
        self.assertEqual(values, "Test O'Brien|to'brien|Acme Corp|testo@acmecorp.net|vim|")
        gitconfig = str(self.sb.repo / "git" / "gitconfig")
        get = lambda key: self.sb.run(["git", "config", "--file", gitconfig, key]).out.strip()
        self.assertEqual(get("user.name"), "Test O'Brien")
        self.assertEqual(get("user.email"), "testo@acmecorp.net")
        self.assertEqual(get("core.editor"), "vim")

    def test_empty_name_aborts_before_changing_anything(self):
        proc = self.sb.install(user=[""])
        self.assertEqual(proc.returncode, 1)
        self.assertIn("Must enter a name", proc.out)
        self.assertEqual(self.sb.backups(), [])
        self.assertFalse((self.sb.home / ".vimrc").exists())

    def test_skip_user_keeps_git_identity(self):
        self.assertOk(self.sb.install(user=APOSTROPHE_USER))
        self.assertOk(self.sb.install())
        gitconfig = str(self.sb.repo / "git" / "gitconfig")
        self.assertEqual(self.sb.run(["git", "config", "--file", gitconfig, "user.name"]).out.strip(), "Test O'Brien")

    def test_skip_user_migrates_legacy_user_vim(self):
        (self.sb.repo / "vim" / "user.vim").write_text(
            "let g:_NAME_ = 'Ann O''Neil'\nlet g:_EMAIL_ = 'ann@example.com'\nlet g:_VIM_ = 'nvim'\n")
        self.assertOk(self.sb.install())
        self.assertFalse((self.sb.repo / "vim" / "user.vim").exists())
        env = (self.sb.repo / "user.env").read_text()
        self.assertIn("DOT_USER_NAME='Ann O'\\''Neil'", env)
        self.assertIn("DOT_USER_EDITOR='nvim'", env)
        self.assertTrue((self.sb.backups()[0] / "user.vim").is_file(), "user.vim was not backed up")

    def test_existing_gitconfig_file_is_edited_in_place(self):
        original = ('[include]\n\tpath = ~/.gitconfig.local\n[url "git@github.com:"]\n'
                    '\tinsteadOf = https://github.com/\n[credential]\n\thelper = store\n')
        self.sb.write(".gitconfig", original)
        self.assertOk(self.sb.install(user=APOSTROPHE_USER))
        path = self.sb.home / ".gitconfig"
        self.assertFalse(path.is_symlink(), "the user's own ~/.gitconfig must not be replaced")
        get = lambda key: self.sb.run(["git", "config", "--file", str(path), key]).out.strip()
        self.assertEqual(get("include.path"), "~/.gitconfig.local")
        self.assertEqual(get("url.git@github.com:.insteadof"), "https://github.com/")
        self.assertEqual(get("credential.helper"), "store", "an existing credential helper is kept")
        self.assertEqual(get("alias.s"), "status")
        self.assertEqual(get("pull.ff"), "only")
        self.assertEqual(get("user.name"), "Test O'Brien")

    def test_ssh_options_are_added_before_host_blocks(self):
        self.sb.write(".ssh/config", "Host example\n  HostName example.com\n  User me\n")
        self.assertOk(self.sb.install())
        text = self.sb.read(".ssh/config")
        self.assertLess(text.index("ControlMaster"), text.index("Host example"),
                        "global options after a Host block only apply to that host")
        self.assertIn("  HostName example.com\n  User me\n", text)

    def test_ssh_partial_settings_are_completed_not_duplicated(self):
        self.sb.write(".ssh/config", "controlmaster no\n")
        self.assertOk(self.sb.install())
        text = self.sb.read(".ssh/config")
        options = [line.split()[0].lower() for line in text.splitlines() if line.strip() and not line.startswith("#")]
        self.assertEqual(options.count("controlmaster"), 1, "the user's own value is kept")
        self.assertIn("controlmaster no", text)
        self.assertIn("ControlPersist 10m", text)

    def test_fresh_home_ssh_permissions(self):
        self.assertOk(self.sb.install())
        mode = lambda rel: stat.S_IMODE((self.sb.home / rel).stat().st_mode)
        self.assertEqual(mode(".ssh"), 0o700)
        self.assertEqual(mode(".ssh/controlmasters"), 0o700)
        self.assertEqual(mode(".ssh/config"), 0o600)

    def test_dotfiles_link_follows_a_moved_checkout(self):
        (self.sb.home / "dotfiles").symlink_to(self.sb.root / "old-location")
        self.assertOk(self.sb.install())
        self.assertEqual((self.sb.home / "dotfiles").resolve(), self.sb.repo)

    def test_dotfiles_name_taken_by_a_file_aborts(self):
        self.sb.write("dotfiles", "not a directory\n")
        proc = self.sb.install()
        self.assertEqual(proc.returncode, 1)
        self.assertIn("exists but is not a directory or symlink", proc.out)
        self.assertEqual(self.sb.read("dotfiles"), "not a directory\n")

    def test_real_vim_directory_is_backed_up_then_linked(self):
        self.sb.write(".vim/plugin/mine.vim", "\" mine\n")
        self.assertOk(self.sb.install())
        self.assertTrue((self.sb.home / ".vim").is_symlink())
        self.assertTrue((self.sb.backups()[0] / ".vim" / "plugin" / "mine.vim").is_file())


class ShellRcTest(SandboxTestCase):

    def test_bashrc_dot_files_line_is_updated_in_place(self):
        self.sb.write(".bashrc", "# top\nexport DOT_FILES=/old/path\nsource $DOT_FILES/shell/autorun.sh\n# end")
        self.assertOk(self.sb.install())
        lines = self.sb.read(".bashrc").splitlines()
        self.assertEqual(lines[:3], ["# top", f"export DOT_FILES={self.sb.repo}", "source $DOT_FILES/shell/autorun.sh"])
        self.assertIn("# end", lines, "a last line without newline is kept")
        self.assertEqual(sum(line.startswith("export DOT_FILES=") for line in lines), 1)

    @unittest.skipIf(sys.platform == "darwin", "Linux rc file selection")
    def test_bash_login_shell_gets_a_bashrc(self):
        self.assertOk(self.sb.install())
        self.assertIn("source $DOT_FILES/shell/autorun.sh", self.sb.read(".bashrc"))
        self.assertFalse((self.sb.home / ".zshrc").exists())

    @unittest.skipIf(sys.platform == "darwin", "Linux rc file selection")
    def test_zsh_login_shell_gets_a_zshrc(self):
        self.assertOk(self.sb.install(SHELL="/bin/zsh"))
        self.assertIn("source $DOT_FILES/shell/autorun.sh", self.sb.read(".zshrc"))
        self.assertFalse((self.sb.home / ".bashrc").exists())

    def test_macos_writes_bash_profile_and_zshrc(self):
        module, cleanup = self.sb.load_module()
        self.addCleanup(cleanup)
        module.SYSTEM.os_kind = "Darwin"
        with contextlib.redirect_stdout(io.StringIO()):
            module.export_dot_files()
        for rel in (".bash_profile", ".zshrc"):
            self.assertIn(f"export DOT_FILES={self.sb.repo}", self.sb.read(rel))
            self.assertIn("source $DOT_FILES/shell/autorun.sh", self.sb.read(rel))


class WrapperTest(SandboxTestCase):
    """The ./DotSetup venv wrapper and ./install.sh."""

    def link_existing_venv(self) -> None:
        """
        Reuse the checkout's .venv (no download). Only when it is healthy and up to
        date: the wrapper would otherwise rebuild it, i.e. change the real venv.
        """
        venv = REPO / ".venv"
        stamp = venv / ".requirements.installed"
        python3 = subprocess.run([os.environ.get("DOTSETUP_PYTHON", "python3"), "-c", "import sys; print(sys.version_info[:2])"],
                                 capture_output=True, text=True).stdout
        venv_py = subprocess.run([str(venv / "bin" / "python"), "-c", "import sys; print(sys.version_info[:2])"],
                                 capture_output=True, text=True).stdout if (venv / "bin" / "python").exists() else None
        if not (stamp.is_file() and stamp.read_bytes() == (REPO / "requirements.txt").read_bytes()
                and venv_py and venv_py == python3):
            self.skipTest("no up-to-date .venv to reuse (run ./DotSetup once, or DOT_TEST_NETWORK=1)")
        (self.sb.repo / ".venv").symlink_to(venv)

    def test_passes_arguments_and_exit_code(self):
        self.link_existing_venv()
        proc = self.sb.run([str(self.sb.repo / "DotSetup"), "--status"])
        self.assertOk(proc)
        self.assertIn("VERSIONS", proc.out)
        self.assertEqual(self.sb.run([str(self.sb.repo / "DotSetup"), "--bogus"]).returncode, 2)

    def test_runs_through_a_symlink_from_elsewhere(self):
        self.link_existing_venv()
        link = self.sb.home / "bin" / "dotsetup"
        link.parent.mkdir()
        link.symlink_to(self.sb.repo / "DotSetup")
        proc = self.sb.run([str(link), "--status"], cwd=self.sb.root)
        self.assertOk(proc)
        self.assertIn(f"Dotfiles :  {self.sb.repo}", proc.out)

    def test_install_sh_passes_arguments(self):
        self.link_existing_venv()
        proc = self.sb.run([str(self.sb.repo / "install.sh"), "--backup-list"])
        self.assertOk(proc)
        self.assertIn("No backups found", proc.out)

    @require_network()
    def test_creates_venv_and_installs(self):
        """Full ./install.sh on a fresh checkout: venv, packaging, minpac and plugins."""
        proc = self.sb.run([str(self.sb.repo / "install.sh")], timeout=900)
        self.assertOk(proc)
        self.assertTrue((self.sb.repo / ".venv" / "bin" / "python").exists())
        self.assertIn("Plugins installed", proc.out)
        start = self.sb.repo / "vim" / "pack" / "minpac" / "start"
        self.assertTrue((start / "jvim" / "plugin").is_dir())
        shallow = lambda d: self.sb.run(["git", "-C", str(d), "rev-parse", "--is-shallow-repository"]).out.strip()
        self.assertEqual(shallow(start / "jvim"), "false", "jvim is a full clone (so it can be pushed)")
        self.assertEqual(shallow(start / "gruvbox"), "true")
        self.assertTrue(list(start.glob("*/doc/tags")), "help tags were generated")
        # A second run reuses the venv
        proc = self.sb.run([str(self.sb.repo / "DotSetup"), "--status"])
        self.assertOk(proc)
        self.assertNotIn("Creating virtualenv", proc.out)


if __name__ == "__main__":
    unittest.main()
