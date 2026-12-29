#!/usr/bin/env python3
"""Build and publish a small site through the real command, with doubles for Bun, FFmpeg, mise, Wrangler and the site."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/project-video"
SITE = 'name = "shop"\naddress = "{address}"\nvideos = {videos}\n'
FILM = '[introduction]\ntitle = "Why"\npage = "docs/introduction.md"\nposter = 3.0\n'
# The update replaces the film and its lock, unless the test makes it fail. The build writes the first page.
BUN = r"""#!/bin/sh
case "$*" in
  --bun*) shift; exec "$@" ;;
  ci*) if grep -q wrangler package.json 2>/dev/null; then
      mkdir -p node_modules/.bin
      printf '#!/bin/sh\necho "$CLOUDFLARE_API_TOKEN $@" > "$SEEN.wrangler"\nfor last; do :; done\ncp "$last" "$SEEN.config"\n' > node_modules/.bin/wrangler
      chmod +x node_modules/.bin/wrangler
    fi ;;
  *update)
    ls > "$SEEN"
    env | grep -cE 'CF_ACCESS|CLOUDFLARE|CF_API' > "$SEEN.secrets"
    [ -z "$FAIL" ] || exit 1
    echo new > film.mp4
    echo new-lock > film.lock.json ;;
  *build)
    mkdir -p .vitepress/dist
    echo "$DOCS_URL" > .vitepress/dist/index.html ;;
