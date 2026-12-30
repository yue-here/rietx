"""Shared machinery for the pattern-format readers.

There is one module per format in this package, because a format's spec
citation, its parser, its ``sniff``/``sigma`` prose, its reader options and its
**licence fence** are one fact each and belong adjacent — ten fences in one file
drift.  What lives *here* is what more than one of them needs: the registry
entry they each construct, and the bounded head read every text sniff shares.
"""

from __future__ import annotations

import codecs
import re
import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import ValidationError as PydanticValidationError

from ..._nearmiss import did_you_mean
from ...schemas.common import Diagnostic
from ...schemas.pattern import (
    POISSON_FLOOR_COUNTS,
    AxisKind,
    IntensityBasis,
    PatternData,
)


@dataclass(frozen=True)
class ScanInfo:
    """One measurement inside a file that holds several, as a picker sees it.

    Most vendor formats store a *session* rather than a pattern: a low-angle
    scan and a high-angle one, a survey and a slow rescan of one peak, a series
    of temperatures.  Which of them is "the pattern" is the caller's choice, and
    a choice cannot be offered without saying what the alternatives are.

    Deliberately not a ``PatternData``: enumerating is what happens *before* a
    file is read, and materialising every scan to describe them would make
    opening a picker cost what opening the file costs, several times over.
    """

    index: int
    #: what the file itself calls this scan — its comment or sample name, else
    #: its axis and range.  Never invented: a picker showing "Scan 1" for both
    #: entries has told the user nothing they did not already know
    label: str
    n_points: int
    #: the range the scan **stepped through**, which is 2θ only when the scan is
    #: a 2θ scan.  A file may hold ranges that are not (a ``.uxd`` pole figure
    #: steps φ), and a picker has to show those in order for the person to pick
    #: something else — so the number is the stepped one and :attr:`label` is
    #: what says which axis it is on
    two_theta_range: tuple[float, float]
    #: the specimen temperature this scan records, where the format has such a
    #: field and the file filled it (WP-1110 item 17).  It is what distinguishes
    #: the scans of an in-situ reel from each other: without it an 82-range VT
    #: file enumerates as 82 identical labels, which is the thing :attr:`label`
    #: exists not to do.  ``None`` is "the file says nothing", never "ambient"
    temperature_k: float | None = None
    #: the spelling of ``PatternData.axis``, where the lister read the pattern
    #: and so knows it (a member of a zip): ``"tof"`` puts :attr:`two_theta_range`
    #: in µs.  ``None`` is "not stated", and the range is in degrees, of 2θ or of
    #: whichever axis :attr:`label` names
    axis: AxisKind | None = None


@dataclass(frozen=True)
class PatternFormat:
    """One format :func:`rietx.read_pattern` accepts, and how it is recognised.

    A registry rather than a chain of ``if``s inside ``read_pattern`` because
    three consumers need the *same* facts and each would otherwise restate them:
    the dispatch itself, ``capabilities()`` (which must say what this package
    can actually open — WP-1007), and a project's ``DataRef``, which records
    *which reader claimed the file* so re-opening reproduces the reader call and
    not merely the bytes (WP-1005).

    ``options`` names the reader keywords a caller may have supplied, because
    those have to be recorded and replayed too: a pdCIF holding both a ``_meas``
    and a ``_calc`` block (the NIST SRM certification files do) reads as a
    different pattern depending on ``block``.
    """

    name: str
    title: str
    #: conventional suffixes — informational except where ``sniff`` uses them
    extensions: tuple[str, ...]
    #: how the format is recognised, in words a UI can show
    sniff: str
    #: where per-point σ comes from, or how the Poisson fallback is reached
    sigma: str
    matches: Callable[[Path], bool]
    read: Callable[..., PatternData]
    options: tuple[str, ...] = field(default_factory=tuple)
    #: how to list the measurements this file holds, for a format that can hold
    #: several — ``None`` for one that cannot.  Kept in **biconditional** with
    #: ``"scan" in options`` by a meta-test: a format that lets a caller *choose*
    #: a scan must be able to say what there is to choose between, and one that
    #: cannot hold several has nothing to enumerate.  Two halves of one fact,
    #: written twice only because one is a keyword and the other a parser.
    scans: Callable[[Path], list[ScanInfo]] | None = None
    #: why this format is recognised **in order to be refused**, or ``None`` for
    #: one that reads.  One field rather than a side table, so ``capabilities()``
    #: stays honest without ``reader_formats`` meaning two things: an entry says
    #: for itself whether it is a reader or a refusal.
    refuses: str | None = None
    #: the module this format needs beyond the base install, or ``None`` when
    #: the base install reads it (WP-1316).  The entry stays registered without
    #: it, so the file is still *recognised* and refused by name with the install
    #: line, and ``capabilities()`` reports the format unavailable rather than
    #: dropping it: "we know this format and cannot open it here" is a different
    #: answer from "we have never heard of it"
    requires: str | None = None


@dataclass(frozen=True)
class ReaderOption:
    """One keyword :func:`rietx.read_pattern` accepts, declared as data.

    Two levels exist because an option is rarely one format's — the ``scan`` of
    a multi-scan vendor file will mean the same thing in five of them — and
    because a caller should not have to know which reader will claim a file in
    order to name one.  So the *vocabulary* lives here and each
    :class:`PatternFormat` names the subset it honours.

    That split is what makes a **typo** distinguishable from an option this
    particular file's format does not take.  The first is a caller error and
    raises; the second is normal — a UI carries a value across a file change —
    and is dropped, but *reported* (``READER_OPTION_IGNORED``), because an API
    caller who passed ``scan=2`` against a single-scan format believed they had
    selected something.

    ``kind`` exists because ``DataRef.options`` is ``dict[str, str]``: a scan
    round-trips through a project as ``"2"`` and has to reach the reader as the
    integer 2.
    """

    name: str
    kind: Literal["str", "int"]
    #: what the option does, in words a UI can put beside its control
    help: str

    def coerce(self, value: Any) -> Any:
        """``value`` as this option's type, or a refusal naming the option."""
        if self.kind == "int":
            try:
                return int(value)
            except (TypeError, ValueError):
                raise ValueError(f"reader option {self.name}= takes an integer, "
                                 f"got {value!r}") from None
        return str(value)


#: Every keyword ``read_pattern`` accepts, across all formats — the allowlist.
#: A meta-test pins it equal to the union of every ``PatternFormat.options``, so
#: neither half can grow an entry the other does not know about.
READER_OPTIONS: dict[str, ReaderOption] = {
    "axis": ReaderOption(
        name="axis", kind="str",
        help="what the x column is, declared by the caller: 'two_theta' (2θ "
             "in degrees) or 'tof' (a flight time in µs), the spellings of "
             "PatternData's own axis. For a file that states no unit, such as "
             "a time-of-flight bank with no header, whose numbers cannot say what "
             "they are. Recorded in the pattern's metadata as declared; a file "
             "stating a unit that contradicts it is refused, quoting both"),
    "bank": ReaderOption(
        name="bank", kind="int",
        help="which detector bank to read, by the number the file's own BANK "
             "record declares — a GSAS file commonly holds several, and a "
             "time-of-flight diffractometer *is* several (ISIS GEM writes "
             "six). Not a scan: banks are different detectors, each with its "
             "own scattering angle and calibration, so a file holding more "
             "than one is refused until one is named"),
    "block": ReaderOption(
        name="block", kind="str",
        help="the data block to read, by substring match on its name — a pdCIF "
             "carrying both a _meas and a _calc block is a different pattern "
             "depending on it"),
    "nonpositive_sigma": ReaderOption(
        name="nonpositive_sigma", kind="str",
        help="what a point whose esd is zero or negative becomes: 'exclude' "
             "(the default) leaves it out of the fit, since such an esd "
             "states no weight; 'poisson' weights it by σ = √max(y, 1), one "
             "count at a zero count, for a file that wrote σ = √0 for a "
             "channel that counted nothing. Taken by the formats whose σ is "
             "the file's own column"),
    "scan": ReaderOption(
        name="scan", kind="int",
        help="which measurement to read, counting from 0, in a file that holds "
             "several — a vendor file commonly stores a whole session. The "
             "scans are ranges of one experiment, never one pattern: they are "
             "selected, never concatenated"),
}


