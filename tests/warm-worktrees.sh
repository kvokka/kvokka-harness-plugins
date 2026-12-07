#!/bin/sh
# warm-worktrees: a new worktree lands under ~/.t3/worktrees/<repository>/<name> on the commit of the session's
# checkout, with its cargo target cloned or, where the filesystem cannot clone, left out with a reason; removal drops
# the worktree and its branch, but keeps a branch with commits of its own; a missing jq fails with a reason.
set -eu
hook=$(cd "$(dirname "$0")/.." && pwd)/plugins/warm-worktrees/hooks/worktree
HOME=$(mktemp -d)
export HOME
repo=$HOME/src/shop
git init -q "$repo"
echo /target >"$repo/.gitignore"
git -C "$repo" add .gitignore
git -C "$repo" -c user.name=t -c user.email=t@t commit -q -m one
mkdir "$repo/target" && echo built >"$repo/target/out"
create() { printf '{"hook_event_name":"WorktreeCreate","name":"%s","cwd":"%s","session_id":"s"}' "$1" "$repo" | "$hook"; }
remove() { printf '{"hook_event_name":"WorktreeRemove","worktree_path":"%s","session_id":"s"}' "$1" | "$hook"; }

dir=$(create agent-a 2>"$HOME/err")
[ "$dir" = "$HOME/.t3/worktrees/shop/agent-a" ] || { echo "path: $dir"; exit 1; }
[ "$(git -C "$dir" rev-parse HEAD)" = "$(git -C "$repo" rev-parse HEAD)" ] || { echo "not on the checkout's commit"; exit 1; }
[ "$(git -C "$dir" symbolic-ref --short HEAD)" = worktree-agent-a ] || { echo "branch"; exit 1; }
if [ -f "$dir/target/out" ]; then :; else
  [ ! -e "$dir/target" ] || { echo "a partial target is left"; exit 1; }
  grep -q "starts without a build" "$HOME/err" || { echo "no reason for the missing target"; exit 1; }
fi
remove "$dir"
[ ! -e "$dir" ] || { echo "the worktree is left"; exit 1; }
! git -C "$repo" rev-parse -q --verify worktree-agent-a >/dev/null || { echo "the branch is left"; exit 1; }

dir=$(create agent-b 2>/dev/null)
git -C "$dir" -c user.name=t -c user.email=t@t commit -q --allow-empty -m two
out=$(remove "$dir" 2>&1)
git -C "$repo" rev-parse -q --verify worktree-agent-b >/dev/null || { echo "a branch with its own commit is gone"; exit 1; }
case $out in *"kept the branch worktree-agent-b"*) ;; *) echo "no reason: $out"; exit 1 ;; esac

if out=$(echo '{}' | PATH="$(mktemp -d)" /bin/sh "$hook" 2>&1); then echo "ran without jq"; exit 1; fi
case $out in *"mise use -g jq"*) ;; *) echo "no reason: $out"; exit 1 ;; esac
