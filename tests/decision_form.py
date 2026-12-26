#!/usr/bin/env -S uv tool run --no-config --python >=3.11,<3.15 --with playwright==1.64.0 python
# Not `uv run --script`: uv keys that environment by the script's path, so every copy would get its own.
"""Talk MCP to the server the way each harness starts it."""

import json
import os
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            tool, view = tools["tools"]
            self.assertEqual(tool["_meta"], {"ui": {"resourceUri": URI}})
            self.assertEqual(view["_meta"], {"ui": {"visibility": ["app"]}})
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

    def test_text_scales_with_the_theme_on_a_narrow_screen(self):
        config = self.tmp / ".config/decision-form"
        config.mkdir(parents=True)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            theme = ".eu-acc-trigger {font-size:16px} .eu-acc-panel {font-size:12.5px} .eu-textarea {font-size:13px}"
            for sheet, heading, body in [(None, 14, 14), (theme, 16, 12.5)]:
                if sheet:
                    (config / "style.css").write_text(sheet)
                page = browser.new_page(viewport={"width": 320, "height": 640})
                page.set_content(self.page())
                page.evaluate("""decisions => postMessage({jsonrpc: '2.0',
                  method: 'ui/notifications/tool-input', params: {arguments: {decisions}}}, '*')""", DECISIONS[:1])
                page.locator(".eu-acc-trigger").click()
                for selector in [".df-title", ".df-question", ".df-context", ".df-option b", ".df-option span", "textarea"]:
                    size = page.locator(selector).first.evaluate("el => parseFloat(getComputedStyle(el).fontSize)")
                    self.assertAlmostEqual(size, 1.4 * (heading if selector == ".df-title" else body), msg=selector)
                self.assertEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
                page.close()
            browser.close()

    def test_view_expiry(self):
        with patch("sys.stdin", []), patch.dict(os.environ, HOME=str(self.tmp)):
            server = runpy.run_path(str(PLUGIN / "server"))
        view, page, views = server["form_view"], server["page"], server["views"]
        with patch("time.monotonic", return_value=0) as clock:
            page()
            page()
            page()
            edited, idle, sent = views
            view(dict(id=sent, revision=1, sent=True))
            clock.return_value = 3600
            view(dict(id=edited, revision=2, rows=[{"text": "draft"}]))
            clock.return_value = 86400 - 1
            self.assertTrue(view(dict(id=sent))["_meta"]["sent"])
            self.assertIn("_meta", view(dict(id=idle)))
            view(dict(id=edited, revision=1, rows=[]))  # stale edits do not extend the lifetime
            clock.return_value = 86400
            self.assertEqual(view(dict(id=edited))["_meta"]["rows"], [{"text": "draft"}])
            self.assertEqual(list(views), [edited])
            clock.return_value += 3600
            page()
            self.assertNotIn(edited, views)
            self.assertTrue(view(dict(id=edited, revision=3, rows=[]))["isError"])

    def test_remount_in_a_sandboxed_chat(self):
        with subprocess.Popen(["python3", "server"], cwd=PLUGIN, env=os.environ | {"HOME": str(self.tmp)},
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as server, \
                sync_playwright() as playwright:
            def rpc(message):
                server.stdin.write(json.dumps(message) + "\n")
                server.stdin.flush()
                return json.loads(server.stdout.readline())

            def snapshot():
                read = rpc(dict(jsonrpc="2.0", id=1, method="resources/read", params={"uri": URI}))
                return read["result"]["contents"][0]["text"]

            browser = playwright.chromium.launch()
            host = browser.new_page()
            host.expose_function("rpc", rpc)
            host.set_content("""<script>
              window.mount = html => {
                const frame = document.createElement('iframe');
                frame.sandbox = 'allow-scripts allow-forms';
                frame.srcdoc = html;
                document.body.replaceChildren(frame);
              };
              onmessage = async ({data, source}) => {
                const reply = {jsonrpc: '2.0', id: data.id, result: {}};
                if (data.method === 'ui/initialize') reply.result.hostCapabilities = {serverTools: {}};
                else if (data.method === 'ui/notifications/initialized') {
                  source.postMessage({jsonrpc: '2.0', method: 'ui/notifications/tool-input',
                    params: {arguments: {decisions}}}, '*');
                  return;
                } else if (data.method === 'tools/call') {
                  const response = await rpc(data);
                  source.postMessage(response, '*');
                  window.saved = data.params.arguments;
                  return;
                } else if (data.method === 'ui/message') {
                  if (!window.approved) reply.result.isError = true;
                  else window.answer = data.params.content[0].text;
                } else return;
                source.postMessage(reply, '*');
              };
            </script>""")
            host.evaluate("rows => window.decisions = rows", DECISIONS)
            original = snapshot()
            host.evaluate("mount", original)
            form = host.frame_locator("iframe")
            first, second = (form.locator(".eu-acc-item").nth(i) for i in range(2))
            field = first.locator("textarea")
            first.get_by_role("button").click()
            other = first.get_by_role("radio", name="55B. Move to Postgres")
            other.check()
            draft = "  Try both.\nCompare latency.  "
            field.fill(draft)
            host.wait_for_function("text => window.saved?.rows?.[0].text === text", arg=draft)
            edit = host.evaluate("window.saved")

            def replay_edit():
                rpc(dict(jsonrpc="2.0", id=2, method="tools/call", params={"name": "form_view", "arguments": edit}))

            host.evaluate("mount", snapshot())  # another thread, identical questions
            first.get_by_role("button").click()
            self.assertEqual(field.input_value(), "")
            host.evaluate("mount", original)
            field.wait_for()
            self.assertEqual(field.input_value(), draft)
            self.assertTrue(first.get_by_role("radio", name="Your own answer").is_checked())
            field.fill("")
            self.assertTrue(other.is_checked())
            second.get_by_role("button").click()
            second.locator("textarea").fill("Use a passkey.")
            submit = form.get_by_text("Send", exact=True)
            submit.click()
            form.get_by_text("This client did not take").wait_for()
            replay_edit()  # a late update must not undo the second answer
            host.evaluate("mount", original)
            self.assertEqual(second.locator("textarea").input_value(), "Use a passkey.")
            self.assertTrue(other.is_checked())
            host.evaluate("window.approved = true")
            submit.click()
            host.wait_for_function("window.saved.sent")
            self.assertIn("1: 55B. Move to Postgres\n2: Sign-in method — Use a passkey.", host.evaluate("answer"))
            replay_edit()  # or bring back a sent draft
            host.evaluate("mount", original)
            form.get_by_text("Sent.", exact=True).wait_for()
            self.assertTrue(submit.is_disabled())
            self.assertEqual(form.locator("textarea").count(), 0)
            host.evaluate("mount", self.page())  # another server process created this page
            form.get_by_text("Draft unavailable.").wait_for()
            self.assertTrue(submit.is_enabled())
            browser.close()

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
