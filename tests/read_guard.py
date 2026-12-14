#!/usr/bin/env python3
"""Exercise both harnesses in disposable checkouts."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/review-guard"
HOOKS = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]


class ReviewGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "o/one"
        (self.root / "code").mkdir(parents=True)
        (self.root / ".git").touch()
        (self.root / ".review-guard.json").write_text(json.dumps({
            "areas": ["code", "docs/cli"], "record": "past.md"
        }))
        self.note = self.root / "past.md"
        self.note.write_text("Keep this check.\nIt caught a real failure.")

    def call_hook(self, tool, args, deny=False, response=None, **overrides):
        [(event, rule)] = [(event, rule) for event, rules in HOOKS.items()
                           for rule in rules if re.fullmatch(rule["matcher"], tool)]
        payload = dict(hook_event_name=event, tool_name=tool, tool_input=args,
                       tool_response=response, session_id="s", cwd=str(self.root)) | overrides
        proc = subprocess.run(
            ["sh", "-c", rule["hooks"][0]["command"]], text=True, input=json.dumps(payload),
            capture_output=True, env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN),
                                          CLAUDE_PLUGIN_DATA=str(self.home / "data")))
        self.assertEqual(proc.returncode, 2 if deny else 0, proc.stderr)
        if deny:
            self.assertIn(str(self.note), proc.stderr)
        if proc.stdout:
            output = json.loads(proc.stdout)["hookSpecificOutput"]
            self.assertEqual(output["hookEventName"], "PostToolUse")
            return output["additionalContext"]

    def test_claude(self):
        edit = dict(file_path="code/item")
        self.call_hook("Edit", edit, deny=True)
        self.assertIsNone(self.call_hook("Read", dict(file_path="codecs/x")))
        self.call_hook("Write", dict(file_path="codecs/x"))
        self.assertNotIn(self.note.read_text(), self.call_hook("Read", edit))
        self.call_hook("Edit", edit, deny=True)
        self.assertIn(self.note.read_text(), self.call_hook("Read", dict(file_path="past.md")))
        self.call_hook("Edit", edit)
        self.call_hook("Edit", edit, deny=True, agent_id="other")
        self.call_hook("Edit", edit, deny=True, session_id="other")
        self.note.write_text("Different evidence")
        self.call_hook("Edit", edit, deny=True)
        self.assertIsNone(self.call_hook("Read", dict(file_path="past.md"),
                                        response={"file": {"content": self.note.read_text()}}))
        self.call_hook("Edit", edit)

    def test_codex(self):
        def patch(deny, **options):
            self.call_hook("apply_patch", {"command": "*** Begin Patch\n*** Update File: other\n"
                           "*** Move to: docs/cli/a\n*** End Patch"}, deny, turn_id="t", **options)
        patch(True)
        self.call_hook("Bash", {"command": "echo cat past.md"}, turn_id="t")
        patch(True)
        self.assertIn(self.note.read_text(), self.call_hook("Bash", {"command": "cat past.md"}, turn_id="t"))
        patch(False)
        patch(True, agent_id="writer")
        (self.root / ".review-guard.json").unlink()
        patch(False, agent_id="writer")

    def test_missing_record(self):
        self.note.unlink()
        self.call_hook("Write", dict(file_path="code/new"), deny=True)
        self.call_hook("Write", dict(file_path="past.md"))
        self.note.touch()
        self.call_hook("Edit", dict(file_path="code/x"), deny=True)
        self.call_hook("Write", dict(file_path="elsewhere"))
        self.call_hook("apply_patch", {"command": "*** Update File: past.md\n*** Update File: code/x"}, deny=True)

    def test_link_and_context(self):
        (self.root / "alias").symlink_to("code")
        self.call_hook("Edit", dict(file_path="alias/x"), deny=True)
        self.call_hook("apply_patch", {"command": "*** Update File: other\n@@\n *** Delete File: code/x"})
        self.call_hook("apply_patch", {"command": "*** Begin Patch\n  *** Add File: code/x \n+a"}, deny=True)
        self.call_hook("Write", dict(file_path="code/x"), tool_target_is_remote=True)
        self.call_hook("Write", dict(file_path="../docs/cli/y"), cwd=str(self.root / "code"), deny=True)


if __name__ == "__main__":
    unittest.main()
