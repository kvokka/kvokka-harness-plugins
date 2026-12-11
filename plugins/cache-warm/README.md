# cache-warm

Each Claude or Codex session, and each subagent it starts, learns how long its prompt cache lives and keeps it warm
while it waits: no single wait is longer than the cache's lifetime less half a minute, long work runs in the background
and is checked on in time, after the turn's end too, and after ten lifetimes of waiting on one thing the agent lets
the cache go. The note is [prompt.md](prompt.md).

Neither harness renews the cache of an agent that waits: a subagent's requests do not count for its caller, and a
tool call that outlasts the cache makes the next request write the whole context again. A cache write costs 1.25
times the input price, a cached read 0.1 times or less (0.05 for Claude Opus 5.5 and GPT), so a check every lifetime
pays off for at least ten lifetimes.

## Waits in Claude

Claude's `Agent` tool in the foreground blocks its caller until the subagent ends, with no model request in between
and no way to check, so the cache expires with any subagent that outlasts it. So in Claude, for a session and its
subagents alike, a call of `Agent` with `run_in_background: false` is refused, with the reason to launch it again in
the background. Without the parameter a session's call runs in the background, but a subagent's own call in a
session with no terminal (the SDK, `-p`) runs in the foreground, so a subagent's call is refused unless it asks for
the background.

A command in the foreground is the same wait: a `Bash` call whose `timeout` is longer than the cache's lifetime less
half a minute, and that does not ask for the background, is refused. Claude moves a command that reaches its timeout
to the background, so the limit cuts no work short.

The commands of one message run one after another, with no request in between, so two waits that each fit the limit
outlast the cache together. A command whose timeout (2 minutes without one) no longer fits after the time the calls
before it took is refused when its turn comes. A hook cannot renew the cache itself, as only a request of the same
session does; the refusal makes the agent send that request, and the command runs in the next message.

A session that ends its turn while its background work runs makes no request until that work ends, however long it
takes. So the `Stop` hook holds the end of the turn while a subagent of the session runs in the background
(`background_tasks` of the hook's input): when one of them ends, the turn ends and its notification starts the next
one; a minute before the cache expires the agent is sent back to check on them, which renews the cache. After ten
lifetimes of holding, the cache is let go. A command in the background does not hold it: it may be a server that never
ends, and one that only takes long is already bounded by the limit above. Claude ends a turn that hooks held eight times in a row with no
tool call (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`), so the agent is asked to check with a tool.

A command or a monitor that nobody needs any more still wakes the agent that started it when it ends, by its own time
limit at the latest: a subagent that has long reported writes its whole context again, and then its caller does. So
a session and a subagent (`SubagentStop`) that end with one they started are sent back, once for each, to stop what
they no longer need; a server that must go on stays. The subagent is asked to repeat its answer, as its caller reads
only the last one.

These hooks are in [hooks/claude.json](hooks/claude.json), which only the Claude manifest names (`"hooks"` in
`.claude-plugin/plugin.json`; Claude loads `hooks/hooks.json` as well). Codex loads `hooks/hooks.json` alone.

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
