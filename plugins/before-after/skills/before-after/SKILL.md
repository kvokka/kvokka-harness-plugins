---
name: before-after
description: Capture matching terminal or browser PNGs at two Git revisions for a report or UI investigation.
---

Quote plain output as text. For a visible change reuse matching evidence or capture the same synthetic
scenario on two trusted commits. Never commit just for a screenshot. Uncommitted edits are excluded.
Use the real interface for interactive terminals or hosted comments. Keep secrets and live services out.

Set `tool` to this skill's absolute `scripts/before-after` path. Run from the target repository.
Each command runs in a clean worktree with a fresh home, minimal environment and no sandbox.

```sh
"$tool" terminal --before "$base" --after "$head" -- python3 check.py items.csv
"$tool" browser --before "$base" --after "$head" --path / --click '#show' --selector '#result' -- \
  python3 -m http.server '{port}' --bind 127.0.0.1
```

Use a foreground server bound to loopback on the supplied `PORT`. Omit clicks or repeat them as needed.
For other setup or different commands use a trusted absolute script that reads `CAPTURE_SIDE`
(`before` or `after`). Never switch the caller's branch.

Check exit codes. Embed the returned Markdown images on separate lines with short localized captions.
Omit identical pairs. Never open or encode the PNGs in the lead session. If visual judgment or a privacy
check is required, have one native helper inspect the pair once and return only paths and a brief verdict.
Withhold unverified images when review is required but unavailable. Never publish without permission.