esac
"""
# It says where the search for configuration files has to stop.
MISE = '#!/bin/sh\n[ "$3" = bin-paths ] || echo "$2 $MISE_CEILING_PATHS ${MISE_GLOBAL_CONFIG_FILE##*.} ${MISE_HUGO_VERSION:-none}" >> "$SEEN.mise"\n'
FFMPEG = '#!/bin/sh\nfor last; do :; done\necho frame > "$last"\n'


class Site(SimpleHTTPRequestHandler):
    """The published site. With a secret it acts like Cloudflare Access and sends strangers to a login page."""

    secret = None

    def do_GET(self):
        if self.secret and self.headers["CF-Access-Client-Secret"] != self.secret and self.path != "/login":
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
        else:
            super().do_GET()

    def log_message(self, *_):
        pass


class Build(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.project, self.public = self.base / "project", self.base / "site"
        for name, script in (("bun", BUN), ("ffmpeg", FFMPEG), ("mise", MISE)):
            self.write(f"bin/{name}", script)
            (self.base / "bin" / name).chmod(0o755)
        self.public.mkdir()
        self.handler = type("Handler", (Site,), {})
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(self.handler, directory=self.public))
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Thread(target=server.serve_forever, daemon=True).start()
        self.address = f"http://127.0.0.1:{server.server_port}"
        self.seen = self.base / "seen"
        self.write("project/docs/site.toml", SITE.format(address=self.address, videos="true"))
        self.write("project/docs/package.json", "{}")
        self.write("project/docs/introduction.md", '<video src="/videos/introduction.mp4">')
        self.write("project/video/registry.toml", FILM)
        self.write("project/video/introduction/index.html", "")

    def write(self, name, text):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def publish(self):
        self.write("site/videos/introduction.mp4", "old")
        self.write("site/videos/introduction.lock.json", "old-lock")
        self.write("site/login", "a login page")

    def site(self, command="build", status=0, branch="main", **env):
        env = {
            "PATH": f"{self.base / 'bin'}:/usr/bin:/bin", "HOME": str(self.base), "PYTHONPATH": str(PLUGIN), "SEEN": str(self.seen),
            "HYPERFRAMES_BROWSER_PATH": "/unused", "CLOUDFLARE_API_TOKEN": "synthetic-api", **({"WORKERS_CI_BRANCH": branch} if branch else {}), **env,
        }
        command = [sys.executable, "-B", "-m", "project_video.site", command]
        result = subprocess.run(command, cwd=self.project, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20)
        self.assertEqual(result.returncode, status, result.stdout)
        self.assertNotIn("synthetic", result.stdout)
        return result.stdout

    def started_from(self):
        return {"film.mp4", "film.lock.json"} & set(self.seen.read_text().split())

    def test_a_build_starts_from_the_published_film(self):
        self.publish()
        self.site()
        self.assertEqual(self.started_from(), {"film.mp4", "film.lock.json"})
        published = {path.name: path.read_text() for path in (self.project / "docs/public/videos").iterdir()}
        self.assertEqual(published, {"introduction.mp4": "new\n", "introduction.lock.json": "new-lock\n", "introduction.jpg": "frame\n"})
        self.assertEqual((self.project / "docs/.vitepress/dist/index.html").read_text(), self.address + "\n")

    def test_a_first_build_renders_every_scene_and_says_so(self):
        self.write("site/videos/introduction.mp4", "a film without its lock")
        self.assertIn("Every scene is rendered", self.site())
        self.assertEqual(self.started_from(), set())

    def test_only_the_host_takes_the_published_film(self):
        self.publish()
        self.handler.secret = "synthetic-secret"
        self.site(branch=None)
        self.assertEqual(self.started_from(), set())

    def test_github_takes_the_published_film_too(self):
        self.publish()
        self.site(branch=None, GITHUB_ACTIONS="true")
        self.assertEqual(self.started_from(), {"film.mp4", "film.lock.json"})

    def test_a_token_opens_a_closed_site_and_no_other_program_sees_it(self):
        self.publish()
        self.handler.secret = "synthetic-secret"
        self.site(CF_ACCESS_CLIENT_ID="synthetic-id", CF_ACCESS_CLIENT_SECRET="synthetic-secret")
        self.assertEqual(self.started_from(), {"film.mp4", "film.lock.json"})
        self.assertEqual(self.seen.with_name("seen.secrets").read_text(), "0\n")

    def test_a_closed_site_that_refuses_the_token_fails_the_build(self):
        self.publish()
        self.handler.secret = "synthetic-secret"
        for token in ({}, {"CF_ACCESS_CLIENT_ID": "synthetic-id", "CF_ACCESS_CLIENT_SECRET": "synthetic-wrong"}):
            with self.subTest(token=bool(token)):
                self.assertIn("Set CF_ACCESS_CLIENT_ID and CF_ACCESS_CLIENT_SECRET", self.site(status=1, **token))
                self.assertFalse(self.seen.exists())
        self.assertIn("set both", self.site(status=1, CF_ACCESS_CLIENT_ID="synthetic-id"))

    def test_the_tools_of_the_host_stay_out(self):
        self.site("pages", MISE_HUGO_VERSION="0.1")
        folder, ceiling, *rest = self.seen.with_name("seen.mise").read_text().split()
        self.assertEqual([folder, ceiling.split(":")[0], *rest], [str(self.project), str(self.project.parent), "toml", "none"])

    def test_a_failed_update_leaves_nothing_to_publish(self):
        self.site(status=1, FAIL="1")
        self.assertFalse((self.project / "docs/public").exists() or (self.project / "docs/.vitepress").exists())

    def test_deploy_and_preview_publish_the_built_files(self):
        self.assertIn("Run the build first", self.site("deploy", status=1))
        self.site()
        for command, branch, arguments in (("deploy", "main", "deploy"), ("preview", "preview", "preview --name preview")):
            with self.subTest(command=command):
                self.site(command, branch=branch)
                self.assertIn(f"synthetic-api {arguments} --config", self.seen.with_name("seen.wrangler").read_text())
                config = json.loads(self.seen.with_name("seen.config").read_text())
                self.assertEqual([config["name"], config["assets"]["directory"]], ["shop", str(self.project / "docs/.vitepress/dist")])
                self.assertTrue(Path(config["main"]).is_file())

    def test_a_preview_is_built_when_somebody_asks(self):
        asked = []

        class Hook(BaseHTTPRequestHandler):
            def do_POST(hook):
                pushed = git("--git-dir", self.base / "origin.git", "rev-parse", "preview")
                asked.append((hook.path, pushed))
                hook.send_response(400 if "refuse" in hook.path else 200)
                hook.end_headers()
                hook.wfile.write(f"previews are off for {hook.path}".encode())

            def log_message(self, *_):
                pass

        def git(*arguments):
            command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *map(str, arguments)]
            env = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
            return subprocess.run(command, cwd=self.project, env=env, check=True, text=True, capture_output=True).stdout.strip()

        server = ThreadingHTTPServer(("127.0.0.1", 0), Hook)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}"
        self.write("project/page.md", "one")
        git("init", "-q", "--bare", self.base / "origin.git")
        for command in (("init", "-q"), ("remote", "add", "origin", self.base / "origin.git"), ("add", "page.md"), ("commit", "-qm", "one")):
            git(*command)
        for hook in ({}, {"DOCS_PREVIEW_HOOK": "https://example.com/synthetic-hook"}):
            self.assertIn("set DOCS_PREVIEW_HOOK", self.site("request", status=1, branch=None, **hook))
        self.assertEqual((asked, git("ls-remote", "origin")), ([], ""))
        self.assertIn(git("rev-parse", "--short", "HEAD"), self.site("request", branch=None, DOCS_PREVIEW_HOOK=f"{address}/synthetic-hook"))
        # The next preview replaces this one, also when its commit doesn't build on it.
        git("commit", "-q", "--amend", "-m", "two")
        said = self.site("request", status=1, branch=None, DOCS_PREVIEW_HOOK=f"{address}/synthetic-refuse")
        self.assertIn("previews are off", said)
        self.assertEqual([path for path, _ in asked], ["/synthetic-hook", "/synthetic-refuse"])
        self.assertEqual(asked[1][1], git("rev-parse", "HEAD"))

    def test_other_branches_do_nothing(self):
        for command in ("build", "preview"):
            self.assertIn("nothing to do for the branch feat/x", self.site(command, branch="feat/x"))
        self.assertFalse(self.seen.exists() or (self.project / "docs/.vitepress").exists())

    def test_the_settings_turn_the_films_off(self):
        self.write("project/docs/site.toml", SITE.format(address=self.address, videos="false"))
        self.assertIn("turns the videos off", self.site())
        self.assertFalse(self.seen.exists())
        self.assertTrue((self.project / "docs/.vitepress/dist/index.html").exists())

    def test_settings_that_cannot_work_are_named(self):
        good = SITE.format(address=self.address, videos="true")
        for text in (good + "color = 1\n", good.replace("true", '"yes"'), good.replace(self.address, "http://docs.example.com")):
            with self.subTest(text=text):
                self.write("project/docs/site.toml", text)
                self.assertIn("docs/site.toml", self.site(status=1))

    def test_the_registry_the_directories_and_the_pages_agree(self):
        self.write("project/video/stray/index.html", "")
        self.write("project/video/registry.toml", FILM + '[missing]\ntitle = "x"\npage = "docs/none.md"\nposter = 1.0\n')
        said = self.site(status=1)
        for problem in ("stray: not in video/registry.toml", "missing: docs/none.md doesn't show", "missing: video/missing/index.html is missing"):
            self.assertIn(problem, said)
        self.write("project/video/registry.toml", FILM)
        (self.project / "video/stray/index.html").unlink()
        pin = "uvx --from git+https://github.com/kvokka/kvokka-harness-plugins@{}#subdirectory=plugins/project-video"
        self.write("project/docs/site.sh", pin.format("a" * 40))
        self.write("project/video/introduction/package.json", pin.format("b" * 40))
        self.assertIn("name different commits of the plugin", self.site(status=1))
        self.write("project/video/introduction/package.json", pin.format("a" * 40))
        self.site()
        self.seen.unlink()
        self.write("project/video/registry.toml", FILM + "sound = true\n")
        self.assertIn("[introduction] must hold title", self.site(status=1))
        self.assertFalse(self.seen.exists())


class Worker(unittest.TestCase):
    def test_a_film_comes_whole_or_in_the_asked_part(self):
        script = """
          const { default: worker } = await import(process.argv[1]);
          const env = { ASSETS: { fetch: async () => new Response("0123456789", { headers: { "Content-Type": "video/mp4" } }) } };
          for (const range of [null, "bytes=0-1", "bytes=4-", "bytes=-3", "bytes=8-99", "bytes=10-", "bytes=-", "lines=1-2"]) {
            const answer = await worker.fetch(new Request("https://docs.example.com/videos/a.mp4", { headers: range ? { Range: range } : {} }), env);
            console.log(answer.status, answer.headers.get("Content-Range"), await answer.text());
          }"""
        worker = PLUGIN / "project_video/host/worker.js"
        said = subprocess.run(["bun", "-e", script, worker], capture_output=True, text=True, timeout=20)
        self.assertEqual(said.stdout.splitlines(), [
            "200 null 0123456789", "206 bytes 0-1/10 01", "206 bytes 4-9/10 456789", "206 bytes 7-9/10 789", "206 bytes 8-9/10 89",
            "416 bytes */10 ", "200 null 0123456789", "200 null 0123456789",
        ], said.stderr)


if __name__ == "__main__":
    unittest.main()