#: Every key a reader may put in ``PatternData.metadata``, and what it holds.
#:
#: Data rather than convention because two consumers *match* on these keys —
#: the import wizard's anode pre-selection, and a preview that shows how many
#: scans a file holds — and neither can match on a name each reader spells for
#: itself.  :func:`metadata` refuses an undeclared key, so a new one is a line
#: here rather than a string that works until someone reads it.
METADATA_KEYS: dict[str, str] = {
    "source_file": "the file's own name, as opened",
    "format": "the registered format that claimed it; for a member of a "
              "zip_collection archive, the reader that claimed the member",
    "block": "the pdCIF data block read, when the file held more than one",
    "title": "the file's own title line, verbatim",
    "sample": "the sample name the file records",
    "x_label": "the x-axis label a file states in prose, verbatim and "
               "un-normalised — the only record of what was actually written",
    "scan_axis": "the goniometer axis scanned, as the file names it",
    "declared_axis": "the abscissa the caller declared with the `axis` reader "
                     "option ('two_theta' or 'tof'), where one was. A "
                     "declaration, not a finding: the file did not establish "
                     "it, and absent means nothing was declared",
    "scan": "which scan was read, counting from 0",
    "scan_count": "how many scans the file holds. Carried from the single read "
                  "so a preview never parses a 60 MB file twice",
    "probe": "the radiation the file states it was measured with, 'xray' or "
             "'neutron', the package's own spelling (the CIF dictionary's word "
             "for X-rays in `_diffrn_radiation_probe` is 'x-ray', which the "
             "exporter writes). Recorded, never used by a fit; the import "
             "wizard pre-fills no X-ray instrument for a neutron pattern. "
             "Absent means undeclared",
    "sample_mode": "`reflection`, `transmission` or `capillary`, how an `.xrdml` "
                   "says the specimen was mounted",
    "incident_angle_deg": "the angle in degrees between the beam and the "
                          "specimen surface, where the scan moved 2θ alone and "
                          "the file states it",
    "anode": "the X-ray target element the file names",
    "wavelength": "the primary wavelength in Å, as the file states it, "
                  "digits included (a text file's own token). It sets "
                  "nothing, since the anode presets are the authority; a fit "
                  "compares the tube it names with the instrument's",
    "wavelength_alpha2": "the Kα2 wavelength in Å, as the file states it — "
                         "**zero included**, because a file recording a zero is "
                         "saying the doublet was not used, and a format that "
                         "records nothing here is saying nothing",
    "intensity_item": "the pdCIF intensity item read, where it is one whose "
                      "definition says more than a count: "
                      "`_pd_proc_intensity_net`, defined as background-"
                      "subtracted. A label, not a measurement — the reader "
                      "says when the numbers disagree with it",
    "intensity_unit": "the intensity unit the file *declares*. A claim, not a "
                      "measurement — see the σ note in the .ras reader",
    "count_time_s": "seconds per step, where the file gives enough to derive it",
    "temperature_k": "the specimen temperature this scan records, as the file "
                     "states it — recorded, never used. On an in-situ reel it "
                     "is the *series coordinate*, which is the point of the "
                     "experiment: without it a caller has no `x=` to give "
                     "`refine_sequential` and no axis to plot a trajectory "
                     "against. A file that records nothing here says nothing, "
                     "and so does one recording zero",
    "goniometer_radius_mm": "the goniometer radius the file records, in mm — one "
                            "of the four bragg_brentano numbers that need not be "
                            "typed when the file already knows it",
    "divergence_slit": "`fixed` or `automatic`, the kind of divergence slit the "
                       "file states. An automatic slit opens with angle to keep "
                       "the irradiated length constant, so its intensities are "
                       "a fixed slit's times sin θ. Absent means undeclared",
    "irradiated_length_mm": "the specimen length an automatic divergence slit "
                            "was set to keep illuminated, in mm",
    "beam_optics": "the optic elements a file lists in its beam paths "
                   "(xRayMirror, monochromator, filter), comma-joined and "
                   "named only. Recorded, never used, and **absent means "
                   "undeclared**, not that the beam has none: most files say "
                   "nothing",
    "diffracted_beam_optics": "the part of `beam_optics` that sits after the "
                              "sample. A monochromator there removes Kβ, which "
                              "is the one case `Source.kbeta` acts on; the same "
                              "element before the sample is not mapped. Absent "
                              "means undeclared, as for `beam_optics`",
    "monochromator_two_theta_deg": "the 2θ in degrees of a monochromator crystal "
                                   "after the specimen: the file's own, or for "
                                   "a graphite reflection it names, Bragg's law "
                                   "at its wavelength. A fit reads it for one sentence, the K "
                                   "that angle gives",
    "total_flight_path_m": "a time-of-flight bank's total flight path L1 + L2 "
                           "in metres, from the comment line Mantid's SaveGSS "
                           "writes before the bank. Recorded, never used",
    "two_theta_bank_deg": "a time-of-flight bank's scattering angle 2θ in "
                          "degrees, from the same Mantid comment line. "
                          "Recorded, never used",
    "difc_geometric": "the DIFC in µs/Å that the same Mantid comment line "
                      "states, computed from the bank's flight path and angle. "
                      "**Recorded, never used as the calibration**: it is the "
                      "focusing geometry, not a value refined against a "
                      "standard, and an instrument file's ICONS DIFC is that",
}


def metadata(**entries: object) -> dict[str, str]:
    """A ``PatternData.metadata`` dict, refusing a key no reader declared.

    Values are stringified here rather than at every call site because the field
    is ``dict[str, str]`` and a reader naturally holds floats and ints; ``None``
    is dropped, so a reader may pass a key it merely *might* have found.
    """
    out: dict[str, str] = {}
    for key, value in entries.items():
        if key not in METADATA_KEYS:
            raise ValueError(f"undeclared pattern metadata key {key!r}; add it to "
                             f"METADATA_KEYS with what it holds, or use one of "
                             f"{sorted(METADATA_KEYS)}")
        if value is not None:
            out[key] = str(value)
    return out


def stated_number(token: str | None) -> str | None:
    """A number as the file printed it, or ``None`` where ``token`` is no number.

    For a metadata value whose printing is itself evidence: the GUI matches a
    header wavelength to an anode within the reach of its last printed digit
    (WP-2006 Ruling 13), so ``0.70000`` must arrive as ``0.70000``.  A round
    trip through ``float`` would hand on ``0.7``, a hundred times the reach.
    """
    if token is None:
        return None
    token = token.strip()
    try:
        float(token)
    except ValueError:
        return None
    return token


def reader_options_for(fmt: PatternFormat, requested: dict[str, Any], *,
                       diagnostics: list[Diagnostic] | None = None) -> dict[str, Any]:
    """The options ``fmt`` will actually be called with — coerced and filtered.

    One authority, because three callers ask the same question and each would
    otherwise answer it slightly differently: :func:`rietx.read_pattern`
    before dispatching, ``Project`` when recording what the parse *used*, and
    the GUI when a staged file is re-read.  ``None`` means "not specified" and
    is dropped, so ``block=None`` still reads the first block that parses.

    A dropped option is **reported, not silent**: a GUI is free to ignore
    ``READER_OPTION_IGNORED`` (carrying a value across a change of file is what
    a form does), and an API caller who passed ``scan=2`` against a single-scan
    format is not, because they believed they had selected something.
    """
    out: dict[str, Any] = {}
    for name, value in requested.items():
        option = READER_OPTIONS.get(name)
        if option is None:
            hint = did_you_mean(name, READER_OPTIONS, n=1)
            raise ValueError(f"unknown reader option {name!r}; read_pattern takes "
                             f"{sorted(READER_OPTIONS)}" + (f"; {hint}" if hint else ""))
        if value is None:
            continue
        if name not in fmt.options:
            if diagnostics is not None:
                diagnostics.append(Diagnostic(
                    level="info", code="READER_OPTION_IGNORED",
                    message=(f"{name}={value!r} was not applied. {fmt.title} takes "
                             f"{list(fmt.options) or 'no reader options'}."),
                    where=[name],
                    suggestion=("Drop the option, or run identify_format to check "
                                "which reader claimed the file.")))
            continue
        out[name] = option.coerce(value)
    return out


class ScanNotChosen(ValueError):
    """A file holds several scans and the call named none of them.

    A ``ValueError``, so every caller that already catches a reader's refusal
    catches this one.  The subclass exists for the two callers that act on it
    rather than report it: the import wizard, which offers :attr:`scans` as a
    picker with nothing chosen, and ``Project.open``, which finds a project
    recorded before the refusal.  :attr:`scans` is the format's own listing,
    so the message and a picker quote the same ranges.
    """

    def __init__(self, message: str, scans: list[ScanInfo]):
        super().__init__(message)
        self.scans = list(scans)


class NotTwoTheta(ValueError):
    """The file states a scanned axis that is not 2θ (:func:`check_axis`).

    A subclass for the one caller that acts on it: the window must never answer
    it with advice to export the scan as text, which states no axis and is read
    as 2θ (WP-2432).
    """


def _scan_parts(s: ScanInfo) -> list[str]:
    lo, hi = s.two_theta_range
    if s.axis == "tof":
        # a flight time is binned in constant Δt/t as often as in constant Δt,
        # so a mean step would describe no channel of it
        return [f"{lo:g}–{hi:g} µs", "", f"{s.n_points} points"]
    step = f"step {(hi - lo) / (s.n_points - 1):.4g}°" if s.n_points > 1 else ""
    return [f"{lo:.4g}–{hi:.4g}°", step, f"{s.n_points} points"]


def _scan_listing(scans: list[ScanInfo]) -> tuple[str, list[str]]:
    """The facts every scan shares, said once, and a line per scan of the rest.

    A range, step or point count the scans all share tells none of them apart,
    so it is stated once rather than on each of a reel's hundred lines.  The
    temperature tells the scans of an in-situ reel apart, whose ranges, steps
    and labels are otherwise identical, so it is never folded.
    """
    parts = [_scan_parts(s) for s in scans]
    shared = [len({p[k] for p in parts}) == 1 for k in range(3)]
    common = ", ".join(v for v, keep in zip(parts[0], shared) if keep and v)
    lines = []
    for s, p in zip(scans, parts):
        own = [v for v, keep in zip(p, shared) if not keep and v]
        if s.temperature_k is not None:
            own.append(f"{s.temperature_k:g} K")
        own.append(s.label)
        lines.append(f"  scan={s.index}: " + ", ".join(own))
    return common, lines


def require_scan(n_scans: int, requested: int | None, *, path: str | Path,
                 scans: Callable[[], list[ScanInfo]]) -> None:
    """Refuse a file of several scans read with no ``scan=``, listing them.

    Which scan is the pattern depends on the experiment, and the file cannot
    say: a low-angle and a high-angle range, a survey and a slow rescan, the
    steps of a temperature ramp.  Scan 0 is a fit-ready pattern of the wrong
    data whenever the person meant another, so the read stops and names each
    scan's range and step (ruled by the maintainer 2026-11-21, WP-2006
    § Rulings 23; DESIGN-RULES Rule 1).  Silent when the file holds one scan
    or when ``scan`` was given.  ``scans`` is the format's listing function,
    called only on the refusal, so a read that needs no choice never walks the
    ranges twice.
    """
    if n_scans <= 1 or requested is not None:
        return
    listing = scans()
    common, lines = _scan_listing(listing)
    each = f" Shared by every scan: {common}." if common else ""
    raise ScanNotChosen(
        f"{Path(path).name} holds {n_scans} scans and none was named, so nothing "
        f"was read.{each} Pass scan=<n> to read one of these, or call "
        "list_scans(path) for them as data:\n" + "\n".join(lines),
        listing)


#: How much of a file a *sniff* may look at.  Every text dispatch goes through
#: :func:`head`, so the cost of asking "is this yours?" is bounded no matter how
#: many formats are registered or how large the pattern is.  64 kB rather than
#: the 4 kB it was (WP-2006 Ruling 19): two real files put their evidence past
#: 4 kB (a GSAS ``TIME_MAP`` table, its first bank at byte 6068; a TOPAS ``.inp``
#: behind a macro preamble), and each had grown its own escalation.  One window
#: holds both, and no file under ``tests/data`` changed reader (230 files, probed
#: 2026-12-12; 210 on 2026-11-17).
HEAD_BYTES = 65_536

