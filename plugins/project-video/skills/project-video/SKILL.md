---
name: project-video
description: Plan a video about a project with the user, build it with HyperFrames and keep it current by rendering only the scenes that changed. Use when the user asks for a launch, demo or explainer video of a repository, for a change to it, or because its numbers are out of date.
---

# Project video

## Start

For a rebuild alone, inspect the film's `facts` and `package.json`, then run `bun ci` and `bun run update` there.
Skip the guides. For a new film or an edit, do this **before changing files**:

1. Set `plugin` to the absolute directory two levels above the directory of this SKILL.md. Run
   `uv run --no-project --no-config --python '>=3.11' python -B "$plugin/prepare.py"`.
   On failure stop, report the error and the [setup](../../README.md#install) needed to retry. Never install or
   enable another plugin, switch profiles or restart the session.
2. Read the printed file first. Its parent holds `references/` (all short guide names below) and `assets/`.
   Resolve each relative path from its guide. Read only what the current step needs. For a skill such as
   `/hyperframes-registry`, `/media-use` or `/hyperframes-cli`, open the sibling directory's `SKILL.md` on demand.
   Keep the cache read-only. This file sets the order, stops, commands and facts wherever the guides differ.

The film's source lives in `video/` at the root of the project, unless the project's own instructions name another place.
Several films get `video/<name>/` each. Its `README.md` says what each file is for.

For an existing film, read its `README.md`, `DECISIONS.md`, `STORYBOARD.md`, `facts` and `package.json`. Run `bun ci`
with its own lock, change what was asked, then go on from step 6.
A new one: copy `starter/` from this directory there. Replace `COMMIT` in its `package.json` with the output of
`git ls-remote https://github.com/kvokka/kvokka-harness-plugins HEAD | cut -f1`, then run `bun ci`. The copy belongs to
the project; its two scenes only show the parts and are yours to replace.

Run every `npx hyperframes <command>` of their skills as `bun run --silent hyperframes <command>` in that directory. The user
names that command here: it is the project's own release with usage data turned off. So skip their launcher, usage notes
and `feedback`, and offer no desktop app, sign-in or paid voice.

The host has Bun and no Node.js: run every `node <script>` of their skills as `bun --bun <script>`.

## Steps

Commit at each stop and after the last step, sketches included. Add each choice of the user to `DECISIONS.md`: the date,
the scene, their words. `index.html` decides how long a scene is; the storyboard follows it.

1. **Brief.** Take what the user wants to see. Look up in the repository what it can answer; ask only for the rest.
2. **Story.** Read `story.md` and the file of this kind of film in `types/`. Write three storylines to `STORYLINES.md`,
   each built on facts of this repository.
   **Stop: the user picks one.** If they left it to you, take your own recommendation and say so.
3. **Sketches.** Read `spec.md`, `look.md`, `storyboard-format.md` and `format.md`. Write `SPEC.md` and `STORYBOARD.md`.
   Lay each scene out at its key moment, without motion, in its own file under `compositions/`, and mount it in
   `index.html` for its planned time. Fill in the values with `bun run facts`. Run `check --json` and fix its errors; what
   it says of stillness and silence counts from step 5. Shoot all scenes in one run:
   `snapshot --at <a second in each scene> --no-end -o boards/stills`. Look at every still yourself, then show the user
   `boards/stills/contact-sheet.jpg` as an image, with a line for each number: the scene's name, its words, its facts.
   This sheet is the board: leave out the page that `storyboard.md` describes.
   After a note, change that scene and its lines in the plan, then shoot all again: `git status` must list no other still.
   **Stop: build nothing further without the user's yes.**
4. **Draft with sound.** Read `sound.md`. Add the sound and render the still scenes:
   `render --quality draft -o renders/draft.mp4`.
   **Stop: the user judges the pace and says yes.**
5. **Scenes.** Read `motion.md` and animate. Subagents can take scenes that share nothing but `lib/`; only you edit
   `lib/` and `index.html`.
6. **Check.** Read `review.md`. Run `check --json` and `snapshot --review`. Give the sheets and `STORYBOARD.md`, not the
   code, to a subagent that has seen neither this conversation nor the scenes. Ask what each frame says, what jumps at
   each cut and which `facts` do not match the picture. Fix what it finds.
7. **Film.** Run `bun run update`. Open the sheet of numbered frames it prints and compare every value on it with the
   output of `./facts`. If the project publishes a documentation site, let
   [its build](../../README.md#publish-films-with-the-documentation-site) keep the film: add it to `video/registry.toml`
   and show it on a page. Otherwise take `film.lock.json` out of the film's `.gitignore` and commit it, ask once where
   `film.mp4` should live and replace the last paragraph of the film's `README.md` with the answer. If the project has a
   list of tasks, add the update to it.

## Names and facts

- A scene has one name for good, such as `limits`: its file, its id, its frame title (`## Frame 3 — limits`). Numbers
  move when the order changes, so take them from the user and answer with the name.
- Every frame has a line `- facts:` with the source of each thing on screen: the file or command, and for an invented
  example the word "example", which the frame shows too.
- A value that can go stale is printed by `./facts`. The scene declares the variable `fact_<name>` and shows it with
  `data-var-text` or `getVariables()`. Never type such a value into a scene or into `index.html`.
- Terminal text is copied from a real run. Leave out paths of this machine, session ids, keys and accounts.

## What keeps updates small

- One scene, one file. `index.html` only mounts scenes and sound. It animates nothing.
- Whatever the film loads is in `compositions/`, `lib/` or `assets/`, or is an npm package, and is named by its full path.
  Fonts are `@font-face` files, as in `lib/film.css`.
- An object that crosses a cut is drawn by one function in `lib/`, called by both scenes with the same place.
- A new length means a new `data-duration` in `index.html` and new exit times in the scene.

## Pace

Use these. `check` still warns of a title that stands still for more than 3 seconds; `data-hold` on it says that you mean it:

- a title: at most 2 lines of 36 characters, on screen for words ÷ 3 + 1 seconds and never under 4;
- text to be read: 40 px or more, monospaced 28 px, at 1080p;
- one main movement at a time, and 1 to 1.5 s of rest at the end of a scene.
