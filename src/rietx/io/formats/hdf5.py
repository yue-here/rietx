"""NeXus / HDF5 — an in-situ reel, N patterns against one shared axis (WP-1316).

Spec: the HDF5 file format specification (the superblock signature) and the
NeXus format standard's ``NXdata`` base class (https://www.nexusformat.org).
The signature, the class attribute and the attribute names below are interface
facts, written down here; the parser is this package's own, ported from a
maintainer-local prototype's *rules* and not from its code::

    offset 0   \\x89 H D F \\r \\n \\x1a \\n          the HDF5 signature
    <group>    @NX_class = "NXdata"
               @signal   = "<name of the intensity dataset>"
               @axes     = ["<axis of dim 0>" or ".", "<axis of dim 1>"]
               @<axis>_indices = <the dim that axis spans>   (optional)
      <signal>            1-D (one pattern) or 2-D (one pattern per row)
      <signal>_errors     same shape, the esds                (optional)
      <axis>              1-D, one value per point of its dim
    @default   on the root and on an NXentry: the group to show first

**Dispatch is structural**: the eight-byte signature at offset 0, which no
other registered format can imitate (a file with a userblock, its signature at
512, 1024, …, is not recognised and meets ``xy``'s "looks binary" refusal).
Recognising the file needs nothing; reading
it needs h5py, which is the ``hdf5`` extra and **not** a dependency, so without
it the file is refused by name with the install line rather than falling to the
ASCII catch-all as "it looks binary".  There is no pure-python HDF5, so the
extra gates the format instead of accelerating a path (``io/CLAUDE.md`` § Per
format, the numba precedent).

**Two tiers of authority, cheapest first.**  An ``NXdata`` group's
``@signal``/``@axes`` is schema-named: it says which dataset is the intensity and
which is the axis of each dimension, and it cannot disagree with itself, so it is
trusted — and a declaration that does contradict itself (an axis whose length is
not its dimension's) is refused, never repaired, as is one that does not say
which dimension a name labels (an ``@axes`` shorter than the signal's rank with
no ``@<axis>_indices``).  The pre-2014 form, ``@axis=N`` on each axis
dataset, is read as a declaration too, its dimension taken from its length
(:func:`_legacy_axes`).  ``@default`` is followed from the root, or from the
one NXentry where the root names nothing; a file of several NXentry groups each
declaring a pattern is refused, since ``@default`` names what to show and not
that the rest is not data.  A raw spallation run, neutron events or counts by
pixel and flight time with no pattern declared beside them, is refused as one and
sent to Mantid for focusing (:func:`_raw_run`, issue #1446).  A file with no usable
``NXdata`` (attribute-less HDF5, as some beamlines write) is **searched**: a 2-D
numeric block, and a 1-D numeric dataset whose length matches one of the block's
dimensions, is strictly monotonic, and spans what a 2θ scan can
(0 ≤ x₀ < 180°, x₁ ≤ 180°, a span over :data:`MIN_TWO_THETA_SPAN_DEG`) or what a
Q axis can (0 ≤ x₀ < 30 Å⁻¹, x₁ ≤ 30, a span over
:data:`MIN_Q_SPAN_PER_ANGSTROM`).  The matching length picks the block's
orientation.  Those discriminators are also what refuse the machine-learning
trap — a naive "2-D and big enough" test would take a 256×256 weight matrix for
a reel.  A temperature (by name or unit) is never taken for the axis, however
2θ-like its span.  A found axis is inference, so it always reads with
``PATTERN_X_AXIS_ASSUMED``, whatever it is called.

**The axis rule is the package's, unchanged** (:func:`base.check_axis`): a
recognisable 2θ reads silently, a recognisable something else (a Q axis, a
d-spacing, an ω rocking curve, a φ ring) is refused naming it, and an
unrecognisable one reads as 2θ and says so.  Q is refused rather than
converted, since the conversion needs a wavelength the reader must not assume.

**A declared flight time is the rule's second row**: an ``@axes`` dataset
called a flight time (``tof``, ``time_of_flight``) in µs, or one whose unit is
Mantid's word ``TOF``, which is µs (read as ``xy`` reads ``Time-of-flight``),
reads onto ``PatternData.tof``.  A µs unit says how long and not what was
timed, a flight time, a delay and an elapsed time being all stated in it, so
an axis in µs, however spelled, under any other name is refused, alone or
beside another axis (:func:`_refuse_unnamed_time`).  A flight-time name with no unit,
or another one, is refused too (the container holds µs, and which unit the
file meant is not the reader's to assume), and a µs unit on an axis whose name
says another quantity is a contradiction, refused.  The search tier never
reads one: a found axis is inference, and a flight time is read only where a
group declares it.  :func:`list_hdf5_scans` refuses a time where the read does.  On a 2-D signal a declared 2θ axis is the abscissa
whatever the other axis is (a 2θ reel against a delay in µs is one pattern
per delay), and a named flight time is the abscissa against a ``time`` in µs.

**The intensity basis of a flight-time pattern comes from the signal's**
``@units`` (:func:`base.basis_from_unit`, ``xy``'s reading): a count per µs is
``'density'``, a unit with a time word that reading does not understand
(``counts us``, ``counts/ms``) undetermined, a count and nothing more (``Counts``, ``Counts per channel``)
``'counts'``, and a count divided by anything else (``Counts per microAmp.hour``)
undetermined too.
An axis's ``@distribution`` flag, which Mantid's processed files carry, says
the same thing a second time: 1 where the signal was divided by the channel
width, 0 where it was not.  It is read only to check the unit
(:func:`_distribution`).  Where the two disagree neither is taken, and where
the unit settles nothing the flag is quoted and does not settle it either.
With the basis ``None``, ``PATTERN_INTENSITY_BASIS_UNKNOWN`` says so, and a fit
refuses until the caller declares it
(:func:`~rietx.schemas.pattern.require_intensity_basis`), the shape ``gsas``
and ``xy`` have.

**σ, in the tiers the other formats use**: the ``errors`` dataset where the
group declares one with a positive entry (structural, trusted); on a
flight-time pattern whose signal states a count over µs and nothing else and
holds no negative value, the Poisson σ of the count y·W, W the channel width
(:func:`base.sigma_from_density`, ``PATTERN_SIGMA_FROM_DENSITY``), because the
unit that declares the basis declares the count too, whole numbers or not;
any other density (``counts/us/uAh``, ``1/us``, a negative value) has no
count to take a σ from and is withheld with ``PATTERN_INTENSITY_SCALED``,
whole numbers or not; the Poisson fallback where
every intensity in the scan is a whole number (counts); a rate's σ, √(y·t)/t,
where an NXmonitor or NXdetector ``count_time`` states the time t with its
unit and every y·t is a whole number (:func:`_count_time`); and otherwise
**withheld** with ``PATTERN_INTENSITY_SCALED``
(:func:`base.sigma_by_arithmetic`), since a normalised block's scale cannot be
verified from the file.  A count per µs takes its tier even where the file
also states a ``count_time``: its normalisation is per µs of flight time, not
per second of counting.  For a count per µs, an ``errors``
dataset with no positive entry states no weight and the density tier applies
as if there were none.

**A scan read as counts is checked for counting noise** (issue #1618), and the
check only ever reports.  A whole-number block is counts by the arithmetic
above, but a simulated pattern rounded to integers passes that test too, and
the Poisson σ then claims a noise the data does not carry.  The point-to-point
noise is measured as DER_SNR measures it (:func:`_sub_poisson`), against what
Poisson counts of the same size give.  A measured scan sits near 1, and peaks
only raise it.  A scan below :data:`SUB_POISSON_RATIO` reports
``PATTERN_SUB_POISSON``.  The σ is kept, since a smoothed or interpolated
measurement fails the check too, and only the file's history says which.

**A series coordinate is surfaced only where the file names it** (WP-1110 item
17): the ``NXdata`` axis declared for the reel's other dimension labels each
scan, and becomes ``temperature_k`` only when it is a temperature in kelvin.
An axis the search found is never read as a coordinate.  The wavelength an
NXmonochromator states in Å becomes ``wavelength``, recorded and never used
(:func:`_wavelength`).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np

from ..._about import DIST_NAME, HDF5_EXTRA
from ...schemas.common import Diagnostic
from ...schemas.pattern import AxisKind, IntensityBasis, PatternData
from .base import (
    PatternFormat,
    ScanInfo,
    ascending,
    basis_from_unit,
    check_axis,
    head,
    integral,
    is_count_per_us,
    pattern_data,
    report_varying_time,
    require_scan,
    sigma_by_arithmetic,
    sigma_from_density,
    varies,
)

#: The HDF5 superblock signature, at offset 0 of every file this reader takes.
HDF5_MAGIC = b"\x89HDF\r\n\x1a\n"

#: No scattering angle exceeds 180°, so neither end of a 2θ axis may.
MAX_TWO_THETA_DEG = 180.0
#: The narrowest span a found axis may have and still be taken for a powder
#: 2θ scan.  A discriminator for the search tier only, from the prototype's
#: rules (issue #135); a declared axis is never held to it.
MIN_TWO_THETA_SPAN_DEG = 5.0
#: The largest Q a found axis may reach and still be taken for a momentum
#: transfer in Å⁻¹ — the prototype's bound, which a found axis is refused at.
MAX_Q_PER_ANGSTROM = 30.0
#: The narrowest span a found axis may have and still be taken for a Q axis.
MIN_Q_SPAN_PER_ANGSTROM = 1.0
#: The noise ratio below which a scan read as counts reports
#: ``PATTERN_SUB_POISSON``: its point-to-point noise over what Poisson counts
#: of its size give.  A measured scan sits near 1, peaks raising it; a
#: noise-free one at 0.  Poisson scans drawn at 22 mean counts from 0.02 to
#: 10⁴, 3000 at each, never fell below 0.56 at :data:`SUB_POISSON_MIN_POINTS`
#: points (WP-1316).  *(Chosen: WP-1316, 2026-12-17 — a factor of four below
#: a measured scan's 1, above the noise-free 0; approved by the maintainer
#: 2026-12-18.)*
SUB_POISSON_RATIO = 0.25
#: The fewest second-difference points the check speaks on, counting only
#: those whose Poisson variance is above zero.  The median's own scatter is
#: about 1.2/√n of the ratio for independent points, so at 100 the threshold
#: sits about five of those below 1 once the overlap of neighbouring stencils
#: is allowed for; a shorter or emptier scan is not checked.  *(Chosen:
#: WP-1316, 2026-12-17 — about five median standard errors of margin, and a
#: measured null that never fell below 0.56; approved by the maintainer
#: 2026-12-18.)*
SUB_POISSON_MIN_POINTS = 100
#: The median of |z| for a standard normal z, which turns a median absolute
#: deviation into a standard deviation.
_HALF_NORMAL_MEDIAN = NormalDist().inv_cdf(0.75)


def _norm(text: str) -> str:
    # the micro sign and the Greek mu are both written for µ, and both fall
    # outside the kept characters, so "µs" would otherwise read as "s"
    lowered = text.lower().replace("\u00b5", "u").replace("\u03bc", "u")
    return re.sub(r"[^a-z0-9å]", "", lowered)


#: Axis names that are 2θ, normalised.  ``polar_angle`` is the NeXus name for
#: the scattering angle (NXmonopd, NXdetector).
_TWO_THETA_NAMES = frozenset({"twotheta", "2theta", "tth", "2th", "polarangle"})

_Q = ("a momentum transfer Q, which becomes 2θ only through a wavelength this "
      "reader must not assume")
#: Axis names that are recognisably **not** 2θ, with what each one measures.
_OTHER_NAMES: dict[str, str] = {
    "q": _Q, "qq": _Q, "momentumtransfer": _Q,
    "d": "a d-spacing", "dspacing": "a d-spacing",
    # pyFAI's other radial units, ``r_mm``, ``r_m`` and ``d*2_A^-2``
    "r": "a detector coordinate", "radius": "a detector coordinate",
    "d2": "a reciprocal spacing squared, 1/d²",
    "omega": "a rocking curve about ω, which measures crystal misorientation "
             "at one fixed 2θ",
    "phi": "a φ rotation — one ring of a pole figure",
    "chi": "a χ tilt — one arc of a pole figure",
    "energy": "a photon energy — an energy-dispersive scan",
}
#: Units that say what an axis is when its name does not, normalised.
_OTHER_UNITS: dict[str, str] = {
    **{u: _Q for u in ("1angstrom", "angstrom1", "1å", "å1", "1a", "a1",
                       "1nm", "nm1", "invangstrom")},
    **{u: "a photon energy — an energy-dispersive scan" for u in ("ev", "kev")},
    **{u: "an angle in radians, which this reader does not convert to degrees"
       for u in ("rad", "radian", "radians", "mrad", "urad", "microradian",
                 "microradians")},
    **{u: "a d-spacing" for u in ("a", "å", "ang", "angstrom", "angstroms",
                                  "nm", "nanometre", "nanometer")},
}
#: Axis names that are a neutron flight time, normalised.  Read as one only
#: in µs (:func:`_classify`).  Mantid writes its unit word, ``TOF``, in the
#: unit's place, and that unit is µs; ``xy`` reads its ``Time-of-flight`` the
#: same way, so as a unit either word says both things.
_TOF_NAMES = frozenset({"tof", "timeofflight"})
#: Every spelling of µs, the one unit ``PatternData.tof`` holds, normalised
#: (``µs`` and ``μs`` normalise to ``us``).  Read under a flight-time name; it
#: contradicts or leaves open any other (:func:`_classify`).
_MICROSECOND_UNITS = frozenset({
    "us", "usec", "usecs", "microsec", "microsecs", "microsecond",
    "microseconds"})
#: Name suffixes that are a unit of time other than µs: ``tof_ms`` in ``us``
#: states two units.
_OTHER_TIME_SUFFIXES = frozenset({"s", "sec", "ms", "msec", "ns", "nsec"})
#: What an axis in µs is when neither its name nor its unit says flight time.
_UNNAMED_TIME = ("a time in µs, a unit that does not say what was timed (a "
                 "neutron flight time, a delay, an elapsed time)")
#: Series-axis names that are the specimen temperature, normalised.
_TEMPERATURE_NAMES = frozenset({"temperature", "temp", "sampletemperature"})
#: Units of a temperature, normalised (``°C`` normalises to ``c``).
_TEMPERATURE_UNITS = frozenset({"k", "kelvin", "c", "degc", "celsius"})
#: Units of a counting time, normalised, each with its length in seconds.  A
#: ``count_time`` stating none of these has no known length and is not used.
_TIME_UNITS: dict[str, float] = {
    **dict.fromkeys(("s", "sec", "secs", "second", "seconds"), 1.0),
    **dict.fromkeys(("ms", "millisecond", "milliseconds"), 1e-3),
    **dict.fromkeys(("us", "microsecond", "microseconds"), 1e-6),
    **dict.fromkeys(("min", "minute", "minutes"), 60.0),
}
#: Spellings of the ångström, normalised (``Å`` stays ``å``).
_ANGSTROM_UNITS = frozenset({"å", "a", "ang", "angstrom", "angstroms"})
#: The NeXus base classes that carry a ``count_time`` field, "elapsed actual
#: counting time", in units of time.
_COUNTING_CLASSES = ("NXmonitor", "NXdetector")


@dataclass(frozen=True)
class _Reel:
    """Where the patterns are, and what said so."""

    #: the intensity block's path: 1-D (one pattern) or 2-D (one per row/column)
    block: str
    #: the axis dataset's path
    axis: str
    #: the block dimension the axis runs along
    x_dim: int
    #: True where an NXdata group declared it, False where the search found it
    declared: bool
    #: the NXdata group, for the messages, when ``declared``
    group: str | None = None
    #: the esd dataset's path, same shape as the block
    errors: str | None = None
    #: the declared axis of the *other* dimension: the series coordinate
    series: str | None = None


def _h5py(path: Path) -> Any:
    """h5py, or a refusal naming the file and the install line."""
    try:
        import h5py
    except ImportError:
        raise ValueError(
            f"{path.name} is an HDF5 file (NeXus .nxs/.h5), and reading one needs "
            f"h5py, which this install lacks: pip install '{DIST_NAME}[{HDF5_EXTRA}]'"
        ) from None
    return h5py


def _text(value: Any) -> str | None:
    """An attribute or scalar dataset value as text, else ``None``."""
    if isinstance(value, np.ndarray):
        if value.size != 1:
            return None
        value = value.reshape(-1)[0]
    if isinstance(value, (bytes, np.bytes_)):
        return bytes(value).decode("utf-8", "replace")
    if isinstance(value, str):
        return value
    return None


def _attr(obj: Any, key: str) -> str | None:
    return _text(obj.attrs.get(key))


def _names(value: Any) -> list[str] | None:
    """``@axes`` as a list: an array of names, or one name, or the older
    ``"a:b"`` / ``"a,b"`` string form."""
    if value is None:
        return None
    if isinstance(value, np.ndarray) and value.size > 1:
        out = [_text(v) for v in value.reshape(-1)]
        return None if any(v is None for v in out) else [str(v) for v in out]
    one = _text(value)
    if one is None:
        return None
    return [n.strip() for n in re.split(r"[:,]", one)]


def _key(name: str, units: str | None) -> tuple[str, str | None]:
    """``(the axis's vocabulary word, its units)``: the name normalised, or,
    where the whole name is not a vocabulary word, split at the last ``_``
    that leaves one before it, the rest being the unit when none is stated."""
    raw = name.rsplit("/", 1)[-1]
    key = _norm(raw)
    known = _TWO_THETA_NAMES | _TOF_NAMES | set(_OTHER_NAMES)
    if key not in known:
        cuts = [i for i, c in enumerate(raw) if c == "_"]
        for i in reversed(cuts):
            if _norm(raw[:i]) in known:
                return _norm(raw[:i]), units or raw[i + 1:]
    return key, units


def _classify(name: str, units: str | None, *,
              declared: bool = True) -> tuple[AxisKind | None, str | None]:
    """``(the axis it is, what else it is)`` from the axis's own name and units.

    A unit that says what the axis is outranks the name, so ``two_theta`` in
    radians is refused rather than read as degrees.  A name carrying its unit
    as a suffix (pyFAI writes ``2th_deg``, ``q_nm^-1``; other writers
    ``two_theta_rad``) is split at the last ``_`` that leaves a vocabulary word
    before it, when the whole name is not already one.

    A flight time is a flight-time name in µs, or, on a ``declared`` axis whose
    name says nothing, the unit word ``TOF``.  A µs unit under a name that says
    another quantity contradicts it, and under any other name is
    :data:`_UNNAMED_TIME`; a flight-time name in no unit or another is refused,
    the container holding µs only."""
    suffix = _norm(name.rsplit("_", 1)[-1])
    key, units = _key(name, units)
    known = _TWO_THETA_NAMES | _TOF_NAMES | set(_OTHER_NAMES)
    unit = _norm(units or "")
    if key in _TOF_NAMES and unit in _MICROSECOND_UNITS | _TOF_NAMES:
        if suffix in _OTHER_TIME_SUFFIXES:
            return None, (f"a neutron flight time in {suffix!r} by its name and "
                          f"in {units!r} by its unit, a declaration that "
                          "contradicts itself")
        return "tof", None
    if unit in _MICROSECOND_UNITS:
        if key in known and suffix not in _TOF_NAMES:
            return None, ("a time by its unit and not by its name, a "
                          "declaration that contradicts itself")
        return None, _UNNAMED_TIME
    if declared and unit in _TOF_NAMES and key not in known:
        return "tof", None
    said = _OTHER_UNITS.get(unit)
    if said is not None:
        return None, said
    if key in _TOF_NAMES:
        return None, ("a neutron flight time "
                      + (f"in {units!r}" if units else "with no unit stated")
                      + ", and a pattern holds flight times in µs only, so "
                      "which unit the file meant is not the reader's to assume")
    if key in _TWO_THETA_NAMES:
        return "two_theta", None
    return None, _OTHER_NAMES.get(key)


def _is_temperature(f: Any, axis: str) -> bool:
    """A series coordinate by its name or its unit, so never an abscissa."""
    return (_norm(axis.rsplit("/", 1)[-1]) in _TEMPERATURE_NAMES
            or _norm(_attr(f[axis], "units") or "") in _TEMPERATURE_UNITS)


def _stated(f: Any, axis: str) -> str:
    units = _attr(f[axis], "units")
    name = axis.rsplit("/", 1)[-1]
    return f"{name} [{units}]" if units else name


def _numeric(obj: Any, h5py: Any) -> bool:
    return isinstance(obj, h5py.Dataset) and obj.dtype.kind in "iuf"


def _nxdata_groups(f: Any, h5py: Any) -> list[str]:
    found: list[str] = []

    def visit(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Group) and _attr(obj, "NX_class") == "NXdata":
            found.append(obj.name)

    f.visititems(visit)
    return found


def _entries(f: Any, h5py: Any) -> list[str]:
    """The root's NXentry groups."""
    return [g.name for g in f.values()
            if isinstance(g, h5py.Group) and _attr(g, "NX_class") == "NXentry"]


def _holds_signal(group: Any, h5py: Any) -> bool:
    """An NXdata group declaring a 1-D or 2-D numeric signal."""
    name = _signal(group, h5py)
    return (name is not None and _numeric(group[name], h5py)
            and group[name].ndim in (1, 2))


def _default_group(f: Any, h5py: Any) -> str | None:
    """The NXdata the file's ``@default`` chain names, if it names one: from
    the root, or, where the root names nothing, from its one NXentry."""
    node = f
    if _attr(f, "default") is None:
        entries = _entries(f, h5py)
        if len(entries) != 1:
            return None
        node = f[entries[0]]
    for _ in range(3):
        name = _attr(node, "default")
        if name is None or name not in node:
            return None
        node = node[name]
        if not isinstance(node, h5py.Group):
            return None
        if _attr(node, "NX_class") == "NXdata":
            return node.name
    return None


def _signal(group: Any, h5py: Any) -> str | None:
    """The group's signal dataset name: ``@signal``, else a child carrying the
    older ``@signal=1``."""
    name = _attr(group, "signal")
    if name is not None:
        return name if name in group else None
    for key, child in group.items():
        flag = child.attrs.get("signal") if _numeric(child, h5py) else None
        if flag is not None and _is_one(flag):
            return key
    return None


def _is_one(flag: Any) -> bool:
    text = _text(flag)
    try:
        return float(text if text is not None
                     else np.asarray(flag).reshape(-1)[0]) == 1.0
    except (TypeError, ValueError):
        return False


def _legacy_axes(group: Any, sname: str, *, path: Path, gname: str,
                 h5py: Any) -> list[str] | None:
    """The axes a group declares the pre-2014 way, as a full ``@axes`` list
    (``.`` where a dimension has none), or ``None`` where no dataset carries
    the legacy ``@axis`` attribute.

    The legacy method marks each axis dataset with ``@axis=N`` and, where two
    share an N, the preferred one with ``@primary=1`` (NeXus manual, "Rules
    for Storing Data Items", the dimension-number method).  The manual counts
    N from the fastest-varying dimension, the last in C order; a 1-based count
    from the first dimension reads every 2-D file the other way round, and
    the number alone cannot say which convention a writer followed.  So the
    number says which datasets are axes, and the **length** says which
    dimension each one labels.  Where a length fits both dimensions (a square
    reel) the two readings disagree and nothing in the file settles it, so the
    file is refused (DESIGN-RULES Rule 1)."""
    signal = group[sname]
    marked: dict[int, list[str]] = {}
    for key, child in group.items():
        if key == sname or "axis" not in child.attrs:
            continue
        if not (_numeric(child, h5py) and child.ndim == 1):
            raise ValueError(
                f"{path.name}: {gname}/{key} carries the legacy @axis attribute "
                "and is not a 1-D numeric dataset, so it cannot be an axis")
        number = int(np.asarray(child.attrs["axis"]).reshape(-1)[0])
        if not 1 <= number <= signal.ndim:
            raise ValueError(
                f"{path.name}: {gname}/{key} carries @axis={number}, and its "
                f"signal {sname!r} has {signal.ndim} dimension(s), numbered 1 "
                f"to {signal.ndim}")
        marked.setdefault(number, []).append(key)
    if not marked:
        return None
    chosen: list[str] = []
    for number, keys in sorted(marked.items()):
        if len(keys) > 1:
            keys = [k for k in keys if "primary" in group[k].attrs
                    and _is_one(group[k].attrs["primary"])]
            if len(keys) != 1:
                shown = ", ".join(repr(k) for k in marked[number])
                raise ValueError(
                    f"{path.name}: {gname} marks {shown} with @axis={number}, "
                    "and not exactly one of them carries @primary=1, so which "
                    "one is the axis is not stated")
        chosen.append(keys[0])
    by_dim: dict[int, str] = {}
    for key in chosen:
        fits = [d for d in range(signal.ndim)
                if signal.shape[d] == group[key].shape[0]]
        if not fits:
            raise ValueError(
                f"{path.name}: {gname} marks {key!r} ({group[key].shape[0]} "
                f"points) as an axis of its signal {sname!r} with the legacy "
                f"@axis attribute, and no dimension of the signal, shape "
                f"{signal.shape}, has that length")
        if len(fits) > 1:
            raise ValueError(
                f"{path.name}: {gname} marks {key!r} as an axis of its square "
                f"signal {sname!r}, shape {signal.shape}, with the legacy @axis "
                "attribute, which counts dimensions from the fastest-varying "
                "one in the NeXus manual and from the first in other writers, "
                "so which dimension it labels is not stated. Declare the axes "
                "with the group's @axes attribute, one entry per dimension, "
                "the slowest-varying (first) dimension first and '.' for one "
                "with no axis")
        if fits[0] in by_dim:
            raise ValueError(
                f"{path.name}: {gname} marks both {by_dim[fits[0]]!r} and "
                f"{key!r} as axes with the legacy @axis attribute, and both "
                f"have the length of dimension {fits[0]} of {sname!r}, so which "
                "one labels it is not stated")
        by_dim[fits[0]] = key
    return [by_dim.get(d, ".") for d in range(signal.ndim)]


def _declared_reel(f: Any, gname: str, *, path: Path, h5py: Any) -> _Reel | None:
    """The reel an NXdata group declares, ``None`` if it declares no 1-/2-D
    numeric signal, or a refusal where the declaration contradicts itself."""
    group = f[gname]
    sname = _signal(group, h5py)
    if sname is None or not _numeric(group[sname], h5py):
        return None
    signal = group[sname]
    if signal.ndim not in (1, 2):
        return None
    axes = (_names(group.attrs.get("axes"))
            or _names(signal.attrs.get("axes"))
            or _legacy_axes(group, sname, path=path, gname=gname, h5py=h5py)
            or [])
    if len(axes) != signal.ndim:
        # a name's position is its dimension only in a full list: a short one
        # read by position puts a square reel's 2θ on the wrong dimension, and
        # no length check can see it
        bare = [n for n in axes if n not in (".", "")
                and f"{n}_indices" not in group.attrs]
        if bare:
            raise ValueError(
                f"{path.name}: {gname} @axes names {len(axes)} "
                f"{'axis' if len(axes) == 1 else 'axes'} for its "
                f"{signal.ndim}-D signal {sname!r}, and "
                f"{', '.join(repr(f'{n}_indices') for n in bare)} "
                f"{'is' if len(bare) == 1 else 'are'} not given, so which "
                "dimension each name labels is not stated. Declare one "
                "@axes entry per dimension ('.' for the scan dimension) or "
                "@<axis>_indices")
    by_dim: dict[int, str] = {}
    for position, name in enumerate(axes):
        if name in (".", ""):
            continue
        indices = group.attrs.get(f"{name}_indices")
        dim = int(np.asarray(indices).reshape(-1)[0]) if indices is not None \
            else position
        if not 0 <= dim < signal.ndim:
            raise ValueError(
                f"{path.name}: {gname} declares {name!r} as the axis of dimension "
                f"{dim} of its signal {sname!r}, which has {signal.ndim}")
        if name not in group or not _numeric(group[name], h5py) \
                or group[name].ndim != 1 or not 0 <= dim < signal.ndim:
            raise ValueError(
                f"{path.name}: {gname} declares {name!r} as an axis of its signal "
                f"{sname!r}, and it is not a 1-D numeric dataset of that group")
        if group[name].shape[0] != signal.shape[dim]:
            raise ValueError(
                f"{path.name}: {gname} declares {name!r} ({group[name].shape[0]} "
                f"points) as the axis of dimension {dim} of {sname!r}, which has "
                f"{signal.shape[dim]} — the declaration contradicts itself")
        by_dim[dim] = group[name].name
    if not by_dim:
        raise ValueError(
            f"{path.name}: {gname} declares a signal {sname!r} and no axis for it, "
            "so the file states no abscissa to read the pattern against")

    x_dim = _x_dim(f, by_dim, signal.ndim, path=path, gname=gname)
    other = 1 - x_dim if signal.ndim == 2 else None
    errors = None
    for name in (f"{sname}_errors", _attr(signal, "uncertainties"), "errors"):
        if name and name in group and _numeric(group[name], h5py):
            if group[name].shape != signal.shape:
                raise ValueError(
                    f"{path.name}: {gname}/{name} has shape {group[name].shape} and "
                    f"the signal it is the esds of has {signal.shape}")
            errors = group[name].name
            break
    return _Reel(block=signal.name, axis=by_dim[x_dim], x_dim=x_dim,
                 declared=True, group=gname, errors=errors,
                 series=by_dim.get(other) if other is not None else None)


def _x_dim(f: Any, by_dim: dict[int, str], ndim: int, *, path: Path,
           gname: str) -> int:
    """Which declared axis is the pattern's abscissa, the other being the
    series coordinate.  A temperature never is; a 2θ name decides, whatever the
    other axis is, so a 2θ reel against a delay or time in µs is one pattern
    per delay; failing one, a flight time (:func:`_classify`) decides, so
    ``tof`` is the abscissa against a ``time`` in µs.  Two of either kind are a
    map, refused.  Failing those, an axis in µs that is not called a flight
    time, and failing one, a name the axis rule refuses, each so that its
    refusal is reached (:func:`_check_axis`).  Failing that,
    an unclassified axis is taken only where nothing else could be the
    abscissa — a 1-D signal's, or the one declared on a 2-D signal's last
    dimension, NeXus's fastest-varying — and reads with
    ``PATTERN_X_AXIS_ASSUMED``; any other unclassified declaration is refused,
    since choosing between two unknown axes is the caller's."""
    # a temperature is the series coordinate, never what the points are against
    candidates = {d: a for d, a in by_dim.items() if not _is_temperature(f, a)}
    if not candidates:
        raise ValueError(
            f"{path.name}: {gname} declares only "
            f"{', '.join(repr(a.rsplit('/', 1)[-1]) for a in by_dim.values())} "
            "as an axis, a temperature — the series coordinate of a reel, not the "
            "abscissa its points were measured against")
    kinds = {d: _classify(a, _attr(f[a], "units")) for d, a in candidates.items()}
    two_theta = [d for d, (kind, _) in kinds.items() if kind == "two_theta"]
    if len(two_theta) == 2:
        raise ValueError(
            f"{path.name}: {gname} declares a 2θ axis on both dimensions, so its "
            "signal is a two-angle map, not a reel of powder patterns")
    if two_theta:
        return two_theta[0]
    tof = [d for d, (kind, _) in kinds.items() if kind == "tof"]
    if len(tof) == 2:
        shown = " and ".join(_stated(f, candidates[d]) for d in sorted(tof))
        raise ValueError(
            f"{path.name}: {gname} declares {shown}, a flight time on both "
            "dimensions, so its signal is a two-axis map, not a reel of powder "
            "patterns. Export each pattern against one flight-time axis.")
    if tof:
        return tof[0]
    unnamed = [d for d, (_, other) in kinds.items() if other is _UNNAMED_TIME]
    if unnamed:
        return unnamed[0]
    named = [d for d, (_, other) in kinds.items() if other is not None]
    if len(named) == 1:
        return named[0]
    if ndim == 1 or list(candidates) == [ndim - 1]:
        return ndim - 1
    shown = ", ".join(repr(a.rsplit("/", 1)[-1]) for a in candidates.values())
    raise ValueError(
        f"{path.name}: {gname} declares {shown} as the axes of its 2-D signal, "
        "and no name or unit says which one is the scattering angle or the "
        "flight time, so which dimension holds the patterns is not the reader's "
        "to choose")


def _span(x: np.ndarray) -> tuple[bool, bool]:
    """``(a 2θ scan could span this, a Q axis could)`` for a found axis, which
    must also be finite and strictly monotonic to be either."""
    if x.size < 2 or not np.all(np.isfinite(x)):
        return False, False
    step = np.diff(x)
    if not (np.all(step > 0) or np.all(step < 0)):
        return False, False
    lo, hi = float(x.min()), float(x.max())
    two_theta = (0.0 <= lo < MAX_TWO_THETA_DEG and hi <= MAX_TWO_THETA_DEG
                 and hi - lo > MIN_TWO_THETA_SPAN_DEG)
    q = (0.0 <= lo < MAX_Q_PER_ANGSTROM and hi <= MAX_Q_PER_ANGSTROM
         and hi - lo > MIN_Q_SPAN_PER_ANGSTROM)
    return two_theta, q


def _found_reel(f: Any, *, path: Path, h5py: Any) -> _Reel:
    """The search tier: one 2-D block and one axis matching a dimension of it."""
    blocks: list[str] = []
    lines: list[tuple[str, int]] = []

    def visit(name: str, obj: Any) -> None:
        if not _numeric(obj, h5py):
            return
        if obj.ndim == 2 and min(obj.shape) >= 2:
            blocks.append(obj.name)
        elif obj.ndim == 1 and obj.shape[0] >= 2:
            lines.append((obj.name, int(obj.shape[0])))

    f.visititems(visit)
    dims = {int(d) for b in blocks for d in f[b].shape}
    # a temperature is a series coordinate, by name or unit, as in the
    # declared tier, however 2θ-like its span
    axes = [name for name, n in lines
            if n in dims and not _is_temperature(f, name)
            and any(_span(np.asarray(f[name][()], dtype=np.float64)))]
    pairs = [(b, dim, a) for b in blocks for dim, n in enumerate(f[b].shape)
             for a in axes if f[a].shape[0] == n]
    if len(pairs) > 1:
        # a name that says what the axis is outranks one that says nothing, and
        # a µs unit under a name that is no flight time says nothing
        said = {a: _classify(a, _attr(f[a], "units"), declared=False) for a in axes}
        named = [p for p in pairs
                 if any(said[p[2]]) and said[p[2]][1] is not _UNNAMED_TIME]
        pairs = named or pairs
    if not pairs:
        raise ValueError(
            f"{path.name} holds no NXdata group declaring a signal, and no 2-D "
            "numeric block with a 1-D axis that matches one of its dimensions, "
            f"runs in one direction and spans what a 2θ scan (over "
            f"{MIN_TWO_THETA_SPAN_DEG:g}°, within 0–{MAX_TWO_THETA_DEG:g}°) or a "
            f"Q axis can — so nothing in it reads as a reel of powder patterns")
    if len(pairs) > 1:
        shown = "; ".join(f"{b} along dimension {d} against {a}"
                          for b, d, a in pairs[:5])
        raise ValueError(
            f"{path.name} declares no NXdata group, and its search finds "
            f"{len(pairs)} ways to read it as a reel ({shown}). Choosing between "
            "them is yours: declare one with an NXdata group's @signal and @axes")
    block, x_dim, axis = pairs[0]
    return _Reel(block=block, axis=axis, x_dim=x_dim, declared=False)


def _arrays(group: Any, h5py: Any) -> list[Any]:
    """The numeric datasets of ``group``, a link that opens nothing passed over."""
    out = []
    for name in group:
        try:
            obj = group[name]
        except (KeyError, OSError):     # a master file links to data files it lacks
            continue
        if _numeric(obj, h5py):
            out.append(obj)
    return out


def _raw_run(f: Any, h5py: Any) -> str | None:
    """What says the file holds raw spallation data, or ``None``.

    Either NeXus's own class for neutron events, ``NXevent_data``, or an
    NXdetector or NXdata group whose counts have three or more dimensions
    beside a flight-time axis: counts by detector pixel and flight time.
    """
    found: list[str] = []

    def visit(name: str, obj: Any) -> bool | None:
        if not isinstance(obj, h5py.Group):
            return None
        said = _attr(obj, "NX_class")
        if said == "NXevent_data":
            found.append(f"{obj.name} is an NXevent_data group, a list of single "
                         "neutrons")
        elif said in ("NXdetector", "NXdata"):
            held = _arrays(obj, h5py)
            if any(d.ndim == 1 and _key(d.name, None)[0] in _TOF_NAMES for d in held):
                found.extend(f"{d.name} holds counts by detector pixel and flight "
                             f"time, of shape {d.shape}" for d in held if d.ndim >= 3)
        return True if found else None

    f.visititems(visit)
    return found[0] if found else None


def _states_abscissa(f: Any, h5py: Any) -> bool:
    """Does an NXdata group with a 1-/2-D signal hold an axis the reader knows?"""
    return any(
        d.ndim == 1 and _classify(d.name, _attr(d, "units")) != (None, None)
        for g in _nxdata_groups(f, h5py) if _holds_signal(f[g], h5py)
        for d in _arrays(f[g], h5py))


def _reel(f: Any, *, path: Path, h5py: Any) -> _Reel:
    """The declared tier if the file has one, else the search tier.

    Where neither finds a pattern and the file holds a raw spallation run
    (:func:`_raw_run`), the refusal says that.  A pattern beside raw data still
    reads, and a declared one with a known axis is refused for its own fault.
    """
    try:
        return (_declared_tier(f, path=path, h5py=h5py)
                or _found_reel(f, path=path, h5py=h5py))
    except ValueError:
        raw = _raw_run(f, h5py)
        if raw is None or _states_abscissa(f, h5py):
            raise
        raise ValueError(
            f"{path.name} holds raw detector data and no powder pattern: {raw}. "
            f"{DIST_NAME} reads a pattern after reduction. For a time-of-flight "
            "run, focus it with Mantid, save each bank with SaveGSS, and read "
            "that file") from None


def _declared_tier(f: Any, *, path: Path, h5py: Any) -> _Reel | None:
    """The one reel an NXdata group declares, ``None`` where none does."""
    # one NXentry per measurement is a common layout, and @default names the
    # entry to show, not that the others are not data: reading one would be a
    # silent selection, and no option selects an entry yet
    measured = [e for e in _entries(f, h5py)
                if any(_holds_signal(f[g], h5py) for g in _nxdata_groups(f[e], h5py))]
    if len(measured) > 1:
        raise ValueError(
            f"{path.name} holds {len(measured)} NXentry groups each declaring a "
            f"pattern ({', '.join(measured[:5])}), and which entry is the "
            "measurement is not the reader's to choose (@default names the one "
            "to show, not that the others are not data). Save the entry you "
            "mean to a file of its own")
    chosen = _default_group(f, h5py)
    if chosen is not None:
        reel = _declared_reel(f, chosen, path=path, h5py=h5py)
        if reel is not None:
            return reel
    reels = [r for g in _nxdata_groups(f, h5py)
             if (r := _declared_reel(f, g, path=path, h5py=h5py)) is not None]
    if len(reels) > 1:
        named = ("names none of them with @default" if chosen is None else
                 f"its @default names {chosen}, which declares no 1-D or 2-D "
                 "signal")
        raise ValueError(
            f"{path.name} holds {len(reels)} NXdata groups with a 1-D or 2-D "
            f"signal ({', '.join(r.group or '' for r in reels[:5])}) and "
            f"{named}, so which one is the pattern is not the reader's to "
            "choose")
    return reels[0] if reels else None


def _renaming(f: Any, reel: _Reel, axis: str, *names: str) -> str:
    """The whole edit that renames ``axis`` to the first of ``names`` its group
    does not hold: the dataset and each attribute that names it, since one
    left behind loses the axis or its dimension."""
    group = f[reel.group]
    old = axis.rsplit("/", 1)[-1]
    new = next((n for n in names if n not in group), None)
    if new is None:
        return (f"rename the dataset {old!r} to {names[0]!r}, after removing "
                "or renaming the dataset that has that name")
    also = []
    if any(old in (_names(obj.attrs.get("axes")) or [])
           for obj in (group, f[reel.block])):
        also.append("its entry in @axes")
    if f"{old}_indices" in group.attrs:
        also.append(f"@{old}_indices (to @{new}_indices)")
    return (f"rename the dataset {old!r} to {new!r}"
            + (f", with {' and '.join(also)}" if also else ""))


def _refuse_unnamed_time(f: Any, reel: _Reel, *, path: Path) -> None:
    """Refuse a declared axis in µs that nothing calls a flight time.

    The unit says how long and not what was timed, and the file is the one
    place that can say, so the refusal gives the axis's path, name and unit
    and the edit that settles it (DESIGN-RULES Rule 1: never settled by which
    reading most files mean).  The signal's other axis is named with what the
    reader makes of it, since the abscissa may be that one."""
    # a temperature is the reel's series coordinate and in no doubt here
    axes = [a for a in (reel.axis, reel.series)
            if a is not None and not _is_temperature(f, a)]
    said = {a: _classify(a, _attr(f[a], "units"))[1] for a in axes}
    unnamed = [a for a in axes if said[a] is _UNNAMED_TIME]
    shown = " and ".join(f"{a.rsplit('/', 1)[-1]!r} ({a}) in "
                         f"{_attr(f[a], 'units')!r}" for a in unnamed)
    beside, fixes = "", []
    # an axis already called a flight time is one in another unit or in none,
    # and the edit is to that unit, not a second flight time beside it
    called = [a for a in axes
              if _key(a, _attr(f[a], "units"))[0] in _TOF_NAMES]
    for a in called:
        fixes.append(f"If {a.rsplit('/', 1)[-1]!r} is the neutron flight time, "
                     "store its values in µs and set its @units to 'us'.")
    if not called:
        fixes += [f"If {a.rsplit('/', 1)[-1]!r} is the neutron flight time, "
                  f"{_renaming(f, reel, a, 'tof', 'time_of_flight')}."
                  for a in unnamed]
    for a in axes:
        if said[a] is None:
            fixes.append(f"If {_stated(f, a)!r} is 2θ in degrees, "
                         f"{_renaming(f, reel, a, 'two_theta', 'tth')}; the file then "
                         "reads one pattern per step of the µs axis.")
        elif a not in unnamed:
            beside = f" The signal's other axis, {_stated(f, a)!r}, is {said[a]}."
    if len(unnamed) == 2:
        fixes.append("The other then numbers the patterns under its own name.")
    raise ValueError(
        f"{path.name}: {reel.group} declares the "
        f"{'axis' if len(unnamed) == 1 else 'axes'} {shown}, and a µs unit does "
        "not say what was timed: a neutron flight time, a pump-probe delay and "
        "an elapsed time are all stated in µs. The reader does not choose, so "
        f"the file is refused.{beside} {' '.join(fixes)} Otherwise export the "
        "pattern against 2θ in degrees.")


def _distribution(axis: Any) -> bool | None:
    """An axis's ``@distribution`` flag: ``True`` where it says the signal was
    divided by the channel width, ``False`` where it says it was not, ``None``
    where there is none or it is neither 0 nor 1.

    Mantid's processed files write it on ``axis1``.  Its meaning is Mantid's
    own word, from the ``ConvertToDistribution`` page of its documentation:
    a distribution is a histogram divided by the bin width."""
    flag = axis.attrs.get("distribution")
    text = _text(flag)
    if text is None:
        value = np.asarray(flag).reshape(-1)
        text = str(value[0]) if value.size == 1 else ""
    return {"1": True, "1.0": True, "true": True,
            "0": False, "0.0": False, "false": False}.get(text.strip().lower())


def _check_axis(f: Any, reel: _Reel, *, path: Path,
                diagnostics: list[Diagnostic] | None) -> tuple[AxisKind, str]:
    """``(the axis the pattern is read on, the axis as stated)``, or a refusal."""
    stated = _stated(f, reel.axis)
    kind, other = _classify(reel.axis, _attr(f[reel.axis], "units"),
                            declared=reel.declared)
    if reel.declared:
        if kind == "tof":
            return "tof", stated
        if other is _UNNAMED_TIME:
            _refuse_unnamed_time(f, reel, path=path)
        check_axis(stated, path=path, field=f"the axis {reel.group}/@axes names",
                   two_theta=kind == "two_theta", other=other,
                   remedy=("Export the pattern against 2θ, or against a flight "
                           "time named tof whose @units is microsecond, "
                           "instead."),
                   diagnostics=diagnostics)
        return "two_theta", stated
    if kind == "tof":
        other = ("a neutron flight time, which is read only where an NXdata "
                 "group declares it as the axis")
    two_theta = kind == "two_theta"
    both = ""
    if other is None and not two_theta:
        x = np.asarray(f[reel.axis][()], dtype=np.float64)
        could_be_2theta, could_be_q = _span(x)
        if could_be_q and could_be_2theta:
            # one reading kept and the other named (DESIGN-RULES Rule 1): read
            # as 2θ, which a Q axis would put at the wrong angles
            both = (f" Its span ({x.min():.4g}–{x.max():.4g}) fits a momentum "
                    "transfer Q in Å⁻¹ as well as a 2θ scan, and the values "
                    "cannot say which: it is read as 2θ, and if the axis is Q "
                    "every line sits at the wrong angle.")
        if could_be_q and not could_be_2theta:
            other = (f"by its span ({x.min():.4g}–{x.max():.4g}) either a "
                     "momentum transfer Q in Å⁻¹ or a 2θ window narrower than a "
                     "powder scan, and the values cannot say which")
    check_axis(reel.axis, path=path,
               field="the axis found by search (no NXdata group declares one)",
               two_theta=False, other=other,
               remedy=("If it is the flight time, name it tof and declare it "
                       "with an NXdata group's @axes." if other is _UNNAMED_TIME
                       else "Declare the axis with an NXdata group's @axes."),
               note=(" Nothing in the file says which dataset is the axis: it "
                     "was found as the one monotonic 1-D dataset matching a "
                     "dimension of the block with a span a 2θ scan can have, "
                     "which is inference." + both),
               diagnostics=diagnostics)
    return "two_theta", stated


def _entry_of(f: Any, block: str) -> Any | None:
    """The NXentry enclosing ``block``, else ``None``."""
    parts = block.strip("/").split("/")
    for depth in range(len(parts) - 1, 0, -1):
        node = f["/" + "/".join(parts[:depth])]
        if _attr(node, "NX_class") == "NXentry":
            return node
    return None


def _fields(entry: Any, classes: tuple[str, ...], field: str,
            h5py: Any) -> list[tuple[str, Any]]:
    """Every numeric ``field`` of a group of one of ``classes`` inside
    ``entry``, as ``(path, dataset)``."""
    found: list[tuple[str, Any]] = []

    def visit(name: str, obj: Any) -> None:
        if (isinstance(obj, h5py.Group)
                and _attr(obj, "NX_class") in classes
                and field in obj and _numeric(obj[field], h5py)):
            found.append((obj[field].name, obj[field]))

    entry.visititems(visit)
    return found


#: NXsource ``probe`` values, normalised, in the package's own spelling of
#: the ``probe`` metadata key.
_PROBES = {"neutron": "neutron", "xray": "xray"}


def _probe(f: Any, reel: _Reel, h5py: Any) -> str | None:
    """The radiation the block's NXentry states in an NXsource ``probe``,
    ``"xray"`` or ``"neutron"``, for the ``probe`` metadata key; ``None``
    where none is stated, another kind is, or two sources disagree.

    Recorded beside the wavelength because the import wizard pre-fills an
    X-ray instrument from a wavelength unless the file says neutron."""
    entry = _entry_of(f, reel.block)
    if entry is None:
        return None
    found: set[str | None] = set()

    def visit(_: str, obj: Any) -> None:
        if (isinstance(obj, h5py.Group) and _attr(obj, "NX_class") == "NXsource"
                and "probe" in obj and isinstance(obj["probe"], h5py.Dataset)):
            found.add(_PROBES.get(_norm(_text(obj["probe"][()]) or "")))

    entry.visititems(visit)
    return found.pop() if len(found) == 1 else None


def _wavelength(f: Any, reel: _Reel, index: int, *, n_scans: int,
                h5py: Any) -> float | None:
    """The wavelength in Å an NXmonochromator states for scan ``index``, for
    the ``wavelength`` metadata key: recorded, never used.

    Only a value in Å is surfaced, as the file states it, scalar or one per
    scan; one in another unit, or two monochromators disagreeing, is left
    out, since a converted or chosen number is not the file's."""
    entry = _entry_of(f, reel.block)
    if entry is None:
        return None
    values: set[float] = set()
    for _, ds in _fields(entry, ("NXmonochromator",), "wavelength", h5py):
        if _norm(_attr(ds, "units") or "") not in _ANGSTROM_UNITS:
            return None
        stated = np.asarray(ds[()], dtype=np.float64).reshape(-1)
        if stated.size == 1:
            values.add(float(stated[0]))
        elif stated.size == n_scans:
            values.add(float(stated[index]))
        else:
            return None
    if len(values) != 1:
        return None
    value = values.pop()
    return value if np.isfinite(value) and value > 0 else None


def _count_time(f: Any, reel: _Reel, index: int, *, n_scans: int,
                n_points: int, h5py: Any,
                ) -> tuple[float | np.ndarray | None, str]:
    """The counting time in seconds the file states for scan ``index``, or
    ``None`` with the reason in words.

    The time is a ``count_time`` field of an NXmonitor or NXdetector in the
    block's NXentry (NeXus base classes: "elapsed actual counting time"),
    read only where its ``@units`` names a time.  It is a scalar, one value
    per scan of the reel, or one per point (a step scan whose dwell varied),
    whose array is returned.  Several such fields must state the same time.
    The time is then *measured* against the block, never trusted: it is used
    only where every rate times it is a whole number
    (:func:`base.sigma_by_arithmetic`).
    """
    entry = _entry_of(f, reel.block)
    if entry is None:
        return None, "the file states no counting time (no NXentry holds one)"
    stated = _fields(entry, _COUNTING_CLASSES, "count_time", h5py)
    if not stated:
        return None, ("the file states no counting time (an NXmonitor or "
                      "NXdetector count_time)")
    times: dict[str, float] = {}
    per_point: dict[str, np.ndarray] = {}
    for name, ds in stated:
        unit = _TIME_UNITS.get(_norm(_attr(ds, "units") or ""))
        if unit is None:
            return None, (f"its counting time {name} states no unit of time, "
                          "so its length is not known")
        values = np.asarray(ds[()], dtype=np.float64).reshape(-1)
        if values.size == 1:
            value = values[0]
        elif values.size == n_scans and n_scans != n_points:
            value = values[index]
        elif values.size == n_points and n_scans != n_points:
            if not np.all(np.isfinite(values) & (values > 0)):
                return None, (f"its counting time {name} is not a positive "
                              "number at every point")
            if np.ptp(values):
                per_point[name] = values * unit
                continue
            value = values[0]
        else:
            return None, (f"its counting time {name} holds {values.size} "
                          f"values, neither one nor one per scan ({n_scans}) "
                          f"nor one per point ({n_points})")
        times[name] = float(value) * unit
    if per_point:
        first = next(iter(per_point.values()))
        if times or not all(np.allclose(v, first) for v in per_point.values()):
            return None, ("its counting times disagree ("
                          f"{', '.join([*per_point, *times])}), and which one "
                          "the block was divided by is not stated")
        return first, ""
    distinct = sorted(set(times.values()))
    if not all(np.isfinite(distinct)) or distinct[0] <= 0:
        return None, ("its counting time is not a positive number ("
                      f"{', '.join(f'{k} = {v:g} s' for k, v in times.items())})")
    if not math.isclose(distinct[0], distinct[-1]):
        return None, ("its counting times disagree ("
                      f"{', '.join(f'{k} = {v:g} s' for k, v in times.items())}"
                      "), and which one the block was divided by is not stated")
    return distinct[0], ""


def _entry_text(f: Any, block: str, h5py: Any) -> tuple[str | None, str | None]:
    """The enclosing NXentry's ``title`` and its NXsample's ``name``."""
    node = _entry_of(f, block)
    if node is not None:
        title = (_text(node["title"][()])
                 if "title" in node and isinstance(node["title"], h5py.Dataset)
                 else None)
        sample = None
        for child in node.values():
            if (isinstance(child, h5py.Group)
                    and _attr(child, "NX_class") == "NXsample"
                    and "name" in child
                    and isinstance(child["name"], h5py.Dataset)):
                sample = _text(child["name"][()])
                break
        return title, sample
    return None, None


def _series_value(f: Any, reel: _Reel, index: int) -> tuple[str | None, float | None]:
    """The scan's label from the declared series axis, and its temperature in K
    where that axis is one."""
    if reel.series is None:
        return None, None
    ds = f[reel.series]
    value = float(np.asarray(ds[index], dtype=np.float64))
    units = _attr(ds, "units")
    name = reel.series.rsplit("/", 1)[-1]
    label = f"{name} = {value:g}{' ' + units if units else ''}"
    kelvin = (_norm(name) in _TEMPERATURE_NAMES
              and _norm(units or "") in ("k", "kelvin") and np.isfinite(value))
    return label, value if kelvin else None


def _n_scans(f: Any, reel: _Reel) -> int:
    block = f[reel.block]
    return 1 if block.ndim == 1 else int(block.shape[1 - reel.x_dim])


def _row(ds: Any, reel: _Reel, index: int) -> np.ndarray:
    if ds.ndim == 1:
        return np.asarray(ds[()], dtype=np.float64)
    picked = ds[index, :] if reel.x_dim == 1 else ds[:, index]
    return np.asarray(picked, dtype=np.float64)


def _sub_poisson(y: np.ndarray, *, path: Path, index: int,
                 diagnostics: list[Diagnostic] | None) -> None:
    """Report ``PATTERN_SUB_POISSON`` where a scan read as counts carries less
    point-to-point noise than counting allows.

    The noise is estimated as DER_SNR estimates it (Stoehr, F. et al. 2008,
    *ASP Conference Series* 394, 505): the second difference
    2yᵢ − yᵢ₋₂ − yᵢ₊₂ across every other point, and the median of its absolute
    value.  The difference cancels any background or peak flank that is linear
    over four steps, and the median ignores the minority of points on a peak,
    so the estimate is of the noise alone.  Two steps rather than one leave out
    the correlation a rebinning puts between neighbours.  For Poisson counts the
    difference has variance 4yᵢ + yᵢ₋₂ + yᵢ₊₂, so each point is divided by that
    root, and the median of the quotient over the half-normal median (0.6745)
    is about 1 for a measured scan.  Peaks and structure only raise it.  A point
    whose variance would be zero or below is left out, so an empty stretch of
    a low-count scan reads as no evidence, never as no noise.

    The adjacent-channel standard deviation against √(2·mean), the prototype's
    form (issue #135), lets peak flanks dominate: on a noise-free test reel with
    peaks 1.6 steps wide it reads 2.2, where this estimate reads 0 (WP-1316).

    It misses as well as finds.  A noise-free pattern with no background, or one
    crowded with peaks, leaves the median on peak points and reads above the
    threshold, so silence does not show that a scan was measured.  Counts scaled
    by s before rounding read about √s.
    """
    if diagnostics is None:
        return
    y = np.asarray(y, dtype=np.float64)
    left, centre, right = y[:-4], y[2:-2], y[4:]
    variance = 4.0 * centre + left + right
    keep = variance > 0
    if int(keep.sum()) < SUB_POISSON_MIN_POINTS:
        return
    z = np.abs(2.0 * centre - left - right)[keep] / np.sqrt(variance[keep])
    ratio = float(np.median(z)) / _HALF_NORMAL_MEDIAN
    if ratio >= SUB_POISSON_RATIO:
        return
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_SUB_POISSON",
        message=(f"{path.name} scan {index} holds whole numbers, so it was read "
                 "as counts with Poisson σ. Its point-to-point noise is "
                 f"{ratio:.2f} of what counts of its size give, where raw counts "
                 "give about 1. A simulated pattern carries no counting noise, "
                 "and counts smoothed, interpolated or scaled down before "
                 "rounding carry less. The χ² and GoF of a fit to it then "
                 "measure no counting error. Its esds are scaled by χ², so a "
                 "uniform scale cancels from them, but a simulated or smoothed "
                 "scan leaves them measuring no counting error either."),
        where=["sigma"],
        suggestion=("Check where the file came from. Quote no χ², GoF or esd "
                    "from a fit to a simulated pattern. For counts scaled before "
                    "rounding, the esds stand and the χ² and GoF do not. For "
                    "counts that were smoothed or interpolated, write the esds "
                    "the processing computed to the NXdata group's errors "
                    "dataset, which the reader takes as σ, or set pattern.sigma "
                    "to them before the fit."),
        value=ratio))


