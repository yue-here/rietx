"""FullProf ``Ins = 0`` — a start, step and end line, then the counts in free format.

Spec: J. Rodríguez-Carvajal, *An Introduction to the Program FullProf 2000*
(Laboratoire Léon Brillouin), section ``FILE.dat``, ``Ins = 0``, which prints the
Fortran that reads the file.  FullProf is closed, so where the manual is silent
the fact was measured on FullProf 8.20 run as a black box, and on the nine files
of a public deposit written by WinPLOTR ("INSTRM_0").  The table of facts, with
the source of each, is ``tests/data/README.md`` § FullProf ``Ins = 0`` pattern
files.  GSAS-II 5.8.4 reads the same layout (its importer ``G2pwd_FP.py``).

The shape::

    ! INSTRM_0 file created by WinPLOTR       header: any lines that do not
    !  Initial format: …                      read as the count line
       4.635370   0.150000   136.335373       Ti, step, Tf
        8787    9137    8858 …                npts counts, any number to a line

**A header line is any line before the count line.**  FullProf reads each line
for three reals and skips the line when the read fails, so a header needs no
``!``.  That is what lets WinPLOTR's header through: its ``Initial format`` line
carries bytes from an uninitialised buffer, NULs in eight of the deposit's nine
files and a bare LF in one, which splits the line in two.  This reader does the
same.  A line whose three numbers give fewer than four points is skipped as
header too, as in FullProf.

**The count line states the number of points, and so does the data.**
``npts = INT((Tf - Ti)/step + 1.5)`` is the manual's.  A file holding another
number of values is refused, naming both.  FullProf refuses too few and ignores
the rest of too many, but the ``.pcr`` tells FullProf the layout, and nothing
tells this reader.  Read to ``npts`` and no further, FullProf's own ``Ins = 1``
example (a counter number before each count) and a ``.spr`` file returned a
pattern of garbage.  So the count is the gate (``io/CLAUDE.md`` § The stored
number need not be the measured one).  It costs one real file: FullProf's
``rutana.dat`` states 20-99° at 0.01° and holds 8001 values, to 100°, and is
refused.  Eleven other example files in FullProf 8.20's distribution read, and
the three run through FullProf (``hmt``, ``urea``, ``pbsox``) give its point
counts.

**σ is √y, as FullProf assigns it, and a count of zero or below has no weight.**
The manual's code for ``Ins = 0`` sets no variance.  FullProf 8.20's R_exp
halves when every count is multiplied by 4, which is ``var = y``.  It reports a
count of 0 or −5 as "Intensity fixed to 1.0 and variance to 1E6".  So σ is √y
where y > 0 and 0 elsewhere.  ``read_pattern``'s hook then leaves such a point
out of the fit and names it (``PATTERN_SIGMA_NONPOSITIVE``), with the value kept
as written.  Seven of the deposit's nine files end in a count of 0 that the
Poisson fallback √max(y, 1) would weight as a measured zero.

**The file states no axis.**  Ti may be a 2θ, a flight time or an energy, and
the ``.pcr`` says which.  So this is § The axis is never trusted's fourth case:
read as 2θ, emitting nothing, and ``read_pattern``'s range check refuses a
flight time past 180°.  A ``BANK`` line, the manual's Argonne flight-time
variant, never reaches here: the ``gsas`` reader claims it first.

**WinPLOTR's header lines are comments.**  ``WAVE (A): 1.54060`` is WinPLOTR's
own value, written into files measured at 2.436 Å, so it is not recorded as a
wavelength.  WinPLOTR's line ``Sigmas will not be rigourously right`` is the file
saying that σ = √y does not hold for its values.  That one is reported
(``PATTERN_INTENSITY_SCALED``), quoting the line.
"""

from __future__ import annotations

import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

import numpy as np

from ...schemas.common import Diagnostic
from ...schemas.pattern import PatternData
from .base import HEAD_BYTES, PatternFormat, ascending, head, pattern_data

#: FullProf skips a line whose three numbers give fewer points than this
#: (``IF(npts < 4) CYCLE``, the manual's ``Ins = 0`` code).
_MIN_POINTS = 4

#: WinPLOTR's warning that the values it converted are not counts.
_SIGMA_WARNING = re.compile(rb"sigmas?\s+will\s+not\s+be\s+rig", re.I)

