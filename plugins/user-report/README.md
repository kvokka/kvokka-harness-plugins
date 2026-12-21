# user-report

After a Codex answer, a T3 Code fork decides whether a separate report would help. A clear answer
can stand on its own. Otherwise the fork can prepare a text comparison, a chart, an illustrated
answer or a pair of screenshots. The original answer stays visible.

## Install both plugins

**T3 Code and Codex are required.** Install both plugins in the Codex home used by the
[T3 provider](../../README.md#using-with-t3-code). This example uses `codex-coder`.
[before-after](../before-after/README.md) provides the capture skill. Agents can also use
it directly. **user-report** prepares and delivers the report.

1. On the T3 host, put `codex`, `t3`, Node.js with built-in SQLite and WebSocket support
   (for example Node 24), Git and `uv` on the provider's PATH. Install the
   [Chromium system libraries](https://playwright.dev/python/docs/browsers#install-system-dependencies).
2. In a shell on that host, run the following commands. Skip the marketplace line if the
   marketplace is already registered. For a local build, run from the repository root
   and use `codex plugin marketplace add "$PWD"` for that line.

```sh
export CODEX_HOME="$HOME/.t3/codex-coder"
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add before-after@kvokka-harness-plugins
codex plugin add user-report@kvokka-harness-plugins
cache="$CODEX_HOME/plugins/cache/kvokka-harness-plugins"
"$cache"/before-after/*/skills/before-after/scripts/before-after install
```

3. In the same shell, run `codex`, open `/hooks` and trust the three user-report hooks
   (`UserPromptSubmit`, `PreToolUse` and `Stop`). If the provider already uses
   [codex-trusted](../../README.md#codex), it handles this on startup.
4. Start a **new T3 thread** with that provider. Try **Give me a short summary of the last
   two commits and have user-report show the files changed in each as a separate HTML chart.**
   The chart should appear below the answer. In supervised modes the main chat shows a static preview.

Set `T3CODE_HOME` in the provider environment if the server uses a directory other than
`~/.t3`. Delivery stays inactive in Claude Code and outside T3.

## Edit the prompts

To customize reports for one repository, put either or both files in `.user-report/`
at the root of the current Git worktree. The hook finds that root even from a subdirectory.
For example, add only `.user-report/fork.md` to change how reports are prepared and keep
the provider's display instructions.

The hook reads each prompt independently on every invocation. The first matching file
supplies the entire template.

1. The current worktree's `.user-report/` directory. The hook ignores symlinks for this
   directory and its prompt files. Outside Git it skips this step.
2. The provider profile, or the absolute directory set by `USER_REPORT_DIR` in the provider environment.
3. The bundled prompt.

Review changes to these files before working in an unfamiliar checkout. They supply
instructions to the fork and the main model.

To customize the provider profile, run this optional block in the same shell as the install commands.

```sh
profile="$CODEX_HOME/plugins/data/user-report-kvokka-harness-plugins"
mkdir -p -m 700 "$profile"
for file in fork.md display.md; do
  if [ ! -f "$profile/$file" ]; then
    cp "$cache"/user-report/*/"$file" "$profile/$file"
  fi
done
```

You can edit project or profile prompts without reinstalling, trusting hooks again or
starting a new thread. Delete an override to use the next template in the list.

| File | What it controls |
|---|---|
| [fork.md](fork.md) | When to skip, how to present facts, what to compare and how to include the mascot |
| [display.md](display.md) | How the main model presents the finished result. Keep `{{delivery}}` where the tool arguments or prepared Markdown belong. If omitted, the hook appends them. |

For example, add this rule to `fork.md` to guide the choice of screenshots.

> For CLI changes show the same input on both revisions. For UI changes capture just the
> affected component. Skip routine status messages.

The hook appends delivery instructions. The fork can return `SKIP`, send `TEXT` followed by
finished Markdown including image references, or preview and render HTML.

## Automatic comparisons

Ask for the behavior you want to see, for example **Show how the CLI handles an empty file
before and after this fix.** The fork reads the project rules, Git history, relevant code and
tests. It chooses the base and candidate commits, designs a reproducible example and runs
the installed [before-after skill](../before-after/skills/before-after/SKILL.md) from its shell.
There is no per-project setup.

The fork inherits the source thread's runtime mode. **In full-access mode the fork can run
commands with full access.** Put test restrictions in the project's instructions and hooks.
The worker never runs a command supplied by the model. The native shell runs the capture
under the project's normal approval and sandbox rules. The capture tool's temporary worktrees
share Git metadata. See [capture limits](../before-after/README.md#scope-and-limits).

The fork checks exit codes, opens both PNGs with `view_image` and can repeat the capture.
Only the selected pair needs to appear in the final Markdown. Keep the files in the capture
directory available while you need the images. Git captures exclude uncommitted edits.
If a project rule or missing prerequisite prevents a useful capture, the fork can explain
the limitation in text.

## Numbers and charts

The default fork prompt asks the model to compute metrics in code, account for each source
record once and reconcile each group total with the source before showing a breakdown.
The fork performs these checks. The hook does not validate arbitrary chart data.

## Mascot frequency

The [mascot](mascot.svg) appears on the right in **3% of HTML reports** by default.
It peeks up, sticks out its tongue and ducks back down. Reduced motion keeps it still.
Other reports reserve no space for it. Preview, render and retries use the same choice
for a given report.

Set `USER_REPORT_MASCOT_PERCENT` in the [T3 provider environment](../../README.md#using-with-t3-code).
Use a number from `0` (never) to `100` (always). Missing, empty or invalid values use `3`.
For example, to see the animation in every HTML report, add this entry to the provider's
`environment` array and start a new session.

```json
{ "name": "USER_REPORT_MASCOT_PERCENT", "value": "100" }
```

When customizing `fork.md`, keep the SVG instructions and `{{mascotCommand}}` inside
`{{#mascot}}` and `{{/mascot}}`. The hook omits that block when the mascot is absent.

## Delivery and cost

Each eligible answer uses one fork turn to decide, capture and review. The fork uses the
source model and options. Cache hits depend on the provider. The fork can use `html_preview`
and `html_render` for a visual report.
The report instructions prohibit publishing and PR changes. The hook blocks direct PR
tools. Shell permissions follow the project.

| Outcome | Main chat | Extra main model turns |
|---|---|---|
| Skip | Original answer only | 0 |
| `USER_REPORT_DELIVERY=inline` (default) | Finished Markdown, PNGs or interactive HTML | 1 |
| `USER_REPORT_DELIVERY=panel` | **Report · N** under the original answer, opened with **Open chat** | 0 |

Inline delivery sends `user-report · N`, which T3 displays as a user message. N is the original
run number, counting earlier display turns. Full-access threads render a prepared HTML file once.
Other modes use a static PNG from a matching preview. The display instruction, final Markdown or
tool call and receipt remain in the main history. Preparation and image pixels stay in the fork.

If a newer run is present at delivery, a matching preview is missing or the display turn fails,
the worker links the side chat to the original run. T3 may queue the display message if a new
request arrives between the last check and dispatch.

## Operation

The Stop hook starts a bounded worker. It matches the Codex session and turn to the active root
attempt using T3's local `userdata/statev2.sqlite` projections in read-only mode. It waits up to
one minute for completion and skips superseded, interrupted, delegated, workflow and side-chat
runs. Deterministic command IDs and a display marker prevent duplicate delivery and recursion.

The worker uses `t3 auth session issue` for one-minute local sessions with `orchestration:read`
and `orchestration:operate`. It sends protocol 2 commands over loopback. This depends on T3's
projection schema and client RPCs. A timeout can leave an unlinked side chat. Check hook events
and `last-error` in the plugin data directory. This directory also holds report files and render
reservations. Keep PNGs while their Markdown references are in use. Remove user-report with
`codex plugin remove user-report@kvokka-harness-plugins` in the same Codex home.