def _guarded(path: Path, work: Any) -> Any:
    """Run ``work``, converting what h5py raises into a refusal naming the file."""
    try:
        return work()
    except ValueError as exc:
        if path.name in str(exc):
            raise
        raise ValueError(f"{path.name} could not be read as HDF5: {exc}") from None
    except (OSError, KeyError, TypeError, RuntimeError, IndexError,
            AttributeError, NotImplementedError, ArithmeticError) as exc:
        # ArithmeticError is OverflowError's parent: int() of an infinite
        # ``@<axis>_indices`` raises it, a file's content and not a bug
        raise ValueError(f"{path.name} could not be read as HDF5: {exc}") from None


def read_hdf5(path: str | Path, *, scan: int | None = None,
              diagnostics: list[Diagnostic] | None = None) -> PatternData:
    p = Path(path)
    h5py = _h5py(p)

    def work() -> PatternData:
        with h5py.File(p, "r") as f:
            reel = _reel(f, path=p, h5py=h5py)
            n_scans = _n_scans(f, reel)
            kind, axis = _check_axis(f, reel, path=p, diagnostics=diagnostics)
            require_scan(n_scans, scan, path=p,
                         scans=lambda: list_hdf5_scans(p))
            index = 0 if scan is None else scan
            if not 0 <= index < n_scans:
                raise ValueError(f"{p.name} holds {n_scans} scan(s), numbered 0 "
                                 f"to {n_scans - 1}; scan={index} is not one of "
                                 "them")
            x = np.asarray(f[reel.axis][()], dtype=np.float64)
            y = _row(f[reel.block], reel, index)
            units = _attr(f[reel.block], "units")
            # the signal's unit sets the basis on any axis, as ``xy``'s y unit
            # does, and only a flight-time pattern's σ and refusal read it
            basis = basis_from_unit(units or "")
            # the axis's flag states the same fact again, on a flight time
            # only: a contradiction leaves neither standing
            flag = _distribution(f[reel.axis]) if kind == "tof" else None
            contradicted = (basis if flag is not None and basis is not None
                            and flag != (basis == "density") else None)
            if contradicted is not None:
                basis = None
            # a stated density governs σ as it governs the basis, so it never
            # takes the whole-numbers-are-counts tier; a count over µs alone
            # has its σ derived below, from the channel widths, wherever the
            # file gives no positive esd, and any other density has it withheld
            density = kind == "tof" and basis == "density"
            if reel.errors is not None:
                sigma = _row(f[reel.errors], reel, index)
            elif density:
                sigma = None
            else:
                # whole numbers are counts and get the fallback; anything else
                # is withheld and says so — the block's scale is unverifiable
                # a rate whose counting time the file states is converted
                # back to counts, where the arithmetic confirms the time
                # nor is a rate where the file contradicts itself on what
                # the values were divided by
                count_time, why = (_count_time(f, reel, index, n_scans=n_scans,
                                               n_points=y.size, h5py=h5py)
                                   if contradicted is None else
                                   (None, "the file contradicts itself on "
                                    "whether they were divided by the channel "
                                    "width"))
                sigma = sigma_by_arithmetic(y, count_time, units or "", path=p,
                                            diagnostics=diagnostics,
                                            no_time=why)
                if sigma is None and varies(count_time) and integral(y):
                    report_varying_time(y, count_time, path=p, field="count_time",
                                        diagnostics=diagnostics)
            _, temperature = _series_value(f, reel, index)
            title, sample = _entry_text(f, reel.block, h5py)
            wavelength = _wavelength(f, reel, index, n_scans=n_scans,
                                     h5py=h5py)
            probe = _probe(f, reel, h5py)
            counts = (reel.errors is None and not density and sigma is None
                      and contradicted is None and integral(y))
        if kind == "tof" and basis is None:
            _no_basis_diagnostic(p, reel, units, diagnostics, flag=flag,
                                 contradicted=contradicted)
        xs, y, sig = ascending(x, y, sigma, path=p, fmt=HDF5, axis=kind,
                               diagnostics=diagnostics)
        # an errors dataset with no positive entry states no weight: it is "no
        # errors", as it is for the counts check below
        no_esd = sig is None or not np.any(sig > 0)
        if density and no_esd:
            # y·W is the count only where the unit is a count over µs and
            # nothing else and no value is negative; the widths are the file's
            # finite flight times, before rows with no intensity were dropped
            negative = int(np.count_nonzero(y < 0))
            if is_count_per_us(units or "") and not negative:
                sig = sigma_from_density(xs, y, units or "", path=p,
                                         diagnostics=diagnostics, every=x,
                                         errors=sig)
            else:
                # an errors dataset with no positive entry still meets
                # read_pattern's σ ≤ 0 rule, which says it was not read
                _withhold_density_sigma(p, units or "", negative, y.size,
                                        diagnostics)
        # read_pattern's σ ≤ 0 rule then applies the Poisson σ, so a block
        # with such a dataset is checked as a block with no errors dataset is
        elif sig is not None and no_esd:
            counts = contradicted is None and integral(y)
        if counts:
            _sub_poisson(y, path=p, index=index, diagnostics=diagnostics)
        return pattern_data(p, xs, y, sig, axis=kind, intensity_basis=basis,
                            source_file=p.name, format="hdf5",
                            scan=index, scan_count=n_scans, scan_axis=axis,
                            title=title, sample=sample, intensity_unit=units,
                            temperature_k=temperature, wavelength=wavelength,
                            probe=probe)

    return _guarded(p, work)


