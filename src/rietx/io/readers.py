"""Pattern file readers — the front door.

The parsers themselves live one per module in :mod:`rietx.io.formats`; this
module is the entry point every caller uses (:func:`read_pattern`,
:func:`identify_format`) plus the re-exports that keep ``rietx.io.readers``
the address it has always been for ``PatternFormat``, ``PATTERN_FORMATS`` and
:func:`read_pdcif`.

Which formats, and how each is recognised, is :mod:`rietx.io.formats`'
business — including why the registry's *order* is behaviour rather than
presentation.  When the file carries per-point esds (or least-squares weights,
from which σ = 1/√w) they are stored in ``PatternData.sigma`` — never overridden
by the Poisson fallback (review finding M5).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, get_args

import numpy as np

from ..schemas.common import Diagnostic
from ..schemas.pattern import NonPositiveSigma, PatternData
from .formats import (
    PATTERN_FORMATS,
    READER_OPTIONS,
    PatternFormat,
    ReaderOption,
    ScanInfo,
    _supported_formats,
    head,
    read_pdcif,
    reader_options_for,
)
from .formats.base import _point_runs, binary_note
from .formats.peaklist import SUFFIXES as _PEAK_LIST_SUFFIXES
from .formats.peaklist import uneven_steps

__all__ = [
    "PATTERN_FORMATS",
    "READER_OPTIONS",
    "PatternFormat",
    "ReaderOption",
    "ScanInfo",
    "identify_format",
    "list_scans",
    "read_pattern",
    "read_pdcif",
    "reader_options_for",
]


def read_pattern(path: str | Path, *, diagnostics: list[Diagnostic] | None = None,
                 **options: Any) -> PatternData:
    """Read any supported pattern file, dispatching on *content* first.

    GSAS raw files are recognised by their ``BANK`` record rather than by
    suffix — the format is written with a zoo of extensions (``.fxye``,
    ``.gsas``, ``.gda``, ``.xra``, ``.raw``, …) and the record is unambiguous.

    ``options`` are the reader keywords in :data:`READER_OPTIONS` — ``block``
    for a pdCIF's data block, and later the ``scan`` a multi-scan vendor file
    holds several of.  They are named rather than positional precisely so a
    caller (or a project reopening its own pattern) need not know which reader
    will claim the file: an option this format does not take is dropped, while
    an option *no* format takes is a typo and raises.  See
    :func:`~rietx.io.formats.base.reader_options_for` for that distinction.

    What the reader **repaired or assumed** (a scan stored high→low and
    reversed, a duplicated point dropped, an option that did not apply) is
    kept on the pattern's own ``diagnostics`` on every call, and appended to
    ``diagnostics`` when a list is passed.  It is the same channel
    :func:`~rietx.crystallography.cif.structure_from_cif` takes and exists
    for the same reason: a reader is the one layer that may silently correct a
    stranger's file, and it may only do so where it can say that it did.
    A fit on the pattern hands the notes on in ``RefinementResult.diagnostics``
    (WP-2304), so a caller who passed no list still meets them.

    ``PATTERN_DEAD_CHANNELS`` is the one entry on that channel that is neither
    a repair nor an assumption, and it is here rather than only at compile
    because of *when* it is useful: a dead detector cell reaches the person as
    fourteen parameters at their bounds several minutes later, and none of the
    fourteen is the problem (issue #274).  It is format-agnostic — a dead cell
    is a property of the measurement and not of the file — so it is raised
    once here rather than in each reader.  A fit does not hand this one on: it
    asks the question again on the channels it fits.

    **The axis every reader hands back is checked here**, whatever the format,
    because a wrong one parses perfectly: a GSAS file whose ``BANK`` record is
    missing falls to the ASCII reader and comes back in centidegrees, 100× too
    large (issue #230).  Two bands, split by the rule a reader's repairs
    follow (a contradiction raises, a report says so):

    - **past 180° raises**, naming the file, the reader and the range.  No
      scattering angle exceeds 180°, so the axis contradicts the claim that it
      is 2θ, and no exotic geometry makes it real;
    - **at or below 0° reports** ``PATTERN_X_AXIS_IMPLAUSIBLE`` and reads.  A
      scan through zero is geometrically real on a detector covering both
      sides, but no Bragg reflection lies there, and a header row read as data
      lands there too (issue #266's lands at exactly 0).

    The refusal and the report both run on every call, as do the two below.

    ``PATTERN_SIGMA_CONSTANT`` is here for the dead-channel reason: a σ
    identical on every point makes the fit unweighted whichever reader
    produced it, so it is a property of the answer and not of one format.
    Issue #266 met it in ``xy``, which adopts any third column; on
    this hook it also reaches a GSAS esd column, a pdCIF weight loop and a
    ``.chi`` third column.  The σ is kept, because a uniform σ is legal.

    **A σ of zero or below is ruled here, for every format** (WP-1952, WP-2002
    B5).  Such an esd states no weight: zero claims an exact intensity and a
    negative one has no meaning.  So by default the channel leaves the fit
    (``PatternData.nonpositive_sigma = "exclude"``) and
    ``PATTERN_SIGMA_NONPOSITIVE`` counts it and names where it sits.  The values
    stay the file's.  ``nonpositive_sigma="poisson"`` weights such channels by
    √max(y, 1) instead, one count at a zero count, for a file that wrote √0 for
    a channel that counted nothing; the caller asked, so nothing is reported,
    and ``RefinementResult.sigma_rule`` counts them.  A column with no positive
    σ at all states no weight anywhere and is not read, and the same code says
    so.  The ``xy`` and ``chi`` readers declined one in silence until WP-1952;
    they now hand it here.

    **A pattern with no usable σ whose intensities no count can take says so**
    (``PATTERN_INTENSITY_NOT_COUNTS``, WP-1952, WP-2002 B5.2).  With no σ the
    fit weights each point by the Poisson σ = √max(y, 1), which is right for
    raw counts and, up to one constant factor that moves χ² but no parameter
    and no esd (an esd carries √χ²_red), for any column proportional to them
    and never below 1.  Where it is wrong is the floor: an intensity between 0
    and 1, or below 0, is not a count, and the fallback gives it σ = 1.  A
    pattern normalised below one count gets weight 1 on every point that way,
    an unweighted fit, in silence.  So such points are counted and placed,
    with no threshold: one of them is already proof the column is not raw
    counts.  A zero is not counted: on raw counts one count at a zero count is
    the floor's purpose, and on a scaled column the fractional or negative
    values are what show the scale.  It fires beside
    ``PATTERN_INTENSITY_SCALED`` too, since that code cannot say how many
    points sit at the floor.
    """
    p = Path(path)
    fmt = identify_format(p)
    # Collected on every call and kept on the pattern (WP-2304), so a fit
    # meets them whether or not the caller passed a list.  The caller's list
    # is extended in ``finally``: a refusal's notes reach it, as they did when
    # the readers wrote into it directly.
    notes: list[Diagnostic] = []
    try:
        kwargs = reader_options_for(fmt, options, diagnostics=notes)
        # ruled here rather than in each reader: every format's σ meets it
        rule = kwargs.pop("nonpositive_sigma", "exclude")
        if rule not in NONPOSITIVE_SIGMA_RULES:
            raise ValueError(f"reader option nonpositive_sigma= takes one of "
                             f"{list(NONPOSITIVE_SIGMA_RULES)}, got {rule!r}")
        data = fmt.read(p, diagnostics=notes, **kwargs)
        # the checks below quote the reader that read the points: a container
        # (zip_collection, WP-1315) hands a member to its own reader, which
        # writes its name, or its name and a record layout (``gsas-fxye``), as
        # "format"
        reader = _READERS_BY_NAME.get(
            data.metadata.get("format", "").split("-")[0], fmt)
        notes.extend(_apply_nonpositive_sigma(data, rule, p.name))
        notes.extend(_not_counts_diagnostics(data, p.name))
        notes.extend(_axis_diagnostics(data, reader, p.name))
        notes.extend(_constant_sigma_diagnostics(data, reader, p.name))
        notes.extend(_dead_channel_diagnostics(data, p.name))
        notes.extend(_peak_list_diagnostics(data, reader, p))
    finally:
        if diagnostics is not None:
            diagnostics.extend(notes)
    data.diagnostics = list(notes)
    return data


#: Each registered format by name, for the checks :func:`read_pattern` runs on
#: what a reader handed back.
_READERS_BY_NAME: dict[str, PatternFormat] = {f.name: f for f in PATTERN_FORMATS}

#: The spellings ``nonpositive_sigma=`` takes, ``PatternData``'s own.
NONPOSITIVE_SIGMA_RULES: tuple[str, ...] = get_args(NonPositiveSigma)


def _apply_nonpositive_sigma(data: PatternData, rule: str,
                             name: str) -> list[Diagnostic]:
    """Set ``data``'s σ ≤ 0 rule and report it — :func:`read_pattern` says why
    it is here.  Applied whether or not a caller passed the list."""
    data.nonpositive_sigma = rule  # type: ignore[assignment]
    if data.sigma is None:
        return []
    sigma = np.asarray(data.sigma, dtype=np.float64)
    bad = sigma <= 0
    if not bad.any():
        return []
    n_zero, n_neg = int((sigma == 0).sum()), int((sigma < 0).sum())
    parts = ([f"{n_zero} zero"] if n_zero else []) + (
        [f"{n_neg} negative"] if n_neg else [])
    what = " and ".join(parts)
    if bad.all():
        data.sigma = None
        return [Diagnostic(
            level="warning", code="PATTERN_SIGMA_NONPOSITIVE",
            message=(f"{name}: every one of its {sigma.size} σ values is zero "
                     f"or negative ({what}), so the column states no weight "
                     f"and was not read. The Poisson σ = √max(y, 1) is used "
                     f"instead."),
            where=["sigma"], value=float(sigma.size),
            suggestion=("If the file's intensities are not raw counts, the "
                        "Poisson σ is not theirs: supply σ yourself, or quote "
                        "χ² and esds knowing the weights are assumed."))]
    if rule != "exclude":
        return []
    unit = "°" if data.axis == "two_theta" else " µs"
    label = "2θ" if data.axis == "two_theta" else "flight time"
    named, shown = _point_runs(data.x(), np.flatnonzero(bad), unit)
    n = int(bad.sum())
    has = "has" if n == 1 else "have"
    n_y0 = int((data.y()[bad] == 0).sum())
    return [Diagnostic(
        level="warning", code="PATTERN_SIGMA_NONPOSITIVE",
        message=(f"{name}: {n} of {sigma.size} points {has} a σ of zero or "
                 f"below ({what}), at {label} {shown}. {n_y0} of them "
                 f"record an intensity of zero. Such a σ states no weight, so "
                 f"these points are left out of the fit."),
        where=named,
        value=float(n),
        suggestion=("If these are channels that counted zero and the file "
                    "wrote σ = √0, read it with nonpositive_sigma='poisson' "
                    "to weight them at σ = √max(y, 1), one count at a zero "
                    "count."))]


def _not_counts_diagnostics(data: PatternData, name: str) -> list[Diagnostic]:
    """``PATTERN_INTENSITY_NOT_COUNTS`` — :func:`read_pattern` says why it is here."""
    if data.sigma is not None:
        return []
    y = np.asarray(data.y(), dtype=np.float64)
    # every point, the ones a reader excluded too (a FullProf Ins = 0 count
    # below zero): one such value already shows the column is not raw counts,
    # which is what a background-subtracted file needs to hear (WP-2337)
    frac = np.isfinite(y) & (y > 0) & (y < 1)
    neg = np.isfinite(y) & (y < 0)
    bad = frac | neg
    if not bad.any():
        return []
    n_frac, n_neg = int(frac.sum()), int(neg.sum())
    parts = ([f"{n_frac} between 0 and 1"] if n_frac else []) + (
        [f"{n_neg} below 0"] if n_neg else [])
    unit = "°" if data.axis == "two_theta" else " µs"
    label = "2θ" if data.axis == "two_theta" else "flight time"
    named, shown = _point_runs(data.x(), np.flatnonzero(bad), unit)
    n = int(bad.sum())
    has = "has" if n == 1 else "have"
    return [Diagnostic(
        level="warning", code="PATTERN_INTENSITY_NOT_COUNTS",
        message=(f"{name}: the pattern carries no usable σ, so each fitted point is "
                 f"weighted by the Poisson σ = √max(y, 1). "
                 f"{n} of {y.size} points {has} an intensity no count can "
                 f"take ({' and '.join(parts)}), at {label} {shown}."),
        where=named,
        value=float(n),
        suggestion=("If the intensities were scaled or had a background "
                    "subtracted, supply σ carried from the raw counts, or quote "
                    "χ² and esds knowing the weights are assumed."))]


def _constant_sigma_diagnostics(data: PatternData, fmt: PatternFormat,
                                name: str) -> list[Diagnostic]:
    """``PATTERN_SIGMA_CONSTANT`` — :func:`read_pattern` says why it is here."""
    if data.sigma is None:
        return []
    sigma = np.asarray(data.sigma, dtype=np.float64)
    if not np.all(sigma == sigma[0]):
        return []
    v = float(sigma[0])
    return [Diagnostic(
        level="warning", code="PATTERN_SIGMA_CONSTANT",
        message=(
            f"{name}: σ is {v:g} on every one of its {sigma.size} points, as "
            f"{fmt.title} read it."),
        suggestion=(
            "If the column is a placeholder or a flag, set pattern.sigma = "
            "None to fall back to Poisson weights √max(y, 1). Otherwise "
            "re-export the file with its esd where this reader looks for it."),
        value=v,
    )]


#: No scattering angle exceeds this, so an axis running past it is not 2θ.
TWO_THETA_MAX_DEG = 180.0


def _axis_diagnostics(data: PatternData, fmt: PatternFormat,
                      name: str) -> list[Diagnostic]:
    """Refuse an axis past 180°, report one reaching 0° — :func:`read_pattern`
    says why each band gets which answer.

    A statement about **an angle**, so it abstains on a time-of-flight axis: a
    flight time in µs violates the [0, 180] bound by construction, and the
    reader that put it on ``pattern.tof`` did so off a declaration (a GSAS
    bintype, a Mantid unit line, an NXdata axis declared a flight time), which
    is the evidence this range check exists to stand in for when a
    format gives none."""
    if data.axis != "two_theta":
        return []
    tt = data.tt()
    lo, hi = float(tt[0]), float(tt[-1])
    if hi > TWO_THETA_MAX_DEG:
        hint = ""
        # checked before it is offered: only a range that division by 100
        # puts inside (0, 180] is evidence of centidegrees, and only the
        # two/three-column reader is where a GSAS file lands unconverted.
        # Every other reader knows its unit, so ÷100 would be a wrong lead.
        if (fmt.name == "xy" and 0.0 < lo
                and hi / 100.0 <= TWO_THETA_MAX_DEG):
            hint = (f" Divided by 100 it would run {lo / 100:g}° to "
                    f"{hi / 100:g}°. GSAS writes 2θ in centidegrees, and a "
                    "GSAS file whose BANK record is missing reads this way.")
        if "axis" in fmt.options and data.metadata.get("declared_axis") is None:
            # offered, never taken: a flight time and an angle are both
            # ascending columns of numbers, and only the caller knows which
            hint += (" If the column is a flight time in µs, declare it with "
                     "axis='tof'.")
        raise ValueError(
            f"{name} was read as {fmt.title}, and its x axis runs {lo:g}° to "
            f"{hi:g}°. No scattering angle exceeds 180°, so this axis is not "
            f"2θ in degrees.{hint}")
    if lo > 0.0:
        return []
    from ..background.diagnostics import _exclusion_interval

    at_or_below = tt[tt <= 0.0]
    # widened outward and never empty, so the interval the message asks the
    # caller to exclude contains every point it counted: a lone point at
    # exactly 0° (#266's header row) would otherwise print as (0.000, 0.000),
    # which check_interval refuses
    ex_lo, ex_hi = _exclusion_interval(lo, float(at_or_below[-1]))
    return [Diagnostic(
        level="warning", code="PATTERN_X_AXIS_IMPLAUSIBLE",
        message=(
            f"{name}: the x axis starts at {lo:g}°, and {at_or_below.size} of "
            f"its {tt.size} points sit at or below 0°. The file was read as "
            f"{fmt.title}, and that reader takes the axis to be 2θ in "
            f"degrees."),
        where=[f"{ex_lo:.3f}-{ex_hi:.3f}"],
        suggestion=(
            "Check that the axis is 2θ in degrees. If it is, exclude the "
            f"interval ({ex_lo:.3f}, {ex_hi:.3f}) before fitting."),
        value=lo,
    )]


def _dead_channel_diagnostics(data: PatternData, name: str) -> list[Diagnostic]:
    """``PATTERN_DEAD_CHANNELS`` for a pattern just read — see
    :func:`~rietx.background.diagnostics.dead_channels`, which is the one
    authority and answers nothing without the file's own σ column."""
    from ..background.diagnostics import _dead_interval, dead_channels

    if data.sigma is None or data.axis != "two_theta":
        return []  # the run and window lengths are degrees of 2θ
    # a channel the σ ≤ 0 rule left out of the fit is not a dead cell to
    # exclude: PATTERN_SIGMA_NONPOSITIVE has named it.  Under "poisson" it is
    # fitted at its stand-in σ, and the fit's own check (refine) reads that
    # weight, so this one does too and the two agree (WP-1952)
    keep = (~data.nonpositive_sigma_mask() if data.nonpositive_sigma == "exclude"
            else np.ones(len(data.intensity), dtype=bool))
    out = []
    for run in dead_channels(data.tt()[keep], data.y()[keep], data.sig()[keep]):
        lo, hi = _dead_interval(run)
        out.append(Diagnostic(
            level="warning", code="PATTERN_DEAD_CHANNELS",
            message=(
                f"{name}: {run.n_channels} channel(s) at "
                f"{lo:.3f}-{hi:.3f}° carry {run.level_fraction:.2%} of the "
                "local background, with an esd that fell with them. They "
                f"weigh about {run.weight_ratio:,.0f}× a live channel there."),
            where=[f"{lo:.3f}-{hi:.3f}"],
            suggestion=(
                f"Exclude the interval ({lo:.3f}, {hi:.3f}) before fitting."),
        ))
    return out


def _peak_list_diagnostics(data: PatternData, reader: PatternFormat,
                           p: Path) -> list[Diagnostic]:
    """``PATTERN_MAY_BE_PEAK_LIST``: a ``.pks`` or ``.udi`` the ASCII reader
    opened, whose positions are not a scan's (:func:`.formats.peaklist.uneven_steps`).

    The suffix names a table of reflections, and columns of plain numbers let the
    file past the refusal made on that name.  An even step settles it as a scan
    and nothing is said.  Any other spacing is what reflections have, and what a
    scan with a changing step has too, so the two are left to the caller.  A zip's
    member is judged on its own name.  Flight-time bins widen along the axis, so a
    time-of-flight axis is not judged."""
    member = data.metadata.get("source_file", p.name)
    suffix = Path(member).suffix.lower()
    if suffix not in _PEAK_LIST_SUFFIXES or reader.name != "xy" or data.axis != "two_theta":
        return []
    name = p.name if member == p.name else f"{member} in {p.name}"
    x = data.x()
    if not uneven_steps(x):
        return []
    steps = np.diff(x)
    lo, hi = float(steps.min()), float(steps.max())
    return [Diagnostic(
        level="warning", code="PATTERN_MAY_BE_PEAK_LIST",
        message=(
            f"{name}: {suffix} is the suffix of a peak list, a table of "
            f"reflection positions and heights. The file's {x.size} rows are plain "
            f"numbers, so it was read as a measured scan, but their steps run from "
            f"{lo:.4g} to {hi:.4g}°. A scan's are normally equal."),
        where=["two_theta"], value=hi,
        suggestion=(
            "If the rows are reflections, do not refine against them: "
            "rietx.index_pattern takes the positions. If they are a scan measured "
            "with a changing step, nothing needs doing."),
    )]


def list_scans(path: str | Path) -> list[ScanInfo]:
    """What there is to choose between in a file that holds several measurements.

    The companion to the ``scan`` reader option: a choice cannot honestly be
    offered without saying what the alternatives are, which is what a CLI
    listing and the import wizard's scan picker both need.  It is *not* on the
    preview path — ``scan_count`` travels in the pattern's own metadata from the
    single read, so showing "3 scans" never costs a second parse of a 60 MB file.

    A format that holds one measurement per file is refused rather than answered
    with a one-element list: "this file has one scan" and "this format has no
    scan structure" are different answers, and only the second is true of a
    pdCIF.
    """
    p = Path(path)
    fmt = identify_format(p)
    if fmt.scans is None:
        raise ValueError(f"{p.name} was read as {fmt.title}, which holds one "
                         "measurement per file — there are no scans to list")
    return fmt.scans(p)


def identify_format(path: str | Path) -> PatternFormat:
    """Which registered format claims ``path`` — the dispatch, written once.

    Reachable as a refusal since ``xy`` stopped being total: a file no format
    claims is one this build cannot read, and saying **which formats it can**
    is the whole difference between a message and a traceback.  Built from the
    registry rather than written out, so a format added tomorrow appears in it.

    **The list is the readers, not the registry** — ``refuses`` entries are
    filtered out, as ``cli.py`` already does for the same purpose.  They are
    formats recognised *in order to be declined*, so listing one under
    "Supported" contradicts the sentence it follows, and WP-1407 made that
    visible rather than new: with a peak-list entry it read oddly, and with an
    "Unrecognised binary .raw" entry it told a user their unrecognised binary
    ``.raw`` was unreadable and then offered it as a supported format.
    """
    p = Path(path)
    for fmt in PATTERN_FORMATS:
        if fmt.matches(p):
            return fmt
    why = binary_note(head(p))
    raise ValueError(
        f"{p.name} is not a powder pattern this build can read{why}. "
        f"Supported: {_supported_formats()}")
