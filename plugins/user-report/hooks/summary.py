"""A single reminder on the first edit. Never start a model or ask it to retry."""
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile

REMINDER = """If your edits remain, including commits and accepted work, give one short, self-contained
reply in chat. Lead with the problem and outcome. Then give checks, gaps and links. Reuse evidence.
For visible changes show before/after inline. Embed PNGs by Markdown path without opening them.
Skip for full undo or unrelated edits. Workers keep their caller's format."""


def changed(event):
    if event.get("agent_id"):
        return False
    result = event.get("tool_response")
    if isinstance(result, dict) and result.get("success") is False:
        return False
    if event["tool_name"] != "Bash":
        return True
    # A commit may be the only evidence of a shell edit. Never guess from a dirty checkout.
    command = event["tool_input"]["command"]
    if isinstance(command, list):
        command = " ".join(command)
    if not re.search(r"\bgit\s+commit\b", command):
        return False
    output = result.get("stdout", result.get("output", "")) if isinstance(result, dict) else result
    return isinstance(output, str) and re.search(r"^\[[^\n]+ [0-9a-f]{7,64}\] ", output, re.M)


event = json.load(sys.stdin)
if changed(event):
    request = event.get("prompt_id") or event.get("turn_id")
    if request:
        key = hashlib.sha256((event["session_id"] + "\0" + request).encode()).hexdigest()
        try:
            (Path(tempfile.gettempdir()) / ("user-report-" + key)).touch(mode=0o600, exist_ok=False)
        except FileExistsError:
            sys.exit(0)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": REMINDER}}))
