"""The PowderLine recipe: an interchange format this package did not invent.

`PowderLine <https://github.com/NSLS2/PowderLine>`_ (BSD-3-Clause, D. Olds,
NSLS-II beamline 28-ID-1) is a **file-less JSON recipe** — one document carrying
the pattern, the instrument, the phases, the background and a refine flag per
parameter — dispatched to one of several engines behind a single result shape.
:func:`read_recipe` turns such a document into the four objects this package
refines with, and :func:`write_recipe_tables` writes a
:class:`~rietx.RefinementResult` back out as their four tables.  Together they
are what an upstream ``src/powderline/rietx/`` engine branch would call.

**Why adopt someone else's JSON contract rather than define one.**  The rule
this package carries from WP-1303 is that a dedicated tool surface earns its
place only where it gates, renders, audits or parallelises.  A recipe does the
last of those: PowderLine's whole point is running one specimen through several
engines and comparing, which is a job no python API can do for a code it cannot
import.  So the format is worth speaking, and speaking *theirs* — their rule 3
(an engine translates the existing recipe, it does not define its own) is what
makes the comparison mean anything.

**What the fixtures are worth, and it is more than the format.**  Two committed
examples carry the same pattern refined by **two** independent engines, GSAS-II
and TOPAS, with both outputs in the repository.  That is the ``FAP.EXP``
cross-code check with a second opinion attached, and the second opinion
disagrees: on the DRX_33 cathode the two engines' cubic ``a`` differ by
**2 665 ppm**, because the recipe co-refines size and strain on a pattern where
GSAS-II itself reports two SVD singularities and a 100 % correlation.
``tests/data/README.md`` § v1.3 has the table.  Read that as the calibration for
any cross-code claim made through this format: **the cells are the comparable
quantity and the broadening coefficients are not.**

Conventions
-----------

Every unit conversion below was **measured against the committed LaB6 GSAS-II
output before this module was written**, never adopted from a docstring:
their peak list's ``sigma_squared`` column reproduces ``U tan²θ + V tanθ + W``
to six decimals on all 49 reflections, its ``gamma`` exceeds the instrument-only
``X/cosθ + Y tanθ + Z`` by exactly the GSAS-II default size and strain terms, and
the drawn FWHM of their own ``y_calc − y_bkg`` matches √(8ln2)·√sig/100 to
0.1-0.9 % (the residue is the SH/L asymmetry, absent from the check).  The
constants agree with upstream's own second engine
(``powderline/topas/conversions.py``), which is corroboration rather than the
source.  The full table, row by row and with how each was established, is
``tests/data/README.md`` § The convention table.

Two rows are not measurable from any committed recipe and are handled
differently *because* of it:

``Zero``
    **Refused when non-zero.**  Upstream states its unit twice and disagrees
    with itself — ``easydiff/conversions.py`` converts it as centidegrees,
    ``config_loader.py`` annotates it "degrees 2theta" — and the two readings
    differ by 100×, which is a wrong cell rather than a slightly wrong one.
    Every committed recipe has ``Zero = 0``, where the readings coincide, so
    nothing real is refused today.  This is the ``CIF_CELL_ANGLE_CORRECTED``
    rule of the root ``CLAUDE.md``: where two statements contradict each other,
    choosing is the caller's.

``SH/L``
    **Adopted, not measured**: ``axial_sl = axial_hl = SH/L / 2``, the symmetric
    Finger-Cox-Jephcoat reading of GSAS-II's combined ``(S+H)/L``.  At the
    fixtures' ``SH/L = 5e-4`` on 0.027° peaks the two candidate splits are
    indistinguishable in the drawn profile, which ``test_recipe.py`` asserts
    rather than assumes — so the row is honest about being a convention.
    The recipe's one refine flag frees ``axial_sl`` alone and holds
    ``axial_hl`` at its half (WP-2012): the profile is symmetric under the
    swap, so freeing both would let a fit report either assignment.

What is refused, and why each
-----------------------------

Upstream's rule 4 is that an engine rejects loudly what it cannot represent,
and never silently ignores a refine flag.  This reader refuses by name:

* ``schema_name`` other than ``GSASII_Rietveld`` — ``GSASII_SPF`` is single-peak
  fitting, which this package does as :func:`~rietx.indexing.fit_peaks` and not
  as a recipe: a recipe describes a refinement, and ``fit_peaks`` refines
  nothing;
* ``Type`` other than ``PXC`` (constant-wavelength X-ray) or ``PNC``
  (constant-wavelength neutron, built as :class:`~rietx.schemas.instrument.NeutronSource`
  with its polarization pinned at 1 and ``Lam`` its wavelength) — each refused
  type is named with a reason true of it alone: time-of-flight and
  energy-dispersive histograms put another quantity than 2θ on the axis, and
  the pink-beam types need another profile function;
* a ``size_broadening``/``strain_broadening`` ``model`` other than
  ``isotropic`` — upstream raises ``NotImplementedError`` on these itself;
* a non-zero ``Zero``, and a non-zero ``Z``;
* a background peak whose Lorentzian γ the Gaussian-only
  :class:`~rietx.schemas.instrument.HumpComponent` cannot express.

A **fixed** value the model reaches its identity at is *dropped* rather than
refused, with a ``RECIPE_FIELD_DROPPED`` diagnostic naming it: ``Z = 0`` is no
constant Lorentzian, and a background peak's γ below one 2θ step of the
recipe's own pattern is a width the data cannot hold.  That split — a fixed
identity is a report, a live value is a contradiction — is the reader-repair
rule of the root ``CLAUDE.md`` applied one format over.
"""

from __future__ import annotations

import csv
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .. import _atom_paths
from .._filename import why_not
from .._nearmiss import near_misses
from ..crystallography.dispersion import OUT_OF_BAND_ESCAPE, dispersion, normalize_element
from ..crystallography.lattice import cell_volume
from ..model.forward import seed_phase_scales
from ..model.profiles.caglioti import (
    GAUSSIAN_VARIANCE_TO_FWHM_SQUARED,
    gaussian_fwhm,
    lorentzian_fwhm,
    lorentzian_negative_above,
)
from ..params.vector import background_parameters, extra_component_parameters
from ..schemas.common import Diagnostic, Parameter, leave_to_plan
from ..schemas.instrument import (
    DEBYE_SCHERRER_POLARIZATION,
    TCHZ_BOUNDS,
    BackgroundChebyshev,
    EmissionLine,
    Geometry,
    HumpComponent,
    Instrument,
    NeutronSource,
    ProfileTCHZ,
    Source,
)
from ..schemas.pattern import PatternData
from ..schemas.structure import (
    BISO_SEED,
    Atom,
    Cell,
    Phase,
    Structure,
    label_segment_fault,
)
from ..strategy.staged import RefinementPlan, Stage

__all__ = ["Recipe", "RecipeError", "read_recipe", "write_recipe_tables"]


# --- measured conversion constants ------------------------------------------
#
# Each is one number and it is written once.  The measurement that fixed it is
# in this module's docstring and in ``tests/data/README.md``; the test that
# keeps it true is ``test_recipe.py::test_conventions_reproduce_the_reference_peak_list``,
# which recomputes the reference peak list's own columns from the recipe.

#: GSAS-II Gaussian variance (centideg²) → a Caglioti FWHM² term (deg²).
#: 8·ln2 turns a variance into a FWHM², 1e-4 turns centideg² into deg².
GAUSS_CENTIDEG2_TO_DEG2 = GAUSSIAN_VARIANCE_TO_FWHM_SQUARED * 1e-4

#: GSAS-II Lorentzian FWHM (centideg) → deg.
CENTIDEG_TO_DEG = 1e-2

#: Coefficient of λ[Å]/(D[µm]·cosθ) in the GSAS-II isotropic size FWHM, in
#: degrees.  Equivalently a Scherrer constant of exactly 1: 0.018/180·π⁻¹·… —
#: see the module docstring's measurement.
SIZE_COEF_DEG = 1.8 / 100.0

#: Coefficient of µ[1e-6 Δd/d]·tanθ in the GSAS-II isotropic strain FWHM, deg.
STRAIN_COEF_DEG = SIZE_COEF_DEG / 100.0

#: Uiso (Å²) → Biso (Å²).
EIGHT_PI_SQ = 8.0 * math.pi**2

#: The schema versions this reader has been checked against.  A recipe
#: declaring anything else is *read anyway* with ``RECIPE_SCHEMA_UNTESTED``
#: rather than refused: upstream's models are ``extra="allow"`` for schema
#: evolution, and refusing a minor bump would make this reader the strictest
#: consumer of a format designed to be lenient.  A version whose *shape* has
#: actually moved fails at the field it moved, naming it.
KNOWN_SCHEMA_VERSIONS = ("0.26.0",)

#: The one ``schema_name`` this reader speaks.
RIETVELD_SCHEMA = "GSASII_Rietveld"


class RecipeError(ValueError):
    """A recipe this reader refuses, naming the field that caused it."""


@dataclass(frozen=True)
class Recipe:
    """One PowderLine recipe, resolved into what this package refines with.

    ``structure``/``instrument``/``pattern`` go straight to
    :class:`~rietx.Refinement` and :meth:`~rietx.Refinement.fit`; ``plan`` and
    ``limits`` are the recipe's own refinement intent, so a caller reproducing
    the recipe passes both rather than picking a preset::

        recipe = read_recipe("input.json")
        ref = rx.Refinement(recipe.structure, recipe.instrument)
        result = ref.fit(recipe.pattern, plan=recipe.plan,
                         two_theta_limits=recipe.limits)

    ``diagnostics`` carries every field dropped, every convention assumed and
    every held value re-seeded — it is the channel the refusals' quieter half goes
    down, and a caller that ignores it is not being told what was changed.

    Attributes
    ----------
    structure
        The phases, ready to refine.
    instrument
        The instrument, ready to refine.
    pattern
        The pattern to fit.
    plan
        The refinement the recipe asks for, as a plan. Pass it to ``fit``.
    limits
        The 2θ range the recipe fits, in degrees, both ends included. ``None`` where
        it gives none.
    diagnostics
        What the reader dropped, assumed or changed. Read it before you trust the
        fit. Empty means nothing.
    schema_name, schema_version
        The recipe format and its version, as the file gives them.
    phase_names
        The names of the phases, in the recipe's order.
    """

    structure: Structure
    instrument: Instrument
    pattern: PatternData
    plan: RefinementPlan
    #: ``payload.fit_range``, inclusive at both ends (upstream's own mask), or
    #: ``None`` where the recipe states none.
    limits: tuple[float, float] | None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    #: ``schema_name`` and ``schema_version`` as the document declared them.
    schema_name: str = RIETVELD_SCHEMA
    schema_version: str = KNOWN_SCHEMA_VERSIONS[0]
    #: the recipe's own phase-name order, which the four tables are written in.
    phase_names: tuple[str, ...] = ()


# --- the [value, refine_flag, min, max] 4-tuple ------------------------------


def _spec(entry: Any, path: str) -> tuple[float | None, bool, float | None,
                                          float | None]:
    """One ``[value, refine_flag, min, max]`` entry, or the all-absent state.

    ``None`` for the whole entry, and ``[null, false, null, null]``, both mean
    "this parameter is not spoken about" — the recipes use them
    interchangeably.  A ``value`` of ``None`` beside ``refine_flag=true`` means
    "refine, from whatever the structure or the instrument block already says",
    which is how every committed recipe spells a freed cell parameter.
    """
    if entry is None:
        return (None, False, None, None)
    if not isinstance(entry, (list, tuple)) or len(entry) != 4:
        raise RecipeError(
            f"{path}: a refinement parameter is [value, refine_flag, min, max], "
            f"four elements; got {entry!r}")
    value, flag, lo, hi = entry
    if flag is not None and not isinstance(flag, bool):
        raise RecipeError(
            f"{path}: refine_flag must be true, false or null; got {flag!r}")
    return (None if value is None else float(value), bool(flag),
            None if lo is None else float(lo),
            None if hi is None else float(hi))


