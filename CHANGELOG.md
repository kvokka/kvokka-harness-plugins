# Changelog

Each plugin has its own version; its section lists its releases, newest first.

## Repository tags

### v0.3.0 (unreleased)

- Remove `agent-mail-reservations`, the only hook in `.pre-commit-hooks.yaml`. Repositories that pin v0.2.0
  should remove this repository from their prek or pre-commit configuration.

### v0.2.0

- The hook `agent-mail-reservations` (agent-mail 0.2.0); its output shows on a passing commit too.

## project-video

### 0.4.0

- Run on Bun 1.5 instead of Node.js and npm. To move a project that has a film or a documentation site:
  1. in the directory of each film and in `docs/`, run `bun install`, which takes the versions over from
     `package-lock.json`, commit `bun.lock` and delete `package-lock.json`;
  2. in the `package.json` of each film, take the `scripts` of the [starter](plugins/project-video/skills/project-video/starter/package.json)
     and keep your commit in `update`;
  3. change the first line of a `facts` script written for Node.js to `#!/usr/bin/env bun`;
  4. replace Node.js with Bun under `[tools]` in `mise.toml`.

  The first update after that renders every scene.

### 0.3.1

- Refuse to render when the browser draws no text. Without a system font a film had no words at all, and the build passed.
- Leave `film.mp4` and `film.lock.json` of a new film out of Git, because the documentation site keeps them.
- Refuse a build when `docs/site.sh` and a film name different commits of the plugin. The README has the rule with which
  Renovate updates both.
- Say that the result of `docs/site.sh request` appears among the checks of an open pull request alone.

### 0.3.0

- Ask Cloudflare for a preview of the current commit with `docs/site.sh request`. The steps for Cloudflare now keep pushes to
  other branches from using up the build minutes, and close a private site before its first build.
- Take the project's name in a new film from the heading of `README.md`. On a build machine the film showed the name of the
  checkout's directory.

### 0.2.1

- Build a site on Cloudflare without the tools that its image asks for in its home and its variables. One of them failed the
  build.
- Publish a site in time zones where it is still yesterday.
- Play films in Safari: a small worker sends the parts of a film that the browser asks for.
- Turn on the addresses of the site and of its preview with the deployment.

### 0.2.0

- Build a project's documentation site with its films and publish it on Cloudflare or GitHub Pages. The site keeps the
  rendered films, and each build takes the last ones from there and renders only the scenes that changed.

### 0.1.0

- Plan a film about a project with the user: three storylines, a sheet of numbered sketches, a draft with sound. HyperFrames
  v0.10.79 renders it, and its skills are a dependency.
- Update a film with one command that a project pins to a commit. It renders only the scenes whose picture changed, takes
  the rest from the last film without encoding again, and keeps the last film when anything fails.

## session-hold

### 0.1.0

- Show a session the note a watcher left it, once. While the watcher holds a session, refuse its shell commands that do
  more than list or delete files.

## user-report

### 0.8.0

- Run on Bun 1.5 instead of Node.js. Put `bun` on the provider's PATH before the update, then approve the hooks again in
  `/hooks`. The hook starts in the plugin's directory, so the `bunfig.toml` and `.env` of a project do not reach it.

### 0.7.1

- Explain how to check pending hook approvals in the provider's Codex home.

### 0.7.0

- Read `.user-report/fork.md` and `.user-report/display.md` from the current Git worktree
  before looking up each prompt in the provider profile.

### 0.6.0

- Ask the fork to calculate metrics in code and check coverage and group totals before delivery.
- Show the mascot in 3% of HTML reports by default. Set `USER_REPORT_MASCOT_PERCENT` to
  adjust the probability for a provider.

### 0.5.2

- Keep report titles aligned to the left and place the animated mascot at the right edge.

### 0.5.1

- Animate the tongue separately from the smile. The mascot peeks up once and ducks back
  out of view. Reduced motion keeps the still pose.

### 0.5.0

- Bundle a vector mascot for HTML reports. It plays once and stays beside the heading.
  Reduced motion shows the still pose.
- Document a clean install for both plugins with optional prompt customization.

### 0.4.0

- The fork chooses revisions and a terminal or browser scenario, runs before-after through the
  project's shell and inspects the selected PNGs. Remove the scenario registry and host command
  runner. The fork inherits the source thread's runtime mode.

### 0.3.0

- Edit the fork and display prompts in the provider profile. The fork can skip delivery, return
  finished Markdown or request an authorized before-after capture and inspect both PNGs.
