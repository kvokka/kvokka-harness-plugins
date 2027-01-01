#!/usr/bin/env python3
"""Drive both clients' hook commands through a request, without running a model."""
import concurrent.futures
import json
import os
from pathlib import Path
import random
import re
import secrets
import shutil
import sqlite3
import subprocess
import tempfile
import unittest


class Report(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.project = self.root / "o" / "sample"
        self.project.mkdir(parents=True)
        self.file = self.project / "note.txt"
        self.file.write_text("prior dirty edit")
        plugin = self.root / "owner's plugin"
        shutil.copytree(Path(__file__).resolve().parents[1] / "plugins/user-report", plugin)
        self.env = dict(HOME=tmp.name, PATH=os.environ["PATH"], CLAUDE_PLUGIN_ROOT=str(plugin),
                        CLAUDE_PLUGIN_DATA=str(self.root / "data"))
        self.hooks = json.loads((plugin / "hooks/hooks.json").read_text())["hooks"]
        self.request = dict(session_id="s", turn_id="t")

    def feed(self, event, tool=None, args=None, call="call", **fields):
        data = dict(self.request, cwd=str(self.project), hook_event_name=event)
        if tool:
            data.update(tool_name=tool, tool_input=args, tool_use_id=call)
        data.update(fields)
        [group] = [g for g in self.hooks[event] if re.search(g.get("matcher", ""), tool or "")]
        [hook] = group["hooks"]
        result = subprocess.run(["sh", "-c", hook["command"]], env=self.env, text=True, cwd=self.project,
                                input=json.dumps(data), capture_output=True, check=True, timeout=4)
        return json.loads(result.stdout or "{}")

    def start(self, **kw):
        return self.feed("UserPromptSubmit", prompt="test", **kw)

    def stop(self, answer="Done", **kw):
        return self.feed("Stop", last_assistant_message=answer, **kw)

    def edit(self, text="updated", **kw):
        args = dict(file_path=str(self.file))
        self.feed("PreToolUse", "Edit", args, **kw)
        self.file.write_text(text)
        return self.feed("PostToolUse", "Edit", args, **kw)

    def test_both_clients_request_one_correction_only_after_change(self):
        for request in (dict(turn_id="turn"), dict(prompt_id="prompt")):
            with self.subTest(request=request):
                self.request = dict(session_id="s", **request)
                self.file.write_text("dirty")
                prompt = self.start()["hookSpecificOutput"]["additionalContext"]
                self.assertIn("accepted", prompt)
                result = self.edit()["hookSpecificOutput"]["additionalContext"]
                self.assertIn("before-after", result)
                block = self.stop("PR only")
                self.assertEqual(block["decision"], "block")
                self.assertIn("Checks", block["reason"])
                self.assertEqual(self.stop(), {})
                self.start()
                self.assertEqual(self.stop(), {})

    def test_chat_foreign_writes_and_noop(self):
        self.start()
        self.file.write_text("changed elsewhere")
        self.assertEqual(self.edit("changed elsewhere"), {})
        self.feed("PreToolUse", "Bash", {"command": "cat note.txt"})
        self.file.write_text("changed during read")
        self.feed("PostToolUse", "Bash", {"command": "cat note.txt"})
        self.assertEqual(self.stop(), {})

    def test_rollback_and_replaced_result(self):
        self.start()
        self.edit()
        self.edit("prior dirty edit", call="second")
        self.assertEqual(self.stop(), {})
        self.start()
        self.edit()
        self.file.write_text("someone else superseded the edit")
        self.assertEqual(self.stop(), {})

    def test_committed_patch_survives_clean_status(self):
        def git(*args):
            return subprocess.check_output(["git", *args], env=self.env, cwd=self.project, timeout=3)
        git("init", "-q")
        git("add", ".")
        commit = ("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm")
        git(*commit, "base")
        self.start()
        args = dict(command="*** Begin Patch\n*** Update File: note.txt\n@@\n-a\n+b\n*** End Patch")
        self.feed("PreToolUse", "apply_patch", args)
        self.file.write_text("b")
        self.feed("PostToolUse", "apply_patch", args)
        git("add", ".")
        git(*commit, "change")
        self.assertEqual(git("status", "--porcelain"), b"")
        self.assertEqual(self.stop()["decision"], "block")

    def test_complete_answers_and_stop_retry(self):
        for answer in ("**Result** Faster startup.\n**Checks** Startup test passed.",
                       "**Результат** Исправил импорт.\n\n**Проверки** Тест импорта прошёл."):
            self.file.write_text("original")
            self.start()
            self.edit()
            self.assertEqual(self.stop(answer), {})
        self.start()
        self.edit("another")
        self.assertEqual(self.stop(stop_hook_active=True), {})

    def test_shell_writes_even_on_failure_and_privacy(self):
        self.request = dict(session_id="s", prompt_id="p")
        self.start()
        args = dict(command='# user-report: ["new file"]\nprintf synthetic-secret > "new file"\nexit 1')
        self.feed("PreToolUse", "Bash", args)
        subprocess.run(["sh", "-c", args["command"]], cwd=self.project, env=self.env, timeout=2, check=False)
        self.feed("PostToolUseFailure", "Bash", args)
        for path in (self.root / "data").rglob("*"):
            if path.is_file():
                self.assertNotIn(b"synthetic-secret", path.read_bytes())
        self.assertEqual(self.stop()["decision"], "block")

    def test_child_is_silent_until_parent_accepts_work(self):
        self.start()
        self.assertEqual(self.start(agent_id="child"), {})
        self.assertEqual(self.edit(agent_id="child"), {})
        self.assertEqual(self.stop(agent_id="child"), {})
        self.assertEqual(self.stop(), {})
        self.start()
        args = dict(command="# user-report: accepted\ngit show --stat")
        self.feed("PreToolUse", "Bash", args)
        self.feed("PostToolUse", "Bash", args)
        self.assertEqual(self.stop()["decision"], "block")

    def test_withdrawn_helper_work(self):
        self.start()
        for decision in ("accepted", "withdrawn"):
            args = dict(command=f"# user-report: {decision}\ngit status")
            self.feed("PreToolUse", "Bash", args)
            self.feed("PostToolUse", "Bash", args)
        self.assertEqual(self.stop(), {})

    def test_move_and_delete_via_codex_patch(self):
        self.start()
        args = dict(command="*** Begin Patch\n*** Update File: note.txt\n*** Move to: moved\n*** End Patch")
        self.feed("PreToolUse", "apply_patch", args)
        self.file.rename(self.project / "moved")
        self.feed("PostToolUse", "apply_patch", args)
        self.file.write_text("prior dirty edit")
        self.assertEqual(self.stop()["decision"], "block")
        self.start()
        args = dict(command="*** Begin Patch\n*** Delete File: note.txt\n*** End Patch")
        self.feed("PreToolUse", "apply_patch", args)
        self.file.unlink()
        self.feed("PostToolUse", "apply_patch", args)
        self.assertEqual(self.stop("**Результат** Удалил заметку.")["decision"], "block")

    def test_rejected_edit_and_stale_completion(self):
        self.start()
        self.feed("PreToolUse", "Write", dict(file_path="note.txt"))
        self.file.write_text("other")
        self.request["turn_id"] = "next"
        self.start()
        self.feed("PostToolUse", "Write", dict(file_path="note.txt"), turn_id="t")
        self.assertEqual(self.stop(turn_id="t"), {})
        self.assertEqual(self.stop(), {})

    def test_concurrent_calls_and_sessions(self):
        self.start()
        self.start(session_id="another")
        def write(name):
            args = dict(file_path=name)
            self.feed("PreToolUse", "Write", args, name)
            (self.project / name).write_text("new")
            self.feed("PostToolUse", "Write", args, name)
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            list(pool.map(write, ["a", "b"]))
        (self.project / "b").unlink()
        self.assertEqual(self.stop(session_id="another"), {})
        self.assertEqual(self.stop()["decision"], "block")

    def test_t3_root_and_internal_threads(self):
        path = self.root / ".t3/userdata/statev2.sqlite"
        path.parent.mkdir(parents=True)
        self.env["T3CODE_THREAD_ID"] = "thread"
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        db.execute("CREATE TABLE orchestration_v2_projection_threads(thread_id, deleted_at, payload_json)")
        db.execute("CREATE TABLE orchestration_v2_projection_provider_threads(thread_id, payload_json)")
        db.execute("""INSERT INTO orchestration_v2_projection_provider_threads
                      VALUES('thread', '{"nativeThreadRef":{"nativeId":"s"}}')""")
        for fields in (dict(lineage=dict(sideChat=True)), dict(delegatedFrom={"threadId": "parent"}),
                       dict(workflowRun={"id": "w"}), dict(lineage=dict(relationshipToParent="subagent")),
                       dict(archivedAt="yesterday"), dict(lineage={})):
            db.execute("DELETE FROM orchestration_v2_projection_threads")
            db.execute("INSERT INTO orchestration_v2_projection_threads VALUES('thread', NULL, ?)", (json.dumps(fields),))
            db.commit()
            self.file.write_text("initial")
            if fields == {"lineage": {}}:
                self.assertTrue(self.start())
                self.edit()
                self.assertEqual(self.stop()["decision"], "block")
            else:
                self.assertEqual(self.start(), {})
                self.assertEqual(self.edit(), {})
                self.assertEqual(self.stop(), {})
        del self.env["T3CODE_THREAD_ID"]
        db.execute("""UPDATE orchestration_v2_projection_threads SET payload_json='{"lineage":{"sideChat":true}}'""")
        db.commit()
        self.assertEqual(self.start(), {})


if __name__ == "__main__":
    seed = int(os.environ.get("TEST_SEED", secrets.randbits(32)))
    print(f"TEST_SEED={seed}", flush=True)
    tests = list(unittest.defaultTestLoader.loadTestsFromTestCase(Report))
    random.Random(seed).shuffle(tests)
    raise SystemExit(not unittest.TextTestRunner().run(unittest.TestSuite(tests)).wasSuccessful())
