"""PSI's HRPT and DMC file, FullProf's ``Ins = 8``: a counts block, then a σ block.

Spec: J. Rodríguez-Carvajal, *An Introduction to the Program FullProf 2000*
(Laboratoire Léon Brillouin, July 2001), section ``FILE.dat``, ``Ins = 8``,
"Data from DMC at Paul Scherrer Institute", which prints the Fortran that reads
the file.  PSI's HRPT page says the beamline supplies its data "in the format #8
for Fullprof", and its NAC8 standard's ``.pcr`` sets ``Ins = 8``.  The table of
facts, with the source of each, is ``tests/data/README.md`` § PSI HRPT pattern
files.  GSAS-II 5.8.4 has no importer for this layout.

The shape (issue #2019, read off PSI's NAC8 standard)::

    HRPT, <sample>, …                                    title
    lambda=  1.88600, T= 298.998, dT=  0.121, Date='…'   λ and temperature
      3.550   0.050 164.500 12000000., sample="…"        Ti, step, Tf, monitor
      1188.0  1102.0 …                                   npts counts, (10F8.0)
        34.5    33.2 …                                   npts σ, (10F8.0)
    Filelist=…                                           key=value lines

**The point count is the manual's**, ``npts = INT((Tf − Ti)/step + 1.005)``.
The file must hold exactly 2·npts values, each block on rows of ten bar its
last, and the σ block starts a new line: the manual reads each block with its
own ``READ(i_dat,'(10F8.0)')``.  Anything else is refused by name, since
FullProf would read it differently (a formatted read takes ten fields from
every line, and reads a short line's missing fields as zeros).

**A field is eight characters, read by column**, as GSAS's ESD bank is
(``io/CLAUDE.md``, the ``gsas`` row).  A value that fills its field fuses with
its neighbour in a whitespace split.  A row whose eight-character fields are not
each one number is refused naming the line, since read by token it might be
right and read by column it might not.

**σ is the file's.**  The manual squares each value of the second block into
the variance, so the block holds σ, and PSI's page says the esds are not √y.
No Poisson fallback is taken.  A σ of zero or below is left to
``read_pattern``'s hook, which takes the point out of the fit and names it.

**Line 2 is the claim.**  The manual reads lines 1 and 2 as free text, so the
``lambda=`` line is PSI's writer and not the format.  It is the content that
tells this file from FullProf's ``Ins = 0`` layout within the bounded head; the
2·npts count would need the whole file.  So this reader sits directly above
``fullprof_ins0`` in the registry.  A PSI file without that line falls to
``fullprof_ins0``, which refuses it naming the value count and this reader.

**Metadata is recorded, never used**: line 1 as ``title``, ``lambda`` as
``wavelength``, ``T`` as ``temperature_k`` and line 3's ``sample="…"`` as
``sample``.  The file states no unit for ``T``; SINQ records kelvin, and the
NAC8 standard's 298.998 is its room-temperature run.  The format gives no
wavelength esd and no instrument model, so none is made up.  ``probe`` is
``neutron`` where the title opens with ``HRPT`` or ``DMC``: both are neutron
diffractometers at SINQ, and nothing else in the file says so, since FullProf
gives ``Ins = 8`` to a layout and not to a radiation.  The HRPT title is the
NAC8 standard's.  No DMC file has been seen.  Another title records none.  The
``key=value`` lines after the σ block are not read, as FullProf does not read them.

**The file states no axis**: the manual builds 2θ from Ti and the step.  So
this is § The axis is never trusted's fourth case, read as 2θ with no
diagnostic.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np

from ...schemas.common import Diagnostic
from ...schemas.pattern import PatternData
from .base import (
    HEAD_BYTES,
    PatternFormat,
    ascending,
    head,
    out_of_columns,
    pattern_data,
    stated_number,
)

#: One field of the ``(10F8.0)`` record: eight characters.
FIELD_CHARS = 8
#: Fields to a record in ``(10F8.0)``.
FIELDS_PER_ROW = 10

#: Line 2's opening, ``lambda=`` and a number, as PSI writes it.
_LAMBDA_LINE = re.compile(rb"^\s*lambda\s*=\s*[-+]?(\d|\.\d)", re.I)
#: ``key= value`` pairs on line 2, a value running to the next comma or the
#: next ``key=``, so a line written without commas still gives each value.
_PAIR = re.compile(r"(\w+)\s*=\s*(.*?)\s*(?=,|\s\w+\s*=|$)")
#: Line 3's ``sample="…"``.
_SAMPLE = re.compile(r"sample\s*=\s*\"([^\"]*)\"", re.I)


def _lines(raw: bytes) -> list[bytes]:
    """``raw`` split at LF, each line without its CR: a Fortran record each."""
    return [line.removesuffix(b"\r") for line in raw.split(b"\n")]


def _count_line(line: bytes) -> tuple[float, float, int] | None:
    """``(Ti, step, npts)`` from line 3, or ``None`` where it does not read.

    A list-directed read of three reals: commas separate as blanks do, and
    the rest of the line is skipped.
    """
    try:
        text = line.decode("ascii", errors="replace").replace(",", " ")
        start, step, end = (float(f) for f in text.split()[:3])
    except ValueError:
        return None
    if step == 0.0:
        return None
    span = (end - start) / step
    if not np.isfinite(span):
        return None
    npts = int(span + 1.005)
    return (start, step, npts) if npts >= 1 else None


def _is_numbers(line: bytes) -> bool:
    """Whether ``line`` is one or more whitespace-separated numbers."""
    try:
        fields = line.decode("ascii").split()
        [float(f) for f in fields]
    except (UnicodeDecodeError, ValueError):
        return False
    return bool(fields)


def _row(line: bytes) -> list[float] | None:
    """The values of a ``(10F8.0)`` record, or ``None`` where its columns do
    not each hold one number.

    A value out of its columns (:func:`~.base.out_of_columns`, the rule the
    GSAS ``ESD`` reader shares) is refused too: column and token reads split
    it differently (``1234.5678`` across a boundary reads as 1234.56 and 78).
    """
    text = line.decode("ascii").rstrip()
    fields = [text[i:i + FIELD_CHARS].strip()
              for i in range(0, len(text), FIELD_CHARS)]
    if len(fields) > FIELDS_PER_ROW or any(not f or len(f.split()) != 1
                                           for f in fields):
        return None
    if out_of_columns(text, FIELD_CHARS) is not None:
        return None
    try:
        return [float(f) for f in fields]
    except ValueError:
        return None


def looks_fullprof_ins8(p: Path) -> bool:
    """Whether the bounded head reads as PSI's title, ``lambda=`` line, count
    line and a first row in eight-character columns.

    The first row must hold the values the layout puts there, ten or the
    whole block where it is shorter.  Without that gate a three-column file
    with a ``lambda=`` line 2 and 8-character columns reads its first row as
    a count line of one point, and is claimed here and refused rather than
    read by ``xy``.
    """
    h = head(p)
    lines = _lines(h.raw)
    if len(h.raw) >= HEAD_BYTES:
        lines = lines[:-1]                 # the last may be cut by the bound
    if len(lines) < 4 or not _LAMBDA_LINE.match(lines[1]):
        return False
    c = _count_line(lines[2])
    if c is None or not _is_numbers(lines[3]):
        return False
    row = _row(lines[3])
    return row is not None and len(row) == min(FIELDS_PER_ROW, c[2])


def _shown(line: bytes) -> str:
    text = line.decode("latin-1").strip()
    return text if len(text) <= 60 else text[:59] + "…"


def read_fullprof_ins8(path: str | Path, *,
                       diagnostics: list[Diagnostic] | None = None
                       ) -> PatternData:
    """A PSI ``Ins = 8`` file: the count line's range, the counts and the file's σ.

    Raises ``ValueError`` naming the file where line 3 is not a count line,
    where a data row is not ten eight-character fields, where the file does
    not hold exactly two blocks of the count line's number of values on rows
    of ten.  Lines after the data are not read, as FullProf reads none.
    """
    p = Path(path)
    lines = _lines(p.read_bytes())
    if len(lines) < 3 or (c := _count_line(lines[2])) is None:
        raise ValueError(
            f"{p.name}: line 3 does not read as a FullProf Ins = 8 count line "
            f"(2θ start, step and end), so the file is refused.")
    start, step, npts = c
    rows: list[tuple[int, list[float]]] = []      # (line number, values)
    end = len(lines)
    for n, line in enumerate(lines[3:], 4):
        if not _is_numbers(line):
            end = n
            break
        values = _row(line)
        if values is None:
            raise ValueError(
                f"{p.name}: line {n} ({_shown(line)!r}) is not up to ten "
                f"numbers in fields of {FIELD_CHARS} characters, one to a "
                f"field, the layout FullProf reads (10F8.0), so the file is "
                f"refused. A line out of its columns can read as different "
                f"numbers by column and by whitespace.")
        rows.append((n, values))
    held = sum(len(v) for _, v in rows)
    if held != 2 * npts:
        stray = next((n for n, line in enumerate(lines[end:], end + 1)
                      if _is_numbers(line)), None)
        one_block = (f" That is one block of {npts}, the shape of FullProf's "
                     f"Ins = 0 layout, which holds no σ: the fullprof_ins0 "
                     f"reader reads such a file when its line 2 does not "
                     f"open with lambda=."
                     if held == npts and stray is None else "")
        after = (f" Line {end} ({_shown(lines[end - 1])!r}) ended the data, "
                 f"and the rows of numbers from line {stray} on are not read."
                 if stray is not None else "")
        raise ValueError(
            f"{p.name}: the count line on line 3 gives {npts} points "
            f"({start:g}° to {start + step * (npts - 1):g}° at {step:g}°), so "
            f"the file should hold {2 * npts} values, {npts} counts then "
            f"{npts} σ. It holds {held}, so the file is refused. A wrong step "
            f"would put every point at the wrong 2θ.{one_block}{after}")
    per_block = -(-npts // FIELDS_PER_ROW)
    last = npts - FIELDS_PER_ROW * (per_block - 1)
    want = ([FIELDS_PER_ROW] * (per_block - 1) + [last]) * 2
    for (n, values), k in zip(rows, want):
        if len(values) != k:
            raise ValueError(
                f"{p.name}: line {n} holds {len(values)} values where the "
                f"layout puts {k}: each block of {npts} values is ten to a "
                f"line, the σ block starting a new line, so the file is "
                f"refused. FullProf would read this file differently.")
    flat = np.array([v for _, vs in rows for v in vs], dtype=np.float64)
    y, sigma = flat[:npts], flat[npts:]
    x = start + step * np.arange(npts, dtype=np.float64)
    tt, y, sig = ascending(x, y, sigma, path=p, fmt=FULLPROF_INS8,
                           diagnostics=diagnostics)
    return pattern_data(p, tt, y, sig, source_file=p.name,
                        format="fullprof_ins8", **_header(lines))


#: A title opening with the name of one of SINQ's two neutron powder
#: diffractometers, as a word of its own.
_NEUTRON_TITLE = re.compile(r"(?:HRPT|DMC)(?![A-Za-z0-9])")


def _header(lines: list[bytes]) -> dict[str, object]:
    """Line 1's title, line 2's λ and T, line 3's sample, where each reads."""
    text = [line.decode("utf-8", errors="replace").strip() for line in lines[:3]]
    text[0] = text[0].removeprefix("﻿")        # a byte-order mark is no title
    pairs = {k.lower(): v.strip() for k, v in _PAIR.findall(text[1])}
    sample = _SAMPLE.search(text[2])
    return {"title": text[0] or None,
            "probe": "neutron" if _NEUTRON_TITLE.match(text[0]) else None,
            "wavelength": stated_number(pairs.get("lambda")),
            "temperature_k": _number(pairs.get("t")),
            "sample": sample.group(1).strip() or None if sample else None}


def _number(value: str | None) -> float | None:
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


FULLPROF_INS8 = PatternFormat(
    name="fullprof_ins8",
    title="PSI HRPT and DMC counts and σ, FullProf Ins = 8 (.dat)",
    extensions=(".dat",),
    sniff=("a title line, a line opening lambda=, a line of 2θ start, step and "
           "end, then the counts and then their σ, ten to a line in fields of "
           "8 characters (FullProf's Ins = 8, as PSI's HRPT writes it). A file "
           "not holding exactly twice the count line's number of points is "
           "refused"),
    sigma=("the file's σ block, the beamline's esds; a σ of zero or below "
           "has no weight and leaves the fit"),
    options=("nonpositive_sigma",),
    matches=looks_fullprof_ins8,
    read=read_fullprof_ins8,
)