def _apply(param: Parameter, entry: Any, path: str, *,
           diagnostics: list[Diagnostic], scale: float = 1.0,
           allow_bounds: bool = True) -> Parameter:
    """Write one 4-tuple onto an existing :class:`Parameter`, in rietx units.

    ``scale`` converts the recipe's unit to this package's.  The recipe's
    ``min``/``max`` are carried even though upstream documents them as "not
    implemented in GSAS-II": honouring a stated bound is the conservative
    reading, and it is recorded as a difference rather than silently dropped.
    """
    value, flag, lo, hi = _spec(entry, path)
    if value is not None:
        param.value = value * scale
    param.vary = flag
    if allow_bounds and (lo is not None or hi is not None):
        if lo is not None:
            param.min = lo * scale
        if hi is not None:
            param.max = hi * scale
        diagnostics.append(Diagnostic(
            level="info", code="RECIPE_BOUND_HONOURED",
            message=(
                f"{path} declares min/max, and this refinement applies "
                f"them."),
            where=[path]))
    return param


def _is_off(entry: Any) -> bool:
    """True when a 4-tuple says nothing at all — absent, or null and unfree."""
    value, flag, lo, hi = _spec(entry, "<probe>")
    return value is None and not flag and lo is None and hi is None


# --- the reader --------------------------------------------------------------


def read_recipe(source: str | Path | dict,
                *, diagnostics: list[Diagnostic] | None = None) -> Recipe:
    """Read a PowderLine ``GSASII_Rietveld`` recipe.

    Parameters
    ----------
    source
        The recipe file's path, or the recipe already parsed to a dict. An error names
        the file only when you give the path.
    diagnostics
        A list that gains a :class:`Diagnostic` for each field dropped and each
        convention assumed. The recipe that is returned carries them too. ``None``
        collects none here.

    Notes
    -----
    ``source`` is a path to the recipe file or an already-parsed dict.  **Pass
    the path** wherever one exists: the format is file-less by design, so a
    recipe carries its whole pattern inline and a 4 096-channel one is 0.4 MB
    of JSON.  That is upstream's contract and not this package's to change, but
    it is a payload that should cross a filesystem rather than anything else.

    ``diagnostics`` is the same opt-in channel
    :func:`~rietx.io.read_pattern` and
    :func:`~rietx.crystallography.cif.structure_from_cif` take: pass a list to receive every
    dropped field, honoured bound and assumed convention.  The returned
    :class:`Recipe` carries them too, so the argument is for a caller
    accumulating across several reads.

    A phase scale is never the recipe's: each program normalises its own, so
    every scale starts matched to the data's total intensity, split evenly
    between the phases.  One the recipe holds fixed stays at that start, and
    ``RECIPE_SCALE_RESEEDED`` warns.

    Raises :class:`RecipeError` — a ``ValueError`` — naming the file and the
    field, for anything this package cannot represent.  See the module
    docstring for the list and the reason behind each.
    """
    diags: list[Diagnostic] = [] if diagnostics is None else diagnostics
    doc = _load(source)
    if isinstance(source, dict):
        return _read_document(doc, diags)
    try:
        return _read_document(doc, diags)
    except RecipeError as exc:
        # the readers below see the document alone, so its name is added here
        raise RecipeError(f"{source}: {exc}") from exc


def _read_document(doc: dict, diags: list[Diagnostic]) -> Recipe:
    """:func:`read_recipe`, for a document already parsed."""
    blocks: list[_Block] = []
    doc = _Block(doc, "", blocks)
    name = doc.get("schema_name")
    if name != RIETVELD_SCHEMA:
        raise RecipeError(
            f"schema_name: this reader speaks {RIETVELD_SCHEMA!r}; got {name!r}. "
            + ("GSASII_SPF is single-peak fitting. Call rietx.fit_peaks(data, "
               "instrument, positions) for that — it fits the peaks you name "
               "and refines nothing, so there is no recipe to run."
               if name == "GSASII_SPF" else
               "The recipe must declare a schema_name; PowderLine accepts "
               "'GSASII_Rietveld' and 'GSASII_SPF'."))
    version = str(doc.get("schema_version", ""))
    if version not in KNOWN_SCHEMA_VERSIONS:
        diags.append(Diagnostic(
            level="info", code="RECIPE_SCHEMA_UNTESTED",
            message=(
                f"The recipe declares schema_version {version!r}, and this "
                f"reader was checked against "
                f"{', '.join(KNOWN_SCHEMA_VERSIONS)}."),
            where=["schema_version"]))

    payload = doc.get("payload")
    if not isinstance(payload, dict):
        raise RecipeError("payload: missing, or not an object")

    pattern, limits = _read_pattern(payload, diags)
    instrument = _read_instrument(payload, pattern, limits, diags)
    structure, phase_names = _read_phases(payload, instrument, diags)
    _decline_dispersion_off_table(instrument, structure, diags)
    _seed_scales(structure, instrument, pattern, limits, diags)
    plan = _read_plan(payload, structure, instrument, diags)
    # the recipe's flags are its plan now, which names each flagged path; on the
    # model they would read as the caller's own settings (WP-2341)
    leave_to_plan(structure)
    leave_to_plan(instrument)

    _refuse_single_peak_fitting(payload, diags)
    for block in blocks:
        block.report(diags)

    return Recipe(structure=structure, instrument=instrument, pattern=pattern,
                  plan=plan, limits=limits, diagnostics=diags,
                  schema_name=name, schema_version=version,
                  phase_names=tuple(phase_names))


class _Block(dict):
    """One object of a recipe, noting which of its fields the reader asked for.

    Upstream's format admits any extra field, so one the reader never asks for
    is no error: every committed recipe has several.  A field close to one the
    reader asked for and did not find is that field misspelt, and without a
    word its value or its refine flag would be missing from the fit (WP-2421).
    The vocabulary is what the reader asks for, so no list of it is kept.
    """

    def __init__(self, block: dict, path: str, blocks: list["_Block"]):
        super().__init__({key: self._wrap(value, f"{path}.{key}" if path else str(key),
                                          blocks) for key, value in block.items()})
        self.path = path
        self.asked: set = set()
        blocks.append(self)

    @staticmethod
    def _wrap(value: Any, path: str, blocks: list["_Block"]) -> Any:
        if isinstance(value, dict):
            return _Block(value, path, blocks)
        if isinstance(value, list) and any(isinstance(v, dict) for v in value):
            return [_Block._wrap(v, f"{path}[{i}]", blocks) for i, v in enumerate(value)]
        return value

    def get(self, key, default=None):
        self.asked.add(key)
        return super().get(key, default)

    def __getitem__(self, key):
        self.asked.add(key)
        return super().__getitem__(key)

    def report(self, diags: list[Diagnostic]) -> None:
        """One line per field that was not read and looks like one that is absent."""
        absent = sorted(key for key in self.asked if key not in self)
        for key in self:
            unread = isinstance(key, str) and key not in self.asked
            if unread and (near := near_misses(key, absent, n=1)):
                at = f"{self.path}." if self.path else ""
                diags.append(Diagnostic(
                    level="info", code="RECIPE_FIELD_DROPPED",
                    message=(f"{at}{key} was not read. The reader knows no field of "
                             f"that name here, and {near[0]!r} is absent."),
                    where=[f"{at}{key}"],
                    suggestion=f"Rename it to {near[0]!r}, if that is the field meant."))


class _RepeatedKey(ValueError):
    pass


def _refuse_repeated_keys(pairs: list[tuple[str, object]]) -> dict:
    """``json.loads``' object hook: a key stated twice in one object raises (WP-2140)."""
    out: dict = {}
    for key, value in pairs:
        if key in out:
            raise _RepeatedKey(key)
        out[key] = value
    return out


def _load(source: str | Path | dict) -> dict:
    if isinstance(source, dict):
        return source
    path = Path(source)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise RecipeError(f"{path}: cannot be read ({exc.strerror})") from exc
    try:
        doc = json.loads(text, object_pairs_hook=_refuse_repeated_keys)
    except _RepeatedKey as exc:
        raise RecipeError(
            f"{path}: the key {exc.args[0]!r} is stated twice in one object. "
            f"A JSON reader keeps only the last of two equal keys, so one of "
            f"the two would be dropped without a word; a recipe keys each "
            f"site by its label, so two sites with one label are this case. "
            f"Give each its own key") from None
    except json.JSONDecodeError as exc:
        raise RecipeError(
            f"{path}: not valid JSON — {exc.msg} at line {exc.lineno} "
            f"column {exc.colno}") from exc
    if not isinstance(doc, dict):
        raise RecipeError(f"{path}: the top level of a recipe is an object, "
                          f"got {type(doc).__name__}")
    return doc


def _read_pattern(payload: dict,
                  diags: list[Diagnostic]) -> tuple[PatternData,
                                                    tuple[float, float] | None]:
    """``xrd_data`` → :class:`PatternData`, and ``fit_range`` → the limits.

    σ = 1/√w, which is the weights' own definition (w = 1/σ²) and what
    upstream's second engine does.  A **zero** weight is upstream's way of
    excluding a channel, and it has no finite σ, so those channels become an
    ``excluded_regions`` entry rather than an infinity — the two codes exclude
    the same points by different mechanisms and the mechanism is this package's
    to choose.
    """
    xrd = payload.get("xrd_data")
    if not isinstance(xrd, dict):
        raise RecipeError("payload.xrd_data: missing, or not an object")
    try:
        tth = np.asarray(xrd["tth"], dtype=float)
        obs = np.asarray(xrd["Itth"], dtype=float)
        w = np.asarray(xrd["Itth_weights"], dtype=float)
    except KeyError as exc:
        raise RecipeError(
            f"payload.xrd_data.{exc.args[0]}: missing; a recipe's pattern is "
            f"tth, Itth and Itth_weights") from exc
    if not (len(tth) == len(obs) == len(w)):
        raise RecipeError(
            f"payload.xrd_data: tth, Itth and Itth_weights must be the same "
            f"length; got {len(tth)}, {len(obs)}, {len(w)}")
    if len(tth) == 0:
        raise RecipeError("payload.xrd_data: the pattern is empty")

    excluded: list[tuple[float, float]] = []
    zero = w <= 0.0
    if zero.any():
        sigma = np.where(zero, 1.0, 1.0 / np.sqrt(np.where(zero, 1.0, w)))
        for lo, hi in _runs(tth, zero):
            excluded.append((lo, hi))
        diags.append(Diagnostic(
            level="info", code="RECIPE_ZERO_WEIGHT_EXCLUDED",
            message=(
                f"{int(zero.sum())} channel(s) carry weight 0 and became "
                f"{len(excluded)} excluded region(s)."),
            value=float(zero.sum())))
    else:
        sigma = 1.0 / np.sqrt(w)

    metadata: dict[str, str] = {}
    for key in ("filename", "UID"):
        if xrd.get(key):
            metadata[key] = str(xrd[key])

    pattern = PatternData(two_theta=tth.tolist(), intensity=obs.tolist(),
                          sigma=sigma.tolist(), excluded_regions=excluded,
                          metadata=metadata)

    limits = None
    rng = payload.get("fit_range")
    if rng is not None:
        if not isinstance(rng, (list, tuple)) or len(rng) != 2:
            raise RecipeError(
                f"payload.fit_range: two elements [min, max]; got {rng!r}")
        lo = float(tth[0]) if rng[0] is None else float(rng[0])
        hi = float(tth[-1]) if rng[1] is None else float(rng[1])
        if not lo < hi:
            raise RecipeError(
                f"payload.fit_range: [{lo}, {hi}] is empty or inverted")
        limits = (lo, hi)
        _report_fitted_channels(tth, w, limits, diags)
    return pattern, limits


