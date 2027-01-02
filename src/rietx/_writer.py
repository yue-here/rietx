"""One writer per project (WP-2397): who is writing a ``.rex`` folder, and the refusal.

Two processes that write one project each number their next step themselves, so
the log holds one id twice and a reload keeps one of the two.  Two things stop
that, and they cover different cases.

**A claim, taken before the work.**  The program that writes a project leaves
:data:`WRITER_FILE` in its folder, saying what it is, where it runs and since
when.  ``rietx gui`` holds one while the project is open in its window, and
``Refinement.fit`` and ``run_stage`` hold one while they run.  Another process
that tries to write meets it and raises :class:`ProjectInUseError` before it
does anything.  Reading takes no claim and meets none, so ``Project.open``
always works.  A single edit (``set_vary``, ``annotate``) takes none either: it
asks whether somebody else holds one, and appends.

**The length of the log, checked at each append** (``history/store.py``).  A
claim is advice, and some places cannot keep one: a synced folder, a browser's
Python, an older rietx.  An append to a log that is not as this process left it
is refused, so a step is never written over one nobody here has seen.

**A look and the write that rests on it are one turn** (:func:`turn`).  A claim
taken between the two would be written over, or would read files that change a
moment later.  So whoever takes a claim waits for a write that has looked, and a
write that looks later meets the claim.  Windows has no lock for a folder, so
there the two are only close together.

**Whether a claim still stands** is :func:`~rietx.runs.liveness_of`'s question,
asked lock first: the holder keeps the file flock'd for its life, and the
kernel lets go however it dies.  Where there is no lock, a process id that is
gone clears the claim, and one that is in use proves nothing, because ids are
used again.  Time never decides, so a laptop that slept holds what it held.  A
claim whose process is gone is replaced without a word.  One that cannot be
checked, such as another computer's, is respected, and the message says how to
remove it.  No program in the survey
(``docs/practice.md`` § A second writer) clears another computer's lock unasked.
"""

from __future__ import annotations

import atexit
import json
import os
import socket
import sys
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any, Literal

from ._machine import is_here, machine_id

#: The claim, in the project's folder.  Not part of the project: it is absent
#: from a project nobody is writing, and a copy of it claims nothing.
WRITER_FILE = "writer.lock"

#: :attr:`Writer.program` of ``rietx gui``; any other value names a script.
WINDOW = "window"


class ProjectInUseError(RuntimeError):
    """A write was refused, because another program writes this project.

    ``code`` says which of two things happened.  ``"PROJECT_IN_USE"``: another
    program holds the project now, and :attr:`writer` says which.
    ``"PROJECT_CHANGED"``: the project gained steps or settings after it was
    opened here, so it has to be opened again.  Nothing was written in either.
    """

    def __init__(self, message: str, *, writer: "Writer | None" = None):
        super().__init__(message)
        self.writer = writer
        self.code = "PROJECT_CHANGED" if writer is None else "PROJECT_IN_USE"


@dataclass(frozen=True)
class Writer:
    """Another program's claim on a project, as its file records it."""

    #: :data:`WINDOW`, or the script's file name; ``""`` for an interactive one
    program: str
    pid: int
    #: the computer's name; this one's own name now, if it had another then
    host: str
    user: str
    #: seconds since the epoch, when the claim was made
    since: float
    #: ``"running"``: it holds its lock.  ``"unknown"``: it is on another
    #: computer, or only its process id could be asked, and ids are used again.
    state: Literal["running", "unknown"]
    #: a window's address, ``""`` for a script
    url: str = ""

    @property
    def here(self) -> bool:
        """Whether the claim was made on this computer."""
        return self.host == socket.gethostname()

    def who(self) -> str:
        """The program in words, such as ``a rietx window on lab-mac (ann)``."""
        name = ("a rietx window" if self.program == WINDOW else
                f"a Python script ({self.program})" if self.program else
                "a Python session")
        place = "" if self.here else f" on {self.host}"
        person = "" if self.user in ("", _user()) else f" ({self.user})"
        return name + place + person

    def when(self) -> str:
        """The time it began, with the day where that is not today."""
        then = time.localtime(self.since)
        today = then[:3] == time.localtime()[:3]
        return time.strftime("%H:%M" if today else "%d %b, %H:%M", then)


