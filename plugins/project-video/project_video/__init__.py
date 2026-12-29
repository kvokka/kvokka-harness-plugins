"""Bring a HyperFrames film up to date: render the scenes whose picture changed, take the rest from the last film.

The film is DIR/film.mp4, and DIR/film.lock.json says what each part of it was rendered from. On any failure the exit
code is 1 and both stay as they were.
"""

import argparse
import fcntl
import hashlib
import html
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
from fractions import Fraction
from html.parser import HTMLParser
from itertools import accumulate, pairwise
from pathlib import Path
from posixpath import dirname, relpath
from urllib.parse import unquote

RENDER = ["--quality", "looks", "--strict", "--no-best-effort", "--quiet"]
WORKERS = min(4, os.cpu_count() or 1)  # an explicit number spares HyperFrames its trial frames
STREAM = (
    "codec_name profile level width height pix_fmt color_range color_space color_transfer color_primaries"
    " r_frame_rate time_base extradata_hash"
).split()
BROWSER_VARIABLES = ["HYPERFRAMES_BROWSER_PATH", "PRODUCER_HEADLESS_SHELL_PATH", "PUPPETEER_EXECUTABLE_PATH"]
SOUND_TAGS = {"audio", "hf-audio-group"}
WORD = """<!doctype html>
<body style="margin: 0; background: white">
  <div data-composition-id="word" data-width="320" data-height="180" data-start="0" data-duration="1">
    <p style="font: 40px sans-serif; color: black">Word</p>
  </div>
  <script>window.__timelines = { word: { duration: () => 1, seek() {}, pause() {}, time: () => 0, totalTime: () => 0 } };</script>
</body>
"""
STILL_ROOT = re.compile(r"\s*window\.__timelines\[[^]]+\]\s*=\s*gsap\.timeline\(\{\s*paused:\s*true\s*\}\);?\s*")


class Failure(Exception):
    """What went wrong, for the user."""


def expect(condition, message):
    if not condition:
        raise Failure(message)


def run(*command, timeout=300, **options):
    """The command's standard output. After a failure, a timeout or an interrupt nothing it started keeps running."""
    command = [str(part) for part in command]
    try:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, **options
        )
    except OSError as error:
        raise Failure(f"cannot run {command[0]}: {error.strerror}") from error
    try:
        out, err = process.communicate(timeout=timeout)
    except BaseException as error:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
        if isinstance(error, subprocess.TimeoutExpired):
            raise Failure(f"{' '.join(command)}: stopped after {timeout} s") from error
        raise
    expect(process.returncode == 0, f"{' '.join(command)}: exit code {process.returncode}\n{(out + err)[-4000:]}")
    return out


def digest(value):
    data = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


class Page(HTMLParser):
    """An HTML file, split into what draws its picture, the tags that make its sound and the scenes it mounts."""

    def __init__(self, text):
        super().__init__()
        self.root = {}  # attributes of the composition's root element
        self.picture, self.sound, self.scripts, self.facts = [], [], [], []
        self.hosts = []  # a scene's attributes, the offset of its tag and the tag
        self.apart = None  # the sound or scene tag that is open now
        self.lines = [0, *accumulate(len(line) + 1 for line in text.split("\n"))]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, pairs):
        attributes = dict(pairs)
        for variable in json.loads(attributes.get("data-composition-variables") or "[]"):
            if variable["id"].startswith("fact_"):
                self.facts.append(variable["id"])
        host = "data-composition-src" in attributes
        if tag in SOUND_TAGS or attributes.get("data-has-audio") == "true":
            self.sound.append([tag, attributes])
        if host:
            line, column = self.getpos()
            self.hosts.append((attributes, self.lines[line - 1] + column, self.get_starttag_text()))
        elif "data-composition-id" in attributes and not self.root:
            self.root = attributes
            attributes = {name: value for name, value in attributes.items() if name != "data-duration"}
        if host or tag in SOUND_TAGS:
            self.apart = tag
        else:
            self.draw([tag, attributes])

    def handle_endtag(self, tag):
        if tag == self.apart:
            self.apart = ""  # closed; the blank text up to the next tag goes with it
        else:
            self.draw(tag)

    def handle_data(self, data):
        if self.apart != "" or not data.isspace():
            self.draw([data])
        if self.lasttag == "script" and data.strip():
            self.scripts.append(data)

    def draw(self, item):
        self.picture.append(item)
        self.apart = self.apart or None

    def all_picture(self):
        return json.dumps([self.picture, [attributes for attributes, _, _ in self.hosts]], ensure_ascii=False)


