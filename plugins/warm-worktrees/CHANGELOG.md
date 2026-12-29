# Changelog

## [0.1.1](https://github.com/kvokka/kvokka-harness-plugins/compare/warm-worktrees-v0.1.0...warm-worktrees-v0.1.1) (2026-12-29)


### Internal

* Release each plugin through one release pull request ([#46](https://github.com/kvokka/kvokka-harness-plugins/issues/46)) ([b46e8c4](https://github.com/kvokka/kvokka-harness-plugins/commit/b46e8c4813d30c77f929e5833177c8ae7a720522))

## 0.1.0

- A Claude worktree (`isolation: "worktree"`, `EnterWorktree`) goes to `~/.t3/worktrees/<repository>/<name>` on the
  commit of the session's checkout, with a copy-on-write clone of its cargo `target/`; its removal drops the
  worktree and its branch, unless the branch has commits on no other ref.