def _withhold_density_sigma(p: Path, units: str, negative: int, n: int,
                            diagnostics: list[Diagnostic] | None) -> None:
    """Say that a flight-time signal stated as a density gets no σ: its y·W
    is not a count, because the unit divides by more than µs (a charge, a
    monitor) or names no count, or because a value is negative."""
    if diagnostics is None:
        return
    why = (f"but {negative} of its {n} values are negative, which no count over "
           "a width can be (a subtracted background leaves such values)"
           if negative else
           "and not a count over µs alone (a charge or a monitor may have "
           "divided it too)")
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_INTENSITY_SCALED",
        message=(f"{p.name} states its intensity unit as {units!r}, a density "
                 f"per µs of flight time, {why}. So y·W, with W the channel "
                 "width, is not the count, and no σ was derived. A fit then "
                 "takes σ = √max(y, 1), which is not the error of these "
                 "values."),
        where=["sigma"],
        suggestion=("Export the signal in counts, with nothing subtracted, or "
                    "supply the esds: write them to the NXdata group's errors "
                    "dataset, or set pattern.sigma.")))


def _no_basis_diagnostic(p: Path, reel: _Reel, units: str | None,
                         diagnostics: list[Diagnostic] | None, *,
                         flag: bool | None = None,
                         contradicted: IntensityBasis | None = None) -> None:
    """Say that a flight-time pattern's ordinate basis is undetermined, and
    name both answers (``gsas``'s code, in this format's terms): the signal's
    unit settles nothing, or it says ``contradicted`` and the axis's
    ``@distribution`` ``flag`` says the other."""
    if diagnostics is None:
        return
    flagged = "" if flag is None else (
        f"the axis {reel.axis} has @distribution = {int(flag)}, which says "
        + ("'density', the counts already divided by the channel width"
           if flag else "'counts', not divided by the channel width"))
    if contradicted is not None:
        said = (f"the file contradicts itself on what a channel holds. The "
                f"signal {reel.block} has the unit {units!r}, which says "
                f"{contradicted!r}, "
                + ("the counts it recorded" if contradicted == "counts" else
                   "the counts already divided by the channel width")
                + f"; {flagged}. Neither is taken, and no σ is derived from "
                "the unit. 'counts' and 'density'")
    else:
        said = (f"whether a channel holds the counts it recorded ('counts') or "
                f"those counts already divided by the channel width "
                f"('density') is read from the unit of the signal {reel.block} "
                f"alone: "
                + (f"its unit is {units!r}, which this reader takes for neither "
                   "a count nor a count per µs" if units else
                   "the signal states no unit") + ". "
                + (f"{flagged[0].upper()}{flagged[1:]}, but the reader uses "
                   "that flag only to check a unit. " if flagged else "")
                + ("'counts' and 'density'" if flagged else "The two"))
    diagnostics.append(Diagnostic(
        level="warning", code="PATTERN_INTENSITY_BASIS_UNKNOWN",
        where=["intensity_basis"],
        message=(f"{p.name}: this is a flight-time pattern, and {said} "
                 f"differ by the channel width W(T), a slope in flight time "
                 f"that a displacement parameter pays for, not a scale a "
                 f"refinement absorbs. The pattern is read with "
                 f"intensity_basis None, and a fit of it is refused until one "
                 f"is declared."),
        suggestion=("set pattern.intensity_basis to 'counts' or to 'density' "
                    "from how the data were reduced — 'counts' if a channel "
                    "holds what it recorded, 'density' if that was divided by "
                    "the channel width; until then Refinement.fit, run_stage, predict and "
                    "suggest raise a ValueError naming the argument rather "
                    "than guess" + ("" if flag is None else
                    ". Or "
                    + ("correct the statement that is wrong in the file"
                       if contradicted is not None else
                       "state the signal's @units in the file ('counts' alone "
                       "with a flag of 0, 'counts/us' with 1)")
                    + " and read it again. If you set 'density' and pattern.sigma is "
                    "None, set pattern.sigma too, or a fit takes √max(y, 1), "
                    "the error of a count: with W = numpy.gradient(pattern.tof) "
                    "and nothing else divided out, it is √max(y·W, 1)/W"))))


