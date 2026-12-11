#!/usr/bin/env python3
"""Feed synthetic Claude and Codex PreToolUse events to the installed hook command."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/writer-guard"
(HOOK,) = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"]
CLAUDE = {"agent_id": "a", "agent_type": "coder:writer"}
CODEX = {"agent_id": "b", "agent_type": "writer"}


class WriterGuard(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "project with spaces"
        self.root.mkdir()
        (self.root / ".git").mkdir()
        (self.root / ".writer-guard").touch()

    def check(self, tool, args, deny=None, **fields):
        self.assertRegex(tool, HOOK["matcher"])
        event = {
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": args,
            "cwd": str(self.root),
            **fields,
        }
        result = subprocess.run(
            ["sh", "-c", HOOK["hooks"][0]["command"]],
            input=json.dumps(event),
            env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN)),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2 if deny else 0, (event, result.stderr))
        self.assertEqual(result.stdout, "")
        if deny:
            self.assertIn(deny, result.stderr)
        else:
            self.assertEqual(result.stderr, "")

    def patch(self, body, deny=None, **fields):
        command = f"*** Begin Patch\n{body}\n*** End Patch"
        self.check("apply_patch", {"command": command}, deny, turn_id="t", **fields)

    def test_claude_role_and_paths(self):
        for name in (
            "README.md",
            "docs/index.md",
            "docs/SUMMARY.md",
            "docs/tutorials/first steps.md",
            "docs/how-to/install.md",
            "docs/reference/cli.md",
            "docs/concepts/jobs.md",
            "skills/use-tool/SKILL.md",
        ):
            args = {"file_path": str(self.root / name)}
            self.check("Write", args, name)
            self.check("Edit", args, **CLAUDE)
        for name in (
            "engineering/README.md",
            "engineering/index.md",
            "docs/PRD.md",
            "docs/reference/generated/cli.md",
            "skills/SKILL.md",
            "skills/a/b/SKILL.md",
            "docs/how-to/x.txt",
            "src/lib.rs",
        ):
            args = {"file_path": str(self.root / name)}
            self.check("Edit", args)
            self.check("Write", args, "coder", **CLAUDE)

    def test_native_subagent_only(self):
        args = {"file_path": str(self.root / "README.md")}
        self.check("Edit", args, "coder:writer", agent_type="coder:writer")
        self.check("Write", args, "coder:writer", **CODEX)
        for agent in (CLAUDE, {"agent_type": "writer"}, {"agent_id": "writer", "agent_type": "helper"}):
            self.patch("*** Delete File: README.md", "Delegate this edit to writer", **agent)

    def test_patch(self):
        self.patch("*** Add File: docs/index.md\n+# Guide", "docs/index.md")
        self.patch("*** Update File: docs/index.md\n@@\n-old\n+new", **CODEX)
        self.patch("*** Add File: docs/how-to/new.md\n+new", "docs/how-to/new.md")
        self.patch("*** Delete File: README.md", **CODEX)
        self.patch("*** Add File: a\n+x\n*** Update File: README.md\n@@\n-old\n+new", "README.md")
        self.patch("*** Add File: README.md\n+text\n*** Delete File: src/lib.rs", "src/lib.rs", **CODEX)
        self.patch("*** Update File: a\n@@\n *** Delete File: README.md\n+*** Add File: README.md\n-old")
        for src, dst in [("a", "README.md"), ("README.md", "a")]:
            move = f"*** Update File: {src}\n*** Move to: {dst}\n@@\n-x\n+y"
            self.patch(move, "README.md")
            self.patch(move, "Leave this edit", **CODEX)
        self.patch("*** Update File: README.md\n*** Move to: docs/tutorials/a.md\n@@\n-x\n+y", **CODEX)

    def test_checkout(self):
        (self.root / ".git").rmdir()
        (self.root / ".git").touch()
        sub = self.root / "src"
        sub.mkdir()
        self.patch(
            "*** Add File: ../docs/./concepts/a.md\n+x",
            "docs/concepts/a.md",
            cwd=str(sub),
            parent_tool_use_id="shell",
            tool_target_is_remote=False,
        )
        self.patch(f"*** Delete File: {self.root}/README.md", "README.md")
        (sub / "alias").symlink_to("../README.md")
        self.patch("*** Update File: src/alias\n@@\n-x\n+y", "README.md")
        (sub / ".git").mkdir()
        self.patch("*** Delete File: README.md", cwd=str(sub))
        self.patch("*** Add File: src/main.rs\n+x", **CODEX)
        self.patch("*** Add File: ../README.md\n+x")
        self.patch("*** Delete File: README.md", tool_target_is_remote=True)
        (self.root / ".writer-guard").unlink()
        self.patch("*** Delete File: README.md")
        self.check("Write", {"file_path": str(sub / "lib.rs")}, **CLAUDE)

    def test_scope(self):
        for tool in ("Bash", "Read", "mcp__fs__Write", "NotebookEdit"):
            self.assertIsNone(re.search(HOOK["matcher"], tool))


if __name__ == "__main__":
    unittest.main()
