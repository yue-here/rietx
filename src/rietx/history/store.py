"""Append-only JSONL persistence for the refinement history DAG.

One JSON object per line: a header, then nodes in creation order, then
annotations.  History is never rewritten, only appended to — the same property
that makes git's reflog a recovery tool, and what lets ``rietx watch`` tail a
running refinement (docs/milestones/v0.2.md, "History / events").

Concurrency: a node record is several kB, far above the size the OS will append
atomically, so **one writer per file**.  Parallel search should give each
worker its own file and merge by reading them all.  A best-effort ``flock``
guards the append where the platform offers one, but nothing here depends on
it.  A second writer is refused rather than trusted: :class:`LogEnd` at each
append, and a project's claim before the work (:mod:`rietx._writer`).
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any

import numpy as np

from .._writer import ProjectInUseError, project_root_of
from ..schemas.common import SCHEMA_VERSION, STORED_DOCUMENT, complaint
from ..schemas.history import HistoryRecord
from ..schemas.migrate import counts_atoms, migrate_document_text, newer_writer

try:  # pragma: no cover - platform dependent
    # by name: JupyterLite's Pyodide kernel puts an empty `fcntl` module in
    # sys.modules, which `import fcntl` accepts and `from fcntl import` does not
    from fcntl import LOCK_EX, LOCK_SH, LOCK_UN, flock
except ImportError:  # pragma: no cover - Windows, and that mock (WP-1966)
    flock = None  # type: ignore[assignment]


@contextmanager
def _locked(handle: IO[Any], *, shared: bool = False) -> Iterator[None]:
    """Hold the log's lock: alone for a write, with other readers for a read,
    so a read never meets a line that is half written by a live process."""
    if flock is None:  # pragma: no cover - platform dependent
        yield
        return
    try:
        flock(handle.fileno(), LOCK_SH if shared else LOCK_EX)
    except OSError:  # pragma: no cover - e.g. network filesystems
        yield
        return
    try:
        yield
    finally:
        try:
            flock(handle.fileno(), LOCK_UN)
        except OSError:  # pragma: no cover
            pass


def holds_a_log(path: str | Path) -> bool:
    """Whether ``path`` already holds history records (a non-blank line).

    **A log holds one tree** (WP-2031): one header, then that tree's nodes and
    annotations.  A second tree appended after the first restarted its ids at
    ``n0000``, so a reload held each id twice.  Every writer of a header asks
    this first and refuses; an empty or absent file holds no tree.  A file
    that is not UTF-8 text holds something, and is refused the same way.
    """
    p = Path(path)
    if not p.is_file():
        return False
    with p.open(encoding="utf-8", errors="replace") as fh:
        return any(line.strip() for line in fh)


def refuse_existing_log(path: str | Path) -> None:
    """Raise ``FileExistsError`` naming ``path`` when it already holds a log."""
    if holds_a_log(path):
        raise FileExistsError(
            f"{path} already holds a history log, and a log holds one tree. "
            "To continue it, load it with RefinementTree.load and open a "
            "refinement on it with Refinement.from_node(tree, 'head'). "
            "To start a new tree, pass another path.")


@dataclass
class LogEnd:
    """Where a log ended when this process last read or wrote it (WP-2397).

    :class:`~rietx.history.tree.RefinementTree` keeps one per log.  A second
    program that appended since has made the log longer, so the next append here
    would number its step as that program numbered its own.  It is refused
    instead, whatever the disk and whether or not either side took a claim.
    """

    #: bytes in the file, or ``None`` before it was first read or written
    size: int | None = None
    #: the half-written record a crash left last, and where it starts
    torn: bytes = b""
    #: the last record is whole and lacks its newline
    unterminated: bool = False
    #: held across an append, so a window's other thread never reads ``size``
    #: between the write and its update
    lock: Any = field(default_factory=threading.RLock, repr=False)

    def __getstate__(self) -> dict:
        """Without the lock, which no copy or pickle of a tree can carry."""
        return {k: v for k, v in self.__dict__.items() if k != "lock"}

    def __setstate__(self, state: dict) -> None:
        self.__dict__.update(state, lock=threading.RLock())

    def check(self, path: str | Path) -> None:
        """Raise ``ProjectInUseError`` when ``path`` is not as it was left here."""
        with self.lock:
            if self.size is None:
                return
            try:
                size = Path(path).stat().st_size
            except OSError:
                size = -1
            if size != self.size:
                raise _changed(Path(path), self.size, size)


def _changed(path: Path, before: int, now: int) -> ProjectInUseError:
    """The refusal for a log somebody else wrote, with what they added."""
    root = project_root_of(path)
    name, again = ((path.name, f"RefinementTree.load({str(path)!r})") if root is None
                   else (root.name, f"Project.open({str(root.resolve())!r})"))
    if now < 0:
        what = f"the history of {name} is no longer at {path}"
    elif now < before:
        what = f"{name} has a shorter history than when it was opened here"
    else:
        with path.open("rb") as fh:
            fh.seek(before)
            steps = sum(b'"record":"node"' in line[:40] for line in fh)
        what = (f"{name} gained {steps} step{'' if steps == 1 else 's'} after it was "
                "opened here" if steps else f"{name} was written after it was opened here")
        what += ", from another window, script or Project"
    return ProjectInUseError(
        f"{what}. Nothing was written here. Open it again to go on from where it "
        f"stands: {again}")


def append_record(path: str | Path, record: HistoryRecord, *,
                  end: LogEnd | None = None) -> None:
    """Append one record.  Creates the file (and parents) if absent.

    The record and its newline go in one write, where a buffered file split
    them past 8 kB.  A write the system refuses part-way (a full disk) is taken
    back, so the log never ends in half a line while this process lives.

    ``end`` is where the caller left the log.  Where the file ends elsewhere
    the append raises :class:`~rietx.project.ProjectInUseError`.  A
    half-written last record it names is moved to a file beside the log first.
    """
    p = Path(path)
    if end is not None:
        end.check(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = record.model_dump_json().encode("utf-8") + b"\n"
    with (end.lock if end is not None else nullcontext(),
          p.open("ab", buffering=0) as fh, _locked(fh)):
        size = os.fstat(fh.fileno()).st_size
        if end is not None and end.size is not None:
            if size != end.size:    # between the check above and the lock
                raise _changed(p, end.size, size)
            if end.torn:
                set_aside(p, end.torn)
                size -= len(end.torn)
                fh.truncate(size)
                end.size, end.torn = size, b""
            elif end.unterminated:
                line = b"\n" + line
        rest = memoryview(line)
        try:
            while rest:             # the system may take less than it was given
                rest = rest[fh.write(rest):]
        except OSError:
            fh.truncate(size)
            raise
        if end is not None:
            end.size, end.unterminated = size + len(line), False


def torn_file(path: str | Path) -> Path:
    """Where the next half-written record of the log at ``path`` is kept."""
    p = Path(path)
    beside = p.with_name(p.name + ".torn")
    n = 1
    while beside.exists():
        n += 1
        beside = p.with_name(f"{p.name}.torn-{n}")
    return beside


def set_aside(path: Path, torn: bytes) -> None:
    """Keep the bytes a repair is about to cut from the log, on disk first."""
    with torn_file(path).open("xb") as fh:
        fh.write(torn)
        fh.flush()
        os.fsync(fh.fileno())


def write_records(path: str | Path, records: list[HistoryRecord]) -> None:
    """Rewrite the whole file (used by ``RefinementTree.save``)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="\n") as fh, _locked(fh):
        for record in records:
            fh.write(record.model_dump_json())
            fh.write("\n")
        fh.flush()