def _report_fitted_channels(tth: np.ndarray, w: np.ndarray,
                            limits: tuple[float, float],
                            diags: list[Diagnostic]) -> None:
    """Say how many channels ``fit_range`` actually selects, and which.

    A Rwp is a number over a denominator, and this package's rule for comparing
    against another code is to check the channel count matches *before*
    believing the comparison (root ``CLAUDE.md`` § Conventions).  A recipe's
    ``fit_range`` is a pair of angles, not a channel set, and the two are not
    the same statement: on the committed fixtures the inclusive mask this
    package applies selects **3 767** channels where GSAS-II's own
    ``fit_profile.txt`` shows it fitted **3 768** — it keeps the first channel
    *past* the upper limit (15.001 32° for a limit of 15°).

    One channel in 3 768 moves no Rwp anybody would read, but the fact belongs
    in the open rather than in a footnote, and **the rule that produced their
    extra channel is not inferable from two files on one grid** — so nothing is
    snapped here.  A caller reproducing another engine's residual exactly
    passes that engine's own channel set as ``two_theta_limits``.
    """
    mask = (tth >= limits[0]) & (tth <= limits[1]) & (w > 0.0)
    n = int(mask.sum())
    if n < 10:
        raise RecipeError(
            f"payload.fit_range {list(limits)} leaves {n} channel(s) of "
            f"{tth.size}; there is nothing to fit in that range")
    inside = tth[mask]
    diags.append(Diagnostic(
        level="info", code="RECIPE_FIT_RANGE_CHANNELS",
        message=(
            f"fit_range {list(limits)} selects {n} of {tth.size} channels, "
            f"{inside[0]:.6f} to {inside[-1]:.6f} deg, on an inclusive mask at "
            f"both ends."),
        where=["payload.fit_range"],
        suggestion=("Check this count against the reference engine's before "
                    "you compare any Rwp."),
        value=float(n)))


def _runs(x: np.ndarray, mask: np.ndarray) -> list[tuple[float, float]]:
    """Contiguous runs of ``mask`` as closed 2θ intervals of ``x``."""
    out: list[tuple[float, float]] = []
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return out
    breaks = np.flatnonzero(np.diff(idx) > 1)
    starts = np.concatenate(([idx[0]], idx[breaks + 1]))
    ends = np.concatenate((idx[breaks], [idx[-1]]))
    step = float(np.median(np.diff(x))) if x.size > 1 else 0.0
    for s, e in zip(starts, ends):
        out.append((float(x[s]) - 0.5 * step, float(x[e]) + 0.5 * step))
    return out


#: The GSAS-II instrument ``Type`` codes this reader builds, and the source arm
#: each one takes.  Both put 2θ in degrees on the histogram axis, which is what
#: :attr:`PatternData.two_theta` holds; they differ only in the source.
RECIPE_TYPES: dict[str, str] = {
    "PXC": "constant-wavelength X-ray",
    "PNC": "constant-wavelength neutron",
}

#: Why each other ``Type`` GSAS-II defines is refused, true of that type alone.
#: A code absent from here is refused as unknown rather than described.
_REFUSED_TYPES: dict[str, str] = {
    "PNT": ("time-of-flight neutron: its histogram axis is flight time in "
            "microseconds and its peak shape a different profile function, "
            "and this reader builds a 2θ pattern only"),
    "PNB": ("pink-beam neutron: its peak shape is a different profile "
            "function from the constant-wavelength one ProfileTCHZ fits"),
    "PXB": ("pink-beam X-ray: its peak shape is a different profile function "
            "from the constant-wavelength one ProfileTCHZ fits"),
    "PXE": ("energy-dispersive X-ray: its histogram axis is photon energy, "
            "and PatternData holds 2θ in degrees or a flight time, never an "
            "energy"),
}


def _refused_type_reason(kind) -> str:
    handled = " and ".join(f"'{k}' ({v})" for k, v in RECIPE_TYPES.items())
    why = _REFUSED_TYPES.get(kind)
    if why is None:
        return (f"This reader handles {handled} only, and does not know this "
                f"type")
    return f"This reader handles {handled} only; {kind!r} is {why}"


def _drop_neutron_polarization(iparm: dict, par: dict,
                               diags: list[Diagnostic]) -> None:
    """``Polariz.`` on a ``PNC`` instrument: inert in both packages.

    GSAS-II applies the polarization factor only to an ``XC`` or ``XB`` type
    (``GSASIIstrMath.GetIntensityCorr``, the precedent
    ``io.instrument_profile`` reads a ``PNC`` ``.instprm`` bank by), and
    :class:`NeutronSource` pins K = 1.  A stated value is therefore reported
    as dropped; a *refine flag* on it is refused, because a flag this reader
    cannot honour is never silently ignored.
    """
    entry = par.get("polarization")
    if not _is_off(entry):
        _, flag, _, _ = _spec(
            entry, "payload.instrument.parameterization.polarization")
        if flag:
            raise RecipeError(
                "payload.instrument.parameterization.polarization: flagged for "
                "refinement on a 'PNC' instrument. Neutrons carry no "
                "polarization factor (NeutronSource pins K = 1, and GSAS-II "
                "applies the factor only to an X-ray type), so there is "
                "nothing for the flag to refine")
    if _iparm(iparm, "Polariz.") is not None or not _is_off(entry):
        diags.append(Diagnostic(
            level="info", code="RECIPE_FIELD_DROPPED",
            message=(
                "Polariz. on a 'PNC' (constant-wavelength neutron) instrument "
                "was dropped. GSAS-II applies the polarization factor to an "
                "X-ray type only, and NeutronSource pins K = 1."),
            where=["payload.instrument.initialization[0].Polariz."]))


def _read_instrument(payload: dict, pattern: PatternData,
                     limits: tuple[float, float] | None,
                     diags: list[Diagnostic]) -> Instrument:
    inst = payload.get("instrument")
    if not isinstance(inst, dict):
        raise RecipeError(
            "payload.instrument: missing; a GSASII_Rietveld recipe requires it")
    init = inst.get("initialization")
    if not isinstance(init, list) or not init or not isinstance(init[0], dict):
        raise RecipeError(
            "payload.instrument.initialization: a list of two dicts "
            "[Iparm1, Iparm2]")
    iparm = init[0]

    kind = _iparm(iparm, "Type")
    if kind not in RECIPE_TYPES:
        raise RecipeError(
            f"payload.instrument.initialization[0].Type: {kind!r}. "
            f"{_refused_type_reason(kind)}")
    neutron = kind == "PNC"

    par = inst.get("parameterization") or {}
    lam_entry = (par.get("wavelength")
                 if not _is_off(par.get("wavelength")) else None)
    lam = _iparm(iparm, "Lam")
    if lam is None:
        raise RecipeError(
            f"payload.instrument.initialization[0].Lam: missing; a {kind} "
            f"recipe must state its wavelength")
    line = EmissionLine(wavelength=Parameter(value=float(lam), unit="A"))
    if lam_entry is not None:
        _apply(line.wavelength, lam_entry,
               "payload.instrument.parameterization.wavelength", diagnostics=diags)
        if line.wavelength.vary:
            raise RecipeError(
                "payload.instrument.parameterization.wavelength: flagged for "
                "refinement. For one histogram λ and the cell enter only as the "
                "product d = λ/(2 sin θ), so a free λ beside a free cell is a "
                "flat direction and this package refuses it — calibrate λ "
                "against a standard with its cell held instead")

    if neutron:
        source = NeutronSource(wavelength=line.wavelength)
        _drop_neutron_polarization(iparm, par, diags)
    else:
        pol = _iparm(iparm, "Polariz.")
        source = Source(lines=[line],
                        polarization=Parameter(
                            value=(DEBYE_SCHERRER_POLARIZATION if pol is None
                                   else float(pol)),
                            min=0.0, max=1.0))
        entry = par.get("polarization")
        if not _is_off(entry):
            _apply(source.polarization, entry,
                   "payload.instrument.parameterization.polarization",
                   diagnostics=diags)
        if (pol is None and not source.polarization.vary
                and _spec(entry, "<probe>")[0] is None):
            diags.append(Diagnostic(
                level="warning", code="RECIPE_VALUE_DEFAULTED",
                message=(
                    "The recipe states no Polariz., so the polarisation "
                    f"fraction K came back at {source.polarization.value:g}, "
                    "the APS 11-BM synchrotron's. Every Biso and weight "
                    "fraction rests on it. A laboratory tube with no "
                    "monochromator has K = 0.5."),
                where=["instrument.polarization"],
                value=source.polarization.value))

    profile = ProfileTCHZ()
    broadening = (par.get("broadening") or {})
    for letter, attr, scale in (("U", "u", GAUSS_CENTIDEG2_TO_DEG2),
                                ("V", "v", GAUSS_CENTIDEG2_TO_DEG2),
                                ("W", "w", GAUSS_CENTIDEG2_TO_DEG2),
                                ("X", "x", CENTIDEG_TO_DEG),
                                ("Y", "y", CENTIDEG_TO_DEG)):
        raw = _iparm(iparm, letter)
        path = f"payload.instrument.parameterization.broadening.{letter}"
        param = getattr(profile, attr)
        # Checked *before* assignment: ``Base`` validates on assignment, so a
        # negative value would come back as pydantic's bounds error naming a
        # field rather than as the refusal that names the recipe's own letter.
        declared, _, _, _ = _spec(broadening.get(letter), path)
        if declared is None and raw is not None:
            declared = float(raw)
        if declared is not None:
            _refuse_negative_width(letter, attr, declared, scale)
            param.min = min(param.min, declared * scale)
            param.value = declared * scale
        _apply(param, broadening.get(letter), path, diagnostics=diags,
               scale=scale)
        _widen(param, f"instrument.profile.{attr}",
               width=TCHZ_BOUNDS[attr][0] >= 0.0)

    _refuse_constant_lorentzian(iparm, broadening, diags)
    top = limits[1] if limits is not None else float(np.max(pattern.two_theta))
    _refuse_negative_lorentzian(profile.x.value, profile.y.value, top)
    # validated again for W's floor (ProfileTCHZ._w_floor_is_reachable): a W
    # or a declared min under the Γ_G² clamp is raised to it, as the schema
    # raises a stored one, and the writes above do not re-run that validator
    profile = ProfileTCHZ.model_validate(profile.model_dump())

    geometry = Geometry(kind="debye_scherrer")
    shl = _iparm(iparm, "SH/L")
    if shl:
        half = 0.5 * float(shl)
        geometry.axial_sl = Parameter(value=half, min=0.0)
        geometry.axial_hl = Parameter(value=half, min=0.0)
    axial = (par.get("corrections") or {}).get("axial_divergence")
    if not _is_off(axial):
        _apply(geometry.axial_sl, axial,
               "payload.instrument.parameterization.corrections."
               "axial_divergence", diagnostics=diags, scale=0.5)
        # H/L takes S/L's half and bounds but never its flag (WP-2012).  The
        # FCJ profile is symmetric under S/L <-> H/L, so freeing both from
        # GSAS-II's single SH/L lets a fit land on either assignment; the lab
        # presets hold H/L the same way.
        geometry.axial_hl = geometry.axial_sl.model_copy(
            update={"vary": False})
    half = geometry.axial_sl.value
    if half or geometry.axial_sl.vary:
        # reported wherever a split was made, whether the number came from
        # Iparm's SH/L or from the axial_divergence entry's own value
        held = (
            f" The recipe flags it for refinement, and only axial_sl is "
            f"freed: axial_hl is held at {geometry.axial_hl.value:g}, because "
            f"swapping the two gives the same pattern, so a fit freeing both "
            f"could return either assignment."
            if geometry.axial_sl.vary else "")
        split = (
            f"SH/L = {2.0 * half:g} is GSAS-II's combined (S+H)/L. It was "
            f"split evenly into axial_sl = axial_hl = {half:g}."
            if half else
            "The recipe states SH/L, GSAS-II's combined (S+H)/L, as zero or "
            "not at all, so axial_sl and axial_hl both start at 0.")
        diags.append(Diagnostic(
            level="info", code="RECIPE_CONVENTION_ASSUMED",
            message=f"{split}{held}",
            where=["instrument.geometry.axial_sl",
                   "instrument.geometry.axial_hl"],
            value=half))

    instrument = Instrument(source=source, geometry=geometry, profile=profile)
    _read_zero_shift(iparm, par, instrument, diags)
    _read_background(payload, pattern, limits, instrument, diags)
    return instrument


