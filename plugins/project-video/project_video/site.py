"""Build a project's documentation site with its films and publish it.

It runs at the root of the project and reads docs/site.toml. Cloudflare runs build, then deploy or preview, and request
asks it for a preview of the current commit. On GitHub Pages a workflow runs build and publishes the files. On any failure
the exit code is 1 and readers keep the last site.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

HOST = Path(__file__).parent / "host"  # the tools of a build: their versions and locks
MISE = "v2026.12.16"
FIELDS = {"name": str, "address": str, "videos": bool}
FILM = {"title": str, "page": str, "poster": float}
OUTPUT = "docs/.vitepress/dist"
# The commit of this plugin, in docs/site.sh and in the package.json of each film.
PIN = re.compile(r"@([0-9a-f]{40})#subdirectory=plugins/project-video")
# Cloudflare builds either every branch or the production branch alone. A branch filter with other names is refused, so the
# project turns the builds of pushes to other branches off and asks for a build of the preview branch with a deploy hook.
PRODUCTION, PREVIEW = "main", "preview"
HOOK = "DOCS_PREVIEW_HOOK"
HOOKS = "https://api.cloudflare.com/client/v4/workers/builds/deploy_hooks/"
# https://developers.cloudflare.com/workers/platform/limits/#static-assets
LARGEST = 25 * 1024 * 1024
# The features of the Workers runtime from this day.
COMPATIBILITY = "2026-12-01"
# A service token for a site behind Cloudflare Access: the variables and the headers that carry them.
TOKEN = {"CF_ACCESS_CLIENT_ID": "CF-Access-Client-Id", "CF_ACCESS_CLIENT_SECRET": "CF-Access-Client-Secret"}
# Access sends a stranger to its login page or refuses the request.
REFUSED = {301, 302, 303, 307, 308, 401, 403}


def call(*command, timeout=300, **options):
    subprocess.run([str(part) for part in command], check=True, timeout=timeout, **options)


def read(path, fields):
    """A TOML file whose entries, or the file itself, hold exactly these fields."""
    data = tomllib.loads(path.read_text())
    for name, entry in data.items() if fields is FILM else [("", data)]:
        if not isinstance(entry, dict) or {key: type(value) for key, value in entry.items()} != fields:
            wanted = ", ".join(f"{key} ({kind.__name__})" for key, kind in fields.items())
            raise ValueError(f"{path}: {name and f'[{name}] '}must hold {wanted}")
    return data


def settings(project):
    path = project / "docs/site.toml"
    site = read(path, FIELDS)
    # A local server helps to try a build. Any other address can get the token, so it needs encryption.
    if not re.fullmatch(r"https://[a-z0-9.-]+(/[\w.-]+)*|http://127\.0\.0\.1:\d+", site["address"]):
        raise ValueError(f"{path}: address must look like https://docs.example.com")
    return site


def registry(project):
    """The films to build. The registry, the directories and the pages must agree."""
    folder = project / "video"
    films = read(folder / "registry.toml", FILM)
    problems = []
    for name, film in films.items():
        page = project / film["page"]
        if not page.is_file() or f"/videos/{name}.mp4" not in page.read_text():
            problems.append(f"{name}: {film['page']} doesn't show /videos/{name}.mp4")
        if not (folder / name / "index.html").is_file():
            problems.append(f"{name}: video/{name}/index.html is missing")
        pins = [path for path in (project / "docs/site.sh", folder / name / "package.json") if path.is_file()]
        if len({commit for path in pins for commit in PIN.findall(path.read_text())}) > 1:
            problems.append(f"{name}: docs/site.sh and video/{name}/package.json name different commits of the plugin")
    problems += [f"{path.parent.name}: not in video/registry.toml" for path in folder.glob("*/index.html") if path.parent.name not in films]
    if problems:
        raise ValueError("\n".join(problems))
    return films


def access():
    """Take the token out of the environment, so that no other program of the build sees it."""
    values = {header: os.environ.pop(name, "") for name, header in TOKEN.items()}
    if any(values.values()) and not all(values.values()):
        raise ValueError(f"set both {' and '.join(TOKEN)} or neither")
    return {header: value for header, value in values.items() if value}


def bring_tools(project, on_host, films):
    """Put the project's tools on PATH, and FFmpeg for its films. Returns the directory for the build's npm packages."""
    lock = hashlib.sha256(b"".join(path.read_bytes() for path in sorted(HOST.iterdir()))).hexdigest()[:16]
    work = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache", "project-site", lock)
    shutil.copytree(HOST, work, dirs_exist_ok=True)
    local = Path.home() / ".local/bin"
    if on_host and not shutil.which("mise"):
        installer = subprocess.run(["curl", "-fsSL", "--retry", "3", "https://mise.run"], check=True, timeout=120, stdout=subprocess.PIPE)
        call("sh", input=installer.stdout, env=os.environ | {"MISE_VERSION": MISE})
        os.environ["PATH"] = f"{local}{os.pathsep}{os.environ['PATH']}"
    if shutil.which("mise"):
        os.environ["MISE_TRUSTED_CONFIG_PATHS"] = f"{project}{os.pathsep}{work}"
        if on_host:  # the image of the host asks for tools of its own: in its home above the project and in variables
            for name in [name for name in os.environ if re.fullmatch(r"MISE_\w+_VERSION", name)]:
                del os.environ[name]
            os.environ["MISE_CEILING_PATHS"] = f"{project.parent}{os.pathsep}{work.parent}"
            os.environ["MISE_GLOBAL_CONFIG_FILE"] = str(work / "no-global-tools.toml")
        paths = []
        for folder in (project, work) if films else (project,):
            call("mise", "-C", folder, "install", timeout=600)
            paths += subprocess.run(["mise", "-C", folder, "bin-paths"], check=True, text=True, stdout=subprocess.PIPE).stdout.split("\n")
        os.environ["PATH"] = os.pathsep.join([*filter(None, paths), os.environ["PATH"]])
    return work


def install(folder):
    call("npm", "ci", "--no-audit", "--no-fund", cwd=folder)


def fetch_last(name, source, site, token):
    """Bring back the published film and its lock. Without them the update renders every scene."""
    if (source / "film.mp4").exists():
        return
    # Without a handler for redirects the token stays at the site, and a login page never passes for the film.
    opener = urllib.request.OpenerDirector()
    for handler in ("HTTPHandler", "HTTPSHandler", "HTTPDefaultErrorHandler", "HTTPErrorProcessor"):
        opener.add_handler(getattr(urllib.request, handler)())
    try:
        files = []
        for kind in ("mp4", "lock.json"):
            request = urllib.request.Request(f"{site}/videos/{name}.{kind}", headers={"User-Agent": "project-site", **token})
            with opener.open(request, timeout=60) as response:
                files.append(response.read(LARGEST + 1))
    except OSError as error:
        if getattr(error, "code", None) in REFUSED:
            raise ValueError(
                f"{name}: {site} refuses to give the last film ({error}). "
                f"Set {' and '.join(TOKEN)} to a service token that Cloudflare Access accepts"
            ) from error
        print(f"{name}: no last film from {site} ({error}). Every scene is rendered.", flush=True)
        return
    for file, data in zip(("film.mp4", "film.lock.json"), files, strict=True):
        (source / file).write_bytes(data)


def browser(work):
    """A browser that brings its own libraries: a host without root access has none for it."""
    if os.environ.get("HYPERFRAMES_BROWSER_PATH") or (sys.platform, platform.machine()) != ("linux", "x86_64"):
        return {}
    install(work)
    unpacked = work / "browser"
    unpacked.mkdir(exist_ok=True)
    # The package adds its libraries when it recognizes this environment.
    env = os.environ | {"TMPDIR": str(unpacked), "AWS_EXECUTION_ENV": "AWS_Lambda_nodejs24.x"}
    script = 'console.log(await (await import("@sparticuz/chromium")).default.executablePath())'
    path = subprocess.run(
        ["node", "--input-type=module", "-e", script], cwd=work, env=env, check=True, text=True, stdout=subprocess.PIPE, timeout=120
    ).stdout.strip()
    libraries = os.pathsep.join(filter(None, [str(unpacked / "al2023/lib"), os.environ.get("LD_LIBRARY_PATH")]))
    # Without a system font this browser draws no text at all, not even with the fonts of the film.
    fonts = unpacked / "fonts.conf"
    fonts.write_text(f"<fontconfig><dir>{unpacked / 'fonts'}</dir><cachedir>{unpacked / 'cache'}</cachedir></fontconfig>\n")
    return {"HYPERFRAMES_BROWSER_PATH": path, "LD_LIBRARY_PATH": libraries, "FONTCONFIG_FILE": str(fonts)}


def build_films(project, site, token, work, on_host):
    films, drawn_by = registry(project), browser(work)
    public = project / "docs/public/videos"
    for name, film in films.items():
        source = project / "video" / name
        if on_host:  # another browser draws another picture, so a build elsewhere can't reuse what the host rendered
            fetch_last(name, source, site["address"], token)
        install(source)
        call("npm", "run", "-s", "update", cwd=source, env=os.environ | drawn_by, timeout=3600)
        size = (source / "film.mp4").stat().st_size
        if size > LARGEST:
            raise ValueError(f"{name}: film.mp4 has {size} bytes, and Cloudflare accepts {LARGEST}")
        public.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / "film.mp4", public / f"{name}.mp4")
        shutil.copyfile(source / "film.lock.json", public / f"{name}.lock.json")
        frame = ["-ss", film["poster"], "-i", source / "film.mp4", "-frames:v", "1", "-q:v", "1", "-qmin", "1"]
        call("ffmpeg", "-v", "error", "-y", *frame, public / f"{name}.jpg")


def build_pages(project, site):
    install(project / "docs")
    call("npm", "run", "-s", "build", cwd=project / "docs", env=os.environ | {"DOCS_URL": site["address"]}, timeout=600)


def publish(project, site, work, *command):
    """Upload the built files to Cloudflare with the worker that sends films in parts."""
    if not (project / OUTPUT / "index.html").is_file():
        raise ValueError(f"{OUTPUT} holds no site. Run the build first")
    install(work)
    with tempfile.TemporaryDirectory() as scratch:
        config = Path(scratch, "wrangler.json")
        # Cloudflare Access, not these switches, decides who may open the two addresses.
        addresses = {"workers_dev": True, "preview_urls": True}
        assets = {"directory": str(project / OUTPUT), "not_found_handling": "404-page", "binding": "ASSETS", "run_worker_first": ["/videos/*.mp4"]}
        worker = {"name": site["name"], "main": str(work / "worker.js"), "compatibility_date": COMPATIBILITY}
        config.write_text(json.dumps({**worker, **addresses, "previews": {}, "assets": assets}))
        wrangler = work / "node_modules/.bin/wrangler"
        call(wrangler, *command, "--config", config, cwd=project, env=os.environ | {"WRANGLER_SEND_METRICS": "false"}, timeout=600)


def request_preview():
    """Ask the host for a preview of the current commit. The address of the hook works like a password, so no output has it."""
    hook = os.environ.get(HOOK, "")
    if not hook.startswith((HOOKS, "http://127.0.0.1:")):
        raise ValueError(f"set {HOOK} to the address of the deploy hook for the branch {PREVIEW}. It starts with {HOOKS}")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], check=True, text=True, stdout=subprocess.PIPE).stdout.strip()
    call("git", "push", "--quiet", "--force", "origin", f"HEAD:refs/heads/{PREVIEW}")
    try:
        with urllib.request.urlopen(urllib.request.Request(hook, method="POST"), timeout=60):
            pass
    except urllib.error.HTTPError as error:
        reason = error.read(2000).decode(errors="replace").replace(hook.rsplit("/", 1)[-1], "...")
        raise ValueError(f"{commit} is on the branch {PREVIEW}, but the host refuses to build it: {reason}") from None
    print(f"The host builds the preview of {commit}. If the commit has an open pull request, the result appears among its checks.")


def run(command):
    if command == "request":
        return request_preview()
    project = Path.cwd()
    site, token = settings(project), access()
    branch = os.environ.get("WORKERS_CI_BRANCH")
    on_host = branch is not None or os.environ.get("GITHUB_ACTIONS") == "true"
    if branch not in (None, PRODUCTION, PREVIEW):
        return print(f"nothing to do for the branch {branch}: the site builds {PRODUCTION} and {PREVIEW}")
    if command not in ("deploy", "preview"):
        for name in ("CLOUDFLARE_API_TOKEN", "CF_API_TOKEN"):  # the packages of a build never see what can deploy
            os.environ.pop(name, None)
    films = site["videos"] and command in ("build", "videos")
    work = bring_tools(project, on_host, films)
    if command == "deploy":
        return publish(project, site, work, "deploy")
    if command == "preview":
        return publish(project, site, work, "preview", "--name", PREVIEW)
    if films:
        build_films(project, site, token, work, on_host)
    elif command != "pages":
        print("docs/site.toml turns the videos off")
    if command != "videos":
        build_pages(project, site)


def main():
    parser = argparse.ArgumentParser(prog="project-site", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["build", "deploy", "preview", "request", "videos", "pages"])
    command = parser.parse_args().command
    try:
        run(command)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"project-site: {error}")


if __name__ == "__main__":
    main()
