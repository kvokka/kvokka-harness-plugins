#!/bin/sh
# gate-guard: in a repository whose t3.json has a script `ci`, the gate, a test task without a filter, tests outside
# the tasks and a linter are refused with a reason, on Claude's input and on Codex's; anything else passes silently.
set -eu
hook=$(cd "$(dirname "$0")/.." && pwd)/plugins/gate-guard/hooks/guard
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/repo" "$tmp/repo/sub" "$tmp/plain"
git -C "$tmp/repo" init -q
git -C "$tmp/plain" init -q
printf '%s\n' '{"scripts":[{"name":"stack-up","command":"./up.sh"},{"name":"ci","command":"./scripts/ci.sh"}]}' >"$tmp/repo/t3.json"
printf '%s\n' '[tasks."test:unit"]' 'run = "./scripts/ci.sh test unit"' >"$tmp/repo/mise.toml"
run() { jq -nc --arg cwd "$1" --arg cmd "$2" '{cwd:$cwd,tool_name:"Bash",tool_input:{command:$cmd}}' | "$hook"; }
deny() {
  if out=$(run "$tmp/repo/sub" "$1" 2>&1); then echo "allowed: $1"; exit 1; fi
  case $out in "gate-guard: "?*) ;; *) echo "no reason for $1: $out"; exit 1 ;; esac
}
allow() {
  out=$(run "${2:-$tmp/repo}" "$1" 2>&1) || { echo "refused: $1: $out"; exit 1; }
  [ -z "$out" ] || { echo "not quiet on $1: $out"; exit 1; }
}
for cmd in './scripts/ci.sh' 'scripts/ci.sh > /tmp/x.log 2>&1' './scripts/ci.sh; echo $?' 'bash ./scripts/ci.sh' \
  'mise run ci' 'mise ci' 'mise run test:unit' 'mise test:unit 2>&1 | tail' 'mise r test:acceptance' \
  'timeout 280 mise run test:unit' 'timeout -s KILL 60 cargo clippy' 'CI_BUDGET_SECONDS=9 mise run ci' \
  'env -i X=1 cargo test' 'cargo test' 'cargo nextest run' 'cargo nextest run --no-run' 'cargo clippy --fix' \
  'mise lint' 'mise run lint' 'echo ok && cargo clippy' '( cargo clippy )' \
  'for x in a b; do cargo clippy; done' 'cd sub; mise run ci'; do deny "$cmd"; done
for cmd in './scripts/ci.sh test unit foo' 'mise run test:acceptance -- gcp_' \
  'timeout 280 mise run test:unit -- roots::reply 2>&1 | tail' 'cargo test --no-run' 'cargo build' \
  "grep 'cargo clippy' file" 'echo cargo clippy' 'git commit -m "mise run ci"' "rg -n 'mise run test:unit' ."; do
  allow "$cmd"
done
for cmd in './scripts/ci.sh 2>&1 | tail' './scripts/ci.sh >/tmp/x' './scripts/ci.sh &>x' \
  './scripts/ci.sh >>x' './scripts/ci.sh 2>/dev/null' 'mise exec -- cargo clippy' \
  'mise x -- cargo test' 'mise exec rust -- cargo clippy' 'RUSTFLAGS="-D warnings" cargo clippy' \
  'mise run -q ci' 'cargo -q clippy' 'cargo +nightly clippy' 'cargo t' '{ cargo clippy; }' \
  'nice -n 10 cargo clippy' '/usr/bin/time -f %e ./scripts/ci.sh' 'mise run ci:unit'; do deny "$cmd"; done
deny "$tmp/repo/scripts/ci.sh"
deny 'cargo clippy \
  --workspace'
allow 'git commit -m "fix: x

cargo clippy found it"'
allow '# mise run ci'
allow 'echo x # cargo clippy'
allow 'cat > f <<'"'"'EOF'"'"'
cargo clippy
EOF'
allow 'cat <<-EOF
	cargo clippy
	EOF'
allow 'cat <<EOF
cargo clippy
EOF'
deny 'cat <<EOF
hello
EOF
cargo clippy'
deny 'mise run test:unit -- >log'
allow 'mise run test:e2e'
allow 'mise run test:load'
allow 'cargo clippy' "$tmp/plain"
allow 'cargo clippy' "$tmp"
rm "$tmp/repo/mise.toml"
allow 'cargo test'
if jq -nc --arg cwd "$tmp/repo" '{turn_id:"t",cwd:$cwd,tool_input:{command:["mise","run","ci"]}}' | "$hook" 2>/dev/null; then
  echo 'allowed a Codex array'; exit 1
fi
if jq -nc --arg cwd "$tmp/repo" '{turn_id:"t",cwd:$cwd,tool_input:{command:"cargo clippy"}}' | "$hook" 2>/dev/null; then
  echo 'allowed a Codex string'; exit 1
fi
