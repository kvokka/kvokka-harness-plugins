#!/usr/bin/env python3
"""Exercise the installed hook with synthetic T3 projections and a recording RPC transport."""
import base64
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unittest


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, T3CODE_HOME=tmp.name, CLAUDE_PLUGIN_DATA=tmp.name, USER_REPORT_DELIVERY="inline",
                        USER_REPORT_DIR=tmp.name)
        plugin = self.root / "owner's installation"
        shutil.copytree(Path(__file__).resolve().parents[1] / "plugins/user-report", plugin)
        self.plugin = plugin
        self.env["CLAUDE_PLUGIN_ROOT"] = str(plugin)
        hooks = json.loads((plugin / "hooks/hooks.json").read_text())["hooks"]
        self.commands = {event: groups[0]["hooks"][0]["command"] for event, groups in hooks.items()}
        # The harness starts hooks in the project. Its settings for Bun must neither run code in the hook nor reach it.
        self.project = self.root / "checkout"
        self.project.mkdir()
        (self.project / "bunfig.toml").write_text('preload = ["./preload.js"]')
        (self.project / "preload.js").write_text(f"require('fs').writeFileSync({json.dumps(str(self.root / 'preloaded'))}, '')")
        (self.project / ".env").write_text("T3CODE_HOME=/nonexistent\nUSER_REPORT_MASCOT_PERCENT=100\n")
        (plugin / "t3.mjs").write_text("""
          import { appendFileSync } from 'node:fs'
          export function dispatch(home, actions) {
            for (const cmd of actions) appendFileSync(home + '/calls', JSON.stringify(cmd) + '\\n')
          }
        """)
        (self.root / "userdata").mkdir()
        self.db = sqlite3.connect(self.root / "userdata/statev2.sqlite")
        self.addCleanup(self.db.close)
        self.db.executescript("""
          CREATE TABLE orchestration_v2_projection_provider_turns
            (provider_turn_id, provider_thread_id, run_attempt_id, node_id, thread_id);
          CREATE TABLE orchestration_v2_projection_provider_threads (provider_thread_id, payload_json);
          CREATE TABLE orchestration_v2_projection_run_attempts (attempt_id, run_id, root_node_id);
          CREATE TABLE orchestration_v2_projection_runs (run_id, thread_id, ordinal, status, payload_json);
          CREATE TABLE orchestration_v2_projection_threads (thread_id, deleted_at, payload_json);
          CREATE TABLE orchestration_v2_projection_turn_items (run_id, type, status, payload_json);
        """)
        self.add("source", "turn", "parent")
        self.stop = dict(hook_event_name="Stop", last_assistant_message="Original answer")

    def add(self, run, turn, thread):
        model = dict(instanceId="local", model="test")
        self.db.execute("INSERT INTO orchestration_v2_projection_provider_turns VALUES(?,?,?,?,?)",
                        ("provider-turn:provider:codex:native-turn:" + turn, run, run, run, thread))
        self.db.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES(?,?)",
                        (run, json.dumps(dict(nativeThreadRef=dict(nativeId="session")))))
        self.db.execute("INSERT INTO orchestration_v2_projection_run_attempts VALUES(?,?,?)", (run, run, run))
        self.db.execute("INSERT INTO orchestration_v2_projection_runs VALUES(?,?,1,'running',?)",
                        (run, thread, json.dumps(dict(activeAttemptId=run, modelSelection=model, userMessageId=thread + ":request"))))
        self.db.execute("INSERT INTO orchestration_v2_projection_threads VALUES(?,NULL,?)",
                        (thread, json.dumps(dict(lineage={}, modelSelection=model))))
        self.db.commit()

    def feed(self, event, code=0, **fields):
        data = dict(session_id="session", turn_id="turn", **event)
        data.update(fields)
        result = subprocess.run(["sh", "-c", self.commands[data["hook_event_name"]]], env=self.env, text=True, cwd=self.project,
                                input=json.dumps(data), capture_output=True, check=False, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertFalse((self.root / "preloaded").exists())
        return result.stdout

    def calls(self, count, timeout=5):
        path = self.root / "calls"
        for _ in range(timeout * 25):
            lines = path.read_text().splitlines() if path.exists() else []
            if len(lines) >= count:
                break
            time.sleep(.04)
        self.assertEqual(len(lines), count)
        return list(map(json.loads, lines))

    def test_delivery(self):
        self.assertEqual(self.feed(self.stop), "")
        time.sleep(.2)
        self.calls(0)
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        fork, send = self.calls(2)
        self.assertEqual(fork["sourcePoint"], {"type": "run", "runId": "source"})
        self.assertTrue(fork["sideChat"])
        self.assertEqual(send["type"], "message.dispatch")
        self.assertEqual(send["threadId"], "user-report-turn")
        self.assertEqual(send["modelSelection"]["instanceId"], "local")
        self.add("report", "child", send["threadId"])
        self.feed(self.stop)
        self.feed(self.stop, turn_id="child")
        self.db.execute("""INSERT INTO orchestration_v2_projection_turn_items VALUES
            ('report','dynamic_tool','completed','{"output":{"htmlRender":{"attachmentId":"card"}}}')""")
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        link = self.calls(3)[-1]
        self.assertEqual(link["type"], "thread.created.record")
        self.assertEqual((link["parentRunId"], link["targetRunId"]), ("source", "report"))
        self.assertEqual(link["parentThreadId"], "parent")
        self.assertEqual(link["targetThreadId"], send["threadId"])

    def inline(self, mode, stale=False, newer=False):
        self.db.execute("UPDATE orchestration_v2_projection_threads SET payload_json=json_set(payload_json, '$.runtimeMode', ?)", (mode,))
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        self.feed(self.stop)
        send = self.calls(2)[-1]
        self.add("report", "child", send["threadId"])
        if newer:
            self.db.execute("INSERT INTO orchestration_v2_projection_runs VALUES('later','parent',2,'running','{}')")
        page = "<p>Private report layout</p>"
        preview = dict(toolName="t3-code.html_preview", input=dict(html="draft" if stale else page),
                       output=dict(content=[dict(type="image", mimeType="image/png", data=base64.b64encode(b"png").decode())]))
        render = dict(toolName="t3-code.html_render", input=dict(html=page, height=300),
                      output=dict(htmlRender=dict(attachmentId="card")))
        for item in (preview, render):
            self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES('report','dynamic_tool','completed',?)",
                            (json.dumps(item),))
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        show = self.calls(3)[-1]
        if newer or stale or self.env["USER_REPORT_DELIVERY"] == "panel":
            self.assertEqual(show["type"], "thread.created.record")
            self.assertEqual(show["parentRunId"], "source")
            return
        self.assertEqual(show["type"], "message.dispatch")
        self.assertEqual(show["threadId"], "parent")
        self.assertNotIn(page, str(show))
        self.db.execute("UPDATE orchestration_v2_projection_runs SET payload_json=json_set(payload_json,'$.userMessageId',?) WHERE run_id='source'",
                        (show["messageId"],))
        html = mode == "full-access"
        path = self.root / ("user-report-turn.html" if html else "user-report-turn.png")
        self.assertEqual(path.read_text(), page if html else "png")
        item = dict(input=dict(path=str(path)), output=dict(htmlRender=dict(attachmentId="parent-card"))) if html else dict(text=f"![Report]({path})")
        self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES('source',?,'completed',?)",
                        ("dynamic_tool" if html else "assistant_message", json.dumps(item)))
        self.db.commit()
        context = json.loads(self.feed(dict(hook_event_name="UserPromptSubmit")))["hookSpecificOutput"]["additionalContext"]
        self.assertIn(str(path), context)
        self.assertNotIn(page, context)
        tool = dict(hook_event_name="PreToolUse", tool_name="mcp__t3_code__html_render", tool_input=dict(path=str(path)))
        self.feed(tool, 2, tool_name="mcp__t3_code__pull_request_update")
        self.feed(tool, 2, tool_input=dict(path="other"))
        self.feed(tool, 0 if html else 2)
        self.feed(tool, 2)
        self.assertEqual(self.feed(self.stop), "")
        self.calls(3)

    def test_inline_html(self):
        self.inline("full-access")

    def test_inline_png(self):
        self.inline("approval-required")

    def test_stale_preview(self):
        self.inline("approval-required", stale=True)

    def test_new_message_during_render(self):
        self.inline("full-access", newer=True)

    def test_panel(self):
        self.env["USER_REPORT_DELIVERY"] = "panel"
        self.inline("full-access")

    def finish(self, run, text):
        self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES(?, 'assistant_message', 'completed', ?)",
                        (run, json.dumps(dict(phase="final_answer", text=text))))
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed' WHERE run_id=?", (run,))
        self.db.commit()

    def test_prompts_reload_and_skip(self):
        self.finish("source", "5")
        self.feed(self.stop)
        send = self.calls(2)[-1]
        self.add("report", "child", send["threadId"])
        prompt = dict(hook_event_name="UserPromptSubmit")
        for label in ("First rule", "Edited rule"):
            (self.root / "fork.md").write_text(label)
            self.assertIn(label, self.feed(prompt, turn_id="child"))
            self.assertEqual(self.feed(prompt), "")
        self.finish("report", "SKIP")
        time.sleep(1.2)
        self.calls(2)

    def test_repository_prompts(self):
        self.add("report", "child", "user-report-turn")
        self.db.execute("""UPDATE orchestration_v2_projection_runs SET payload_json=json_set(
            payload_json,'$.userMessageId','user-report-turn:show:text:0') WHERE run_id='source'""")
        self.db.commit()
        (self.root / "user-report-turn.md").write_text("Report body")
        self.env["USER_REPORT_MASCOT_PERCENT"] = "100"
        profile = self.root / "profile"
        profile.mkdir()
        self.env["USER_REPORT_DIR"] = str(profile)
        (profile / "fork.md").write_text("Profile fork {{mascotCommand}}")
        (profile / "display.md").write_text("Profile display")
        repo = self.root / "project"
        worktree = self.root / "linked checkout"
        subprocess.run(["git", "init", "-q", repo], check=True)
        subprocess.run(["git", "-C", repo, "worktree", "add", "-q", "--orphan", "-b", "other", worktree], check=True)
        nested = worktree / "src"
        nested.mkdir()
        local = worktree / ".user-report"
        local.mkdir()
        (local / "fork.md").write_text("Local fork")

        def context(cwd, turn="child"):
            output = self.feed(dict(hook_event_name="UserPromptSubmit"), cwd=str(cwd), turn_id=turn)
            return json.loads(output)["hookSpecificOutput"]["additionalContext"]

        self.assertTrue(context(nested).startswith("Local fork\nReturn exactly SKIP"))
        self.feed(dict(hook_event_name="PreToolUse", tool_name="mcp__t3_code__html_preview"),
                  cwd=str(nested), turn_id="child", tool_input=dict(html="<p>Title</p>"))
        self.assertIn("Profile display", context(nested, "turn"))
        (local / "display.md").write_text("Local {{delivery}} end")
        self.assertRegex(context(nested, "turn"), r"(?s)^Local .*Report body.* end$")
        self.assertIn("Profile fork", context(repo))
        (local / "fork.md").unlink()
        self.assertIn("Profile fork", context(nested))
        (profile / "fork.md").unlink()
        self.assertIn("group sums", context(nested))

    def test_ignore_non_repository_and_symlink_prompts(self):
        self.add("report", "child", "user-report-turn")
        (self.root / "fork.md").write_text("Profile fork")
        outside = self.root / ".user-report"
        outside.mkdir()
        (outside / "fork.md").write_text("Private")
        repo = self.root / "repo"
        subprocess.run(["git", "init", "-q", repo], check=True)
        local = repo / ".user-report"
        local.symlink_to(outside)
        prompt = dict(hook_event_name="UserPromptSubmit")
        for cwd in (self.root, repo):
            self.assertIn("Profile fork", self.feed(prompt, turn_id="child", cwd=str(cwd)))
        local.unlink()
        local.mkdir()
        (local / "fork.md").symlink_to(outside / "fork.md")
        self.assertIn("Profile fork", self.feed(prompt, turn_id="child", cwd=str(repo)))

    def test_identical_text_needs_no_display_turn(self):
        self.finish("source", "Import 3 → 0.  \nExport 2 → 1.")
        self.feed(self.stop)
        self.add("report", "child", self.calls(2)[-1]["threadId"])
        self.finish("report", "TEXT\nImport 3 → 0.\nExport 2 → 1.")
        time.sleep(1.2)
        self.calls(2)
        self.assertFalse((self.root / "user-report-turn.md").exists())

    def test_text_delivery(self):
        self.finish("source", "A change")
        self.feed(self.stop)
        self.add("report", "child", self.calls(2)[-1]["threadId"])
        self.finish("report", "TEXT\nOld → new")
        show = self.calls(3)[-1]
        self.assertEqual(show["messageId"], "user-report-turn:show:text:0")
        self.db.execute("UPDATE orchestration_v2_projection_runs SET payload_json=json_set(payload_json,'$.userMessageId',?) WHERE run_id='source'",
                        (show["messageId"],))
        self.finish("source", "Old → new")
        for rule in ("One {{delivery}}", "Two"):
            (self.root / "display.md").write_text(rule)
            context = json.loads(self.feed(dict(hook_event_name="UserPromptSubmit")))["hookSpecificOutput"]["additionalContext"]
            self.assertIn(rule[:3], context)
            self.assertIn("Old → new", context)
            self.assertNotIn("{{delivery}}", context)
        self.feed(dict(hook_event_name="PreToolUse", tool_name="Bash"), 2)
        self.feed(self.stop)
        self.calls(3)

    def capture(self, missing=False):
        self.finish("source", "Changed")
        self.feed(self.stop)
        fork, send = self.calls(2)
        self.assertEqual(fork["type"], "thread.fork")
        self.assertEqual(send["type"], "message.dispatch")
        self.add("report", "child", send["threadId"])
        tool = dict(hook_event_name="PreToolUse")
        for name in ("Bash", "exec_command", "write_stdin"):
            self.assertEqual(self.feed(tool, turn_id="child", tool_name=name,
                                       tool_input=dict(command="git log -1")), "")
        # The fork can reject the first capture and select a different checked pair.
        paths = [f"/tmp/before-after-pair/{side}.png" for side in ("before", "after")]
        for path in ["/tmp/before-after-draft/before.png", *paths[:1 if missing else 2]]:
            self.feed(tool, turn_id="child", tool_name="view_image", tool_input=dict(path=path))
            self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES('report','dynamic_tool','completed',?)",
                            (json.dumps(dict(toolName="view_image", input=dict(path=path))),))
            self.db.commit()
        markdown = f"![Before]({paths[0]})\n![After]({paths[1]})"
        self.finish("report", "TEXT\n" + markdown)
        if missing:
            time.sleep(1.2)
            self.calls(2)
            return
        show = self.calls(3)[-1]
        self.assertEqual(show["messageId"], "user-report-turn:show:text:0")
        self.assertEqual(show["threadId"], "parent")
        self.db.execute("UPDATE orchestration_v2_projection_runs SET payload_json=json_set(payload_json,'$.userMessageId',?) WHERE run_id='source'",
                        (show["messageId"],))
        self.finish("source", markdown)
        delivery = self.feed(dict(hook_event_name="UserPromptSubmit"))
        for path in paths:
            self.assertIn(path, delivery)
        self.assertNotIn("draft", delivery)
        self.feed(tool, 2, tool_name="Bash")

    def test_capture(self):
        self.capture()

    def test_unchecked_pair_is_not_published(self):
        self.capture(missing=True)

    def test_skip(self):
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='interrupted'")
        self.db.commit()
        for fields in (dict(turn_id=None), dict(session_id="wrong"), dict(agent_id="child"),
                       dict(stop_hook_active=True), dict(last_assistant_message=""), {}):
            self.assertEqual(self.feed(self.stop, **fields), "")
        time.sleep(.2)
        self.calls(0)
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.execute("INSERT INTO orchestration_v2_projection_runs VALUES('later','parent',2,'running','{}')")
        self.db.commit()
        self.feed(self.stop)
        time.sleep(.2)
        self.calls(0)

    def test_mascot_frequency(self):
        # Stable report IDs on either side of the default 3% threshold (2.97% and 3.05%).
        self.add("first", "a", "user-report-160")
        self.add("second", "b", "user-report-291")
        prompt = dict(hook_event_name="UserPromptSubmit")
        preview = dict(hook_event_name="PreToolUse", tool_name="mcp__t3_code__html_preview")
        svg = (self.plugin / "mascot.svg").read_text()
        self.env.pop("USER_REPORT_MASCOT_PERCENT", None)
        for rate, selected in [(None, "a"), ("0", ""), ("100", "ab"), ("3.1", "ab"),
                               ("-1", "a"), ("101", "a"), ("invalid", "a"), ("", "a")]:
            if rate is not None:
                self.env["USER_REPORT_MASCOT_PERCENT"] = rate
            for turn in "ab":
                with self.subTest(rate=rate, turn=turn):
                    context = self.feed(prompt, turn_id=turn)
                    self.assertNotIn("{{", context)
                    self.assertEqual("mascot.svg" in context, turn in selected)
                    self.assertIn("group sums", context)
                    self.feed(preview, 2 if turn in selected else 0, turn_id=turn, tool_input=dict(html="<h1>Title</h1>"))
                    self.feed(preview, 0 if turn in selected else 2, turn_id=turn, tool_input=dict(html=svg))

        self.db.execute("""INSERT INTO orchestration_v2_projection_turn_items VALUES
            ('second','dynamic_tool','completed','{"toolName":"t3-code.html_preview"}')""")
        self.db.commit()
        render = dict(hook_event_name="PreToolUse", tool_name="mcp__t3_code__html_render")
        self.feed(render, 2, turn_id="b", tool_input=dict(html=svg))
        self.feed(render, turn_id="b", tool_input=dict(html="<h1>Title</h1>"))

    def test_isolation(self):
        self.env["USER_REPORT_MASCOT_PERCENT"] = "100"
        self.add("report", "child", "user-report-turn")
        prompt = dict(hook_event_name="UserPromptSubmit")
        self.assertEqual(self.feed(prompt), "")
        context = json.loads(self.feed(prompt, turn_id="child"))["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("{{mascotCommand}}", context)
        command = json.loads(re.search(r"exec_command\(\{cmd: (.+?)\}\)", context)[1])
        mascot = subprocess.check_output(["sh", "-c", command], text=True).strip()
        self.assertIn("prefers-reduced-motion", mascot)
        self.assertNotIn(mascot, context)
        self.assertIn("before-after", context)
        tool = dict(hook_event_name="PreToolUse", tool_input=dict(html="<p>test</p>"))
        self.assertEqual(self.feed(tool, tool_name="Bash"), "")
        self.db.execute("""UPDATE orchestration_v2_projection_threads
            SET payload_json=json_set(payload_json,'$.lineage.parentThreadId','parent')
            WHERE thread_id='user-report-turn'""")
        self.db.commit()
        self.feed(tool, turn_id="child", tool_name="mcp__t3_code__t3_thread_read", tool_input=dict(threadId="parent"))
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__t3_thread_read", tool_input=dict(threadId="other"))
        for name in ("mcp__t3_code__pull_request_update", "mcp__t3_code__t3_thread_send",
                     "mcp__t3_code__html_render", "mcp__other__html_preview"):
            self.feed(tool, 2, turn_id="child", tool_name=name)
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_preview", tool_input=dict(path="file"))
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_preview")
        tool["tool_input"]["html"] += mascot
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_preview",
                  tool_input=dict(html=mascot + "<style>p { color: var(--muted) }</style>"))
        for method in ("html_preview", "html_render"):
            self.feed(tool, turn_id="child", tool_name="mcp__t3_code__" + method)
            if method == "html_render":
                self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_render")
            self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES('report','dynamic_tool','completed',?)",
                            (json.dumps(dict(toolName="t3-code." + method)),))
            self.db.commit()
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_render")


if __name__ == "__main__":
    unittest.main()
