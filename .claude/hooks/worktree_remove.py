#!/usr/bin/env python3
"""WorktreeRemove hook: the twin of worktree_create.py.

Claude Code calls it when a worktree it created through the create hook is to
go — at session exit on the user's say-so, through ``ExitWorktree``, or when the
desktop app archives a session (never when a subagent finishes).  The
tree goes; the **branch stays**, because a branch is the only record of work
not yet pushed and deleting it is the user's call (``git branch -d`` when the
PR has merged).  Never blocks: Claude Code ignores this hook's exit code, so
a failure is printed and left for ``git worktree prune``.

**On Windows the first attempt can fail half-way, so the hook retries** (WP-2385).
The desktop app removes the tree while the session's shell still sits in it, and
Windows refuses to delete a directory a live process uses.  ``git worktree remove
--force`` then deletes git's record and the files, fails on the directory with
"Permission denied", and from then on calls the path "not a working tree".  So
the retry deletes the directory itself, and only one this hook saw git list as a
worktree under ``.claude/worktrees/`` when it started: a path from the payload
that git never listed is left alone, whatever it holds.

**The two hosts start this hook in different places** (WP-2385, measured 2026-12-20).
The desktop app runs it from the main checkout, through ``cmd.exe`` (its code,
app 19.39161.4.0).  The CLI runs it in the session's current directory, which is
the tree being removed, or a folder inside it once the PowerShell tool has moved
there.  Three consequences.  The tree is the payload's ``worktree_path``, which
both hosts send; its ``cwd`` is the main checkout in the app.  The script is
named through ``${CLAUDE_PROJECT_DIR}`` in the exec form of ``settings.json``
(a ``command`` plus ``args``), which both hosts substitute without a shell, so
no folder inside the tree can lose it.  And the hook moves to the main checkout
before it deletes anything, since Windows refuses to delete a directory that is
any live process's working directory, this one's included.  A Git Bash parent,
which the shell form adds, would hold the tree the same way.

**A parent that started this hook inside the tree holds it until the hook exits**
(WP-2385, the 2026-12-20 nightly).  Git Bash is one such parent.  CPython's venv
launcher is another: a venv's ``python.exe`` made by ``python -m venv``, or by uv
over a python.org build as on CI, starts the real interpreter as a child and keeps
its own working directory meanwhile.  uv's own 3.13 launcher and a copied
interpreter keep none, and nor does the Store's ``python3`` (all measured
2026-12-21).  Waiting inside the hook cannot help, so a hook started in the tree
makes one attempt and hands what is left to a detached copy of itself
(``--finish``), started from the main checkout.  That copy outlives the parents and
retries for ``RETRY_SECONDS``.  Its failure is silent, since nobody reads its
output.  It deletes only a folder under ``.claude/worktrees/`` whose record git
has already dropped, and it stops if git lists that path again.

The tree's **WP claim** needs no cooperation from here and gets none:
``wp_claim.read_claims`` drops any claim whose worktree is gone, so this hook
failing, ``git worktree remove`` run by hand, and a directory deleted by hand
all end the same way.  A release verb called here would be a fourth path to the
same state, and the only one that could be skipped.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Under the 60 s timeout settings.json gives this hook.  The shell that held the
# tree exited about a second after the app's removal (measured 2026-12-19).
RETRY_SECONDS = 20.0
# The argument that starts the detached copy a hook started inside the tree leaves behind.
FINISH = "--finish"


def _key(path: str | Path) -> str:
    return os.path.normcase(str(Path(path).resolve()))


def _listed(root: Path, path: Path) -> bool:
    out = subprocess.run(
        ["git", "-C", str(root), "worktree", "list", "--porcelain"],
        capture_output=True, encoding="utf-8", errors="replace",
    ).stdout
    want = _key(path)
    return any(_key(line[len("worktree "):]) == want for line in out.splitlines() if line.startswith("worktree "))


def _main_checkout(start: Path) -> Path:
    """The main checkout, which git lists first from any of its trees.

    ``CLAUDE_PROJECT_DIR`` is the tree itself in a session started with ``claude -w``."""
    out = subprocess.run(
        ["git", "-C", str(start), "worktree", "list", "--porcelain"],
        capture_output=True, encoding="utf-8", errors="replace",
    ).stdout
    first = next((line for line in out.splitlines() if line.startswith("worktree ")), "")
    return Path(first[len("worktree "):]) if first else start


def _ours(root: Path, path: Path) -> bool:
    return Path(_key(root / ".claude" / "worktrees")) in Path(_key(path)).parents


def _remove(root: Path, path: Path, seconds: float) -> str | None:
    """Remove the tree, retrying for ``seconds``: ``None`` once it is gone, else git's last error."""
    ours = _ours(root, path)
    deadline = time.monotonic() + seconds
    error = ""
    while True:
        if _listed(root, path):
            proc = subprocess.run(
                ["git", "-C", str(root), "worktree", "remove", "--force", str(path)],
                capture_output=True, encoding="utf-8", errors="replace",
            )
            error = proc.stderr.strip()
        elif ours:
            shutil.rmtree(path, ignore_errors=True)
        else:
            return error
        if not path.exists():
            if _listed(root, path):
                subprocess.run(["git", "-C", str(root), "worktree", "prune"], capture_output=True)
            return None
        if time.monotonic() >= deadline:
            return error
        time.sleep(1)


