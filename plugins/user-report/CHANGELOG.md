# Changelog

## [0.8.1](https://github.com/kvokka/kvokka-harness-plugins/compare/user-report-v0.8.0...user-report-v0.8.1) (2026-12-29)


### Internal

* Release each plugin through one release pull request ([#46](https://github.com/kvokka/kvokka-harness-plugins/issues/46)) ([b46e8c4](https://github.com/kvokka/kvokka-harness-plugins/commit/b46e8c4813d30c77f929e5833177c8ae7a720522))

## 0.8.0

- Run on Bun 1.5 instead of Node.js. Put `bun` on the provider's PATH before the update, then approve the hooks again in
  `/hooks`. The hook starts in the plugin's directory, so the `bunfig.toml` and `.env` of a project do not reach it.

## 0.7.1

- Explain how to check pending hook approvals in the provider's Codex home.

## 0.7.0

- Read `.user-report/fork.md` and `.user-report/display.md` from the current Git worktree
  before looking up each prompt in the provider profile.

## 0.6.0

- Ask the fork to calculate metrics in code and check coverage and group totals before delivery.
- Show the mascot in 3% of HTML reports by default. Set `USER_REPORT_MASCOT_PERCENT` to
  adjust the probability for a provider.

## 0.5.2

- Keep report titles aligned to the left and place the animated mascot at the right edge.

## 0.5.1

- Animate the tongue separately from the smile. The mascot peeks up once and ducks back
  out of view. Reduced motion keeps the still pose.

## 0.5.0

- Bundle a vector mascot for HTML reports. It plays once and stays beside the heading.
  Reduced motion shows the still pose.
- Document a clean install for both plugins with optional prompt customization.

## 0.4.0

- The fork chooses revisions and a terminal or browser scenario, runs before-after through the
  project's shell and inspects the selected PNGs. Remove the scenario registry and host command
  runner. The fork inherits the source thread's runtime mode.

## 0.3.0

- Edit the fork and display prompts in the provider profile. The fork can skip delivery, return
  finished Markdown or request an authorized before-after capture and inspect both PNGs.
- Add the [joint installation instructions](README.md#install-both-plugins).

## 0.2.0

- Show a prepared report automatically in the main chat with one additional display turn. Full-access
  threads get HTML. Other threads get a matching preview PNG when available. Use
  `USER_REPORT_DELIVERY=panel` for link-only delivery.

## 0.1.0

- Link a completed Codex answer to a report in its own T3 Code side chat. The fork previews and renders
  comparisons, illustrations and PR summaries. Pip waves once when motion is enabled.