def _decline_dispersion_off_table(instrument: Instrument, structure: Structure,
                                  diags: list[Diagnostic]) -> None:
    """Anomalous scattering, where the bundled table does not reach.

    ``Source.dispersion`` is on by default since v1.0 because species and λ are
    all it needs.  The bundled table covers 3-200 keV and holds no value inside
    the narrow interval around an absorption edge, so a recipe outside the one
    or inside the other declines, and the message quotes which.  f = f0 biases
    every scale, weight fraction and Biso read from the fit, and by most on an
    edge, where f′ is largest, while the fit can still look good.  So the code
    warns, and its message gives the ``Dispersion.overrides`` assignment that
    restores the correction, naming every element the table has no value for.

    Declined **only** on the exception the table itself raises, and only for the
    species this structure actually has — a recipe inside the band keeps
    dispersion on and stays bit-identical to a hand-built model.
    """
    if instrument.source.dispersion is None:
        return
    lam = instrument.source.lines[0].wavelength.value
    off: dict[str, str] = {}
    for sym in sorted({normalize_element(a.species)
                       for ph in structure.phases for a in ph.atoms}):
        try:
            dispersion(sym, lam)
        except ValueError as exc:
            # the table's sentence, less its advice: the message gives its own
            off[sym] = str(exc).removesuffix(OUT_OF_BAND_ESCAPE).split("; ")[0]
    if not off:
        return
    instrument.source.dispersion = None
    pairs = ", ".join(f"\"{sym}\": (f', f'')" for sym in off)
    diags.append(Diagnostic(
        level="warning", code="RECIPE_DISPERSION_DECLINED",
        message=(
            f"Anomalous scattering is off and f = f0 is used for every "
            f"element: {'; '.join(off.values())}. That biases each phase scale, "
            f"weight fraction and Biso. To restore it, set "
            f"recipe.instrument.source.dispersion = "
            f"Dispersion(overrides={{{pairs}}}) with values measured or computed "
            f"at this wavelength. The table serves every element not named."),
        where=["instrument.source.dispersion"]))


def _iparm(iparm: dict, key: str):
    """One ``initialization[0]`` entry: GSAS-II's ``[current, value, flag]``.

    The **second** element is the value, which is what GSAS-II calls the
    "reference" and what every committed recipe fills; the first is a working
    copy that a round trip may have moved.  Reading element 1 rather than 0 is
    what makes a recipe written back out by an engine read the same as the one
    the author typed.
    """
    entry = iparm.get(key)
    if entry is None:
        return None
    if isinstance(entry, (list, tuple)):
        if len(entry) < 2:
            raise RecipeError(
                f"payload.instrument.initialization[0].{key}: GSAS-II writes "
                f"[current, value, refine_flag]; got {entry!r}")
        return entry[1]
    return entry


def _refuse_negative_width(letter: str, attr: str, declared: float,
                           scale: float) -> None:
    """A width this package bounds at zero cannot start negative.

    ``ProfileTCHZ``'s W and X are bounded below at zero (W at the Γ_G²
    clamp), because at θ → 0 each is the whole of its width.  Which terms
    those are is read off :data:`TCHZ_BOUNDS`.  GSAS-II bounds none of them.
    U, V and Y have no floor of their own since 2026-10-23, so a negative one
    is read: **both** committed LaB6 reference outputs converge to a negative
    Y (GSAS-II −15.81 centideg, TOPAS −8.97).  A negative W or X is refused
    by name, so the fit never answers from a model the recipe did not
    describe.
    """
    if TCHZ_BOUNDS[attr][0] < 0.0 or declared >= 0.0:
        return
    raise RecipeError(
        f"instrument {letter} = {declared:g} converts to "
        f"instrument.profile.{attr} = {declared * scale:g}, and this package's "
        f"{'Gaussian variance' if attr == 'w' else 'Lorentzian FWHM'} term is "
        f"bounded below at zero — a width is not a shape when it is "
        f"negative. GSAS-II bounds none of U V W X Y Z, so a recipe seeded "
        f"from a converged GSAS-II or TOPAS fit can carry a negative one, so "
        f"it is refused: start from a non-negative width, or refine {letter} "
        f"from this package's own zero")


def _refuse_negative_lorentzian(x: float, y: float, top: float) -> None:
    """A stated X and Y whose Lorentzian width goes negative in the fitted range.

    Y has no floor of its own since 2026-10-23 (WP-2002), so a recipe seeded
    from a GSAS-II or TOPAS fit with a negative Y is read.  What cannot be
    read is the width X/cosθ + Y·tanθ going below zero under the fitted range:
    GSAS-II clamps it at a floor there, this package has no such clamp, and a
    negative Lorentzian width is not a peak shape.  So the width is checked,
    not the sign of Y.
    """
    edge = lorentzian_negative_above(x, y)
    if edge >= top:
        return
    raise RecipeError(
        f"instrument X and Y convert to instrument.profile.x = {x:g} and "
        f"instrument.profile.y = {y:g}, whose Lorentzian FWHM X/cosθ + Y·tanθ "
        f"is negative above 2θ = {edge:.3f}°, inside the fitted range up to "
        f"{top:g}°. GSAS-II clamps that width at a floor and this package has "
        f"no such clamp, so the recipe is refused: start from an X and Y whose "
        f"width stays at or above zero over the range")


def _widen(param: Parameter, path: str, *, width: bool) -> None:
    """Let a recipe's starting value sit outside this package's default bounds.

    ``ProfileTCHZ`` seeds its bounds for a *lab* pattern; a 28-ID-1 recipe
    arrives with U = 18.7 centideg² (0.0104 deg²) and V = 0.60, both legal and
    both outside the seeded box.  A stored bound is the caller's claim
    everywhere else in this package, and here the caller is the recipe: so the
    default box is widened to admit the declared value rather than the value
    being clipped to the box.

    A ``width``'s **lower** bound is never lowered past zero — that bound is
    the width's own domain, not a seeded guess, and
    :func:`_refuse_negative_width` has already refused anything that would want
    it moved.
    """
    if param.value < param.min:
        floor = param.value - abs(param.value) - 1.0
        param.min = max(floor, 0.0) if width else floor
    if param.value > param.max:
        param.max = param.value + abs(param.value) + 1.0


def _refuse_constant_lorentzian(iparm: dict, broadening: dict,
                                diags: list[Diagnostic]) -> None:
    """``Z`` — a constant Lorentzian term this package's profile has not got.

    **Magnitude decides, and the flag does not.**  Z = 0 is the identity: the
    recipe's width and this package's coincide exactly where the recipe starts,
    and all that is lost is a direction the fit cannot travel in — a report, so
    it is dropped and said.  A **non-zero** Z is a contradiction: the declared
    profile is already a width this one cannot express, and running it would
    answer a question nobody asked, so it is refused.

    A flagged Z at zero is dropped at ``warning`` rather than ``info``, because
    the fit then has one free parameter fewer than the reference engine and the
    difference lands in X and Y.  Upstream's rule 4 forbids ignoring a refine
    flag *silently*; this is the loud half of it.  (Their own engines differ
    here too: the TOPAS branch carries Z, the easydiffraction one converts only
    X and Y.)
    """
    raw = _iparm(iparm, "Z")
    value = 0.0 if raw is None else float(raw)
    spec_value, flag, _, _ = _spec(
        broadening.get("Z"),
        "payload.instrument.parameterization.broadening.Z")
    if spec_value is not None:
        value = spec_value
    if value != 0.0:
        raise RecipeError(
            f"payload.instrument.initialization[0].Z = {value:g}: GSAS-II's Z "
            f"is a constant term in the Lorentzian FWHM and this package's "
            f"profile has none — its width is X/cosθ + Y·tanθ, so a non-zero Z "
            f"is a peak width there is nowhere to put. Set Z to 0 (its "
            f"identity, which is dropped with a warning) and let X and Y carry "
            f"the Lorentzian")
    if raw is None and not flag:
        return
    if flag:
        diags.append(Diagnostic(
            level="warning", code="RECIPE_FLAG_DROPPED",
            message=(
                "Instrument Z is flagged for refinement, and this package's "
                "Lorentzian width (X/cosθ + Y·tanθ) has no constant term, so "
                "the flag was not honoured."),
            where=["instrument.profile.x", "instrument.profile.y"]))
    else:
        diags.append(Diagnostic(
            level="info", code="RECIPE_FIELD_DROPPED",
            message=(
                "Instrument Z = 0 fixed states no constant Lorentzian term, "
                "so it was dropped."),
            where=["payload.instrument.initialization[0].Z"]))


def _read_zero_shift(iparm: dict, par: dict, instrument: Instrument,
                     diags: list[Diagnostic]) -> None:
    """``Zero``: the one row whose unit the format states two ways."""
    raw = _iparm(iparm, "Zero")
    value = 0.0 if raw is None else float(raw)
    entry = (par.get("corrections") or {}).get("zero_shift")
    spec_value, flag, _, _ = _spec(
        entry, "payload.instrument.parameterization.corrections.zero_shift")
    if spec_value is not None:
        value = spec_value
    if value != 0.0:
        raise RecipeError(
            f"instrument Zero = {value:g}: PowderLine states this field's unit "
            f"twice and the two statements disagree — its easydiffraction "
            f"engine converts Zero as centidegrees "
            f"(src/powderline/easydiff/conversions.py) while its config loader "
            f"annotates it 'degrees 2theta' (src/powderline/config_loader.py). "
            f"The two readings differ by 100x, which is a wrong cell rather "
            f"than a slightly wrong one, and no committed recipe carries a "
            f"non-zero Zero to settle it. Refuse rather than guess: set Zero "
            f"to 0 and refine instrument.zero_shift from this package, or ask "
            f"upstream which reading is theirs")
    instrument.zero_shift.vary = flag


def _carry_chebyshev(values, n: int, pattern: PatternData,
                     limits: tuple[float, float] | None) -> list[float]:
    """GSAS-II's ``chebyschev-1`` coefficients, restated on this package's domain.

    Both codes sum c_n T_n(x) with x mapped linearly from the first to the
    last fitted channel onto [-1, 1] (GSAS-II 5.8.4, ``GSASIIpwd.getBackground``;
    :func:`~rietx.background.models.chebyshev_design_matrix`), so the basis is
    one basis.  The fitted channels differ at the ends: GSAS-II keeps
    ``x[searchsorted(x, lo) : searchsorted(x, hi) + 1]``
    (``GSASIIstrMath.getPowderProfile``), one channel past an upper limit that
    falls between channels, and keeps a zero-weight channel in the domain,
    where this package's inclusive mask and its excluded regions drop both.
    A Chebyshev series under an affine change of domain is the same polynomial
    with new coefficients, so the curve is carried exactly
    (``numpy.polynomial.Chebyshev.convert``).  On the two committed recipes
    the domains differ by one channel at 15° and the restated curve matches
    GSAS-II's ``y_bkg`` column to its printed digits (WP-2006 Ruling 21).
    """
    try:
        coef = [float(v) for v in values]
    except (TypeError, ValueError) as exc:
        raise RecipeError(
            f"payload.background.chebyshev.coefficients: {values!r} is not a "
            f"list of numbers") from exc
    if not all(math.isfinite(c) for c in coef):
        raise RecipeError(
            f"payload.background.chebyshev.coefficients: {coef} holds a "
            f"non-finite value")
    x = np.asarray(pattern.two_theta, dtype=float)
    lo, hi = limits if limits is not None else (x[0], x[-1])
    last = len(x) - 1
    g_lo = x[min(int(np.searchsorted(x, lo)), last)]
    g_hi = x[min(int(np.searchsorted(x, hi)), last)]
    kept = x[pattern.in_range_mask() & (x >= lo) & (x <= hi)]
    if kept.size < 2 or g_hi <= g_lo:
        return coef
    series = np.polynomial.Chebyshev(coef, domain=[g_lo, g_hi])
    restated = series.convert(domain=[float(kept[0]), float(kept[-1])]).coef
    out = [float(c) for c in restated[:n]]
    return out + [0.0] * (n - len(out))


