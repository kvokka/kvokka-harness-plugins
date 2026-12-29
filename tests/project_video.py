#!/usr/bin/env python3
"""Update a tiny film made from the plugin's starter: 320x180, 10 frames a second, a second or two for each scene."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins/project-video"
STARTER = PLUGIN / "skills/project-video/starter"
SOUND = '<audio id="name-tick" src="assets/tick.wav" data-start="0.2" data-volume="1"></audio>'


def run(*command, **options):
    return subprocess.run([str(part) for part in command], capture_output=True, text=True, timeout=120, **options)


def output(*command, **options):
    result = run(*command, **options)
    if result.returncode:
        raise AssertionError(f"{command}: {result.returncode}\n{result.stdout}{result.stderr}")
    return result.stdout


def packets(film, start, end):
    """The encoded frames of one stretch of the film, each as a hash."""
    lines = output("ffmpeg", "-v", "error", "-i", film, "-map", "0:v", "-c", "copy", "-f", "framehash", "-").splitlines()
    return [line.split(",")[-1] for line in lines if line[0] != "#"][start:end]


class Pins(unittest.TestCase):
    def test_the_starter_and_the_skills_are_one_hyperframes_release(self):
        version = json.loads((STARTER / "package.json").read_text())["dependencies"]["hyperframes"]
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())["plugins"]
        source = next(plugin for plugin in market if plugin["name"] == "hyperframes")["source"]
        self.assertEqual(source["ref"], f"v{version}")
        self.assertEqual(output("git", "ls-remote", source["url"], f"refs/tags/v{version}").split()[0], source["sha"])
        self.assertIn(f'"hyperframes": ["hyperframes@{version}"', (STARTER / "bun.lock").read_text())
        pins = re.findall(r"v\d+\.\d+\.\d+", (PLUGIN / "README.md").read_text())
        self.assertEqual(set(pins), {f"v{version}"})


class Update(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.tmp = Path(folder.name).resolve()
        cls.env = {**os.environ, "HYPERFRAMES_RENDER_LOCK": "off", "UV_TOOL_DIR": str(cls.tmp / "tools"), "UV_TOOL_BIN_DIR": str(cls.tmp / "bin")}
        output("uv", "tool", "install", "--quiet", "--reinstall", PLUGIN, env=cls.env)
        cls.base = cls.tmp / "base"
        shutil.copytree(STARTER, cls.base)
        output("bun", "ci", cwd=cls.base)
        for path in [cls.base / "index.html", *cls.base.glob("lib/*.css"), *cls.base.glob("compositions/*.html")]:
            text = re.sub(r"(-?[\d.]+)px", lambda size: f"{float(size[1]) / 6:g}px", path.read_text())
            text = re.sub(r'(-(?:width|height)=")(\d+)', lambda size: f"{size[1]}{int(size[2]) // 6}", text)
            text = re.sub(r"\b(width=)1920(, height=)1080", r"\g<1>320\g<2>180", text)
            text = text.replace('data-fps="30"', 'data-fps="10"').replace('data-duration="5"', 'data-duration="1"')
            text = text.replace('data-duration="10"', 'data-duration="2"')
            text = text.replace("}, 4.45);", "}, 0.5);").replace("}, 4.4);", "}, 0.5);")
            path.write_text(text)
        cls.replace(cls.base, "compositions/name.html", '<p id="name-title"', f'{SOUND}\n    <p id="name-title"')
        (cls.base / "assets").mkdir()
        output("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=880:d=0.2", cls.base / "assets/tick.wav")
        (cls.base / "facts").write_text("#!/bin/sh\ncat data.json\n")
        cls.write_data(cls.base, name="tiny", files=26, hidden=1)
        first = cls.start(cls.base)
        assert first.returncode == 0, first.stdout + first.stderr
        assert cls.rendered(first) == ["name", "size", "sound"], first.stdout

    @classmethod
    def start(cls, home, *options):
        return run(cls.tmp / "bin/project-video", home, *options, cwd="/", env=cls.env)

    @staticmethod
    def write_data(home, **data):
        (home / "data.json").write_text(json.dumps(data))

    @staticmethod
    def replace(home, name, old, new):
        text = (home / name).read_text()
        assert old in text, f"{name} has no {old}"
        (home / name).write_text(text.replace(old, new))

    @staticmethod
    def rendered(result):
        return [line.split(" ", 1)[1] for line in result.stdout.splitlines() if line.startswith("rendered ")]

    def setUp(self):
        """A fresh clone: the sources, the last film and its lock, and nothing that an earlier update left behind."""
        self.home = self.tmp / self.id()
        ignored = shutil.ignore_patterns(".hyperframes", ".update", "node_modules")
        shutil.copytree(self.base, self.home, ignore=ignored)
        shutil.copytree(self.base / "node_modules", self.home / "node_modules", copy_function=os.link, symlinks=True)
        self.addCleanup(shutil.rmtree, self.home)
        self.film, self.lock = self.home / "film.mp4", self.home / "film.lock.json"

    def update(self, *rendered):
        result = self.start(self.home)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.rendered(result), list(rendered), result.stdout)
        self.assertFalse((self.home / ".update").exists())

    def wrap(self, after):
        """Let a shell script change what HyperFrames wrote."""
        real = self.home / "node_modules/.bin/hyperframes"
        script = f'bun --bun "{real.resolve()}" "$@"\n{after}'
        real.unlink()
        real.write_text(
            f'const run = Bun.spawnSync(["sh", "-euc", {json.dumps(script)}, "sh", ...process.argv.slice(2)], '
            '{ stdout: "inherit", stderr: "inherit" });\nprocess.exit(run.exitCode);\n'
        )

    def refuse(self, message):
        before = self.film.read_bytes(), self.lock.read_bytes()
        result = self.start(self.home)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(message, result.stderr)
        self.assertEqual((self.film.read_bytes(), self.lock.read_bytes()), before)

    def test_a_number_renders_only_the_scene_that_shows_it(self):
        old = packets(self.film, 0, 20)
        self.write_data(self.home, name="tiny", files=26, hidden=2)
        self.update()
        self.write_data(self.home, name="tiny", files=27, hidden=2)
        self.update("size")
        new = packets(self.film, 0, 20)
        self.assertEqual(new[:10], old[:10])
        self.assertNotEqual(new[10:], old[10:])
        self.update()

    def test_edits_end_in_the_film_that_a_clean_render_gives(self):
        self.write_data(self.home, name="tiny", files=1234, hidden=1)
        self.replace(self.home, "compositions/name.html", "One command", "One change")
        self.update("name", "size")
        self.replace(self.home, "compositions/name.html", 'data-volume="1"', 'data-volume="0.5"')
        self.update("sound")
        self.replace(self.home, "index.html", 'data-start="0"\n        data-duration="1"', 'data-start="0"\n        data-duration="1.5"')
        self.replace(self.home, "index.html", 'data-duration="2"', 'data-duration="2.5"')
        self.update("name", "sound")
        edited = self.film.rename(self.home / "edited.mp4")
        self.update("name", "size", "sound")
        scores = run("ffmpeg", "-i", edited, "-i", self.film, "-lavfi", "psnr=stats_file=-", "-f", "null", "-").stdout
        worst = min(float(line.split("psnr_avg:")[1].split()[0]) for line in scores.splitlines())
        self.assertEqual(len(scores.splitlines()), 25)
        self.assertGreater(worst, 40)

    def test_facts_alone_fill_the_scenes_and_render_nothing(self):
        self.write_data(self.home, name="it's <new>", files=27)
        self.replace(self.home, "index.html", "<body>", "<body><!-- one line\u2028for HTML -->")
        before = self.film.read_bytes(), self.lock.read_bytes()
        result = self.start(self.home, "--facts")
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        self.assertEqual((self.film.read_bytes(), self.lock.read_bytes()), before)
        self.assertIn("""data-variable-values='{"fact_name": "it&#39;s &lt;new&gt;"}'""", (self.home / "index.html").read_text())
        self.update("name", "size")

    def test_another_installed_package_renders_every_scene(self):
        package = self.home / "node_modules/gsap/package.json"
        text = package.read_text()
        package.unlink()  # the other films of this test share the file
        package.write_text(text.replace('"version": "', '"version": "9'))
        self.update("name", "size", "sound")

    def test_a_shared_colour_renders_every_scene(self):
        self.replace(self.home, "lib/film.css", "--ink: #221f52", "--ink: #1f5222")
        self.update("name", "size")

    def test_overlapping_scenes_are_cut_at_each_edge(self):
        self.replace(self.home, "index.html", 'data-start="name"', 'data-start="0.7"')
        self.replace(self.home, "index.html", 'data-duration="2"', 'data-duration="1.7"')
        self.update("name", "name+size", "size", "sound")
        self.write_data(self.home, name="tiny", files=27, hidden=1)
        self.update("name+size", "size")

    def test_facts_that_cannot_be_collected_stop_the_update(self):
        for data, message in [
            ({"name": "tiny", "files": None}, "no value for files"),
            ({"name": "tiny"}, "does not print files"),
        ]:
            self.write_data(self.home, **data)
            self.refuse(message)
        for script, message in [("echo oops", "must print one JSON object"), ("echo 'no network' >&2; exit 3", "no network")]:
            (self.home / "facts").write_text(f"#!/bin/sh\n{script}\n")
            self.refuse(message)

    def test_a_render_that_does_not_fit_is_refused(self):
        self.write_data(self.home, name="tiny", files=27, hidden=1)
        real = self.home / "node_modules/.bin/hyperframes"
        link = real.readlink()
        for change, message in [
            ("-frames:v 9 -c copy", "size has 9 frames instead of 10"),
            ("-c:v libx264 -profile:v main -pix_fmt yuv420p", "different video streams"),
        ]:
            real.unlink()
            real.symlink_to(link)
            self.wrap(
                '[ "$1" = render ] || exit 0\nfor out; do :; done\n'
                f'ffmpeg -v error -y -i "$out" {change} "$out.mp4"\nmv "$out.mp4" "$out"\n'
            )
            self.refuse(message)

    @unittest.skipUnless(sys.platform == "linux", "other systems find their fonts without fontconfig")
    def test_a_browser_that_draws_no_text_is_refused(self):
        self.write_data(self.home, name="tiny", files=27, hidden=1)
        settings = self.home / "fonts.conf"
        settings.write_text("<fontconfig></fontconfig>")
        with mock.patch.dict(self.env, FONTCONFIG_FILE=str(settings)):
            self.refuse("No fonts installed")
        # Without fc-list HyperFrames doesn't notice, and some browsers draw a picture without text.
        self.wrap(
            '[ "$1" = snapshot ] || exit 0\nfor out; do :; done\n'
            'ffmpeg -v error -y -f lavfi -i color=white:s=320x180 -frames:v 1 "$out/frame-00-at-0s.png"\n'
        )
        self.refuse("draws no text")


if __name__ == "__main__":
    unittest.main()
