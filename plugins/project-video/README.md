# project-video

Ask Claude Code or Codex for a film about your project. The [skill](skills/project-video/SKILL.md) plans it with you:
three storylines, a sheet of numbered sketches, a draft with sound. Nothing is built before you say yes to the sketches.
The film is HTML in your repository, rendered by [HyperFrames](https://github.com/heygen-com/hyperframes). One command
brings it up to date later, and renders only the scenes that changed.

## Install

The host needs [Bun](https://bun.sh) 1.5, [uv](https://docs.astral.sh/uv/), FFmpeg with FFprobe, and Git. It is
tested on Linux. HyperFrames downloads its own Chrome, except on Linux arm64: there, point `HYPERFRAMES_BROWSER_PATH` at a
`chrome-headless-shell` or Chromium.

Install just `project-video` in the client you use. In Claude Code:

```sh
claude plugin marketplace add kvokka/kvokka-harness-plugins
claude plugin install --scope user project-video@kvokka-harness-plugins
```

In Codex:

```sh
codex plugin marketplace add kvokka/kvokka-harness-plugins
codex plugin add project-video@kvokka-harness-plugins
```

For an upgrade in Claude Code, run `claude plugin marketplace update kvokka-harness-plugins` and
`claude plugin update project-video@kvokka-harness-plugins`. In each Codex home, run
`codex plugin marketplace upgrade kvokka-harness-plugins` and repeat the Codex add command. Check that the installed plugin has `prepare.py` before disabling a separate HyperFrames
plugin. Start a new session after installation. Only `project-video:project-video` should appear for video.

When you ask for a new film or an edit, the skill checks the tools and downloads the [guides](#hyperframes) from
GitHub into `~/.cache/project-video/<commit>/`. The agent reads the main guide and opens the others as needed in
the same session. Other sessions reuse the files without loading their descriptions. If GitHub is unreachable on
first use, restore access and retry. For a damaged cache, move that commit's directory aside and retry.
The film stays untouched on preparation errors. Tested on Linux arm64 with Claude Code 2.1.358 and Codex 0.180.0.

## The film in your repository

The source goes to `video/` unless your project's instructions for agents name another place. The skill copies a
[starter](skills/project-video/starter/README.md) there, and from then on the directory is yours. Its `README.md` lists
what each file holds, how to update the film and what an agent without this plugin should tell you.

## Update a film

In the film's directory:

```sh
bun ci
bun run update
```

`bun run update` runs this plugin's tool at the commit written in the film's `package.json`. It needs no installed plugin.
It

1. runs `./facts`, a script of the project that prints the current values as one JSON object, and gives each scene the ones
   it declares (`fact_files` takes `files`);
2. finds the scenes whose picture changed. The code of the scene, the files it uses, the values it shows, shared styles
   and the versions of HyperFrames, the browser and FFmpeg all count;
3. renders those and cuts the others out of the last `film.mp4` without encoding them again;
4. joins them, adds one sound track for the whole film and checks the frame count, the stream parameters and the length;
5. writes `film.mp4`, `film.lock.json` and a sheet of numbered frames.

`bun run facts` does the first step alone, to look at the current values in a sketch or a preview.

If anything fails, the exit code is 1 and the last film and its lock stay. That includes a `facts` script that fails or
prints an empty value. The next run goes on from the scenes that this one had already rendered.

### In CI

A project with a documentation site leaves this to [the site's build](#publish-films-with-the-documentation-site). In a job of
your own,

1. put the last published `film.mp4` and its `film.lock.json` in place. Without them every scene is rendered;
2. run `bun ci` and `bun run update` in the film's directory;
3. publish both files. The next run reuses only a film that its lock describes.

Render the film always in one place: another browser or FFmpeg can draw another picture, so there every scene is rendered
again.

### Limits

- Scenes start and end on whole frames.
- A file that no scene names in full, such as `frame-${i}.png`, counts for every scene.
- If `index.html` has a script of its own beyond the empty timeline, a scene that moves in time is rendered again.

## Publish films with the documentation site

`project-site` builds a project's documentation site together with its films and publishes it on Cloudflare or GitHub
Pages. The rendered films stay out of the repository: the site is their home, and each build takes the last ones from there.
The project keeps its settings, the plugin keeps everything else.

### What the project adds

| File | What it holds |
|---|---|
| `docs/site.toml` | the site: `name`, `address`, and `videos = true` or `false` |
| `docs/site.sh` | the command below, with the commit of this repository that builds the site |
| `docs/package.json`, `docs/bun.lock` | a `build` script that reads the address from `DOCS_URL` and writes to `docs/.vitepress/dist`, and its packages |
| `mise.toml` | Bun and uv under `[tools]`, and what `facts` runs |
| `video/registry.toml` | the films, if `videos` is `true` |

```toml
# docs/site.toml
name = "shop"
address = "https://shop.example.workers.dev"
videos = true
```

```sh
#!/usr/bin/env sh
exec uvx --from "git+https://github.com/kvokka/kvokka-harness-plugins@COMMIT#subdirectory=plugins/project-video" project-site "$@"
```

```toml
# video/registry.toml: each table is a film in video/<name>/, published as /videos/<name>.mp4
[introduction]
title = "What the project does"
page = "docs/introduction.md" # shows /videos/introduction.mp4
poster = 3.0 # the second that the page shows before playback, saved as /videos/introduction.jpg
```

Keep `docs/public/videos/` out of Git. The `.gitignore` of a new film already leaves out `film.mp4` and `film.lock.json`.

`docs/site.sh` and the `package.json` of each film name the same `COMMIT`. The build refuses two different ones. This rule
in `renovate.json` keeps them current together:

```json
{
  "customManagers": [
    {
      "customType": "regex",
      "managerFilePatterns": ["/(^|/)docs/site\\.sh$/", "/(^|/)video/[^/]+/package\\.json$/"],
      "matchStrings": ["kvokka-harness-plugins@(?<currentDigest>[a-f0-9]{40})#subdirectory=plugins/project-video"],
      "depNameTemplate": "project-video",
      "packageNameTemplate": "https://github.com/kvokka/kvokka-harness-plugins",
      "currentValueTemplate": "main",
      "datasourceTemplate": "git-refs"
    }
  ]
}
```

VitePress stops at a film that is not built yet. Set `vue: { template: { transformAssetUrls: { includeAbsolute: false } } }` in
its configuration, and `docs/site.sh pages` works without the films.

### Commands

| Command | Effect |
|---|---|
| `docs/site.sh build` | the films, then the pages |
| `docs/site.sh videos`, `docs/site.sh pages` | one of the two |
| `docs/site.sh deploy`, `docs/site.sh preview` | publish the built files on Cloudflare |
| `docs/site.sh request` | ask Cloudflare for a [preview](#preview-on-request) of the current commit |

On the host the build brings its own FFmpeg and browser and installs the tools of the project's `mise.toml`. On your machine
it does so if [mise](https://mise.jdx.dev/) is there; without it, have Bun and FFmpeg on `PATH`. A film built on your
machine starts from your own last one, not from the published one.

A film larger than 25 MiB fails the build, because Cloudflare refuses it.

### On Cloudflare

Each push to `main` builds the site and publishes it. Pushes to other branches build nothing, so they do not use up the
build minutes of the account. A [preview](#preview-on-request) is built when somebody asks for it.

1. In `docs/site.toml`, `name` is the name of the Worker and `address` is `https://<name>.<subdomain>.workers.dev`. The
   dashboard shows the subdomain of the account under **Workers & Pages > Your subdomain**. If the site is not for
   everyone, write `address = "closed first"` for now. The build refuses it, so nothing is public before step 3.
2. Create a Worker with that name from the repository under **Workers & Pages**. Fill in these fields before **Save and
   Deploy**, because that button starts the first build:

   | Setting | Value |
   |---|---|
   | Production branch | `main` |
   | Preview builds | off |
   | Build command | `./docs/site.sh build` |
   | Deploy command | `./docs/site.sh deploy` |
   | Root directory | empty |
   | Build variable `SKIP_DEPENDENCY_INSTALL` | `1` |

3. If the site is not for everyone, turn on **Protect with Cloudflare Access** for **All traffic** in the settings of the
   Worker. The build then needs a service token to take the last films from the site:
   1. In Zero Trust, create one under **Access controls > Service credentials > Service Tokens**.
   2. Under **Access controls > Applications**, open the site and select **Policies > Create new policy**. Give it the
      action **Service Auth** and an **Include** rule with the selector **Service Token** and the token as its value. Save
      the policy, add it to the application and save that too.
   3. Under **Settings > Build** of the Worker, add the build secrets `CF_ACCESS_CLIENT_ID` and `CF_ACCESS_CLIENT_SECRET`
      with the two values of the token.
4. Write the real address into `docs/site.toml` and push it to `main`.
5. Open the address in a private window. A closed site asks you to sign in.

If the site refuses the token, for one because it expired, the build fails and says so. Readers keep the last site.

A small worker answers for `/videos/*.mp4`: Cloudflare does not send static files in parts, and Safari plays only those.
Each part counts as a request to the worker.

#### Preview on request

`docs/site.sh request` puts the current commit on the branch `preview` and asks Cloudflare to build it. The result appears
at the address of the site with `preview-` in front, and among the checks of the commit if it has an open pull request.
Each preview replaces the last one.

1. Under **Settings > Build**, turn on preview builds with the preview command `./docs/site.sh preview`. Give them the same
   build variable and secrets.
2. Cloudflare now builds every branch, and it accepts no list of branches. Give the preview builds a path that no push
   changes. The token needs the permission **Workers Builds Configuration: Edit**, and `tag` in the answer of
   `/accounts/<account>/workers/scripts` is the tag of the Worker.

   ```sh
   printf 'Authorization: Bearer %s' "$CLOUDFLARE_API_TOKEN" | curl -fsS -X PATCH -H @- -H "Content-Type: application/json" \
     --data '{"previews_base_config": {"path_includes": ["built-on-request"]}}' \
     "https://api.cloudflare.com/client/v4/accounts/$CLOUDFLARE_ACCOUNT_ID/builds/workers/$WORKER_TAG"
   ```

3. Under **Settings > Build > Deploy Hooks**, create a hook for the branch `preview`. Whoever has its address can start
   builds, so keep it with the secrets of the project. `docs/site.sh request` reads it from `DOCS_PREVIEW_HOOK`.

### On GitHub Pages

Select **GitHub Actions** as the source under **Settings > Pages** and add a workflow:

```yaml
name: docs-site
on:
  push:
    branches: [main]
jobs:
  site:
    permissions:
      contents: read
      pages: write
      id-token: write
    uses: kvokka/kvokka-harness-plugins/.github/workflows/docs-site.yml@COMMIT
```

A project without a domain of its own is served under `/<repository>/`. Then end `address` with that path and set the `base`
of the site to it.

## HyperFrames

| | |
|---|---|
| Repository | https://github.com/heygen-com/hyperframes |
| Release | Tag and commit in [pyproject.toml](pyproject.toml) |
| Licence | Apache-2.0 |
| Used | The `skills/` tree and the npm package `hyperframes` |

Update the tag and commit together with the [starter](skills/project-video/starter/package.json) dependency.
Run `bun install --lockfile-only` in the starter. A film keeps its release until its own `package.json` changes.

The film's commands set `DO_NOT_TRACK=1`: HyperFrames then sends no usage data and no feedback, even when asked to.

The `facts` line of the storyboard follows an idea of
[explainer-video-skills](https://github.com/iart-ai/explainer-video-skills) (MIT).