def list_hdf5_scans(path: str | Path) -> list[ScanInfo]:
    p = Path(path)
    h5py = _h5py(p)

    def work() -> list[ScanInfo]:
        with h5py.File(p, "r") as f:
            reel = _reel(f, path=p, h5py=h5py)
            x = np.asarray(f[reel.axis][()], dtype=np.float64)
            finite = x[np.isfinite(x)]
            if not finite.size:
                raise ValueError(f"{p.name}: its axis {reel.axis} holds no finite "
                                 "value")
            lo, hi = float(finite.min()), float(finite.max())
            name = reel.axis.rsplit("/", 1)[-1]
            # a time is listed only where read_hdf5 reads it, and its range is
            # then in µs, which the listing and a picker say
            key, units = _key(reel.axis, _attr(f[reel.axis], "units"))
            axis: AxisKind | None = None
            if (key in _TOF_NAMES or _norm(units or "") in _MICROSECOND_UNITS | _TOF_NAMES):
                kind, _ = _check_axis(f, reel, path=p, diagnostics=None)
                axis = "tof" if kind == "tof" else None
            span = (f"{lo:g}–{hi:g} µs" if axis == "tof" else
                    f"{lo:.4g}–{hi:.4g}")
            out = []
            for i in range(_n_scans(f, reel)):
                label, temperature = _series_value(f, reel, i)
                where = (reel.block if f[reel.block].ndim == 1 else
                         f"{reel.block}[{i}]" if reel.x_dim == 1 else
                         f"{reel.block}[:, {i}]")
                out.append(ScanInfo(index=i,
                                    label=f"{label or where}, {name} {span}",
                                    n_points=int(x.size),
                                    two_theta_range=(lo, hi),
                                    temperature_k=temperature, axis=axis))
            return out

    return _guarded(p, work)


