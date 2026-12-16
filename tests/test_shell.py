"""shell/autorun.sh in real interactive bash and zsh shells after an install."""

from __future__ import annotations

import re
import shlex
import shutil
import unittest
from typing import Dict

from helpers import IS_MAC, InstalledTestCase, require

# Printed by the test shell; parsed into a dict
REPORT = r'''
echo "DOT_FILES=$DOT_FILES"
echo "NAME=$DOT_USER_NAME"
echo "EMAIL=$DOT_USER_EMAIL"
echo "CHILD_NAME=$(sh -c 'echo "$DOT_USER_NAME"')"
echo "PATHCOUNT=$(echo ":$PATH:" | tr ':' '\n' | grep -cx "$DOT_FILES/scripts")"
alias ll >/dev/null 2>&1 && echo "ALIAS=yes" || echo "ALIAS=no"
type __git_ps1 >/dev/null 2>&1 && echo "GITPROMPT=yes" || echo "GITPROMPT=no"
echo "OS=$OS"
'''

# Problems autorun.sh must not cause (job-control warnings without a tty are fine)
BAD_OUTPUT = re.compile(r"command not found|syntax error|parse error|bad (pattern|substitution)|"
                        r"no such file|not found:|unbound variable", re.I)


class ShellTestBase(InstalledTestCase):
    shell_cmd: list

    @classmethod
    def report(cls, script: str = REPORT) -> Dict[str, str]:
        proc = cls.sb.run([*cls.shell_cmd, script], timeout=60)
        result = {"_output": proc.out}
        for line in proc.out.splitlines():
            key, sep, value = line.partition("=")
            if sep and key.isupper():
                result.setdefault(key, value)
        return result

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.result = cls.report()
        # A shell started from the first one must set itself up again (the
        # "already loaded" guard is not exported) without duplicating PATH
        nested = " ".join(cls.shell_cmd) + " " + shlex.quote(REPORT)
        cls.nested = cls.report(nested)

    def test_no_errors(self):
        bad = [line for line in self.result["_output"].splitlines() if BAD_OUTPUT.search(line)]
        self.assertEqual(bad, [])

    def test_dot_files(self):
        self.assertEqual(self.result["DOT_FILES"], str(self.sb.repo))

    def test_user_info_exported(self):
        self.assertEqual(self.result["NAME"], "Test O'Brien")
        self.assertEqual(self.result["EMAIL"], "testo@acmecorp.net")
        self.assertEqual(self.result["CHILD_NAME"], "Test O'Brien", "exported to child processes")

    def test_scripts_on_path_once(self):
        self.assertEqual(self.result["PATHCOUNT"], "1")

    def test_aliases(self):
        self.assertEqual(self.result["ALIAS"], "yes")

    def test_os_detected(self):
        self.assertEqual(self.result["OS"], "OSX" if IS_MAC else "LINUX")

    def test_nested_shell_sets_up_again(self):
        self.assertEqual(self.nested.get("ALIAS"), "yes", self.nested["_output"][-2000:])
        self.assertEqual(self.nested.get("PATHCOUNT"), "1", "PATH entry duplicated in a nested shell")

    def test_git_prompt(self):
        if self.result["GITPROMPT"] != "yes":
            self.skipTest("no git-prompt.sh found on this system")
        self.assertIn("__git_ps1", self.prompt_hook())


@require("bash")
class BashTest(ShellTestBase):
    # macOS terminals start login shells, which read ~/.bash_profile (where the
    # installer writes); Linux terminals start interactive shells (~/.bashrc)
    shell_cmd = ["bash", "-l", "-i", "-c"] if IS_MAC else ["bash", "-i", "-c"]

    def prompt_hook(self) -> str:
        return self.report('echo "HOOK=$PROMPT_COMMAND"')["HOOK"]


@require("zsh")
class ZshTest(ShellTestBase):
    shell = shutil.which("zsh") or "/bin/zsh"
    shell_cmd = ["zsh", "-i", "-c"]

    def prompt_hook(self) -> str:
        hook = self.report('echo "HOOK=${precmd_functions[*]}"')["HOOK"]
        self.assertIn("_dot_zsh_prompt", hook, "prompt is a precmd hook, not a replaced precmd()")
        return self.report('print -r -- "HOOK=${${functions[_dot_zsh_prompt]}//$\'\\n\'/ }"')["HOOK"]

    def test_completion_initialised(self):
        self.assertEqual(self.report('echo "COMPDEF=${+functions[compdef]}"')["COMPDEF"], "1")


# Only the subclasses are test classes
del ShellTestBase


if __name__ == "__main__":
    unittest.main()
