# kvokka-harness-plugins: rules for agents

Plugins that work in both Claude Code and OpenAI Codex CLI from one directory each. What each plugin does is in its
own `README.md`; how to install them is in the root `README.md`.

## Layout

```
.claude-plugin/marketplace.json            Claude marketplace: every plugin, source ./plugins/<name>
.agents/plugins/marketplace.json           Codex marketplace: the same plugins
plugins/<name>/.claude-plugin/plugin.json  Claude manifest and any Claude-only hooks
plugins/<name>/.codex-plugin/plugin.json   Codex manifest (needs "interface": {"displayName": ...})
plugins/<name>/hooks/hooks.json            hooks of both harnesses; commands use ${CLAUDE_PLUGIN_ROOT}
plugins/<name>/...                         scripts, prompts, skills
hk.pkl, mise.toml, tasks.toml              the Git hooks of this repository alone, its tools and its tasks
release-please-config.json                 every plugin, for the release pull request
tests/run                                  the test runner; tests/<name>.sh and tests/*.py are its tests
```

## Constraints

1. Nothing of loop-manager: no beads or tracker, no dollar budgets, no daemons, no T3-notify/run-card glue, no
   `LOOP_MANAGER_*` variables, no `loop-manager` command.
2. Do not re-implement what T3 or its workflows do natively (lessons, notifications, run cards, orchestration). T3's
   own tools come first; any extra needs the owner's approval first.
3. One plugin is one directory for both harnesses: two manifests, shared hooks and scripts. No copies of code or
   prompts per harness.
4. A plugin works out of the box once installed from the marketplace: no clone of this repository, no variable that
   points at it.
5. Native harness mechanisms only. What a harness cannot do through a plugin, it does not get; do not emulate it.
6. Do not replace the harness's system prompt, and do not layer a role on top of the harness's own agents.
7. Instructions for agents come from a plugin (a hook or a skill), never pasted into the user's CLAUDE.md/AGENTS.md.
8. No systemd, Pitchfork or other service manager: a long-lived service a plugin needs is started and restarted by
   the plugin itself.
9. No script edits the config of T3 or of a harness. Setup is README snippets, including the env variables needed.
10. No `doctor` and no version checks: a hook that misses a tool fails with a clear reason.
11. Less code is better; no stubs, no code "for later".
12. The product is in English. Tests live in `tests/`; CI runs them and the Git hooks.
13. A plugin is general-purpose: it carries no name or rule of a particular project or workflow and takes its
    settings from where it is called (the project's root, the profile that enables it). Prefer a reusable plugin to
    a single-purpose one when the abstraction is cheap: the next use is then a setting, not another plugin.

## Working on a plugin

- Shell scripts are POSIX `sh` or `bash` with `set -eu` and pass `shellcheck`. Hooks read the hook input as JSON on
  stdin and answer in a form both harnesses accept; where they differ (Codex rejects `continue` on `PreToolUse`), the
  script tells them apart by the input (`turn_id` is Codex's).
- Test a hook by feeding it JSON on stdin; never run live models (`claude -p`, `codex exec`, T3 threads).
- Run `mise run check` and `mise exec -- hk check --all` before handing work over. The second runs the hooks of
  `hk.pkl`. CI and some machines add the global ones of [kvokka/dotfiles](https://github.com/kvokka/dotfiles#git-hooks),
  `shellcheck` among them. If Git has no `core.hooksPath`, run `mise exec -- hk install` once.
- `mise.toml` declares every program that a test, a hook or a script of this repository calls, even if the global hooks
  bring it too. Nothing here depends on the dotfiles of a machine.
- Never edit a version or a `CHANGELOG.md`: [the release](#releases) writes both. Any change to a plugin's files makes
  Codex see its hooks as modified, so they need trust again.
- Docs describe how things work now: no history. No absolute paths of anyone's machine (use `~`).
- Commits are small, atomic, with Conventional Commit subjects.

## Releases

The [shared workflow](https://github.com/kvokka/gh-workflows#releases) keeps one release pull request open for all plugins.
It raises the version of each plugin whose files changed, in both manifests, and adds the commits to the plugin's
`CHANGELOG.md`. Merging it publishes a release per plugin, such as `gate-guard-v0.1.1`. Only the owner decides on that merge.

- Merge every pull request with [squash](https://github.com/kvokka/gh-workflows#merge-with-squash). After an ordinary merge, the
  changelog has a change twice or misses it.
- The title of the squashed commit becomes the entry, so write the title of the pull request, or of its only commit, for the
  users of the plugin. It counts for each plugin the pull request touches. Give plugins that need different entries separate
  pull requests.
- For a new plugin, start both manifests and `.release-please-manifest.json` at `0.0.0` and add it to
  `release-please-config.json`. The first `feat` releases it as 0.1.0.
