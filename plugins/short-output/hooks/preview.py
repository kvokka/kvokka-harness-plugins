"""Read a log to EOF. Keep a byte-exact private file only for long streams."""

import os
import re
import sys
import tempfile

# Claude's minimum bashOutputMaxChars is 4000. Count bytes so both clients can stream input.
LIMIT = 4000
EDGE = LIMIT // 5
CHUNK = 65536
DIAGNOSTIC = re.compile(rb"error|exception|fatal|fail(?:ed|ure)?\b|panic|denied|traceback", re.IGNORECASE)


def excerpt(log, start, size):
    log.seek(size - EDGE)
    tail = log.read()
    log.seek(EDGE)
    first = last = b""
    while log.tell() < size - EDGE:
        line = log.readline(min(CHUNK, size - EDGE - log.tell()))
        if not line:
            raise OSError("incomplete log")
        if match := DIAGNOSTIC.search(line):
            offset = max(match.start() - EDGE // 4, 0)
            last = line[offset:offset + EDGE // 2].strip()
            if not first:
                first = last

    parts = [start[:EDGE], first, last if first != last else b"", tail]
    text = "\n…\n".join(part.decode(errors="replace") for part in parts if part)
    return f"{text}\n[truncated, {size} bytes] Full output: {log.name}\n".encode()


def preview(source):
    start = source.read(LIMIT + 1)
    if len(start) <= LIMIT:
        yield start
        return

    # Do not abandon a running producer or report a partial file on a failed write.
    chunk = start
    saved = 0
    path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="short-output-", dir=os.getenv("TMPDIR"), delete=False) as log:
            path = log.name
            while chunk:
                log.write(chunk)
                log.flush()
                saved += len(chunk)
                chunk = source.read(CHUNK)
            result = excerpt(log, start, saved)
    except OSError as error:
        print(f"short-output: cannot save full log ({error.strerror or 'I/O error'}). Passing through.", file=sys.stderr)
        if path:
            with open(path, "rb") as log:
                os.unlink(path)
                while saved:
                    block = log.read(min(saved, CHUNK))
                    if not block:
                        raise OSError("incomplete log")
                    yield block
                    saved -= len(block)
        yield chunk
        while chunk := source.read(CHUNK):
            yield chunk
        return
    yield result


if __name__ == "__main__":
    for part in preview(sys.stdin.buffer):
        sys.stdout.buffer.write(part)
