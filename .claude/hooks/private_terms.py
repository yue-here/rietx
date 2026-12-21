#!/usr/bin/env python3
"""PreToolUse gate: no private term leaves in a push or a gh post (WP-2322).

Names, file names and refined values from unpublished experiments never go
public. That rule was prose in the maintainer's memory, which no subagent
loads, so it is a gate here. Each dataset directory under the local-only data
root (``~/rietx-local-data``, or ``$RIETX_LOCAL_DATA``) may hold a
``PRIVATE_TERMS.txt``: one term per line, ``#`` comment lines, matched
case-insensitively as a substring. The lists stay outside the repository, so
the repository names no private term.

A ``gh`` command that writes is checked on its text and on any file a
``--body-file``/``--notes-file``/``-F`` names. A ``git push`` is checked on
the messages, file names and added lines of every commit that no remote ref
holds yet, merge resolutions included. A hit refuses with the list's path and
line number. The refusal never prints the term, because a session may repeat
what it reads.

What it does not see: a push of a ref other than HEAD's history (this project
pushes ``HEAD``, never a typed name) and a pushed tag's message.

Stdlib only. A command that publishes nothing costs one regex; a publishing
one with no list costs one walk of the data root. Fails open with exit 1, as
``worktree_only.py`` does, so a bug here cannot brick every Bash call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterator

PUSH = re.compile(r"""\bgit\s+(?:(?:-C\s+(?:"([^"]+)"|'([^']+)'|(\S+))|-c\s+\S+|--[\w-]+)\s+)*push\b""")
GH = re.compile(
    r"\bgh\s+(?:pr\s+(?:create|edit|comment|review|merge|close)|issue\s+(?:create|edit|comment|close)"
    r"|release\s+(?:create|edit)|api)\b"
)
BODY_FILE = re.compile(r"""(?:--body-file|--notes-file|-F)(?:=|\s+)(['"])?(?:\w+=@)?((?(1)[^'"]+|[^\s'"]+))""")


def terms() -> list[tuple[str, Path, int]]:
    """Every term on every list, with the list and line it came from."""
    root = Path(os.environ.get("RIETX_LOCAL_DATA") or Path.home() / "rietx-local-data")
    found = []
    for path in sorted(root.glob("**/PRIVATE_TERMS.txt")):
        for n, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if line.strip() and not line.lstrip().startswith("#"):
                found.append((line.strip().lower(), path, n))
    return found


def outgoing(command: str, cwd: Path) -> Iterator[str]:
    """The text this command would make public, cheapest first."""
    yield command
    if GH.search(command):
        for match in BODY_FILE.finditer(command):
            body = cwd / Path(match.group(2)).expanduser()
            if body.is_file():
                yield body.read_text(encoding="utf-8", errors="replace")
    push = PUSH.search(command)
    if push:
        repo = cwd / next((g for g in push.groups() if g), ".")
        git = ["git", "-C", str(repo), "log", "--no-color", "--no-ext-diff"]
        for args in (["--format=%B", "--name-only"], ["-p", "--cc", "--format="]):
            out = subprocess.run(git + args + ["HEAD", "--not", "--remotes"], capture_output=True,
                                 encoding="utf-8", errors="replace", timeout=8, check=True).stdout
            yield out if "-p" not in args else "\n".join(l for l in out.splitlines() if "+" in l[:2])


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read())
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not (PUSH.search(command) or GH.search(command)):
        return 0
    found = terms()
    if not found:
        return 0
    for text in outgoing(command, Path(payload.get("cwd") or os.getcwd())):
        hits = [f"line {n} of {path}" for term, path, n in found if term in text.lower()]
        if hits:
            print("Refused: this would publish a term from a private list (" + "; ".join(hits) + "). "
                  "Names, file names and refined values from unpublished experiments never go public. "
                  "Take the term out of the commit (amend or rebase) or the text and retry. "
                  "Do not quote the term anywhere public; the list says which one it is.", file=sys.stderr)
            return 2  # the blocking exit code; stderr goes back to the session
    return 0


if __name__ == "__main__":
    # A Windows pipe is cp1252, and these hooks print ⚠ and em dashes (WP-2385).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        sys.exit(main())
    except Exception as exc:  # fail open, announced: see the module docstring
        print(f"private_terms: gate disabled by {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
