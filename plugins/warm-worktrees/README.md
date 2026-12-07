# warm-worktrees

A Claude session that gives a subagent a worktree of its own (`isolation: "worktree"` of the `Agent` tool, or
`EnterWorktree`) gets it where T3 keeps its worktrees and with the build of the session's checkout, instead of a cold
checkout in `.claude/worktrees/` of the repository's main checkout:

- The worktree is `~/.t3/worktrees/<repository>/<name>` on a new branch `worktree-<name>`, on the commit the
  session's checkout is on. `<repository>` is the directory name of the main checkout, as T3 names its own.
- The session checkout's `target/` comes along as a copy-on-write clone (`cp --reflink=always`): it takes no room
  until the builds part ways, and cargo rebuilds only the workspace's own crates. On a filesystem without
  copy-on-write (ext4, overlayfs) the worktree starts without `target/`, and the hook says so on stderr.
- When Claude removes the worktree (a subagent's worktree it left unchanged), the hook removes it and its branch;
  a branch with commits on no other ref stays, named on stderr.

A worktree whose branch has commits stays, as with Claude's own worktrees: remove it once its work is merged
(`git worktree remove`, `git branch -d`).

Codex has no worktree hooks; this plugin does nothing there.

## Install

Install it as the [root README](../../README.md#install) says, and enable it only for the repositories it fits (T3's
worktrees, a cargo build in `target/`), in the repository's committed `.claude/settings.json`, which T3's worktrees
of it carry too:

```json
{
  "enabledPlugins": { "warm-worktrees@kvokka-harness-plugins": true }
}
```

## What the host needs

- `jq` for the hook: `mise use -g jq`.
- `git`, GNU `cp`, and for the clone of `target/` one copy-on-write filesystem (btrfs, XFS with reflink) under both
  the checkout and `~/.t3/worktrees`.
