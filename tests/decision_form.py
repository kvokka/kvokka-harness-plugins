#!/usr/bin/env python3
"""Talk MCP to the server the way each harness starts it."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/decision-form"
SERVER = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["form"]
URI = "ui://decision-form/form.html"
DECISIONS = [{"options": [{"title": "Keep Redis", "detail": "It is there."}, {"title": "Move to Postgres"}]}]


class DecisionForm(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def ask(self, *requests, codex=False):
        """Answers to the requests; a notification gets none."""
        env = os.environ | {"HOME": str(self.tmp)}
        if codex:  # Codex starts the server in the plugin's root and expands nothing
            args, cwd = SERVER["args"], PLUGIN / SERVER["cwd"]
        else:  # Claude puts the root in place of the variable and starts the server in the project
            args, cwd = [arg.replace("${CLAUDE_PLUGIN_ROOT}", str(PLUGIN)) for arg in SERVER["args"]], self.tmp
        lines = "".join(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n"
                        for i, (method, params) in enumerate(requests))
        proc = subprocess.run([SERVER["command"], *args], cwd=cwd, env=env, input=lines + '{"method": "initialized"}\n',
                              text=True, capture_output=True, check=True)
        replies = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([reply["id"] for reply in replies], list(range(len(requests))))
        return [reply.get("result", reply.get("error")) for reply in replies]

    def page(self):
        [read] = self.ask(("resources/read", {"uri": URI}))
        [content] = read["contents"]
        self.assertEqual(content["mimeType"], "text/html;profile=mcp-app")
        return content["text"]

    def test_both_harnesses_reach_the_tool_and_its_form(self):
        version = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())["version"]
        for codex in (False, True):
            started, tools, resources = self.ask(("initialize", {"protocolVersion": "2025-06-18"}), ("tools/list", {}),
                                                 ("resources/list", {}), codex=codex)
            self.assertEqual(started["protocolVersion"], "2025-06-18")
            self.assertEqual(started["serverInfo"], {"name": "decision-form", "version": version})
            [tool] = tools["tools"]
            self.assertEqual(tool["_meta"], {"ui": {"resourceUri": URI}})
            self.assertEqual([resource["uri"] for resource in resources["resources"]], [URI])

    def test_call(self):
        call = dict(name="decide", arguments={"decisions": DECISIONS})
        shown, empty, untitled, unknown = self.ask(
            ("tools/call", call), ("tools/call", call | {"arguments": {"decisions": []}}),
            ("tools/call", call | {"arguments": {"decisions": [{"options": [{"detail": "no title"}]}]}}),
            ("tools/list2", {}))
        self.assertNotIn("isError", shown)
        self.assertIn("next message", shown["content"][0]["text"])
        self.assertTrue(empty["isError"] and untitled["isError"])
        self.assertEqual(unknown["code"], -32601)

    def test_built_in_look(self):
        page = self.page()
        self.assertIn(".eu-acc-trigger {", page)
        self.assertIn('<form class="eu-shell">', page)
        self.assertNotIn("/*look*/", page)

    def test_the_user_styles_the_form(self):
        config = self.tmp / ".config/decision-form"
        config.mkdir(parents=True)
        (config / "data").write_text('theme=mono fui\nx="<\n')
        self.assertIn('<form class="eu-shell" data-theme="mono" data-fui="" data-x="&quot;&lt;">', self.page())
        (config / "style.css").write_text(".eu-accordion{color:red}")
        page = self.page()
        self.assertIn(".eu-accordion{color:red}", page)
        self.assertNotIn(".eu-acc-trigger {", page)
        self.assertIn(".df-option {", page)
        (config / "style.css").write_bytes(b"\xff")
        [unreadable] = self.ask(("resources/read", {"uri": URI}))
        self.assertIn("decode", unreadable["message"])


if __name__ == "__main__":
    unittest.main()
