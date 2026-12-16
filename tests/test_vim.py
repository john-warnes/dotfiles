"""Vim and Neovim start cleanly with the installed configuration."""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Dict

from helpers import REPO, InstalledTestCase, have, require, tool_version

# Runs inside the editor after startup and writes what the tests check
PROBE = r"""
let s:out = []
for s:line in split(execute('messages'), "\n")
  call add(s:out, 'msg=' . s:line)
endfor
let s:user = get(g:, 'dot_user', {})
call add(s:out, 'dot_user_name=' . get(s:user, 'name', ''))
call add(s:out, 'dot_user_email=' . get(s:user, 'email', ''))
call add(s:out, 'plugins_supported=' . (has('nvim') || (has('job') && has('packages'))))
call add(s:out, 'colors=' . get(g:, 'colors_name', ''))
call add(s:out, 'packupdate=' . exists(':PackUpdate'))
call add(s:out, 'tabularize=' . exists(':Tabularize'))
call add(s:out, 'trimfile=' . exists(':TrimFile'))
call add(s:out, 'navigator=' . exists('g:loaded_tmux_navigator'))
call add(s:out, 'gnometerm=' . exists('*GnomeTermSetFont'))
call add(s:out, 'map_ctrl_n=' . maparg('<C-n>', 'n'))
call add(s:out, 'map_leader_p=' . maparg(',p', 'n'))
call add(s:out, 'undo=' . (&undofile && isdirectory(&undodir)))
call add(s:out, 'pastetoggle=' . (exists('+pastetoggle') ? &pastetoggle : 'removed'))
call writefile(s:out, $PROBE_OUT)
qa!
"""

ERROR = re.compile(r"\bE\d+:")


class EditorTestBase(InstalledTestCase):
    plugins = True

    @classmethod
    def probe(cls, cmd) -> Dict[str, str]:
        probe = cls.sb.root / "probe.vim"
        probe.write_text(PROBE)
        out = cls.sb.root / "probe.out"
        if out.exists():
            out.unlink()
        proc = cls.sb.run([*cmd, "-c", f"source {probe}"], env=cls.sb.env(PROBE_OUT=str(out)), timeout=60)
        if not out.exists():
            raise RuntimeError(f"{cmd[0]} probe did not run (exit {proc.returncode}):\n{proc.out[-3000:]}")
        result: Dict[str, str] = {"_output": proc.out, "_rc": str(proc.returncode)}
        for line in out.read_text(errors="replace").splitlines():
            key, _, value = line.partition("=")
            result[key] = result[key] + "\n" + value if key in result else value
        return result

    def assertCleanStart(self, r: Dict[str, str]) -> None:
        # Not v:errmsg: it also records errors hidden on purpose with :silent!
        errors = [text for text in (r.get("msg", ""), r["_output"]) if ERROR.search(text)]
        self.assertEqual(errors, [], "errors during startup")

    def assertUserInfo(self, r: Dict[str, str]) -> None:
        self.assertEqual(r["dot_user_name"], "Test O'Brien")
        self.assertEqual(r["dot_user_email"], "testo@acmecorp.net")

    def assertPersistentUndo(self, r: Dict[str, str]) -> None:
        if not self.plugins_installed:
            self.skipTest("persistent undo is set up by jvim (no plugins installed)")
        self.assertEqual(r["undo"], "1", "undofile on and undodir created")

    def assertPlugins(self, r: Dict[str, str]) -> None:
        if not self.plugins_installed:
            self.skipTest("no plugins installed (run :PackUpdate once, or DOT_TEST_NETWORK=1)")
        if r["plugins_supported"] != "1":
            self.skipTest("this editor build cannot load plugins")
        self.assertEqual(r["packupdate"], "2", ":PackUpdate (minpac)")
        self.assertEqual(r["tabularize"], "2", "tabular")
        self.assertEqual(r["trimfile"], "2", "jvim")
        self.assertEqual(r["navigator"], "1", "vim-tmux-navigator")
        self.assertEqual(r["colors"], "gruvbox")


@require("vim")
class VimTest(EditorTestBase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.version = tool_version(["vim", "--version"], r"Vi IMproved (\d+)\.(\d+)")
        # -u: Ex mode skips the vimrc otherwise; Ex mode exits 1 after any error
        cls.result = cls.probe(["vim", "-N", "-u", str(cls.sb.home / ".vimrc"), "-i", "NONE", "-es"])

    def test_starts_without_errors(self):
        self.assertCleanStart(self.result)
        self.assertEqual(self.result["_rc"], "0", self.result["_output"])

    def test_reads_user_env(self):
        self.assertUserInfo(self.result)

    def test_plugins_load(self):
        self.assertPlugins(self.result)

    def test_persistent_undo(self):
        self.assertPersistentUndo(self.result)

    def test_supported_version(self):
        self.assertGreaterEqual(self.version, (8, 0), "plugins need Vim 8.0+")

    def test_mappings_have_no_trailing_comments(self):
        # A trailing "comment on a map line becomes part of the keys it types
        self.assertNotIn('"', self.result["map_ctrl_n"])

    def test_paste_toggle(self):
        self.assertEqual(self.result["pastetoggle"], ",p")

    def test_gnome_terminal_font_functions(self):
        self.assertEqual(self.result["gnometerm"], "1")


@require("nvim")
class NeovimTest(EditorTestBase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # No -u: Neovim must find ~/.config/nvim/init.vim through the installed link
        cls.result = cls.probe(["nvim", "--headless", "-i", "NONE"])

    def test_starts_without_errors(self):
        self.assertCleanStart(self.result)

    def test_reads_user_env(self):
        self.assertUserInfo(self.result)

    def test_plugins_load(self):
        self.assertPlugins(self.result)

    def test_persistent_undo(self):
        self.assertPersistentUndo(self.result)

    def test_paste_toggle_mapping_replaces_removed_option(self):
        if self.result["pastetoggle"] != "removed":
            self.skipTest("this Neovim still has 'pastetoggle'")
        self.assertIn("paste", self.result["map_leader_p"])


class VimFilesTest(unittest.TestCase):
    """Static checks of the vim files (no editor needed)."""

    MAP = re.compile(r'^\s*[nvxsoilct]?(?:nore)?map!?\s')

    def test_no_trailing_comments_on_mappings(self):
        for path in [REPO / "vim" / "vimrc", *sorted((REPO / "vim").glob("*.vim"))]:
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if self.MAP.match(line):
                    # ` " text` after a mapping is typed as keys, not ignored
                    self.assertNotRegex(line, r'\s"\s', f"{path.name}:{number}: {line.strip()}")

    def test_no_functions_newer_than_the_minimum_vim(self):
        # trim() needs 8.0.1630; the supported minimum is 8.0.0
        for path in [REPO / "vim" / "vimrc", *sorted((REPO / "vim").glob("*.vim"))]:
            for number, line in enumerate(path.read_text().splitlines(), 1):
                if not line.lstrip().startswith('"'):
                    self.assertNotRegex(line, r"\btrim\(", f"{path.name}:{number}")


if __name__ == "__main__":
    unittest.main()
