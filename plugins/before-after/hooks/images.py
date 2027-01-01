"""Keep capture pixels out of the lead agent's tool results."""
import json
from pathlib import Path
import sys

event = json.load(sys.stdin)
args = event["tool_input"]
path = Path(args.get("file_path") or args.get("path") or "")
if (not event.get("agent_id") and path.parent.name.startswith("before-after-")
        and path.name in {"before.png", "after.png"}):
    print("Embed the capture by Markdown path. If review is required, ask a native helper for a verdict only.",
          file=sys.stderr)
    sys.exit(2)
