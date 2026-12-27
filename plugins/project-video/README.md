# project-video

Ask Claude Code or Codex for a film about your project. The [skill](skills/project-video/SKILL.md) plans it with you:
three storylines, a sheet of numbered sketches, a draft with sound. Nothing is built before you say yes to the sketches.
The film is HTML in your repository, rendered by [HyperFrames](https://github.com/heygen-com/hyperframes). One command
brings it up to date later, and renders only the scenes that changed.

## Install

The host needs Node.js 22.19 or later with npm, [uv](https://docs.astral.sh/uv/), FFmpeg with FFprobe, and Git. It is
tested on Linux. HyperFrames downloads its own Chrome, except on Linux arm64: there, point `HYPERFRAMES_BROWSER_PATH` at a
`chrome-headless-shell` or Chromium.

Few projects need a film, and HyperFrames' skills add their descriptions to every session that has them. So install both
for the one project.

Claude Code installs HyperFrames' skills along with the plugin. In the project:

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install --scope project project-video@kvokka-harness-plugins
```

Codex does not install dependencies, so add their marketplace too. Give the film's sessions a `CODEX_HOME` of their own to
keep the skills out of the others:

```sh
export CODEX_HOME=~/.codex-video
mkdir -p "$CODEX_HOME"
codex login
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add project-video@kvokka-harness-plugins
codex plugin marketplace add heygen-com/hyperframes --ref v0.10.79 --sparse .agents --sparse .codex-plugin --sparse skills
codex plugin add hyperframes@hyperframes
```

## The film in your repository

The source goes to `video/` unless your project's instructions for agents name another place. The skill copies a
[starter](skills/project-video/starter/README.md) there, and from then on the directory is yours. Its `README.md` lists
what each file holds, how to update the film and what an agent without this plugin should tell you.

## Update a film

In the film's directory:

```sh
npm ci
npm run update
```

`npm run update` runs this plugin's tool at the commit written in the film's `package.json`. It needs no installed plugin.
It

1. runs `./facts`, a script of the project that prints the current values as one JSON object, and gives each scene the ones
   it declares (`fact_files` takes `files`);
2. finds the scenes whose picture changed. The code of the scene, the files it uses, the values it shows, shared styles
   and the versions of HyperFrames, the browser and FFmpeg all count;
3. renders those and cuts the others out of the last `film.mp4` without encoding them again;
4. joins them, adds one sound track for the whole film and checks the frame count, the stream parameters and the length;
5. writes `film.mp4`, `film.lock.json` and a sheet of numbered frames.

`npm run facts` does the first step alone, to look at the current values in a sketch or a preview.

If anything fails, the exit code is 1 and the last film and its lock stay. That includes a `facts` script that fails or
prints an empty value. The next run goes on from the scenes that this one had already rendered.

### In CI

Commit `film.lock.json`. The job needs Node.js, uv and FFmpeg, and

1. puts the last published `film.mp4` in place. Without it every scene is rendered;
2. runs `npm ci` and `npm run update` in the film's directory;
3. publishes `film.mp4` and commits `film.lock.json` and `index.html`, if they changed. The next run reuses only a film that
   the committed lock describes.

Render the film always in one place: another browser or FFmpeg can draw another picture, so there every scene is rendered
again.

### Limits

- Scenes start and end on whole frames.
- A file that no scene names in full, such as `frame-${i}.png`, counts for every scene.
- If `index.html` has a script of its own beyond the empty timeline, a scene that moves in time is rendered again.

## HyperFrames

| | |
|---|---|
| Repository | https://github.com/heygen-com/hyperframes |
| Release | v0.10.79, commit `dab047359998ab4202982707096d40d4f28e1cd0` |
| Licence | Apache-2.0 |
| Used | the skills `hyperframes`, `hyperframes-cli`, `hyperframes-registry` and `media-use`, and the npm package `hyperframes` |

Nothing of it is copied here. The skills and the npm package must be the same release. To move to another one, change
`ref` and `sha` in [the Claude marketplace](../../.claude-plugin/marketplace.json), the version in the starter's
`package.json` (then `npm install --package-lock-only` there) and the two versions in this README. To use a fork, change
`url` in the same marketplace entry and the repository in the Codex command, and put the fork's package in the
starter's `package.json`. A film keeps its release until its own `package.json` changes.

The film's commands set `DO_NOT_TRACK=1`: HyperFrames then sends no usage data and no feedback, even when asked to.

The `facts` line of the storyboard follows an idea of
[explainer-video-skills](https://github.com/iart-ai/explainer-video-skills) (MIT).
