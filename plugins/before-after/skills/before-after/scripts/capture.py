"""Make a local comparison without checking out a branch in the caller's worktree."""

import argparse
import filecmp
import html
import os
from pathlib import Path
import re
import shlex
import signal
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from urllib.parse import quote

from ansi2html import Ansi2HTMLConverter
from playwright.sync_api import Error, sync_playwright


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


@contextmanager
def checkout(commit):
    with tempfile.TemporaryDirectory(prefix="capture-") as tmp:
        root = Path(tmp)
        tree = root / "project"
        try:
            git("worktree", "add", "--quiet", "--detach", str(tree), commit)
            home = root / "home"
            home.mkdir()
            # Do not forward provider keys, login state or Git overrides to either trial.
            env = dict(PATH=os.environ["PATH"].removeprefix(f"{sys.prefix}/bin:"),
                       HOME=str(home), TMPDIR=str(root), LANG="C.UTF-8")
            yield tree, env
        finally:
            # A post-checkout hook can fail after Git registers the worktree.
            if (tree / ".git").is_file():
                git("worktree", "remove", "--force", str(tree))


@contextmanager
def run(command, tree, env, log):
    # Close the pipe on overflow so a verbose command cannot fill the host disk.
    limit = 65536

    def record(stream):
        with stream:
            log.write_bytes(stream.read(limit + 1))

    with ThreadPoolExecutor(max_workers=1) as pool:
        process = subprocess.Popen(command, cwd=tree, env=env, start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        saved = pool.submit(record, process.stdout)
        try:
            yield process
        finally:
            # A launcher may have already exited, leaving a server in its group.
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=2)
            except (ProcessLookupError, subprocess.TimeoutExpired):
                pass
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        saved.result()
        if log.stat().st_size > limit:
            raise ValueError("Output exceeds 64 KiB. Choose a focused command.")


def terminal(page, args, tree, env, log, target):
    with run(args.command, tree, env, log) as process:
        status = process.wait(timeout=args.timeout)
    text = log.read_bytes().decode().replace("\r\n", "\n")
    plain = re.sub(r"\x1b\[[0-9;]*m", "", text)
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", plain):
        raise ValueError("Capture this interactive screen in a real terminal instead.")
    body = Ansi2HTMLConverter(inline=True).convert(text, full=False)
    command = html.escape(shlex.join(args.command))
    page.set_content(f"""<!doctype html><meta charset="utf-8">
        <style>
        body {{ margin:0 }}
        main {{ padding:24px 28px; background:#111925; color:#e3eaf3;
                font:17px/1.55 'DejaVu Sans Mono', monospace; white-space:pre-wrap;
                overflow-wrap:anywhere; tab-size:8 }}
        header {{ color:#75dacc; margin-bottom:12px }}
        footer {{ margin-top:16px; color:#b1bed0; font-size:14px }}
        </style><main><header>$ {command}</header>{body}<footer>exit {status}</footer></main>""")
    capture(page.locator("main"), target)
    return status


def capture(element, target):
    element.wait_for(state="visible")
    if element.evaluate("el => el.getBoundingClientRect().height") > 8192:
        raise ValueError("Capture exceeds 8192 pixels. Focus on a smaller result.")
    element.screenshot(path=target, animations="disabled")


def browser(page, args, tree, env, log, target):
    host = "127.0.0.1"
    with socket.socket() as sock:
        sock.bind((host, 0))
        port = sock.getsockname()[1]
    env.update(PORT=str(port), HOST=host)
    command = [word.replace("{port}", str(port)) for word in args.command]
    origin = f"http://{host}:{port}"

    def local(route):
        if route.request.url.startswith(origin + "/"):
            route.continue_()
        else:
            route.abort()

    page.context.route("**/*", local)
    page.context.route_web_socket("**/*", lambda ws: ws.connect_to_server()
                                  if ws.url.startswith(f"ws://{host}:{port}/") else ws.close())
    with run(command, tree, env, log) as process:
        deadline = time.monotonic() + args.timeout
        while process.poll() is None:
            if time.monotonic() >= deadline:
                raise ValueError("The server did not start before the deadline.")
            try:
                with socket.create_connection((host, port), timeout=0.3):
                    break
            except OSError:
                time.sleep(0.05)
        else:
            raise ValueError(f"The server exited during startup (exit {process.returncode}).")
        response = page.goto(origin + args.path)
        if response is None or not response.ok or not page.url.startswith(origin + "/"):
            raise ValueError("Expected a successful response from the trial server.")
        for selector in args.click:
            page.locator(selector).click()
        capture(page.locator(args.selector), target)
        if not page.url.startswith(origin + "/"):
            raise ValueError("The page left the trial server.")
        if process.poll() is not None:
            raise ValueError("The server exited during capture.")


def main():
    parser = argparse.ArgumentParser(prog="before-after", description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("install", help="install Playwright's matching Chromium headless shell")
    for name in ("terminal", "browser"):
        mode = modes.add_parser(name)
        mode.add_argument("--before", help="base commit (default: first parent of --after)")
        mode.add_argument("--after", default="HEAD", help="candidate commit (default: HEAD)")
        mode.add_argument("--timeout", type=int, default=30, help="seconds per command or browser operation")
        if name == "browser":
            mode.add_argument("--path", default="/")
            mode.add_argument("--selector", default="body")
            mode.add_argument("--click", action="append", default=[])
        mode.add_argument("command", nargs=argparse.REMAINDER, help="-- command and arguments")
    args = parser.parse_args()
    if args.mode == "install":
        return subprocess.call([sys.executable, "-m", "playwright", "install",
                                "--no-remove", "--only-shell", "chromium"])
    if args.command[:1] == ["--"]:
        args.command.pop(0)
    if not args.command or args.timeout < 1:
        parser.error("give a positive timeout and a command after --")
    if args.mode == "browser" and not args.path.startswith("/"):
        parser.error("--path must start with /")

    def revision(ref):
        return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")

    after = revision(args.after)
    before = revision(args.before or after + "^")
    output = Path(tempfile.mkdtemp(prefix="before-after-"))
    statuses = []
    try:
        with sync_playwright() as playwright:
            chromium = playwright.chromium.launch()
            for side, commit in (("before", before), ("after", after)):
                with checkout(commit) as (tree, env):
                    env["CAPTURE_SIDE"] = side
                    log = output / (side + ".log")
                    target = output / (side + ".png")
                    page = chromium.new_page(viewport={"width": 1080, "height": 720},
                                             service_workers="block", reduced_motion="reduce")
                    page.set_default_timeout(args.timeout * 1000)
                    try:
                        if args.mode == "terminal":
                            statuses.append(terminal(page, args, tree, env, log, target))
                        else:
                            browser(page, args, tree, env, log, target)
                    finally:
                        page.context.close()
                    log.unlink()
            chromium.close()
    except BaseException:
        print(f"Private capture directory: {output}", file=sys.stderr)
        raise
    if filecmp.cmp(output / "before.png", output / "after.png", shallow=False):
        print(f"Identical PNGs in {output}. Omit the pair.")
    else:
        for label in ("Before", "After"):
            path = output / (label.lower() + ".png")
            print(f"![{label}](<{quote(str(path))}>)")
    if statuses:
        print(f"Exit: {statuses[0]} -> {statuses[1]}")
    return 0


def terminate(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    try:
        sys.exit(main())
    except (Error, OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"before-after: {error}")
