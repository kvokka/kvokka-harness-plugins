#!/usr/bin/env python3
"""Exercise the installed skill from a project with no plugins or network."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Guides(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.plugin = self.home / ".claude/plugins/cache/sample/project-video/1"
        shutil.copytree(ROOT / "plugins/project-video", self.plugin)
        self.repo = self.home / "o/movie"
        self.repo.mkdir(parents=True)
        self.env = dict(HOME=str(self.home), PATH=os.environ["PATH"], GIT_ALLOW_PROTOCOL="file",
                        HYPERFRAMES_BROWSER_PATH="/bin/echo")
        self.git("init", "-qb", "main")
        self.git("config", "uploadpack.allowFilter", "true")
        self.git("config", "--global", f"url.{self.repo.as_uri()}.insteadOf", "https://github.com/heygen-com/hyperframes.git")
        files = ["hyperframes/references/story.md", "hyperframes/assets/card.png", "media-use/scripts/example.js"]
        files += [f"{name}/SKILL.md" for name in ("hyperframes", "hyperframes-cli", "media-use", "hyperframes-registry")]
        for name in files:
            path = self.repo / "skills" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        self.git("add", ".")
        self.git("-c", "user.name=Sample", "-c", "user.email=a@example.invalid", "commit", "-qm", "guides")
        self.sha = self.git("rev-parse", "HEAD")
        version = json.loads((self.plugin / "skills/project-video/starter/package.json").read_text())["dependencies"]["hyperframes"]
        self.git("tag", f"v{version}")
        self.pin = self.plugin / "pyproject.toml"
        original = tomllib.loads(self.pin.read_text())["tool"]["project-video"]["hyperframes"]["sha"]
        self.pin.write_text(self.pin.read_text().replace(original, self.sha))

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True, timeout=3).strip()

    def prepare(self, **env):
        return subprocess.run([sys.executable, "-B", self.plugin / "prepare.py"], cwd="/", env=self.env | env,
                              capture_output=True, text=True, timeout=8)

    def test_only_one_public_skill_and_no_dependency(self):
        self.assertNotIn("dependencies", json.loads((self.plugin / ".claude-plugin/plugin.json").read_text()))
        self.assertEqual(list(self.plugin.rglob("SKILL.md")), [self.plugin / "skills/project-video/SKILL.md"])
        self.assertIn("prepare.py", (self.plugin / "skills/project-video/SKILL.md").read_text())

    def test_parallel_first_use_reuse_and_damage(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.prepare(), range(2)))
        for result in results:
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(results[0].stdout, results[1].stdout)
        main = Path(results[0].stdout.strip())
        self.assertTrue(main.is_relative_to(self.home / ".cache/project-video" / self.sha))
        self.assertEqual(main.read_text(), "hyperframes/SKILL.md")
        for file in ("hyperframes/references/story.md", "hyperframes/assets/card.png", "media-use/scripts/example.js",
                     "hyperframes-cli/SKILL.md", "hyperframes-registry/SKILL.md"):
            self.assertEqual((main.parents[1] / file).read_text(), file)
        offline = self.prepare(GIT_ALLOW_PROTOCOL="")
        self.assertEqual(offline.returncode, 0, offline.stderr)
        self.assertEqual(offline.stdout, results[0].stdout)
        (main.parent / "references/story.md").unlink()
        failed = self.prepare(GIT_ALLOW_PROTOCOL="")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("cache", failed.stderr)
        self.assertEqual(failed.stdout, "")

    def test_unavailable_source_leaves_no_guides(self):
        failed = self.prepare(GIT_ALLOW_PROTOCOL="")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("Check GitHub access", failed.stderr)
        self.assertEqual(failed.stdout, "")
        self.assertFalse(list((self.home / ".cache").rglob("SKILL.md")))
        self.assertEqual(self.prepare().returncode, 0)

    def test_refuse_wrong_tag_and_retry(self):
        good = self.pin.read_text()
        self.pin.write_text(good.replace(self.sha, "0" * 40))
        result = self.prepare()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("commit", result.stderr)
        self.assertFalse(list((self.home / ".cache").rglob("SKILL.md")))
        self.pin.write_text(good)
        self.assertEqual(self.prepare().returncode, 0)

    def test_check_tools_and_browser_before_download(self):
        for env, tool in [({"PATH": "/missing"}, "bun"), ({"HYPERFRAMES_BROWSER_PATH": "/missing"}, "/missing")]:
            result = self.prepare(**env)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(tool, result.stderr)
            self.assertFalse((self.home / ".cache/project-video").exists())


if __name__ == "__main__":
    unittest.main()
