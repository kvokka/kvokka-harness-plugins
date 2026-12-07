#!/bin/sh
# cache-warm: the note joins the context of a session and of a subagent with the cache's lifetime in it; a lifetime
# that is no number of minutes, and a missing jq, fail with a reason. Claude's Agent tool: a subagent in the
# foreground is refused, one in the background gets the command that waits for it, and that command returns once a
# subagent has ended or after its time.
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
transcripts=$(mktemp -d)
post='{"hook_event_name":"PostToolUse","tool_name":"Agent","tool_input":{"prompt":"p"},
  "tool_response":{"status":"async_launched","outputFile":"'"$transcripts"'/a b.output"}}'
out=$(agent "$post" | jq -r .hookSpecificOutput.additionalContext)
case $out in *"/bin/wait-agents' 270 '$transcripts/a b.output'"*"timeout of 330000 ms"*) ;; *) echo "$out"; exit 1 ;; esac
case $out in *"make no other check"*"only the wait is left"*) ;; *) echo "$out"; exit 1 ;; esac
out=$(printf '%s' "$post" | CACHE_WARM_TTL=60 "$root/hooks/agent" | jq -r .hookSpecificOutput.additionalContext)
case $out in *"' 540 '"*"timeout of 600000 ms"*) ;; *) echo "not capped: $out"; exit 1 ;; esac
out=$(agent '{"hook_event_name":"PostToolUse","tool_name":"Agent","tool_response":{"status":"completed"}}')
[ -z "$out" ] || { echo "context for a subagent that ended: $out"; exit 1; }

msg() { printf '{"type":"%s","uuid":"%s","message":{"stop_reason":%s}}\n' "$1" "$2" "$3"; }
{ msg user u1 null; msg assistant a1 '"tool_use"'; msg user u2 null; echo '{"type":"attachment"}'; } \
  >"$transcripts/running"
{ msg assistant a1 '"tool_use"'; msg user u1 null; msg assistant a2 '"end_turn"'; echo '{"type":"attachment"}'; } \
  >"$transcripts/ended"
out=$("$root/bin/wait-agents" 1 "$transcripts/running" "$transcripts/missing")
[ "$out" = "still running: $transcripts/running $transcripts/missing" ] || { echo "$out"; exit 1; }
start=$(date +%s)
out=$("$root/bin/wait-agents" 30 "$transcripts/running" "$transcripts/ended")
[ "$out" = "ended: $transcripts/ended" ] && [ $(($(date +%s) - start)) -lt 5 ] || { echo "$out"; exit 1; }
# An end is reported once; the next end of the same subagent, once it has resumed, is reported again.
out=$("$root/bin/wait-agents" 1 "$transcripts/ended")
[ "$out" = "still running: $transcripts/ended" ] || { echo "reported twice: $out"; exit 1; }
{ msg user u2 null; msg assistant a3 '"end_turn"'; } >>"$transcripts/ended"
out=$("$root/bin/wait-agents" 1 "$transcripts/ended")
[ "$out" = "ended: $transcripts/ended" ] || { echo "a later end missed: $out"; exit 1; }
