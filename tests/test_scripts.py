"""The utility scripts in scripts/ (lock.sh/unlock.sh are in test_tools.py)."""

from __future__ import annotations

import os
import re
import signal
import subprocess
import time
import unittest
import uuid
from pathlib import Path

from helpers import REPO, SandboxTestCase, have, require

SCRIPTS = REPO / "scripts"
# Scripts that create real Linux users: only in throwaway containers
SYSTEM_TESTS = os.environ.get("DOT_TEST_SYSTEM") == "1" and hasattr(os, "geteuid") and os.geteuid() == 0


class ScriptTestCase(SandboxTestCase):

    def script(self, name: str, *args: str, cwd: Path = None, input: str = None, timeout: int = 60, **env: str):
        return self.sb.run(["bash", str(SCRIPTS / name), *args], cwd=cwd or self.sb.root, input=input,
                           timeout=timeout, env=self.sb.env(**env))

    def tmpdir(self, name: str) -> Path:
        path = self.sb.root / name
        path.mkdir(parents=True)
        return path


class CleanDupsTest(ScriptTestCase):

    def make(self, directory: Path, name: str, text: str, mtime: float = None) -> Path:
        path = directory / name
        path.write_text(text)
        if mtime is not None:
            os.utime(path, (mtime, mtime))
        return path

    def test_keeps_the_oldest_copy(self):
        d = self.tmpdir("dups")
        self.make(d, "new.txt", "same", time.time())
        self.make(d, "old.txt", "same", time.time() - 3600)
        self.make(d, "other.txt", "different")
        self.assertOk(self.script("clean_dups.sh", str(d)))
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["old.txt", "other.txt"])

    def test_symlink_target_is_never_deleted(self):
        d = self.tmpdir("links")
        self.make(d, "a_real.txt", "data")
        (d / "z_link.txt").symlink_to("a_real.txt")
        self.assertOk(self.script("clean_dups.sh", str(d)))
        self.assertEqual((d / "a_real.txt").read_text(), "data")
        self.assertTrue((d / "z_link.txt").is_symlink())

    def test_empty_files_and_dry_run(self):
        d = self.tmpdir("dry")
        self.make(d, "e1", "")
        self.make(d, "e2", "")
        self.make(d, "-x.txt", "dup", time.time())
        self.make(d, "y.txt", "dup", time.time() - 60)
        proc = self.script("clean_dups.sh", "-n", str(d))
        self.assertOk(proc)
        self.assertIn("would delete: -x.txt", proc.out)
        self.assertEqual(len(list(d.iterdir())), 4, "dry run deletes nothing")
        self.assertOk(self.script("clean_dups.sh", str(d)))
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["e1", "e2", "y.txt"], "empty files are kept")


class RecurseTest(ScriptTestCase):

    def test_runs_in_every_directory_including_the_current_one(self):
        d = self.tmpdir("tree")
        (d / "sub dir").mkdir()
        (d / ".hidden").mkdir()
        (d / "top.txt").write_text("")
        (d / "sub dir" / "inner.txt").write_text("")
        (d / ".hidden" / "skip.txt").write_text("")
        proc = self.script("recurse.sh", "ls", "*.txt", cwd=d)
        self.assertOk(proc)
        self.assertIn("top.txt", proc.out)
        self.assertIn("inner.txt", proc.out)
        self.assertNotIn("skip.txt", proc.out)
        self.assertNotIn("command not found", proc.out)

    def test_arguments_with_spaces_and_failures(self):
        d = self.tmpdir("args")
        (d / "a b.log").write_text("needle\n")
        proc = self.script("recurse.sh", "grep", "-l", "needle", "a b.log", cwd=d)
        self.assertOk(proc)
        self.assertIn("a b.log", proc.out)
        self.assertNotEqual(self.script("recurse.sh", "false", cwd=d).returncode, 0)


