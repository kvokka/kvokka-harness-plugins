# decision-form

An agent that needs several decisions from you usually writes a long list of questions, and you type an answer
to each. This plugin gives the agent a tool that shows one form instead. Each row is the answer the agent
recommends. Leave a row alone to agree. Open a row to read the question and its context, compare the options
or write your own answer. **Send** posts your changes to the conversation as one message.

![An agent shows three decisions; the user changes two and sends the answer](docs/img/demo.gif)

> [!NOTE]
> For graphical clients only. The form needs a client that renders
> [MCP Apps](https://modelcontextprotocol.io/extensions/apps/overview). A terminal shows no form: there the agent
> asks in text.

## Install

Each harness needs `python3` on its `PATH`.

<details>
<summary><b>Claude Code</b></summary>

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install decision-form@kvokka-harness-plugins
```

Start a new session. The form shows in a graphical client that renders MCP Apps for Claude Code, such as T3
Code.

</details>

<details>
<summary><b>Codex</b></summary>

```sh
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add decision-form@kvokka-harness-plugins
codex features enable enable_mcp_apps
```

The last command turns on the feature that renders MCP Apps. Codex marks it as under development. Start a new
session in a graphical client of Codex.

</details>

<details>
<summary><b>T3 Code</b></summary>

T3 Code shows the form in the threads of Claude Code and of Codex. Follow the section of the harness your threads
run, then start a new thread. To give the plugin to one provider instance only, see
[Using with T3 Code](../../README.md#using-with-t3-code).

You can switch threads and return to a draft for 24 hours after your last change, as long as the plugin
session is running. T3 Code asks for confirmation when you press **Send**. If you cancel, you can keep editing.

</details>

<details>
<summary><b>Any other client that renders MCP Apps</b></summary>

Clone the repository:

```sh
git clone https://github.com/kvokka/kvokka-harness-plugins ~/src/kvokka-harness-plugins
```

Add the server to the client's MCP servers, with the absolute path of the clone. Claude Desktop keeps them in
`claude_desktop_config.json` (**Settings**, **Developer**, **Edit Config**).

```json
{
  "mcpServers": {
    "decision-form": {
      "command": "python3",
      "args": ["/home/<you>/src/kvokka-harness-plugins/plugins/decision-form/server"]
    }
  }
}
```

Restart the client.

</details>

## Use it

The plugin adds the tool and no rule about when to use it: an agent calls `decide` when you or a skill ask for
the form.

- **Once.** Ask for it: `Put your questions to me through the decision form.`
- **In an interview about a plan.** Install [grill-me-gently](../grill-me-gently/README.md): its skill asks every
  round through the form.
- **Always.** Add a rule to the instructions the harness reads in every session: `~/.claude/CLAUDE.md` for Claude
  Code, `~/.codex/AGENTS.md` for Codex. Set the number to your taste.

  ```markdown
  When you are about to ask me 4 or more questions in one message, call the tool `decide` of decision-form
  instead of writing them. Give each decision a short topic, the question and its context. Write the answers
  as short statements with your recommendation first. In a terminal ask in text.
  ```

If you see a tool call and no form, tell the agent: it asks in text.
[How it works](docs/reference.md#when-something-fails) lists the causes.

## Styles

The form follows the client's theme. It also takes the three themes of
[EVA-UI](https://www.ff.bio/ui/evangelion/components/accordion), or a stylesheet of your own.

| Client's theme, the default | EVA-UI Original |
|---|---|
| ![The form in the client's theme](docs/img/client.png) | ![The form in EVA-UI Original](docs/img/eva-original.png) |

| EVA-UI Modern | EVA-UI Mono |
|---|---|
| ![The form in EVA-UI Modern](docs/img/eva-modern.png) | ![The form in EVA-UI Mono](docs/img/eva-mono.png) |

To change the style, tell the agent which one you want:

```text
Switch the decision form to EVA-UI Mono.
```

The next form shows it. In a client without the plugin's skill, run the commands of [Styles](docs/styles.md)
yourself.

## Credits

Thank you to Soham Waychal for [EVA-UI](https://www.ff.bio/ui/evangelion): the form uses the markup of its
accordion, and its Original, Modern and Mono themes style the form as they are.

## More

- [Styles](docs/styles.md): the files that hold the style, the EVA-UI themes, a stylesheet of your own.
- [How it works](docs/reference.md): what the agent sends, what the form posts, what to do when no form appears.
