# Changelog

## [0.2.0](https://github.com/kvokka/kvokka-harness-plugins/compare/before-after-v0.1.2...before-after-v0.2.0) (2027-01-01)


### ⚠ BREAKING CHANGES

* This replaces the automatic T3 fork, report panel, prompt overrides and mascot with one answer from the main agent. The hook needs Python 3.11 or newer.

### Added

* Retire user-report and show before-after images inline ([#53](https://github.com/kvokka/kvokka-harness-plugins/issues/53)) ([fd10e32](https://github.com/kvokka/kvokka-harness-plugins/commit/fd10e32d1aba8811f72b613484afbc1b9e5bc22b))

## [0.1.2](https://github.com/kvokka/kvokka-harness-plugins/compare/before-after-v0.1.1...before-after-v0.1.2) (2026-12-29)


### Internal

* Release each plugin through one release pull request ([#46](https://github.com/kvokka/kvokka-harness-plugins/issues/46)) ([b46e8c4](https://github.com/kvokka/kvokka-harness-plugins/commit/b46e8c4813d30c77f929e5833177c8ae7a720522))

## 0.1.1

- Share one cached uv environment between all copies and versions of the script with the same dependencies.
  To remove the environments left by 0.1.0, run `uv cache prune`.

## 0.1.0

- Compare terminal output and browser views on committed revisions in disposable worktrees. Return local PNGs and command status to the caller.