def _read_background(payload: dict, pattern: PatternData,
                     limits: tuple[float, float] | None,
                     instrument: Instrument,
                     diags: list[Diagnostic]) -> None:
    bg = payload.get("background") or {}
    cheb = bg.get("chebyshev")
    if cheb is not None:
        # null, an empty list and a list of nulls all state no coefficient
        values = cheb.get("coefficients") or []
        n = int(cheb.get("num_coefficients", len(values)))
        if n <= 0:
            raise RecipeError(
                f"payload.background.chebyshev.num_coefficients: {n}; a "
                f"Chebyshev background needs at least one term")
        # refused, never cut or padded: the recipe states two backgrounds
        # (ruled 2026-12-22, WP-2006).  An empty list states none
        if values and len(values) != n:
            raise RecipeError(
                f"payload.background.chebyshev: num_coefficients is {n} and "
                f"coefficients holds {len(values)}. Set num_coefficients to "
                f"{len(values)}, or give {n} coefficients")
        if all(v is None for v in values):
            values = None
        vary = bool(cheb.get("refine_flag", False))
        instrument.background = BackgroundChebyshev.with_terms(n, vary=vary)
        if values is None and not vary:
            diags.append(Diagnostic(
                level="warning", code="RECIPE_BACKGROUND_HELD_AT_ZERO",
                message=(
                    f"The recipe states {n} Chebyshev background terms, no "
                    f"coefficients and no refinement, so this background is "
                    f"held at zero. The phase scale and Biso absorb any real "
                    f"background."),
                suggestion=(
                    "State the coefficients, or set the background's "
                    "refine_flag. Where the background was already subtracted, "
                    "zero is right."),
                where=["instrument.background.*"], value=float(n)))
        elif values is None:
            diags.append(Diagnostic(
                level="info", code="RECIPE_BACKGROUND_RESEEDED",
                message=(
                    f"The recipe states {n} Chebyshev terms and no "
                    f"coefficients. Their values start at zero and refine."),
                where=["instrument.background"], value=float(n)))
        else:
            carried = _carry_chebyshev(values, n, pattern, limits)
            for param, value in zip(instrument.background.coefficients, carried):
                param.value = value

    peaks = bg.get("single_peaks")
    if peaks:
        instrument.extra_components = _read_extra_components(
            peaks, pattern, limits, diags)


def _read_extra_components(peaks: dict, pattern: PatternData,
                           limits: tuple[float, float] | None,
                           diags: list[Diagnostic]) -> list[HumpComponent]:
    """``background.single_peaks`` → :class:`HumpComponent`, γ permitting.

    The recipe's background peak is a pseudo-Voigt (position, intensity, σ, γ);
    this package's is a Gaussian, deliberately and with the reason on the
    class.  So the Lorentzian half has to go somewhere, and the honest split is
    by magnitude: a γ whose Lorentzian FWHM is under **one 2θ step of the
    recipe's own pattern** is a width the model could not express against these
    data whatever it did with it, and is dropped; anything larger is a real
    share of the peak's shape and is refused by name.
    """
    positions = peaks.get("positions") or []
    intensities = peaks.get("intensities") or []
    sigmas = peaks.get("pv_gaussian_sigma") or []
    gammas = peaks.get("pv_lorentzian_gamma") or []
    n = max(len(positions), len(intensities), len(sigmas), len(gammas))
    tth = np.asarray(pattern.two_theta, dtype=float)
    step = float(np.median(np.diff(tth))) if tth.size > 1 else 0.0
    lo, hi = limits if limits is not None else (tth[0], tth[-1])
    span = float(min(hi, tth[-1]) - max(lo, tth[0]))

    out: list[HumpComponent] = []
    for i in range(n):
        base = "payload.background.single_peaks"
        pos, pos_vary, _, _ = _spec(_at(positions, i), f"{base}.positions[{i}]")
        height, h_vary, _, _ = _spec(_at(intensities, i),
                                     f"{base}.intensities[{i}]")
        sig, s_vary, _, _ = _spec(_at(sigmas, i),
                                  f"{base}.pv_gaussian_sigma[{i}]")
        gam, g_vary, _, _ = _spec(_at(gammas, i),
                                  f"{base}.pv_lorentzian_gamma[{i}]")
        if pos is None and height is None and sig is None and gam is None:
            # the all-null peak every recipe writes as a placeholder
            continue
        if pos is None:
            # a hump's position is the caller's to state (2026-11-02 ruling on
            # HumpComponent.position); any placeholder starts the peak at a
            # place the recipe never named (WP-2006 Ruling 11)
            raise RecipeError(
                f"{base}.positions[{i}] is null, while the same peak states "
                f"another field. A background peak needs its position in "
                f"degrees 2θ: write one, or null every field of the peak to "
                f"leave it out")

        gam_fwhm = 0.0 if gam is None else abs(gam) * CENTIDEG_TO_DEG
        if gam_fwhm > step:
            raise RecipeError(
                f"{base}.pv_lorentzian_gamma[{i}] = {gam:g} centideg is a "
                f"Lorentzian FWHM of {gam_fwhm:.4g} deg, wider than the "
                f"pattern's own {step:.4g} deg step. This package's background "
                f"peak is a Gaussian only — a broad feature sits on a "
                f"polynomial that can already absorb the difference between a "
                f"Gaussian and a pseudo-Voigt, so no mixing parameter exists "
                f"to put this in. Describe the feature with sigma alone, or "
                f"refine it as a phase")
        if gam_fwhm > 0.0:
            diags.append(Diagnostic(
                level="info", code="RECIPE_FIELD_DROPPED",
                message=(
                    f"Background peak {i}'s Lorentzian gamma is a FWHM of "
                    f"{gam_fwhm:.3g} deg, under the pattern's {step:.3g} deg "
                    f"step, so it was dropped."),
                where=[f"instrument.extra_components.{i}"], value=gam_fwhm))
        if g_vary:
            diags.append(Diagnostic(
                level="warning", code="RECIPE_FLAG_DROPPED",
                message=(
                    f"Background peak {i}'s Lorentzian gamma is flagged for "
                    f"refinement and has no counterpart here, so the flag was "
                    f"not honoured."),
                where=[f"instrument.extra_components.{i}.fwhm"]))

        fwhm = (5.0 if sig is None
                else max(abs(sig) * math.sqrt(GAUSSIAN_VARIANCE_TO_FWHM_SQUARED)
                         * CENTIDEG_TO_DEG, 1e-3))
        peak = HumpComponent(
            position=Parameter(value=float(pos),
                               vary=pos_vary, unit="deg"),
            height=Parameter(value=0.0 if height is None else abs(float(height)),
                             vary=h_vary, min=0.0, unit="counts"),
            label=f"recipe background peak {i}")
        peak.fwhm.value = max(fwhm, peak.fwhm.min)
        peak.fwhm.vary = s_vary
        _warn_peak_is_a_polynomial(i, peak, span, diags)
        out.append(peak)
    return out


def _warn_peak_is_a_polynomial(i: int, peak: HumpComponent, span: float,
                               diags: list[Diagnostic]) -> None:
    """A Gaussian wider than its window is a low-order polynomial in disguise.

    Not a tuned threshold and not this reader's opinion:
    :class:`~rietx.schemas.instrument.HumpComponent`'s own record measured it
    — on a 16-term polynomial the same peak walked to 24.8° wide, "becomes a
    low-order background term in all but name", and the fit returned 617
    ``HIGH_CORRELATION`` findings.  The rule it states is *declare a peak
    instead of extra polynomial terms, never on top of them*.

    A peak whose FWHM reaches the fitted span never falls to half height inside
    the window, so over that window it carries no more curvature than the
    polynomial already has.  The LaB6 recipe declares exactly this: σ = 1000
    centideg is a 23.5° FWHM on a 14° range, refined **alongside** six
    Chebyshev terms.  Both reference engines confirm it from opposite ends —
    GSAS-II's peak ran to 8.77e10 °2θ at esd 0, TOPAS's stayed at 1.63° with a
    12.3° width and an esd 51× its own value.

    Reported, not repaired.  The recipe asked for the peak, so it gets the
    peak; what this cannot do is let a caller read the answer without knowing.
    """
    if span <= 0.0 or peak.fwhm.value < span:
        return
    diags.append(Diagnostic(
        level="warning", code="RECIPE_BACKGROUND_PEAK_DEGENERATE",
        message=(
            f"Background peak {i} starts at a FWHM of {peak.fwhm.value:.3g} "
            f"deg over a fitted range of {span:.3g} deg."),
        where=[f"instrument.extra_components.{i}.fwhm"],
        suggestion=("Use a background peak or extra Chebyshev terms, not "
                    "both."),
        value=peak.fwhm.value))


def _at(seq, i):
    return seq[i] if i < len(seq) else None


def _read_phases(payload: dict, instrument: Instrument,
                 diags: list[Diagnostic]) -> tuple[Structure, list[str]]:
    phases = payload.get("phases")
    if not isinstance(phases, dict) or not phases:
        raise RecipeError(
            "payload.phases: a GSASII_Rietveld recipe needs at least one phase")
    lam = instrument.source.lines[0].wavelength.value
    built: list[Phase] = []
    names: list[str] = []
    for key, block in phases.items():
        phase, name = _read_phase(key, block, lam, diags)
        built.append(phase)
        names.append(name)
    structure = Structure(phases=built)
    return structure, names


def _read_phase(key: str, block: dict, lam: float,
                diags: list[Diagnostic]) -> tuple[Phase, str]:
    st = (block or {}).get("structure")
    if not isinstance(st, dict):
        raise RecipeError(f"payload.phases.{key}.structure: missing")
    name = str(st.get("phase_name") or key)
    sg = st.get("space_group")
    if not sg:
        raise RecipeError(f"payload.phases.{key}.structure.space_group: missing")
    cell_values = st.get("unit_cell")
    if not isinstance(cell_values, dict):
        raise RecipeError(f"payload.phases.{key}.structure.unit_cell: missing")
    par = block.get("parameterization") or {}
    for axis in ("a", "b", "c", "alpha", "beta", "gamma"):
        if cell_values.get(axis) is None:
            raise RecipeError(
                f"payload.phases.{key}.structure.unit_cell.{axis}: missing; a cell "
                f"is a, b, c, alpha, beta and gamma")

    cell = Cell(**{
        axis: Parameter(value=float(cell_values[axis]),
                        unit="A" if axis in "abc" else "deg")
        for axis in ("a", "b", "c", "alpha", "beta", "gamma")})
    cell_par = par.get("unit_cell") or {}
    for axis in ("a", "b", "c", "alpha", "beta", "gamma"):
        _apply(getattr(cell, axis), cell_par.get(axis),
               f"payload.phases.{key}.parameterization.unit_cell.{axis}",
               diagnostics=diags)

    atoms = _read_atoms(key, st, par, diags)
    phase = Phase(name=name, space_group=str(sg), cell=cell, atoms=atoms)
    from ..crystallography.symmetry import check_phase_cell_ties
    try:
        check_phase_cell_ties(phase, prefix=None)
    except ValueError as exc:
        raise RecipeError(f"payload.phases.{key}.structure.unit_cell: {exc}") from exc

    scale_entry = (par.get("scale"))
    _, scale_vary, _, _ = _spec(scale_entry,
                                f"payload.phases.{key}.parameterization.scale")
    phase.scale.vary = scale_vary

    _read_broadening(key, par.get("peak_broadening") or {}, phase, lam, diags)
    return phase, name