def read_facts(home):
    """What the project's own script measured just now."""
    if not (home / "facts").exists():
        return {}
    printed = run(home / "facts", cwd=home)
    try:
        facts = json.loads(printed)
    except ValueError:
        facts = None
    expect(isinstance(facts, dict), f"./facts must print one JSON object, not:\n{printed[:400]}")
    for name, value in facts.items():
        expect(isinstance(value, (str, int, float)) and value != "", f"./facts has no value for {name}: {value!r}")
    return facts


def write_facts(home, facts):
    """Gives each scene the facts it declares, in the attribute where HyperFrames keeps the values of one scene."""
    for path in [home / "index.html", *sorted((home / "compositions").rglob("*.html"))]:
        text = path.read_text()
        for attributes, start, tag in reversed(Page(text).hosts):
            scene = attributes["data-composition-src"]
            old = json.loads(attributes.get("data-variable-values") or "{}")
            new = {name: value for name, value in old.items() if not name.startswith("fact_")}
            for name in Page((home / scene).read_text()).facts:
                fact = name.removeprefix("fact_")
                expect(fact in facts, f"{scene} shows {name}, but ./facts does not print {fact}")
                new[name] = facts[fact]
            if new != old:
                value = html.escape(json.dumps(new, ensure_ascii=False), quote=False).replace("'", "&#39;")
                own = f" data-variable-values='{value}'"
                if "data-variable-values" in attributes:
                    new_tag = re.sub(r"""\sdata-variable-values\s*=\s*("[^"]*"|'[^']*')""", lambda _: own, tag)
                else:
                    new_tag = re.sub(r"^<[\w-]+", lambda name: name[0] + own, tag)
                text = text[:start] + new_tag + text[start + len(tag) :]
        if text != path.read_text():
            path.write_text(text)


class Sources:
    """The files a scene can depend on, each with the text in which other files are named."""

    def __init__(self, home):
        self.pages, self.texts, self.digests = {}, {}, {}
        for folder, folders, names in os.walk(home):
            folders[:] = [name for name in folders if name[0] != "." and name not in ("node_modules", "boards", "renders")]
            for name in names:
                path = Path(folder, name)
                key = path.relative_to(home).as_posix()
                if path.suffix in ("", ".md") or key in ("index.html", "film.mp4", "film.lock.json"):
                    continue
                text = ""
                if path.suffix == ".html":
                    self.pages[key] = Page(path.read_text())
                    text = self.pages[key].all_picture()
                elif path.suffix in (".css", ".js", ".mjs", ".json", ".svg"):
                    text = path.read_text()
                self.texts[key] = unquote(text)
                self.digests[key] = digest(text or path.read_bytes())
        self.index = Page((home / "index.html").read_text())
        expect(not self.index.facts, "index.html declares facts. A fact belongs to the scene that shows it")
        expect(all("id" in attributes for attributes, _, _ in self.index.hosts), "a scene in index.html has no id")
        scenes = [attributes["data-composition-src"] for attributes, _, _ in self.index.hosts]
        sounds = {name for page in [self.index, *self.pages.values()] for name in self.named(page.sound)}
        named = sounds.union(*(self.used_by(scene) for scene in scenes))
        # What index.html names is on screen in every scene. So may be a file whose name appears nowhere in full.
        self.shared = set().union(*(self.used_by(name) for name in self.named(self.index.picture)))
        self.shared |= {
            name for name in self.texts if name not in named and name.split("/")[0] in ("compositions", "lib", "assets")
        }

    def named(self, value, folder=""):
        text = value if isinstance(value, str) else unquote(json.dumps(value, ensure_ascii=False))
        return {name for name in self.texts if name in text or relpath(name, folder or ".") in text}

    def used_by(self, name):
        """The file and all that it names, directly or through another file."""
        found, left = set(), {name}
        while left:
            name = left.pop()
            found.add(name)
            left |= self.named(self.texts[name], dirname(name)) - found
        return found

    def state(self, names):
        return [[name, self.digests[name]] for name in sorted(names)]


