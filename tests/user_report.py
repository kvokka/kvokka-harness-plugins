#!/usr/bin/env python3
"""Feed events to the installed hooks without calling a model."""
import concurrent.futures
import json
import os
from pathlib import Path
import random
import re
import secrets
import subprocess
import tempfile
import unittest

PLUGINS = Path(__file__).resolve().parents[1] / "plugins"


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "o/sample"
        self.project.mkdir(parents=True)
        self.env = dict(HOME=tmp.name, TMPDIR=tmp.name, PATH=os.environ["PATH"])

    def feed(self, plugin, event, tool="", args=None, code=0, **fields):
        folder = PLUGINS / plugin
        hooks = json.loads((folder / "hooks/hooks.json").read_text())["hooks"]
        matches = [g for g in hooks.get(event, []) if re.search(g.get("matcher", ""), tool)]
        if not matches:
            self.assertEqual(code, 0, "expected a refusal")
            return ""
        [group] = matches
        [hook] = group["hooks"]
        data = dict(session_id="sample", cwd=str(self.project), hook_event_name=event, tool_name=tool,
                    tool_input=args or {}, tool_use_id="tool", **fields)
        result = subprocess.run(["sh", "-c", hook["command"]], env=self.env | {"CLAUDE_PLUGIN_ROOT": str(folder)},
                                cwd=self.project, text=True, input=json.dumps(data), capture_output=True, timeout=3)
        self.assertEqual(result.returncode, code, result.stderr)
        if code:
            self.assertFalse(result.stdout)
            return result.stderr
        if not result.stdout:
            return ""
        reply = json.loads(result.stdout)
        self.assertEqual(reply["hookSpecificOutput"]["hookEventName"], event)
        return reply["hookSpecificOutput"]["additionalContext"]

    def test_chat_and_follow_up_have_no_prompt_or_stop_hook(self):
        (self.project / "dirty").write_text("unrelated")
        self.assertFalse(self.feed("user-report", "UserPromptSubmit", prompt_id="p", prompt="Why?"))
        self.assertFalse(self.feed("user-report", "PostToolUse", "Read", prompt_id="p"))
        self.assertFalse(self.feed("user-report", "PostToolUse", "Bash", {"command": "git status"}, turn_id="t"))
        self.assertFalse(self.feed("user-report", "Stop", last_assistant_message="OK"))
        self.assertEqual(set(json.loads((PLUGINS / "user-report/hooks/hooks.json").read_text())["hooks"]),
                         {"PostToolUse"})

    def test_one_short_reminder_per_edited_request(self):
        for tool, key in (("Edit", "prompt_id"), ("apply_patch", "turn_id")):
            def edited():
                return self.feed("user-report", "PostToolUse", tool, **{key: tool})
            with concurrent.futures.ThreadPoolExecutor(3) as pool:
                reminders = [f.result() for f in [pool.submit(edited) for _ in range(3)]]
            [text] = filter(bool, reminders)
            self.assertLessEqual(len(text), 400)
            for word in ("problem", "outcome", "checks", "inline", "remain"):
                self.assertIn(word, text.lower())
            self.assertFalse(edited())
            self.assertTrue(self.feed("user-report", "PostToolUse", tool, **{key: tool + "2"}))

    def test_native_child_and_failed_edits_are_silent(self):
        for fields in (dict(agent_id="child"), dict(tool_response={"success": False})):
            self.assertFalse(self.feed("user-report", "PostToolUse", "apply_patch", turn_id="t", **fields))
        self.assertTrue(self.feed("user-report", "PostToolUse", "apply_patch", turn_id="t"))

    def test_shell_commit_and_read_only_history(self):
        output = "[main abc1234] sample"
        for args, response, key in (({"command": "git commit -m sample"}, {"stdout": output}, {"prompt_id": "p"}),
                                    ({"command": ["sh", "-lc", "git commit -m sample"]}, output, {"turn_id": "t"})):
            def call(command, result):
                return self.feed("user-report", "PostToolUse", "Bash", command, tool_response=result, **key)
            self.assertFalse(call({"command": "git log"}, response))
            self.assertFalse(call(args, "nothing to commit"))
            self.assertTrue(call(args, response))
            self.assertFalse(call(args, response))

    def test_only_the_helper_reads_capture_pixels(self):
        for tool, key in (("Read", "file_path"), ("view_image", "path"), ("ViewImage", "path")):
            for side in ("before", "after"):
                path = self.root / "before-after-example" / (side + ".png")
                def view(path, **kw):
                    return self.feed("before-after", "PreToolUse", tool, {key: str(path)}, **kw)
                self.assertIn("Markdown", view(path, code=2))
                self.assertFalse(view(path, agent_id="reviewer"))
                self.assertFalse(view(self.project / path.name))
                self.assertFalse(view(path.with_name("notes.md")))


if __name__ == "__main__":
    seed = int(os.environ.get("TEST_SEED", secrets.randbits(32)))
    print(f"TEST_SEED={seed}", flush=True)
    tests = list(unittest.defaultTestLoader.loadTestsFromTestCase(Report))
    random.Random(seed).shuffle(tests)
    raise SystemExit(not unittest.TextTestRunner().run(unittest.TestSuite(tests)).wasSuccessful())
