#!/usr/bin/env python3
"""Run the installed skill's command against a disposable repository."""

import os
import re
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from urllib.parse import unquote

CAPTURE = Path(__file__).resolve().parents[1] / "plugins/before-after/skills/before-after/scripts/before-after"


class BeforeAfter(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.repo = self.folder / "o" / "sample app"
        self.repo.mkdir(parents=True)
        self.env = dict(
            os.environ, TMPDIR=str(self.folder), GIT_CONFIG_GLOBAL=str(self.folder / ".gitconfig"),
            TRIAL_SECRET="synthetic",
        )
        self.git("init", "-q", "-b", "trial")
        for status, width in [(1, 120), (0, 180)]:
            (self.repo / "check.py").write_text(
                "import os\nfrom pathlib import Path\nPath('scratch').touch()\n"
                "if 'TRIAL_SECRET' in os.environ: raise SystemExit(44)\n"
                f"print('\\x1b[33mprivate output {status}\\x1b[0m')\nraise SystemExit({status})\n"
            )
            (self.repo / "index.html").write_text(
                """<button onclick="document.querySelector('#item').hidden=false">Show</button>"""
                f'<div hidden id="item" style="width:{width}px;height:60px">Item</div>'
            )
            self.git("add", "check.py", "index.html")
            self.git("-c", "user.name=Test", "-c", "user.email=t@example.org", "commit", "-qm", f"test: status {status}")
        (self.repo / "check.py").write_text("raise SystemExit(42)")
        self.git("add", "check.py")
        (self.repo / "check.py").write_text("raise SystemExit(43)")
        self.trees = self.git("worktree", "list", "--porcelain")

    def capture(self, *args):
        result = subprocess.run(
            [CAPTURE, *args], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60
        )
        self.assertEqual(self.git("worktree", "list", "--porcelain"), self.trees)
        self.assertEqual(self.git("show", ":check.py"), "raise SystemExit(42)")
        self.assertEqual((self.repo / "check.py").read_text(), "raise SystemExit(43)")
        self.assertFalse((self.repo / "scratch").exists())
        return result

    def pair(self, result, *status):
        self.assertEqual(result.returncode, 0, result.stderr)
        before, after, *rest = result.stdout.splitlines()
        self.assertEqual(rest, list(status))
        images = []
        for label, line in [("Before", before), ("After", after)]:
            match = re.fullmatch(rf"!\[{label}\]\(<(.+)>\)", line)
            self.assertIsNotNone(match, line)
            path = unquote(match[1])
            self.assertTrue(Path(path).is_relative_to(self.folder))
            data = Path(path).read_bytes()
            self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
            images.append(data)
        self.assertNotEqual(*images)
        return images

    def test_terminal_returns_paths_and_status_even_on_command_failure(self):
        result = self.capture("terminal", "--", "python3", "check.py")
        self.pair(result, "Exit: 1 -> 0")
        self.assertNotIn("private output", result.stderr)

    def test_browser_clicks_then_crops_in_requested_revision_order(self):
        result = self.capture(
            "browser", "--before", "HEAD", "--after", "HEAD^", "--path", "/index.html",
            "--click", "button", "--selector", "#item", "--",
            "python3", "-m", "http.server", "{port}", "--bind", "127.0.0.1",
        )
        before, after = self.pair(result)
        self.assertEqual(struct.unpack_from(">II", before, 16), (180, 60))
        self.assertEqual(struct.unpack_from(">II", after, 16), (120, 60))

    def test_identical_output_reports_no_difference_without_embedding_duplicates(self):
        result = self.capture("terminal", "--", "python3", "-c", "print(123)")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Identical PNGs", result.stdout)
        self.assertNotIn("![", result.stdout)
        self.assertIn("Exit: 0 -> 0", result.stdout)

    def test_timeout_removes_the_worktree_and_returns_no_pair(self):
        result = self.capture("terminal", "--timeout", "1", "--", "python3", "-c", "import time; time.sleep(30)")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("![Before]", result.stdout)
        self.assertRegex(result.stderr.lower(), "timeout|timed out")

    def test_copies_of_the_script_share_one_cached_environment(self):
        cache = self.folder / "uv"
        environments = []
        for copy in ("one", "two"):
            scripts = self.folder / copy
            shutil.copytree(CAPTURE.parent, scripts)
            subprocess.run([scripts / CAPTURE.name, "--help"], cwd=self.repo, env=self.env | {"UV_CACHE_DIR": str(cache)},
                           check=True, capture_output=True, timeout=20)
            environments.append(sorted(cache.glob("environments-v*/*/*")))
        self.assertTrue(environments[0])
        self.assertEqual(*environments)

    def test_a_ready_environment_starts_without_the_package_index(self):
        self.assertEqual(self.capture("--help").returncode, 0)
        # uv refuses like this when its index cache is stale and the index is out of reach.
        uv = self.folder / "bin" / "uv"
        uv.parent.mkdir()
        uv.write_text(f"""#!/bin/sh
case " $* " in *" --offline "*) exec '{shutil.which("uv")}' "$@" ;; esac
echo 'error: Failed to fetch: https://pypi.org/simple/playwright/' >&2
exit 2
""")
        uv.chmod(0o755)
        self.env["PATH"] = f"{uv.parent}:{self.env['PATH']}"
        result = self.capture("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("usage: before-after", result.stdout)


if __name__ == "__main__":
    unittest.main()
