---
name: project-video
description: Plan a film about a project with the user, build it with HyperFrames and keep it current by rendering only the scenes that changed. Use when the user asks for a launch, demo or explainer film of a repository, for a change to such a film, or because its numbers are out of date.
---

# Project video

HyperFrames' skills own the craft: read `hyperframes` first and what it points to. If it is not installed, stop and show
the user the [install commands](../../README.md#install). This file owns the order, the stops and the facts. Where the
two differ, follow this file.

## Start

An existing film: read its `DECISIONS.md` and `STORYBOARD.md`, change what was asked, then go on from step 6.
A new one: copy `starter/` from this directory to `video/` in the project. Replace `COMMIT` in its `package.json` with
the output of `git ls-remote https://github.com/kvokka/kvokka-harness-plugins HEAD | cut -f1`, then run `npm ci`.
The copy belongs to the project; its two scenes only show the parts and are yours to replace.

Run every `npx hyperframes <command>` of their skills as `npm run -s hyperframes -- <command>` in `video/`. The user
names that command here: it is the project's own release with usage data turned off. So skip their launcher, usage notes
and `feedback`, and offer no desktop app, sign-in or paid voice. In a film somebody else sent, read `facts` and
`package.json` before you run anything.

## Steps

Commit after each step. Add each choice of the user to `DECISIONS.md`: the date, the scene, their words.

1. **Brief.** Take what the user wants to see. Look up in the repository what it can answer; ask only for the rest.
2. **Story.** Write three storylines (`story.md`), each built on facts of this repository.
   **Stop: the user picks one.** If they left it to you, take your own recommendation and say so.
3. **Sketches.** Write `SPEC.md` and `STORYBOARD.md`. Lay each scene out at its key moment, without motion, in its own
   file under `compositions/`, and mount it in `index.html` for its planned time. Shoot all of them in one run:
   `snapshot --at <a second in each scene> --no-end -o boards/stills`. Look at every still yourself, then show the user
   `boards/stills/contact-sheet.jpg` as an image, with a line for each number: the scene's name, its words, its facts.
   This sheet is the board: skip the page and the `index.html` copies of `storyboard.md`.
   After a note, change that scene alone and shoot all again; the other stills must stay the same.
   **Stop: build nothing further without the user's yes.**
4. **Draft with sound.** Add the sound and render the still scenes: `render --quality draft -o renders/draft.mp4`.
   **Stop: the user judges the pace and says yes.**
5. **Scenes.** Animate. Subagents can take scenes that share nothing but `lib/`; only you edit `lib/` and `index.html`.
6. **Check.** Run `check --json` and `snapshot --review`. Give the sheets and `STORYBOARD.md`, not the code, to a
   subagent that has seen neither this conversation nor the scenes. Ask what each frame says, what jumps at each cut and
   which `facts` do not match the picture. Fix what it finds.
7. **Film.** Run `npm run update`. Open the sheet of numbered frames it prints and compare every value on it with the
   output of `./facts`. Commit `film.lock.json` with the sources. Ask where `film.mp4` should live, once.

## Names and facts

- A scene has one name for good, such as `limits`: its file, its id, its frame title (`## Frame 3 — limits`). Numbers
  move when the order changes, so take them from the user and answer with the name.
- Every frame has a line `- facts:` with the source of each thing on screen: the file or command, and for an invented
  example the word "example", which the frame shows too.
- A value that can go stale is printed by `./facts`. The scene declares the variable `fact_<name>` and shows it with
  `data-var-text` or `getVariables()`. Never write such a value into a scene.
- Terminal text is copied from a real run. Leave out paths of this machine, session ids, keys and accounts.

## What keeps updates small

- One scene, one file. `index.html` only mounts scenes and sound. It animates nothing.
- Whatever the film loads is in `compositions/`, `lib/` or `assets/`, or is an npm package, and is named by its full path.
  Fonts are `@font-face` files, as in `lib/film.css`.
- An object that crosses a cut is drawn by one function in `lib/`, called by both scenes with the same place.
- A new length means a new `data-duration` in `index.html` and new exit times in the scene.

## Pace

These hold HyperFrames' own minimums too, so use only these:

- a title: at most 2 lines of 36 characters, on screen for words ÷ 3 + 1 seconds and never under 4;
- text to be read: 40 px or more, monospaced 28 px, at 1080p;
- one main movement at a time, and 1 to 1.5 s of rest at the end of a scene.
