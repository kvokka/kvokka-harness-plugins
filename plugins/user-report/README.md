# user-report

Claude Code and Codex include the outcome and checks in their final answer when a request leaves edits.
Chat and read-only requests need no report. The same hooks run in the terminal and in T3 Code.

> **Result** A retry now sends the original order once. A failed request leaves the button enabled.
>
> **Checks** The double-click and retry tests passed. I couldn't check the button in a browser.

## Install both plugins

Install Python 3.11 or later and set up [before-after](../before-after/README.md#setup) for screenshots.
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

Review the commands in Codex under `/hooks` after installation and updates. Start a new chat.
Ask the agent to change one line of a sample file, then ask it to explain the line.
Expect a report on the edit and an ordinary answer on the explanation.

Keep user-report off in automation profiles. A native child, a T3 delegate, a workflow and a side chat
return evidence to their caller. The main agent includes accepted work in its answer.
No second agent prepares a report. No hook sends messages or publishes files.

## What counts

The hook compares each target before and after a local edit. At Stop it checks that the last
observed result still differs from the initial state and remains on disk. This covers commits,
new files, deletions, moves and mode changes. A pre-existing edit alone, a read, an abandoned
tool call or a full rollback triggers nothing. Each new request starts fresh.

For shell writes, the agent names its files in a first-line comment such as
`# user-report: ["notes.txt"]`. Names are relative to the hook's working directory.
For work a helper did separately, the agent declares its decision with `# user-report: accepted`
on a verification command, or `# user-report: withdrawn` after undoing all such work.
These are instructions for the agent. The user supplies no markers.

The agent must still report remote edits, unmarked shell writes and results that tools cannot observe.
A concurrent write to the same target during a tool call can look like the agent's own edit.
The hook ignores a different final version written after the call. At Stop it can ask once for
missing sections. The client may show the incomplete answer before the correction.
The hook checks structure. The agent checks facts, links and evidence.

## Local data

The client supplies `CLAUDE_PLUGIN_DATA`. Its private `requests` directory holds request and tool IDs,
target paths, modes and content fingerprints. Stop removes the session record. After interruption,
the next request in the same session replaces it. No file contents or conversation text go into it.

For T3 the hook reads thread metadata from `userdata/statev2.sqlite` under `T3CODE_HOME`
(default `~/.t3` when absent or empty). Set this to the server's absolute home for a custom installation.
A missing thread record for a supplied `T3CODE_THREAD_ID` disables tracking for that request.
The hooks need no T3 server in a terminal.

The shared hook tests use synthetic events for Claude Code 2.1.358 and Codex 0.180.0,
Python 3.15.3 and a local copy of the T3 Code 0.1.18 table structure.
