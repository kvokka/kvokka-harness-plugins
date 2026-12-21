#!/usr/bin/env python3
"""Exercise the installed hook with synthetic T3 projections and a recording RPC transport."""
import base64
import json
import os
from pathlib import Path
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
        plugin = self.root / "installed"
        shutil.copytree(Path(__file__).resolve().parents[1] / "plugins/user-report", plugin)
        self.hook = plugin / "hooks/report.mjs"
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
        result = subprocess.run(["node", self.hook], env=self.env, text=True,
                                input=json.dumps(data), capture_output=True, check=False, timeout=5)
        self.assertEqual(result.returncode, code, result.stderr)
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
        fork, mode, send = self.calls(3)
        self.assertEqual(fork["sourcePoint"], {"type": "run", "runId": "source"})
        self.assertTrue(fork["sideChat"])
        self.assertEqual(mode["runtimeMode"], "approval-required")
        self.assertEqual(send["threadId"], "user-report-turn")
        self.assertEqual(send["modelSelection"]["instanceId"], "local")
        self.add("report", "child", send["threadId"])
        self.feed(self.stop)
        self.feed(self.stop, turn_id="child")
        self.db.execute("""INSERT INTO orchestration_v2_projection_turn_items VALUES
            ('report','dynamic_tool','completed','{"output":{"htmlRender":{"attachmentId":"card"}}}')""")
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        link = self.calls(4)[-1]
        self.assertEqual(link["type"], "thread.created.record")
        self.assertEqual((link["parentRunId"], link["targetRunId"]), ("source", "report"))
        self.assertEqual(link["parentThreadId"], "parent")
        self.assertEqual(link["targetThreadId"], send["threadId"])

    def inline(self, mode, stale=False, newer=False):
        self.db.execute("UPDATE orchestration_v2_projection_threads SET payload_json=json_set(payload_json, '$.runtimeMode', ?)", (mode,))
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='completed'")
        self.db.commit()
        self.feed(self.stop)
        send = self.calls(3)[-1]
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
        show = self.calls(4)[-1]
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
        self.calls(4)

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
        send = self.calls(3)[-1]
        self.add("report", "child", send["threadId"])
        prompt = dict(hook_event_name="UserPromptSubmit")
        for label in ("First rule", "Edited rule"):
            (self.root / "fork.md").write_text(label)
            self.assertIn(label, self.feed(prompt, turn_id="child"))
            self.assertEqual(self.feed(prompt), "")
        self.finish("report", "SKIP")
        time.sleep(1.2)
        self.calls(3)

    def test_identical_text_needs_no_display_turn(self):
        self.finish("source", "Import 3 → 0.  \nExport 2 → 1.")
        self.feed(self.stop)
        self.add("report", "child", self.calls(3)[-1]["threadId"])
        self.finish("report", "TEXT\nImport 3 → 0.\nExport 2 → 1.")
        time.sleep(1.2)
        self.calls(3)
        self.assertFalse((self.root / "user-report-turn.md").exists())

    def test_text_delivery(self):
        self.finish("source", "A change")
        self.feed(self.stop)
        self.add("report", "child", self.calls(3)[-1]["threadId"])
        self.finish("report", "TEXT\nOld → new")
        show = self.calls(4)[-1]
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
        self.calls(4)

    def test_capture(self):
        # Invoke the real installed dependency on two disposable, synthetic commits.
        repo = self.root / "sample"
        repo.mkdir()
        self.env["GIT_CONFIG_GLOBAL"] = str(self.root / "gitconfig")
        self.env["TMPDIR"] = str(self.root)
        self.env["USER_REPORT_BEFORE_AFTER"] = str(Path(__file__).resolve().parents[1] /
            "plugins/before-after/skills/before-after/scripts/before-after")

        def git(*args):
            subprocess.run(["git", *args], cwd=repo, env=self.env, check=True)

        git("init", "-q", "-b", "example")
        for n in (18, 6):
            (repo / "queue.txt").write_text(str(n))
            git("add", "queue.txt")
            git("-c", "user.name=Trial", "-c", "user.email=test@example.org", "commit", "-qm", f"test: {n}")
        (self.root / "captures.json").write_text(json.dumps({
            str(repo): {"queue": ["terminal", "--", "cat", "queue.txt"]},
            str(self.root): {"other": ["terminal", "--", "false"]}}))
        self.finish("source", "Changed queue")
        self.feed(self.stop, cwd=str(repo))
        send = self.calls(3)[-1]
        self.assertIn("queue", send["text"])
        self.assertNotIn("other", send["text"])
        self.add("report", "child", send["threadId"])
        self.finish("report", "CAPTURE queue")
        review = self.calls(4, timeout=50)[-1]
        self.assertEqual(review["threadId"], send["threadId"])
        self.assertIn("0 -> 0", review["text"])
        self.db.execute("UPDATE orchestration_v2_projection_runs SET status='running', ordinal=2, payload_json=json_set(payload_json,'$.userMessageId',?) WHERE run_id='report'",
                        (review["messageId"],))
        self.db.execute("DELETE FROM orchestration_v2_projection_turn_items WHERE run_id='report'")
        self.db.commit()
        context = self.feed(dict(hook_event_name="UserPromptSubmit"), turn_id="child")
        paths = [str(self.root / f"user-report-turn-{side}.png") for side in ("before", "after")]
        tool = dict(hook_event_name="PreToolUse", tool_name="view_image")
        self.feed(tool, 2, turn_id="child", tool_input=dict(path="unrelated"))
        for path in paths:
            self.assertTrue(Path(path).read_bytes().startswith(b"\x89PNG"))
            self.assertIn(path, context)
            self.feed(tool, turn_id="child", tool_input=dict(path=path))
            self.db.execute("INSERT INTO orchestration_v2_projection_turn_items VALUES('report','dynamic_tool','completed',?)",
                            (json.dumps(dict(toolName="view_image", input=dict(path=path))),))
            self.db.commit()
        self.finish("report", "\n".join(f"![Image]({p})" for p in paths))
        show = self.calls(5)[-1]
        self.assertEqual(show["messageId"], "user-report-turn:show:pair:0")
        self.assertEqual(show["threadId"], "parent")
        self.db.execute("UPDATE orchestration_v2_projection_runs SET payload_json=json_set(payload_json,'$.userMessageId',?) WHERE run_id='source'",
                        (show["messageId"],))
        self.finish("source", "\n".join(f"![Image]({p})" for p in paths))
        delivery = self.feed(dict(hook_event_name="UserPromptSubmit"))
        for path in paths:
            self.assertIn(path, delivery)
        self.assertNotIn("cat queue.txt", delivery)

    def test_unauthorized_capture(self):
        (self.root / "captures.json").write_text(json.dumps({
            str(self.root): {"queue": ["terminal", "--", "cat", "queue.txt"]}}))
        self.finish("source", "Queue")
        self.feed(self.stop, cwd=str(self.root))
        self.add("report", "child", self.calls(3)[-1]["threadId"])
        self.finish("report", "CAPTURE queue -- another-command")
        time.sleep(1.2)
        self.calls(3)
        self.assertFalse((self.root / "user-report-turn.capture").exists())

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

    def test_isolation(self):
        self.add("report", "child", "user-report-turn")
        prompt = dict(hook_event_name="UserPromptSubmit")
        self.assertEqual(self.feed(prompt), "")
        context = json.loads(self.feed(prompt, turn_id="child"))["hookSpecificOutput"]["additionalContext"]
        self.assertIn("prefers-reduced-motion", context)
        self.assertIn("before-after", context)
        tool = dict(hook_event_name="PreToolUse", tool_input=dict(html="<p>test</p>"))
        self.assertEqual(self.feed(tool, tool_name="Bash"), "")
        for name in ("Bash", "mcp__t3_code__pull_request_update", "mcp__t3_code__t3_thread_send",
                     "mcp__t3_code__html_render", "mcp__other__html_preview"):
            self.feed(tool, 2, turn_id="child", tool_name=name)
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_preview", tool_input=dict(path="file"))
        self.feed(tool, 2, turn_id="child", tool_name="mcp__t3_code__html_preview",
                  tool_input=dict(html="<style>p { color: var(--muted) }</style>"))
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
