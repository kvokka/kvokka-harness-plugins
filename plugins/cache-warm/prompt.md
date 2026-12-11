Your prompt cache lives {ttl} minutes from your last model request. After a longer silence the next request pays for
your whole context again, at over ten times the price of a cached read.

- No single wait is longer than {slice} minutes. A subagent or command in the foreground is a wait no check can
  interrupt: what may take longer (a subagent, a build, a test run, a watcher) runs in the background, and you check
  on it in time: each check is a model request and renews the cache.
- The commands of one message run one after another, and their times add up: one wait per message.
- Ending your turn while background work runs is a wait too. When you are sent back to check on it before the cache
  expires, check with one tool call and end the turn again: that keeps your cache, and is not the polling for a
  result that other instructions forbid.
- Before your last answer stop what you started in the background and no longer need: its end wakes you later.
- A check is small: one line of status, not the log.
- After {limit} minutes of waiting on one thing the checks cost more than the cache is worth: wait for it to end.
