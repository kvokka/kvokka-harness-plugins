# How decision-form works

The harness starts the plugin's [MCP server](../server) on stdio. The agent calls `decide` to show the form.

## The tool

`decide` takes `decisions`, a list in the order to settle them. Each decision needs four fields.

| Field | Meaning |
|---|---|
| `topic` | A short, neutral name for the decision. It identifies a custom answer. |
| `question` | The question the user needs to answer. |
| `context` | The situation and constraints shared by the options. Line breaks stay. |
| `options` | One or more answers. Put the recommendation first, then the others from most to least fitting. |

The topic, question, context and option titles must be nonblank strings.

| Field of an option | Type | Meaning |
|---|---|---|
| `title` | string, required | A short answer that makes sense on its own. |
| `detail` | string | Reasons and costs specific to this option. Line breaks stay. |

```json
{
  "decisions": [
    {
      "topic": "Session storage",
      "question": "Where should we store sessions?",
      "context": "Sessions must survive app restarts. We already run Redis and Postgres.",
      "options": [
        { "title": "Keep sessions in Redis", "detail": "Redis expires old sessions automatically." },
        { "title": "Store sessions in Postgres", "detail": "We would need a cleanup job." }
      ]
    }
  ]
}
```

The tool returns at once. Its result tells the agent to end the turn, to read the user's next message as the
answer, and to ask in text if the user says no form appeared. A call whose `decisions` do not fit this shape
returns an error to the agent.

The tool's description says what the form is for: two or more questions that each have a recommended answer, in a
graphical client. The plugin adds no other instruction. An agent calls the tool when the user, the user's
instructions or a skill such as [grill-me-gently](../../grill-me-gently/README.md) ask for the form: see
[Use it](../README.md#use-it).

## The form

The tool names the page `ui://decision-form/form.html` in `_meta.ui.resourceUri`. A client that renders
[MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview) reads the page from the server and shows it
in a sandboxed frame with the tool's arguments.

Each row shows the recommended answer without a leading label like `55A.`. Open the row to read the question
and its context above the options. Choosing another option puts its full title in the heading and marks the
row `changed`.

Typing selects **Your own answer**. The heading shows the topic and **Your own answer**. Your text stays
inside the row. Clearing the field restores the last option you picked. If you pick an option while the
field still contains text, the text stays as a draft. Select **Your own answer** to use it again.

When you switch threads, T3 Code can reopen the same copy of the page. Each copy has a random ID.
The form uses the app-only tool `form_view` to cache its text, choices and expanded rows in the server's
memory under that ID. The plugin keeps drafts out of files and model messages. Restoring a draft requires
the same running server and a client that supports tool calls from the form.

Drafts expire 24 hours after the last change. Reopening a form does not extend that time. The server
removes expired entries the next time it creates, reads or updates a form. Ending the session clears
the entire cache.

**Send** posts one message to the conversation in the user's name through the client (`ui/message`). The message
lists each changed row by number with either the selected option's title or the topic and your full answer.

```text
My answers. Every decision I do not list stands as you recommended.
2: Sign in with passwords
3: Session lifetime — 7 days
```

With no change the message is `All 3 decisions stand as you recommended.` T3 Code asks you to confirm the
message. Cancelling leaves the draft editable. Once the client accepts the message, the form locks and
discards the cached answers. The server keeps the sent marker for 24 hours.

## When something fails

| What the user sees | Cause | What to do |
|---|---|---|
| A tool call and no form | The client does not render MCP Apps, or the feature is off. | Tell the agent no form appeared: it asks in text. Check the client's section of the [README](../README.md#install). |
| `Draft unavailable` | The form expired or the client could not reach its session. | Keep the form open until you send your answers. |
| `This client did not take the answer` beside **Send**, with the answer | The client refused the message. | Paste the answer into the conversation. |
| A tool call and no form after a style change | The server cannot read `style.css` or `data`. | Fix the file, or remove both: see [styles](styles.md). |
