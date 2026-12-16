"""ssh, git and the gpg lock/unlock scripts with the installed configuration."""

from __future__ import annotations

import shutil
import subprocess
import unittest

from helpers import IS_MAC, InstalledTestCase, SandboxTestCase, have, require, tool_version


@require("ssh")
class SshTest(SandboxTestCase):

    def setUp(self):
        super().setUp()
        if (tool_version(["ssh", "-V"], r"OpenSSH_(\d+)\.(\d+)") or (0, 0)) < (6, 8):
            self.skipTest("ssh -G needs OpenSSH 6.8+")

    def effective(self, host: str) -> dict:
        """The options ssh would use for host, as `ssh -G` reports them."""
        proc = self.sb.run(["ssh", "-F", str(self.sb.home / ".ssh" / "config"), "-G", host])
        self.assertOk(proc)
        options = {}
        for line in proc.out.splitlines():
            key, _, value = line.partition(" ")
            options.setdefault(key, value)
        return options

    def test_multiplexing_applies_to_every_host(self):
        self.sb.write(".ssh/config", "Host example\n  HostName example.com\n")
        self.assertOk(self.sb.install())
        for host in ("example", "any.other.host"):
            options = self.effective(host)
            self.assertEqual(options["controlmaster"], "auto", host)
            self.assertEqual(options["controlpersist"], "600", host)  # 10m
            self.assertIn("/.ssh/controlmasters/", options["controlpath"], host)
        self.assertEqual(self.effective("example")["hostname"], "example.com", "the user's Host block still works")

    def test_users_own_setting_wins(self):
        self.sb.write(".ssh/config", "ControlMaster no\n")
        self.assertOk(self.sb.install())
        self.assertEqual(self.effective("example")["controlmaster"], "false")


@require("git")
class GitTest(InstalledTestCase):

    def git(self, *args: str, cwd=None) -> str:
        proc = self.sb.run(["git", *args], cwd=cwd)
        if proc.returncode != 0:
            self.fail(f"git {' '.join(args)}: {proc.out}")
        return proc.out.strip()

    def test_global_config_is_the_dotfiles_one(self):
        self.assertEqual(self.git("config", "--global", "user.name"), "Test O'Brien")
        self.assertEqual(self.git("config", "--global", "user.email"), "testo@acmecorp.net")
        self.assertEqual(self.git("config", "--global", "pull.ff"), "only")

    def test_aliases_work(self):
        repo = self.sb.root / "work"
        self.git("init", "-q", str(repo))
        self.assertIn("No commits yet", self.git("s", cwd=repo).replace("Initial commit", "No commits yet"))
        (repo / "a.txt").write_text("a\n")
        self.git("add", "a.txt", cwd=repo)
        self.git("commit", "-q", "-m", "first", cwd=repo)
        self.assertIn("first", self.git("logshort", cwd=repo))

    def test_default_branch(self):
        if (tool_version(["git", "--version"]) or (0, 0)) < (2, 28):
            self.skipTest("init.defaultBranch needs git 2.28+")
        repo = self.sb.root / "branch"
        self.git("init", "-q", str(repo))
        self.assertEqual(self.git("symbolic-ref", "HEAD", cwd=repo), "refs/heads/main")


@require("gpg", "tar", "xz")
class LockScriptsTest(SandboxTestCase):
    """scripts/lock.sh and unlock.sh round trip with a passphrase (non-interactive)."""

    def setUp(self):
        super().setUp()
        if not have("gshred" if IS_MAC else "shred"):
            self.skipTest("shred missing (macOS: brew install coreutils)")
        self.secure = self.sb.root / "secure"
        self.secure.mkdir()
        (self.secure / "keys.txt").write_text("secret key material\n")
        (self.secure / "sub").mkdir()
        (self.secure / "sub" / "note.txt").write_text("nested\n")
        self.addCleanup(lambda: subprocess.run(["gpgconf", "--kill", "gpg-agent"], env=self.sb.env(),
                                               capture_output=True) if have("gpgconf") else None)

    def script(self, name: str, *args: str):
        return self.sb.run(["bash", str(self.sb.repo / "scripts" / name), "-d", str(self.secure), *args],
                           env=self.sb.env(DOT_FILES=str(self.sb.repo)))

    def test_lock_then_unlock(self):
        proc = self.script("lock.sh", "correct horse")
        self.assertOk(proc)
        locked = list(self.secure.glob("secure.*.tar.xz.gpg"))
        self.assertEqual(len(locked), 1, proc.out)
        self.assertEqual(list(self.secure.glob("*.tar.xz")), [], "plain archive was shredded")
        self.assertNotIn(b"secret key material", locked[0].read_bytes())

        shutil.rmtree(self.secure / "sub")
        (self.secure / "keys.txt").unlink()
        proc = self.script("unlock.sh", "correct horse")
        self.assertOk(proc)
        self.assertEqual((self.secure / "keys.txt").read_text(), "secret key material\n")
        self.assertEqual((self.secure / "sub" / "note.txt").read_text(), "nested\n")

    def test_wrong_passphrase_fails(self):
        self.assertOk(self.script("lock.sh", "correct horse"))
        (self.secure / "keys.txt").unlink()
        proc = self.script("unlock.sh", "wrong")
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.secure / "keys.txt").exists())

    def test_relock_keeps_only_the_newest(self):
        self.assertOk(self.script("lock.sh", "pw"))
        self.assertOk(self.script("lock.sh", "pw"))
        self.assertEqual(len(list(self.secure.glob("secure.*.tar.xz.gpg"))), 1)


if __name__ == "__main__":
    unittest.main()
