"""Track the leading agent's writes, then check its own final answer once."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import tempfile


GUIDE = """Only for changes left by this request (even one line, docs, committed work or accepted
helper changes), give one final report in the user's language. Answer chat, reads, status questions
and fully reverted attempts normally. Never claim unrelated edits. Prefer native file tools.
For shell writes, put a comment on the first line naming only your targets, e.g.
# user-report: ["src/main.py","tests/test.py"]
Use absolute paths if changing directory. After accepting helper edits, start a verification command
with # user-report: accepted (use # user-report: withdrawn if all accepted work is undone).
Even for untracked tools, report your remaining edits with **Result** and **Checks** in the user's language.
Internal agents return evidence to their caller only."""

FORMAT = """In your single final answer, use two bold labels on separate lines in the user's language:
**Result** Lead with what now works, what changed and where. Include relevant links.
**Checks** Name each meaningful check and its outcome. Say what failed, was skipped or remains.
Use **Результат** and **Проверки** in Russian. Put content after each label. Omit empty extras.
For a visible change show before and after inline with the same synthetic input. Quote plain output.
Use before-after:before-after for matching committed UI or terminal captures. Reuse reviewed evidence.
If capture is unsafe or unavailable, explain the gap. Never invent results or publish without permission."""

PATCH = re.compile(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+)$", re.M)
MARKER = "# user-report:"
LABEL = re.compile(r"^\s*\*\*([^*\n]+)\*\*[ \t]+(\S.*)$", re.M)


def owner_thread(session):
    """T3 can also launch a delegate with a chat profile. A CLI session has no matching row."""
    thread = os.environ.get("T3CODE_THREAD_ID")
    home = os.environ.get("T3CODE_HOME") or Path.home() / ".t3"
    path = Path(home) / "userdata/statev2.sqlite"
    if not path.is_file():
        return not thread
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=1)
    try:
        if thread:
            rows = db.execute("SELECT payload_json, deleted_at FROM orchestration_v2_projection_threads "
                              "WHERE thread_id=?", (thread,)).fetchall()
        else:
            rows = db.execute("""
                SELECT t.payload_json, t.deleted_at FROM orchestration_v2_projection_threads t
                JOIN orchestration_v2_projection_provider_threads p ON p.thread_id=t.thread_id
                WHERE json_extract(p.payload_json,'$.nativeThreadRef.nativeId')=?""", (session,)).fetchall()
    finally:
        db.close()
    if not rows:
        return not thread
    for payload, deleted in rows:
        info = json.loads(payload)
        lineage = info.get("lineage") or {}
        if (deleted is not None or lineage.get("sideChat") or lineage.get("relationshipToParent") == "subagent"
                or any(info.get(k) is not None for k in ("workflowRun", "delegatedFrom", "archivedAt"))):
            return False
    return True


def targets(event):
    args = event["tool_input"]
    tool = event["tool_name"]
    if tool == "apply_patch":
        names = PATCH.findall(args["command"])
    elif tool == "Bash":
        command = args["command"]
        if isinstance(command, list):
            command = command[-1]
        first = command.partition("\n")[0].strip()
        if not first.startswith(MARKER):
            return [], None
        declaration = first[len(MARKER):].strip()
        if declaration in ("accepted", "withdrawn"):
            return [], declaration
        names = json.loads(declaration)
        if not isinstance(names, list) or not all(isinstance(p, str) and p for p in names):
            raise ValueError("Expected a list of file names after # user-report:")
    else:
        names = [args["notebook_path" if tool == "NotebookEdit" else "file_path"]]
    return [os.path.abspath(Path(event["cwd"]) / name) for name in names], None


def fingerprint(path):
    """Ignore timestamps and never follow a link or wait on a pipe."""
    try:
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode):
            return "link:" + hashlib.sha256(os.fsencode(os.readlink(path))).hexdigest()
        if not stat.S_ISREG(info.st_mode):
            return None
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as source:
            return f"{stat.S_IMODE(info.st_mode)}:" + hashlib.file_digest(source, "sha256").hexdigest()
    except FileNotFoundError:
        return None


def context(event, text):
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def complete(answer):
    fields = [label.strip().casefold() for label, _ in LABEL.findall(answer)]
    for result, checks in (("result", "checks"), ("результат", "проверки")):
        if result in fields or checks in fields:
            return result in fields and checks in fields and fields.index(result) < fields.index(checks)
    return len(set(fields)) >= 2


def update(event, state, kind, targets_before):
    call = event["tool_use_id"]
    pending = state["pending"]
    if kind == "PreToolUse":
        paths, decision = targets_before
        pending[call] = [decision, {path: fingerprint(path) for path in paths}]
        return {}
    decision, before = pending.pop(call)
    if decision:
        state["accepted"] = decision == "accepted"
    for path, initial in before.items():
        after = fingerprint(path)
        if after == initial:
            continue
        # A different writer between our two calls starts a new baseline.
        prior = state["changes"].get(path)
        baseline = prior[0] if prior and prior[1] == initial else initial
        if after == baseline:
            state["changes"].pop(path, None)
        else:
            state["changes"][path] = [baseline, after]
    if (state["accepted"] or state["changes"]) and not state["reminded"]:
        state["reminded"] = True
        return context(kind, "If changes remain at handoff, follow these rules. " + FORMAT)
    return {}


def stop(event, state):
    if event.get("stop_hook_active") or complete(event.get("last_assistant_message") or ""):
        return {}
    if state["accepted"] or any(fingerprint(path) == pair[1] for path, pair in state["changes"].items()):
        return {"decision": "block", "reason": "Replace the incomplete handoff. Do not repeat work. " + FORMAT}
    return {}


def handle(event):
    if event.get("agent_id") or event.get("tool_target_is_remote"):
        return {}
    kind = event["hook_event_name"]
    targets_before = None
    if kind == "PreToolUse":
        targets_before = targets(event)
        if not any(targets_before):
            return {}
    session = event["session_id"]
    request = event.get("prompt_id") or event.get("turn_id")
    directory = Path(os.environ["CLAUDE_PLUGIN_DATA"]) / "requests"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("Expected a private user-report directory")
    path = directory / hashlib.sha256(session.encode()).hexdigest()
    # Only one writer per session. Replace atomically so an interrupted hook leaves valid state.
    lock = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if kind == "UserPromptSubmit":
            if not owner_thread(session):
                path.unlink(missing_ok=True)
                return {}
            state = dict(request=request, pending={}, changes={}, accepted=False, reminded=False)
            reply = context(kind, GUIDE)
        else:
            if not path.is_file():
                return {}
            state = json.loads(path.read_text())
            if request != state["request"]:
                return {}
            if kind == "Stop":
                reply = stop(event, state)
                path.unlink()
                return reply
            if kind != "PreToolUse" and event["tool_use_id"] not in state["pending"]:
                return {}
            reply = update(event, state, kind, targets_before)
        with tempfile.NamedTemporaryFile("w", dir=directory, delete=False) as out:
            json.dump(state, out)
        os.replace(out.name, path)
        return reply
    finally:
        os.close(lock)


if __name__ == "__main__":
    print(json.dumps(handle(json.load(sys.stdin))))
