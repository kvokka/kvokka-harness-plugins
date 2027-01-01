# user-report

After an edit, Claude Code and Codex get one short reminder to make the answer understandable
without rereading the conversation. The result appears in the main chat on desktop and mobile.

> **Duplicate orders** A double click used to submit the order twice. The button now waits for
> the first request to finish and lets you retry after an error.
>
> **Checks** The double-click and retry tests passed. I haven't tried a phone.

## Install both plugins

Install Python 3 and set up [before-after](../before-after/README.md#setup) for screenshots.
Register the [marketplace](../../README.md#install), then install in the profile that answers the user.

For Claude Code:

```sh
claude plugin install user-report@kvokka-harness-plugins
```

Claude installs before-after as a dependency. For Codex:

```sh
codex plugin add before-after@kvokka-harness-plugins
codex plugin add user-report@kvokka-harness-plugins
```

Review the hooks in Codex under `/hooks` after installation and updates. Use only before-after
in worker profiles that already have their own reporting format.

## When it runs

Try changing a line with the file editor, then ask what the line means. Expect a short result with checks
for the edit and a plain answer to the question. The hook sends no prompt at startup or Stop. It starts
no second model, reads no checkout or transcript and never requests a rewrite.

The first native edit or ordinary `git commit` with a commit summary triggers the reminder.
A temporary empty marker keyed by session and request prevents repeats, including concurrent edits.
Without a request ID, each edit can remind the agent. Native children get no reminder.

The agent decides what remains, including commits and accepted helper changes. It skips a report after
a full undo or for someone else's edits. Shell-only writes without a recognized commit and work done
entirely by helpers can miss the reminder. It never enforces a format on the final answer.

For visible changes, [before-after](../before-after/README.md#show-the-result) supplies Markdown images.
T3 loads them from the paths. Only a required visual review needs a helper to open the pixels.

The hook tests use synthetic events for Claude Code 2.1.358 and Codex 0.180.0 with Python 3.15.3.
