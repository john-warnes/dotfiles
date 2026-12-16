"""--backup, --backup-list and --restore."""

from __future__ import annotations

import contextlib
import io
import os
import stat
import unittest

from helpers import SandboxTestCase

# Everything under HOME the installer may create or change
HOME_FILES = [
    "dotfiles", ".vim", ".vimrc", ".tmux.conf", ".gitconfig",
    ".config/nvim/init.vim", ".ssh/config", ".bashrc", ".bash_profile", ".zshrc",
]
# Everything in the repository the installer writes (gitignored user data)
REPO_FILES = ["user.env", "vim/user.vim", "git/gitconfig"]


class BackupTest(SandboxTestCase):

    def populate(self) -> None:
        """A home where every managed path exists, in each of its forms."""
        sb = self.sb
        sb.write(".bashrc", "# my bashrc\nalias ll='ls -l'\n")
        sb.write(".bash_profile", "# my bash_profile\n")
        sb.write(".zshrc", "# my zshrc\n")
        sb.write(".vimrc", "set number\n")
        sb.write(".vim/colors/mine.vim", "\" colors\n")
        (sb.home / ".vim" / "dangling").symlink_to("/nonexistent/target")
        sb.write(".tmux.conf", "set -g mouse on\n")
        sb.write(".gitconfig", "[user]\n\tname = Old Name\n")
        sb.write(".config/nvim/init.vim", "set relativenumber\n")
        sb.write(".ssh/config", "Host example\n  HostName example.com\n")
        (sb.home / "dotfiles").symlink_to(sb.root / "elsewhere")
        (sb.repo / "user.env").write_text("DOT_USER_NAME='Old Name'\n")
        (sb.repo / "vim" / "user.vim").write_text("let g:_NAME_ = 'Old Name'\n")
        (sb.repo / "git" / "gitconfig").write_text("[user]\n\tname = Old Name\n")

    def manifest(self, backup):
        return {
            line.split(" ", 2)[1]: line.split(" ", 2)[0]
            for line in (backup / "MANIFEST.txt").read_text().splitlines()
            if not line.startswith("#")
        }

    def test_backup_saves_every_managed_file(self):
        self.populate()
        proc = self.sb.dotsetup("--backup")
        self.assertOk(proc)
        [backup] = self.sb.backups()
        expected = {
            "dotfiles", ".vim", ".vimrc", ".tmux.conf", ".gitconfig", "init.vim", "ssh_config",
            ".bashrc", ".bash_profile", ".zshrc", "user.env", "user.vim", "gitconfig",
        }
        saved = {p.name for p in backup.iterdir()} - {"MANIFEST.txt"}
        self.assertEqual(saved, expected)
        self.assertEqual(set(self.manifest(backup).values()), {"saved"})
        self.assertEqual((backup / "ssh_config").read_text(), self.sb.read(".ssh/config"))
        self.assertEqual((backup / ".bashrc").read_text(), self.sb.read(".bashrc"))
        # Links are recorded as links, also inside copied directories
        self.assertTrue((backup / "dotfiles").is_symlink())
        self.assertEqual(os.readlink(backup / ".vim" / "dangling"), "/nonexistent/target")

    def test_backup_records_symlinks_without_following_them(self):
        self.assertOk(self.sb.install())
        self.assertOk(self.sb.dotsetup("--backup"))
        backup = self.sb.backups()[-1]
        # Saved as links: following ~/.vim would copy the whole vim directory
        for name in (".vim", ".vimrc", ".tmux.conf", ".gitconfig", "init.vim", "dotfiles"):
            self.assertTrue((backup / name).is_symlink(), f"{name} should be saved as a link")

    def test_manifest_records_absent_files(self):
        proc = self.sb.dotsetup("--backup")
        self.assertOk(proc)
        states = self.manifest(self.sb.backups()[-1])
        self.assertEqual(states[".vimrc"], "absent")
        self.assertEqual(states["ssh_config"], "absent")
        self.assertEqual(states["user.env"], "absent")

    def test_backup_directory_is_private(self):
        self.sb.write(".ssh/config", "Host x\n")
        self.assertOk(self.sb.dotsetup("--backup"))
        backup = self.sb.backups()[-1]
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(backup.parent.stat().st_mode), 0o700)

    def test_backups_in_the_same_second_do_not_collide(self):
        module, cleanup = self.sb.load_module()
        self.addCleanup(cleanup)
        with contextlib.redirect_stdout(io.StringIO()):
            first = module.backup_all()
            second = module.backup_all()
        self.assertNotEqual(first, second)
        self.assertEqual(len(self.sb.backups()), 2)

    def test_real_dotfiles_directory_is_never_copied_or_removed(self):
        real = self.sb.home / "dotfiles"
        real.mkdir()
        (real / "keep.txt").write_text("keep")
        self.assertOk(self.sb.dotsetup("--backup"))
        backup = self.sb.backups()[-1]
        self.assertFalse((backup / "dotfiles").exists())
        self.assertEqual(self.manifest(backup)["dotfiles"], "skipped")
        self.assertOk(self.sb.dotsetup("--restore", "1"))
        self.assertEqual((real / "keep.txt").read_text(), "keep")

    def test_backup_list(self):
        proc = self.sb.dotsetup("--backup-list")
        self.assertOk(proc)
        self.assertIn("No backups found", proc.out)
        self.populate()
        self.sb.dotsetup("--backup")
        proc = self.sb.dotsetup("--backup-list")
        self.assertIn("1:", proc.out)
        self.assertIn("(13 items)", proc.out)  # MANIFEST.txt is not counted
        self.assertIn("Total backups: 1", proc.out)


