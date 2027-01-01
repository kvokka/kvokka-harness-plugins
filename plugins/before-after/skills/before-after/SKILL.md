---
name: before-after
description: Capture matching terminal or browser PNGs at two Git revisions for a report or UI investigation.
---

Set `tool` to the absolute path of `scripts/before-after` relative to this SKILL.md.
If Chromium needs setup, run `"$tool" install` once on the host. Run it from the target repository. Choose trusted commits and a repeatable synthetic scenario.
The command runs from each clean worktree root with a fresh home and a minimal environment. No sandbox.
Keep secrets, personal data and shared resources out of the command, output and page.

```sh
"$tool" terminal --before "$base" --after "$head" -- python3 check.py items.csv
"$tool" browser --before "$base" --after "$head" --path / --click '#show' --selector '#result' -- \
  python3 -m http.server '{port}' --bind 127.0.0.1
```

Use a foreground server bound to loopback on the supplied `PORT`. Omit clicks or repeat them as needed.
For other setup or different commands use a trusted absolute script that reads `CAPTURE_SIDE`
(`before` or `after`). Never switch the caller's branch. Uncommitted changes are excluded.
Use the real interface for interactive terminals and rendered GitHub comments.

Check both PNGs and exit codes. Report the result and paths. Keep private diagnostics local.
Publication needs separate authority. When delegated, return the pair to the caller.

For a change report, show the same visible state before and after with short captions in the user's language.
Reuse a reviewed pair for the same revisions and scenario. Quote plain command output in code blocks.
If the change is still uncommitted, use a verified live comparison where allowed or say what could not be shown.
Never create a commit for a screenshot alone. Give the main agent the evidence once, without a separate user report.