def read_records(path: str | Path) -> Iterator[HistoryRecord]:
    """Yield validated records.  Blank lines are skipped; bad lines raise."""
    for _, record in read_numbered_records(path):
        yield record


def read_numbered_records(path: str | Path, *, end: LogEnd | None = None,
                          by_place: set[int] | None = None,
                          ) -> Iterator[tuple[int, HistoryRecord]]:
    """:func:`read_records` with each record's 1-based line number beside it.

    ``end`` is filled in with where the log ended.  With it, a last line that
    is half a record is left out and put on ``end.torn``: a program stopped
    while it wrote that line.  Half a record is bytes with no newline after
    them that are not JSON.  A bad line anywhere else, and any other bad last
    line, raises.

    ``by_place`` gains the number of each line that names an atom by its place,
    as one written before :data:`~rietx.schemas.migrate.LABEL_PATHS_SINCE` does.
    Each record is yielded as stored: reading a place onto a label needs the
    step it was counted in (``RefinementTree.load``).
    """
    with Path(path).open("rb") as fh, _locked(fh, shared=True):
        raw = fh.read()
    if end is not None:
        end.size, end.torn, end.unterminated = len(raw), b"", False
    lines = raw.split(b"\n")           # the last is what follows the last newline
    for lineno, data in enumerate(lines, start=1):
        last = lineno == len(lines)
        if not data.strip():
            continue
        if last and end is not None:
            if not _is_json(data):
                end.torn = data
                return
            end.unterminated = True
        try:
            # a tree written by v1.2 spells the component paths the old way
            # in ``free_paths`` and in the stage globs it recorded; repaired
            # here rather than per-field (schemas/migrate.py's docstring)
            line, _ = migrate_document_text(data.decode("utf-8").strip())
            if by_place is not None and counts_atoms(line):
                by_place.add(lineno)
            # and a field a release made required reads at its old
            # placeholder (``STORED_DOCUMENT_READ_POINTS``)
            record = HistoryRecord.model_validate_json(line, context=STORED_DOCUMENT)
        except ValueError as exc:
            raise ValueError(
                f"{path}:{lineno}: malformed history record: {complaint(exc)}"
                + newer_writer(data.decode("utf-8", "replace"), "schema_version",
                               SCHEMA_VERSION)) from exc
        yield lineno, record


def _is_json(data: bytes) -> bool:
    try:
        json.loads(data)
    except ValueError:
        return False
    return True


def fingerprint(two_theta, intensity) -> str:
    """Stable digest of a pattern, so a tree can verify it is being replayed
    against the data it was recorded from."""
    h = hashlib.sha256()
    h.update(np.asarray(two_theta, dtype=np.float64).tobytes())
    h.update(np.asarray(intensity, dtype=np.float64).tobytes())
    return h.hexdigest()[:32]
