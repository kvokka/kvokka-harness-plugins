# gate-guard

The gate's runs stay the gate's. In a project whose gate runs between an agent's sessions (a T3 review loop), the agent
runs the tests its change may affect, by a filter; the whole suites, the gate itself and the linter are refused.

A `PreToolUse` hook on `Bash`, for Claude Code and Codex, in sessions and subagents. It acts only in a Git repository
whose top level has a `t3.json` with a script named `ci`; anywhere else it stays silent. There it refuses, with a
one-line reason that says what to do instead:

- the gate: the `ci` script's command with no arguments after it (`./scripts/ci.sh`, `./scripts/ci.sh > log`),
  `mise run ci` and `mise run ci:*`; the same command with arguments (`./scripts/ci.sh test unit FILTER`) passes,
  since a project's test tasks may go through it;
- a test task without a filter: `mise run test:NAME` with no `-- FILTER` after it (also `mise r` and
  `mise test:NAME`), but `test:e2e` and `test:load`, which run whole on the owner's request;
- tests outside the tasks, where `mise.toml` defines a `test:` task: `cargo test` (but `cargo test --no-run`) and
  `cargo nextest`;
- the linter: `cargo clippy` and `mise run lint`.

It reads every simple command of the input (after `;`, `&&`, `|`, inside `( )` or `{ }`, in a loop, over escaped
newlines) past the words that run another command (`timeout`, `env`, `nice`, `time`, `bash`, `mise exec … --`,
assignments) and past redirections, and skips comments and the bodies of here-documents. It reads words and quotes
only: it does not expand variables, aliases or functions, look into `sh -c '...'` strings or substitutions, or follow
a `cd` into another repository.

Needs `jq`, `git` and `awk`.