def plan(home, hyperframes):
    """The film's frame rate and its parts: name, first frame, end frame and key. Then the key of its sound, if any."""
    timeline = json.loads(run(*hyperframes, "timeline", home, "--json"))["timeline"]
    # Without one of these variables HyperFrames renders with the one browser build that its release downloads.
    browser = next(filter(None, map(os.environ.get, BROWSER_VARIABLES)), None)
    expect(
        browser or (sys.platform, platform.machine()) != ("linux", "aarch64"),
        "HyperFrames has no browser for Linux arm64: set HYPERFRAMES_BROWSER_PATH to a chrome-headless-shell or Chromium",
    )
    tools = [
        (home / "bun.lock").read_text(),
        # What is installed can differ from the lock.
        [[path.relative_to(home).as_posix(), digest(path.read_bytes())] for path in sorted(home.glob("node_modules/**/package.json"))],
        run(browser, "--version").strip() if browser else None,
        run("ffmpeg", "-version").splitlines()[0],
        RENDER,
    ]
    sources = Sources(home)
    fps = Fraction(sources.index.root.get("data-fps", "30"))

    def frame(seconds, what):
        exact = Fraction(seconds) * fps
        expect(abs(exact - round(exact)) < 0.01, f"{what} at {seconds} s falls between two frames")
        return round(exact)

    total = frame(timeline["duration"], "The film's end")
    clips = [
        {**row, "from": frame(row["absStart"], row["id"]), "to": min(total, frame(row["absEnd"], f"The end of {row['id']}"))}
        for track in timeline["tracks"]
        if track["kind"] != "audio"
        for row in track["rows"]
        if not row["nested"]
    ]
    hosts = {
        attributes["id"]: {name: value for name, value in attributes.items() if name not in ("data-start", "data-duration")}
        for attributes, _, _ in sources.index.hosts
    }
    everywhere = [tools, sources.index.picture, sources.state(sources.shared)]
    still = all(STILL_ROOT.fullmatch(script) for script in sources.index.scripts)
    parts = []
    # The film is cut wherever something enters or leaves, so each part has the same things on screen throughout.
    for start, end in pairwise(sorted({0, total} | {clip[edge] for clip in clips for edge in ("from", "to")})):
        shown = [clip for clip in clips if clip["from"] <= start and clip["to"] >= end]
        key = [everywhere, end - start, None if still else start]
        for clip in shown:
            files = sources.used_by(clip["src"]) if clip["id"] in hosts else ()
            key.append([hosts.get(clip["id"]), clip["duration"], start - clip["from"], sources.state(files)])
        parts.append(("+".join(clip["id"] for clip in shown) or "nothing", start, end, digest(key)))

    pages = [sources.index, *sources.pages.values()]
    tags = [page.sound for page in pages if page.sound]
    if not tags:
        return fps, parts, None
    values = "data-var-src" in json.dumps(tags)
    times = [
        {name: value for name, value in attributes.items() if values or name != "data-variable-values"}
        for page in pages
        for attributes, _, _ in page.hosts
    ]
    scripts = [text for page in pages for text in page.scripts] + [
        text for name, text in sources.texts.items() if name.endswith((".js", ".mjs"))
    ]
    fades = [text for text in scripts if "volume" in text]
    return fps, parts, digest([tools, total, times, tags, sources.state(sources.named(tags)), fades])


def expect_text(hyperframes, work):
    """Without a system font the browser leaves out all text, also in the fonts of the film, and the render succeeds.

    HyperFrames looks for this with fc-list alone, and a build machine may have no such program."""
    page = work / "word"
    page.mkdir(exist_ok=True)
    (page / "index.html").write_text(WORD)
    run(*hyperframes, "snapshot", page, "--at", 0, "--no-end", "-o", page, timeout=120)
    darkest = "format=gray,signalstats,metadata=print:key=lavfi.signalstats.YMIN:file=-"
    said = run("ffmpeg", "-v", "error", "-i", page / "frame-00-at-0s.png", "-vf", darkest, "-f", "null", "-")
    expect(int(said.split("YMIN=")[1]) < 128, "The browser draws no text, so the film would have none. Install a font on this system")


def probe(file, kind):
    streams = run("ffprobe", *"-v error -count_packets -show_data_hash sha256 -show_streams -of json".split(), file)
    return next((stream for stream in json.loads(streams)["streams"] if stream["codec_type"] == kind), {})


def ffmpeg(*arguments):
    run("ffmpeg", "-v", "error", "-y", *arguments)


def split(film, lock, work):
    """Cuts the last film back into the parts it was joined from. The copy is exact: each part starts with a keyframe."""
    ends = ",".join(map(str, accumulate(part["frames"] for part in lock["parts"])))
    cut = f"-c copy -f segment -segment_format mp4 -reset_timestamps 1 -segment_frames {ends}"
    ffmpeg("-i", film, "-map", "0:v", *cut.split(), work / "last-%d.mp4")
    for number, part in enumerate(lock["parts"]):
        (work / f"last-{number}.mp4").rename(work / f"{part['key']}.mp4")
    if lock["sound"]:
        ffmpeg("-i", film, "-map", "0:a", "-c", "copy", work / f"{lock['sound']}.mp4")