#: Byte-order marks worth recognising, longest-first.  ``utf-16`` (rather than
#: an explicit endianness) is the codec on purpose: it reads the mark to pick
#: LE or BE *and* strips it, which is what a caller decoding the whole file
#: wants.  UTF-32 is deliberately absent — no diffractometer writes it, and
#: guessing at one more encoding would buy nothing but a wrong guess.
_BOMS: tuple[tuple[bytes, str], ...] = (
    (codecs.BOM_UTF8, "utf-8-sig"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)


@dataclass(frozen=True)
class Head:
    """The first :data:`HEAD_BYTES` of a file, read once and decoded once."""

    #: the bytes actually read, byte-order mark included
    raw: bytes
    #: :attr:`raw` decoded with :attr:`encoding`; undecodable bytes are dropped,
    #: so a *sniff* may always search it and a binary file simply matches nothing
    text: str
    #: the codec to decode the whole file with — the one the mark names, else UTF-8
    encoding: str
    #: whether a byte-order mark was actually found.  Load-bearing beyond the
    #: encoding: ASCII-range UTF-16LE is *valid* UTF-8 with interleaved NULs, so
    #: a mark is what separates "Windows vendor export" from "binary".
    bom: bool


def finite_rows(x: np.ndarray, y: np.ndarray, sig: np.ndarray | None, *,
                path: str | Path, axis: AxisKind = "two_theta",
                keep_infinite_sigma: bool = False,
                diagnostics: list[Diagnostic] | None = None,
                ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """Drop every row whose abscissa, count or σ is NaN or ±inf, and say so.

    A NaN states that the file has no value there.  It is what a reduction
    writes where it divided by a zero monitor or efficiency, so a real file can
    carry one: ILL D1B's ``XYDATA`` export is the case behind issue #1187.
    Dropping the row invents nothing, which makes it a reader's repair under
    the root CLAUDE.md rule, reported as ``PATTERN_ROWS_DROPPED``.  Passed
    through, one NaN made every statistic of a fit NaN and left every
    parameter where it started, with no exception and no warning (WP-2079).

    The message names the dropped rows by their position on the axis, as
    contiguous runs in file order.  A row whose abscissa is itself not finite
    has no position, so it is counted apart.  A file with no finite row left
    is refused, naming the file.

    ``keep_infinite_sigma`` exempts σ = +∞ alone, for the pdCIF reader, which
    writes it as the marker of a zero weight and turns it into an excluded
    region after the columns are ordered.  Every other reader drops it.
    """
    bad_x = ~np.isfinite(x)
    bad_y = ~np.isfinite(y)
    bad_s = (np.zeros(x.size, dtype=bool) if sig is None else
             ~np.isfinite(sig) & ~(keep_infinite_sigma & (sig == np.inf)))
    bad = bad_x | bad_y | bad_s
    if not bad.any():
        return x, y, sig
    name = Path(path).name
    label = "2θ" if axis == "two_theta" else "flight time"
    if bad.all():
        raise ValueError(
            f"{name}: every one of its {x.size} points has a NaN or infinite "
            f"{label}, count or σ, so there is no pattern to read")
    if diagnostics is not None:
        diagnostics.append(_rows_dropped(name, x, y, sig, bad_x, bad_y, bad_s,
                                         axis))
    keep = ~bad
    return x[keep], y[keep], None if sig is None else sig[keep]


#: How many runs (or lines) a reader report names, in its message and in its
#: ``where`` alike; the rest are counted in the message.  Every position is
#: recoverable without the list (``help.py`` says how for each code), and a
#: background-subtracted export put 12 814 spans, 191 000 printed characters,
#: into one ``where`` that every fit on the file carried (WP-2373, issue #2241).
#: *(Chosen: WP-2373, 2026-12-15 — the three the messages already named, over
#: a complete where or a cap on the printed line alone)*
NAMED_RUNS = 3


def _point_runs(x: np.ndarray, idx: np.ndarray,
               unit: str) -> tuple[list[str], str]:
    """The first :data:`NAMED_RUNS` runs of consecutive indices in ``idx``, as
    ``where`` entries (``"lo-hi"`` in ``x``), and the words naming them and
    counting the rest.

    One builder for every reader report that says where its points sit
    (``PATTERN_ROWS_DROPPED``, ``PATTERN_SIGMA_NONPOSITIVE``,
    ``PATTERN_INTENSITY_NOT_COUNTS``), so the message and ``where`` name the
    same runs.  ``x`` may still run backwards, so each span is ordered by
    value."""
    runs = (np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
            if idx.size else [])
    spans = [(float(min(x[r[0]], x[r[-1]])), float(max(x[r[0]], x[r[-1]])))
             for r in runs[:NAMED_RUNS]]
    shown = ", ".join(f"{lo:g}-{hi:g}{unit}" if lo != hi else f"{lo:g}{unit}"
                      for lo, hi in spans)
    more = (f", and {len(runs) - NAMED_RUNS} more range(s)"
            if len(runs) > NAMED_RUNS else "")
    return [f"{lo:.3f}-{hi:.3f}" for lo, hi in spans], shown + more


def _rows_dropped(name: str, x: np.ndarray, y: np.ndarray,
                  sig: np.ndarray | None, bad_x: np.ndarray,
                  bad_y: np.ndarray, bad_s: np.ndarray,
                  axis: AxisKind) -> Diagnostic:
    """The ``PATTERN_ROWS_DROPPED`` that :func:`finite_rows` reports."""
    bad = bad_x | bad_y | bad_s
    label = "2θ" if axis == "two_theta" else "flight time"
    unit = "°" if axis == "two_theta" else " µs"
    columns = [c for c, m in ((label, bad_x), ("count", bad_y), ("σ", bad_s))
               if m.any()]
    values = np.concatenate([x[bad_x], y[bad_y],
                             np.empty(0) if sig is None else sig[bad_s]])
    nan, inf = bool(np.isnan(values).any()), bool(np.isinf(values).any())
    what = ("a NaN or infinite" if nan and inf else
            ("a NaN" if nan else "an infinite"))
    named, shown = _point_runs(x, np.flatnonzero(bad & ~bad_x), unit)
    # a row with no finite abscissa has no position, so it is only counted
    unplaced = int(bad_x.sum())
    where_text = (f", at {label} {shown}" if named else "") + (
        f", and {unplaced} with no finite {label}" if named and unplaced else "")
    n = int(bad.sum())
    has, was = ("has", "was") if n == 1 else ("have", "were")
    return Diagnostic(
        level="warning", code="PATTERN_ROWS_DROPPED",
        message=(f"{name}: {n} of {x.size} points {has} {what} "
                 f"{' or '.join(columns)} and {was} not read as data"
                 f"{where_text}."),
        where=named or [axis],
        suggestion=("If these points were measured, check the software that "
                    "wrote the file. A reduction that divides by a zero monitor "
                    "or detector efficiency writes NaN or infinity."),
        value=float(n))


def report_missing_points(path: str | Path, field: str, declared: int, held: int,
                          end: float, axis: AxisKind = "two_theta", *,
                          diagnostics: list[Diagnostic] | None) -> None:
    """Report a file holding fewer points than ``field`` in it declares.

    One rule for every reader whose format states a point count.  Where the
    count also fixes the axis (``.udf``, ``.rd``, FullProf ``Ins = 0`` and
    ``Ins = 8``, a fixed-step pdCIF), a disagreement puts the 2θ of every point
    in doubt and the file is refused.  Where each point has its 2θ without the
    count (an x column, or a start and a step), the points that are there read
    right, and this says that some are missing.  A cut-off copy and a scan
    stopped early look alike, and a real file can declare too many:
    ``gsas2_llb3t2_prsrmno_10K.gda`` states 2415 channels and holds 2395.  More
    points than declared is no loss and is not reported (``11BM_NAC.fxye``
    states 59497 and holds 59498).
    """
    if held >= declared or diagnostics is None:
        return
    last = f"2θ = {end:.6g}°" if axis == "two_theta" else f"{end:.6g} µs"
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_FEWER_POINTS_THAN_DECLARED",
        message=(f"{Path(path).name}: {field} declares {declared} points and the "
                 f"file holds {held}, so {declared - held} are missing. The "
                 f"pattern ends at {last}."),
        where=[axis],
        suggestion=("Compare the file with its original. A copy that was cut "
                    "short can end in the middle of a number, which makes the "
                    "last intensity wrong too. If the scan was stopped early, "
                    "the pattern is whole."),
        value=float(declared - held)))


def excluded_runs(tt: np.ndarray, mask: np.ndarray) -> list[tuple[float, float]]:
    """Each run of ``mask`` as a closed 2θ interval holding that run's points
    and no other: an edge lies halfway to the neighbouring point, so a run of
    one point is still an interval and a variable step cannot reach a used
    point.

    The one builder for a reader whose file marks points as contributing
    nothing (pdCIF's and GSAS-II's zero weight), so both turn them into
    ``excluded_regions`` the same way."""
    idx = np.flatnonzero(mask)
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate(([idx[0]], idx[breaks + 1]))
    ends = np.concatenate((idx[breaks], [idx[-1]]))
    last = tt.size - 1
    out = []
    for s, e in zip(starts, ends):
        left = tt[s] - tt[s - 1] if s > 0 else tt[min(s + 1, last)] - tt[s]
        right = tt[e + 1] - tt[e] if e < last else tt[e] - tt[max(e - 1, 0)]
        out.append((float(tt[s] - 0.5 * left), float(tt[e] + 0.5 * right)))
    return out


