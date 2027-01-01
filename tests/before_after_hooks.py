#!/usr/bin/env python3
"""Exercise the installed image hook without starting a model."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/before-after"


class CaptureHook(unittest.TestCase):
    def test_only_the_helper_reads_capture_pixels(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(HOME=home, PATH=os.environ["PATH"], CLAUDE_PLUGIN_ROOT=str(PLUGIN))
            hooks = json.loads((PLUGIN / "hooks/hooks.json").read_text())["hooks"]
            self.assertEqual(set(hooks), {"PreToolUse"})
            [group] = hooks["PreToolUse"]
            [hook] = group["hooks"]
            for tool, key in (("Read", "file_path"), ("view_image", "path"), ("ViewImage", "path")):
                self.assertRegex(tool, group["matcher"])
                for side in ("before", "after"):
                    path = Path(home) / "before-after-example" / (side + ".png")
                    for file, child, code in ((path, False, 2), (path, True, 0),
                                              (Path(home) / path.name, False, 0),
                                              (path.with_name("notes.md"), False, 0)):
                        event = dict(hook_event_name="PreToolUse", tool_name=tool, tool_input={key: str(file)})
                        if child:
                            event["agent_id"] = "reviewer"
                        result = subprocess.run(["sh", "-c", hook["command"]], cwd=home, env=env, text=True,
                                                input=json.dumps(event), capture_output=True, timeout=3)
                        self.assertEqual(result.returncode, code, result.stderr)
                        self.assertFalse(result.stdout)
                        if code:
                            self.assertIn("Markdown", result.stderr)


if __name__ == "__main__":
    unittest.main()