def update(home, facts_only):
    film, lock_file, work = home / "film.mp4", home / "film.lock.json", home / ".update"
    program = home / "node_modules/.bin/hyperframes"
    hyperframes = ["bun", "--bun", program]  # its first line asks for Node.js
    expect((home / "index.html").is_file(), f"{home} holds no index.html")
    if facts_only:
        return write_facts(home, read_facts(home))
    expect(program.exists() and (home / "bun.lock").exists(), f"HyperFrames is not installed: run bun install in {home}")
    guard = os.open(home, os.O_RDONLY)
    try:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as error:
        raise Failure(f"another update of {home} is running") from error

    write_facts(home, read_facts(home))
    fps, parts, sound = plan(home, hyperframes)
    lock = {
        "parts": [{"name": name, "frames": end - start, "key": key} for name, start, end, key in parts],
        "sound": sound,
    }
    last = json.loads(lock_file.read_text()) if lock_file.exists() else {}
    if film.exists() and last.pop("film", None) == digest(film.read_bytes()):
        if last == lock:
            shutil.rmtree(work, ignore_errors=True)
            return print("nothing changed")
        work.mkdir(exist_ok=True)
        split(film, last, work)
    else:
        work.mkdir(exist_ok=True)
        print("no last film that film.lock.json describes: every part is rendered")
    expect_text(hyperframes, work)

    def piece(name, key, kind, arguments, check):
        """The part's own file. It gets its name only after the check, so an interrupted update can go on from it."""
        file, raw, bare = work / f"{key}.mp4", work / "raw.mp4", work / "bare.mp4"
        kept = file.exists()
        if not kept:
            run(*hyperframes, "render", home, *RENDER, "--workers", WORKERS, *arguments, "-o", raw, timeout=3600)
            ffmpeg("-i", raw, "-map", f"0:{kind[0]}", "-c", "copy", bare)
            check(probe(bare, kind))
            bare.rename(file)
        print(f"{'kept' if kept else 'rendered'} {name}", flush=True)
        return file

    def frames(name, count):
        return lambda stream: expect(
            int(stream.get("nb_read_packets", 0)) == count,
            f"{name} has {stream.get('nb_read_packets', 0)} frames instead of {count}",
        )

    def lasts(stream):
        expect(abs(float(stream.get("duration", 0)) - total / fps) < 0.1, "The sound is not as long as the film")

    total = parts[-1][2]
    pictures = [
        piece(name, key, "video", ["--start", float(start / fps), "--end", float(end / fps)], frames(name, end - start))
        for name, start, end, key in parts
    ]
    # HyperFrames mixes the sound of the whole film. The lowest rate that ends on a frame makes that render cheap.
    rate = min(fps, (total / fps).denominator)
    track = piece("sound", sound, "audio", ["--fps", rate], lasts) if sound else None

    def shape(file):
        stream = probe(file, "video")
        return {name: stream.get(name) for name in STREAM}

    shapes = [shape(file) for file in pictures]
    for part, own in zip(parts, shapes):
        expect(own == shapes[0], f"{part[0]} and {parts[0][0]} have different video streams:\n{own}\n{shapes[0]}")
    joined, names = work / "joined.mp4", work / "parts.txt"
    names.write_text("".join(f"file '{file.name}'\n" for file in pictures))
    inputs = ["-f", "concat", "-i", names, *(["-i", track, "-map", "1:a"] if track else [])]
    ffmpeg(*inputs, "-map", "0:v", "-c", "copy", "-movflags", "+faststart", joined)
    stream = probe(joined, "video")
    frames("The film", total)(stream)
    expect(shape(joined) == shapes[0] and float(stream["start_time"]) == 0, "Joining the parts changed the video stream")
    expect(abs(float(stream["duration"]) - total / fps) < 0.5 / fps, f"The film lasts {stream['duration']} s")
    if track:
        lasts(probe(joined, "audio"))
    sheet = home / ".hyperframes/sheet"
    shutil.rmtree(sheet, ignore_errors=True)
    every = max(1, round(total / fps / 24))
    sheets = json.loads(run(*hyperframes, "measure", "frames", joined, "--every", every, "--out", sheet))["sheets"]

    lock["film"] = digest(joined.read_bytes())
    (work / "lock").write_text(json.dumps(lock, indent=2) + "\n")
    joined.replace(film)
    (work / "lock").replace(lock_file)
    shutil.rmtree(work)
    print(f"{film}: {total} frames, {float(total / fps):g} s\nnumbered frames: {' '.join(sheets)}")


def main():
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    parser = argparse.ArgumentParser(
        prog="project-video", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("home", metavar="DIR", nargs="?", default=".", type=Path, help="holds the film's index.html")
    parser.add_argument("--facts", action="store_true", help="only give the scenes their current facts, render nothing")
    arguments = parser.parse_args()
    # HyperFrames sends no usage data, asks for no update and leaves no process behind.
    os.environ |= {"DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1", "HYPERFRAMES_NO_WARM_CHECK": "1"}
    try:
        update(arguments.home.resolve(), arguments.facts)
    except (Failure, OSError, ValueError) as error:
        sys.exit(f"project-video: {error}")


if __name__ == "__main__":
    main()