def _read_atoms(key: str, st: dict, par: dict,
                diags: list[Diagnostic]) -> list[Atom]:
    sites = st.get("atoms")
    if not isinstance(sites, dict) or not sites:
        raise RecipeError(f"payload.phases.{key}.structure.atoms: missing")
    atom_par = par.get("atoms") or {}
    out: list[Atom] = []
    for label, site in sites.items():
        base = f"payload.phases.{key}.structure.atoms.{label}"
        element = site.get("element")
        if not element:
            raise RecipeError(f"{base}.element: missing")
        adp = str(site.get("ADP") or "Uiso")
        if adp == "Uaniso":
            raise RecipeError(
                f"{base}.ADP = 'Uaniso': anisotropic displacement through a "
                f"recipe is not read yet. This package refines U^ij as "
                f"site-symmetry-allowed patterns (Atom.aniso), so a recipe's "
                f"six free components need the symmetry check that builds "
                f"them; set ADP to 'Uiso' or refine the structure through the "
                f"python API")
        if adp != "Uiso":
            raise RecipeError(
                f"{base}.ADP = {adp!r}: PowderLine's vocabulary is 'Uiso' or "
                f"'Uaniso'")
        uiso = site.get("Uiso")
        b_iso = BISO_SEED if uiso is None else EIGHT_PI_SQ * float(uiso)
        atom = Atom(label=str(label), species=str(element),
                    x=Parameter(value=float(site.get("x", 0.0))),
                    y=Parameter(value=float(site.get("y", 0.0))),
                    z=Parameter(value=float(site.get("z", 0.0))),
                    occ=Parameter(value=float(site.get("occupancy", 1.0)),
                                  min=0.0),
                    biso=Parameter(value=b_iso, unit="A^2"))
        spec = atom_par.get(label) or {}
        pbase = f"payload.phases.{key}.parameterization.atoms.{label}"
        for axis in ("x", "y", "z"):
            _apply(getattr(atom, axis), spec.get(axis), f"{pbase}.{axis}",
                   diagnostics=diags)
        _apply(atom.occ, spec.get("occupancy"), f"{pbase}.occupancy",
               diagnostics=diags)
        _apply(atom.biso, spec.get("Uiso"), f"{pbase}.Uiso",
               diagnostics=diags, scale=EIGHT_PI_SQ)
        if spec.get("Uaniso"):
            raise RecipeError(
                f"{pbase}.Uaniso: anisotropic displacement through a recipe is "
                f"not read yet — see the ADP refusal above")
        out.append(atom)
    # A phase refuses a label that cannot be a path segment (WP-2140).  A
    # recipe's site key is also the ``atom_name`` the output tables join on
    # (``_describe``), so a renamed key would write rows no reference
    # engine's table joins with; the key is refused instead, as a key
    # stated twice is (``_refuse_repeated_keys``).
    for atom in out:
        fault = label_segment_fault(atom.label)
        if fault is not None:
            raise RecipeError(
                f"payload.phases.{key}.structure.atoms: the site key "
                f"{atom.label!r} {fault}. A site's key is its atom label, and a "
                f"label is a segment of a parameter path here, so it holds only "
                f"ASCII letters, digits and '_', and at least one of them is "
                f"not a digit. "
                f"Rename the site, in structure.atoms and parameterization.atoms "
                f"alike, and read the recipe again")
    return out


def _read_broadening(key: str, block: dict, phase: Phase, lam: float,
                     diags: list[Diagnostic]) -> None:
    """Isotropic size and strain, split into this package's four parameters.

    GSAS-II carries **one** magnitude per effect plus a Lorentzian share
    ``LG_eta``; this package carries a Lorentzian and a Gaussian parameter per
    effect and no share.  So the translation is a split, not a rename: η of the
    magnitude becomes the Lorentzian coefficient and (1 − η) the Gaussian one —
    which is what upstream's own TOPAS engine writes as two convolutions.

    ``lor_*`` is a FWHM coefficient and ``gauss_*`` a **variance**, so the
    Gaussian half is squared on the way in.
    """
    for which in ("size_broadening", "strain_broadening"):
        spec = block.get(which)
        if spec is None:
            continue
        model = str(spec.get("model", "isotropic"))
        if model != "isotropic":
            raise RecipeError(
                f"payload.phases.{key}.parameterization.peak_broadening."
                f"{which}.model = {model!r}: PowderLine itself raises "
                f"NotImplementedError for this, so no engine reads it. Use "
                f"'isotropic'; this package's anisotropic strain is the "
                f"Stephens block on Phase.microstrain, reachable from the "
                f"python API")

    _split(key, block.get("size_broadening"), "size_broadening",
           "isotropic_size", phase,
           lor_attr="lor_size", gauss_attr="gauss_size",
           coefficient=lambda size: SIZE_COEF_DEG * lam / (math.pi * size),
           diags=diags)
    _split(key, block.get("strain_broadening"), "strain_broadening",
           "isotropic_strain", phase,
           lor_attr="lor_strain", gauss_attr="gauss_strain",
           coefficient=lambda mu: STRAIN_COEF_DEG * mu / math.pi,
           diags=diags)


def _split(key: str, spec: dict | None, block_key: str, magnitude_key: str,
           phase: Phase, *, lor_attr: str, gauss_attr: str, coefficient,
           diags) -> None:
    """One GSAS-II (magnitude, ``LG_eta``) pair → this package's two halves.

    A half that starts at its off state is left **fixed**, not freed: the
    recipe's own η stands and the magnitude refines.  Where the recipe flags η
    too the fit runs one parameter short of the reference, and a ``warning``
    names it; with the magnitude flagged alone the counts agree.  The split is
    the reason.  The two reference engines disagree about η by more than
    any fit here would settle (one returns η = 0.078, the other 1.5e4, outside
    [0, 1] entirely), and on the one bundled recipe with such a half the data
    did not resolve it either.  Freed on DRX_33 (WP-1938, macOS arm64), three
    of the four zero halves stayed at 0, and phase 0's strain divided into
    0.27 Lorentzian and 0.46 Gaussian with esds of 1.2 and 1.3.  Rwp moved
    0.073280 → 0.073077, and the two cells 0.07 and 0.10 esd.
    Until WP-1938 the reason was a dead column: in softplus coordinates the
    half's gradient at 0 was 1e-12.  A caller who wants the split explored
    frees the coefficient themselves, since it is an ordinary parameter on the
    phase.
    """
    if spec is None:
        return
    base = (f"payload.phases.{key}.parameterization.peak_broadening."
            f"{block_key}")
    magnitude, mag_vary, _, _ = _spec(spec.get(magnitude_key),
                                      f"{base}.{magnitude_key}")
    eta, eta_vary, _, _ = _spec(spec.get("LG_eta"), f"{base}.LG_eta")
    if magnitude is None:
        _report_engine_default(base, magnitude_key, mag_vary, diags)
        return
    if magnitude <= 0.0:
        raise RecipeError(
            f"{base}.{magnitude_key} = {magnitude:g}: a crystallite size or a "
            f"microstrain must be positive")
    share = 1.0 if eta is None else float(eta)
    if not 0.0 <= share <= 1.0:
        raise RecipeError(
            f"{base}.LG_eta = {share:g}: the Lorentzian share is a fraction of "
            f"one effect's magnitude, so it lies in [0, 1]. (GSAS-II does not "
            f"bound its own `;mx` and the committed reference output has it at "
            f"1.5e4, which is a runaway rather than a share — do not copy a "
            f"refined value back into a recipe without checking it)")

    total = coefficient(magnitude)
    lor = getattr(phase, lor_attr)
    gauss = getattr(phase, gauss_attr)
    lor.value = share * total
    gauss.value = ((1.0 - share) * total) ** 2

    free = mag_vary or eta_vary
    lor.vary = free and lor.value > 0.0
    gauss.vary = free and gauss.value > 0.0
    for attr, param in ((lor_attr, lor), (gauss_attr, gauss)):
        if mag_vary and eta_vary and not param.vary:
            diags.append(Diagnostic(
                level="warning", code="RECIPE_FLAG_DROPPED",
                message=(
                    f"{base} flags the magnitude and LG_eta for refinement, but "
                    f"LG_eta = {share:g} puts phases.*.{attr} at its off state, "
                    f"so it is held fixed."),
                where=[f"phases.*.{attr}"]))
    if lor.vary and gauss.vary:
        flagged = [k for k, on in ((magnitude_key, mag_vary),
                                   ("LG_eta", eta_vary)) if on]
        diags.append(Diagnostic(
            level="info", code="RECIPE_FLAG_TRANSLATED",
            message=(
                f"{base} flags {' and '.join(flagged)} for refinement, so the "
                f"recipe's (magnitude, eta) pair became two free coefficients: "
                f"phases.*.{lor_attr} and phases.*.{gauss_attr}."
                + ("" if len(flagged) == 2 else
                   " That is one more than the reference engine frees.")),
            where=[f"phases.*.{lor_attr}", f"phases.*.{gauss_attr}"]))


def _seed_scales(structure: Structure, instrument: Instrument,
                 pattern: PatternData, limits: tuple[float, float] | None,
                 diags: list[Diagnostic]) -> None:
    """The recipe's ``scale`` is a start in another code's units, so re-seed it.

    Every code normalises the phase scale differently, and the committed
    fixtures show how differently: for one specimen GSAS-II converges to
    3.77e-2 where TOPAS converges to 2.61e-6, four orders apart, and every
    recipe simply declares ``scale = 1``.  Carrying that 1 across would be a
    number that looks like a measurement and is not one — the
    ``RECIPE_BACKGROUND_RESEEDED`` case again, on the other linear parameter.
    A flagged scale refines away from its start, so only a held one is said.
    """
    trimmed = pattern
    if limits is not None:
        tth = np.asarray(pattern.two_theta, dtype=float)
        keep = (tth >= limits[0]) & (tth <= limits[1])
        if keep.any():
            sigma = (None if pattern.sigma is None
                     else np.asarray(pattern.sigma)[keep].tolist())
            trimmed = PatternData(
                two_theta=tth[keep].tolist(),
                intensity=np.asarray(pattern.intensity)[keep].tolist(),
                sigma=sigma)
    seed_phase_scales(structure, instrument, trimmed)
    held = [i for i, ph in enumerate(structure.phases) if not ph.scale.vary]
    if held:
        names = ", ".join(structure.phases[i].name for i in held)
        start = float(structure.phases[held[0]].scale.value)
        diags.append(Diagnostic(
            level="warning", code="RECIPE_SCALE_RESEEDED",
            message=(
                f"The recipe holds the scale of {names} fixed, at a number in "
                f"another program's units. It was replaced by {start:.4g}, which "
                f"matches the data's total intensity split evenly between the "
                f"phases, and no stage of the recipe's plan refines it."),
            where=[f"phases.{i}.scale" for i in held], value=start))


#: What GSAS-II puts in a size/strain block whose magnitude the recipe leaves
#: null, **measured** off the committed LaB6 reference rather than read from a
#: manual: the peak list's ``gamma`` exceeds the instrument-only
#: ``X/cosθ + Y·tanθ + Z`` by exactly ``1.8·λ/(π·D·cosθ) + 0.018·µ·tanθ/π``
#: centidegrees at these two values, on every reflection.  Two free constants
#: landing on round numbers across 49 reflections is not a coincidence.
GSASII_DEFAULT_SIZE_UM = 1.0
GSASII_DEFAULT_MICROSTRAIN = 1000.0


def _report_engine_default(base: str, magnitude_key: str, mag_vary: bool,
                           diags: list[Diagnostic]) -> None:
    """A block that exists with a null magnitude is not a block that says zero.

    The LaB6 recipe carries ``{"model": "isotropic", "isotropic_size": null,
    "LG_eta": null}`` — the block is present and states no value — and GSAS-II
    fills that with its own project defaults, 1 µm and 1000 × 10⁻⁶ Δd/d.  On
    that pattern the strain default alone is 0.057° × tanθ against peaks 0.027°
    wide: a quarter of the width at the top of the range, not a rounding.

    **The defaults are not adopted**, and the reason is the same one that keeps
    a reader from inventing a convention: an engine's project default is an
    artefact of that engine, the recipe says nothing, and this package's
    silence is zero.  Adopting them would put broadening into the model that no
    document asked for.  What *is* owed is saying so, because it is a stated
    model difference and it explains a stated part of any Rwp gap.
    """
    default = (GSASII_DEFAULT_SIZE_UM if magnitude_key == "isotropic_size"
               else GSASII_DEFAULT_MICROSTRAIN)
    unit = "µm" if magnitude_key == "isotropic_size" else "×1e-6 Δd/d"
    diags.append(Diagnostic(
        level="info", code="RECIPE_ENGINE_DEFAULT_DECLINED",
        message=(
            f"{base}.{magnitude_key} is present but null, and GSAS-II fills "
            f"that with its own project default of {default:g} {unit}. This "
            f"fit leaves the sample broadening at zero."),
        where=[base],
        suggestion=("Give the block a non-zero start, because the recipe "
                    "flags it for refinement." if mag_vary else None),
        value=default))


