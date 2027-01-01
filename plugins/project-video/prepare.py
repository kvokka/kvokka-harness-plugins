"""Prepare the private HyperFrames guides for one video request. Print only the entry path."""

import errno
import os
import platform
import re
import shutil
import sys
import tempfile
import time
import tomllib
from pathlib import Path

from project_video import BROWSER_VARIABLES, Failure, digest, expect, run

PLUGIN = Path(__file__).resolve().parent
SOURCE = "https://github.com/heygen-com/hyperframes.git"
ENTRY = "hyperframes/SKILL.md"


def prerequisites():
    missing = [name for name in ("bun", "uvx", "git", "ffmpeg", "ffprobe") if not shutil.which(name)]
    expect(not missing, f"Install missing tools: {', '.join(missing)}. See project-video README, Install.")
    browser = next(filter(None, map(os.environ.get, BROWSER_VARIABLES)), None)
    if browser:
        run(browser, "--version", timeout=5)
    elif sys.platform == "linux" and platform.machine() == "aarch64":
        raise Failure("Set HYPERFRAMES_BROWSER_PATH to Chrome headless shell or Chromium on Linux arm64.")


def inventory(skills):
    """Include scripts, assets and sibling skills so a partial cache can't pass as a complete one."""
    files = {}
    for path in sorted(skills.rglob("*")):
        expect(not path.is_symlink(), f"Unexpected link in HyperFrames cache: {path}")
        if path.is_file() and path != skills / ".inventory":
            files[path.relative_to(skills).as_posix()] = digest(path.read_bytes())
    for name in (ENTRY, "hyperframes-cli/SKILL.md", "hyperframes-registry/SKILL.md", "media-use/SKILL.md"):
        expect(name in files, f"Missing {name} in HyperFrames cache {skills}")
    return digest(files)


def fetch(work, ref, sha):
    checkout = work / "source"
    options = dict(cwd=work, timeout=30, env=os.environ | {"GIT_TERMINAL_PROMPT": "0"})
    run("git", "clone", "--quiet", "--no-checkout", "--filter=blob:none", "--depth=1", "--branch", ref,
        SOURCE, checkout, **options)
    options["cwd"] = checkout
    actual = run("git", "rev-parse", "HEAD", **options).strip()
    expect(actual == sha, f"HyperFrames {ref} points at commit {actual}, expected {sha}. Check the release pin.")
    run("git", "sparse-checkout", "set", "--no-cone", "/skills/", **options)
    run("git", "checkout", "--quiet", "HEAD", **options)
    skills = checkout / "skills"
    expect(not skills.is_symlink(), "HyperFrames skills must be a directory")
    with (skills / ".inventory").open("x") as marker:
        marker.write(inventory(skills))
    return skills


def publish(target, ref):
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(1, 4):
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            try:
                skills = fetch(Path(tmp), ref, target.name)
            except Failure as error:
                if not str(error).startswith(("git clone ", "git checkout ")):
                    raise
                if attempt == 3 or "not allowed" in str(error) or "Permission denied" in str(error):
                    raise Failure(f"HyperFrames download failed after {attempt} attempt(s). Check GitHub access. {error}") from error
                time.sleep(attempt)
                continue
            try:
                skills.rename(target)
            except OSError as error:
                # A concurrent request published its complete directory first. Check that copy below.
                if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                    raise
            return


def prepare():
    prerequisites()
    pin = tomllib.loads((PLUGIN / "pyproject.toml").read_text())["tool"]["project-video"]["hyperframes"]
    expect(re.fullmatch("[0-9a-f]{40}", pin["sha"]), "Invalid HyperFrames commit in pyproject.toml")
    target = Path.home() / ".cache/project-video" / pin["sha"]
    if not target.exists():
        publish(target, pin["ref"])
    marker = target / ".inventory"
    expect(not target.is_symlink() and not marker.is_symlink() and marker.is_file()
           and marker.read_text() == inventory(target),
           f"Damaged HyperFrames cache. Move {target} aside and retry.")
    return target / ENTRY


if __name__ == "__main__":
    try:
        print(prepare())
    except (Failure, OSError, ValueError, KeyError) as error:
        sys.exit(f"project-video: {error}")
