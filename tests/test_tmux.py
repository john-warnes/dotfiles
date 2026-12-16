"""tmux loads the installed ~/.tmux.conf without errors and sets what it should."""

from __future__ import annotations

import re
import subprocess
import time
import unittest
from typing import Dict, List

from helpers import InstalledTestCase, require, tool_version


@require("tmux")
class TmuxTest(InstalledTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.version = tool_version(["tmux", "-V"])
        cls.socket = "dottest"
        start = cls.tmux("-f", str(cls.sb.home / ".tmux.conf"), "new-session", "-d", "-s", "test", "-x", "120", "-y", "30")
        if start.returncode != 0:
            raise RuntimeError(f"tmux did not start:\n{start.out}")
        # if-shell -b runs in the background: wait for the last binding it makes
        for _ in range(100):
            if any(key == "C-\\" for _, key, _ in cls.bindings("root")):
                break
            time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.tmux("kill-server")
        super().tearDownClass()

    @classmethod
    def tmux(cls, *args: str) -> subprocess.CompletedProcess:
        return cls.sb.run(["tmux", "-L", cls.socket, *args], timeout=30)

    @classmethod
    def bindings(cls, table: str) -> List[tuple]:
        """[(table, key, command)] from list-keys (format differs between versions)."""
        out = cls.tmux("list-keys", "-T", table).out
        result = []
        for line in out.splitlines():
            m = re.match(r"bind-key\s+(?:-r\s+)?-T\s+(\S+)\s+(\S+)\s+(.*)$", line.strip())
            if m:
                key = m.group(2)
                if len(key) >= 2 and key[0] == key[-1] and key[0] in "'\"":
                    key = key[1:-1]  # 'C-\' or "..."
                key = re.sub(r"\\(.)", r"\1", key)  # \\ -> \, \" -> "
                result.append((m.group(1), key, re.sub(r"\s+", " ", m.group(3))))
        return result

    def command_for(self, table: str, key: str) -> str:
        for _, k, command in self.bindings(table):
            if k == key:
                return command
        self.fail(f"no {table} binding for {key!r}")

    def option(self, name: str) -> str:
        value = self.tmux("show-options", "-gv", name).out.strip()
        if "unknown option" in value or "invalid option" in value:
            # Server options before tmux 3.x (default-terminal, terminal-overrides)
            value = self.tmux("show-options", "-sv", name).out.strip()
        return value

    # ------------------------------------------------------------- tests
    def test_supported_version(self):
        self.assertGreaterEqual(self.version, (2, 6), "oldest tested tmux is 2.6")

    def test_config_sources_without_errors(self):
        proc = self.tmux("source-file", str(self.sb.home / ".tmux.conf"))
        self.assertEqual((proc.returncode, proc.out.strip()), (0, ""))
        messages = self.tmux("show-messages").out
        errors = [line for line in messages.splitlines()
                  if re.search(r"error|unknown|invalid|usage", line, re.I) and "no current client" not in line]
        self.assertEqual(errors, [])

    def test_version_variable(self):
        value = self.tmux("show-environment", "-g", "TMUX_VERSION").out.strip()
        self.assertRegex(value, rf"^TMUX_VERSION={self.version[0]}\.{self.version[1]}")

    def test_prefix_is_ctrl_a(self):
        self.assertEqual(self.option("prefix"), "C-a")

    def test_mouse_on(self):
        self.assertEqual(self.option("mouse"), "on")

    def test_default_terminal_has_terminfo(self):
        terminal = self.option("default-terminal")
        self.assertIn(terminal, ("tmux-256color", "screen-256color"))
        if subprocess.run(["infocmp", "-V"], capture_output=True).returncode == 0:
            self.assertEqual(subprocess.run(["infocmp", terminal], capture_output=True).returncode, 0,
                             f"no terminfo for {terminal}")

    def test_true_color(self):
        if self.version >= (3, 2):
            self.assertIn("RGB", self.option("terminal-features"))
        else:
            self.assertIn("Tc", self.option("terminal-overrides"))

    def test_theme_loaded(self):
        if self.version >= (2, 9):
            self.assertIn("[^A]", self.option("status-left"))
        else:
            self.assertEqual(self.option("status-bg"), "colour234")

    def test_prefix_keys(self):
        self.assertEqual(self.command_for("prefix", "l"), "last-window", "tmux's default is kept")
        for key, direction in (("H", "-L"), ("J", "-D"), ("K", "-U"), ("L", "-R")):
            self.assertRegex(self.command_for("prefix", key), rf"resize-pane {direction}")
        self.assertRegex(self.command_for("prefix", "\\"), r"split-window -h")
        self.assertRegex(self.command_for("prefix", "|"), r"split-window -h")
        self.assertRegex(self.command_for("prefix", "-"), r"split-window -v")

    def test_vim_aware_pane_navigation(self):
        for key, direction in (("C-h", "-L"), ("C-j", "-D"), ("C-k", "-U"), ("C-l", "-R")):
            command = self.command_for("root", key)
            self.assertIn(f"send-keys {key}", command)
            self.assertIn(f"select-pane {direction}", command)

    def test_ctrl_backslash_reaches_vim(self):
        # The escaping send-keys needs differs before/after 3.0 (vim-tmux-navigator
        # README); delivery of each form was verified by hand on 2.6 and 3.6
        command = self.command_for("root", "C-\\")
        expected = "send-keys C-\\\\\\\\" if self.version >= (3, 0) else "send-keys C-\\\\"
        self.assertIn(expected, command)
        self.assertIn("select-pane -l", command)

    def test_is_vim_regex(self):
        command = self.command_for("root", "C-h")
        m = re.search(r"grep -iqE '([^']+)'", command)
        self.assertIsNotNone(m, command)
        pattern = m.group(1)
        cases: Dict[str, bool] = {
            "S vim": True, "S nvim": True, "Ss+ nvim": True, "S view": True, "S gvim": True,
            "S /usr/bin/vim": True, "S vimdiff": True, "S bash": False, "T vim": False, "S vim-thing": False,
        }
        for ps_line, is_vim in cases.items():
            matched = subprocess.run(["grep", "-iqE", pattern], input=ps_line, text=True).returncode == 0
            self.assertEqual(matched, is_vim, f"{ps_line!r}")


if __name__ == "__main__":
    unittest.main()
