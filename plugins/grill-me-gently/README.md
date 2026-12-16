# grill-me-gently

[grill-me](https://github.com/mattpocock/skills/tree/main/skills/productivity/grill-me) interviews you about a
plan until every decision is settled: round after round of questions, each with the answer the agent recommends.
This plugin keeps that interview and changes how a round reaches you. In place of a list of questions to answer
in text, each round is a form of [decision-form](../decision-form/README.md). Leave a row alone to agree. Open a
row to read the question and its context, compare the options or write your own answer.

![An agent shows three decisions; the user changes two and sends the answer](../decision-form/docs/img/demo.gif)

> [!NOTE]
> For graphical clients only. In a terminal use the original
> [grill-me](https://github.com/mattpocock/skills/tree/main/skills/productivity/grill-me).

## Install

The skill needs [decision-form](../decision-form/README.md) 0.2.0 or later and `python3`.

<details>
<summary><b>Claude Code</b></summary>

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install grill-me-gently@kvokka-harness-plugins
```

Claude Code installs decision-form with it. Start a new session in a graphical client that renders MCP Apps for
Claude Code, such as T3 Code.

</details>

<details>
<summary><b>Codex</b></summary>

Codex installs no plugin for another: add both.

```sh
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add decision-form@kvokka-harness-plugins
codex plugin add grill-me-gently@kvokka-harness-plugins
codex features enable enable_mcp_apps
```

The last command turns on the feature that renders MCP Apps. Codex marks it as under development. Start a new
session in a graphical client of Codex.

</details>

<details>
<summary><b>T3 Code</b></summary>

T3 Code shows the form in the threads of Claude Code and of Codex. Follow the section of the harness your threads
run, then start a new thread.

</details>

<details>
<summary><b>Any other client that renders MCP Apps</b></summary>

1. Add the server of decision-form to the client: see
   [its section for other clients](../decision-form/README.md#install).
2. Give the client the skill. From the clone of that section, copy the directories
   `plugins/grill-me-gently/skills/grill-me-gently` and `plugins/grill-me-gently/skills/gmg` to where the client
   keeps skills. In a client without skills, paste the text of
   [SKILL.md](skills/grill-me-gently/SKILL.md) below its front matter as your first message.

</details>

## Use it

Ask to be grilled about what you want to settle, or call the skill by its short name `gmg`:

```text
gmg: we need sign-in for the app
```

The agent asks a round of questions as one form and waits. **Send** posts your changes as one message; every row
you left alone stands as recommended. The agent then asks the next round, until no decision is open.

If you see a tool call and no form, tell the agent: it asks in text.
[How decision-form works](../decision-form/docs/reference.md#when-something-fails) lists the causes.

## Styles

The form is decision-form's, in the style you set there: the client's theme, or one of the EVA-UI themes.

| Client's theme, the default | EVA-UI Original |
|---|---|
| ![The form in the client's theme](../decision-form/docs/img/client.png) | ![The form in EVA-UI Original](../decision-form/docs/img/eva-original.png) |

| EVA-UI Modern | EVA-UI Mono |
|---|---|
| ![The form in EVA-UI Modern](../decision-form/docs/img/eva-modern.png) | ![The form in EVA-UI Mono](../decision-form/docs/img/eva-mono.png) |

To change the style, tell the agent which one you want:

```text
Switch the decision form to EVA-UI Mono.
```

[Styles of decision-form](../decision-form/docs/styles.md) has the details.

## Credits

Thank you to the authors this plugin builds on.

- Matt Pocock for [grill-me](https://github.com/mattpocock/skills/tree/main/skills/productivity/grill-me), the
  original skill. The interview here is his, under [his MIT license](skills/grill-me-gently/LICENSE); only the way
  a round is asked differs.
- Soham Waychal for [EVA-UI](https://www.ff.bio/ui/evangelion), whose accordion and themes the form of
  decision-form uses.
