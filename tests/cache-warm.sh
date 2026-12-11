#!/bin/sh
# cache-warm: the note joins the context of a session and of a subagent with the cache's lifetime in it; a lifetime
# that is no number of minutes, and a missing jq, fail with a reason. Claude only: a subagent and a command whose
# timeout outlasts the cache are refused in the foreground, and the end of a turn is held while background work runs.
set -eu
root=$(cd "$(dirname "$0")/.." && pwd)/plugins/cache-warm
note() { printf '{"hook_event_name":"%s","session_id":"s"}' "$1" | "$root/hooks/context"; }
for event in SessionStart SubagentStart; do
  out=$(note "$event")
  [ "$(printf '%s' "$out" | jq -r .hookSpecificOutput.hookEventName)" = "$event" ] || { echo "$out"; exit 1; }
  case $out in *"lives 5 minutes"*"longer than 4.5 minutes"*"After 50 minutes"*) ;; *) echo "$out"; exit 1 ;; esac
done
out=$(CACHE_WARM_TTL=30 note SessionStart)
case $out in *"lives 30 minutes"*"longer than 29.5 minutes"*"After 300 minutes"*) ;; *) echo "$out"; exit 1 ;; esac
case $out in *'{'[a-z]*'}'*) echo "a placeholder is left: $out"; exit 1 ;; esac
for bad in 5m 1 0; do
  if out=$(CACHE_WARM_TTL=$bad note SessionStart 2>&1); then echo "accepted $bad"; exit 1; fi
done
if out=$(echo '{}' | PATH="$(mktemp -d)" /bin/sh "$root/hooks/context" 2>&1); then echo "ran without jq"; exit 1; fi
case $out in *"mise use -g jq"*) ;; *) echo "no reason: $out"; exit 1 ;; esac

agent() { printf '%s' "$1" | "$root/hooks/agent"; }
pre() { agent "{\"hook_event_name\":\"PreToolUse\",\"tool_name\":\"Agent\",\"tool_input\":{\"prompt\":\"p\"$1}}"; }
out=$(pre ',"run_in_background":false')
[ "$(printf '%s' "$out" | jq -r .hookSpecificOutput.permissionDecision)" = deny ] || { echo "not denied: $out"; exit 1; }
case $out in *"in the background"*) ;; *) echo "no reason: $out"; exit 1 ;; esac
for bg in '' ',"run_in_background":true'; do
  out=$(pre "$bg")
  [ -z "$out" ] || { echo "denied a background subagent: $out"; exit 1; }
done
# A subagent's own call (agent_id) runs in the foreground without the parameter in a session with no terminal.
sub() { agent "{\"hook_event_name\":\"PreToolUse\",\"agent_id\":\"a1\",\"tool_name\":\"Agent\",
  \"tool_input\":{\"prompt\":\"p\"$1}}"; }
for fg in '' ',"run_in_background":false'; do
  out=$(sub "$fg")
  [ "$(printf '%s' "$out" | jq -r .hookSpecificOutput.permissionDecision)" = deny ] || { echo "not denied: $out"; exit 1; }
done
out=$(sub ',"run_in_background":true')
[ -z "$out" ] || { echo "denied a subagent's background call: $out"; exit 1; }

bash_hook() { printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_input":{"command":"c"%s}}' "$1" |
  "$root/hooks/bash"; }
out=$(bash_hook ',"timeout":600000')
[ "$(printf '%s' "$out" | jq -r .hookSpecificOutput.permissionDecision)" = deny ] || { echo "not denied: $out"; exit 1; }
case $out in *"at most 270000 ms"*) ;; *) echo "no limit: $out"; exit 1 ;; esac
for ok in '' ',"timeout":270000' ',"timeout":600000,"run_in_background":true'; do
  out=$(bash_hook "$ok")
  [ -z "$out" ] || { echo "denied $ok: $out"; exit 1; }
done
out=$(CACHE_WARM_TTL=60 bash_hook ',"timeout":600000')
[ -z "$out" ] || { echo "denied under an hour's cache: $out"; exit 1; }

# Calls of one message: the second one's turn comes `$1` seconds after the message; `$2` is its input, `$3` the agent.
stacked() {
  dir=$(mktemp -d)
  mkdir -p "$dir/s/subagents"
  file=$dir/s${3:+/subagents/agent-$3}.jsonl
  printf '{"type":"assistant","timestamp":"%s","message":{"content":[{"type":"tool_use","id":"toolu_2"}]}}\n' \
    "$(date -u -d "-$1 seconds" +%Y-%m-%dT%H:%M:%S.000Z)" >"$file"
  printf '{"hook_event_name":"PreToolUse","tool_name":"Bash","tool_use_id":"toolu_2","transcript_path":"%s/s.jsonl"%s,
    "tool_input":{"command":"c"%s}}' "$dir" "${3:+,\"agent_id\":\"$3\"}" "$2" | "$root/hooks/bash"
}
for agent in '' a1; do
  for late in '232 ,"timeout":260000' '200 '; do
    out=$(stacked "${late%% *}" "${late#* }" "$agent")
    [ "$(printf '%s' "$out" | jq -r .hookSpecificOutput.permissionDecision)" = deny ] ||
      { echo "a wait after a wait ran ($late, $agent): $out"; exit 1; }
    case $out in *"message of its own"*) ;; *) echo "no reason: $out"; exit 1 ;; esac
  done
  for ok in '10 ,"timeout":270000' '100 ' '232 ,"timeout":10000' '232 ,"run_in_background":true'; do
    out=$(stacked "${ok%% *}" "${ok#* }" "$agent")
    [ -z "$out" ] || { echo "denied $ok ($agent): $out"; exit 1; }
  done
