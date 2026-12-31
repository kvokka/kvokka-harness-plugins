"""Session instructions for both clients and Claude-only result rewrites."""

import io
import json
import os
import re
import shlex
import sys
from pathlib import Path

from preview import preview


def start():
    script = shlex.quote(str(Path(__file__).resolve().with_name("preview.py")))
    return {"additionalContext": f"""Keep tool results small. For noisy noninteractive text logs without secrets, use Bash:
set -o pipefail; (COMMAND) 2>&1 | python3 -B {script}
Replace COMMAND with the complete command. Check its status, search the full log for missing causes, then remove it.
Read required material in full, in chunks if needed. Skip the pipeline and append # full-output for these reads.
In functions.exec, select fields before text(), including errors, exit_code and session_id. Keep large results in store() for follow-up. Avoid dumping tool schemas."""}


def shorten(text):
    return b"".join(preview(io.BytesIO(text.encode()))).decode()


def bash(event):
    command = event["tool_input"]["command"]
    if "# full-output" in command or "--read-" in command:
        return
    result = event.get("tool_response")
    if not isinstance(result, dict) or result.get("interrupted") is not False:
        return
    if any(result.get(key) for key in ("isImage", "backgroundTaskId", "persistedOutputPath")):
        return
    streams = ("stdout", "stderr")
    if not all(isinstance(result.get(key), str) for key in streams):
        return
    return result | {key: shorten(result[key]) for key in streams}


def mcp(event):
    tools = os.getenv("SHORT_OUTPUT_MCP_TOOLS", "").split()
    if any(not re.fullmatch(r"mcp__[\w.-]+__[\w.-]+", name) for name in tools):
        sys.exit("SHORT_OUTPUT_MCP_TOOLS expects space-separated mcp__server__tool names")
    if event["tool_name"] not in tools:
        return
    result = event.get("tool_response")
    if isinstance(result, str):
        return shorten(result)
    if isinstance(result, list) and len(result) == 1:
        block = result[0]
        if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
            return [block | {"text": shorten(block["text"])}]


def main(event):
    name = event["hook_event_name"]
    if name == "SessionStart":
        response = start()
    elif name == "PostToolUse" and "turn_id" not in event:
        result = bash(event) if event["tool_name"] == "Bash" else mcp(event)
        if result is None or result == event.get("tool_response"):
            return
        response = {"updatedToolOutput": result}
    else:
        return
    if response:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": name, **response}}))


if __name__ == "__main__":
    main(json.load(sys.stdin))