class RestoreTest(SandboxTestCase):

    def test_restore_undoes_an_install(self):
        """Install over a customised home, then restore the backup the install made."""
        sb = self.sb
        sb.write(".bashrc", "# my bashrc\n")
        sb.write(".vimrc", "set number\n")
        sb.write(".vim/colors/mine.vim", "\" mine\n")
        sb.write(".tmux.conf", "set -g mouse on\n")
        sb.write(".gitconfig", "[user]\n\tname = Old Name\n\temail = old@example.com\n")
        sb.write(".ssh/config", "Host example\n  HostName example.com\n")
        (sb.repo / "user.env").write_text("DOT_USER_NAME='Old Name'\n")
        before = sb.snapshot(HOME_FILES)
        repo_before = {r: (sb.repo / r).read_text() if (sb.repo / r).exists() else None for r in REPO_FILES}

        proc = sb.install(user=["New Name", "", "", "new@example.com", ""])
        self.assertOk(proc)
        self.assertNotEqual(sb.snapshot(HOME_FILES), before, "install changed nothing?")

        proc = sb.dotsetup("--restore", "1")
        self.assertOk(proc)
        self.assertNoTraceback(proc)
        self.assertEqual(sb.snapshot(HOME_FILES), before)
        repo_after = {r: (sb.repo / r).read_text() if (sb.repo / r).exists() else None for r in REPO_FILES}
        self.assertEqual(repo_after, repo_before)
        # The repository's own vim directory survives replacing the ~/.vim link
        self.assertTrue((sb.repo / "vim" / "vimrc").is_file())

    def test_restore_on_fresh_home_removes_what_install_created(self):
        sb = self.sb
        self.assertOk(sb.install())
        self.assertTrue((sb.home / ".vimrc").is_symlink())
        self.assertOk(sb.dotsetup("--restore", "1"))
        for rel in HOME_FILES:
            p = sb.home / rel
            self.assertFalse(p.exists() or p.is_symlink(), f"{rel} should be gone after restore")
        self.assertTrue((sb.repo / "vim" / "vimrc").is_file())

    def test_restore_makes_a_safety_backup_that_can_be_restored(self):
        sb = self.sb
        self.assertOk(sb.install())
        installed = sb.snapshot(HOME_FILES)
        self.assertOk(sb.dotsetup("--restore", "1"))
        backups = sb.backups()
        self.assertEqual(len(backups), 2)
        self.assertOk(sb.dotsetup("--restore", "2"))  # undo the restore
        self.assertEqual(sb.snapshot(HOME_FILES), installed)

    def test_restore_old_backup_without_manifest(self):
        """Backups from DotSetup < 4.5 have no MANIFEST.txt: restore what is there, remove nothing."""
        sb = self.sb
        old = sb.repo / "backup" / "20250101_120000"
        old.mkdir(parents=True)
        (old / ".bashrc").write_text("# old bashrc\n")
        (old / ".vimrc").symlink_to("/old/vimrc")
        sb.write(".tmux.conf", "# current\n")
        proc = sb.dotsetup("--restore", "1")
        self.assertOk(proc)
        self.assertEqual(sb.read(".bashrc"), "# old bashrc\n")
        self.assertEqual(os.readlink(sb.home / ".vimrc"), "/old/vimrc")
        self.assertEqual(sb.read(".tmux.conf"), "# current\n")

    def test_restore_without_number(self):
        sb = self.sb
        proc = sb.dotsetup("--restore")
        self.assertIn("No backups found", proc.out)
        sb.write(".bashrc", "# one\n")
        sb.dotsetup("--backup")
        sb.write(".bashrc", "# changed\n")
        proc = sb.dotsetup("--restore")  # a single backup is restored directly
        self.assertIn("Auto-restoring", proc.out)
        self.assertEqual(sb.read(".bashrc"), "# one\n")
        proc = sb.dotsetup("--restore")  # now two backups: list them, change nothing
        self.assertIn("Total backups: 2", proc.out)
        self.assertEqual(sb.read(".bashrc"), "# one\n")

    def test_restore_invalid_number_fails_without_changes(self):
        sb = self.sb
        sb.write(".bashrc", "# one\n")
        sb.dotsetup("--backup")
        proc = sb.dotsetup("--restore", "5")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("Invalid backup index 5", proc.out)
        self.assertEqual(len(sb.backups()), 1, "no safety backup for a failed restore")

    def test_install_backs_up_user_data_before_overwriting_it(self):
        sb = self.sb
        (sb.repo / "user.env").write_text("DOT_USER_NAME='Old Name'\n")
        self.assertOk(sb.install(user=["New Name", "", "", "n@example.com", ""]))
        backup = sb.backups()[0]
        self.assertIn("Old Name", (backup / "user.env").read_text())
        self.assertIn("New Name", (sb.repo / "user.env").read_text())


if __name__ == "__main__":
    unittest.main()