done

# The Stop hook, with a transcript whose last model request was at `$1` and the tasks `$2`.
TMPDIR=$(mktemp -d)
export TMPDIR
transcript=$TMPDIR/t.jsonl
stop() {
  printf '{"type":"assistant","timestamp":"%s"}\n' "$1" >"$transcript"
  printf '{"hook_event_name":"Stop","session_id":"s","transcript_path":"%s","stop_hook_active":false,
    "background_tasks":[%s]}' "$transcript" "$2" | "$root/hooks/stop"
}
agent_task='{"id":"a1","type":"subagent","status":"running","description":"d"}'
long_ago=$(date -u -d '-1 hour' +%Y-%m-%dT%H:%M:%S.000Z)
for tasks in '' '{"id":"m1","type":"monitor","status":"running","description":"d"}' \
  '{"id":"b1","type":"shell","status":"running","description":"a server"}'; do
  out=$(stop "$long_ago" "$tasks")
  [ -z "$out" ] || { echo "held with no work: $out"; exit 1; }
done
out=$(stop "$long_ago" "$agent_task")
[ "$(printf '%s' "$out" | jq -r .decision)" = block ] || { echo "not held: $out"; exit 1; }
case $out in *"one tool call"*) ;; *) echo "no reason: $out"; exit 1 ;; esac
# A command or a monitor the agent started and left running: it is sent back once for each, a subagent told to repeat
# its answer; one another agent of the session started is none of its own.
left() { # event, the agent's transcript, tasks
  printf '{"hook_event_name":"%s","session_id":"l","transcript_path":"%s","agent_transcript_path":%s,
    "background_tasks":[%s]}' "$1" "$TMPDIR/main.jsonl" "$2" "$3" | "$root/hooks/stop"
}
echo '{"type":"user","message":{"content":"was moved to the background (ID: b1). Output"}}' >"$TMPDIR/sub.jsonl"
echo '{"type":"user","message":{"content":"running in background with ID: b2. Output"}}
{"type":"user","message":{"content":"Monitor started (task m2, expires in 5m)"}}' >"$TMPDIR/main.jsonl"
tasks='{"id":"b1","type":"shell","status":"running","description":"cargo check"},
  {"id":"b2","type":"shell","status":"running","command":"serve \"x\""},
  {"id":"m2","type":"monitor","status":"running","description":"the log"}'
out=$(left SubagentStop "\"$TMPDIR/sub.jsonl\"" "$tasks")
[ "$(printf '%s' "$out" | jq -r .decision)" = block ] || { echo "a subagent left a command: $out"; exit 1; }
case $out in *b2*) echo "asked about another agent's: $out"; exit 1 ;; *"b1 (cargo check)"*"Repeat your whole"*) ;;
  *) echo "no reason: $out"; exit 1 ;; esac
out=$(left Stop null "$tasks")
case $out in *b1* | *"Repeat your whole"*) echo "asked as a subagent: $out"; exit 1 ;; *'"block"'*b2*m2*) ;;
  *) echo "a session left a command: $out"; exit 1 ;; esac
for again in "SubagentStop \"$TMPDIR/sub.jsonl\"" 'Stop null'; do
  out=$(left "${again%% *}" "${again#* }" "$tasks")
  [ -z "$out" ] || { echo "asked twice: $out"; exit 1; }
done
out=$(left SubagentStop "\"$TMPDIR/sub.jsonl\"" "$agent_task")
[ -z "$out" ] || { echo "held a subagent: $out"; exit 1; }

# Ten lifetimes after the first hold the turn ends.
echo $(($(date +%s) - 3001)) >"$TMPDIR/cache-warm-s"
out=$(stop "$long_ago" "$agent_task")
[ -z "$out" ] || { echo "held past ten lifetimes: $out"; exit 1; }
# A task that ends during the hold ends it.
start=$(date +%s)
(sleep 1; printf '{"type":"queue-operation","operation":"enqueue","content":"<task-id>a1</task-id>"}\n' >>"$transcript") &
out=$(stop "$(date -u +%Y-%m-%dT%H:%M:%S.000Z)" "$agent_task")
[ -z "$out" ] || { echo "held past the task's end: $out"; exit 1; }
[ $(($(date +%s) - start)) -lt 15 ] || { echo "the task's end was seen late"; exit 1; }
