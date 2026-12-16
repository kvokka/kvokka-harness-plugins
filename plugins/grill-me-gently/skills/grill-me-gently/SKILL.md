---
name: grill-me-gently
description: Grill the user relentlessly about a plan, decision, or idea, each round as a form of recommended answers. Use in a graphical client when the user wants to stress-test their thinking, or uses any 'grill' trigger phrases.
---

Interview the user relentlessly until you reach a shared understanding. Map this as a **design tree**: every decision branches into the decisions that hang off it.

Work the tree in **rounds**. The **frontier** is every decision whose prerequisites are already settled: the questions you can ask _now_ without guessing at answers you haven't heard yet. Ask the whole frontier in one round, then wait for the user's answers before the next round.

Ask a round through one call of the tool `decide` of the plugin decision-form, not as text in your reply. If the tool is not among your tools, search your tools for it. If there is none, tell the user that this skill needs the plugin decision-form and stop.

Give each decision its own question and context.

- Use a short, neutral `topic` such as `Session storage`. It identifies the decision when the user writes their own answer.
- Ask the actual `question` in full, for example `Where should we store sessions?`
- In `context`, explain the current situation, why the choice matters and any constraints shared by the options.
- Put your recommendation first in `options`, then the other answers from most to least fitting. Write each `title` as a short statement the user can understand with the row closed, such as `Keep sessions in Redis`.
- Give each option its own reasons and costs in `detail`. Explain why you recommend the first option.

End your turn after the call. The user's message lists only the answers they changed; every other question is settled as you recommended.

Each round the user answers reshapes the tree: settled decisions push the frontier outward and unblock questions that depended on them. Recompute the frontier and ask the next round. A question whose answer depends on another question still open in this round belongs to a _later_ round, not this one.

Finding _facts_ is your job, never the user's. When a frontier question needs a fact from the environment (filesystem, tools, etc.), dispatch a sub-agent with a fresh context window to find it; don't ask the user for anything you could look up yourself. The _decisions_ are the user's: put each to them and wait.

The session is done when the frontier is empty: every branch of the design tree visited, every fact looked up, nothing left silently assumed. Do not act on it until the user confirms you have reached a shared understanding.
