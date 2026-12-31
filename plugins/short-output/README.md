# short-output

Keep long shell logs in private files. The agent gets the beginning, possible errors, the end and a path to the
full stream. [Install and enable](../../README.md#install) the plugin in a session with Python 3 and Bash.

| Client | What runs automatically | What the agent chooses |
|---|---|---|
| Claude Code | A `PostToolUse` hook replaces long text in successful foreground Bash results | Use the pipeline for commands that might fail |
| Codex | A `SessionStart` hook gives the agent the pipeline and guidance on selecting fields | Use the pipeline and limit what goes into `text()` |

Both clients get the same session instructions. The plugin never rewrites a command or changes permissions.

## Preview a check

Ask the agent to run a noisy check with the short-output pipeline. The session hook supplies the installed
script path. Bash runs the complete command in a subshell, combines standard output and standard error and
pipes them to the script. With `pipefail`, a command that exits 37 still exits 37 when the filter succeeds.
Use this for noninteractive text only. The filter waits for the command to finish.

Up to 4,000 bytes pass through unchanged. Above that, look for `[truncated, … bytes] Full output:` on the last line.
The preview includes the first and last 800 bytes and excerpts from the first and last diagnostic matches in
the middle. Errors can lack keywords or fall outside those excerpts. Search the file before diagnosing a failure.
If storage fails, the filter warns on standard error and passes the stream through to the client.

The file contains the bytes the filter received, including any sensitive output. Use commands that keep secrets
out of their output. Anyone running as the same user can read the file. Each long stream gets a separate
`short-output-*` file with mode `0600` in the temporary directory. Delete the exact file after inspection.
An interrupted run can leave a partial file. Temporary storage can disappear when the system cleans it.

## Read required material

Skip the pipeline and append `# full-output` to a shell command for a complete read. The Claude hook also
skips commands containing `--read-`, including law and document lookups. Read in chunks when a client has its
own limit. The plugin leaves file tools and instructions from other hooks alone.

## Choose MCP tools

Claude leaves MCP results alone by default. To preview logs from specific tools, set
`SHORT_OUTPUT_MCP_TOOLS` in the environment that starts Claude. Supply exact, space-separated
[hook names](https://code.claude.com/docs/en/hooks#match-mcp-tools), for example
`mcp__build__log mcp__sample__report`. Wildcards cause a hook error. Name only tools whose
output you can store locally. Leave tools for required reading off this list.

The hook accepts a string or a single text block in an array. It keeps the same shape and treats
the text as a log, even if the string contains JSON. Objects, multiple blocks and media pass through.
Codex has no equivalent rewrite for MCP responses.

## Client limits

- **Claude Code 2.1.358** accepts [`updatedToolOutput`](https://code.claude.com/docs/en/hooks#posttooluse-decision-control).
  The hook treats stdout and stderr separately and preserves the other Bash fields. It skips interrupted,
  background, image and already persisted results. Claude can record original results in telemetry before hooks.
  [`bashOutputMaxChars`](https://code.claude.com/docs/en/settings-reference#bashoutputmaxchars) controls the client's
  own inline limit. [Failures](https://code.claude.com/docs/en/tools-reference#output-limits) can lose the middle
  of the log before the agent sees it. Use the pipeline to retain that output.
- **Codex 0.180.0** applies `tool_output_token_limit` in `config.toml` to [tool history](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/tests/suite/code_mode.rs#L4915-L4955).
  A nested `exec_command` or `write_stdin` can set `max_output_tokens` on its own result. The outer
  `functions.exec` accepts a separate `max_output_tokens` in its `@exec` header. These limits can cut diagnostics.
  [Hook feedback](https://github.com/openai/codex/blob/rust-v0.180.0/codex-rs/core/src/tools/registry.rs#L359-L391)
  leaves the original result available to nested code. The plugin cannot enforce a limit on `text()` or
  other output from the cell. Select fields before emitting them and keep large results in `store()` for
  follow-up in the same session.