def ascending(x: Any, intensity: Any, sigma: Any = None, *,
              path: str | Path, fmt: PatternFormat | None = None,
              axis: AxisKind = "two_theta",
              keep_infinite_sigma: bool = False,
              diagnostics: list[Diagnostic] | None = None,
              ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """``PatternData``'s strictly-increasing abscissa, or a refusal — never a guess.

    Every reader calls this, so it first drops the rows that hold no finite
    value (:func:`finite_rows`, which ``keep_infinite_sigma`` is passed to).
    The order rules below then see only numbers.

    Several formats store a scan measured high→low, and the root CLAUDE.md rule
    fixes what to do about it: a silent correction is a reader's to make, and
    only where the deviation is a **report** rather than a **contradiction**.
    Applied case by case, that is the whole of this function:

    ==============================  ==============  ==========================
    deviation                       verdict         action
    ==============================  ==============  ==========================
    strictly descending             report          reverse; the measurement is
                                                    the same one, stored
                                                    backwards, and reversing is
                                                    lossless
    duplicate 2θ, equal intensity   report          drop the repeat — a format
                                                    artefact, no datum lost
    duplicate 2θ, different y       contradiction   raise: averaging invents a
                                                    datum and dropping picks one
    non-monotone (stitched ranges,  contradiction   raise: concatenate, sort or
    restarts)                                       separate is the caller's
                                                    call, not the reader's
    non-constant step               neither         nothing — SRM 660c is 24
                                                    stitched regions and legal
                                                    (``read_pattern`` reports it
                                                    in a ``.pks`` or ``.udi``)
    ==============================  ==============  ==========================

    The non-monotone refusal names the ``scan`` option **only for a format that
    has one**, which is why it takes ``fmt``: telling someone to select a scan
    in a file that cannot hold several is a wrong instruction, not a vague one.

    ``axis`` is the quantity being ordered, and is only ever used to *name* it:
    every rule above is about the order of a column and holds identically for a
    flight time, but a refusal saying "2θ does not run in one direction" about a
    time-of-flight bank would be a wrong statement in the one place a reader
    gets to explain itself.  ``"two_theta"`` is the default, so every CW message
    is the sentence it always was.
    """
    tt = np.asarray(x, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    sig = None if sigma is None else np.asarray(sigma, dtype=np.float64)
    tt, y, sig = finite_rows(tt, y, sig, path=path, axis=axis,
                             keep_infinite_sigma=keep_infinite_sigma,
                             diagnostics=diagnostics)
    name = Path(path).name
    label = "2θ" if axis == "two_theta" else "the flight time"
    unit = "°" if axis == "two_theta" else " µs"
    # the descending-scan and repeated-value notes name the quantity as well
    noun = "2θ" if axis == "two_theta" else "flight-time"

    step = np.diff(tt)
    # ``<= 0`` with at least one strict descent, so that a descending scan which
    # also repeats a point is reversed and *then* meets the duplicate rule below
    # — the mirror of an ascending one, handled by the same code
    if tt.size > 1 and np.all(step <= 0) and np.any(step < 0):
        tt, y = tt[::-1], y[::-1]
        sig = None if sig is None else sig[::-1]
        step = np.diff(tt)
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="PATTERN_SCAN_REVERSED",
                message=(f"{name} stores its points from high {noun} to low, "
                         "and they were reversed."),
                where=[axis]))

    if tt.size > 1 and not np.all(step > 0):
        repeat = np.flatnonzero(step == 0.0)
        if repeat.size and np.all(step >= 0):
            differing = repeat[y[repeat] != y[repeat + 1]]
            if differing.size:
                i = int(differing[0])
                raise ValueError(
                    f"{name}: {label} = {tt[i]:.6g}{unit} appears twice with "
                    f"different intensities ({y[i]:.6g} and {y[i + 1]:.6g}), and "
                    f"{differing.size} such point(s) in all. Averaging them "
                    "would invent a datum and dropping one would pick a "
                    "measurement arbitrarily, so neither is the reader's to do")
            keep = np.ones(tt.size, dtype=bool)
            keep[repeat + 1] = False
            tt, y = tt[keep], y[keep]
            sig = None if sig is None else sig[keep]
            if diagnostics is not None:
                diagnostics.append(Diagnostic(
                    level="info", code="PATTERN_DUPLICATE_POINTS",
                    message=(f"{name} repeats {int(repeat.size)} {noun} value(s) with "
                             "the same intensity, and the repeats were dropped."),
                    where=[axis]))
        else:
            i = int(np.flatnonzero(step <= 0)[0])
            extra = (" — if these are separate ranges, name one with scan="
                     if fmt is not None and "scan" in fmt.options else "")
            raise ValueError(
                f"{name}: {label} does not run in one direction — it goes "
                f"{tt[i]:.6g}{unit} → {tt[i + 1]:.6g}{unit} at point {i}. Concatenating, "
                "sorting or separating such ranges are three different "
                f"measurements and choosing between them is yours{extra}")

    return tt, y, sig


#: What an axis **label** says when it is not 2θ in degrees, in the order the
#: rows are asked (:func:`axis_label`).  The vocabulary is the labels the
#: integration programs write.  pyFAI heads its columns with the unit's own name
#: (``pyFAI.units``, ``register_radial_unit``: ``r_mm``, ``r_m``,
#: ``2th_deg``, ``2th_rad``, ``q_nm^-1``, ``q_A^-1``, ``d_m``, ``d_nm``,
#: ``d_A``, ``d*2_A^-2``, ``d*2_nm^-2``, ``log10(q.m)_None`` and four more
#: functions of q; ``chi_deg`` and ``chi_rad`` are its azimuths).  Dioptas
#: writes the same names (0.5.9, ``Configuration._create_xy_header``).  FIT2D
#: writes prose (``2-Theta Angle (Degrees)``, ``Q (Inverse Nanometres)``,
#: ``Radial Distance (mm)``).
RADIANS = "an angle in radians"
_LABEL_RADIANS = re.compile(r"(?<![a-z])(?:[mµμ]|micro)?rad(?:ian)?s?(?![a-z])", re.I)
_LABEL_TWO_THETA = re.compile(
    r"(?:\b2|two)[\s\-_$\\]*(?:theta|θ)|\btth(?![a-z])|\b2th(?![a-z])", re.I)
_LABEL_OTHER: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bd\s*(?:\*|\^\{?\*)", re.I), "a reciprocal spacing squared, 1/d²"),
    (re.compile(r"\bq\b|\bq[\s_\-]*\(|\bq_?(?:nm|a|å)|\bmomentum\s*transfer|"
                r"\bscattering\s*vector", re.I), "a scattering vector q"),
    (re.compile(r"\bd\b[\s_\-]*[(\[/]|\bd[\s_\-]*spacing\b|\bd\b\s*$|"
                r"\bd_(?:nm|a|å|m)(?![a-z])", re.I), "a d-spacing"),
    (re.compile(r"\bradial|\bradius\b|\bpixel|\bchannel\b|\br_m{1,2}(?![a-z])|"
                r"\br\s*[\[(]\s*[mc]?m\s*[\])]", re.I), "a detector coordinate"),
    (re.compile(r"\bazimuth|\bchi(?![a-z])|χ", re.I),
     "an azimuth around the beam"),
)


def axis_label(label: str) -> tuple[bool, str | None]:
    """``(it is 2θ in degrees, what else it is)`` for an axis stated in words.

    For a format whose authority on its axis is a line of text a program wrote
    for a reader: ``.chi``'s line 2 and an ``.xy`` file's column heading.  The
    unit is asked before the name, so ``2th_rad`` is an angle in radians and
    not 2θ; 2θ is asked before the rest, so the ``d`` of "2-Theta Angle
    (Degrees)" is not a d axis.  ``(False, None)`` is a label this vocabulary
    does not hold, which :func:`check_axis` reads as 2θ and reports.
    """
    if _LABEL_RADIANS.search(label):
        return False, RADIANS
    if _LABEL_TWO_THETA.search(label):
        return True, None
    return False, next((what for pattern, what in _LABEL_OTHER
                        if pattern.search(label)), None)


def check_axis(stated: str, *, path: str | Path, field: str, two_theta: bool,
               other: str | None = None, remedy: str = "", note: str = "",
               diagnostics: list[Diagnostic] | None = None) -> str | None:
    """The three-way scanned-axis policy, in the one place it now lives.

    Most vendor files are **not powder scans** — four of the five real ``.uxd``
    files obtained are pole figures or rocking curves — and a non-2θ scan parses
    perfectly and refines to a confidently wrong cell.  So every format that
    states its axis answers the same three ways: a recognisable 2θ reads
    silently, a recognisable something-else is **refused by name**, and an
    unrecognisable one is read as 2θ **and says so**.

    What is *not* factored is the recognising.  The formats state their axis
    in inputs of different shapes — a line of words (:func:`axis_label`), a
    quoted header value, a drive name, an XML attribute — so each classifies for itself and passes the verdict
    in as ``two_theta`` / ``other``.  That split is the point: the policy is one
    rule and the vocabularies are four, and mixing them would make adding a
    fifth format an edit to a shared table it does not belong in.

    ``other`` is what the axis *is* ("a rocking curve about ω…"), so the refusal
    says what the file holds rather than only what it lacks; ``remedy`` closes it
    with what to export instead; ``note`` is a format-specific sentence carried
    into **both** messages, because a trap worth naming when the axis is refused
    is worth naming when it is merely assumed — ``.uxd``'s block marker being the
    example that earned it.  Returns the axis as stated, for the metadata.
    """
    name = Path(path).name
    if two_theta:
        return stated or None
    if other is not None:
        raise NotTwoTheta(
            f"{name}: {field} is {stated!r}, which is {other} — not a powder "
            "pattern in 2θ. Its points parse perfectly and would refine to a "
            f"cell that is confidently wrong, so it is refused rather than "
            f"read.{note}{' ' + remedy if remedy else ''}")
    if diagnostics is not None:
        says = f"gives {field} = {stated!r}" if stated else f"states no {field}"
        diagnostics.append(Diagnostic(
            level="warning", code="PATTERN_X_AXIS_ASSUMED",
            message=(f"{name} {says}, so the axis is not one this reader "
                     f"recognises. The x column was read as 2θ in degrees.{note}"),
            where=["two_theta"],
            suggestion=(f"Check {field} in the file.")))
    return stated or None


#: A microsecond, however a unit text spells it, matched on
#: :func:`_unit_text`'s normalised form (``µs``, ``μs`` → ``us``): ``us``,
#: ``usec``, ``microsec``, ``microsecond(s)``, ``micro-second``.  A µs to
#: another power (``us^2``) is not one.
_US = r"(?:u|micro[-\s]?)s(?:ec(?:onds?|s)?)?\b(?!\s*\^\s*[2-9])"
#: A stated y unit that is a count **per unit flight time**: the file has
#: already divided by the channel width and the flight-time forward model owes
#: it no factor of W (``schemas.pattern.PatternData.intensity_basis``).  The
#: time unit is required — this is the whole discrimination, and it is why
#: "Counts per microAmp.hour" and "Counts per second" are *not* here.  Neither
#: names the channel's own width, the only division that has a shape in flight
#: time; what else such a unit divided by is not in the file (the four POWGEN
#: files we hold that state the first fit as a density, not as a scaled count).  The µs is a denominator by
#: ``per`` or ``/`` (bracketed or not), by a power of −1 (``us^-1``,
#: ``us**-1``, ``µs⁻¹``), or by ``·`` after a count.
_DENSITY_UNIT_RE = re.compile(
    rf"(?:\bper|/)\s*\(?\s*{_US}"
    rf"|\b{_US}\s*\)?\s*\^?\s*-\s*1\b"
    rf"|counts?\s*·\s*{_US}")
