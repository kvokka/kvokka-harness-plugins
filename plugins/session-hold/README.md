# session-hold

A program that watches the machine from outside a session can speak to that session and hold it. For example, a disk
guard finds the session that fills the disk, tells it to clean up, and holds it when it does not.

The watcher writes plain text files into one folder. `<session_id>` is the id the harness gives its hooks. A subagent
of Codex is a thread of its own: its commands have that id in `CODEX_THREAD_ID`, and a file under it reaches the
subagent alone. A subagent of Claude shares the id of its session.

| File | What the plugin does with it |
|---|---|
| `<session_id>.note` | adds the text to the agent's context after its next tool call, and deletes the file |
| `<session_id>.hold` | while the file exists, refuses shell commands with the text as the reason |

A held session can still list and delete files, stop processes and remove Git worktrees. The watcher says in the text
what ends the hold, and ends it by deleting the file.

Write each file under a name with a leading dot and rename it, so that a hook never reads half of it.

## Install

Install and enable the plugin as the [root README](../../README.md#install) says. It needs `python3`.

## Settings

| Variable | Default | What |
|---|---|---|
| `SESSION_HOLD_DIR` | none | the folder the watcher writes to; without it the plugin does nothing |

Set it in the environment of the harness, outside the reach of the agent's sandbox: an agent that can write there can
release itself.

## Limits

- Only the shell tool is held. An agent can still edit files with its other tools.
- The hook reads words, quotes and operators. It refuses substitutions, here-documents and any redirection to a file
  other than `/dev/null`. It does not look into what `find -exec` runs or an option writes, such as `sort -o`.
- A command that already runs goes on. Stopping it is the watcher's part.
