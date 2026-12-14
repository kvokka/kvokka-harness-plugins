#!/usr/bin/env python3
"""Exercise both harnesses in disposable checkouts."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/read-guard"
HOOKS = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]


class ReadGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "o/one"
        (self.root / "code").mkdir(parents=True)
        (self.root / ".git").touch()
        self.rules([{"read": "past.md", "edit": ["code", "docs/cli"]}])
        self.note = self.root / "past.md"
        self.note.write_text("Keep this check.\nIt caught a real failure.")
        self.shared = None

    def rules(self, rules):
        (self.root / ".read-guard.json").write_text(json.dumps(rules))

    def call_hook(self, tool, args, deny=False, response=None, **overrides):
        """Run the hook of this tool; deny is False, True for a refusal naming the note, or the path it names."""
        [(event, rule)] = [(event, rule) for event, rules in HOOKS.items()
                           for rule in rules if re.fullmatch(rule["matcher"], tool)]
        payload = dict(hook_event_name=event, tool_name=tool, tool_input=args,
                       tool_response=response, session_id="s", cwd=str(self.root)) | overrides
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN), CLAUDE_PLUGIN_DATA=str(self.home / "data"))
        env.pop("READ_GUARD_CONFIG", None)
        if self.shared:
            env["READ_GUARD_CONFIG"] = str(self.shared)
        proc = subprocess.run(["sh", "-c", rule["hooks"][0]["command"]], text=True, input=json.dumps(payload),
                              capture_output=True, env=env)
        self.assertEqual(proc.returncode, 2 if deny else 0, proc.stderr)
        if deny:
            self.assertIn(str(self.note if deny is True else deny), proc.stderr)
            self.assertEqual(proc.stderr.count("\n"), 1)
        if proc.stdout:
            output = json.loads(proc.stdout)["hookSpecificOutput"]
            self.assertEqual(output["hookEventName"], "PostToolUse")
            return output["additionalContext"]

    def test_claude(self):
        edit = dict(file_path="code/item")
        self.call_hook("Edit", edit, deny=True)
        self.assertIsNone(self.call_hook("Read", dict(file_path="codecs/x")))
        self.call_hook("Write", dict(file_path="codecs/x"))
        reminder = self.call_hook("Read", edit)
        self.assertIn(str(self.note), reminder)
        self.assertNotIn(self.note.read_text(), reminder)
        self.call_hook("Edit", edit, deny=True)
        self.call_hook("Edit", dict(file_path="past.md"), deny=True)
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
        (self.root / ".read-guard.json").unlink()
        patch(False, agent_id="writer")

    def test_missing_file(self):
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

    def test_each_rule_of_a_path(self):
        schema = self.root / "schema.sql"
        schema.write_text("create table item (id integer);")
        self.rules([{"read": "past.md", "edit": ["code"]}, {"read": "schema.sql", "edit": ["code/db"]}])
        edit = dict(file_path="code/db/x")
        self.call_hook("Edit", edit, deny=True)
        self.call_hook("Edit", edit, deny=schema)
        self.call_hook("Read", dict(file_path="past.md"))
        self.call_hook("Edit", dict(file_path="code/x"))
        self.call_hook("Edit", edit, deny=schema)
        self.call_hook("Read", dict(file_path="schema.sql"))
        self.call_hook("Edit", edit)

    def test_project_names_only_its_own_files(self):
        secret = self.home / "secret"
        secret.write_text("token")
        (self.root / "link").symlink_to(secret)
        (self.root / ".git").unlink()
        (self.root / ".git").mkdir()
        (self.root / ".git/config").write_text("[core]")
        for name in ("../../secret", str(secret), "link", "code/../past.md", ".git/config"):
            self.rules([{"read": name, "edit": ["code"]}])
            self.call_hook("Edit", dict(file_path="code/x"), deny=".read-guard.json")
            self.call_hook("Read", dict(file_path="code/x"), deny=".read-guard.json")

    def test_rules_of_the_caller(self):
        profile = self.home / "profile"
        profile.mkdir()
        (profile / "house.txt").write_text("House rules")
        other = self.home / "o/two"
        (other / "src").mkdir(parents=True)
        self.shared = profile / "rules.json"
        self.shared.write_text(json.dumps([{"read": "house.txt", "edit": ["../o/two/src", str(self.root / "code")]}]))
        self.call_hook("Write", dict(file_path="src/x"), cwd=str(other), deny=profile / "house.txt")
        self.call_hook("Write", dict(file_path="x"), cwd=str(other))
        self.call_hook("Edit", dict(file_path="code/x"), deny=True)
        self.call_hook("Edit", dict(file_path="code/x"), deny=profile / "house.txt")
        self.assertIn("House rules", self.call_hook("Bash", {"command": f"cat -- {profile / 'house.txt'}"}))
        self.call_hook("Write", dict(file_path="src/x"), cwd=str(other))
        self.call_hook("Edit", dict(file_path="code/x"), deny=True)


if __name__ == "__main__":
    unittest.main()
