#!/usr/bin/env python3
"""PostToolUse pointer: a folder rulebook the app did not load gets named.

``tests/``, ``gui/``, ``src/rietx/io/`` and ``src/rietx/indexing/`` each hold a
``CLAUDE.md``, and the app hands one to an agent that reads or edits a file under
its folder.  It does that only for a file in the checkout the session started
in.  A helper agent working in its own worktree (every ghostshift runner) gets
none of them, and nothing tells it so.

Measured 2026-12-16 on stored transcripts: since 2026-11-16 a helper touching a
file under one of those folders in another checkout received the rulebook 0
times in 387, against 19 in 19 inside its parent's checkout.  A path-scoped
``.claude/rules`` file fails the same way.  A hook's text does arrive: the
PR notice (``pr_subscribe.py``) reached 359 such helpers.

So this hook says what the app left out.  After a file tool (``FILE_TOOLS``) touches
a file outside the start checkout it names each folder ``CLAUDE.md`` above that file
and asks the agent to read it.  It names the file and does not carry it: hook
text is cut at 10 000 characters (the hooks reference), and the rulebooks run
from 17 kB to 49 kB.

Three choices a reader could make the other way:

* **Which checkout the app serves is read off ``CLAUDE_PROJECT_DIR``.**  It is
  the directory the session started in, and it stays that for a helper in its
  own worktree (ten stored hook errors show a runner's command expanded from
  its parent's directory).  A session that moved with ``EnterWorktree`` keeps
  the old value while the app serves the new tree, so there the pointer is
  redundant.  The text claims only where the file is and says "unless that
  rulebook's contents are already in your context", which covers that case.
* **Once per agent and rulebook**, in a file under the temp directory keyed by
  session, read and appended without a lock: two reads in one message can each
  get the pointer, and none can lose it.  A compaction can drop the pointer and
  nothing repeats it.
* **File tools only.**  Most shell commands load no rulebook in any checkout
  (five of the six kinds probed), and guessing paths out of a command line is a
  second mechanism this one does not need to prove itself.

Stdlib only, no subprocess: it runs after every file read.  It fails open and
says so, as ``pr_subscribe.py`` does: exit 1 shows the user stderr and blocks
nothing.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Optional

FILE_TOOLS = frozenset({"Read", "Edit", "Write", "MultiEdit", "NotebookEdit"})
RULEBOOK = "CLAUDE.md"
STATE_DIR = Path(tempfile.gettempdir()) / "rietx-folder-rulebook"

PROMPT = (
    "`{path}` holds the rules for work under `{folder}/`. The app loads a folder's "
    "CLAUDE.md only for a file in the checkout the session started in, and "
    "`{touched}` is outside it. Unless that rulebook's contents are already in your "
    "context, read it now with the Read tool, before your next change under that "
    "folder."
)


def checkout_root(path: Path) -> Optional[Path]:
    """The nearest directory at or above ``path`` that holds a ``.git``, or None.

    A worktree's ``.git`` is a file and a checkout's is a directory; either marks
    a root, which is why a worktree under ``.claude/worktrees/`` stops here and
    never climbs into the main checkout around it.
    """
    for folder in (path, *path.parents):
        if (folder / ".git").exists():
            return folder
    return None


def rulebooks(touched: Path) -> list[Path]:
    """Folder rulebooks above ``touched``, nearest first, the checkout root's excluded.

    The root ``CLAUDE.md`` is the app's to load at the start of every agent, so it
    is not this hook's.  A file in no checkout has no rulebooks.
    """
    root = checkout_root(touched.parent)
    if root is None:
        return []
    found = []
    folder = touched.parent
    while folder != root:
        if (folder / RULEBOOK).is_file():
            found.append(folder / RULEBOOK)
        folder = folder.parent
    return found


def app_serves(touched: Path, project_dir: Optional[str]) -> bool:
    """True when ``touched`` is in the checkout the session started in.

    No ``project_dir`` means no claim, and the pointer is given: an extra pointer
    costs a line, a missing one costs the rulebook.
    """
    if not project_dir:
        return False
    home = checkout_root(Path(project_dir).resolve())
    return home is not None and home == checkout_root(touched.parent)


def _state_file(session_id: str, state_dir: Path) -> Path:
    return state_dir / (re.sub(r"[^\w.-]", "_", session_id or "no-session") + ".txt")


def unseen(keys: list[str], session_id: str, state_dir: Path) -> list[str]:
    """The keys this session has not recorded, recorded now.

    An unreadable or unwritable store means every key is new: the pointer repeats
    rather than going missing.
    """
    store = _state_file(session_id, state_dir)
    try:
        seen = set(store.read_text(encoding="utf-8").splitlines())
    except OSError:
        seen = set()
    new = [k for k in keys if k not in seen]
    if new:
        try:
            store.parent.mkdir(parents=True, exist_ok=True)
            with store.open("a", encoding="utf-8") as fh:
                fh.writelines(k + "\n" for k in new)
        except OSError:
            pass
    return new


def pointer(payload: dict, project_dir: Optional[str], state_dir: Path = STATE_DIR) -> Optional[str]:
    """The text to hand the agent after this tool call, or None."""
    if payload.get("tool_name") not in FILE_TOOLS:
        return None
    tool_input = payload.get("tool_input") or {}
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        return None
    touched = Path(payload.get("cwd") or os.getcwd(), target).resolve()
    if app_serves(touched, project_dir):
        return None
    agent = str(payload.get("agent_id") or "")
    session = str(payload.get("session_id") or "")
    if touched.name == RULEBOOK:
        # The agent is reading a rulebook itself: that one needs no pointer later.
        unseen([f"{agent}\t{touched}"], session, state_dir)
        return None
    books = rulebooks(touched)
    if not books:
        return None
    new = set(unseen([f"{agent}\t{book}" for book in books], session, state_dir))
    lines = [
        PROMPT.format(path=book, folder=book.parent, touched=touched)
        for book in books if f"{agent}\t{book}" in new
    ]
    return "\n\n".join(lines) or None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read())
        text = pointer(payload, os.environ.get("CLAUDE_PROJECT_DIR"))
    except Exception as exc:  # fail open, visibly
        print(f"folder_rulebook hook failed open: {exc!r}", file=sys.stderr)
        return 1
    if text is None:
        return 0
    json.dump(
        {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}},
        sys.stdout,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
