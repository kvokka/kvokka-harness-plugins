# user-report

After a Codex answer, a T3 Code fork decides whether a separate report would help. A clear answer
can stand on its own. Otherwise the fork can prepare a text comparison, a chart, an illustrated
answer or a pair of screenshots. The original answer stays visible.

## Install both plugins

[before-after](../before-after/README.md) captures a terminal command or browser scenario at two
Git commits. Agents can use it independently to inspect results. **user-report** uses it for
user-facing comparisons. Codex installs each plugin separately.

Put `t3`, Node.js with built-in SQLite and WebSocket support (for example Node 24), Git and `uv`
on the provider's PATH. Install the [Chromium system libraries](https://playwright.dev/python/docs/browsers#install-system-dependencies).
Run these commands on the T3 host using the provider's Codex home. Skip the marketplace command
if the marketplace is already registered. Both plugins must be listed in that marketplace.
To try a local build in a fresh profile, run the block from the repository root and replace
the marketplace command with `codex plugin marketplace add "$PWD"`.

```sh
(
  set -eu
  export CODEX_HOME="$HOME/.t3/codex-coder"
  codex plugin marketplace add kvokka/kvokka-harness-plugins
  for plugin in before-after user-report; do
    codex plugin add "$plugin@kvokka-harness-plugins"
  done

  cache="$CODEX_HOME/plugins/cache/kvokka-harness-plugins"
  "$cache"/before-after/*/skills/before-after/scripts/before-after install
  profile="$CODEX_HOME/plugins/data/user-report-kvokka-harness-plugins"
  mkdir -p -m 700 "$profile"
  for file in fork.md display.md; do
    if [ ! -f "$profile/$file" ]; then
      cp "$cache"/user-report/*/"$file" "$profile/$file"
    fi
  done
)
```

[Trust the hooks](../../README.md#codex) and start a new thread after installing or updating.
The [T3 provider](../../README.md#using-with-t3-code) must use the same Codex home. Existing
sessions can retain a previous hook hash. Set `T3CODE_HOME` if the server uses a directory other
than `~/.t3`. Delivery requires Codex turn IDs and stays inactive in Claude Code and outside T3.

## Edit the prompts

Edit the copies in the profile directory above. Each hook reads its file again on the next
invocation. You can change the wording without reinstalling, trusting hooks again or starting
a new thread. Delete an override to use the bundled default. Set `USER_REPORT_DIR` to an absolute
directory in the provider environment to keep all three settings files elsewhere.

| File | What it controls |
|---|---|
| [fork.md](fork.md) | When to skip, how to present facts, what to compare and whether to include Pip, the waving sprout |
| [display.md](display.md) | How the main model presents the finished result. Keep `{{delivery}}` where the tool arguments or prepared Markdown belong. If omitted, the hook appends them. |
| `captures.json` | Optional authorized commands by working directory. The fork sees only scenario names. |

For example, add this rule to `fork.md` to avoid an extra message for short updates.

> Skip acknowledgements and routine status updates. For a visible change, prefer an approved
> before-after scenario. If none fits, show the old and new behavior in two lines.

The hook supplies the reply format separately. The fork can return `SKIP`, request `CAPTURE name`,
return `TEXT` followed by the finished Markdown, or preview and render HTML. Prompt edits do not
change tool permissions.

## Authorize a comparison

A scenario authorizes a **host command** each time the fork selects it in that directory. Use trusted
commits and synthetic data. The command runs in disposable Git worktrees outside the model sandbox
and can reach the network. Keep credentials, publishing commands and live services out of scenarios.
See [capture limits](../before-after/README.md#scope-and-limits).

Create `captures.json` in the profile directory. Use the exact absolute directory where the Codex
turn runs as the key. Replace the example path with the project or T3 worktree directory. Each
value is an argument array for the installed [before-after tool](../before-after/README.md#capture).
Use short scenario names with letters, digits, hyphens or underscores.

```json
{
  "/path/to/trusted-project": {
    "queue-terminal": ["terminal", "--before", "HEAD^", "--after", "HEAD", "--", "cat", "queue.txt"],
    "queue-browser": ["browser", "--path", "/index.html", "--selector", "#queue", "--", "python3", "-m", "http.server", "{port}", "--bind", "127.0.0.1"]
  }
}
```

Refs resolve at capture time. Pin both commit IDs for a fixed comparison. The tool defaults to
HEAD and its first parent and excludes uncommitted work. The plugin locates it in the same
marketplace cache. Set `USER_REPORT_BEFORE_AFTER` to its absolute executable path if needed.

Without a matching entry, the fork can reuse supplied images, describe a change or skip. For a
new capture the worker invokes the named scenario once, then gives the fork a second turn to
inspect the two PNGs with `view_image`. Both must be inspected before delivery. The main model
receives only the Markdown image references. A failed capture leaves the original reply intact.

## Delivery and cost

Every eligible answer uses one fork turn to decide. New captures use one more fork turn for review.
The fork uses the source model and options in supervised read-only mode. Cache hits depend on the
provider. The fork can use `html_preview` and `html_render` for a visual report. The default animation
respects reduced motion. PR summaries use existing evidence. The fork cannot post or update PRs.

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
