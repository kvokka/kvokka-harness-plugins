# writer-guard

The coder prepares the code, runs generators and commits the result. The writer subagent edits the public text.
If a direct edit crosses that boundary, a `PreToolUse` hook refuses the whole call and names the file to hand off.

## Enable for a project

1. Make the native writer subagent available in the coder profile. Its name must be `coder:writer` in Claude Code
   or `writer` in Codex. This plugin supplies only the hook.
2. [Install and enable](../../README.md#install) `writer-guard@kvokka-harness-plugins` only in those profiles.
   Trust the hook in Codex. The hook needs `python3`.
3. In the Git root of a project that uses the layout below, run `touch .writer-guard`. Commit this empty file
   to opt in across checkouts, or leave it local to try the rule in one worktree. Remove it to opt out.

The rule applies to every session with the plugin enabled in that checkout. Without the marker it stays silent.

## Which files belong to the writer?

- `README.md` at the project root
- The book's landing page (`docs/index.md`) and table of contents (`docs/SUMMARY.md`)
- Markdown chapters directly in `docs/tutorials/`, `docs/how-to/`, `docs/reference/` and `docs/concepts/` (`*.md`)
- `skills/<name>/SKILL.md` for each product skill

All other paths in the checkout stay with the coder and other agents, including `AGENTS.md`, `engineering/`,
`book.toml` and nested directories such as `docs/reference/generated/`. The rule uses paths only. Keep generated
files that need direct edits outside the writer's paths.

## What the hook sees

The hook requires both a nonempty `agent_id` and the exact `agent_type` from
[Claude Code](https://code.claude.com/docs/en/hooks#common-input-fields) or
[Codex](https://github.com/openai/codex/blob/rust-v0.177.1/codex-rs/hooks/schema/generated/pre-tool-use.command.input.schema.json).
If the client omits either field, the caller cannot edit the writer's files.

- Claude Code sends an absolute path for `Edit` and `Write`, including new files.
- Codex sends the patch in `tool_input.command`. The hook checks each add, update and deletion, and both ends
  of a move. Split a move across owners into separate calls for the two agents. A shell command that Codex
  [intercepts as a patch](https://github.com/openai/codex/blob/rust-v0.177.1/codex-rs/core/src/tools/handlers/apply_patch.rs#L530-L556)
  gets the same check.

This guards direct edits in the local checkout containing the tool's working directory. It skips other checkouts
and remote targets. Shell commands, including generators, `mv` and Git commits, and MCP tools can write files
without a file-edit event. The hook cannot enforce authorship for those writes.