- Add the [joint installation instructions](plugins/user-report/README.md#install-both-plugins).

### 0.2.0

- Show a prepared report automatically in the main chat with one additional display turn. Full-access
  threads get HTML. Other threads get a matching preview PNG when available. Use
  `USER_REPORT_DELIVERY=panel` for link-only delivery.

### 0.1.0

- Link a completed Codex answer to a report in its own T3 Code side chat. The fork previews and renders
  comparisons, illustrations and PR summaries. Pip waves once when motion is enabled.

## decision-form

### 0.2.4

- Enlarge row titles, questions, context, options and the answer field to 140% of the theme's font sizes.

### 0.2.3

- Expire drafts and sent markers after 24 hours without changes. The next cache access removes expired entries.

### 0.2.2

- Restore typed answers, selections and expanded rows when you return to a thread in T3 Code.
  Drafts stay in memory until the client accepts the message or the plugin session ends.

### 0.2.1

- The **Your own answer** field now shows five lines by default, up from two.

### 0.2.0

- Each decision now requires a short `topic`, the `question` and its `context`. Open a row to read the
  question and context above the options. Option titles must contain text.
- A custom answer shows its topic and **Your own answer** in the heading. The message pairs the topic
  with the full answer.

### 0.1.1

- Hide prefixes like `55A.` in row headings while the recommended answer is selected.
- Typing selects **Your own answer**. The heading and the message both use the selected answer only.

### 0.1.0

- The tool `decide` puts an agent's decisions to the user as a form in clients that render MCP Apps: each row shows
  the recommended answer and opens to the others. The form posts the changed decisions as the user's message.
- The files `style.css` and `data` in `~/.config/decision-form` restyle the form; the skill `decision-form-style`
  changes them on request.

## grill-me-gently

### 0.2.0

- Give each decision a topic, question and shared context. Write each option as a standalone answer with
  its own reasons and costs. Requires decision-form 0.2.0 or later.

### 0.1.0

- The skill `grill-me-gently`, short `gmg`: the grill-me interview with each round of questions as a form of
  decision-form.

## read-guard

### Removed

- Remove the standalone plugin from both marketplaces. [Engineering Principles](https://github.com/kvokka/engineering-principles)
  checks required reading with its own hooks. Define project rules in `engineering/reading.toml`.

### 0.2.0

- A plugin can register its own documents for a session and require them before edits in a project.
- Edit targets accept globs. A checkout and plugin that supply the same relative path and text need only one read.

### 0.1.0

- Refuse direct edits of the paths a rule covers until the agent has read the file the rule names. A project gives
  rules in `.read-guard.json`, a caller in the file `READ_GUARD_CONFIG` names.

## before-after

### 0.1.1

- Share one cached uv environment between all copies and versions of the script with the same dependencies.
  To remove the environments left by 0.1.0, run `uv cache prune`.

### 0.1.0

- Compare terminal output and browser views on committed revisions in disposable worktrees. Return local PNGs and command status to the caller.

## writer-guard

### Removed

- Remove the plugin and its hook from both marketplaces. A `.writer-guard` file in a project no longer has any effect.

### 0.1.1

- Reserve the book's landing page (`docs/index.md`) for the writer alongside `docs/SUMMARY.md`.

### 0.1.0

- In projects with a `.writer-guard` file, reserve direct edits to public documentation for the writer subagent
  and keep its edits within those paths.

## gate-guard

### 0.1.0

- First release: in a repository with a gate (`ci` of `t3.json`), the gate, a test task without a filter, tests outside the test tasks and the linter are refused.

## dcg

### Removed

- Remove the plugin and its hook from both marketplaces.

### 0.1.1

- A missing `dcg` is reported with the `mise use -g` command that installs it.

### 0.1.0

- Check each shell command of a Claude or Codex session with the host's `dcg` before it runs; without `dcg` no
  command runs.

## shell-tools

### Removed

- Remove the plugin from both marketplaces. The startup index of
  [engineering-principles](https://github.com/kvokka/engineering-principles) lists the installed programs instead.

### 0.1.1

- A missing `jq` is reported with `mise use -g jq`; the README names the mise command of each tool.

### 0.1.0

- Tell each Claude or Codex session and subagent to search with `rg` and `ast-grep` and to read JSON with `toon`.

## conventional-commits

### Removed

- Remove the session-start hint from both marketplaces. Independently installed Git hooks still run.

### 0.2.0

- The plugin is the session-start hint only; conventional-pre-commit under prek checks the commits, configured per
  repository. The Git commit-msg check, its gitconfig and the `GIT_CONFIG_*` setup are gone.
- The hint names the types conventional-pre-commit accepts and asks for `revert: <subject>` in place of Git's
  `Revert "..."`, which that check refuses.
- A missing `jq` is reported with `mise use -g jq`.

### 0.1.0

- Git refuses a commit of a Claude or Codex session whose subject is not a Conventional Commit, merge and revert
  subjects aside; the session start gives the agent an example subject.

## context-budget

### Removed

- Remove the plugin from both marketplaces. Set the limit in the harness: `autoCompactWindow` in Claude,
  `model_context_window` in Codex.

### 0.2.0

- Raise the default hard limit from 420000 to 460000 tokens for Claude and Codex. The soft limit stays at
  300000 tokens. An explicit `CONTEXT_BUDGET_HARD` still takes precedence.

### 0.1.1

- A missing `jq` is reported with `mise use -g jq`.
- The README sets the harness's compaction at about 600000 tokens: Claude `autoCompactWindow` 633000, Codex
  `model_auto_compact_token_limit` 600000.
- The dump of a stopped session in a repository with no commits yet shows its status, not "not a git checkout".

### 0.1.0

- Bound the context of a Claude or Codex session: a wrap-up note past `CONTEXT_BUDGET_SOFT`, no subagents past it,
  and a stop with a dump of the work's state past `CONTEXT_BUDGET_HARD`, also when the harness tries to compact
  past it.

## agent-mail

### Removed

- Remove the plugin from both marketplaces and retire its MCP server and reservation checks. Existing mailboxes
  and session data are untouched.

### 0.2.0

- The commit check is the prek (pre-commit) hook `agent-mail-reservations` of this repository's
  `.pre-commit-hooks.yaml`, installed per repository, in place of a Git include in the session's environment.
  It lets the commits of an agent session without the plugin through with a warning, and refuses those of a
  session whose registration failed: the session start now keeps such a session with no name.
- A session's mail name is kept per harness session (`session_id`; `CLAUDE_CODE_SESSION_ID` or `CODEX_THREAD_ID` in
  the commit check), no longer per inherited `T3CODE_THREAD_ID`, so a session started inside another one has a
  mail name of its own. The commit check counts the names of every session it runs in, both ids, as its own.
- The server counts as up once `/health/liveness` answers, so a server whose readiness reports it unavailable (a
  stale database probe, indexes warming up) is not started again.
- The MCP entry is `bin/agent-mail mcp`, a stdio relay that starts the server before it relays: the harnesses
  connect MCP servers before the session-start hook runs, so the first session of a cold machine had no tools. It
  follows `AGENT_MAIL_HOST` and `AGENT_MAIL_PORT`, so another port needs no MCP entry of the user's own.
- A missing `jq` or `mcp-agent-mail` is reported with the `mise use -g` command that installs it.

### 0.1.0

- Coordinate Claude and Codex agents in one repository through one Agent Mail server per machine, started and
  restarted by the plugin: a mail identity per session, the protocol in its context, a Git check that refuses commits
  of paths another agent holds, and the release of reservations at the session's end.

## agents

### Removed

- The plugin is gone: a coder's subagents are defined in the coder's own profile, in each
  harness's native form.

### 0.2.0

- The expert is a native subagent of Claude, `agents:expert`, with the `expert` skill loaded into its context; a
  Codex role points at the same skill from `$CODEX_HOME/agents/expert.toml`.
- Each session gets a note that sends work needing no judgement to a subagent on a cheaper model
  (`AGENTS_CHEAP_MODELS`).
- The skills `coder` and `reviewer` are gone: the text of a workflow's roles belongs to the workflow.

### 0.1.1

- The coder consults the expert through T3's `delegate_task` under T3 Code, and otherwise asks the user to run
  the expert on its brief.

### 0.1.0

- Skills `coder`, `reviewer` and `expert` for Claude and Codex: how each role works, with the output format left to
  the caller.

## cache-warm

### Removed

- Remove the cache reminders from both harnesses and the Claude hooks that restricted foreground calls
  and held turns open for background work.

### 0.5.0

- Claude only: a session or a subagent that ends while a command or a monitor it started still runs in the background
  is sent back, once for each, to stop what it no longer needs; the note asks for the same.

### 0.4.0

- Claude only: a `Bash` call in the foreground whose timeout no longer fits in the cache's lifetime after the calls
  before it in the same message is refused when its turn comes; the note asks for one wait per message.

### 0.3.0

- Claude only: the end of a main session's turn is held while a subagent it started in the background runs; its end
  lets the turn end, and a minute before the cache expires the agent is sent back to check with a tool call. After
  ten lifetimes of holding the cache is let go.
- Claude only: a `Bash` call in the foreground with a `timeout` longer than the cache's lifetime less half a minute is
  refused.
- The note asks for a check with one tool call when the agent is sent back, instead of promising the harness's
  checks after the turn's end.

### 0.2.0

- The note says that a subagent or command in the foreground is a wait no check can interrupt, that the checks go on
  after the turn's end, and that they are not the polling other instructions forbid.
- Claude only: a call of the `Agent` tool with `run_in_background: false` is refused, and a subagent's call that does
  not ask for the background.

### 0.1.0

- Tell each Claude or Codex session and subagent how long its prompt cache lives (`CACHE_WARM_TTL`) and to keep it
  warm while it waits: no wait longer than the lifetime, long work in the background, and no checks past ten
  lifetimes.

## warm-worktrees

### 0.1.0

- A Claude worktree (`isolation: "worktree"`, `EnterWorktree`) goes to `~/.t3/worktrees/<repository>/<name>` on the
  commit of the session's checkout, with a copy-on-write clone of its cargo `target/`; its removal drops the
  worktree and its branch, unless the branch has commits on no other ref.
