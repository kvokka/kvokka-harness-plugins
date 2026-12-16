#!/usr/bin/env python3
"""Exercise both harnesses in disposable checkouts."""

import hashlib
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
        env["TMPDIR"] = str(self.home)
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

    def publish(self, plugin, rules, session="s", name="example"):
        directory = self.home / f"read-guard-{os.getuid()}"
        directory.mkdir(mode=0o700, exist_ok=True)
        folder = directory / hashlib.sha256(session.encode()).hexdigest()
        folder.mkdir(mode=0o700, exist_ok=True)
        config = folder / f"{name}.json"
        config.write_text(json.dumps({"root": str(plugin), "rules": rules}))
        config.chmod(0o600)
        return config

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
        original = self.note.read_text()
        self.note.write_text("Different evidence")
        self.call_hook("Edit", edit, deny=True)
        self.assertIsNone(self.call_hook("Read", dict(file_path="past.md"),
                                        response={"file": {"content": self.note.read_text()}}))
        self.call_hook("Edit", edit)
        self.note.write_text(original)
        self.call_hook("Edit", edit, deny=True)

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
        for name in ("../../secret", str(secret), str(self.note), "link", "code/../past.md", ".git/config"):
            self.rules([{"read": name, "edit": ["code"]}])
            self.call_hook("Edit", dict(file_path="code/x"), deny=".read-guard.json")
            self.call_hook("Read", dict(file_path="code/x"), deny=".read-guard.json")

        project = self.root / ".read-guard.json"
        project.unlink()
        project.symlink_to(secret)
        self.call_hook("Edit", dict(file_path="code/x"), deny=project)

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

    def test_publisher_and_globs(self):
        (self.root / ".read-guard.json").unlink()
        plugin = self.home / "another plugin"
        plugin.mkdir()
        doc = plugin / "style.mdc"
        doc.write_text("Style guide")
        self.publish(plugin, [{"read": "style.mdc", "edit": ["**/*.md", "docs/*/lint.yml", ".config"]}])
        for path in ("note.md", "a/b/note.md", "docs/tool/lint.yml", ".config/settings"):
            self.call_hook("Edit", dict(file_path=path), deny=doc)
        for path in ("note.mdx", "docs/a/b/lint.yml", "lib/docs/tool/lint.yml", ".configs/new", "../other.md"):
            self.call_hook("Write", dict(file_path=path))
        patch = {"command": "*** Update File: a.md"}
        self.call_hook("apply_patch", patch, turn_id="t", deny=doc)
        self.call_hook("apply_patch", patch, session_id="no plugin")
        self.call_hook("apply_patch", patch, session_id=None)
        self.assertIn(doc.read_text(), self.call_hook("Bash", {"command": f"cat -- '{doc}'"}, turn_id="t"))
        self.call_hook("apply_patch", patch, turn_id="t")
        self.call_hook("Edit", dict(file_path="../a.md"), cwd=str(self.root / "code"), agent_id="x", deny=doc)
        self.call_hook("Read", dict(file_path=str(doc)), response={"content": doc.read_text()}, agent_id="x")
        self.call_hook("Write", dict(file_path="a.md"), agent_id="x")
        doc.write_text("New style guide")
        self.call_hook("Edit", dict(file_path="a.md"), agent_id="x", deny=doc)

    def test_publisher_and_project(self):
        plugin = self.home / "publisher"
        plugin.mkdir()
        doc = plugin / self.note.name
        doc.write_text(self.note.read_text())
        self.publish(plugin, [{"read": doc.name, "edit": ["code"]}])
        edit = dict(file_path="code/a")
        self.assertNotIn(str(doc), self.call_hook("Read", edit))
        self.call_hook("Read", dict(file_path=str(doc)))
        self.call_hook("Edit", edit)
        self.call_hook("Read", dict(file_path=self.note.name), agent_id="x")
        self.call_hook("Edit", edit, agent_id="x")
        self.note.write_text("A different text")
        self.call_hook("Edit", edit, deny=True)
        self.call_hook("Read", dict(file_path=self.note.name))
        self.call_hook("Edit", edit)
        self.rules([{"read": str(doc), "edit": ["code/*"]}])
        self.call_hook("Edit", edit, deny=".read-guard.json")

    def test_registration_bounds(self):
        plugin = self.home / "publisher"
        plugin.mkdir()
        (plugin / "link").symlink_to(self.root)
        edit = dict(file_path="file")
        for path in ("../o/one/past.md", str(self.note), ".git/config", "link/past.md"):
            config = self.publish(plugin, [{"read": path, "edit": ["file"]}])
            self.call_hook("Write", edit, deny=config)
        for path in ("../elsewhere", str(self.note)):
            self.publish(plugin, [{"read": "guide", "edit": [path]}])
            self.call_hook("Write", edit, deny=config)
        self.publish(plugin, [])
        config.chmod(0o644)
        self.call_hook("Write", edit, deny=config)
        config.unlink()
        config.symlink_to(self.note)
        self.call_hook("Write", edit, deny=config)
        config.unlink()
        config.parent.chmod(0o755)
        self.call_hook("Write", edit, deny=config.parent)


if __name__ == "__main__":
    unittest.main()