class ParallelCommandsTest(ScriptTestCase):

    def test_exit_status(self):
        self.assertOk(self.script("parallel_commands", "true", "echo hi"))
        proc = self.script("parallel_commands", "true", "exit 3")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("1 failed", proc.out)

    @require("pgrep")
    def test_ctrl_c_stops_every_command(self):
        marker = f"{30 + uuid.uuid4().int % 1000 / 1000:.3f}"  # unique sleep time
        proc = subprocess.Popen(["bash", str(SCRIPTS / "parallel_commands"), f"sleep {marker}", f"sleep {marker}"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=self.sb.env())
        time.sleep(1)
        proc.send_signal(signal.SIGINT)
        self.assertEqual(proc.wait(timeout=10), 130)
        time.sleep(0.5)
        left = subprocess.run(["pgrep", "-f", f"sleep {marker}"], capture_output=True, text=True).stdout.split()
        for pid in left:
            os.kill(int(pid), signal.SIGTERM)
        self.assertEqual(left, [], "commands still running after Ctrl+C")


@require("git")
class GitStatsTest(ScriptTestCase):

    def test_counts_insertions_and_deletions_by_name(self):
        repo = self.tmpdir("repo")
        git = lambda *a: self.sb.run(["git", *a], cwd=repo)
        git("init", "-q")
        git("config", "user.name", "Stats Tester")
        git("config", "user.email", "s@example.com")
        (repo / "f").write_text("1\n2\n3\n4\n5\n")
        git("add", "f")
        git("commit", "-qm", "add five")
        (repo / "f").write_text("1\n")
        git("commit", "-qam", "delete four")  # a deletion-only commit
        proc = self.script("git-stats", "30", "Stats Tester", cwd=repo)
        self.assertOk(proc)
        self.assertRegex(proc.out, r"Lines added\s+\(total\)\.+\s+5")
        self.assertRegex(proc.out, r"Lines deleted \(total\)\.+\s+4")
        self.assertNotEqual(self.script("git-stats", "--days", "x", cwd=repo).returncode, 0)


class ExportEnvTest(ScriptTestCase):
    ENV = "# comment\n\n  export A=1\nB=\"two words\"\r\nC='$HOME stays'\nD=plain # note\n1BAD=x\nE=last"

    def check(self, shell: str):
        env_file = self.sb.root / "t.env"
        env_file.write_text(self.ENV)
        snippet = (f'set -- keep; source "{SCRIPTS}/ExportEnv.sh" "{env_file}" >/dev/null 2>&1; rc=$?; '
                   'printf "%s|" "$rc" "$A" "$B" "$C" "$D" "$E" "$*"; sh -c \'printf "%s|" "$B"\'; '
                   'typeset -f _export_env_run >/dev/null && echo leaked || echo clean')
        proc = self.sb.run([shell, "-c", snippet])
        self.assertEqual(proc.out.strip(), "0|1|two words|$HOME stays|plain|last|keep|two words|clean")

    def test_sourced_in_bash(self):
        self.check("bash")

    @require("zsh")
    def test_sourced_in_zsh(self):
        self.check("zsh")

    def test_executed_explains_it_must_be_sourced(self):
        proc = self.script("ExportEnv.sh", "x.env")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("source this script", proc.out)


class SmallScriptsTest(ScriptTestCase):

    def test_colors_sh_works_with_nounset(self):
        proc = self.sb.run(["bash", "-uc", f'set -- arg; source "{SCRIPTS}/colors.sh"; echo "[$RED$BOLD$RESET]"'])
        self.assertEqual(proc.out.strip(), "[]", "no colors without a terminal, no banner when sourced")

    def test_24_bit_color_rows_are_all_drawn(self):
        for args, code in (([], "\x1b[48;2;255;0;0m"), (["--colon"], "\x1b[48:2::255:0:0m")):
            proc = self.script("24-bit-color.sh", *args)
            self.assertOk(proc)
            lines = proc.out.splitlines()
            self.assertEqual(len(lines), 8, args)
            self.assertTrue(all(line.count(" ") == 129 for line in lines), f"{args}: a row is not 128 cells")
            self.assertIn(code, proc.stdout, args)
        self.assertNotEqual(self.script("24-bit-color.sh", "--bad").returncode, 0)

    def test_show_palette_fills_the_width(self):
        for width, per_line in (("80", 8), ("200", 20), ("25", 2), ("5", 1)):
            proc = self.script("showPalette.sh", COLUMNS=width)  # not a terminal: uses $COLUMNS
            self.assertOk(proc)
            lines = proc.out.splitlines()
            self.assertEqual(len(lines[0].split()), per_line, f"COLUMNS={width}")
            self.assertEqual(sum(len(line.split()) for line in lines), 256)
            self.assertLessEqual(max(map(len, lines)), max(int(width), 10), f"COLUMNS={width}")
        self.assertIn("\x1b[0m", self.script("showPalette.sh").stdout[-10:], "color reset at the end")

    def test_show_palette_columns_argument(self):
        proc = self.script("showPalette.sh", "16", COLUMNS="200")
        self.assertEqual(len(proc.out.splitlines()), 16)
        self.assertIn("colour255", proc.out)
        self.assertNotEqual(self.script("showPalette.sh", "0").returncode, 0)

    def test_usage_errors_do_not_hang(self):
        for name, args in (("ssmontage.sh", ["-crop"]), ("manhtml.sh", []), ("adb_tool.sh", ["-c"]),
                           ("adb_ss.sh", ["-s"])):
            proc = self.script(name, *args, timeout=10)
            self.assertNotEqual(proc.returncode, 0, f"{name} {args}")

    def test_adb_screenshot_with_a_fake_adb(self):
        fake = self.sb.root / "bin" / "adb"
        fake.parent.mkdir()
        log = self.sb.root / "adb.log"
        fake.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n'
                        'case "$*" in *screencap*) [ -n "$FAIL" ] && exit 1; printf PNG;; esac\n')
        fake.chmod(0o755)
        shots = self.tmpdir("shots")
        path = f"{fake.parent}:{os.environ['PATH']}"
        self.assertOk(self.script("adb_ss.sh", "-s", "SERIAL1", cwd=shots, PATH=path))
        self.assertIn("-s SERIAL1 exec-out screencap -p", log.read_text())
        self.assertEqual(len(list(shots.glob("screenshot_*.png"))), 1)
        proc = self.script("adb_ss.sh", cwd=shots, PATH=path, FAIL="1")
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(len(list(shots.glob("screenshot_*.png"))), 1, "no empty file for a failed screenshot")

    @require("ss")
    def test_open_ports_header_matches_columns(self):
        out = self.script("open_ports.sh").out
        self.assertRegex(out, r"PROTO\s+LOCAL ADDRESS\s+PID\s+PROGRAM")