#: A µs the pattern above did not read as a denominator (``counts us``,
#: ``counts/10us``, ``counts/µs²``) or does not know (``\mu s``, ``mus``,
#: ``1e-6s``, a µ no decoder could read), another flight-time unit
#: (``counts/ms``, ``counts/ns``), or the word itself (``Counts per TOF``): a
#: time word the reading does not understand, so the basis is left
#: undetermined rather than read as a count per channel.
_TIME_WORD_RE = re.compile(
    r"(?<![a-z])(?:(?:u|\\?mu\s*|micro[-\s]?|\ufffd|[mnp]|(?:milli|nano|pico)[-\s]?)"
    r"s(?:ec(?:onds?|s)?)?|tof)(?![a-z])"
    r"|time[-\s]*of[-\s]*flight"
    r"|(?:10\s*\^?\s*|1e)-\s*0?[369]\s*s(?![a-z])")
#: …and one that is a count per channel and **nothing more** (``Counts``,
#: ``Counts per channel``), matched whole.  A count divided by anything else
#: (``Counts per microAmp.hour``, ``Counts per second``) is not one: the unit
#: does not say whether the channel width was divided out as well, and the four
#: POWGEN files we hold that state ``Counts per microAmp.hour`` fitted as a
#: density, so the unit settles neither basis and the reading leaves it ``None``.
_COUNTS_CORE = (r"(?:raw\s+|neutron\s+)?counts?(?:\s*(?:per|/)\s*"
                r"(?:(?:channel|bin)s?|\(\s*(?:channel|bin)s?\s*\)))?")
_COUNTS_UNIT_RE = re.compile(
    rf"{_COUNTS_CORE}|(?:intensity|y)\s*(?:\(\s*{_COUNTS_CORE}\s*\)"
    rf"|\[\s*{_COUNTS_CORE}\s*\])")
#: A unit that is a count over µs **and nothing else** (``counts/us``,
#: ``counts per (microsecond)``, ``counts us^-1``): the one density whose y·W
#: is the count, so the one whose σ :func:`sigma_from_density` derives.
_COUNT_PER_US_RE = re.compile(
    rf"counts?\s*(?:(?:per|/)\s*(?:\(\s*{_US}\s*\)|{_US})"
    rf"|[\s·.*]*(?:\(\s*{_US}\s*\)|{_US})\s*\^?\s*-\s*1)")


#: A unit that is a count over **seconds** and nothing else (``cps``,
#: ``counts/s``, ``counts per second``, ``counts s^-1``): what a pattern
#: divided by its counting time states.
_S = r"s(?:ec(?:onds?|s)?)?"
_COUNT_PER_S_RE = re.compile(
    rf"cps|c(?:oun)?ts?\s*(?:(?:per|/)\s*(?:\(\s*{_S}\s*\)|{_S})"
    rf"|[\s·.*]*(?:\(\s*{_S}\s*\)|{_S})\s*\^?\s*-\s*1)")


def _unit_text(unit: str) -> str:
    """``unit`` lower-cased with its spellings folded to one: Unicode's
    compatibility forms (the micro sign, ``㎲``, superscripts) to plain
    characters, Greek mu to ``u``, a superscript or Unicode minus to ``-``,
    ``**`` to ``^``, runs of white space to one space."""
    t = unicodedata.normalize("NFKC", unit).lower().replace("μ", "u")
    t = t.replace("−", "-").replace("**", "^")
    return re.sub(r"\s+", " ", t).strip()


def basis_from_unit(unit: str) -> IntensityBasis | None:
    """The intensity basis a **stated** intensity unit declares, or ``None``.

    One reading for every reader that has a unit to read: ``xy``'s y-axis
    unit line and an ``hdf5`` signal's ``@units`` (``io/CLAUDE.md`` § The
    intensity basis is never inferred).  A count per unit flight time is a
    density; a unit with a time word this reading does not understand (a µs
    that is not a denominator, a ms or ns) is undetermined; a unit that is a
    count per channel and nothing more is a count; a count divided by anything
    else (a proton charge, a counting time) and a unit naming no count leave the
    basis undetermined.
    """
    t = _unit_text(unit)
    if _DENSITY_UNIT_RE.search(t):
        return "density"
    if _TIME_WORD_RE.search(t):
        return None
    if _COUNTS_UNIT_RE.fullmatch(t):
        return "counts"
    return None


def is_count_per_us(unit: str) -> bool:
    """Whether ``unit`` is a count over µs and nothing else, the one density
    whose y·W is a count: ``counts/us/uAh`` divides by a charge too and
    ``1/us`` names no count, so neither is."""
    return _COUNT_PER_US_RE.fullmatch(_unit_text(unit)) is not None


def is_count_per_s(unit: str) -> bool:
    """Whether ``unit`` is a count over seconds and nothing else: the file
    says its intensities were divided by a counting time."""
    return _COUNT_PER_S_RE.fullmatch(_unit_text(unit)) is not None


#: The header line of an APS 11-BM file, ``# Temp (K) =              6.778``.
_TEMP_K_RE = re.compile(r"[\s#]*Temp \(K\)\s*=\s*(\S+)\s*$")


def stated_temperature(lines: Iterable[str]) -> float | None:
    """The specimen temperature an APS 11-BM header states, in kelvin, or None.

    11-BM writes the same comment block into its ``.fxye`` and ``.xye`` files,
    so the two readers that claim them ask here.  GSAS-II reads the line into
    the histogram's Temperature (``G2pwd_fxye.py``, 5.8.4).  Only this spelling
    is read, because it names both the quantity and the unit.  A value of zero
    or below is no temperature, the rule ``temperature_k`` has for every reader.
    """
    for line in lines:
        found = _TEMP_K_RE.match(line)
        if found is None:
            continue
        try:
            value = float(found.group(1))
        except ValueError:
            return None
        return value if 0.0 < value < float("inf") else None
    return None


def pattern_data(path: str | Path, x: Any, intensity: Any,
            sigma: Any = None, *, axis: AxisKind = "two_theta",
            intensity_basis: IntensityBasis | None = None,
            **meta: object) -> PatternData:
    """The :class:`PatternData` a reader returns — schema refusals included.

    ``axis`` says which abscissa ``x`` is, and is the *only* way a reader
    declares one: the values themselves never decide, because an ascending
    column of flight times is indistinguishable from an ascending column of
    degrees (``io/CLAUDE.md`` § The axis is never trusted).  Defaults to
    ``"two_theta"``, so every existing reader keeps the axis it always had.

    ``intensity_basis`` is the same shape of statement about the *ordinate*
    (``io/CLAUDE.md`` § The intensity basis is never inferred) and follows the
    same rule: a reader passes it only where the file declares it, and
    ``None`` — the default — is "not established", never "density".

    Constructing the model is a **parser boundary like any other**, and the last
    one every reader crosses.  ``PatternData``'s own validators are right to
    refuse a one-point pattern, but they refuse it as a pydantic
    ``ValidationError`` about a field, which reaches a caller as a wall of schema
    prose that does not say which file was being opened.

    That this is the reader's to convert was found the way these things usually
    are: the truncation harness asserted every refusal names the file, and a
    ``.XRA`` cut short enough to lose its ``BANK`` record passed the assertion
    only because pydantic happened to *echo* the metadata dict — which contained
    the filename — in its report.  Adding one more metadata key pushed the name
    past the echo's truncation and the invariant failed, having never held.

    No non-finite value passes, either.  :func:`ascending` drops such rows and
    reports them, so one arriving here is a reader that skipped it, and it is
    refused rather than handed to a fit whose every statistic it would make NaN.
    """
    xs = np.asarray(x, dtype=np.float64)
    ys = np.asarray(intensity, dtype=np.float64)
    ss = None if sigma is None else np.asarray(sigma, dtype=np.float64)
    if not all(np.isfinite(c).all() for c in (xs, ys, ss) if c is not None):
        raise ValueError(
            f"{Path(path).name}: a NaN or infinite value reached the pattern "
            f"without passing the readers' finite-row check (base.ascending)")
    values = xs.tolist()
    try:
        return PatternData(
            two_theta=values if axis == "two_theta" else None,
            tof=values if axis == "tof" else None,
            intensity=ys.tolist(),
            intensity_basis=intensity_basis,
            sigma=None if ss is None else ss.tolist(),
            metadata=metadata(**meta))
    except PydanticValidationError as exc:
        why = "; ".join(str(e.get("msg", "")).removeprefix("Value error, ")
                        for e in exc.errors())
        raise ValueError(f"{Path(path).name} did not parse into a usable "
                         f"pattern: {why}") from None


def sigma_from_scaled(intensity: Any, scale: Any) -> np.ndarray:
    """σ for a Poisson count that has been multiplied by a **known** factor.

    The Weights invariant's Poisson fallback √max(y, 1) is right for raw detector
    counts and wrong for anything scaled since — by √t for a rate, by √a for a
    point measured behind an attenuator of factor ``a``.  Both are the same
    arithmetic: where ``y = counts · s`` with ``s`` known, the counted quantity is
    ``y/s``, its Poisson σ is √max(y/s, 1), and the stored quantity's σ is that
    times ``s``.

    ``scale`` may be per point, because the attenuator case is: a PANalytical
    beam attenuator engages on a single saturating point and leaves the rest of
    the scan at 1.  Written through the counts rather than as √(y·s) so a channel
    that counted **zero** gets the same floor a counts channel gets instead of a
    zero σ and an infinite weight.

    A NaN or infinite scale is not refused: its σ comes back NaN, and
    :func:`ascending` drops that row and reports it (WP-2079).
    """
    y = np.asarray(intensity, dtype=np.float64)
    s = np.asarray(scale, dtype=np.float64)
    if not np.all((s > 0) | ~np.isfinite(s)):
        raise ValueError(f"an intensity scale must be positive, got {scale!r}")
    with np.errstate(invalid="ignore"):
        out = np.sqrt(np.maximum(y / s, POISSON_FLOOR_COUNTS)) * s
    return np.where(np.isfinite(s), out, np.nan)


