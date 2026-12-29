# Changelog

## 0.1.0

- A Claude worktree (`isolation: "worktree"`, `EnterWorktree`) goes to `~/.t3/worktrees/<repository>/<name>` on the
  commit of the session's checkout, with a copy-on-write clone of its cargo `target/`; its removal drops the
  worktree and its branch, unless the branch has commits on no other ref.