#: WinPLOTR's record of the file it converted from.
_INITIAL_FILE = re.compile(rb"^\s*!\s*Initial\s+file\s*:\s*(\S.*?)\s*$", re.I)


def _fields(line: bytes, commas: bool = True) -> list[str]:
    """``line``'s fields: whitespace and commas separate, as in a Fortran
    list-directed read.  Raises ``UnicodeDecodeError`` on a byte past ASCII.

    The sniff passes ``commas=False``.  A decimal comma (``10,5``) then fails
    to read as a number, and the file reaches ``xy``, which refuses it by name.
    """
    text = line.decode("ascii")
    return (text.replace(",", " ") if commas else text).split()


def _numbers(line: bytes, commas: bool = True) -> list[str] | None:
    """The fields of ``line`` if every one is a number, else ``None``."""
    try:
        fields = _fields(line, commas)
        [float(f) for f in fields]
    except (UnicodeDecodeError, ValueError):
        return None
    return fields


def _count_line(line: bytes, commas: bool = True
                ) -> tuple[float, float, int] | None:
    """``(Ti, step, npts)`` if ``line`` reads as FullProf's count line, else ``None``.

    The first three fields must be numbers.  Anything after them is ignored, as
    FullProf ignores it.
    """
    try:
        start, step, end = (float(f) for f in _fields(line, commas)[:3])
    except (UnicodeDecodeError, ValueError):
        return None
    if step == 0.0:
        return None
    span = (end - start) / step       # inf where a field is, or it overflows
    if not np.isfinite(span):
        return None
    npts = int(span + 1.5)
    return (start, step, npts) if npts >= _MIN_POINTS else None


def _lines(raw: bytes) -> list[bytes]:
    """``raw`` split at LF, each line without its CR: a Fortran record each."""
    return [line.removesuffix(b"\r") for line in raw.split(b"\n")]


def looks_fullprof_ins0(p: Path) -> bool:
    """Whether the bounded head reads as a header, a count line and rows of counts.

    Rows of numbers must follow the count line, as far as the first line that
    is not one (the reader refuses such a line by name).  Two negative gates
    keep a table of columns out.  Where the rows after it are as wide as the count
    line, the count line is one row of a table (a TOPAS hkl list has one).
    Where the first fields of three or more rows are finite, strictly monotone
    and step by one constant, to the precision they are printed at, they are
    an abscissa and not counts (a column file below a start-step-end line).
    """
    h = head(p)
    lines = _lines(h.raw)
    if len(h.raw) >= HEAD_BYTES:
        lines = lines[:-1]                 # the last may be cut by the bound
    for i, line in enumerate(lines):
        if _count_line(line, commas=False) is None:
            continue
        rows: list[list[str]] = []
        for x in lines[i + 1:]:
            r = _numbers(x, commas=False)
            if r is None:          # the reader names such a line, so stop
                break
            if r:
                rows.append(r)
        if not rows:
            return False
        widths = Counter(len(r) for r in rows)
        if widths.most_common(1)[0][0] == len(_fields(line, commas=False)):
            return False
        firsts = np.array([float(r[0]) for r in rows])
        steps = np.diff(firsts)
        # An abscissa is finite and strictly monotone: a NaN or a repeated
        # first field is a count, and counts 3, 4, 4, 5 step by one constant
        # to the unit below without being one.
        if (len(steps) < 2 or not np.isfinite(firsts).all()
                or not (steps * steps[0] > 0.0).all()):
            return True
        # Two printed values each carry half a unit of their last digit, so a
        # printed step is good to one unit (0.0167113° printed to four places
        # steps 0.0167 and 0.0168).  Slack of 1 % above that unit.
        unit = max(10.0 ** Decimal(r[0]).as_tuple().exponent for r in rows)
        return not np.allclose(steps, steps[0], rtol=0.0, atol=1.01 * unit)
    return False


