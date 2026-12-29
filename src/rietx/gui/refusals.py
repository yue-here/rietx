"""What the window says of a file it cannot load (WP-2432).

A reader's exception is written for a caller with the call in front of them.
The person at the window chose a file, so what they read is what the file is and
what to do, in a sentence each. The reader's own words travel beside it and the
page folds them under Details.

Every sentence is here, so one read covers the set. Which one applies is decided
from the file's content or the exception's type, and never from a reader's
wording: a reworded exception must not change what a person is told. A suffix
counts only for a zip too damaged to list, where nothing else is left to read.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

#: What marks each instrument file this window reads, by content, since a
#: browser hands over whatever a person named the file: a GSAS ``.prm`` is
#: ``INS`` records, a GSAS-II ``.instprm`` opens with its own comment or, with
#: that edited off, still states a powder ``Type``, and rietx writes a tag.
_INSTRUMENT_FILES = {
    "gsas": re.compile(rb"^INS\s", re.M),
    "gsas2": re.compile(rb"^(#GSAS-II instrument parameter|Type\s*:\s*P[NX])", re.M),
    "rietx": re.compile(rb'^\s*\{[^{]*"instrument_profile"\s*:'),
}

#: A CIF opens a data block at the start of a line, after a byte-order mark in
#: a file some editors saved.
_DATA_BLOCK = re.compile(rb"^(?:\xef\xbb\xbf)?[^\S\n]*data_", re.M | re.I)

#: The tags that carry a measured profile, in either spelling of the dictionary.
_MEASURED = re.compile(rb"^[^\S\n]*_pd_(meas|proc)[._](intensity|counts)", re.M | re.I)

_CELL = ("length_a", "length_b", "length_c", "angle_alpha", "angle_beta", "angle_gamma")

#: The formats ``read_pattern`` recognises in order to decline.
_DECLINED = {
    "peak_list": "is a peak list, not a pattern. Choose the measured scan.",
    "dif_peaklist": "is a peak list, not a pattern. Choose the measured scan.",
    "total_scattering": "is total-scattering data, not a pattern. Choose the measured scan.",
    "raw_unclaimed": "is a .raw format rietx does not read. "
                     "Export it as a text file (.xy) and choose that.",
}


def empty(name: str, kind: str) -> str:
    """A file of no bytes, or of blank space alone."""
    again = "Export" if kind == "pattern" else "Download"
    return f"{name} is empty. {again} it again."


def too_large(name: str, size: int, limit: int) -> str:
    mb = 1024 * 1024
    # rounded up, so a file one byte over never reads as the limit itself
    return (f"{name or 'This file'} is {math.ceil(size / mb)} MB. The window loads files up to "
            f"{limit / mb:.0f} MB. Create the project in Python, then open it here.")


def not_held(name: str = "") -> str:
    """A token from before the program was restarted."""
    return f"{name or 'This file'} is no longer loaded. Choose it again."


def instrument_kind(raw: bytes) -> str | None:
    """``"gsas"``, ``"gsas2"`` or ``"rietx"`` for an instrument file, else ``None``."""
    return next((k for k, mark in _INSTRUMENT_FILES.items() if mark.search(raw)), None)


#: Vendor scans that are zip archives inside.
_ZIPPED_SCANS = (".brml", ".rasx")


def _numbers(raw: bytes) -> int:
    """How many lines are a row of numbers, two or more: a data point each."""
    count = 0
    for line in raw.splitlines():
        fields = re.split(rb"[\s,;]+", line.strip())
        try:
            count += len([float(f) for f in fields if f]) >= 2
        except ValueError:
            continue
    return count


def pattern(name: str, path: Path, fmt=None, *, options: bool = False,
            exc: Exception | None = None) -> str:
    """A file chosen as the measured pattern. ``fmt`` is the format that claimed
    it, ``options`` says a person set how it is read, and ``exc`` is what its
    reader raised."""
    from ..io.formats.base import NotTwoTheta, _unmarked_utf16

    raw = Path(path).read_bytes()
    if not raw.strip():
        return empty(name, "pattern")
    if instrument_kind(raw):
        return f"{name} is an instrument file, not a pattern. Load it under Instrument."
    if fmt is not None and fmt.name in _DECLINED:
        return f"{name} {_DECLINED[fmt.name]}"
    if isinstance(exc, NotTwoTheta):  # never "export it as text": see the class
        return f"{name} is not a 2θ scan. Choose the powder scan."
    if options:
        return f"{name} cannot be read with this setting. Change it and try again."
    if _DATA_BLOCK.search(raw) and not _MEASURED.search(raw):
        if b"_atom_site" in raw:
            return f"{name} has no measured pattern. Add it under Phases."
        return f"{name} has no measured pattern. Choose the data file from your diffractometer."
    text = fmt is None or fmt.name == "xy"
    suffix = Path(path).suffix.lower()
    archive = fmt is not None and fmt.name == "zip_collection"
    if text and _unmarked_utf16(raw):
        return f"{name} is saved as UTF-16 text. Save it as UTF-8 and try again."
    if text or (archive and suffix not in (".zip", *_ZIPPED_SCANS)):
        rows = _numbers(raw) if text and b"\0" not in raw else 0
        if not rows and text and _numbers(raw.replace(b'"', b" ")):
            return f"{name} has quotes around its numbers. Export it without quotes."
        if not rows:
            return (f"{name} is not a pattern file. "
                    "Choose the data file from your diffractometer.")
        if rows == 1:
            return one_point(name)
        return f"{name} could not be read. Check its columns of 2θ and intensity."
    if archive and suffix == ".zip":
        return f"{name} could not be read. Unzip it and choose one data file."
    if fmt.name == "pdcif":
        return f"{name} could not be read as a pattern. Download it again."
    return f"{name} could not be read. Copy it again, or see Details."


def one_point(name: str) -> str:
    return f"{name} has one data point. Choose a file with the whole scan."


def flight_time(name: str) -> str:
    """A time-of-flight pattern, which ``Refinement.fit`` takes and a project does not."""
    return f"{name} is a time-of-flight pattern. Fit it from Python."


def cif(name: str, path: Path) -> str:
    """A file chosen as a phase."""
    import gemmi

    raw = Path(path).read_bytes()
    if raw.startswith(b"\x1f\x8b"):
        return f"{name} could not be read. Unzip it and choose the CIF."
    if not raw.strip():
        return empty(name, "cif")
    if instrument_kind(raw):
        return f"{name} is an instrument file, not a CIF. Load it under Instrument."
    if not _DATA_BLOCK.search(raw):
        return f"{name} is not a CIF. Choose a CIF with atom positions."
    try:
        doc = gemmi.cif.read_string(raw.decode("utf-8", "replace"))
    except (ValueError, RuntimeError):
        return f"{name} could not be read as a CIF. Download it again."
    # both spellings of a tag as one: _atom_site.fract_x is _atom_site_fract_x
    blocks = [{tag.lower().replace(".", "_") for tag in _tags(block)} for block in doc]
    sites = sum("_atom_site_fract_x" in tags for tags in blocks)
    if sites > 1:
        return f"{name} holds {sites} structures. Save each one as its own CIF."
    if not sites:
        if _MEASURED.search(raw):
            return f"{name} has a measured pattern and no atoms. Load it under Pattern."
        return f"{name} has no atoms. Choose a CIF with atom positions."
    stated = {tag for tags in blocks for tag in tags}
    if not any(f"_cell_{item}" in stated for item in _CELL):
        return f"{name} has no unit cell. Choose a complete CIF."
    if any(_unusable(block) for block, tags in zip(doc, blocks)
           if "_atom_site_fract_x" in tags):
        return f"{name} has an unusable unit cell. Details says what to correct."
    return f"{name} could not be read as a structure. Details says what to correct."


def _unusable(block) -> bool:
    """Whether a cell value the block states is no length or no angle. One it
    leaves out is not: symmetry may give it."""
    import gemmi

    for item in _CELL:
        value = block.find_value(f"_cell_{item}") or block.find_value(f"_cell.{item}")
        if value is None or gemmi.cif.is_null(value):
            continue
        # NaN, which text that is not a number gives, fails both
        if not 0.0 < gemmi.cif.as_number(value) < (180.0 if "angle" in item else math.inf):
            return True
    return False


def _tags(block) -> list[str]:
    out = []
    for item in block:
        if item.pair is not None:
            out.append(item.pair[0])
        elif item.loop is not None:
            out.extend(item.loop.tags)
    return out


def instrument(name: str, path: Path) -> str:
    """A file chosen as the instrument."""
    raw = Path(path).read_bytes()
    if not raw.strip():
        return empty(name, "instrument")
    kind = instrument_kind(raw)
    if kind == "rietx":
        return f"{name} is a rietx instrument file that could not be read. Save it again from rietx."
    if kind:
        program = "GSAS" if kind == "gsas" else "GSAS-II"
        return (f"{name} is a {program} instrument file with a setting rietx does not read. "
                "Type the instrument's values instead.")
    return (f"{name} is not an instrument file. "
            "Choose a rietx .json, or a GSAS .prm or .instprm.")


def flight_time_instrument(name: str) -> str:
    return (f"{name} describes a time-of-flight instrument. "
            "Choose one with a fixed wavelength.")