@unittest.skipUnless(SYSTEM_TESTS, "creates Linux users: only in containers (DOT_TEST_SYSTEM=1, root)")
@require("sudo", "useradd", "chpasswd")
class CreateUsersTest(ScriptTestCase):

    def test_list_mode(self):
        work = self.tmpdir("users")
        (work / "CreateUsersLinux.list").write_text("dt_alice\n\n# comment\ndt_bob  # note\n")
        proc = self.script("CreateUsersLinux.sh", cwd=work, USER="root", SHELL="/bin/sh")
        self.assertOk(proc)
        passwords = re.findall(r"Password: (\S+)", proc.out)
        self.assertEqual(len(passwords), 2, proc.out)
        self.assertNotEqual(passwords[0], passwords[1], "every user gets their own password")
        for user in ("dt_alice", "dt_bob"):
            self.assertEqual(subprocess.run(["id", user], capture_output=True).returncode, 0)
            groups = subprocess.run(["id", "-Gn", user], capture_output=True, text=True).stdout.split()
            self.assertNotIn("sudo", groups)

    def test_create_ssh_user_force_keeps_password(self):
        key1 = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFirstTestKey one@test"
        key2 = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAISecondTestKey two@test"
        self.assertOk(self.script("create_ssh_user.sh", "dtcarol", "Carol T", key1))
        shadow = lambda: [l for l in Path("/etc/shadow").read_text().splitlines() if l.startswith("dtcarol:")]
        before = shadow()
        self.assertNotEqual(self.script("create_ssh_user.sh", "dtcarol", "Carol T", key2).returncode, 0)
        self.assertOk(self.script("create_ssh_user.sh", "-f", "dtcarol", "Carol T", key2))
        self.assertEqual(shadow(), before, "-f must not change the password")
        keys = Path("/home/dtcarol/.ssh/authorized_keys").read_text().splitlines()
        self.assertEqual(keys, [key1, key2])
        self.assertOk(self.script("create_ssh_user.sh", "--no-sudo", "dtdan", "Dan T", key1))
        groups = subprocess.run(["id", "-Gn", "dtdan"], capture_output=True, text=True).stdout.split()
        self.assertFalse({"sudo", "wheel"} & set(groups))
        carol = subprocess.run(["id", "-Gn", "dtcarol"], capture_output=True, text=True).stdout.split()
        self.assertTrue({"sudo", "wheel"} & set(carol), "admin group added")


if __name__ == "__main__":
    unittest.main()