def _finish(root: Path, path: Path) -> None:
    """The detached copy's work: delete the folder git has dropped, for ``RETRY_SECONDS``.

    It never asks git to remove anything, so a tree created again at this path in the
    meantime, which git lists, stops it rather than being deleted."""
    deadline = time.monotonic() + RETRY_SECONDS
    while path.exists() and _ours(root, path) and not _listed(root, path):
        shutil.rmtree(path, ignore_errors=True)
        if not path.exists() or time.monotonic() >= deadline:
            return
        time.sleep(0.5)


def _interpreter(path: Path) -> str:
    """An interpreter outside the tree: a venv's launcher inside it would pin its own folder."""
    base = getattr(sys, "_base_executable", "") or sys.executable
    inside = Path(_key(path)) in Path(_key(sys.executable)).parents
    return base if inside and Path(base).is_file() else sys.executable


def _finish_later(root: Path, path: Path, source: str) -> bool:
    """Start a detached copy of this hook in ``root`` to finish once this hook's parents have
    exited.  It runs from ``source``, read before git deleted the tree, since in a ``claude -w``
    session the script is the tree's own.  Its standard streams are not the host's pipes, so
    the host is not kept waiting, and it leaves the host's job where the job allows it."""
    argv = [_interpreter(path), "-c", source, FINISH, str(path)]
    streams = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name != "nt":
        attempts = [{"start_new_session": True}]
    else:
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        attempts = [{"creationflags": flags | subprocess.CREATE_BREAKAWAY_FROM_JOB}, {"creationflags": flags}]
    for options in attempts:
        try:
            subprocess.Popen(argv, cwd=root, **streams, **options)
            return True
        except OSError:
            continue
    return False


def main() -> int:
    if sys.argv[1:2] == [FINISH]:
        _finish(_main_checkout(Path.cwd()), Path(sys.argv[2]))
        return 0
    source = Path(__file__).read_text(encoding="utf-8")
    payload = json.loads(sys.stdin.buffer.read())
    raw = payload.get("worktree_path")
    if not raw:
        print("worktree_remove: no worktree_path in payload", file=sys.stderr)
        return 0
    path = Path(raw)
    start = Path.cwd()
    root = _main_checkout(Path(os.environ.get("CLAUDE_PROJECT_DIR") or start))
    os.chdir(root)
    if not _listed(root, path):
        if path.exists():
            print(f"worktree_remove: {path} is not a git worktree; left alone", file=sys.stderr)
        return 0
    # Started inside the tree, a parent that started this hook there holds it until this
    # hook exits, so the retry goes to a copy that outlives it (module docstring).
    inside = Path(_key(path)) in (Path(_key(start)), *Path(_key(start)).parents)
    error = _remove(root, path, 0.0 if inside else RETRY_SECONDS)
    if error is None:
        return 0
    handed = inside and _ours(root, path) and not _listed(root, path) and _finish_later(root, path, source)
    if handed:
        return 0
    print(f"worktree_remove: {path} is still there: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    # A Windows pipe is cp1252, and these hooks print ⚠ and em dashes (WP-2385).
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"worktree_remove: {exc}", file=sys.stderr)
        sys.exit(0)