def looks_hdf5(p: Path) -> bool:
    """The HDF5 signature at offset 0 — recognised whether or not h5py is here,
    so a file it cannot read is refused by name rather than as binary."""
    return head(p, n=len(HDF5_MAGIC)).raw == HDF5_MAGIC


HDF5 = PatternFormat(
    name="hdf5",
    title="NeXus / HDF5 reel (.nxs, .h5)",
    extensions=(".nxs", ".h5", ".hdf5", ".hdf"),
    sniff=("the HDF5 signature at offset 0; the patterns are the NXdata group's "
           "declared @signal against its @axes (2θ, or a flight time: named so in µs, or in the unit TOF), or, "
           "with none declared, the one 2-D block a monotonic 2θ-like axis "
           "matches. Reading needs the "
           f"'{HDF5_EXTRA}' extra (h5py)"),
    sigma=("the NXdata group's errors dataset where it has a positive entry; on a "
           "flight-time scan whose signal states a count over µs alone and holds "
           "no negative value, √max(y·W, 1)/W, the Poisson σ of the count y·W "
           "(PATTERN_SIGMA_FROM_DENSITY), and withheld for any other density "
           "(PATTERN_INTENSITY_SCALED); the Poisson "
           "fallback for a scan of whole numbers, which are counts; for a rate, "
           "√(y·t)/t where an NXmonitor or NXdetector count_time states t and "
           "makes every y·t whole; otherwise "
           "withheld (PATTERN_INTENSITY_SCALED), since a normalised block's scale "
           "cannot be verified from the file"),
    matches=looks_hdf5,
    read=read_hdf5,
    options=("scan", "nonpositive_sigma"),
    scans=list_hdf5_scans,
    requires="h5py",
)