@dataclass
class Claim:
    """This process's hold on one project.  :func:`release` gives it up."""

    root: Path
    program: str
    token: str = field(default_factory=lambda: uuid.uuid4().hex)
    pid: int = field(default_factory=os.getpid)
    since: float = field(default_factory=time.time)
    #: how many holders inside this process share it: a window's fit takes the
    #: claim its window already has
    count: int = 0
    #: a window's address, so whoever it stops can find it
    url: str = ""
    #: kept open for its lock; ``None`` where the platform has none
    handle: IO[bytes] | None = None


_guard = threading.RLock()
_held: dict[str, Claim] = {}


def _user() -> str:
    import getpass

    try:
        return getpass.getuser()
    except Exception:  # no account name here: a container, a browser's Python
        return ""


def _script_name() -> str:
    """The script this process runs, or ``""`` for a notebook or a prompt."""
    name = os.path.basename(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    return "" if name in ("-c", "-m", "ipykernel_launcher.py", "__main__.py") else name


def _key(root: Path) -> str:
    return str(root.resolve())


def _mine(root: Path) -> Claim | None:
    """This process's claim.  One inherited through a fork is the parent's."""
    claim = _held.get(_key(root))
    return claim if claim is not None and claim.pid == os.getpid() else None


@dataclass
class _Turn:
    """This process's side of one project's :func:`turn`."""

    lock: Any = field(default_factory=threading.RLock)
    depth: int = 0


_turns: dict[str, _Turn] = {}


@contextmanager
def turn(root: str | Path) -> Iterator[None]:
    """Hold ``root`` alone for a look at its claim and the write that follows.

    The lock is on the folder itself, so it leaves no file and nothing replaces
    it.  A thread may take it again inside.  Taken before :data:`_guard` and
    after a log's own lock (``LogEnd.lock``), wherever two are held.
    """
    root = Path(root)
    with _guard:
        mine = _turns.setdefault(_key(root), _Turn())
    with mine.lock:
        unlock = _lock_folder(root) if mine.depth == 0 else None
        mine.depth += 1
        try:
            yield
        finally:
            mine.depth -= 1
            if unlock is not None:
                unlock()


def _lock_folder(root: Path) -> Callable[[], None] | None:
    """Lock ``root`` and return what unlocks it, or ``None`` where there is no lock."""
    try:
        from fcntl import LOCK_EX, LOCK_UN, flock

        folder = os.open(root, os.O_RDONLY)
    except (ImportError, OSError):   # Windows, a browser's Python, no such folder
        return None
    try:
        flock(folder, LOCK_EX)
    except OSError:                  # a network disk without locks
        os.close(folder)
        return None

    def unlock() -> None:
        try:
            flock(folder, LOCK_UN)   # closing is not enough: a forked child may
        finally:                     # hold a copy of the descriptor
            os.close(folder)

    return unlock


def project_root_of(log: Path) -> Path | None:
    """The project a history log belongs to: the folder with a ``project.json``."""
    root = log.parent
    return root if (root / "project.json").is_file() else None


# ----------------------------------------------------------------------
# reading a claim
# ----------------------------------------------------------------------
def _read(root: Path) -> tuple[dict[str, Any], str] | None:
    """The claim file and what its lock says, or ``None`` where there is none.

    The lock is ``"held"``, ``"free"``, or ``"unavailable"`` where this
    platform or this disk has none to ask.  Both are read off one open file, so
    a claim replaced in between cannot lend its lock to the other's name.  The
    probe's lock is shared, for :func:`rietx.runs._probe_lock`'s reason.
    """
    try:
        fh = open(root / WRITER_FILE, "rb")
    except OSError:
        return None
    with fh:
        try:
            data = json.loads(fh.read())
            int(data["pid"]), float(data["since"]), str(data["token"])
        except (OSError, ValueError, KeyError, TypeError):
            return None     # names nobody, so it stops nobody
        try:
            from fcntl import LOCK_NB, LOCK_SH, LOCK_UN, flock
        except ImportError:      # Windows, and a browser's Python (WP-1966)
            return data, "unavailable"
        try:
            flock(fh.fileno(), LOCK_SH | LOCK_NB)
        except BlockingIOError:
            return data, "held"
        except OSError:          # a network disk without locks
            return data, "unavailable"
        flock(fh.fileno(), LOCK_UN)
        return data, "free"


def other_writer(root: str | Path) -> Writer | None:
    """The other program writing ``root``, or ``None`` when nobody is.

    ``None`` too for a claim this process made, and for one left by a process
    that is gone.  Reads, and changes nothing.
    """
    root = Path(root)
    return _other(root, _read(root))


def _other(root: Path, found: tuple[dict[str, Any], str] | None) -> Writer | None:
    """:func:`other_writer` of a claim already read."""
    from .runs import _pid_alive

    if found is None:
        return None
    data, lock = found
    with _guard:
        if any(c.token == data["token"] and c.pid == os.getpid()
               for c in _held.values()):
            return None
    pid, host = int(data["pid"]), str(data.get("host", ""))
    if here := is_here(host, data.get("machine")):
        host = socket.gethostname()
    if lock == "held":
        state = "running"
    elif not here:
        state = "unknown"
    elif lock == "free" and data.get("locked"):
        return None              # it held the lock for its life, and is gone
    elif pid == os.getpid():
        return None              # an earlier process that had our id
    elif data.get("project") != _key(root):
        return None              # came along in a copy of the folder
    elif _pid_alive(pid) is False:
        return None
    else:
        state = "unknown"        # ids are used again, so it may be another program
    return Writer(program=str(data.get("program", "")), pid=pid, host=host,
                  user=str(data.get("user", "")), since=float(data["since"]),
                  state=state, url=str(data.get("url", "")))


def refusal(root: str | Path, writer: Writer) -> ProjectInUseError:
    """The sentence a script reads when ``writer`` has the project."""
    root = Path(root)
    path = str(root.resolve())
    lines = [f"{root.name} is in use by {writer.who()}, since {writer.when()} "
             f"(process {writer.pid}). One program writes a project at a time, so "
             "nothing was written here. Reading it still works, and "
             "project.history['n0000'].state is the model at any step."]
    if writer.state == "unknown":
        lines.append("This computer cannot tell whether that program is still "
                     "running. If it is not, delete this file and try again:\n"
                     f"  {root.resolve() / WRITER_FILE}")
    if writer.program == WINDOW and writer.here:
        lines.append("To work beside that window, take a copy and offer it the result:\n"
                     "  from rietx.gui import attach\n"
                     f"  live = attach({path!r})\n"
                     "  p = live.copy_project()\n"
                     "  live.propose(p, 'what it does')\n"
                     "To write it here instead, choose Close project in that window's "
                     "File menu" + (f" ({writer.url})" if writer.url else "")
                     + ", then open it again with Project.open. A closed browser tab "
                     "leaves the project open.")
    else:
        lines.append("Wait for it to finish and open the project again with "
                     "Project.open, or work in a copy of the folder.")
    return ProjectInUseError("\n".join(lines), writer=writer)


# ----------------------------------------------------------------------
# making one
# ----------------------------------------------------------------------
def _once_closed(act: Callable[[], object]) -> None:
    """``act`` on a file, tried again for half a second while a reader has it
    open: Windows neither replaces nor removes an open file."""
    for attempt in range(50):
        try:
            act()
            return
        except PermissionError:
            if attempt == 49:
                raise
            time.sleep(0.01)


def _publish(claim: Claim) -> None:
    """Write the claim's file, locked before anybody can see it.

    The lock on the file it replaces is kept until the new one is in place, so
    the claim never reads as a dead program's, and stands where this fails.

    A folder that takes no new file is left unclaimed, since the claim is
    advice and the log's own check still stands.
    """
    path = claim.root / WRITER_FILE
    tmp = path.with_name(f"{WRITER_FILE}.{claim.token[:8]}.tmp")
    try:
        fh = open(tmp, "wb")
    except OSError:
        return
    locked = False
    try:
        try:
            from fcntl import LOCK_EX, LOCK_NB, flock

            flock(fh.fileno(), LOCK_EX | LOCK_NB)
            locked = True
        except (ImportError, OSError):
            pass
        fh.write(json.dumps({
            "program": claim.program, "pid": claim.pid,
            "host": socket.gethostname(), "machine": machine_id(), "user": _user(), "since": claim.since,
            "project": _key(claim.root), "token": claim.token, "url": claim.url,
            "locked": locked}).encode("utf-8"))
        fh.flush()
        if not locked:
            fh.close()           # Windows replaces no file that is open
        _once_closed(lambda: os.replace(tmp, path))
    except OSError:
        fh.close()
        tmp.unlink(missing_ok=True)
        return
    if claim.handle is not None:
        claim.handle.close()
    claim.handle = fh if locked else None


def check(root: str | Path) -> None:
    """Raise :class:`ProjectInUseError` when another program has ``root``.

    Asked before every write.  Where this process holds the claim and its file
    is gone, or is a dead program's, the file is written again.
    """
    root = Path(root)
    if _stands(root):
        return
    with turn(root):        # somebody may be taking it this moment, so look again
        if not _stands(root):
            with _guard:
                claim = _mine(root)
                if claim is not None:
                    _publish(claim)


def _stands(root: Path) -> bool:
    """Whether this process's claim, if it has one, is the one in the file.

    Both answers come off one read.  A second read could find the claim of a
    program that took the project in between, and it was then written over.
    """
    found = _read(root)
    other = _other(root, found)
    if other is not None:
        raise refusal(root, other)
    with _guard:
        claim = _mine(root)
        return claim is None or (found is not None and found[0]["token"] == claim.token)


def hold(root: str | Path, *, program: str | None = None, url: str = "",
         take_over: bool = False) -> Claim:
    """Claim ``root`` for this process, or raise :class:`ProjectInUseError`.

    Shared inside the process: each call is matched by one :func:`release`.
    ``take_over`` claims it over another program's head.  That program finds
    out at its next write, which is refused.  A write it had begun is on disk
    when this returns (:func:`turn`).
    """
    root = Path(root)
    with turn(root), _guard:
        if not take_over:
            check(root)
        claim = _mine(root)
        if claim is None:
            claim = Claim(root=root, program=_script_name() if program is None
                          else program, url=url)
            _held[_key(root)] = claim
            _publish(claim)
        elif take_over and other_writer(root) is not None:
            claim.since = time.time()
            _publish(claim)
        claim.count += 1
        return claim


def readdress(claim: Claim, url: str) -> None:
    """Put a window's address on a claim it made before it had one."""
    with turn(claim.root), _guard:
        claim.url = url
        if other_writer(claim.root) is None:
            _publish(claim)


def release(claim: Claim) -> None:
    """Give up one :func:`hold`; the last one removes the file."""
    with turn(claim.root), _guard:
        claim.count -= 1
        if claim.count > 0 or claim.pid != os.getpid():
            return
        for key in [k for k, c in _held.items() if c is claim]:
            del _held[key]
        found = _read(claim.root)
        if found is not None and found[0]["token"] == claim.token:
            try:
                _once_closed(lambda: (claim.root / WRITER_FILE).unlink(missing_ok=True))
            except OSError:
                pass             # the lock goes with the handle, below
        if claim.handle is not None:
            claim.handle.close()
            claim.handle = None


@atexit.register
def _release_all() -> None:
    for claim in list(_held.values()):
        claim.count = 1
        release(claim)
