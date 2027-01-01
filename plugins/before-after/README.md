# before-after

Ask Claude Code or Codex to use `before-after:before-after` to show the same command or browser interaction on two
commits. A helper can do the capture and return just the PNG paths and exit codes. Give it the commits,
scenario and access limits. The [skill](skills/before-after/SKILL.md) loads on demand.

## Setup

Install the plugin from the [marketplace](../../README.md#install). Review the hook in Codex under `/hooks`. The host needs Python 3, Git, uv and the
[system libraries for Chromium](https://playwright.dev/python/docs/browsers#install-system-dependencies).
Use the executable in the installed skill directory. From that directory run

```sh
tool="$PWD/scripts/before-after"
"$tool" install
```

This downloads the matching Playwright headless browser into the user's cache and keeps other browsers.
uv keeps the script's Python dependencies in one cached environment that every installed copy shares.
Both modes use the same browser. No server stays running.

## Capture

From the repository to compare, pass the base and candidate commits. By default the candidate is HEAD and
the base is its first parent. Use the actual base for a multi-commit change. Each command starts at the
root of a disposable detached worktree. The caller's index, branch and uncommitted changes stay in place.

```sh
"$tool" terminal --before "$base" --after HEAD -- python3 check.py items.csv
```

This renders the command, its combined UTF-8 stdout and stderr and its exit status. A failing command
can be exactly what the comparison needs. A successful capture prints two Markdown images and both
exit codes, even when a command failed. For byte-identical PNGs it gives the directory and skips both embeds. It accepts ANSI colours. It does not emulate an interactive
terminal. For cursor motion, screen redraws or a change in wrapping, capture a real terminal instead.

```sh
"$tool" browser --path /index.html --click '#show' --selector '#result' -- \
  python3 -m http.server '{port}' --bind 127.0.0.1
```

Supply a foreground server command. Each run gets a loopback host and port through `HOST` and `PORT`.
The script also replaces `{port}` in the arguments. Each revision gets a fresh browser context at
1080 × 720. The page must load from the trial server. Serve assets locally. Repeat `--click` to reach a
state, then target a visible element with `--selector` (default `body`). Choose an element that appears
when the view is ready. For hosted UI such as GitHub comments, capture the actual rendered page directly.

## Show the result

Paste the two Markdown lines into the main reply, with a short caption for each. T3 loads the PNGs on
the computer or phone. The agent only needs the paths. Keep the directory for as long as the links need to work.
A path in a temporary directory stops working when the host removes the file.

The PreToolUse hook refuses Claude's Read and Codex's image viewer for a lead agent opening the tool's
`before.png` or `after.png` in a `before-after-*` directory. It allows other files and native helpers.
It does not inspect shell commands. Use a helper once if someone must check the pixels before publication.
Never share a pair when a required review could not run. Different bytes alone do not prove a fix.

## Scope and limits

- Run only trusted code with synthetic data. Worktrees share Git metadata. They isolate files, not the
  network, databases or other host resources. Never point a trial at a live service. Use separate
  disposable resources for each run. Keep credentials out of arguments, logs and images.
- The trial gets PATH, a temporary HOME and TMPDIR, LANG and `CAPTURE_SIDE`. For setup, use an absolute
  path to a trusted scenario script. It can select a different command per side and must keep its
  children in its process group. The tool stops the group and removes its worktree on exit.
- `--timeout` sets seconds per command, server startup or browser action (default 30). Keep combined
  output within 64 KiB and the selected element within 8192 pixels in height. A capture error reports
  the private temporary directory for diagnosis.
- The tool leaves the PNGs in a private temporary directory outside
  the worktrees. It never commits, pushes, posts a comment or modifies a pull request.
