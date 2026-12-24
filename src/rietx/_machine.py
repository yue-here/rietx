"""Whether a record was written on this computer (WP-2404).

A window's record, a project's claim and a run's status each name the computer
that wrote them, because a process id or a local address means nothing on another
one.  macOS takes its host name from the network it joins, so there the name
alone calls an open window another computer's.  Each file therefore carries
:func:`machine_id` beside the name.
"""

from __future__ import annotations

import functools
import hashlib
import socket
import sys


@functools.cache
def machine_id() -> str | None:
    """An id this Mac keeps under any name; ``None`` on another system.

    Hashed, since a project's files travel and the id itself names the hardware.
    Linux has ``/etc/machine-id``, which the cloned nodes of a cluster can share:
    trusting it would send a window's key to another node's port (WP-2403).
    There, and on Windows, joining a network does not rename the computer.
    """
    if sys.platform != "darwin":
        return None
    import ctypes

    class Timespec(ctypes.Structure):
        _fields_ = [("seconds", ctypes.c_long), ("nanoseconds", ctypes.c_long)]

    raw = (ctypes.c_ubyte * 16)()
    try:
        if ctypes.CDLL(None).gethostuuid(raw, ctypes.byref(Timespec(1, 0))) != 0:
            return None
    except (OSError, AttributeError):
        return None
    return hashlib.sha256(b"rietx" + bytes(raw)).hexdigest()[:16]


def is_here(host: str | None, machine: str | None) -> bool:
    """Whether this computer wrote a record naming ``host`` and ``machine``.

    A record of an earlier rietx has no ``machine``, and its name decides.
    """
    if machine is not None and machine_id() is not None:
        return machine == machine_id()
    return host == socket.gethostname()
