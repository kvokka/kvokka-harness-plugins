# kvokka-harness-plugins

Plugins for [Claude Code](https://code.claude.com) and the [OpenAI Codex CLI](https://github.com/openai/codex). Each
plugin lives in one directory with two manifests and shared hooks and scripts. Install plugins from this
marketplace and enable the ones a session needs. They also run under
[T3 Code](https://github.com/pingdotgg/t3code) ([Using with T3 Code](#using-with-t3-code)).

| Plugin | What |
|---|---|
| [before-after](plugins/before-after/README.md) | capture a terminal command or a browser scenario on two commits as local PNGs |
| [user-report](plugins/user-report/README.md) | a T3 Code fork chooses when to report and can request captures from [before-after](plugins/user-report/README.md#install-both-plugins) |
| [dcg](plugins/dcg/README.md) | every shell command goes through `dcg` (destructive_command_guard) before it runs |
| [context-budget](plugins/context-budget/README.md) | past a soft context limit the agent wraps up; past a hard one the session stops, its state in a file |
| [shell-tools](plugins/shell-tools/README.md) | agents search with `rg` and `ast-grep` and read JSON with `toon` |
| [gate-guard](plugins/gate-guard/README.md) | the gate, a whole suite and the linter stay the gate's: an agent runs tests by a filter |
| [read-guard](plugins/read-guard/README.md) | an agent reads the files its rules name before it edits the paths they cover |
| [decision-form](plugins/decision-form/README.md) | a form in clients that render MCP Apps. Each row shows a recommended answer and opens to the question, context and options |
| [grill-me-gently](plugins/grill-me-gently/README.md) | the grill-me interview with each round as a decision-form |
| [writer-guard](plugins/writer-guard/README.md) | projects can reserve direct edits to public documentation for the writer subagent |
| [warm-worktrees](plugins/warm-worktrees/README.md) | a Claude subagent's worktree goes beside T3's, with a copy-on-write clone of the cargo build |

Each plugin's README says what the host needs and which environment variables it reads. The versions are in
[CHANGELOG.md](CHANGELOG.md).

## Tools

The plugins use tools of the host, each installed with one [mise](https://mise.jdx.dev) command. A hook that misses
a tool fails and names the command.

| Tool | Used by | Install |
|---|---|---|
| `uv`, Git, Chromium | [before-after](plugins/before-after/README.md#setup) | `mise use -g uv`, system Git and the skill's browser setup |
| Node.js, T3 Code | user-report | `mise use -g node@24` and the [T3 CLI](https://github.com/pingdotgg/t3code) |
| `jq` | context-budget, shell-tools, warm-worktrees, gate-guard | `mise use -g jq` |
| `dcg` | dcg | `mise use -g github:Dicklesworthstone/destructive_command_guard` |
| `rg` | shell-tools | `mise use -g ripgrep` |
| `ast-grep` | shell-tools | `mise use -g ast-grep` |
| `toon` | shell-tools | `mise use -g github:Dicklesworthstone/toon_rust` |
| `python3` | `bin/codex-trusted`, writer-guard, read-guard, decision-form | `mise use -g python` |
| `git` | context-budget, warm-worktrees, gate-guard | the system's package manager (mise has no `git`) |

## Install

### Claude Code

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install dcg@kvokka-harness-plugins     # and so on, one per plugin
```

A plugin installed this way is on in every session. To turn it on for some sessions only, disable it at user scope
and enable it in the settings of those sessions:

```sh
claude plugin disable context-budget@kvokka-harness-plugins
claude --settings '{"enabledPlugins":{"context-budget@kvokka-harness-plugins":true}}'
```

`claude plugin install --scope project` enables a plugin for one repository instead. To try a plugin of a local
checkout without installing it: `claude --plugin-dir ~/src/kvokka-harness-plugins/plugins/dcg` (repeat
`--plugin-dir` per plugin).

### Codex

```sh
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add dcg@kvokka-harness-plugins          # and so on, one per plugin
```

This enables each plugin in `$CODEX_HOME/config.toml`:

```toml
[plugins."dcg@kvokka-harness-plugins"]
enabled = true
```

Sessions that need another set of plugins get a `CODEX_HOME` of their own (`CODEX_HOME=~/.codex-coder codex plugin
add ...`, then `CODEX_HOME=~/.codex-coder codex`).

Codex runs a plugin's hook only once the user trusts it (`/hooks` in the TUI), and any change of the plugin, an
update included, makes it untrusted again; Codex then skips the hook without a word. Until Codex trusts plugin hooks
on its own, run Codex through [`bin/codex-trusted`](bin/codex-trusted). Through `codex app-server` in its
`CODEX_HOME` it trusts the hooks of the installed, enabled plugins of the marketplaces in
`CODEX_TRUSTED_MARKETPLACES` (names split by spaces or commas, default `kvokka-harness-plugins`; add another, e.g.
`ponytail`, for its plugins too), so an update of such a plugin needs no approval. Then it runs the real `codex` (the
first one on `PATH` that is not the wrapper, or `CODEX_TRUSTED_REAL`) with the same arguments. A plugin that is not
installed is left alone. When a hook stays untrusted all the same, Codex is not started: the wrapper names the hooks
and the cause on stderr and exits 1. It needs `python3`:

```sh
curl -fsSL https://raw.githubusercontent.com/kvokka/kvokka-harness-plugins/main/bin/codex-trusted \
  -o ~/.local/bin/codex-trusted && chmod +x ~/.local/bin/codex-trusted
codex-trusted     # instead of codex, with the same arguments
```

### Settings

The plugins read environment variables, listed in each plugin's README. Set them the usual way: in the shell that
starts the harness (`CONTEXT_BUDGET_SOFT=200000 claude`), or for Claude in the `env` of its settings.

The harness controls when it compacts the context. To let Codex compact before the default hard limit of
460000 tokens, set `model_auto_compact_token_limit = 420000`. To have context-budget stop the session first,
the examples below set compaction at about 600000 tokens.

- Claude: `autoCompactWindow` 633000 in its settings, or `claude --settings '{"autoCompactWindow":633000}'`. Claude
  compacts at the window less 33000 tokens (20000 kept for the answer, 13000 for the summary), and caps the window
  at the model's own.
- Codex: `model_auto_compact_token_limit = 600000` in `config.toml`, or `codex -c
  model_auto_compact_token_limit=600000`.

See [context-budget](plugins/context-budget/README.md#settings) for how the two limits meet.

## Using with T3 Code

For automatic reports, [install before-after and user-report together](plugins/user-report/README.md#install-both-plugins)
in the Codex home of the provider that should show them.

A provider instance in `~/.t3/userdata/settings.json` gives its sessions the plugins, the environment and the
launch arguments. T3 expands neither `~` nor `$HOME` in an instance's paths and environment: write absolute paths
(`/home/<you>/...` below).

A Claude instance. With the plugins installed and disabled at user scope (above), the instance enables its own:

```json
{
  "providerInstances": {
    "claude-coder": {
      "driver": "claudeAgent",
      "displayName": "Claude coder",
      "enabled": true,
      "config": {
        "launchArgs": "--settings '{\"enabledPlugins\":{\"context-budget@kvokka-harness-plugins\":true},\"autoCompactWindow\":633000}'"
      },
      "environment": [
        { "name": "CONTEXT_BUDGET_SOFT", "value": "300000" },
        { "name": "CONTEXT_BUDGET_HARD", "value": "460000" }
      ]
    }
  }
}
```

A Codex instance with a `CODEX_HOME` of its own (`homePath`), where its plugins are installed and enabled
(`CODEX_HOME=/home/<you>/.t3/codex-coder codex plugin add ...`), run through the trust wrapper (`binaryPath`):

```json
{
  "providerInstances": {
    "codex-coder": {
      "driver": "codex",
      "displayName": "Codex coder",
      "enabled": true,
      "config": {
        "homePath": "/home/<you>/.t3/codex-coder",
        "binaryPath": "/home/<you>/.local/bin/codex-trusted",
        "launchArgs": "-c model_auto_compact_token_limit=600000"
      },
      "environment": [
        { "name": "CONTEXT_BUDGET_SOFT", "value": "300000" },
        { "name": "CONTEXT_BUDGET_HARD", "value": "460000" }
      ]
    }
  }
}
```

## Development

The rules for agents working on this repository are in [AGENTS.md](AGENTS.md). `tests/run` runs the tests and
`shellcheck`; CI runs it on each push.
