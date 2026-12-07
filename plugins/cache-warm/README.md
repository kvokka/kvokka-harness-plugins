# cache-warm

Each Claude or Codex session, and each subagent it starts, learns how long its prompt cache lives and keeps it warm
while it waits: no single wait is longer than the cache's lifetime less half a minute, long work runs in the background
and is checked on in time, within the agent's turn, and after ten lifetimes of waiting on one thing the agent lets
the cache go. The note is [prompt.md](prompt.md).

Neither harness renews the cache of an agent that waits: a subagent's requests do not count for its caller, and a
tool call that outlasts the cache makes the next request write the whole context again. A cache write costs 1.25
times the input price, a cached read 0.1 times (Claude) or 0.05 times (GPT), so a check every lifetime pays off for
about ten lifetimes.

## Subagents in Claude

Claude's `Agent` tool in the foreground blocks its caller until the subagent ends, with no model request in between
and no way to check, and an agent that starts one in the background tends to end its turn to wait for the
notification: either way the cache expires. So in Claude, for a session and its subagents alike:

- a call of `Agent` with `run_in_background: false` is refused, with the reason to launch it again in the background
  (without the parameter it runs in the background);
- a subagent launched in the background gives its caller the command that waits for it, run with Bash in the
  foreground: [`bin/wait-agents`](bin/wait-agents) `<seconds> <output_file>...` returns once one of the given
  subagents has ended, or after the cache's lifetime less half a minute (9 minutes at most: Bash stops a foreground
  command after 10), and prints one line. The subagent's notification follows the result. Its runs are the
  agent's only checks of those subagents, so no other check doubles the requests, and it runs only once the agent
  has nothing else to do, as any request renews the cache.

A subagent has ended once its transcript, the `output_file` of its launch, ends in an assistant message that ended
its turn. Each end is reported once (`<output_file>.seen` keeps it): a subagent that ends its turn to wait for
background work of its own resumes later, and its next end counts again. Should the transcript's format change, the
command is a plain wait of its time.

These hooks are in [hooks/claude.json](hooks/claude.json), which only the Claude manifest names (`"hooks"` in
`.claude-plugin/plugin.json`; Claude loads `hooks/hooks.json` as well). Codex has no `Agent` tool and loads
`hooks/hooks.json` alone.

## Install

Install and enable the plugin as the [root README](../../README.md#install) says.

## Settings

| Variable | Default | What |
|---|---|---|
| `CACHE_WARM_TTL` | `5` | minutes the prompt cache of the session lives, told to the agents |

Set it to the lifetime the harness really asks for; the plugin cannot change that:

- Claude: 5 minutes with `"promptCacheTtl": "5m"` and `"subagentPromptCacheTtl": "5m"` in its settings. Without
  them the main conversation of a subscription session gets 1 hour (`CACHE_WARM_TTL=60`) and its subagents 5 minutes.
- Codex: it has no setting; the API keeps the cache of GPT-5.6 and later models 30 minutes (`CACHE_WARM_TTL=30`).

## What the host needs

- `jq` for the hooks and `bin/wait-agents`: `mise use -g jq`.
