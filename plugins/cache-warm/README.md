# cache-warm

Each Claude or Codex session, and each subagent it starts, learns how long its prompt cache lives and keeps it warm
while it waits: no single wait is longer than the cache's lifetime less half a minute, long work runs in the background
and is checked on in time, after the turn's end too, and after ten lifetimes of waiting on one thing the agent lets
the cache go. The note is [prompt.md](prompt.md).

Neither harness renews the cache of an agent that waits: a subagent's requests do not count for its caller, and a
tool call that outlasts the cache makes the next request write the whole context again. A cache write costs 1.25
times the input price, a cached read 0.1 times (Claude) or 0.05 times (GPT), so a check every lifetime pays off for
about ten lifetimes.

## Subagents in Claude

Claude's `Agent` tool in the foreground blocks its caller until the subagent ends, with no model request in between
and no way to check, so the cache expires with any subagent that outlasts it. So in Claude, for a session and its
subagents alike, a call of `Agent` with `run_in_background: false` is refused, with the reason to launch it again in
the background. Without the parameter a session's call runs in the background, but a subagent's own call in a
session with no terminal (the SDK, `-p`) runs in the foreground, so a subagent's call is refused unless it asks for
the background. How to check on it then is the harness's own business: its notifications and monitors, as the note
asks.

This hook is in [hooks/claude.json](hooks/claude.json), which only the Claude manifest names (`"hooks"` in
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

- `jq` for the hooks: `mise use -g jq`.