def _read_plan(payload: dict, structure: Structure, instrument: Instrument,
               diags: list[Diagnostic]) -> RefinementPlan:
    """The flagged paths, freed stage by stage in the McCusker order.

    PowderLine runs a single refinement pass over everything flagged.  This
    plan frees the same set, but stage by stage in :data:`_RECIPE_STAGE_ORDER`:
    one stage for each of its nine groups the recipe flags, plus a ``rest``
    stage for a path no group claims.  Staging is cumulative, so the last stage
    frees exactly the recipe's set.  Where there is more than one stage,
    ``RECIPE_PLAN_STAGED`` names them.  A recipe that flags nothing gets one
    stage that frees nothing.  The plan carries the
    package's closing stage like any plan a caller runs (WP-2002), which
    recompiles at the answer and solves once more with the same globs.

    ``refinement_cycles`` is **not** translated.  It is GSAS-II's cycle count,
    and this package's :attr:`Stage.max_iter` is a runaway guard rather than a
    schedule — mapping one onto the other would make a recipe's "5 cycles" look
    like a stopping rule it is not.
    """
    controls = payload.get("refinement_controls") or {}
    cycles = controls.get("refinement_cycles")
    if cycles is not None:
        diags.append(Diagnostic(
            level="info", code="RECIPE_FIELD_DROPPED",
            message=(
                f"refinement_controls.refinement_cycles = {cycles} was not "
                f"translated, because a Stage's max_iter here is a runaway "
                f"guard and the solver's ftol stops the fit."),
            where=["payload.refinement_controls.refinement_cycles"],
            value=float(cycles)))
    algorithm = controls.get("refinement_algorithm")
    if algorithm:
        diags.append(Diagnostic(
            level="info", code="RECIPE_FIELD_DROPPED",
            message=(
                f"refinement_controls.refinement_algorithm = {algorithm!r} "
                f"was not read, and this fit runs the package's own solver "
                f"(bounded Levenberg-Marquardt by default)."),
            where=["payload.refinement_controls.refinement_algorithm"]))

    flagged = _flagged_paths(structure, instrument)
    if not flagged:
        diags.append(Diagnostic(
            level="warning", code="RECIPE_NOTHING_REFINED",
            message=(
                "No parameter in this recipe is flagged for refinement, so "
                "the plan has one stage that frees nothing."),
            where=["payload"]))
        return RefinementPlan(stages=[Stage("recipe", [])])

    stages: list[Stage] = []
    remaining = set(flagged)
    for name, keys in _RECIPE_STAGE_ORDER:
        group = sorted(p for p in remaining if _group_of(p) in keys)
        if group:
            stages.append(Stage(name, group))
            remaining -= set(group)
    if remaining:  # a group nobody claimed — free it last rather than lose it
        stages.append(Stage("rest", sorted(remaining)))
    if len(stages) > 1:
        diags.append(Diagnostic(
            level="info", code="RECIPE_PLAN_STAGED",
            message=(
                f"The recipe's {len(flagged)} flagged parameters are freed "
                f"over {len(stages)} stages ({', '.join(s.name for s in stages)}) "
                f"in the McCusker (1999) turn-on order."),
            where=["payload.refinement_controls"], value=float(len(stages))))
    return RefinementPlan(stages=stages)


#: McCusker *et al.* (1999) turn-on order, restricted to the groups a recipe
#: can flag.  One entry per stage: a name and the parameter groups it frees.
#: Nothing here is a *selection* — every flagged path is freed by the end and
#: staging is cumulative, so the final free set is exactly the recipe's.  The
#: order is `RefinementPlan.mccusker_structural`'s, minus the corrections no
#: recipe carries.  It adds one stage the preset does not have:
#: ``sample_broadening``, for the size and strain a recipe can flag, placed
#: before the coordinates.  Keeping the order in one table rather than in the
#: function body is so the two can be read against each other.
_RECIPE_STAGE_ORDER: tuple[tuple[str, frozenset[str]], ...] = (
    ("scale_bkg", frozenset({"scale", "background"})),
    ("zero", frozenset({"zero"})),
    ("cell", frozenset({"cell"})),
    ("profile_w", frozenset({"profile_w"})),
    ("profile", frozenset({"profile", "axial", "polarization"})),
    ("extra_components", frozenset({"extra_component"})),
    ("sample_broadening", frozenset({"broadening"})),
    ("coordinates", frozenset({"dof"})),
    ("displacement", frozenset({"biso", "occ"})),
)


def _group_of(path: str) -> str:
    """Which turn-on group a dot-path belongs to.

    Prefix matching on the paths this reader itself builds, so it is a closed
    vocabulary rather than a guess about arbitrary paths — anything unmatched
    falls to the ``rest`` stage instead of being dropped.
    """
    if path == "instrument.zero_shift":
        return "zero"
    if path == "instrument.profile.w":
        return "profile_w"
    if path.startswith("instrument.profile."):
        return "profile"
    if path.startswith("instrument.geometry.axial"):
        return "axial"
    if path == "instrument.polarization":
        return "polarization"
    if path.startswith("instrument.extra_components."):
        return "extra_component"
    if path.startswith("instrument.background."):
        return "background"
    if path.endswith(".scale"):
        return "scale"
    if ".cell." in path:
        return "cell"
    if path.endswith((".lor_size", ".lor_strain",
                      ".gauss_size", ".gauss_strain")):
        return "broadening"
    if ".dof." in path:
        return "dof"
    if path.endswith(".biso"):
        return "biso"
    if path.endswith(".occ"):
        return "occ"
    return "rest"


def _flagged_paths(structure: Structure, instrument: Instrument) -> set[str]:
    """Exact dot-paths for every parameter the recipe flagged.

    Exact paths rather than globs on purpose: a recipe states a flag per
    parameter, so a glob would free something the recipe held.  The one
    concession is that fnmatch treats a literal path as a pattern matching
    itself, which is what makes an exact path legal in ``Stage.turn_on``.
    """
    paths: set[str] = set()
    if instrument.zero_shift.vary:
        paths.add("instrument.zero_shift")
    for attr in ("u", "v", "w", "x", "y"):
        if getattr(instrument.profile, attr).vary:
            paths.add(f"instrument.profile.{attr}")
    for attr in ("axial_sl", "axial_hl"):
        if getattr(instrument.geometry, attr).vary:
            paths.add(f"instrument.geometry.{attr}")
    if instrument.source.polarization.vary:
        paths.add("instrument.polarization")
    for sub, param in background_parameters(instrument.background):
        if param.vary:
            paths.add(f"instrument.background.{sub}")
    for sub, param in extra_component_parameters(instrument.extra_components):
        if param.vary:
            paths.add(f"instrument.extra_components.{sub}")
    for ip, phase in enumerate(structure.phases):
        if phase.scale.vary:
            paths.add(f"phases.{ip}.scale")
        for axis in ("a", "b", "c", "alpha", "beta", "gamma"):
            if getattr(phase.cell, axis).vary:
                paths.add(f"phases.{ip}.cell.{axis}")
        for attr in ("lor_size", "lor_strain", "gauss_size", "gauss_strain"):
            if getattr(phase, attr).vary:
                paths.add(f"phases.{ip}.{attr}")
        for site, atom in zip(_atom_paths.bases(ip, phase.atoms), phase.atoms,
                              strict=True):
            if atom.occ.vary:
                paths.add(f"{site}.occ")
            if atom.biso.vary:
                paths.add(f"{site}.biso")
            if atom.x.vary or atom.y.vary or atom.z.vary:
                paths.add(f"{site}.dof.*")
    return paths


def _refuse_single_peak_fitting(payload: dict,
                                diags: list[Diagnostic]) -> None:
    """The top-level ``single_peaks`` block, which is not the background one."""
    peaks = payload.get("single_peaks")
    if not peaks:
        return
    live = [k for k, v in peaks.items()
            if isinstance(v, list) and any(not _is_off(e) for e in v)]
    if not live:
        return
    raise RecipeError(
        f"payload.single_peaks: free-standing peak fitting ({', '.join(live)}) "
        f"is not part of a refinement here — rietx.fit_peaks(data, instrument, "
        f"positions) fits peaks you name, on its own. Note this is the "
        f"*top-level* single_peaks block; background.single_peaks, which "
        f"describes a broad background feature, is read")


# ============================================================================
# Writing the four tables back
# ============================================================================
#
# Three of the four headers are a real contract and one is not, which is a
# measurement rather than an opinion: on the committed fixtures GSAS-II and
# TOPAS write byte-identical headers for ``refined_parameters.csv``,
# ``<phase>_unit_cell_report.csv`` and ``fit_profile.txt``, and *different*
# ones for the peak list (GSAS-II's 15 columns against TOPAS's 11, agreeing on
# only nine).  So the first three are reproduced byte for byte and the peak
# list carries the columns this package can honestly fill — which is what the
# two reference engines already do.

#: ``refined_parameters.csv``, both engines, byte for byte.
REFINED_PARAMETERS_HEADER = (
    "parameter_name", "descriptive_name", "phase_name", "phase_idx",
    "atom_name", "atom_idx", "value", "esd", "category")

#: ``<phase>_unit_cell_report.csv``, both engines, byte for byte.
UNIT_CELL_HEADER = ("parameter", "value", "esd")

#: ``fit_profile.txt``, both engines, byte for byte, tab separated.
FIT_PROFILE_HEADER = ("two_theta", "y_obs", "y_weights", "y_calc", "y_diff",
                      "y_bkg", "q_values", "d_spacings")

#: ``<phase>_peak_list_report.csv``.  **Not** a contract — the two reference
#: engines disagree — so this is the columns they share, plus GSAS-II's
#: ``sigma_squared``/``gamma`` written back in its own centidegree convention,
#: minus ``F_obs_squared``.  That last omission is deliberate: an observed |F|²
#: from a Rietveld fit is I(calc) times the reflection's own obs/calc count
#: ratio, so it flatters whatever model partitioned it, and the root
#: ``CLAUDE.md`` forbids shipping one as evidence.  An absent column is honest
#: where a derived one would not be (WP-1076).
PEAK_LIST_HEADER = ("h", "k", "l", "multiplicity", "d_spacing", "2theta",
                    "sigma_squared", "gamma", "F_calc_squared", "phase")

#: ``descriptive_name`` and ``category`` per parameter family.  Where the two
#: reference engines disagree on a name, TOPAS's is taken: it says ``cell_a``
#: and ``cell`` where GSAS-II says ``phase_1_reciprocal_metric_tensor_A11`` and
#: ``reciprocal_metric_tensor``, and this package refines the direct cell, so
#: the reciprocal spelling would describe a parameter that is not here.
#: GSAS-II's ``other`` bucket for size and strain is not used either — TOPAS's
#: ``size_broadening`` / ``strain_broadening`` name the thing.
_CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("scale", "phase_{ip}_scale_factor", "scale"),
    ("cell", "cell_{sub}", "cell"),
    ("lor_size", "size_lorentzian_deg", "size_broadening"),
    ("gauss_size", "size_gaussian_deg2", "size_broadening"),
    ("lor_strain", "strain_lorentzian_deg", "strain_broadening"),
    ("gauss_strain", "strain_gaussian_deg2", "strain_broadening"),
    ("biso", "atom_displacement_biso", "atom_displacement_isotropic"),
    ("occ", "atom_occupancy", "atom_occupancy"),
    ("dof", "atom_coordinate_dof_{sub}", "atom_position"),
)


