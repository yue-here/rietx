"""What the workflow hooks ask Windows, where ``ps``, ``lsof`` and ``select`` do not answer.

Stdlib-only (``ctypes``), read-only and offline, like the hooks that import it.
It signals no process and reads no other process's memory.  Every call is a
documented kernel32 one, and importing this module calls none of them.

**Where a session sits comes from Claude Code's own record.**  Windows has no
supported call for another process's working directory, but Claude Code keeps a
small file for each running session in ``<config dir>/sessions/`` (its
documentation, "Explore the .claude directory"), the source of its ``claude
agents --json``.  The file names the session's pid and its ``cwd``.  Measured
2026-12-30 on Claude Code 2.1.358: the ``cwd`` follows ``EnterWorktree`` and
``ExitWorktree``, and the file goes when the session ends.  The files are read
here rather than through that command, which takes 0.22 s for one config
directory and answers for no other.

**A record is believed only for the process that wrote it.**  A crash leaves
the file behind and Windows reuses pids.  ``procStart`` is the process's
creation time, so a record whose time differs from the live process's is stale.

**A session with no record is reported, never dropped.**  Its config directory
may be one this scan does not know, or its Claude Code may write no ``cwd``.
Such a ``claude.exe`` comes back with ``cwd`` ``None``, and no reader may then
call a tree empty (WP-2385).  A Claude Code run as ``node.exe`` (an old npm
install) is seen only through its record, so a record that names no folder, or
no start time to check, still reports it, with ``cwd`` ``None``.
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import time
from pathlib import Path
from typing import Iterable, NamedTuple, Optional

CLAUDE = "claude.exe"
NODE = "node.exe"
_FILETIME_UNIX = 116444736000000000  # 1970-01-01 in 100 ns ticks since 1601


class Proc(NamedTuple):
    ppid: int
    name: str
    started: Optional[int]  # creation time, 100 ns ticks since 1601; None when refused
    desktop: bool = False  # the desktop app, whose processes are named claude.exe too


def process_table() -> Optional[dict[int, Proc]]:
    """Every process on this machine by pid, or ``None`` when Windows refuses."""
    from ctypes import wintypes as w

    class Entry(ctypes.Structure):  # PROCESSENTRY32W
        _fields_ = [
            ("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD), ("heap", ctypes.c_void_p),
            ("module", w.DWORD), ("threads", w.DWORD), ("ppid", w.DWORD), ("priority", w.LONG),
            ("flags", w.DWORD), ("name", w.WCHAR * 260),
        ]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    k.CreateToolhelp32Snapshot.restype = w.HANDLE
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.OpenProcess.restype = w.HANDLE
    k.CloseHandle.argtypes = [w.HANDLE]
    k.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]

    snapshot = k.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot in (None, w.HANDLE(-1).value):
        return None
    entry = Entry()
    entry.size = ctypes.sizeof(Entry)
    table: dict[int, Proc] = {}
    more = k.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        pid, name = entry.pid, entry.name
        started, desktop = None, False
        handle = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if handle:
            times = [w.FILETIME() for _ in range(4)]
            if k.GetProcessTimes(handle, *map(ctypes.byref, times)):
                started = times[0].dwHighDateTime << 32 | times[0].dwLowDateTime
            if name.lower() == CLAUDE:
                path = ctypes.create_unicode_buffer(32768)
                size = w.DWORD(len(path))
                if k.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
                    # An Electron app keeps its code in this file beside its exe.
                    desktop = (Path(path.value).parent / "resources" / "app.asar").exists()
            k.CloseHandle(handle)
        table[pid] = Proc(entry.ppid, name, started, desktop)
        more = k.Process32NextW(snapshot, ctypes.byref(entry))
    k.CloseHandle(snapshot)
    return table or None


def parent(table: dict[int, Proc], pid: int) -> Optional[int]:
    """The live process that started *pid*, or ``None``.

    Windows keeps a dead parent's pid on the child and may give that pid to a
    newer process, so a "parent" younger than its child is a stranger.
    """
    child = table.get(pid)
    above = table.get(child.ppid) if child else None
    if above is None or child.ppid == pid:
        return None
    if None not in (above.started, child.started) and above.started > child.started:
        return None
    return child.ppid


def ancestors(table: dict[int, Proc], pid: int) -> set[int]:
    seen: set[int] = set()
    above = parent(table, pid)
    while above is not None and above not in seen:
        seen.add(above)
        above = parent(table, above)
    return seen


def config_dirs() -> list[Path]:
    """The Claude config directories this scan knows of.

    The one in use, and every ``~/.claude*``: a person with several accounts
    keeps one directory each, and a session of another account counts as well.
    """
    own = os.environ.get("CLAUDE_CONFIG_DIR")
    found = [Path(own)] if own else []
    try:
        found += sorted(Path.home().glob(".claude*"))
    except (OSError, RuntimeError):
        pass
    return found


def session_records(dirs: Iterable[Path]) -> list[dict]:
    """Every readable session file under *dirs*; an unreadable one is skipped,
    and its process then comes back from ``place`` with no folder."""
    records = {}
    for d in dirs:
        for path in d.glob("sessions/*.json"):
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(record, dict):
                records[path.resolve()] = record
    return list(records.values())


def place(table: dict[int, Proc], records: Iterable[dict]) -> dict[int, Optional[str]]:
    """Each live session's folder by pid, ``None`` where nothing records it.

    Pure, so the rules are driven from fixtures on any platform.  A
    ``claude.exe`` with no record is taken for a session unless something
    observable says otherwise: it belongs to the desktop app, a recorded
    session started it (a search helper), or it started a recorded session (a
    Remote Control server).  A kind this misses reads as an unplaced session,
    which costs a question to the user and never a wrong "nobody is there".
    """
    placed: dict[int, Optional[str]] = {}
    for record in records:
        pid, cwd, started = record.get("pid"), record.get("cwd"), record.get("procStart")
        proc = table.get(pid) if isinstance(pid, int) else None
        if proc is None:
            continue
        checked = None not in (started, proc.started)
        if checked and str(started) != str(proc.started):
            continue  # stale: a crash left the file and Windows reused the pid
        if checked and isinstance(cwd, str) and cwd:
            placed[pid] = cwd
        elif proc.name.lower() == NODE:  # the loop below finds only claude.exe
            placed.setdefault(pid, None)
    hosts = {parent(table, pid) for pid, cwd in placed.items() if cwd is not None}
    for pid, proc in table.items():
        if proc.name.lower() != CLAUDE or proc.desktop or pid in placed or pid in hosts:
            continue
        if placed.get(parent(table, pid)) is None:
            placed[pid] = None
    return placed


def etime(started: Optional[int], now: float) -> str:
    """A process's age as ``ps`` prints it: ``[[dd-]hh:]mm:ss``."""
    if started is None:
        return "?"
    seconds = max(0, int(now - (started - _FILETIME_UNIX) / 1e7))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    tail = f"{rest // 60:02d}:{rest % 60:02d}"
    if days:
        return f"{days:02d}-{hours:02d}:{tail}"
    return f"{hours:02d}:{tail}" if hours else tail


def live_sessions() -> Optional[list[tuple[int, str, Optional[str]]]]:
    """(pid, age, folder) per live session; ``None`` when the table cannot be read."""
    table = process_table()
    if table is None:
        return None
    now = time.time()
    found = place(table, session_records(config_dirs()))
    return [(pid, etime(table[pid].started, now), cwd) for pid, cwd in sorted(found.items())]


def stdin_ready(seconds: float) -> bool:
    """Whether a read of stdin will return: ``select`` for a Windows pipe.

    ``select`` takes only sockets there and raises on anything else.  A stdin
    that is no pipe, or whose writer has gone, refuses the peek, and a read of
    it returns at once.
    """
    import msvcrt
    from ctypes import wintypes as w

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.PeekNamedPipe.argtypes = [w.HANDLE, ctypes.c_void_p, w.DWORD, *[ctypes.POINTER(w.DWORD)] * 3]
    handle = msvcrt.get_osfhandle(sys.stdin.fileno())
    waiting = w.DWORD()
    deadline = time.perf_counter() + seconds
    while k.PeekNamedPipe(handle, None, 0, None, ctypes.byref(waiting), None):
        if waiting.value:
            return True
        if time.perf_counter() > deadline:
            return False
        time.sleep(0.01)
    return True
