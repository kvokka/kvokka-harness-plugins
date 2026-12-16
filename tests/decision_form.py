#!/usr/bin/env -S uv run --no-config --script
# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = ["playwright==1.64.0"]
# ///
"""Talk MCP to the server the way each harness starts it."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from playwright.sync_api import sync_playwright

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/decision-form"
SERVER = json.loads((PLUGIN / ".mcp.json").read_text())["mcpServers"]["form"]
URI = "ui://decision-form/form.html"
DECISIONS = [
    {"topic": "Session storage", "question": "Where should we store sessions?",
     "context": "Sessions must survive a restart.\nWe already run Redis and Postgres.",
     "options": [{"title": "55A. Keep Redis", "detail": "Supports automatic expiry."}, {"title": "55B. Move to Postgres"}]},
    {"topic": "Sign-in method", "question": "How should people sign in?",
     "context": "Email delivery can take several minutes.",
     "options": [{"title": "56B. Sign in with passwords"}, {"title": "56A. Use email links"}]},
    {"topic": "Session lifetime", "question": "How long should sessions last?",
     "context": "People often share a device.", "options": [{"title": "7 days"}]},
]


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
            ("tools/call", call | {"arguments": {"decisions": [DECISIONS[0] | {"options": [{"detail": "no title"}]}]}}),
            ("tools/list2", {}))
        self.assertNotIn("isError", shown)
        self.assertIn("next message", shown["content"][0]["text"])
        self.assertTrue(empty["isError"] and untitled["isError"])
        self.assertEqual(unknown["code"], -32601)

    def test_decision_requires_topic_question_and_context(self):
        [tools] = self.ask(("tools/list", {}))
        schema = tools["tools"][0]["inputSchema"]["properties"]["decisions"]["items"]
        for key in ("topic", "question", "context"):
            self.assertIn(key, schema["required"])
            self.assertEqual(schema["properties"][key]["type"], "string")
            missing = DECISIONS[0].copy()
            del missing[key]
            for item in (missing, DECISIONS[0] | {key: "  "}, DECISIONS[0] | {key: 1}):
                [reply] = self.ask(("tools/call", dict(name="decide", arguments={"decisions": [item]})))
                self.assertTrue(reply["isError"])

    def test_built_in_look(self):
        page = self.page()
        self.assertIn(".eu-acc-trigger {", page)
        self.assertIn('<form class="eu-shell">', page)
        self.assertNotIn("/*look*/", page)

    def test_question_and_context_stay_with_the_selected_answer(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            host = browser.new_page()
            host.set_content("""<iframe></iframe><script>
              onmessage = ({data, source}) => {
                if (data.method === 'ui/message') window.answer = data.params.content[0].text;
                if (data.id) source.postMessage({jsonrpc: '2.0', id: data.id, result: {}}, '*');
              };
            </script>""")
            frame = host.frames[1]
            frame.set_content(self.page())
            host.evaluate("""decisions => frames[0].postMessage({jsonrpc: '2.0',
              method: 'ui/notifications/tool-input', params: {arguments: {decisions}}}, '*')""", DECISIONS)
            rows = frame.locator(".eu-acc-item")
            rows.nth(2).wait_for()
            first, second = rows.first, rows.nth(1)
            titles = frame.locator(".eu-acc-trigger span:nth-child(2)")
            self.assertEqual(titles.all_text_contents(), ["Keep Redis", "Sign in with passwords", "7 days"])
            self.assertTrue(first.locator(".df-question").is_hidden())
            first.get_by_role("button").click()
            group = first.get_by_role("group", name=DECISIONS[0]["question"])
            self.assertTrue(group.inner_text().startswith(DECISIONS[0]["question"] + "\n"))
            self.assertEqual(group.locator(".df-context").inner_text(), DECISIONS[0]["context"])
            recommended, other, custom = first.get_by_role("radio").all()
            field = first.locator("textarea")
            field.fill("One\nTwo\nThree\nFour\nFive")
            self.assertTrue(field.evaluate("el => el.scrollHeight <= el.clientHeight"))
            self.assertTrue(custom.is_checked() and not recommended.is_checked())
            self.assertEqual(titles.first.text_content(), "Session storage")
            self.assertEqual(first.locator(".eu-acc-jp").text_content(), "Your own answer")
            self.assertTrue(group.is_visible())
            field.fill("  ")
            self.assertTrue(recommended.is_checked())
            self.assertEqual(titles.first.text_content(), "Keep Redis")
            self.assertEqual(first.locator(".eu-acc-jp").text_content(), "")
            other.check()
            field.fill("Draft")
            field.fill("")
            self.assertTrue(other.is_checked())
            field.fill("Discarded draft")
            other.check()
            self.assertEqual(titles.first.text_content(), "55B. Move to Postgres")
            second.get_by_role("button").click()
            second.get_by_role("radio", name="56A. Use email links").check()
            second.get_by_role("radio", name="Your own answer").check()
            second.get_by_role("button").click()
            frame.get_by_text("Send", exact=True).click()
            self.assertTrue(second.locator("textarea").is_visible())
            answer = "Use a passkey.\nKeep email links for recovery.\nRemove passwords."
            second.locator("textarea").fill(f" {answer} ")
            second.get_by_role("button").click()
            self.assertEqual(titles.nth(1).text_content(), "Sign-in method")
            self.assertNotIn(answer, second.inner_text())
            second.get_by_role("button").click()
            self.assertEqual(second.locator("textarea").input_value(), f" {answer} ")
            self.assertEqual(second.locator(".df-question").inner_text(), DECISIONS[1]["question"])
            frame.get_by_text("Send", exact=True).click()
            frame.get_by_text("Sent.").wait_for()
            self.assertEqual(host.evaluate("window.answer"),
                             "My answers. Every decision I do not list stands as you recommended.\n"
                             f"1: 55B. Move to Postgres\n2: Sign-in method — {answer}")
            browser.close()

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