def write_recipe_tables(refinement, out_dir: str | Path, *,
                        phase_names: dict[str, str] | None = None
                        ) -> dict[str, Path]:
    """Write a finished refinement as PowderLine's four output tables.

    Parameters
    ----------
    refinement
        The :class:`Refinement` after its fit. Its ``RefinementResult`` alone will not
        do, because the peak list needs the fitted model. A time-of-flight fit is
        refused.
    out_dir
        The directory to write into. It is made if it does not exist, and tables of the
        same name in it are overwritten.
    phase_names
        The name each phase takes in the file names, ``{phase name: file key}``, where
        the recipe used another. ``None`` uses each phase's own name.

    Notes
    -----
    Takes the :class:`~rietx.Refinement`, not its ``RefinementResult``, and the
    reason is the peak list: a result carries the fitted *curve* but not the
    compiled model, so the per-reflection widths and |F|² have to be read off
    the refinement — the same split that keeps a history node storing state
    rather than curves.  Everything else comes from ``refinement.result_``.

    ``phase_names`` maps this package's phase names to the recipe's own keys
    where they differ, because the file names are
    ``<phase>_unit_cell_report.csv`` and PowderLine's consumer looks them up by
    the key the recipe used.  Left ``None``, each phase's own name is used —
    which is what :attr:`Recipe.phase_names` already holds for a recipe read
    here.  A key that cannot name a file on every system is refused before
    anything is written.

    Returns ``{name: path}`` for every file written.  Nothing else is:
    ``dummy.gpx`` and ``dummy.lst`` are GSAS-II artefacts, and a project in
    this package is a ``.rex`` directory (:class:`rietx.Project`).
    """
    from ..refine import Refinement
    from ..schemas.results import require_two_theta_grid

    if isinstance(refinement, Refinement) and refinement._have_answer():
        refinement._need_file_answer()
    result = getattr(refinement, "result_", None)
    if result is None:
        raise RuntimeError(
            "write_recipe_tables needs a finished refinement: call fit() first")
    # before any file is written: a bank's peak list has no 2θ to write
    require_two_theta_grid(result, "write_recipe_tables()")
    names = phase_names or {}
    keys: dict[str, str] = {}
    for phase in refinement.fitted_structure.phases:
        key = names.get(phase.name, phase.name)
        reason = why_not(key)
        if reason is None and key.casefold() in keys:
            reason = (f"phase {keys[key.casefold()]!r} has the same one, or one that "
                      "differs only in case")
        if reason:
            raise ValueError(f"write_recipe_tables: {key!r} cannot name phase "
                             f"{phase.name!r}'s files: {reason}. Pass "
                             "phase_names={phase name: file key}.")
        keys[key.casefold()] = phase.name
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    written: dict[str, Path] = {}
    written["refined_parameters"] = _write_refined_parameters(
        result, refinement.fitted_structure, out)
    for ip, phase in enumerate(refinement.fitted_structure.phases):
        key = names.get(phase.name, phase.name)
        written[f"unit_cell:{key}"] = _write_unit_cell(result, phase, ip, key,
                                                       out)
    for key, path in _write_peak_lists(refinement, names, out).items():
        written[f"peak_list:{key}"] = path
    written["fit_profile"] = _write_fit_profile(refinement, result, out)
    return written


def _num(x: float | None) -> str:
    """One number, or an empty field where there is none.

    Empty rather than ``0``: a zero esd in these tables means *held*, which is
    a different statement from *unmeasurable*, and the two must not collapse
    (WP-1076 — a defaulted number is a claim nothing checked).
    """
    return "" if x is None else f"{float(x):.8e}"


def _write_refined_parameters(result, structure: Structure, out: Path) -> Path:
    path = out / "refined_parameters.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(REFINED_PARAMETERS_HEADER)
        for row in result.parameters:
            if not row.vary:
                continue
            desc, category, phase_name, phase_idx, atom_name, atom_idx = \
                _describe(row.path, structure)
            w.writerow([row.path, desc, phase_name,
                        "" if phase_idx is None else phase_idx,
                        atom_name, "" if atom_idx is None else atom_idx,
                        _num(row.value), _num(row.stderr), category])
    return path


def _describe(path: str, structure: Structure):
    """``(descriptive_name, category, phase, phase_idx, atom, atom_idx)``.

    Built from the dot-path, which is this package's own vocabulary, so nothing
    here becomes a second authority on what a parameter *is* — ``help.py``
    stays the one place a name is explained, and this fills the recipe format's
    four label columns and nothing else.
    """
    parts = path.split(".")
    if path.startswith("instrument.profile."):
        return (f"instrument_broadening_{parts[-1].upper()}",
                "instrument_broadening", "", None, "", None)
    if path == "instrument.zero_shift":
        return ("zero_point_correction", "instrument_correction", "", None,
                "", None)
    if path.startswith("instrument.geometry.axial"):
        return (f"axial_divergence_{parts[-1]}", "instrument_correction", "",
                None, "", None)
    if path == "instrument.polarization":
        return ("polarization_correction", "instrument_correction", "", None,
                "", None)
    if path.startswith("instrument.extra_components."):
        # the *foreign* format's vocabulary, not this package's: both reference
        # engines write ``background_peak_0_position`` in ``descriptive_name``
        # and ``background_peak`` in ``category`` (the committed
        # ``tests/data/powderline/.../refined_parameters.csv`` of each), and
        # this column exists so the three tables join on the name.  WP-1102's
        # rename moved the dot-path — the left-hand column — and deliberately
        # stops there: renaming the reference engines' spelling too would make
        # the row unjoinable against the output it is written to be compared
        # with.
        return (f"background_peak_{parts[2]}_{parts[3]}", "background_peak",
                "", None, "", None)
    if path.startswith("instrument.background."):
        sub = parts[-1]
        n = sub[1:] if sub.startswith("c") and sub[1:].isdigit() else sub
        return (f"background_coefficient_{n}", "background", "", None, "",
                None)
    if not path.startswith("phases."):
        return (path, "other", "", None, "", None)

    ip = int(parts[1])
    phase = structure.phases[ip] if ip < len(structure.phases) else None
    phase_name = phase.name if phase is not None else ""
    atom_name, atom_idx = "", None
    if len(parts) > 3 and parts[2] == "atoms":
        atom_idx = None if phase is None else _atom_paths.place(parts[3], phase.atoms)
        if atom_idx is not None:
            atom_name = phase.atoms[atom_idx].label
    tail = parts[2] if len(parts) > 2 else ""
    sub = parts[-1]
    for key, template, category in _CATEGORIES:
        if key == tail or (tail == "atoms" and key in parts):
            return (template.format(ip=ip, sub=sub), category, phase_name, ip,
                    atom_name, atom_idx)
    return (path, "other", phase_name, ip, atom_name, atom_idx)


def _write_unit_cell(result, phase: Phase, ip: int, key: str,
                     out: Path) -> Path:
    # an esd belongs to the refined value, so a cell the model holds at a limit
    # instead has none (WP-2156)
    esds = {row.path: row.stderr if math.isclose(
                row.value, getattr(phase.cell, row.path.rsplit(".", 1)[1]).value,
                rel_tol=1e-12) else None
            for row in result.parameters if row.path.startswith(f"phases.{ip}.cell.")}
    path = out / f"{key}_unit_cell_report.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(UNIT_CELL_HEADER)
        for axis in ("a", "b", "c", "alpha", "beta", "gamma"):
            # 0 rather than empty for a cell parameter with no esd row: every
            # cell parameter is *in* the model, so no row means held — by the
            # recipe or by symmetry — and 0 is what both reference engines
            # write for exactly that.  The volume below is the different case.
            # A row with no esd refined and has none, so it is empty.
            w.writerow([f"cell_{axis}",
                        _num(getattr(phase.cell, axis).value),
                        _num(esds.get(f"phases.{ip}.cell.{axis}", 0.0))])
        # The volume's esd needs the free cell block's covariance through
        # dV/d(a,b,c,alpha,beta,gamma), which nothing here propagates yet. Left
        # empty rather than written as 0: a 0 in this column means *held*, and
        # the volume of a refined cell is not held.
        w.writerow(["cell_volume",
                    _num(cell_volume(*phase.cell.lengths_angles())), ""])
    return path


def _write_peak_lists(refinement, names: dict[str, str],
                      out: Path) -> dict[str, Path]:
    rows = refinement.reflection_table()
    instrument = refinement.fitted_instrument
    by_phase: dict[str, list] = {}
    for row in rows:
        if row.line != 0:   # the primary line, which is what both engines write
            continue
        by_phase.setdefault(row.phase, []).append(row)

    written: dict[str, Path] = {}
    for phase in refinement.fitted_structure.phases:
        key = names.get(phase.name, phase.name)
        path = out / f"{key}_peak_list_report.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(PEAK_LIST_HEADER)
            for row in by_phase.get(phase.name, []):
                sig2, gam = _gsas_widths(instrument, phase, row.two_theta)
                w.writerow([row.h, row.k, row.l, row.multiplicity,
                            _num(row.d), _num(row.two_theta),
                            _num(sig2), _num(gam),
                            _num(row.f_squared), phase.name])
        written[key] = path
    return written


def _gsas_widths(instrument: Instrument, phase: Phase,
                 two_theta: float) -> tuple[float, float]:
    """This fit's widths at one reflection, in GSAS-II's own units.

    The inverse of the read conversions through the *same* constants, so the
    two directions cannot drift: a Gaussian FWHM in degrees back to a variance
    in centidegrees², a Lorentzian FWHM in degrees back to centidegrees.  The
    widths come from :mod:`rietx.model.profiles.caglioti`, the authority the
    residual itself uses, rather than being recomputed here.
    """
    theta = np.asarray([0.5 * two_theta])
    p = instrument.profile
    fwhm_g = float(gaussian_fwhm(theta, p.u.value, p.v.value, p.w.value,
                                 phase.gauss_size.value,
                                 phase.gauss_strain.value)[0])
    # a Stephens block replaces lor_strain (WP-1467,
    # CompiledModel.lor_strain_term), so its stored value is no width here
    lor_strain = 0.0 if phase.microstrain is not None else phase.lor_strain.value
    fwhm_l = float(lorentzian_fwhm(theta,
                                   p.x.value + phase.lor_size.value,
                                   p.y.value + lor_strain)[0])
    sig2 = (fwhm_g / CENTIDEG_TO_DEG) ** 2 * 1e-4 / GAUSS_CENTIDEG2_TO_DEG2
    return sig2, fwhm_l / CENTIDEG_TO_DEG


def _write_fit_profile(refinement, result, out: Path) -> Path:
    """The fitted curve, on the channels the fit actually used.

    GSAS-II writes the whole scan with zeros outside the range and TOPAS writes
    only what it fitted; this writes the fitted channels, which is the set
    ``result.two_theta`` holds and the one every other number in the file
    belongs to.
    """
    from ..schemas.results import require_two_theta_grid

    # before the wavelength, which a bank's source does not have
    tth = require_two_theta_grid(result, "write_recipe_tables()")
    path = out / "fit_profile.txt"
    lam = refinement.fitted_instrument.source.lines[0].wavelength.value
    obs = np.asarray(result.y_obs, dtype=float)
    calc = np.asarray(result.y_calc, dtype=float)
    bkg = np.asarray(result.y_background, dtype=float)
    sigma = np.asarray(result.sigma, dtype=float)
    with np.errstate(divide="ignore"):
        weights = np.where(sigma > 0, 1.0 / np.square(sigma), 0.0)
    theta = np.radians(0.5 * tth)
    s = np.sin(theta)
    q = 4.0 * math.pi * s / lam
    with np.errstate(divide="ignore"):
        d = np.where(s > 0, lam / (2.0 * s), np.inf)
    with path.open("w", newline="", encoding="utf-8") as fh:
        fh.write("\t".join(FIT_PROFILE_HEADER) + "\n")
        for i in range(tth.size):
            fh.write("\t".join(f"{v:.8f}" for v in (
                tth[i], obs[i], weights[i], calc[i], obs[i] - calc[i],
                bkg[i], q[i], d[i])) + "\n")
    return path