def read_fullprof_ins0(path: str | Path, *,
                       diagnostics: list[Diagnostic] | None = None
                       ) -> PatternData:
    """A FullProf ``Ins = 0`` file: the count line's range, and σ = √y.

    Raises ``ValueError`` naming the file where no line reads as a count line,
    where a line after it is not a row of numbers, or where the number of
    values after it is not the count line's.
    """
    p = Path(path)
    lines = _lines(p.read_bytes())
    found = next(((n, c) for n, line in enumerate(lines)
                  if (c := _count_line(line)) is not None), None)
    if found is None:
        raise ValueError(
            f"{p.name}: no line reads as a FullProf Ins = 0 count line (2θ "
            f"start, step and end, giving at least {_MIN_POINTS} points).")
    at, (start, step, npts) = found
    other = ("A file in another of FullProf's layouts (Ins other than 0) is "
             "not read by this reader. PSI's Ins = 8 file is read by the "
             "fullprof_ins8 reader when its line 2 opens with lambda=.")
    values: list[float] = []
    for n, line in enumerate(lines[at + 1:], at + 2):
        fields = _numbers(line)
        if fields is None:
            shown = line.decode("latin-1").strip()
            shown = shown if len(shown) <= 60 else shown[:59] + "…"
            raise ValueError(
                f"{p.name}: line {n} ({shown!r}) is not a row of numbers. "
                f"Everything after the count line on line {at + 1} is read as "
                f"intensities, so the file is refused. {other}")
        values.extend(float(f) for f in fields)
    if len(values) != npts:
        # FullProf reads npts values and ignores the rest, but it is told the
        # layout by the .pcr.  Here the count is what tells an Ins = 0 file
        # from another layout: read to npts, FullProf's own Ins = 1 example
        # (a counter number before each count) returns garbage.
        raise ValueError(
            f"{p.name}: the count line on line {at + 1} gives {npts} points "
            f"({start:g}° to {start + step * (npts - 1):g}° at {step:g}°), "
            f"and the file holds {len(values)} values after it, so the file "
            f"is refused. A wrong step would put every point at the wrong 2θ. "
            f"{other} If the file is Ins = 0, correct the count line's end "
            f"angle or the data.")
    y = np.asarray(values, dtype=np.float64)
    x = start + step * np.arange(npts, dtype=np.float64)
    sigma = np.sqrt(np.where(y > 0.0, y, 0.0))
    if diagnostics is not None:
        _sigma_warning(p, lines[:at], diagnostics)
    tt, y, sig = ascending(x, y, sigma, path=p, fmt=FULLPROF_INS0,
                           diagnostics=diagnostics)
    return pattern_data(p, tt, y, sig, source_file=p.name,
                        format="fullprof_ins0")


def _sigma_warning(p: Path, header: list[bytes],
                   diagnostics: list[Diagnostic]) -> None:
    """``PATTERN_INTENSITY_SCALED`` where the header says its σ will not be right."""
    hit = next((n for n, line in enumerate(header, 1)
                if _SIGMA_WARNING.search(line)), None)
    if hit is None:
        return
    said = header[hit - 1].decode("latin-1").strip(" !\t")
    source = next((m.group(1).decode("latin-1") for line in header
                   if (m := _INITIAL_FILE.match(line))), None)
    # the name alone: the converter writes the converting machine's whole path
    name = source.replace("\\", "/").rsplit("/", 1)[-1] if source else None
    origin = (f" It was converted from {name!r}, the header says." if name
              else "")
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_INTENSITY_SCALED",
        message=(f"{p.name}: line {hit} of the header says {said!r}. This "
                 f"format carries no σ, so σ is √y, as FullProf takes it, and "
                 f"the file says that σ is not right for its values.{origin}"),
        where=["sigma"],
        suggestion="Read the original file if you have it, or supply the esds."))


FULLPROF_INS0 = PatternFormat(
    name="fullprof_ins0",
    title="FullProf Ins = 0 counts (.dat)",
    extensions=(".dat",),
    sniff=("header lines, then a line of 2θ start, step and end, then the "
           "counts in free format, any number to a line (WinPLOTR's INSTRM_0). "
           "The file states no axis, so 2θ is assumed. A number of counts "
           "other than the count line's is refused"),
    sigma=("√y, as FullProf assigns it; a count of zero or below has no weight "
           "and leaves the fit, as in FullProf"),
    options=("nonpositive_sigma",),
    matches=looks_fullprof_ins0,
    read=read_fullprof_ins0,
)
