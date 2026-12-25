# kvokka-harness-plugins

Plugins for [Claude Code](https://code.claude.com) and the [OpenAI Codex CLI](https://github.com/openai/codex). Each
plugin lives in one directory with two manifests and shared hooks and scripts. Install plugins from this
marketplace and enable the ones a session needs. They also run under
[T3 Code](https://github.com/pingdotgg/t3code) ([Using with T3 Code](#using-with-t3-code)).

| Plugin | What |
|---|---|
| [before-after](plugins/before-after/README.md) | capture a terminal command or a browser scenario on two commits as local PNGs |
| [user-report](plugins/user-report/README.md) | a T3 Code fork chooses when to report and runs comparisons with [before-after](plugins/user-report/README.md#install-both-plugins) |
| [dcg](plugins/dcg/README.md) | every shell command goes through `dcg` (destructive_command_guard) before it runs |
| [context-budget](plugins/context-budget/README.md) | past a soft context limit the agent wraps up; past a hard one the session stops, its state in a file |
| [shell-tools](plugins/shell-tools/README.md) | agents search with `rg` and `ast-grep` and read JSON with `toon` |
| [gate-guard](plugins/gate-guard/README.md) | the gate, a whole suite and the linter stay the gate's: an agent runs tests by a filter |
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
| `python3` | `bin/codex-trusted`, writer-guard, decision-form | `mise use -g python` |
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

### Verified hook updates

Codex checks the whole plugin again when a hook runs. An update can require another review in
`/hooks` even when the command stays the same. To delegate that review for selected plugins,
install [codex-trusted](bin/codex-trusted) from a reviewed checkout and keep the executable outside
the plugin cache. Use Python 3.11 or newer on Unix and sign in to GitHub CLI with read access.

```sh
install -Dm755 bin/codex-trusted ~/.local/bin/codex-trusted
gh api repos/kvokka/kvokka-harness-plugins --jq .id
```

In each Codex home, create `trusted-marketplaces.toml` owned by your user and writable only by you.
The default home is `~/.codex`. Check the repository ID and who can publish to its main branch before
adding a plugin. Each entry authorizes all enabled hooks shipped in that plugin, including new commands.

```toml
[marketplaces]
"user-report@kvokka-harness-plugins" = "kvokka/kvokka-harness-plugins#1473284937"
```

Launch `codex-trusted` with your usual Codex arguments. It finds `codex` on PATH or uses
`CODEX_TRUSTED_REAL`. Without a policy, Codex handles hook trust itself.

- For new or modified hooks, the wrapper checks the configured HTTPS URL, installation metadata,
  repository ID and current GitHub-verified commit on `main`. It checks the catalog and installed plugin
  files against the Git tree and compares their fingerprint with the one Codex reports. It rejects
  links and generated runtime files during approval. Root plugins can contain Codex's Git metadata.
  The Git index can change independently of the checked source files.
- The wrapper serializes checks in each home. It records the last verified revision per repository
  in `.verified-plugin-revisions.json` to refuse rollbacks and divergent history. It trusts GitHub's
  verification and branch permissions. Protect the wrapper, policy, account, local configuration and
  runtime from other writers. Existing approvals stay under Codex's own checks.
- The CLI checks at launch and after successful `plugin add` and `plugin marketplace upgrade` commands.
  For stdio app-server clients such as T3 it checks before starting, resuming or forking a thread and
  before each new turn. It reloads approvals in the same process. An update during a running turn
  may require a retry. Reopen an already running standalone CLI after an external update.
- If verification fails, the wrapper stops the CLI launch or rejects the affected request. Check the
  source and GitHub login. Reinstall a clean copy for unexpected files. Use the original Codex binary
  and `/hooks` for manual review. Removing an entry stops future approvals and leaves past approvals intact.

Tested with Codex 0.180.0. Each plugin must use a local source in the Git marketplace and declare its hooks
in `hooks/hooks.json`. Use a full checkout of the default branch `main` or an explicit `main` ref.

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
