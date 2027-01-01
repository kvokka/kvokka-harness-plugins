# Changelog

## [0.5.0](https://github.com/kvokka/kvokka-harness-plugins/compare/project-video-v0.4.1...project-video-v0.5.0) (2027-01-01)


### Added

* Load HyperFrames guides only when a film needs them ([#52](https://github.com/kvokka/kvokka-harness-plugins/issues/52)) ([74b8bf7](https://github.com/kvokka/kvokka-harness-plugins/commit/74b8bf79918af1b4b0d7d6e0ec3763b6e02504ed))


### Internal

* **deps:** update dependency @fontsource/inter to v6.0.2 ([#50](https://github.com/kvokka/kvokka-harness-plugins/issues/50)) ([eb4bc2d](https://github.com/kvokka/kvokka-harness-plugins/commit/eb4bc2dfc6e58cb2322e0e5a629f739dd092d48e))
* **deps:** update dependency gsap to v3.15.1 ([#39](https://github.com/kvokka/kvokka-harness-plugins/issues/39)) ([5ce9357](https://github.com/kvokka/kvokka-harness-plugins/commit/5ce9357fe97335232ff5c6de132e593f88bea9b4))

## [0.4.1](https://github.com/kvokka/kvokka-harness-plugins/compare/project-video-v0.4.0...project-video-v0.4.1) (2026-12-29)


### Internal

* **deps:** update hyperframes to v0.10.81 ([#42](https://github.com/kvokka/kvokka-harness-plugins/issues/42)) ([d5dbf2c](https://github.com/kvokka/kvokka-harness-plugins/commit/d5dbf2cf5edc5ca960b12eae577e12e5d4f9296e))
* Release each plugin through one release pull request ([#46](https://github.com/kvokka/kvokka-harness-plugins/issues/46)) ([b46e8c4](https://github.com/kvokka/kvokka-harness-plugins/commit/b46e8c4813d30c77f929e5833177c8ae7a720522))

## 0.4.0

- Run on Bun 1.5 instead of Node.js and npm. To move a project that has a film or a documentation site:
  1. in the directory of each film and in `docs/`, run `bun install`, which takes the versions over from
     `package-lock.json`, commit `bun.lock` and delete `package-lock.json`;
  2. in the `package.json` of each film, take the `scripts` of the [starter](skills/project-video/starter/package.json)
     and keep your commit in `update`;
  3. change the first line of a `facts` script written for Node.js to `#!/usr/bin/env bun`;
  4. replace Node.js with Bun under `[tools]` in `mise.toml`.

  The first update after that renders every scene.

## 0.3.1

- Refuse to render when the browser draws no text. Without a system font a film had no words at all, and the build passed.
- Leave `film.mp4` and `film.lock.json` of a new film out of Git, because the documentation site keeps them.
- Refuse a build when `docs/site.sh` and a film name different commits of the plugin. The README has the rule with which
  Renovate updates both.
- Say that the result of `docs/site.sh request` appears among the checks of an open pull request alone.

## 0.3.0

- Ask Cloudflare for a preview of the current commit with `docs/site.sh request`. The steps for Cloudflare now keep pushes to
  other branches from using up the build minutes, and close a private site before its first build.
- Take the project's name in a new film from the heading of `README.md`. On a build machine the film showed the name of the
  checkout's directory.

## 0.2.1

- Build a site on Cloudflare without the tools that its image asks for in its home and its variables. One of them failed the
  build.
- Publish a site in time zones where it is still yesterday.
- Play films in Safari: a small worker sends the parts of a film that the browser asks for.
- Turn on the addresses of the site and of its preview with the deployment.

## 0.2.0

- Build a project's documentation site with its films and publish it on Cloudflare or GitHub Pages. The site keeps the
  rendered films, and each build takes the last ones from there and renders only the scenes that changed.

## 0.1.0

- Plan a film about a project with the user: three storylines, a sheet of numbered sketches, a draft with sound. HyperFrames
  v0.10.79 renders it, and its skills are a dependency.
- Update a film with one command that a project pins to a commit. It renders only the scenes whose picture changed, takes
  the rest from the last film without encoding again, and keeps the last film when anything fails.