def sigma_from_cps(intensity: Any, count_time_s: float | np.ndarray) -> np.ndarray:
    """σ for a rate, derived from the counts it was a rate *of*.

    The rate is the counted quantity scaled by ``1/t``, so this is
    :func:`sigma_from_scaled` at that scale and the general function holds the
    floor convention for both.  ``count_time_s`` is one time, or one per point.
    """
    t = np.asarray(count_time_s, dtype=np.float64)
    if not np.all(t > 0):
        raise ValueError(f"a counting time must be positive, got {count_time_s}")
    return sigma_from_scaled(intensity, 1.0 / t)


def per_second(intensity: Any, sigma: Any, count_time_s: Any, x: np.ndarray, *,
               path: str | Path, field: str,
               diagnostics: list[Diagnostic] | None,
               ) -> tuple[np.ndarray, np.ndarray]:
    """Counts collected over a time that changes along the scan, as one rate.

    ``c`` counts in ``t`` seconds are the rate c/t with σ = √c/t, so the points
    fall on one scale and each keeps its own weight.  It is what TOPAS does with
    variable-count-time data (the Durham TOPAS tutorial minimises
    (Y/t − Y_c)²·t²/Y).  ``sigma`` is the σ of
    ``intensity`` where the reader has scaled it already, else ``None`` for raw
    counts.  Only for a format that says its counts are raw: see
    :func:`report_varying_time` for one that does not.
    """
    y = np.asarray(intensity, dtype=np.float64)
    t = np.asarray(count_time_s, dtype=np.float64)
    s = (np.sqrt(np.maximum(y, POISSON_FLOOR_COUNTS)) if sigma is None
         else np.asarray(sigma, dtype=np.float64))
    if diagnostics is not None:
        diagnostics.append(Diagnostic(
            level="info", code="PATTERN_COUNTS_DIVIDED_BY_TIME",
            message=(f"{Path(path).name} counted for {t.min():.6g} to "
                     f"{t.max():.6g} s a point ({field}), over 2θ = "
                     f"{np.min(x):.4g}–{np.max(x):.4g}°. Each intensity and "
                     "its σ were divided by the point's own time, so the "
                     "pattern is in counts per second."),
            where=["intensity", "sigma"],
            suggestion=None))
    return y / t, s / t


def divergence_slit(kind: str | None, *, path: str | Path, field: str,
                    length_mm: float | None = None, note: str = "",
                    diagnostics: list[Diagnostic] | None = None) -> dict[str, Any]:
    """The metadata of the divergence slit a file states, reported where it is
    ``"automatic"``: an intensity measured through one is a fixed slit's times
    sin θ (*International Tables* C, §2.3.1; WP-2424), which nothing in the
    numbers shows.  The reader changes no value, since a scan converted to a
    fixed slit in the vendor's program can still state the slit it was measured
    with.  ``note`` is a sentence for what else the format states."""
    if kind == "automatic" and diagnostics is not None:
        length = ("" if length_mm is None else
                  f", set to illuminate {length_mm:g} mm of the specimen")
        diagnostics.append(Diagnostic(
            level="warning", code="PATTERN_MEASURED_WITH_AUTOMATIC_SLIT",
            message=(f"{Path(path).name} states an automatic divergence slit "
                     f"({field}){length}. Such a scan's intensities are a fixed "
                     f"slit's times sin θ. They were read as they are.{note}"),
            where=["intensity"],
            suggestion=("Unless a program has converted this file to a fixed "
                        "slit, set instrument.geometry.divergence_slit = "
                        "'automatic' on a bragg_brentano instrument before a "
                        "Rietveld fit. Uncorrected, Biso and phase fractions "
                        "come out wrong.")))
    return dict(divergence_slit=kind, irradiated_length_mm=length_mm)


def fixed_incidence(alone: bool, *, path: str | Path, field: str,
                    angle_deg: float | None = None,
                    diagnostics: list[Diagnostic] | None = None) -> dict[str, Any]:
    """The metadata of a scan that moved 2θ alone, reported (WP-2425).

    A capillary is measured so.  On a flat plate the beam then meets the surface
    at one angle α, and a thick plate's intensity is the symmetric scan's times
    2·sin β/(sin α + sin β) with β = 2θ − α, from the absorption path integral of
    *International Tables* C § 6.3.3 with unequal angles.  rietx's plate models are the symmetric ones, so a flat-plate fit
    of such a scan has a wrong Biso.  Which specimen it was the formats do not
    say here, so the reader reports the scan and changes nothing.
    """
    if not alone:
        return {}
    if diagnostics is not None:
        at = "one angle" if angle_deg is None else f"{angle_deg:.4g}°"
        diagnostics.append(Diagnostic(
            level="warning", code="PATTERN_SCAN_AT_FIXED_INCIDENCE",
            message=(f"{Path(path).name} scanned 2θ alone ({field}), so the "
                     f"incident beam stayed at {at}. On a flat plate the "
                     "intensities are then not those of the symmetric θ–2θ scan "
                     "rietx models. They were read as they are."),
            where=["intensity"],
            suggestion=("A capillary is measured this way, and "
                        "Instrument.debye_scherrer is right for it. For a flat "
                        "plate, use a θ–2θ scan for Biso and phase fractions: "
                        "rietx has no correction for fixed incidence.")))
    return dict(incident_angle_deg=angle_deg)


def varies(count_time_s: Any) -> bool:
    """Whether a counting time, one or one per point, changes along the scan."""
    return count_time_s is not None and bool(np.ptp(np.asarray(count_time_s)) > 0)


def report_varying_time(intensity: Any, count_time_s: np.ndarray, *,
                        path: str | Path, field: str,
                        diagnostics: list[Diagnostic] | None) -> None:
    """Say that the counting time changes and the format does not say whether
    its intensities were divided by it.  Nothing is changed: a rate divided
    again is as wrong as counts left alone.

    Silent where the times differ by less than the counting does: no point then
    moves by its own σ, √y, when it is put on the scan's median time.  A time
    recorded by a clock differs by milliseconds on every scan."""
    if diagnostics is None:
        return
    t = np.asarray(count_time_s, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    if not np.any(np.abs(t / np.median(t) - 1.0) * np.sqrt(np.maximum(y, 0.0)) >= 1.0):
        return
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_INTENSITY_SCALED",
        message=(f"{Path(path).name} counted for {t.min():.6g} to {t.max():.6g} s "
                 f"a point ({field}), and the format does not say whether its "
                 "intensities were divided by that time. They were read as "
                 "they are."),
        where=["intensity", "sigma"],
        suggestion=("If the intensities are raw counts, divide each and its σ, "
                    "√counts, by the point's counting time before the fit. "
                    "Else export the scan in counts per second with esds.")))


def _monitor_varies(intensity: Any, monitor: Any, count_time_s: Any,
                    ) -> tuple[np.ndarray, np.ndarray] | None:
    """The monitor of each point, per second where a time is given, and which
    points state one, or ``None`` where it does not change: no point moves by
    its own √y, which is also what a monitor's own counting noise does unless it
    counts less than the detector.  ``intensity`` is in counts.  A monitor of
    zero, or none stated, at a point is a change, since nothing puts that point
    on the others' scale."""
    m = np.asarray(monitor, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    if m.size != y.size:
        return None
    with np.errstate(invalid="ignore"):
        ok = np.isfinite(m) & (m > 0)
    if not ok.any():                # a column of zeros or nulls states no monitor
        return None
    given = m if count_time_s is None else m / np.asarray(count_time_s, dtype=np.float64)
    off = np.abs(given[ok] / np.median(given[ok]) - 1.0) * np.sqrt(np.maximum(y[ok], 0.0))
    return None if ok.all() and not np.any(off >= 1.0) else (given, ok)


def per_monitor(intensity: Any, sigma: Any, monitor: Any, x: np.ndarray, *,
                counts: Any, count_time_s: Any = None, path: str | Path, field: str,
                diagnostics: list[Diagnostic] | None,
                ) -> tuple[np.ndarray, np.ndarray | None]:
    """Counts taken under a beam that changes along the scan, on one scale.

    A point's count is proportional to the beam it was given, which the monitor
    counted: ``y·M/m`` with σ scaled the same way, for a point's monitor m and
    the scan's median M, so the numbers stay near the counts.  It is
    :func:`per_second` for the beam and keeps each point's own weight.  The
    monitor's own counting noise is not added to σ: it is small where the
    monitor counts more than the detector, and a monitor that counts less puts
    that noise in the pattern.  Only for a format that says its counts are raw.

    ``counts`` are the counts themselves.  ``count_time_s`` is given where
    ``intensity`` is those counts per second; the monitor is then taken per
    second too, since it counted for as long as the detector.  Where the monitor
    does not change (:func:`_monitor_varies`) both columns come back as they
    were given.  So they do where a point states none, which
    :func:`report_varying_monitor` then says.
    """
    y = np.asarray(intensity, dtype=np.float64)
    varied = _monitor_varies(counts, monitor, count_time_s)
    if varied is None:
        return y, sigma
    given, ok = varied
    if not ok.all():
        report_varying_monitor(counts, monitor, count_time_s, path=path, field=field,
                               diagnostics=diagnostics)
        return y, sigma
    s = (np.sqrt(np.maximum(y, POISSON_FLOOR_COUNTS)) if sigma is None
         else np.asarray(sigma, dtype=np.float64))
    typical = float(np.median(given))
    unit = "" if count_time_s is None else " a second"
    if diagnostics is not None:
        diagnostics.append(Diagnostic(
            level="info", code="PATTERN_COUNTS_DIVIDED_BY_MONITOR",
            message=(f"{Path(path).name} was measured under a beam monitor that "
                     f"counted {given.min():.6g} to {given.max():.6g}{unit} at a point "
                     f"({field}), over 2θ = {np.min(x):.4g}–{np.max(x):.4g}°. Each "
                     "intensity and its σ were divided by the point's own monitor "
                     f"count and multiplied by the median one, {typical:.6g}{unit}."),
            where=["intensity", "sigma"],
            suggestion=None))
    return y * typical / given, s * typical / given


def report_varying_monitor(intensity: Any, monitor: Any, count_time_s: Any = None, *,
                           rate_unknown: bool = False, path: str | Path, field: str,
                           diagnostics: list[Diagnostic] | None) -> bool:
    """Say that the beam monitor recorded with each point changes along the scan
    beside intensities the format says are not corrected, where they may not be
    raw counts or a point states no monitor (:func:`per_monitor` divides the
    rest).  Nothing is changed.  Returns whether it was said.

    A point's count is proportional to the beam it was given, so points with
    different monitor counts are on different scales: the end of a scan with a
    position-sensitive detector, which fewer detector positions reach, reads low
    in both.  ``intensity`` is in counts.  ``count_time_s`` is given where the
    pattern is those counts per second; the monitor is then compared per second.
    Silent where it does not change (:func:`_monitor_varies`).

    ``rate_unknown`` says that the counting time varies and the format does not
    say whether the monitor column holds counts or a rate.  A column steady
    under either reading saw a steady beam and is silent."""
    if diagnostics is None:
        return False
    varied = _monitor_varies(intensity, monitor, count_time_s)
    if varied is None:
        return False
    if rate_unknown and count_time_s is not None:
        varied = _monitor_varies(intensity, monitor, None)
        if varied is None:
            return False
        count_time_s = None
        which = (" The format does not say whether this column holds counts or a rate: "
                 "take counts per second first.")
    elif rate_unknown:
        which = (" The format does not say whether this column holds counts or a rate: "
                 "if a rate, divide by the point's counting time as well.")
    else:
        which = ""
    given, ok = varied
    # a time divided out leaves the monitor per second to divide by
    unit = "" if count_time_s is None else " counts per second"
    by = "its monitor count" if count_time_s is None else "its monitor count per second"
    none = int((~ok).sum())
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_INTENSITY_SCALED",
        message=(f"{Path(path).name} records a beam monitor beside each intensity "
                 f"({field}), from {given[ok].min():.6g} to {given[ok].max():.6g}{unit}"
                 + (f", and none at {none} of {ok.size} points" if none else "")
                 + ". The format states such intensities uncorrected, so the points "
                 "are on different scales. They were read as they are."),
        where=["intensity", "sigma"],
        suggestion=("Unless the file's author has corrected them already, "
                    f"before the fit divide each intensity and its σ by {by}, "
                    "and multiply all of them by one typical monitor value. "
                    "σ is √counts scaled the same way. Leave out a point with no "
                    "monitor count." + which)))
    return True


