"""Whether a user's text can name a file on every system.

A series label, a project name and a phase name each name a file, and the
folder they name it in is copied between systems.  The gate is a test and never
a sanitiser (WP-1205): a cleaned name is one the caller did not write and cannot
look up.  Windows' rules are the narrow ones (Microsoft, *Naming Files, Paths,
and Namespaces*), and one of them fails without an error: a colon opens an
alternate data stream, so the text lands under a file that reads as empty.
"""

from __future__ import annotations

import re

#: the characters some system refuses in a file name or reads as a path
FORBIDDEN = "/\\:*?\"<>|"
#: a file name's limit is 255 bytes; this leaves room for a suffix
MAX_BYTES = 200
#: Windows opens these as devices, whatever suffix follows and in either case
_DEVICE = re.compile(r"(CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])\s*(\.|$)", re.IGNORECASE)


def why_not(name: str) -> str | None:
    """Why ``name`` cannot begin a file name on every system, or None where it can.

    The caller adds the suffix, so a trailing dot or space is no fault here.
    """
    bad = sorted({c for c in name if c in FORBIDDEN or ord(c) < 32})
    if not name.strip():
        return "it is empty"
    if bad:
        return (f"it holds {' '.join(c if c in FORBIDDEN else repr(c) for c in bad)}, "
                "and a file name holds no control character and none of "
                f"{' '.join(FORBIDDEN)}")
    if len(name.encode("utf-8")) > MAX_BYTES:
        return f"it is longer than {MAX_BYTES} bytes"
    if m := _DEVICE.match(name):
        return f"Windows keeps the name {m.group(1)} for a device"
    return None
