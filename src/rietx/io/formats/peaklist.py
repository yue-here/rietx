"""``.pks`` / ``.udi`` — peak lists, declined on their name and saying so.

Stoe writes ``.pks`` and PANalytical writes ``.udi``; both are tables of
*reflections* rather than measured profiles, which is the same objection
``dif.py`` makes and for the same reason: refining against a few dozen delta
functions fits every background coefficient, width and scale to a picture of a
diffractogram and reports a plausible Rwp for it.

**What is different here is the evidence, and it is worth being explicit
about.**  ``.dif`` is matched on *content* — an hkl triple per row — because
real ``.dif`` files were available to write that test against.  No ``.pks`` or
``.udi`` sample could be obtained from anywhere, so the positive test cannot be
written and this entry matches on the **suffix**.  That is a weaker claim and
the refusal says so rather than implying a content test it did not do.

**The escape is kept, because a suffix is a filename.**  ``dif.py``'s docstring
is explicit that "a real profile that someone named ``.dif`` still falls
through to the ASCII reader and opens", and dropping that here would make a
genuine two-column scan a lab happened to name ``.pks`` unopenable.  So the
gate is negative: refuse on the suffix **unless** the file reads as a plain
two-column profile, in which case nothing is claimed and it reaches ``xy``.
"Plain" is the whole of the test — every non-comment line in the bounded head
being a row of two or three numbers — and a peak list fails it on its header
alone.  **Comment** means what ``xy`` means by it, the same four markers, since
this gate's only job is to predict whether that reader would open the file: a
two-column export with a ``#`` header is the commonest shape there is, and
counting those lines against it closed the escape for exactly the files it was
written to let out.

**A file let out is still checked for a scan's one property**, an even step
(:func:`uneven_steps`).  Columns of plain numbers are what a bare peak list looks
like too, so a file whose positions step unevenly opens with
``PATTERN_MAY_BE_PEAK_LIST`` (``readers._peak_list_diagnostics``).

Revisit the day a real ``.pks`` or ``.udi`` turns up: with a sample the match
can become content-based like ``.dif``'s, and this module's whole reason for
being different disappears.
"""

from __future__ import annotations

import re
from decimal import Decimal
from pathlib import Path

import numpy as np

from ...schemas.pattern import PatternData
from .base import HEAD_BYTES, PatternFormat, head, looks_binary

#: The suffixes claimed.  ``.pks`` is Stoe's and ``.udi`` PANalytical's; the
#: refusal is one decision, so they are one entry rather than two modules.
SUFFIXES = (".pks", ".udi")

#: The comment markers ``xy.read_xy`` skips, mirrored deliberately rather than
#: re-chosen: this gate predicts whether *that* reader would open the file, so a
#: line it ignores may not be counted against it.
_COMMENT = ("#", "!", "'", "/", ";")

#: One plain number, in the forms ``float()`` accepts — ``.5`` and ``1.`` are
#: numbers to the reader this gate stands in for, so they are numbers here.
_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"

#: A row of two or three plain numbers — what a two-column profile is made of.
#: The separators and the trailing ``#``/``!`` comment are ``xy``'s own
#: (``xy._fields``), mirrored for the reason :data:`_COMMENT` is.
_NUMERIC_ROW = re.compile(
    rf"^\s*{_NUMBER}(?:[\s,;]+{_NUMBER}){{1,2}}(?:[\s,;]*|[\s,;]+[#!].*)$")

#: How many such rows before the file is a profile.  Low on purpose: the gate's
#: job is to let a real profile *out*, and no scan is shorter.  A peak list is
#: excluded by its header or its hkl columns; one with neither opens as a scan
#: from this many rows, and is named by its uneven steps.
_MIN_ROWS = 8


def _reads_as_plain_columns(p: Path) -> bool:
    """Whether the bounded head's first 200 non-comment lines are numeric rows."""
    h = head(p)
    if looks_binary(h):
        return False
    lines = [s for s in (line.strip() for line in h.text.splitlines())
             if s and not s.startswith(_COMMENT)]
    # the last line of a bounded read is usually cut mid-number, so it is not
    # evidence either way — but only when the read was *bounded*: a head that
    # reached the end of a short file has no cut line, and dropping one there
    # refused an eight-row profile for being seven rows long
    truncated = len(h.raw) >= HEAD_BYTES
    rows = lines[:-1] if truncated and len(lines) > 1 else lines
    # the first 200 rows decide: a footer below them is no peak list's header
    rows = rows[:200]
    if len(rows) < _MIN_ROWS:
        return False
    return all(_NUMERIC_ROW.match(s) for s in rows)


def uneven_steps(x: np.ndarray) -> bool:
    """Whether positions step by more than their own printing can explain.

    A scan steps by one amount.  A position printed to d decimals is off by at
    most half a unit in the last place, so a step is off by at most one unit and
    two steps of an even scan differ by at most two.  d is the most decimals any
    position carries, since a float has lost its trailing zeros.  A program that
    works positions out in single precision, as start + i × step, prints more
    digits than it holds: the product and the sum are each rounded, so a position
    is off by up to one of that precision's spacings and two steps differ by up
    to four.  A printed single-precision number carries both errors, so the bound is
    their sum.  Reflections differ by degrees, far past it."""
    x = np.asarray(x, dtype=np.float64)
    if x.size < 3:
        return False
    printed = 10.0 ** min(0, *(Decimal(repr(float(v))).normalize().as_tuple().exponent
                               for v in x))
    single = float(np.spacing(np.float32(np.abs(x).max())))
    steps = np.diff(x)
    return bool(steps.max() - steps.min() > 2.0 * printed + 4.0 * single)


def looks_peaklist(p: Path) -> bool:
    if p.suffix.lower() not in SUFFIXES:
        return False
    return not _reads_as_plain_columns(p)


def read_peaklist(path: str | Path, *, diagnostics=None) -> PatternData:
    """Always raises — the refusal *is* the behaviour (see the module docstring)."""
    p = Path(path)
    vendor = "Stoe" if p.suffix.lower() == ".pks" else "PANalytical"
    raise ValueError(
        f"{p.name} has a {p.suffix.lower()} suffix, which is a {vendor} **peak "
        "list** — a table of reflection positions and heights, not a measured "
        "profile, and this package refines against a profile. Refining against "
        "a few dozen delta functions fits every background coefficient, width "
        "and scale to a picture of a diffractogram and reports a plausible Rwp "
        "for it. This file was declined on its name: no such file was "
        "obtainable to write a content test against, so unlike .dif the check "
        "is the suffix and not the columns. If it really is a profile, it will "
        "open under any other name once it is plain two-column text — and if "
        "you want the cell from these positions, rietx.index_pattern takes "
        "positions and is the right tool for it")


PEAK_LIST = PatternFormat(
    name="peak_list",
    title="Peak list (.pks — Stoe, .udi — PANalytical)",
    extensions=SUFFIXES,
    sniff=("the suffix alone, unless the file reads as a plain two-column "
           "profile — no .pks or .udi sample was obtainable to write a content "
           "test against, so unlike .dif this claims nothing about the "
           "contents, and a real profile misnamed .pks still opens"),
    sigma="none — the file is refused before any σ question arises",
    refuses=("a table of reflections rather than a measured profile. Matched on "
             "the suffix, not on evidence, because no sample of either format "
             "could be obtained"),
    matches=looks_peaklist,
    read=read_peaklist,
)
