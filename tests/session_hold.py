#!/usr/bin/env python3
"""Feed synthetic Claude and Codex events to the installed hook commands."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/session-hold"
HOOKS = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]
SESSION = "11111111-1111-4111-8111-111111111111"


class SessionHold(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def run_hook(self, name, command, folder=None, **fields):
        [hook] = HOOKS[name]
        self.assertRegex("Bash", hook.get("matcher", "Bash"))
        event = {"hook_event_name": name, "session_id": SESSION, "tool_name": "Bash", "tool_input": {"command": command}}
        env = {"PATH": os.environ["PATH"], "CLAUDE_PLUGIN_ROOT": str(PLUGIN), "SESSION_HOLD_DIR": str(folder or self.folder)}
        return subprocess.run(["sh", "-c", hook["hooks"][0]["command"]], input=json.dumps(event | fields), env=env,
                              text=True, capture_output=True, check=False)

    def test_held_session_may_only_list_and_delete(self):
        (self.folder / f"{SESSION}.hold").write_text("The disk is full.")
        for command in (
            "rm -rf '/tmp/a b' 2>/dev/null && df -h", "du -sh /tmp/* 2>&1 | sort -h | tail", "D=/tmp/x; rm -r $D\nls",
            "rm -rf /tmp/a \\\n  /tmp/b", "ls &>/dev/null", "ls # it's a note\nrm x", "ls &", "/bin/rm x",
            "find /tmp/x -name target -print0 | xargs -0 -n 1 rm -rf", "ls | xargs -I {} rm '{}'", "ls | xargs -d '\\n' rm",
            r"find /tmp \( -name 'a;b' -o -name b \) -exec rm -rf {} +", "find . -name a -exec rm {} \\;",
            "for d in /tmp/a /tmp/b; do rm -rf \"$d\"; done", "ls | while read -r d; do rm -rf \"$d\"; done",
            "[[ -d /tmp/x ]] && rm -r /tmp/x", "if [ -d x ]; then rm -r x; else ls; fi", "chmod -R u+w x && rm -r x",
            "timeout -s KILL 60 rm -r x", "timeout 60 rm x", "sudo rm -r /tmp/x", "sleep 60; df -h /", "(cd /tmp && rm a)",
            "git -C /x worktree remove --force y", "git clean -fdx", "cargo clean", "mbx gc", "uv cache clean",
            "docker builder prune -f", ["rm", "a b"],
        ):
            with self.subTest(command):
                result = self.run_hook("PreToolUse", command)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        for command, what in (
            ("cargo build", "cargo build"), ("rm x; make", "make"), ("ls\nnpm ci", "npm ci"), ("(git clone a)", "git clone a"),
            ("git worktree add x", "git worktree add"), ("ls | xargs -n 1 cp -t /tmp", "cp"), ("timeout 5 make", "make"),
            ("for d in a; do make; done", "make"), ("ls # a note\ncargo build", "cargo build"), ("A=1 make", "make"),
            ("ls /tmp/a#1 && cargo build", "cargo build"), ("rm 'a' || make", "make"), ("ls |& make", "make"), (["make"], "make"),
            ("echo x > /tmp/f", "writing to /tmp/f"), ("cat a >> b", "writing to b"), ("rm a &>/tmp/log", "writing to /tmp/log"),
            ("cat a >| b", "writing to b"), ("(cat a)>b", "writing to b"), ("ls >&b", "writing to b"), ("cat a>'b c'", "writing to b c"),
            ("cat <<E\nE", "the redirection <<"), ("rm 'x", "a substitution or an unclosed quote"),
            *((c, "a substitution or an unclosed quote") for c in ("echo $(make)", 'echo "$(make)"', "echo `make`", "cat a >(make)")),
        ):
            for codex in ({}, {"turn_id": "t"}):
                with self.subTest(command, **codex):
                    result = self.run_hook("PreToolUse", command, **codex)
                    self.assertEqual((result.returncode, result.stdout), (2, ""))
                    self.assertEqual(result.stderr, f"session-hold: refused {what}. The disk is full.\n")

    def test_codex_subagent_answers_for_its_own_thread(self):
        thread = "22222222-2222-4222-8222-222222222222"
        (self.folder / f"{thread}.hold").write_text("The disk is full.")
        (self.folder / f"{thread}.note").write_text("Clean up.")
        self.assertEqual(self.run_hook("PreToolUse", "make").returncode, 0)
        self.assertEqual(self.run_hook("PreToolUse", "make", turn_id="t", agent_id=thread).returncode, 2)
        self.assertIn("Clean up.", self.run_hook("PostToolUse", "ls", turn_id="t", agent_id=thread).stdout)

    def test_other_sessions_and_a_released_one_run_everything(self):
        hold = self.folder / f"{SESSION}.hold"
        hold.write_text("The disk is full.")
        self.assertEqual(self.run_hook("PreToolUse", "make", session_id="other").returncode, 0)
        self.assertEqual(self.run_hook("PreToolUse", "make", session_id=f"../{self.folder.name}/{SESSION}").returncode, 0)
        hold.unlink()
        self.assertEqual(self.run_hook("PreToolUse", "make").returncode, 0)
        self.assertEqual(self.run_hook("PreToolUse", "make", folder="/none").returncode, 0)

    def test_note_is_shown_once(self):
        (self.folder / f"{SESSION}.note").write_text('The disk is "85%" full.')
        self.assertEqual(self.run_hook("PostToolUse", "ls", session_id="other").stdout, "")
        shown = json.loads(self.run_hook("PostToolUse", "ls").stdout)["hookSpecificOutput"]
        self.assertEqual(shown, {"hookEventName": "PostToolUse", "additionalContext": 'The disk is "85%" full.'})
        self.assertEqual(self.run_hook("PostToolUse", "ls").stdout, "")
        self.assertEqual(list(self.folder.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
