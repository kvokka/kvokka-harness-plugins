#!/usr/bin/env python3
"""Run the installed hooks and the pipeline they give the agent, without a model."""

import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/short-output"
SECRET = "synthetic-input-canary"
LONG = "first\n" + "ok\n" * 3000 + "RuntimeError: missing fixture\n" + "ok\n" * 3000 + "last\n"
BASH = {"stdout": LONG, "stderr": "", "interrupted": False, "isImage": False}


class ShortOutput(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        root = shutil.copytree(PLUGIN, self.home / "plugin's directory")
        self.env = {"HOME": str(self.home), "TMPDIR": str(self.home), "PATH": os.path.dirname(sys.executable) + os.pathsep
                    + os.defpath, "CLAUDE_PLUGIN_ROOT": str(root), "TEST_SECRET": SECRET}
        self.shared = json.loads((root / "hooks/hooks.json").read_text())["hooks"]
        self.claude = json.loads((root / ".claude-plugin/plugin.json").read_text())["hooks"]

    def hook(self, name, **fields):
        [entry] = (self.shared | self.claude)[name]
        event = {"hook_event_name": name, "session_id": SECRET, **fields}
        run = subprocess.run(["sh", "-c", entry["hooks"][0]["command"]], input=json.dumps(event),
                             text=True, env=self.env, cwd=self.home, capture_output=True, timeout=3, check=True)
        self.assertEqual(run.stderr, "")
        self.assertNotIn(SECRET, run.stdout)
        if run.stdout:
            output = json.loads(run.stdout)["hookSpecificOutput"]
            self.assertEqual(output.pop("hookEventName"), name)
            return output

    def post(self, result=BASH, command=SECRET, **fields):
        return self.hook("PostToolUse", tool_input={"command": command}, tool_response=result,
                         **({"tool_name": "Bash"} | fields))

    def check_preview(self, text, original):
        self.assertLess(len(text.encode()), 4000)
        for part in ("first", "RuntimeError: missing fixture", "last", "truncated"):
            self.assertIn(part, text)
        path = Path(re.search(r"Full output: (.+)", text)[1])
        self.assertEqual(path.parent, self.home)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.read_bytes(), original.encode())

    def test_claude_replaces_only_long_streams(self):
        result = BASH | {"stderr": "warning", "returnCodeInterpretation": "No matches"}
        response = self.post(result)
        self.assertEqual(list(response), ["updatedToolOutput"])
        output = response["updatedToolOutput"]
        self.check_preview(output["stdout"], LONG)
        self.assertEqual(output | {"stdout": LONG}, result)
        self.assertEqual(len(list(self.home.glob("short-output-*"))), 1)

    def test_bypass(self):
        self.assertEqual(set(self.shared), {"SessionStart"})
        self.assertEqual(set(self.claude), {"PostToolUse"})
        matcher = self.claude["PostToolUse"][0]["matcher"]
        self.assertRegex("Bash", matcher)
        self.assertRegex("mcp__sample__log", matcher)
        self.assertNotRegex("Read", matcher)
        for field in ("interrupted", "isImage", "backgroundTaskId", "persistedOutputPath"):
            self.assertIsNone(self.post(BASH | {field: True}))
        self.assertIsNone(self.post(LONG, turn_id="turn"))
        self.assertIsNone(self.post(turn_id="turn"))
        self.assertIsNone(self.post(tool_name="Read"))
        self.assertIsNone(self.post(tool_name="mcp__sample__read"))
        self.assertIsNone(self.post(command="python3 start.py --session test --read-law shared laws/tests.md"))
        self.assertIsNone(self.post(command="cat instructions # full-output"))
        self.assertEqual(list(self.home.glob("short-output-*")), [])

    def test_only_named_mcp_text(self):
        name = "mcp__sample__log"
        self.assertIsNone(self.post(LONG, tool_name=name))
        self.env["SHORT_OUTPUT_MCP_TOOLS"] = "mcp__demo__report " + name
        self.assertIsNone(self.post(LONG, tool_name=name + "_private"))
        self.assertIsNone(self.post(LONG, tool_name=name, turn_id="turn"))
        block = {"type": "text", "text": LONG}
        for unsupported in ({"content": [block]}, [block, block], [{"type": "image", "data": LONG}]):
            self.assertIsNone(self.post(unsupported, tool_name=name))
        self.assertEqual(list(self.home.glob("short-output-*")), [])
        self.check_preview(self.post(LONG, tool_name=name)["updatedToolOutput"], LONG)
        [out] = self.post([block], tool_name=name)["updatedToolOutput"]
        self.assertEqual(out["type"], "text")
        self.check_preview(out["text"], LONG)

    def test_invalid_tool_list_cannot_enable_storage(self):
        self.env["SHORT_OUTPUT_MCP_TOOLS"] = "mcp__sample__log mcp__sample__*"
        with self.assertRaises(subprocess.CalledProcessError) as failure:
            self.post(LONG, tool_name="mcp__sample__log")
        self.assertIn("SHORT_OUTPUT_MCP_TOOLS", failure.exception.stderr)
        self.assertNotIn(SECRET, failure.exception.stderr)
        self.assertEqual(failure.exception.stdout, "")
        self.assertEqual(list(self.home.glob("short-output-*")), [])

    def pipeline(self, data, status, *, storage_error=False, prefix=""):
        note = self.hook("SessionStart", source="startup")["additionalContext"]
        self.assertIn("text()", note)
        self.assertIn("required", note)
        template = next(line for line in note.splitlines() if line.startswith("set -o pipefail"))
        producer = f"python3 -c 'import sys; sys.stderr.buffer.write(sys.stdin.buffer.read()); sys.exit({status})'"
        command = prefix + template.replace("COMMAND", producer)
        run = subprocess.run(["bash", "-c", command], cwd=self.home, input=data, env=self.env,
                             capture_output=True, timeout=3, check=False)
        self.assertEqual(run.returncode, status, run.stderr)
        if storage_error:
            self.assertIn(b"cannot save full log", run.stderr)
            self.assertNotIn(SECRET.encode(), run.stderr)
        else:
            self.assertEqual(run.stderr, b"")
        return run.stdout

    def test_failed_pipeline_preserves_reason_and_status(self):
        self.check_preview(self.pipeline(LONG.encode(), 37).decode(), LONG)

    def test_storage_error_drains_producer(self):
        data = LONG.encode() * 20
        self.assertEqual(self.pipeline(data, 23, storage_error=True, prefix="ulimit -f 8 && "), data)
        self.env["TMPDIR"] = str(self.home / "absent")
        self.assertEqual(self.pipeline(data, 23, storage_error=True), data)
        self.assertEqual(list(self.home.glob("short-output-*")), [])

    def test_repeated_tracebacks_and_long_lines(self):
        data = "x" * 90000 + "\n" + "Traceback\n" * 500 + "ValueError: missing fixture\n" + "y" * 90000
        out = self.pipeline(data.encode(), 1).decode()
        self.assertEqual(out.count("Traceback"), 1)
        self.assertIn("ValueError: missing fixture", out)
        self.assertLess(len(out), 4000)
        [log] = self.home.glob("short-output-*")
        self.assertEqual(log.read_bytes(), data.encode())

    def test_byte_boundary_and_unique_files(self):
        for n in (3999, 4000):
            self.assertIsNone(self.post(BASH | {"stdout": "x" * n}))
            self.assertEqual(self.pipeline(b"x" * n, 0), b"x" * n)
        data = "猫" * 1333 + "ab"
        first = self.pipeline(data.encode(), 0).decode()
        second = self.post(BASH | {"stdout": "", "stderr": data})["updatedToolOutput"]["stderr"]
        for preview in (first, second):
            self.assertIn("truncated", preview)
        files = list(self.home.glob("short-output-*"))
        self.assertEqual(len(files), 2)
        for file in files:
            self.assertEqual(file.read_text(), data)


if __name__ == "__main__":
    seed = int(os.environ.get("TEST_SEED", secrets.randbits(32)))
    print(f"TEST_SEED={seed}", flush=True)
    cases = list(unittest.defaultTestLoader.loadTestsFromTestCase(ShortOutput))
    random.Random(seed).shuffle(cases)
    sys.exit(not unittest.TextTestRunner().run(unittest.TestSuite(cases)).wasSuccessful())
