# Styles of the decision form

The form looks for two files of the user each time a client asks for it, so a change shows in the next form. No
session restarts.

| File | Effect |
|---|---|
| `~/.config/decision-form/style.css` | Replaces the built-in look. |
| `~/.config/decision-form/data` | `data-` attributes for the form's root, separated by spaces or lines: `theme=mono fui` gives `data-theme="mono" data-fui=""`. |

With neither file the form takes the colours, the font and the corner radius of the client's theme.

In every style the form is as wide as the conversation gives it and as tall as its content.
Row titles use 140% of the trigger's font size. Questions, context, options and the answer field use 140% of
the panel's font size.

When the server cannot read a file that exists, no form appears: the client gets Python's error in place of the
page.

## Back to the client's theme

```sh
rm -f ~/.config/decision-form/style.css ~/.config/decision-form/data
```

## EVA-UI

The form uses the class names of the [EVA-UI accordion](https://www.ff.bio/ui/evangelion/components/accordion),
so that library's stylesheets apply as they are. Save them as the form's stylesheet. This needs `curl` and `jq`:

```sh
mkdir -p ~/.config/decision-form
curl -fsSL https://www.ff.bio/r/eva-ui.json |
  jq -r '.files[] | select(.path | endswith(".css")) | .content' > ~/.config/decision-form/style.css
cat >> ~/.config/decision-form/style.css <<'CSS'
.eva-root { --eva-telop: ui-sans-serif, system-ui; --eva-mono: ui-monospace, monospace; --eva-mincho: serif;
  --eva-geist: ui-sans-serif, system-ui; --eva-geist-mono: ui-monospace, monospace; }
CSS
```

The lines appended last give EVA-UI's font variables system fonts: the form runs in a sandbox that loads no web
fonts.

Then choose the theme:

| Theme | Command |
|---|---|
| EVA-UI Original | `rm -f ~/.config/decision-form/data` |
| EVA-UI Modern | `echo 'theme=modern fui' > ~/.config/decision-form/data` |
| EVA-UI Mono | `echo 'theme=mono fui' > ~/.config/decision-form/data` |

`theme=red`, `theme=episode-bw` and `theme=sound-only` recolour Original.

## A stylesheet of your own

`style.css` styles this markup. The server keeps the layout of an answer (`df-option`), of the row under the
decisions (`df-foot`) and of hidden panels; everything else is the stylesheet's.

```html
<div class="eva-root">
  <form class="eu-shell" data-theme="mono" data-fui="">
    <div class="eu-accordion">
      <div class="eu-acc-item">
        <h3 class="eu-acc-header">
          <button class="eu-acc-trigger" aria-expanded="true">
            <span class="eu-acc-num">2</span> <span class="df-title">Sign in with passwords</span>
            <span class="eu-acc-jp">changed</span> <span class="eu-acc-chevron">›</span>
          </button>
        </h3>
        <div class="eu-acc-panel" role="group" aria-labelledby="question1" aria-describedby="context1">
          <h4 id="question1" class="df-question">How should people sign in?</h4>
          <p id="context1" class="df-context">Some customers use shared computers.</p>
          <label class="df-option"><input type="radio"> <b>Sign in with passwords</b> <span>The reasons.</span></label>
          <label class="df-option"><input type="radio"> <b>Your own answer</b></label>
          <textarea class="eu-textarea" aria-label="Your own answer"></textarea>
        </div>
      </div>
    </div>
    <div class="df-foot">
      <button class="eu-btn" data-variant="primary">Send</button> <span class="df-status">Sent.</span>
    </div>
  </form>
</div>
```

A closed row has `aria-expanded="false"` and a `hidden` panel. `eu-acc-jp` is empty until the user changes the
decision. It shows `changed` for another option and `Your own answer` for a custom answer.
Define `--eu-accent`, `--eu-ink`, `--eu-muted` and `--eu-border-soft` on `.eu-shell` for the controls, text and divider.

The client's theme arrives as the CSS variables of MCP Apps on `:root`, among them `--color-background-primary`,
`--color-text-primary`, `--color-border-primary`, `--color-ring-primary`, `--font-sans` and `--border-radius-md`.
The built-in look in [form.html](../form.html) is an example of a stylesheet that follows them.
