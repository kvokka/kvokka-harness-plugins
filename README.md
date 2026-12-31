# kvokka-harness-plugins

Plugins for [Claude Code](https://code.claude.com) and the [OpenAI Codex CLI](https://github.com/openai/codex). Each
plugin lives in one directory with two manifests and shared hooks and scripts. Install plugins from this
marketplace and enable the ones a session needs. They also run under
[T3 Code](https://github.com/pingdotgg/t3code) ([Using with T3 Code](#using-with-t3-code)).

| Plugin | What |
|---|---|
| [before-after](plugins/before-after/README.md) | capture a terminal command or a browser scenario on two commits as local PNGs |
| [user-report](plugins/user-report/README.md) | a T3 Code fork chooses when to report and runs comparisons with [before-after](plugins/user-report/README.md#install-both-plugins) |
| [gate-guard](plugins/gate-guard/README.md) | the gate, a whole suite and the linter stay the gate's: an agent runs tests by a filter |
| [decision-form](plugins/decision-form/README.md) | a form in clients that render MCP Apps. Each row shows a recommended answer and opens to the question, context and options |
| [grill-me-gently](plugins/grill-me-gently/README.md) | the grill-me interview with each round as a decision-form |
| [session-hold](plugins/session-hold/README.md) | a watcher outside the session leaves it a note, or holds it to commands that list and delete files |
| [short-output](plugins/short-output/README.md) | preview long shell logs and keep the full output in private files |
| [project-video](plugins/project-video/README.md) | plan a film about a project with the agent; an update renders only the scenes that changed |
| [warm-worktrees](plugins/warm-worktrees/README.md) | a Claude subagent's worktree goes beside T3's, with a copy-on-write clone of the cargo build |

Each plugin's README says what the host needs and which environment variables it reads. Its `CHANGELOG.md` and the
[releases](https://github.com/kvokka/kvokka-harness-plugins/releases) list its versions.

## Tools

The plugins use tools of the host, each installed with one [mise](https://mise.jdx.dev) command. A hook that misses
a tool fails and names the command.

| Tool | Used by | Install |
|---|---|---|
| `uv`, Git, Chromium | [before-after](plugins/before-after/README.md#setup) | `mise use -g uv`, system Git and the skill's browser setup |
| Bun, T3 Code | user-report | `mise use -g bun@1.5` and the [T3 CLI](https://github.com/pingdotgg/t3code) |
| Bun, `uv`, FFmpeg | [project-video](plugins/project-video/README.md#install) | `mise use -g bun@1.5 uv ffmpeg` |
| `jq` | warm-worktrees, gate-guard | `mise use -g jq` |
| `python3` | decision-form, session-hold, short-output | `mise use -g python` |
| Bash | short-output | the system's package manager |
| `git` | warm-worktrees, gate-guard | the system's package manager (mise has no `git`) |

## Install

### Claude Code

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install session-hold@kvokka-harness-plugins     # and so on, one per plugin
```

A plugin installed this way is on in every session. To turn it on for some sessions only, disable it at user scope
and enable it in the settings of those sessions:

```sh
claude plugin disable session-hold@kvokka-harness-plugins
claude --settings '{"enabledPlugins":{"session-hold@kvokka-harness-plugins":true}}'
```

`claude plugin install --scope project` enables a plugin for one repository instead. To try a plugin of a local
checkout without installing it: `claude --plugin-dir ~/src/kvokka-harness-plugins/plugins/session-hold` (repeat
`--plugin-dir` per plugin).

### Codex

```sh
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add session-hold@kvokka-harness-plugins          # and so on, one per plugin
```

This enables each plugin in `$CODEX_HOME/config.toml`:

```toml
[plugins."session-hold@kvokka-harness-plugins"]
enabled = true
```

Sessions that need another set of plugins get a `CODEX_HOME` of their own (`CODEX_HOME=~/.codex-coder codex plugin
add ...`, then `CODEX_HOME=~/.codex-coder codex`).

In the same Codex home, open `/hooks` and review the commands of each plugin you enable.
Codex checks the plugin files when it runs a hook. After a plugin update, check `/hooks` again
even if the command stayed the same.

### Settings

The plugins read environment variables, listed in each plugin's README. Set them the usual way: in the shell that
starts the harness (`SESSION_HOLD_DIR=/var/lib/watcher claude`), or for Claude in the `env` of its settings.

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
        "launchArgs": "--settings '{\"enabledPlugins\":{\"session-hold@kvokka-harness-plugins\":true}}'"
      },
      "environment": [
        { "name": "SESSION_HOLD_DIR", "value": "/var/lib/watcher" }
      ]
    }
  }
}
```

A Codex instance can have its own `CODEX_HOME`. Set `homePath` to that directory
and use it for [plugin installation and hook review](#codex).

```json
{
  "providerInstances": {
    "codex-coder": {
      "driver": "codex",
      "displayName": "Codex coder",
      "enabled": true,
      "config": {
        "homePath": "/home/<you>/.t3/codex-coder"
      },
      "environment": [
        { "name": "SESSION_HOLD_DIR", "value": "/var/lib/watcher" }
      ]
    }
  }
}
```

## Development

The rules for agents working on this repository are in [AGENTS.md](AGENTS.md). `mise install` installs what the tests and
the hooks need, and `mise run check` runs the tests. CI runs them when a pull request opens or leaves draft, and before a
release.

[hk](https://hk.jdx.dev) runs the Git hooks of [hk.pkl](hk.pkl), over the whole tree with `mise exec -- hk check --all`.
A machine can add the global ones of [kvokka/dotfiles](https://github.com/kvokka/dotfiles#git-hooks), `shellcheck` among
them. CI runs both sets when a pull request opens or leaves draft. A comment on the pull request lists the known vulnerabilities of the tools and actions.