def channel_widths(tof: Any, every: Any = None) -> np.ndarray:
    """W at each flight time of ``tof``: ``numpy.gradient`` over the finite
    flight times of ``every`` (``tof`` itself by default) from the first of
    ``tof`` to its last, ascending and each once, the spacing
    ``CompiledTOFModel.channel_width_factor`` takes.

    ``every`` is the file's column before rows were dropped, so a channel the
    reader drops for a NaN *intensity* leaves its neighbours' widths as the
    file spaced them.  A channel with no flight time has no place and is not
    in it, and neither is one outside ``tof``'s range, so rows a writer padded
    with a zero flight time and no intensity widen no end channel.  ``tof``
    must be among ``every``'s finite values, at least two."""
    t = np.asarray(tof, dtype=np.float64)
    pool = t if every is None else np.asarray(every, dtype=np.float64)
    grid = np.unique(pool[(pool >= t.min()) & (pool <= t.max())])
    return np.gradient(grid)[np.searchsorted(grid, t)]


def sigma_from_density(tof: Any, intensity: Any, declared: str, *,
                       path: str | Path,
                       diagnostics: list[Diagnostic] | None = None,
                       every: Any = None, errors: Any = None,
                       ) -> np.ndarray | None:
    """σ for a flight-time pattern whose **stated** unit is a count per µs.

    Such a channel holds its count N divided by its own width W, I = N/W
    (Larson, A. C. & Von Dreele, R. B. 2004, *General Structure Analysis
    System*, Los Alamos National Laboratory Report LAUR 86-748, p. 127), so
    the counted quantity is y·W and σ is :func:`sigma_from_scaled` at the
    scale 1/W: √max(y·W, 1)/W.  The precedent is ``uxd``'s ``_2THETACPS``,
    where a declared rate sets σ through the step time.  The caller derives
    it only where y·W is a count: the unit is a count over µs and nothing
    else (:func:`is_count_per_us`) and no value is negative.

    W is :func:`channel_widths`: ``numpy.gradient`` of the flight times, the
    forward model's widths, exact on a constant step and a centred estimate on
    a varying one, one-sided at the two end channels.  So ``tof`` is the
    abscissa :func:`ascending` returns, never the file's raw column: a
    repeated point would halve the widths.  ``every`` is the file's column, so
    a row dropped for a NaN intensity leaves its neighbours' widths as the
    file spaced them.  The file states no width, so the reader says what it
    derived (``PATTERN_SIGMA_FROM_DENSITY``), and whether the file had no
    errors dataset or one with no positive entry (``errors``, as read).
    ``None`` for fewer than two points, which :func:`pattern_data` refuses.
    """
    t = np.asarray(tof, dtype=np.float64)
    y = np.asarray(intensity, dtype=np.float64)
    if t.size < 2:
        return None
    width = channel_widths(t, every)
    sigma = sigma_from_scaled(y, 1.0 / width)
    if diagnostics is not None:
        # equal as printed is one width, as TOF_CHANNEL_WIDTH_APPLIED says it
        lo, hi = f"{float(width.min()):.6g}", f"{float(width.max()):.6g}"
        span = f"{lo} µs in every channel" if lo == hi else f"{lo} to {hi} µs"
        varying = ("" if lo == hi else
                   " On a varying step W is a centred estimate, one-sided at "
                   "the two end channels.")
        if errors is None:
            had = "has no errors dataset"
        else:
            e = np.asarray(errors, dtype=np.float64)
            n_zero, n_neg = int((e == 0).sum()), int((e < 0).sum())
            what = " and ".join(([f"{n_zero} zero"] if n_zero else [])
                                + ([f"{n_neg} negative"] if n_neg else []))
            had = (f"its errors dataset has no positive entry ({what}), which "
                   "states no weight, so it was not read")
        diagnostics.append(Diagnostic(
            level="info", code="PATTERN_SIGMA_FROM_DENSITY",
            message=(f"{Path(path).name} states its intensity unit as "
                     f"{declared!r}, a count per µs, and {had}. By that "
                     "unit each channel holds its count N divided by its width W, "
                     "so σ was set to √max(y·W, 1)/W, the Poisson σ of N = y·W. "
                     "The file states no width: W is the spacing of its flight "
                     f"times, the width the flight-time model uses, {span}."
                     f"{varying}"),
            where=["sigma"],
            suggestion=("If the channels hold counts and only the unit says per "
                        "µs, set pattern.intensity_basis to 'counts' and "
                        "pattern.sigma to None. If the reduction computed esds, "
                        "write them to the NXdata group's errors dataset, which "
                        "the reader takes as σ. If the signal was also divided "
                        "by something its unit does not name, or had a "
                        "background subtracted, set pattern.sigma from the raw "
                        "counts.")))
    return sigma


#: How close to an integer a value must be to count as one.  Counts are written
#: as ``13.0000``, so the test is exact up to the decimal text; the tolerance is
#: for the ``y·t`` product, where the file's stored decimals are multiplied.
INTEGRAL_TOL = 1e-3


def integral(values: Any) -> bool:
    """Whether every value is a whole number — the counts test.

    A NaN or infinite value is left out of the test: it carries no evidence of
    a unit, and :func:`ascending` drops its row (WP-2079)."""
    y = np.asarray(values, dtype=np.float64)
    y = y[np.isfinite(y)]
    return bool(y.size) and bool(np.all(np.abs(y - np.round(y)) < INTEGRAL_TOL))


#: A whitespace token of a fixed-format record, for :func:`out_of_columns`.
_TOKEN = re.compile(r"\S+")


@dataclass(frozen=True)
class ColumnOverrun:
    """A value out of its columns in a fixed-format record (:func:`out_of_columns`).

    ``start`` and ``end`` are the token's 0-based span, end exclusive;
    ``boundary`` is the first field boundary it crosses, as a character
    count; ``by_column`` is the token's characters in each field it touches,
    which is how a column read splits it.
    """

    start: int
    end: int
    token: str
    boundary: int
    by_column: tuple[str, ...]


def out_of_columns(text: str, width: int) -> ColumnOverrun | None:
    """The first value in ``text`` written out of its ``width``-character
    columns, or ``None`` where every value is in its own.

    A fixed-format record (a Fortran ``nFw.d`` or ``nIw`` edit descriptor)
    gives each value a field of ``width`` characters.  A value that fills its
    field leaves no blank before the next one, so two values can fuse into
    one whitespace token.  That token crosses a boundary and ends on one, and
    read by column it is the two values the writer wrote.  A token that
    crosses a boundary and ends inside a later field is a value out of its
    columns.  A column read and a token read then give different numbers
    (``1234.5678`` across a boundary is 1234.56 and 78 by column), and the
    record states no one reading, so the caller refuses it (WP-2338, WP-2353).

    What this cannot see is a value out of its columns that happens to end on
    a boundary.  Its characters are those of two full-width values fused.
    """
    for token in _TOKEN.finditer(text):
        first, last = token.span()
        if first // width != (last - 1) // width and last % width:
            fields = range(first // width, (last - 1) // width + 1)
            return ColumnOverrun(
                first, last, token.group(), (first // width + 1) * width,
                tuple(text[max(i * width, first):min((i + 1) * width, last)]
                      for i in fields))
    return None


def _rate_of_counts(y: np.ndarray, t: np.ndarray) -> bool:
    """Whether ``y`` is a count over the counting time ``t``: every y·t is a
    whole number, and every positive y stands for at least one count.  The
    second half is what a short time needs, since y·t of a small count is
    near zero, and so near a whole number, whatever y is."""
    n = y * t
    return integral(n) and bool(np.all(n[y > 0] > 1.0 - INTEGRAL_TOL))


def sigma_by_arithmetic(intensity: Any, count_time_s: float | np.ndarray | None,
                        declared: str, *, path: str | Path,
                        diagnostics: list[Diagnostic] | None = None,
                        no_time: str = ("no counting time could be derived "
                                        "from the file"),
                        ) -> np.ndarray | None:
    """σ where the file's own word on its intensity unit cannot be trusted.

    The two Rigaku formats declare the unit in a **free-text** header field, and
    real files get it wrong: one `.ras` declares ``counts`` and stores 84.3047,
    which no scale in 1/1000…200 makes integral, and two of the three real
    ``.rasx`` files do the same.  So a declaration of ``counts`` is metadata and
    never decides σ.  What decides is arithmetic, and the counting time is asked
    **before** the whole-number test:

    * where every ``y·t`` is a whole number, and either some ``y`` is not or
      t < 1 s, the stored quantity is that count divided by the counting time
      and its σ is √(y·t)/t.  At t = 0.2 s a rate is 5 times a count, so the
      rate is a whole number too; a scan of counts that are all multiples of 5
      does not occur;
    * otherwise all-integer intensities **are** counts, whose σ is the Poisson
      fallback the package already applies — so ``None`` here is the *correct*
      answer and not a missing one;
    * anything else is undecided, and says so (``PATTERN_INTENSITY_SCALED``) —
      the fallback is then being applied to a quantity that may already be a
      rate, in which case the weights are wrong by √t.  Whole numbers the file
      states as counts per second (:func:`is_count_per_s`), with no counting
      time under a second that makes them counts, are of this kind.  Over 2 s
      a rate holds halves, so whole ones were rounded or are the counts.

    Contrast the ``.uxd`` and ``.xrdml`` side of this: those declare the unit
    *structurally* — in the token that opens the data block, in an attribute on
    the data element — where it cannot disagree with itself, and are trusted.

    ``count_time_s`` is one time, or one per point.  ``no_time`` is the
    message's reason where it is ``None``, in the format's own terms (a Rigaku
    header states a scan speed, a NeXus file a ``count_time``).

    A NaN or infinite count is left out of the vote (:func:`integral`).  A
    finite count on a row :func:`ascending` drops for its 2θ still votes: it is
    evidence about its column's unit whatever its position (WP-2079).
    """
    y = np.asarray(intensity, dtype=np.float64)
    t = None if count_time_s is None else np.asarray(count_time_s, dtype=np.float64)
    whole, rate = integral(y), is_count_per_s(declared)
    if t is not None and np.all(t > 0) and _rate_of_counts(y, t):
        if np.allclose(t, 1.0, rtol=1e-9, atol=0.0):     # a derived time, 0.01/0.6·60
            return None
        if not whole or np.any(t < 1.0):
            return sigma_from_cps(y, t)
    if whole and not rate:
        return None
    if diagnostics is not None:
        time = (None if t is None else f"{float(t.flat[0]):.6g} s"
                if np.all(t == t.flat[0]) else
                f"{float(t.min()):.6g} to {float(t.max()):.6g} s")
        derived = (no_time if time is None else
                   f"a counting time of {time} per point does not make them "
                   "whole numbers either" if not whole else
                   f"counts over {time} per point do not give a whole number "
                   "at every point")
        diagnostics.append(Diagnostic(
            level="warning", code="PATTERN_INTENSITY_SCALED",
            message=(f"{Path(path).name} declares its intensity unit as "
                     f"{declared or 'nothing'}, but the stored values are "
                     f"{'' if whole else 'not '}whole numbers and {derived}. "
                     "No σ was supplied."),
            where=["sigma"],
            suggestion=("Export the scan in counts, or supply the esds.")))
    return None


def looks_binary(h: Head) -> bool:
    """Whether ``h`` came from a file no text reader should try to decode.

    A NUL byte in the opening 4 kB (git samples 8000 bytes) — the test every
    ``file(1)``-like heuristic starts from, and enough here because the alternative is not "guess
    better" but "fall through to the ASCII-column reader", which is what turned
    a Bruker binary into a bare ``UnicodeDecodeError``.

    **One carve-out: a byte-order mark means text, never binary.**  ASCII-range
    UTF-16LE decodes as *valid* UTF-8 with interleaved NULs, Windows vendor
    software genuinely exports it, and calling such a file binary would be the
    confidently-wrong-message class this seam exists to remove.
    """
    # the opening decides, not the whole sniff window: a text scan padded with
    # NULs, or with one in its footer, is still a text scan
    return b"\x00" in h.raw[:4096] and not h.bom


#: A byte no text file holds: the C0 controls but tab, line feed and carriage
#: return, and DEL.  The NUL is excluded, being the byte :func:`binary_note`
#: has already counted.
_CONTROL_BYTE = re.compile(rb"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]")

#: A line break as ``str.splitlines`` and the ``xy`` reader count one in a
#: byte stream: ``\r\n``, a lone ``\r`` (a classic Mac OS file) or ``\n``.
_LINE_BREAK = re.compile(rb"\r\n?|\n")


def _text_lines(raw: bytes) -> bool:
    """Whether ``raw``, NULs removed, breaks into lines and holds no other control byte."""
    rest = raw.replace(b"\x00", b"")
    return (_LINE_BREAK.search(rest) is not None
            and _CONTROL_BYTE.search(rest) is None)


def _unmarked_utf16(raw: bytes) -> bool:
    """Whether ``raw`` is ASCII-range UTF-16 text written without a byte-order mark.

    Such text has a NUL in every other byte, on the odd offsets (little-endian)
    or the even ones (big-endian), and text in the bytes between.
    """
    if len(raw) < 4:
        return False
    for text, nul in ((raw[0::2], raw[1::2]), (raw[1::2], raw[0::2])):
        if (nul.count(b"\x00") == len(nul) and b"\x00" not in text
                and _text_lines(text)):
            return True
    return False


def binary_note(h: Head, *, nul_closes: bool = True) -> str:
    """What made ``h`` binary to the dispatch, for a refusal to quote; ``""`` if nothing.

    :func:`looks_binary` decides on one NUL, so a text file carrying a stray
    one is refused as a binary file.  WinPLOTR leaves one in the ``! Initial
    format:`` comment of a FullProf pattern it writes (issue #1834), and the
    old refusal then called a text file binary.  So the note says where the
    first NUL is, by offset and by line, and how many there are.

    The head is text apart from its NULs when it breaks into lines and no
    other byte is a control character.  Then the note shows the NUL's line,
    says the NUL is what closed the text readers to the file, and does not
    call it binary.  Otherwise the note keeps the words "it looks binary".  A
    zero-padded vendor header such as ``RAW1.01`` followed by NULs holds no
    line break, and a float block holds control bytes, so both stay binary.

    UTF-16 text written without a byte-order mark has a NUL in every other
    byte.  Deleting them is not its remedy, so the note names the encoding and
    asks for a mark or UTF-8 instead.

    ``nul_closes`` says whether a NUL is what closes the caller's text formats
    to a file, as it is for :func:`looks_binary`'s dispatch.  The project
    sniffs read past a NUL, so their door passes ``False``.  There a text
    file's NUL is not why the file was declined, and the note says nothing of
    it.  The UTF-16 note drops its sentence on what a NUL means and keeps its
    remedy, and a binary file is still called binary.
    """
    if not looks_binary(h):
        return ""
    raw = h.raw
    first, n = raw.index(b"\x00"), raw.count(b"\x00")
    span = (f"first {len(raw)}" if len(raw) == HEAD_BYTES else
            f"{len(raw)}")
    if _unmarked_utf16(raw):
        return (f": every other byte of its {span} bytes is NUL, as in UTF-16 text "
                f"written without a byte-order mark. "
                + ("A NUL marks a binary file, so no text format opened this "
                   "one. " if nul_closes else "")
                + "Save the file as UTF-8, or as UTF-16 with a byte-order "
                "mark, and read it again")
    if not _text_lines(raw):
        are = "is" if n == 1 else "are"
        return (f" (it looks binary: {n} of its {span} bytes {are} NUL, the "
                f"first at offset {first})")
    if not nul_closes:
        return ""
    line = len(_LINE_BREAK.findall(raw, 0, first)) + 1
    start = max(raw.rfind(b"\n", 0, first), raw.rfind(b"\r", 0, first)) + 1
    brk = _LINE_BREAK.search(raw, first)
    end = len(raw) if brk is None else brk.start()
    shown = _around(raw[start:first].decode(h.encoding, errors="replace"),
                    raw[first:end].decode(h.encoding, errors="replace"))
    count = ("1 NUL byte, at" if n == 1 else f"{n} NUL bytes, the first at")
    return (f": its {span} bytes hold {count} offset {first}, on line {line} "
            f"({shown!r}), and no other control character. A NUL marks a "
            f"binary file, so no text format opened this one. If the file is "
            f"text, delete the NUL{'' if n == 1 else 's'} and read it again"
            + ("" if b"\x00\x00" not in raw else ". A run of NULs can also "
               "mark a write that was cut off, so compare the file with its "
               "source first"))


def _around(before: str, after: str, width: int = 60) -> str:
    """``before + after`` cut to ``width`` characters, ``after``'s start kept in view.

    ``after`` starts at the NUL :func:`binary_note` quotes its line for.  A cut
    from the line's start alone dropped a NUL past column 59 from the quote.
    Each cut end carries an ellipsis.
    """
    if len(before) + len(after) <= width:
        return before + after
    lead = min(len(before), max(width // 2, width - len(after)))
    if lead < len(before):
        before = "…" + before[len(before) - lead + 1:]
    room = width - len(before)
    if len(after) > room:
        after = after[:room - 1] + "…"
    return before + after


def decode(raw: bytes) -> tuple[str, str, bool]:
    """``raw`` as text, the codec that did it, and whether a mark named one.

    Shared with :func:`head` rather than duplicated because the *container*
    formats need it on bytes that never were a file: a ``.rasx`` member is a
    UTF-8-with-BOM text file inside a zip, and decoding it as plain UTF-8 leaves
    a zero-width space on the front of the first number.
    """
    for mark, codec in _BOMS:
        if raw.startswith(mark):
            return raw.decode(codec, errors="ignore"), codec, True
    return raw.decode("utf-8", errors="ignore"), "utf-8", False


def head(path: str | Path, n: int = HEAD_BYTES) -> Head:
    """The first ``n`` bytes of ``path``, decoded for a sniff.

    Bounded on purpose.  The predecessor of this function decoded a whole file
    and then sliced the head off it, which is an O(N) decode per dispatch on a 60 MB
    pattern.  It is deliberately **not** cached either: ``restage`` re-reads the
    same path, so a path-keyed cache would be a correctness hazard for exactly
    the file a user just replaced.
    """
    with open(path, "rb") as fh:
        raw = fh.read(n)
    text, encoding, bom = decode(raw)
    return Head(raw=raw, text=text, encoding=encoding, bom=bom)
