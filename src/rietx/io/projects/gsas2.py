"""GSAS-II ``.gpx`` projects: someone else's refinement, read without GSAS-II.

A ``.gpx`` is the whole GSAS-II project — the phases, the histograms, the
profile and background coefficients, the constraints, and the refine flag on
every one of them.  That last part is why this reader exists, as it is why the
``.EXP`` reader one module over does: a CIF carries converged coordinates and a
raw file carries the pattern, but neither says **which parameters were free**.

**The file is a sequence of pickles, not a container.**  GSAS-II writes one
``pickle.dump`` per top-level tree item, end to end with no header, and reads
them back by calling ``pickle.load`` until ``EOFError``.  Each item is a list
whose first element is a ``[label, data]`` pair for the item itself and whose
remaining elements are ``[label, data]`` pairs for its children; the tree is
exactly two levels deep.  So a reader needs no GSAS-II import — measured on 34
tutorial projects, every one loads with the standard library and numpy alone.

**Reading a pickle is running it, so the trust boundary is this module's
first job.**  ``pickle.load`` imports and calls whatever the stream names, which
would make opening a downloaded ``.gpx`` an arbitrary-code-execution surface —
the one thing every other reader in ``io/`` avoids by being text.  So nothing
here calls plain ``pickle.load``: :data:`ALLOWED_GLOBALS` is the whole list of
names the unpickler will resolve, every other global is **refused by name**, and
the file is refused entire rather than read in part.  ``find_class`` is pickle's
only import hook, so this closes the hole rather than narrowing it.  It is the
established shape for the problem: PyTorch's ``weights_only`` unpickler is an
allow-list with a by-name refusal, and it wraps the classes it must accept but
must not construct in a dummy, which is :class:`Gsas2Object` here.

**GSAS-II's own two classes are admitted as inert stand-ins.**  A constraint
names its variables with ``GSASIIobj.G2VarObj`` instances, and refusing that
name would refuse the whole file — 10 of the 34 tutorial projects, including
every sequential fit.  The stand-in defines no ``__reduce__`` and no
``__setstate__``, so the pickle machinery can do nothing with it but fill a
dictionary, and what lands there is what GSAS-II stored: a variable name and
three random-number ids that :func:`read_gsas2_gpx` resolves against the
project's own phases, histograms and atoms.  Nothing of GSAS-II is imported and
no behaviour of theirs is reproduced.

**Two ways this file kind is not the ``.EXP``**, both measured rather than
assumed:

* **The profile coefficients are in centidegrees, and ``Zero`` is not.**
  ``U``, ``V``, ``W`` are centidegrees² and ``X``, ``Y``, ``Z`` centidegrees, as
  in GSAS — corroborated against a file this repo already holds, since the
  ``TOF-CW Joint Refinement`` tutorial's 11-BM histogram states ``U``, ``V``,
  ``W`` of 1.163, −0.126, 0.063 and ``tests/data/11bm_gsas.prm`` states the same
  instrument's profile, which :func:`~rietx.io.instrument_profile.read_gsas_prm`
  converts to 1.163e-4, −1.26e-5, 6.3e-6 deg².  ``Zero`` is the exception: the
  specification says degrees in as many words, and the nine non-zero values in
  the corpus run 0.0004° to 0.0219°, which is a zero correction in degrees and
  an implausible one in centidegrees.
* **A python-2 rebuild name is not a python-2 file.**  ``copy_reg._reconstructor``
  and ``__builtin__.object`` appear in 6 of the 34 projects, one of them written
  by python 3.6.6, so an allow-list holding only the python-3 spellings refuses
  real files.  They are admitted with the rest; both are safe here because the
  class they rebuild has to pass this same gate first.

**What is read, reported and refused** is declared in :data:`TREE_ITEM_STANCE`
rather than left to the branches, for the reason
:mod:`~rietx.io.projects.coverage` gives: a construct nobody wrote a branch for
is otherwise invisible, and "the reader handles it" and "the reader has never
seen it" become one observable.  Constant-wavelength powder histograms are read;
time-of-flight ones keep their numbers but not their coefficient *names*, since
the TOF profile functions number their coefficients differently; images,
single-crystal data and sequential-fit results are reported by name.

Specification: the GSAS-II data tree as documented in that project's own
``docs/source/objvarorg.rst`` — § GSAS-II Data Tree for the file layout,
§ Covariance, § Phase Information, § Atom Records, § Powder Diffraction Tree
Items and § CW/TOF Instrument Parameters for the contents — read 2026-09-16 as
**specification only**, which is the licence fence ``ATTRIBUTION.md`` records
for GSAS-II.  Excluded regions are documented nowhere in that file and are taken
from GSAS-II's own ``GSASIIstrIO`` statement that ``Limits[2:]`` are the excluded
ranges and that each masks the data *inside* it.  No GSAS-II code is reproduced
here.
"""

from __future__ import annotations

import ast
import functools
import math
import pickle
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from ... import _atom_paths
from ...crystallography.twins import labels_renamed, merge_site_twins, renamed_labels
from ...model.profiles.caglioti import GAUSSIAN_VARIANCE_TO_FWHM_SQUARED
from ...schemas.common import Diagnostic, Parameter
from ._held_widths import dip_outside, hold_at, judge_spans, negative_spans
from .coverage import Stance
from .import_loss import (
    Item,
    corrections_left_out,
    listed,
    polarization_left_out,
    polarization_unread,
    settings_left_out,
)

#: Which description of the format this reader was written against.  Stated
#: rather than implied, so extending it to another edition is declared work.
SPEC = ("GSAS-II data tree, documented in AdvancedPhotonSource/GSAS-II "
        "docs/source/objvarorg.rst (read 2026-09-16)")


class Gsas2GpxError(ValueError):
    """A ``.gpx`` this reader will not read, naming the file and the reason.

    A project reader refuses where a pattern reader would repair: its answer is
    a whole model, and a caller cannot see which part of it came from the file
    (``io/CLAUDE.md`` § Project readers).
    """


class Gsas2Object:
    """An inert stand-in for one of GSAS-II's own classes.

    Defines no ``__reduce__``, no ``__setstate__`` and no ``__init__``, so the
    only thing the pickle machinery can do with it is set attributes — which is
    the whole point.  The attributes are then GSAS-II's stored state, read as
    data.  :attr:`gsas2_class` is the name the file used, kept so a diagnostic
    can say what was found rather than that something was.
    """

    gsas2_class = "?"

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{self.gsas2_class} {self.__dict__}>"


def _standin(name: str) -> type:
    """A subclass of :class:`Gsas2Object` standing in for ``GSASIIobj.<name>``."""
    return type(name, (Gsas2Object,), {"gsas2_class": name})


#: A GSAS-II variable reference, as stored in the ``Constraints`` item.  Its
#: attributes are ``name`` and the ``phase``/``histogram``/``atom`` random-number
#: ids, which :func:`read_gsas2_gpx` resolves against the project itself.
G2VarObj = _standin("G2VarObj")

#: A GSAS-II expression object, as stored with a sequential fit's results.  It
#: carries the expression as **text**; the compiled form is ``None`` on disk, so
#: reading one compiles nothing.  One stored to fit to the sequential table is
#: read into :class:`Gsas2SequentialEquation` (WP-2106), whose text
#: :func:`rietx.fit_trajectory` takes; nothing else of one is carried.
ExpressionObj = _standin("ExpressionObj")


def _numpy_globals() -> dict[tuple[str, str], Any]:
    """The numpy names a ``.gpx`` names, resolved once against this numpy.

    ``numpy.core`` is numpy's own legacy alias for ``numpy._core`` and emits a
    ``DeprecationWarning`` when touched, so the modern private module is reached
    directly and mapped *from* the legacy name the files carry.  A file names
    what numpy was called when it was written; this build resolves it to what
    the name means now, which is the same repair a reader makes on any other
    renamed field.
    """
    import numpy as np

    return {
        ("numpy", "ndarray"): np.ndarray,
        ("numpy", "dtype"): np.dtype,
        ("numpy", "float64"): np.float64,
        ("numpy", "int64"): np.int64,
        ("numpy.core.multiarray", "_reconstruct"): np._core.multiarray._reconstruct,
        ("numpy.core.multiarray", "scalar"): np._core.multiarray.scalar,
        ("numpy._core.multiarray", "_reconstruct"): np._core.multiarray._reconstruct,
        ("numpy._core.multiarray", "scalar"): np._core.multiarray.scalar,
        ("numpy.ma.core", "MaskedArray"): np.ma.core.MaskedArray,
        ("numpy.ma", "MaskedArray"): np.ma.MaskedArray,
        ("numpy.ma.core", "_mareconstruct"): np.ma.core._mareconstruct,
    }


#: Why each admitted name is admitted.  **The allow-list is the trust boundary**,
#: so it is data a caller can read rather than a set of branches: every
#: ``(module, name)`` pair below is resolvable by :func:`read_gsas2_gpx` and
#: every other one is refused by name.
#:
#: Measured on 34 GSAS-II tutorial projects (2026-09-16): eleven distinct globals
#: appear, and the seven beyond ``ndarray``/``dtype``/``_reconstruct`` are not
#: optional — ``numpy.ma`` appears in 19 of the 34, ``_codecs.encode`` in 12,
#: the python-2 rebuild pair in 6 and ``G2VarObj`` in 10.  Those projects predate
#: GSAS-II's move into a package.  Seven public ones saved since spell its module
#: ``GSASII.GSASIIobj``, and numpy 2 spells the masked array ``numpy.ma``.
ALLOWED_GLOBALS: dict[tuple[str, str], str] = {
    ("numpy", "ndarray"): "the pattern, the covariance matrix and the reflection lists",
    ("numpy", "dtype"): "an array's element type, rebuilt with the array",
    ("numpy", "float64"): "a stored scalar",
    ("numpy", "int64"): "a stored scalar",
    ("numpy.core.multiarray", "_reconstruct"): "numpy's own array rebuild hook",
    ("numpy.core.multiarray", "scalar"): "numpy's own scalar rebuild hook",
    ("numpy._core.multiarray", "_reconstruct"): "the same hook under numpy 2's spelling",
    ("numpy._core.multiarray", "scalar"): "the same hook under numpy 2's spelling",
    ("numpy.ma.core", "MaskedArray"): "a pattern with points masked out",
    ("numpy.ma", "MaskedArray"): "the same class under numpy 2's spelling",
    ("numpy.ma.core", "_mareconstruct"): "numpy's own masked-array rebuild hook",
    ("_codecs", "encode"): "bytes inside an array written under python 2",
    ("copy_reg", "_reconstructor"): "python 2's object rebuild hook, for a class that passed this gate",
    ("__builtin__", "object"): "python 2's spelling of `object`, the base in that rebuild",
    ("GSASIIobj", "G2VarObj"): "a constraint's variable reference, read as an inert stand-in",
    ("GSASIIobj", "ExpressionObj"): "a stored expression, read as an inert stand-in",
    ("GSASII.GSASIIobj", "G2VarObj"): "the same under GSAS-II's packaged layout",
    ("GSASII.GSASIIobj", "ExpressionObj"): "the same under GSAS-II's packaged layout",
}

#: The stand-ins and plain builtins in :data:`ALLOWED_GLOBALS`; the numpy half is
#: resolved per call by :func:`_numpy_globals`.
_STATIC_GLOBALS: dict[tuple[str, str], Any] = {
    ("_codecs", "encode"): __import__("_codecs").encode,
    ("copy_reg", "_reconstructor"): __import__("copyreg")._reconstructor,
    ("__builtin__", "object"): object,
    ("GSASIIobj", "G2VarObj"): G2VarObj,
    ("GSASIIobj", "ExpressionObj"): ExpressionObj,
    ("GSASII.GSASIIobj", "G2VarObj"): G2VarObj,
    ("GSASII.GSASIIobj", "ExpressionObj"): ExpressionObj,
}


class _RefusedGlobal(Exception):
    """Raised inside the unpickler; converted to a :class:`Gsas2GpxError`."""

    def __init__(self, module: str, name: str) -> None:
        super().__init__(f"{module}.{name}")
        self.qualified = f"{module}.{name}"


class _Restricted(pickle.Unpickler):
    """``pickle.Unpickler`` whose ``find_class`` is :data:`ALLOWED_GLOBALS`."""

    def __init__(self, stream, table: dict[tuple[str, str], Any]) -> None:
        # latin-1, because a .gpx written under python 2 stores byte strings and
        # any byte is legal in one; the alternative is a UnicodeDecodeError on a
        # file GSAS-II reads.  It is what GSAS-II's own reader asks for.
        super().__init__(stream, encoding="latin-1")
        self._table = table

    def find_class(self, module: str, name: str) -> Any:
        try:
            return self._table[(module, name)]
        except KeyError:
            raise _RefusedGlobal(module, name) from None


def _read_tree(path: Path) -> list[list]:
    """Every top-level tree item, in file order.

    The loop is the format: ``pickle.load`` until the stream is spent, one call
    per item.  A refused global stops the read entirely rather than skipping an
    item, because the item it stopped in is part of the model.
    """
    table = {**_numpy_globals(), **_STATIC_GLOBALS}
    items: list[list] = []
    try:
        handle = path.open("rb")
    except OSError as exc:
        raise Gsas2GpxError(f"{path.name}: cannot be read ({exc})") from exc
    with handle as stream:
        while True:
            start = stream.tell()
            if not stream.read(1):
                break
            stream.seek(start)
            try:
                items.append(_Restricted(stream, table).load())
            except _RefusedGlobal as exc:
                raise Gsas2GpxError(
                    f"{path.name}: names {exc.qualified}, which this reader "
                    f"will not resolve.  A pickle names the callables used to "
                    f"rebuild it and reading one calls them, so this reader "
                    f"resolves an allow-list "
                    f"(`rietx.io.projects.gsas2.ALLOWED_GLOBALS`) and refuses "
                    f"every other name rather than running it.  The file is "
                    f"not read at all: a project half-read past a name nobody "
                    f"vouched for is not a model") from None
            except Exception as exc:
                raise Gsas2GpxError(
                    f"{path.name}: is not a readable GSAS-II project "
                    f"({type(exc).__name__}: {exc}).  A .gpx is a sequence of "
                    f"pickled tree items; this one stopped part way, so it is "
                    f"truncated or is not a .gpx at all") from exc
    if not items:
        raise Gsas2GpxError(f"{path.name}: is empty")
    return items


#: What this reader does with each kind of top-level tree item, declared rather
#: than left to the branches (``coverage.py``'s rule, whose :class:`Stance`
#: vocabulary this shares).  Every kind measured across the tutorial corpus has a
#: row; a kind absent from here is reported by name as unknown, which is the
#: honest answer for a tree item nobody has classified.
TREE_ITEM_STANCE: dict[str, tuple[Stance, str]] = {
    "PWDR": (Stance.READ, "a powder histogram with its instrument, limits, "
                          "background and sample parameters"),
    "Phases": (Stance.READ, "the phases, their cells, sites and refine flags"),
    "Covariance": (Stance.READ, "the last refinement's agreement indices and "
                                "the list of variables it refined"),
    "Constraints": (Stance.READ, "the equivalences, holds and constraint "
                                 "equations the refinement carried"),
    "Controls": (Stance.READ, "the refinement controls, of which the version "
                              "that wrote the file is kept"),
    "Notebook": (Stance.IGNORED, "the project's free-text log"),
    "Rigid bodies": (Stance.IGNORED, "the rigid-body *library*, which describes "
                                     "bodies available to insert rather than "
                                     "any phase's model"),
    "Restraints": (Stance.REPORTED, "restraints on bonds, angles and planes"),
    "Sequential results": (Stance.REPORTED, "the per-histogram results of a "
                                            "sequential fit; the equations stored "
                                            "with them are read"),
    "Sequential peak fit results": (
        Stance.REPORTED, "the per-histogram results of a sequential "
                         "single-peak fit; the equations stored with them are "
                         "read"),
    "IMG": (Stance.REPORTED, "a detector image and its calibration"),
    "HKLF": (Stance.REPORTED, "single-crystal structure factors"),
    "PDF": (Stance.REPORTED, "a pair distribution function"),
    "SASD": (Stance.REPORTED, "small-angle scattering data"),
    "REFD": (Stance.REPORTED, "reflectometry data"),
}

#: The tree-item labels that carry a *name* after the kind, so the kind is the
#: first word.  Every other label is one word or several fixed ones
#: (``Rigid bodies``, ``Sequential peak fit results``) and is its own key: taking
#: the first word of those would look up ``Rigid``, which is in no table.
DATA_PREFIXES: tuple[str, ...] = ("PWDR", "HKLF", "IMG", "PDF", "SASD", "REFD")


def item_kind(label: str) -> str:
    """The :data:`TREE_ITEM_STANCE` key for one top-level item's label."""
    head = label.split(" ", 1)[0]
    return head if head in DATA_PREFIXES else label


def _labelled(item: Any) -> tuple[str, Any] | None:
    """One top-level item's ``(label, payload)``, or ``None`` if it has none.

    **One test, read by every pass over the tree.**  A truncated or hand-edited
    project can hold an item that is not the ``[[label, data], *children]``
    shape, and a pass that assumed the shape after another had already reported
    it unlabelable raised a bare ``TypeError`` out of the reader — the one
    thing ``io/CLAUDE.md`` forbids, since the answer must be a refusal naming
    the file.
    """
    if not (isinstance(item, list) and item
            and isinstance(item[0], (list, tuple)) and len(item[0]) == 2):
        return None
    return str(item[0][0]), item[0][1]


#: The histogram types this reader names coefficients for, from the
#: specification's own CW table.
CW_TYPES: tuple[str, ...] = ("PXC", "PNC")

#: What each histogram type code means, in this package's words.  A code absent
#: from here is carried verbatim and reported as unknown rather than guessed at.
HISTOGRAM_TYPES: dict[str, str] = {
    "PXC": "constant-wavelength X-ray",
    "PNC": "constant-wavelength neutron",
    "PNT": "time-of-flight neutron",
}

#: Power of centidegrees each CW coefficient carries, for the conversion to
#: degrees.  A width or a Lorentzian coefficient is 1, a Gaussian variance term
#: is 2.  A name absent from here is **not** a centidegree quantity and its
#: :attr:`Gsas2Term.degrees` is ``None``: ``Zero`` is already in degrees (the
#: specification says so and the corpus's magnitudes agree), ``SH/L`` and
#: ``Polariz.`` are ratios, and ``Lam`` is a wavelength.
CW_CENTIDEGREE_POWER: dict[str, int] = {
    "U": 2, "V": 2, "W": 2, "X": 1, "Y": 1, "Z": 1,
}


def centidegree_factor(name: str) -> float | None:
    """What a stored CW coefficient is multiplied by, or ``None`` for a ratio.

    One authority for both directions (WP-1118): :func:`_term` divides a value
    the ``.gpx`` states by it to report degrees, and
    :func:`~rietx.io.instrument_profile.write_gsas2_instprm` multiplies by it
    to write an ``.instprm``.  Two spellings of one conversion is how the two
    GSAS-I readers here came to disagree about ``ICONS``.
    """
    power = CW_CENTIDEGREE_POWER.get(name)
    return None if power is None else 100.0 ** power


def instprm_factor(name: str) -> float | None:
    """What a rietx profile coefficient is multiplied by to give GSAS-II's.

    The conversion of ``io/instrument_profile``'s ``.instprm`` reader (divides)
    and writer (multiplies): :func:`centidegree_factor`'s unit change, and for
    the Gaussian terms ``U``, ``V`` and ``W`` also the variance → FWHM² step,
    which is a factor 8 ln 2 smaller than the centidegrees² alone (the writer's
    ``U`` = ``u`` × 1e4 / 8 ln 2).  GSAS-II's ``U V W`` are the coefficients of
    a Gaussian *variance* σ² in centidegrees², and rietx's ``profile.u/v/w``
    those of the Gaussian FWHM² in degrees²; the factor is
    :data:`~rietx.model.profiles.caglioti.GAUSSIAN_VARIANCE_TO_FWHM_SQUARED`,
    measured against GSAS-II's drawn LaB6 peaks
    (``tests/test_gsas2_instprm.py``).  ``None``
    for a name that is not a width.  :attr:`Gsas2Term.degrees` keeps the
    quantity GSAS-II states (a variance, for ``U V W``), so a ``.gpx`` read is
    unchanged.
    """
    factor = centidegree_factor(name)
    if factor is None:
        return None
    if CW_CENTIDEGREE_POWER[name] == 2:
        factor /= GAUSSIAN_VARIANCE_TO_FWHM_SQUARED
    return factor

#: The refine-flag letters a GSAS-II atom record carries at ``ct+1``.
ATOM_REFINE_FLAGS: dict[str, str] = {
    "F": "site occupancy",
    "X": "coordinates, as permitted by symmetry",
    "U": "displacement parameters",
    "M": "magnetic moment",
}


@dataclass(frozen=True)
class Gsas2Value:
    """A number the file states with its own refine flag beside it.

    GSAS-II writes a refinable quantity as ``[value, flag]`` and an instrument
    coefficient as ``[initial, value, flag]``; both arrive here, and a flag of
    ``0`` — the format's "cannot be refined" — arrives as ``False``, which is
    what it means for the answer.
    """

    value: float
    refined: bool


@dataclass(frozen=True)
class Gsas2Term:
    """One instrument coefficient: its name, its value, and its flag.

    ``value`` is the refined number GSAS-II last held and ``initial`` the one it
    started from, which the format keeps side by side.  ``degrees`` is the same
    quantity in degrees where the unit is a power of centidegrees (so ``U V W``
    stay a Gaussian *variance*, not a FWHM²), and ``None`` where it is not — never a silent identity (:data:`CW_CENTIDEGREE_POWER`).
    """

    name: str
    value: float
    initial: float
    refined: bool
    degrees: float | None = None


@dataclass(frozen=True)
class Gsas2Background:
    """The background function a histogram fitted, and its coefficients.

    ``function`` is GSAS-II's own name for it (``chebyschev``, ``cosine``,
    ``lin interpolate`` …), carried as the file's string rather than mapped onto
    a rietx background: the members are not all polynomials, and a mapping would
    be inventing a correspondence.  ``n_debye`` and ``n_peaks`` count the diffuse
    terms and fitted background peaks the second half of the record holds.
    """

    function: str
    refined: bool
    coefficients: tuple[float, ...]
    n_debye: int = 0
    n_peaks: int = 0


@dataclass(frozen=True)
class Gsas2Atom:
    """One row of a phase's ``Atoms`` list: the site, and what was free on it.

    The refine flags are the payload.  GSAS-II stores them as a string of
    letters (:data:`ATOM_REFINE_FLAGS`), and an empty string is the file saying
    *held* rather than the file saying nothing.
    """

    label: str
    species: str
    refine_flags: str
    x: float
    y: float
    z: float
    occupancy: float
    site_symmetry: str
    multiplicity: int
    adp: str
    uiso: float | None = None
    uij: tuple[float, ...] = ()

    @property
    def anisotropic(self) -> bool:
        """Whether the site's displacement is a tensor rather than one number."""
        return self.adp.upper().startswith("A")

    @property
    def refine_xyz(self) -> bool:
        return "X" in self.refine_flags

    @property
    def refine_u(self) -> bool:
        return "U" in self.refine_flags

    @property
    def refine_occupancy(self) -> bool:
        return "F" in self.refine_flags

    @property
    def refine_moment(self) -> bool:
        return "M" in self.refine_flags


@dataclass(frozen=True)
class Gsas2Phase:
    """One phase: its symmetry, its cell with the cell's own flag, its sites.

    ``kind`` is GSAS-II's ``General['Type']`` — ``nuclear``, ``magnetic``,
    ``macromolecular`` — read rather than inferred from the records present,
    because a magnetic phase's nuclear half parses perfectly.
    """

    name: str
    kind: str
    space_group: str
    cell: tuple[float, float, float, float, float, float]
    refine_cell: bool
    atoms: tuple[Gsas2Atom, ...] = ()
    volume: float | None = None
    pawley: bool = False
    #: the setting the file's own ``SGData['SGOps']`` describes, where the
    #: symbol leaves a choice and the operators settle it — ``'F d d d:2'`` for
    #: a phase whose ``SpGrp`` is the bare ``'F d d d'``.  ``None`` means there
    #: was nothing to settle (the symbol names its setting, or the tables hold
    #: only one) **or** that the operators matched no setting of it, which are
    #: different facts and are told apart by :func:`setting_alternatives` rather
    #: than by this field: a reader that conflated them would report a file with
    #: unreadable symmetry as one with none.  ``space_group`` stays the string
    #: the file wrote, because this model mirrors the file
    space_group_from_operators: str | None = None
    #: GSAS-II's own index for the phase, the ``p`` of a ``p:h:name`` variable
    number: int | None = None
    #: the file's ``General['magPhases']`` entry, verbatim, kept as evidence
    #: and **not** interpreted: GSAS-II's documentation does not describe the
    #: key, and guessing at it is how a reader comes to describe a model it
    #: has not read.  Ten of the 34 corpus projects carry one.  It is **not**
    #: evidence of magnetic scattering in the file (issue #606): on the five
    #: public projects checked that carry it (``gsas2_mn3o4_setting.gpx`` and
    #: four Magnetic-I/II tutorial files) the value is one of the project's
    #: own histogram names and the project holds no magnetic phase
    magnetic_partner: str | None = None
    #: the file's ``General['Isotope']``, atom type → the isotope chosen for it
    #: (``{'H': '2', 'Ni': 'Nat. Abund.'}``).  GSAS-II keeps the isotope here
    #: and not in the atom type — "dict of isotopes for each atom type", its
    #: data-object docs — so a site's scatterer is its type *and* this choice
    #: (issue #554)
    isotope: dict[str, str] = field(default_factory=dict)
    #: the order of the file's ``General['SH Texture']``.  Above 0 GSAS-II
    #: applies that texture in every histogram and reads no ``Pref.Ori.`` entry
    #: (``GSASIIstrMath.GetIntensityCorr``)
    harmonic_texture_order: int = 0

    @property
    def magnetic(self) -> bool:
        return self.kind.lower().startswith("magnetic")

    @property
    def resolved_space_group(self) -> str:
        """The symbol to build the phase under: the operators' setting if the
        file settled one, else the string it wrote."""
        return self.space_group_from_operators or self.space_group


@dataclass(frozen=True)
class Gsas2Histogram:
    """One ``PWDR`` item: the machine, the range fitted, and the background.

    ``terms`` are the instrument coefficients with their flags, which with
    :attr:`Gsas2Hap.size` and :attr:`Gsas2Hap.mustrain` are where a
    constant-wavelength protocol actually lives.
    """

    number: int
    name: str
    kind: str
    terms: tuple[Gsas2Term, ...] = ()
    #: the two-theta range the refinement used, which is not the range measured
    limits: tuple[float, float] | None = None
    #: the range the file was loaded with, kept because the pair is the evidence
    #: that a range was narrowed at all
    measured_limits: tuple[float, float] | None = None
    #: ranges masked **out** of the fit, from ``Limits[2:]``
    excluded_regions: tuple[tuple[float, float], ...] = ()
    background: Gsas2Background | None = None
    #: the refinable sample parameters, keyed by GSAS-II's own name
    sample: dict[str, Gsas2Value] = field(default_factory=dict)
    #: ``Debye-Scherrer`` or ``Bragg-Brentano``
    geometry: str = ""
    gonio_radius: float | None = None
    temperature: float | None = None
    n_points: int | None = None

    def by_name(self) -> dict[str, Gsas2Term]:
        """The instrument coefficients keyed by GSAS-II's own name for them."""
        return {t.name: t for t in self.terms}

    @property
    def constant_wavelength(self) -> bool:
        return self.kind in CW_TYPES

    @property
    def wavelengths(self) -> tuple[float, ...]:
        """The emission lines this histogram states, primary first.

        A single ``Lam`` or the ``Lam1``/``Lam2`` pair of a laboratory tube;
        empty for a histogram that states neither, which is every
        time-of-flight one.
        """
        named = self.by_name()
        if "Lam" in named:
            return (named["Lam"].value,)
        pair = tuple(named[k].value for k in ("Lam1", "Lam2") if k in named)
        return pair


@dataclass(frozen=True)
class Gsas2Broadening:
    """A ``Size`` or ``Mustrain`` row: the model, its numbers and its flags.

    ``kind`` is GSAS-II's own (``isotropic``, ``uniaxial``, ``generalized``);
    ``values`` are the direct numbers with their flags and ``terms`` the
    hkl-dependent coefficients a generalized model carries.  The format writes
    **both** rows whatever the model, so ``terms`` on an isotropic row is the
    unused default rather than a second opinion: read ``kind`` first.  Sizes are
    in µm and microstrains in units of 1e-6, which is the format's convention
    and not converted here.
    """

    kind: str
    values: tuple[Gsas2Value, ...] = ()
    axis: tuple[int, int, int] = (0, 0, 1)
    terms: tuple[Gsas2Value, ...] = ()


@dataclass(frozen=True)
class Gsas2Texture:
    """A ``Pref.Ori.`` entry of kind ``SH``: a spherical-harmonics texture.

    ``coefficients`` are keyed by GSAS-II's own names (``C(4,0)``) and hold its
    numbers, in its normalisation and for its sample angle.
    :func:`to_structure` converts them.  ``refined`` is the one flag GSAS-II
    keeps for all of them.  An order below 2 carries no term.
    """

    order: int
    coefficients: dict[str, float] = field(default_factory=dict)
    refined: bool = False


@dataclass(frozen=True)
class Gsas2Hap:
    """What one phase did in one histogram.

    The sample broadening and the preferred orientation are refined per
    phase-and-histogram pair, so they are here rather than on either side.
    """

    phase: str
    histogram: str
    scale: Gsas2Value | None = None
    size: Gsas2Broadening | None = None
    mustrain: Gsas2Broadening | None = None
    hstrain: tuple[Gsas2Value, ...] = ()
    #: ``(model, value, refined, axis)`` of a March-Dollase entry, whose model
    #: is ``MD``: rietx's r and its axis, unchanged.  An ``SH`` entry is
    #: :attr:`texture` instead, and this is ``None``
    preferred_orientation: tuple[str, float, bool, tuple[int, int, int]] | None = None
    texture: Gsas2Texture | None = None
    #: the powder extinction coefficient, a squared block size in µm² as
    #: ``Phase.extinction`` is
    extinction: Gsas2Value | None = None
    #: whether this pair's intensities were extracted rather than calculated
    lebail: bool = False
    used: bool = True


@dataclass(frozen=True)
class Gsas2Constraint:
    """One row of the ``Constraints`` item, with its variables resolved.

    ``kind`` is the format's own letter: ``e`` a set of equivalent variables,
    ``c`` a constraint equation summing to :attr:`value`, ``h`` a variable held,
    ``f`` a new variable defined as the sum.  ``terms`` are
    ``(multiplier, name)`` pairs where the name is GSAS-II's ``p:h:var:at``
    spelling, resolved from the random-number ids the file stores.
    """

    kind: str
    group: str
    terms: tuple[tuple[float, str], ...]
    value: float | str | None = None
    vary: bool | None = None

    @property
    def is_equivalence(self) -> bool:
        """An ``e`` row, which is the one shape ``tie_equal`` reproduces."""
        return self.kind == "e"

    def __str__(self) -> str:
        body = " + ".join(f"{m:g}·{n}" for m, n in self.terms)
        if self.kind == "h":
            return f"hold {body}"
        if self.kind == "c":
            return f"{body} = {self.value}"
        if self.kind == "f":
            return f"new variable = {body}"
        return f"equivalent: {body}"


@dataclass(frozen=True)
class Gsas2SequentialEquation:
    """One equation GSAS-II stored to fit to its sequential results table.

    GSAS-II fits it after a sequential refinement, to one column of the table,
    and keeps it in the project's ``SeqParFitEqList`` (WP-2106).  Read here into
    the input of :func:`rietx.fit_trajectory`: :attr:`expression` is
    :attr:`text` written in rietx's expression grammar, :attr:`variables` the
    labels it fits with their stored values and flags, and :attr:`bindings`
    the table column each other label reads.  Every rewrite between the two
    spellings is in :attr:`rewrites` (:data:`GSAS2_EXPRESSION_REWRITES`).

    GSAS-II fits every equation of one item's list in one least squares, keyed
    by each variable's name (:attr:`names`), so a name two equations fit is one
    variable there.  Each equation is read on its own all the same, since
    :func:`rietx.fit_trajectory` fits one; :attr:`shared` names the labels where
    that changes the answer, and the read reports it.

    An equation the grammar cannot carry has :attr:`expression` ``None`` and
    :attr:`refused` naming why, and the read reports it.  :attr:`dependent` is
    the column fitted, as GSAS-II names it.  Where that column is one of
    GSAS-II's pseudo-variables, :attr:`dependent_text` is its own expression,
    :attr:`dependent_expression` the same in the grammar and
    :attr:`dependent_bindings` the columns it reads.
    """

    #: the tree item it was stored in: ``Sequential results`` or
    #: ``Sequential peak fit results``
    source: str
    text: str
    expression: str | None
    variables: dict[str, Parameter] = field(default_factory=dict)
    #: the name GSAS-II keys each of :attr:`variables` by, label to name
    names: dict[str, str] = field(default_factory=dict)
    #: the labels of :attr:`variables` whose name another equation stored in
    #: the same item also holds, where one of them fits it: GSAS-II keys them
    #: as one variable
    shared: tuple[str, ...] = ()
    bindings: dict[str, str] = field(default_factory=dict)
    dependent: str | None = None
    dependent_text: str | None = None
    dependent_expression: str | None = None
    dependent_bindings: dict[str, str] = field(default_factory=dict)
    rewrites: tuple[str, ...] = ()
    refused: str | None = None


@dataclass(frozen=True)
class Gsas2Model:
    """What a ``.gpx`` states.

    Deliberately not a :class:`~rietx.schemas.Structure` yet — the file states a
    whole project, and which phase a caller wants is the caller's question.  A
    value the file omits arrives as ``None`` rather than as a default, because a
    default reads as an answer (WP-1076): ``n_variables`` really is absent from
    some files' ``Rvals``.
    """

    phases: tuple[Gsas2Phase, ...] = ()
    histograms: tuple[Gsas2Histogram, ...] = ()
    #: keyed ``(phase name, histogram name)``, GSAS-II's own keys
    hap: dict[tuple[str, str], Gsas2Hap] = field(default_factory=dict)
    constraints: tuple[Gsas2Constraint, ...] = ()
    #: the variables the last refinement actually refined, in GSAS-II's own
    #: ``p:h:var:at`` spelling — the protocol, stated by the file itself
    vary_list: tuple[str, ...] = ()
    #: standard uncertainties, ordered to match :attr:`vary_list`
    esds: tuple[float, ...] = ()
    rwp: float | None = None
    #: GSAS-II's ``GOF``, which is the **square root** of reduced χ² (measured:
    #: it matches ``sqrt(chisq / (Nobs - Nvars))`` to six figures on all six
    #: corpus files stating the four numbers)
    gof: float | None = None
    #: GSAS-II's ``chisq``, which is Σw(Io−Ic)² and not a reduced χ²
    chi2: float | None = None
    n_observations: int | None = None
    n_variables: int | None = None
    converged: bool | None = None
    #: the GSAS-II revision that last wrote the file, from ``Controls``
    version: str | None = None
    #: where GSAS-II last saved it, which is not where it is now
    saved_as: str | None = None
    path: str | None = None
    #: the equations stored to fit to a sequential results table (WP-2106)
    sequential_equations: tuple[Gsas2SequentialEquation, ...] = ()
    #: One line per thing the **read** could not carry across, in this package's
    #: words, kept on the model whether or not a ``diagnostics=`` list was passed
    unsupported: tuple[str, ...] = ()

    def histogram(self, name: str | int | None = None) -> Gsas2Histogram:
        """One histogram by name or number, or the only one there is.

        Raises rather than picking when a file carries several and the caller
        named none: which histogram's wavelength is "the" wavelength is not a
        question this reader may answer for someone.
        """
        if name is not None:
            for h in self.histograms:
                if name in (h.name, h.number):
                    return h
            have = ", ".join(f"{h.number}:{h.name!r}" for h in self.histograms)
            raise Gsas2GpxError(
                f"{self.path or '<model>'}: no histogram {name!r} — this file "
                f"carries {have or 'none'}")
        if len(self.histograms) == 1:
            return self.histograms[0]
        if not self.histograms:
            raise Gsas2GpxError(
                f"{self.path or '<model>'}: states no powder histograms — "
                f"there is no wavelength, no range and no profile to read.  "
                f"The phases are on `model.phases`")
        have = ", ".join(f"{h.number}:{h.name!r}" for h in self.histograms)
        raise Gsas2GpxError(
            f"{self.path or '<model>'}: {len(self.histograms)} histograms "
            f"({have}) and none named — pass histogram=<name or number>")

    def phase(self, name: str | int | None = None) -> Gsas2Phase:
        """One phase by name or number, or the only one there is."""
        if name is not None:
            for p in self.phases:
                if name in (p.name, p.number):
                    return p
            have = ", ".join(f"{p.number}:{p.name!r}" for p in self.phases)
            raise Gsas2GpxError(
                f"{self.path or '<model>'}: no phase {name!r} — this file "
                f"carries {have or 'none'}")
        if len(self.phases) == 1:
            return self.phases[0]
        if not self.phases:
            raise Gsas2GpxError(
                f"{self.path or '<model>'}: states no phases")
        have = ", ".join(f"{p.number}:{p.name!r}" for p in self.phases)
        raise Gsas2GpxError(
            f"{self.path or '<model>'}: {len(self.phases)} phases ({have}) and "
            f"none named — pass phase=<name or number>")


# --------------------------------------------------------------------------
# reading


def _float(value: Any) -> float | None:
    """A stored number as a plain float, or ``None`` where it is not one."""
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _flag(value: Any) -> bool:
    """GSAS-II's refine flag: ``True``, ``False`` or ``0`` for "cannot be"."""
    return bool(value)


def _sequence(value: Any) -> tuple:
    """A stored list or array as a tuple, and ``None`` as an empty one.

    Written out rather than spelled ``value or ()`` because half of these come
    back as numpy arrays, whose truth value raises rather than answering.
    """
    if value is None:
        return ()
    try:
        return tuple(value)
    except TypeError:
        return ()


def _value(entry: Any) -> Gsas2Value | None:
    """A ``[value, flag]`` pair, which is how a sample parameter is stored."""
    if not isinstance(entry, (list, tuple)) or not entry:
        return None
    number = _float(entry[0])
    if number is None:
        return None
    return Gsas2Value(number, _flag(entry[1]) if len(entry) > 1 else False)


def _term(name: str, entry: Any) -> Gsas2Term | None:
    """An instrument coefficient's ``[initial, value, flag]`` triple.

    A two-element entry is one the format declares unrefinable (``Source`` is
    a string pair), and one whose value is not a number is skipped rather than
    coerced — ``Type`` states the histogram kind and is read from there.
    """
    if not isinstance(entry, (list, tuple)) or len(entry) < 2:
        return None
    initial, value = _float(entry[0]), _float(entry[1])
    if value is None:
        return None
    factor = centidegree_factor(name)
    degrees = None if factor is None else value / factor
    return Gsas2Term(
        name=name, value=value,
        initial=initial if initial is not None else value,
        refined=_flag(entry[2]) if len(entry) > 2 else False,
        degrees=degrees)


def _pair(entry: Any) -> tuple[float, float] | None:
    """A two-element numeric range, however the file spells the container."""
    if not isinstance(entry, (list, tuple)) or len(entry) < 2:
        return None
    low, high = _float(entry[0]), _float(entry[1])
    if low is None or high is None:
        return None
    return (low, high)


def _background(entry: Any) -> Gsas2Background | None:
    """``[[function, flag, n, *coefficients], {debye and peak terms}]``."""
    if not isinstance(entry, (list, tuple)) or not entry:
        return None
    head = entry[0]
    if not isinstance(head, (list, tuple)) or len(head) < 3:
        return None
    coefficients = tuple(
        c for c in (_float(v) for v in head[3:]) if c is not None)
    extra = entry[1] if len(entry) > 1 and isinstance(entry[1], dict) else {}
    return Gsas2Background(
        function=str(head[0]), refined=_flag(head[1]),
        coefficients=coefficients,
        n_debye=int(extra.get("nDebye", 0) or 0),
        n_peaks=int(extra.get("nPeaks", 0) or 0))


def _broadening(entry: Any) -> Gsas2Broadening | None:
    """``[kind, values, flags, axis, coefficients, coefficient flags]``."""
    if not isinstance(entry, (list, tuple)) or len(entry) < 3:
        return None
    values = tuple(
        Gsas2Value(v, _flag(f))
        for v, f in zip((_float(x) for x in entry[1]), entry[2])
        if v is not None)
    axis = (0, 0, 1)
    if len(entry) > 3 and isinstance(entry[3], (list, tuple)) and len(entry[3]) == 3:
        axis = tuple(int(v) for v in entry[3])  # type: ignore[assignment]
    terms: tuple[Gsas2Value, ...] = ()
    if len(entry) > 5 and isinstance(entry[4], (list, tuple)):
        terms = tuple(
            Gsas2Value(v, _flag(f))
            for v, f in zip((_float(x) for x in entry[4]), entry[5])
            if v is not None)
    return Gsas2Broadening(kind=str(entry[0]), values=values, axis=axis,
                           terms=terms)


def _atom(row: list, pointers: tuple[int, int, int, int]) -> Gsas2Atom | None:
    """One atom record, read through the phase's own ``AtomPtrs``.

    The pointers are the format's way of saying where the columns are — a
    macromolecular phase carries three more of them before the label, and a
    magnetic one three moment columns after the occupancy — so every field is
    read relative to them rather than from a fixed index.
    """
    cx, ct, cs, cia = pointers
    if len(row) <= max(cx + 3, cs + 1, cia + 1):
        return None
    coords = [_float(row[cx + i]) for i in range(3)]
    if any(c is None for c in coords):
        return None
    uij = tuple(
        v for v in (_float(row[cia + 2 + i]) for i in range(6)) if v is not None
    ) if len(row) > cia + 7 else ()
    return Gsas2Atom(
        label=str(row[ct - 1]), species=str(row[ct]),
        refine_flags=str(row[ct + 1]).strip(),
        x=coords[0], y=coords[1], z=coords[2],  # type: ignore[arg-type]
        occupancy=_float(row[cx + 3]) or 0.0,
        site_symmetry=str(row[cs]), multiplicity=int(_float(row[cs + 1]) or 0),
        adp=str(row[cia]), uiso=_float(row[cia + 1]), uij=uij)


def _sgdata_operators(sgdata: dict) -> list[tuple] | None:
    """The full operator set an ``SGData`` block states, as comparison keys.

    GSAS-II stores the group in three pieces — ``SGOps`` the coset
    representatives, ``SGCen`` the centring vectors, ``SGInv`` whether the
    inversion is present — so the group is their product, and expanding it here
    is what makes it comparable with a tabulated setting.  ``None`` when the
    block states no operators at all, or states them in a shape this cannot
    read; the caller then has only the symbol, which is the case the report
    exists for.

    Validated on all 46 phases of the public tutorial corpus: every one
    reproduces a tabulated setting exactly, 42 the one its symbol names and 4
    the other one (WP-1118).
    """
    from ...crystallography.symmetry import operator_key

    try:
        ops = list(sgdata["SGOps"])
    except (KeyError, TypeError):
        return None
    if not ops:
        return None
    try:
        centring = list(sgdata.get("SGCen", [(0.0, 0.0, 0.0)])) or [(0.0, 0.0, 0.0)]
    except TypeError:
        return None
    signs = (1.0, -1.0) if sgdata.get("SGInv") else (1.0,)
    keys: set[tuple] = set()
    try:
        for rotation, translation in ops:
            rot = np.asarray(rotation, dtype=np.float64)
            tran = np.asarray(translation, dtype=np.float64)
            if rot.shape != (3, 3) or tran.shape != (3,):
                return None
            for centre in centring:
                shift = np.asarray(centre, dtype=np.float64)
                if shift.shape != (3,):
                    return None
                for sign in signs:
                    keys.add(operator_key(sign * rot, sign * tran + shift))
    except (TypeError, ValueError):
        return None
    return sorted(keys)


def _phase(name: str, data: dict) -> Gsas2Phase:
    """One entry of the ``Phases`` item."""
    general = data.get("General", {}) if isinstance(data, dict) else {}
    cell_row = general.get("Cell", [])
    numbers = [_float(v) for v in cell_row[1:7]] if len(cell_row) >= 7 else []
    if len(numbers) != 6 or any(v is None for v in numbers):
        raise Gsas2GpxError(
            f"phase {name!r} states no readable cell — its General['Cell'] is "
            f"{cell_row!r}")
    pointers = tuple(int(v) for v in general.get("AtomPtrs", (3, 1, 7, 9)))
    if len(pointers) != 4:
        raise Gsas2GpxError(
            f"phase {name!r} states {len(pointers)} atom column pointers "
            f"rather than the four the format defines, so its atom records "
            f"cannot be read by column")
    atoms = tuple(
        a for a in (_atom(row, pointers)  # type: ignore[arg-type]
                    for row in data.get("Atoms", []) if isinstance(row, list))
        if a is not None)
    # absent is "none chosen" (natural abundance); present and not a dict is
    # a file this reader cannot tell from that, so it is not read as one
    isotope = general.get("Isotope", {})
    if not isinstance(isotope, dict):
        raise Gsas2GpxError(
            f"phase {name!r} states General['Isotope'] as "
            f"{type(isotope).__name__} {isotope!r} rather than the dict of "
            f"isotopes per atom type GSAS-II writes, so which isotope each "
            f"type chose cannot be read; it is not taken as natural abundance")
    from ...crystallography.symmetry import setting_from_operators

    sgdata = general.get("SGData", {})
    sgdata = sgdata if isinstance(sgdata, dict) else {}
    symbol = str(sgdata.get("SpGrp", "")).strip()
    stated = _sgdata_operators(sgdata)
    from_operators = None
    if symbol and stated is not None:
        try:
            from_operators = setting_from_operators(symbol, stated)
        except ValueError:
            # an unresolvable symbol is `to_structure`'s refusal to make, with
            # the file's name on it; reading the operators must not pre-empt it
            from_operators = None
    return Gsas2Phase(
        name=str(general.get("Name", name)),
        kind=str(general.get("Type", "")),
        space_group=symbol,
        space_group_from_operators=from_operators,
        cell=tuple(numbers),  # type: ignore[arg-type]
        refine_cell=_flag(cell_row[0]) if cell_row else False,
        atoms=atoms,
        volume=_float(cell_row[7]) if len(cell_row) > 7 else None,
        pawley=bool(general.get("doPawley", False)),
        number=data.get("pId") if isinstance(data.get("pId"), int) else None,
        magnetic_partner=(str(data["magPhases"])
                          if data.get("magPhases") else None),
        isotope={str(k): str(v) for k, v in isotope.items()},
        harmonic_texture_order=_texture_order(general.get("SH Texture")))


def _texture_order(entry: Any) -> int:
    order = _float(entry.get("Order")) if isinstance(entry, dict) else None
    return int(order) if order else 0


#: The sample parameters GSAS-II stores as ``[value, flag]``, which is the set a
#: protocol is read from.  The rest of that dict is the run's description —
#: goniometer angles, the sample's materials, free-text names — and is not a
#: refinable quantity, so it is not collected here.
SAMPLE_PARAMETERS: tuple[str, ...] = (
    "Scale", "Absorption", "DisplaceX", "DisplaceY", "Shift", "Transparency",
    "SurfRoughA", "SurfRoughB", "Layer Disp",
)


@dataclass(frozen=True)
class Gsas2Arrays:
    """One ``PWDR`` item's stored arrays, as the file holds them.

    GSAS-II stores six arrays per powder histogram (``objvarorg.rst``,
    § Powder Diffraction Tree Items, ``data[1]``): the abscissa, the observed
    intensity, the least-squares **weight** w = 1/σ², the calculated pattern,
    the background and the difference.  The first three are the measurement;
    the calculated one is GSAS-II's own last answer, which is what makes the
    weight's scale checkable against the project's stored Rwp before any fit
    uses it (WP-1943).

    A ``numpy.ma`` mask, where the file carries one, is GSAS-II's record of the
    points its *protocol* excluded (limits and excluded regions), so it is not
    kept here: the project's ranges are on :class:`Gsas2Histogram`, and a
    pattern is the measurement, never a protocol (root ``CLAUDE.md``, Project).
    """

    x: np.ndarray
    y: np.ndarray
    w: np.ndarray
    calc: np.ndarray | None = None


def histogram_arrays(payload: Any) -> Gsas2Arrays | None:
    """The stored arrays of one ``PWDR`` item's payload, or ``None``.

    **The one histogram read**: :func:`read_gsas2_gpx` takes its point count
    from here and the ``.gpx`` pattern reader (:mod:`rietx.io.formats.gpx`)
    its x, y and w, so the two cannot come to disagree about which array is
    which.  ``None`` means the payload does not hold three non-empty numeric
    arrays of one size (each read flat), which a caller reports in its own
    words; the point count then falls back to the stored abscissa's length
    (:func:`_stored_points`), the same array 0.  ``calc`` is ``None`` where the
    fourth array is absent, unreadable or of another size, and never refuses
    the histogram.
    """
    arrays = payload[1] if isinstance(payload, (list, tuple)) and len(payload) > 1 else None
    if not isinstance(arrays, (list, tuple, np.ndarray)) or len(arrays) < 3:
        return None
    try:
        x, y, w = (np.ma.getdata(arrays[i]).astype(np.float64).ravel() for i in range(3))
    except (TypeError, ValueError):
        return None
    if not (x.size == y.size == w.size) or x.size == 0:
        return None
    # ``calc`` is GSAS-II's last answer, not the measurement, so it is
    # converted on its own: an unreadable one costs only itself, never the
    # histogram (review of #1482)
    calc = None
    if len(arrays) > 3:
        try:
            calc = np.ma.getdata(arrays[3]).astype(np.float64).ravel()
        except (TypeError, ValueError):
            calc = None
    if calc is not None and calc.size != x.size:
        calc = None
    return Gsas2Arrays(x=x, y=y, w=w, calc=calc)


def _stored_points(payload: Any) -> int | None:
    """The length of a ``PWDR`` payload's stored abscissa, read without the
    other arrays, or ``None`` where it has none.

    :func:`histogram_arrays` refuses a histogram whose y or w differ in size
    from x, which is right for a pattern read; the project model's point count
    is the abscissa's own and stays readable then (review of #1482).
    """
    arrays = payload[1] if isinstance(payload, (list, tuple)) and len(payload) > 1 else None
    try:
        return int(len(arrays[0]))
    except (TypeError, IndexError, KeyError):
        return None


def powder_items(path: str | Path) -> list[tuple[str, Any, dict[str, Any]]]:
    """Every ``PWDR`` item of a ``.gpx`` as ``(label, payload, children)``, in
    file order — the order a pattern reader's ``scan=`` counts in.

    Read through the same allow-listed unpickler as :func:`read_gsas2_gpx`, so
    opening a ``.gpx`` as a *pattern* crosses the same trust boundary
    (:data:`ALLOWED_GLOBALS`) and refuses the same names.
    """
    out = []
    for item in _read_tree(Path(path)):
        headed = _labelled(item)
        if headed is None or item_kind(headed[0]) != "PWDR":
            continue
        children = {str(c[0]): c[1] for c in item[1:]
                    if isinstance(c, (list, tuple)) and len(c) == 2}
        out.append((headed[0], headed[1], children))
    return out


#: The tree-item labels a ``.gpx`` head carries, as bytes.  Every corpus file's
#: first 4 kB holds at least one: 33 of 34 open on ``Notebook`` and the
#: thirty-fourth on ``Phases``.  They are matched as bytes because the file is
#: one, and pickled strings carry a length prefix rather than a quote, so a
#: decoded head would only add a way to lose a byte.
GPX_LABELS = (b"Notebook", b"Controls", b"Covariance", b"Constraints",
              b"Restraints", b"Rigid bodies", b"Phases", b"PWDR ")


def looks_gpx(raw: bytes) -> bool:
    """A ``.gpx`` head: a pickle whose first item is a labelled tree item.

    Two tests, because neither alone is safe.  The stream has to **open as a
    pickle**: either the protocol-2 header byte, or the list opcode that a tree
    item starts with directly.  And one of GSAS-II's own top-level labels has to
    appear in the head.  A file passing both is not plausibly anything else; a
    file passing only the first is any pickle at all, which is exactly what this
    reader must not open on the strength of a suffix.

    **The header byte is not enough on its own, and that is measured**: 11 of
    the 34 tutorial projects carry no protocol header at all, so a sniff written
    to the protocol-2 magic alone would have declined a third of them.

    One test for both registries — the project reader's and the pattern
    reader's — taking the bounded head each already read.
    """
    return raw[:1] in (b"\x80", b"]") and any(k in raw for k in GPX_LABELS)


def _histogram(label: str, payload: Any, children: dict[str, Any]) -> Gsas2Histogram:
    """One ``PWDR`` item and its children."""
    data = payload[0] if isinstance(payload, (list, tuple)) and payload else {}
    arrays = histogram_arrays(payload)
    instrument = children.get("Instrument Parameters", [{}])
    values = instrument[0] if isinstance(instrument, (list, tuple)) and instrument else {}
    kind = ""
    if isinstance(values, dict) and isinstance(values.get("Type"), (list, tuple)):
        kind = str(values["Type"][0]).strip()
    terms = tuple(
        t for t in (_term(name, entry) for name, entry in values.items()
                    if name != "Type")
        if t is not None) if isinstance(values, dict) else ()

    limits = children.get("Limits", [])
    measured = _pair(limits[0]) if isinstance(limits, (list, tuple)) and limits else None
    used = _pair(limits[1]) if isinstance(limits, (list, tuple)) and len(limits) > 1 else None
    excluded = tuple(
        p for p in (_pair(row) for row in (limits[2:] if isinstance(limits, (list, tuple)) else []))
        if p is not None)

    sample = children.get("Sample Parameters", {})
    sample = sample if isinstance(sample, dict) else {}
    collected = {}
    for name in SAMPLE_PARAMETERS:
        entry = _value(sample.get(name))
        if entry is not None:
            collected[name] = entry

    n_points = _stored_points(payload) if arrays is None else int(arrays.x.size)

    return Gsas2Histogram(
        number=int(data.get("hId", -1)) if isinstance(data, dict) else -1,
        name=label, kind=kind, terms=terms,
        limits=used, measured_limits=measured, excluded_regions=excluded,
        background=_background(children.get("Background")),
        sample=collected,
        geometry=str(sample.get("Type", "")),
        gonio_radius=_float(sample.get("Gonio. radius")),
        temperature=_float(sample.get("Temperature")),
        n_points=n_points)


def _hap(phase: str, histogram: str, data: dict) -> Gsas2Hap:
    """One phase-and-histogram entry, from a phase's ``Histograms`` dict."""
    # [kind, MD ratio, flag, MD axis, SH order, {C(l,n): value}, penalty hkls,
    # penalty tolerance]; one flag serves either kind (GSASIIstrIO, 5.8.4).
    prefo = data.get("Pref.Ori.")
    preferred = None
    texture = None
    if isinstance(prefo, (list, tuple)) and len(prefo) >= 4:
        if str(prefo[0]) == "SH":
            order = prefo[4] if len(prefo) > 4 else 0
            terms = prefo[5] if len(prefo) > 5 and isinstance(prefo[5], dict) else {}
            texture = Gsas2Texture(
                # a numpy integer is no ``int``, so read it as a number
                order=int(o) if (o := _float(order)) is not None else 0,
                coefficients={str(k): f for k, v in terms.items()
                              if (f := _float(v)) is not None},
                refined=_flag(prefo[2]))
        else:
            axis = prefo[3] if isinstance(prefo[3], (list, tuple)) else (0, 0, 1)
            preferred = (str(prefo[0]), _float(prefo[1]) or 1.0, _flag(prefo[2]),
                         tuple(int(v) for v in axis))
    hstrain: tuple[Gsas2Value, ...] = ()
    row = data.get("HStrain")
    if isinstance(row, (list, tuple)) and len(row) >= 2:
        hstrain = tuple(
            Gsas2Value(v, _flag(f))
            for v, f in zip((_float(x) for x in row[0]), row[1])
            if v is not None)
    return Gsas2Hap(
        phase=phase, histogram=histogram,
        scale=_value(data.get("Scale")),
        size=_broadening(data.get("Size")),
        mustrain=_broadening(data.get("Mustrain")),
        hstrain=hstrain,
        preferred_orientation=preferred,  # type: ignore[arg-type]
        texture=texture,
        extinction=_value(data.get("Extinction")),
        lebail=bool(data.get("LeBail", False)),
        used=bool(data.get("Use", True)))


def _variable_name(ref: Any, phases: dict[int, str], histograms: dict[int, int],
                   atoms: dict[int, tuple[str, int]]) -> str:
    """A ``G2VarObj`` stand-in as GSAS-II's own ``p:h:var:at`` spelling.

    The stored ids are random numbers rather than indices, which is what makes
    them survive a phase being renamed or reordered, so each is looked up in the
    project's own tables.  An id the file does not define is printed as ``?``
    rather than dropped: a constraint naming something this reader could not
    find is exactly the thing a caller must see.
    """
    if isinstance(ref, str):
        return ref
    if not isinstance(ref, Gsas2Object):
        return str(ref)
    phase = getattr(ref, "phase", None)
    histogram = getattr(ref, "histogram", None)
    atom = getattr(ref, "atom", None)
    name = str(getattr(ref, "name", "?"))

    def _look(value, table):
        if value is None:
            return ""
        if value == "*":
            return "*"
        found = table.get(value)
        return "?" if found is None else str(found)

    spelled = f"{_look(phase, phases)}:{_look(histogram, histograms)}:{name}"
    if atom is not None:
        label = atoms.get(atom) if not isinstance(atom, str) else None
        if isinstance(atom, str):
            spelled += f":{atom}"
        elif label is None:
            spelled += ":?"
        else:
            spelled += f":{label[1]}"
    return spelled


def _constraints(payload: Any, phases: dict[int, str], histograms: dict[int, int],
                 atoms: dict[int, tuple[str, int]]) -> tuple[Gsas2Constraint, ...]:
    """The ``Constraints`` item, resolved into readable variable names.

    The format is ``[[mult, var], …, fixed value, vary flag, type letter]``, one
    row per constraint, grouped by what the variables belong to.  The keys
    beginning with an underscore are the sequential-fit modes, which are about
    how a *run* applies these rows rather than about the rows, so they are not
    constraints and are skipped here.
    """
    if not isinstance(payload, dict):
        return ()
    rows: list[Gsas2Constraint] = []
    for group, entries in payload.items():
        if group.startswith("_") or not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, (list, tuple)) or len(entry) < 4:
                continue
            kind = str(entry[-1])
            terms = tuple(
                (_float(pair[0]) or 0.0,
                 _variable_name(pair[1], phases, histograms, atoms))
                for pair in entry[:-3]
                if isinstance(pair, (list, tuple)) and len(pair) == 2)
            value = entry[-3]
            rows.append(Gsas2Constraint(
                kind=kind, group=str(group), terms=terms,
                value=value if isinstance(value, str) else _float(value),
                vary=None if entry[-2] is None else bool(entry[-2])))
    return tuple(rows)


# --------------------------------------------------------------------------
# the equations stored with a sequential fit (WP-2106)

#: The two tree items a stored sequential equation lives in.
_SEQUENTIAL_ITEMS = ("Sequential results", "Sequential peak fit results")

#: How each GSAS-II spelling a stored equation may use is written in rietx's
#: expression grammar, and why.  An equation is python syntax read with
#: :mod:`ast`, which parses and runs nothing, and printed back in the grammar;
#: a function or operator not here is refused by name, never guessed: the
#: walk in :func:`lower_gsas2_expression` reads this table and nothing else.
#: The degree functions are recorded in ``docs/practice.md`` § Angles:
#: GSAS-II's expressions read ``sin``, ``cos`` and ``tan`` in degrees, beside
#: ``sind``, ``cosd`` and ``tand``.
GSAS2_EXPRESSION_REWRITES: dict[str, tuple[str, str]] = {
    "a**b": ("a^b", "python's power; a chain is grouped as python groups it, "
                    "right to left, with the parentheses the grammar asks for"),
    "sind(u)": ("sin(pi*u/180)", "the sine of an angle in degrees"),
    "cosd(u)": ("cos(pi*u/180)", "the cosine of an angle in degrees"),
    "tand(u)": ("tan(pi*u/180)", "the tangent of an angle in degrees"),
    "sin(u)": ("sin(pi*u/180)", "GSAS-II's sine reads degrees too"),
    "cos(u)": ("cos(pi*u/180)", "GSAS-II's cosine reads degrees too"),
    "tan(u)": ("tan(pi*u/180)", "GSAS-II's tangent reads degrees too"),
    "exp(u)": ("exp(u)", "unchanged"),
    "log(u)": ("log(u)", "unchanged: the natural logarithm in both"),
    "sqrt(u)": ("sqrt(u)", "unchanged"),
    "pi()": ("pi", "GSAS-II's pi is a function, so a working equation calls it; "
                   "a bare pi is no name there"),
}

#: python's arithmetic operators, each the grammar's own; ``**`` is the one
#: :data:`GSAS2_EXPRESSION_REWRITES` names, the rest are spelt alike
_PYTHON_OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "^"}


def _functions() -> dict[str, tuple[str, bool]]:
    """Each GSAS-II function the table carries: its grammar name, and whether
    its argument is converted from degrees."""
    out: dict[str, tuple[str, bool]] = {}
    for spelled, (written, _) in GSAS2_EXPRESSION_REWRITES.items():
        if spelled.endswith("(u)"):
            name, target = spelled[:-3], written.split("(", 1)[0]
            out[name] = (target, written == f"{target}(pi*u/180)")
    return out


class _Unlowerable(Exception):
    """A stored expression the grammar cannot carry; the message says why."""


def _python_construct(node: ast.AST) -> str:
    """A python construct named for a refusal."""
    named = {ast.BitXor: "'^', which python reads as exclusive or",
             ast.Mod: "'%'", ast.FloorDiv: "'//'", ast.IfExp: "a conditional (x if c else y)",
             ast.Compare: "a comparison", ast.BoolOp: "'and'/'or'",
             ast.Attribute: "an attribute (such as np.exp)", ast.Subscript: "an index"}
    for kind, text in named.items():
        if isinstance(node, kind) or isinstance(getattr(node, "op", None), kind):
            return text
    return f"python's {type(node).__name__}"


def lower_gsas2_expression(text: str, names: set[str]) -> tuple[str, tuple[str, ...]]:
    """``text``, a GSAS-II expression, in rietx's expression grammar.

    ``names`` are the labels the equation binds: those it fits and those it
    reads from the table.  Returns the grammar's text and the rewrites made, one
    line each.  Raises :class:`ValueError` naming the first construct
    :data:`GSAS2_EXPRESSION_REWRITES` does not carry: an unknown function,
    python's ``^`` (exclusive or), a conditional, an attribute such as
    ``np.exp``, a name the equation does not bind, a label that is a reserved
    word of the grammar, or a text nested too deeply to read.
    """
    from ...params.expression import (
        RESERVED,
        BinOp,
        Call,
        Expression,
        Name,
        Neg,
        Num,
        to_text,
    )

    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError as exc:
        raise ValueError(f"it is not python syntax ({exc.msg})") from exc
    except (RecursionError, MemoryError):
        raise ValueError("it is nested too deeply to read") from None
    functions = _functions()
    rewrites: list[str] = []

    # The grammar's own tree is built and printed, so the text carries only
    # the parentheses its precedence needs and nests no deeper than python's.
    def walk(node: ast.AST):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            try:
                value = float(node.value)
            except OverflowError:
                raise _Unlowerable("it holds an integer too large for a float") from None
            if not math.isfinite(value):
                raise _Unlowerable(f"it holds the number {value!r}, which is not finite")
            return Num(value)
        if isinstance(node, ast.Name):
            if node.id in names:
                return Name(node.id)
            if f"{node.id}()" in GSAS2_EXPRESSION_REWRITES:
                raise _Unlowerable(f"it names {node.id!r} bare, where GSAS-II's {node.id} "
                                   f"is a function its equations call, {node.id}()")
            raise _Unlowerable(f"it names {node.id!r}, which it neither fits nor "
                               "reads from the table")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            arg = walk(node.operand)
            return Neg(arg) if isinstance(node.op, ast.USub) else arg
        if isinstance(node, ast.BinOp) and type(node.op) in _PYTHON_OPS:
            if isinstance(node.op, ast.Pow):
                rewrites.append("** → ^")
            return BinOp(_PYTHON_OPS[type(node.op)], walk(node.left), walk(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            raise _Unlowerable(f"it uses {_python_construct(node.func)}")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and not node.keywords and not node.args \
                and f"{node.func.id}()" in GSAS2_EXPRESSION_REWRITES:
            written = GSAS2_EXPRESSION_REWRITES[f"{node.func.id}()"][0]
            rewrites.append(f"{node.func.id}() → {written}")
            return Name(written)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and not node.keywords and len(node.args) == 1:
            func = node.func.id
            if f"{func}()" in GSAS2_EXPRESSION_REWRITES:
                raise _Unlowerable(f"it calls {func}() with an argument, which it takes none of")
            if func not in functions:
                raise _Unlowerable(f"it calls {func}(), which the rewrite table does not carry")
            target, degrees = functions[func]
            arg = walk(node.args[0])
            if degrees:
                rewrites.append(f"{func}(u) → {target}(pi*u/180)")
                arg = BinOp("/", BinOp("*", Name("pi"), arg), Num(180.0))
            return Call(target, (arg,))
        if isinstance(node, ast.Call):
            raise _Unlowerable("it calls a function with other than one plain argument")
        raise _Unlowerable(f"it uses {_python_construct(node)}")

    reserved = sorted(n for n in names if n in RESERVED)
    if reserved:
        raise ValueError(f"its label {reserved[0]!r} is a reserved word of rietx's "
                         "expression grammar; rename it in GSAS-II")
    try:
        lowered = Expression(to_text(walk(tree.body))).to_text()
    except _Unlowerable as exc:
        raise ValueError(str(exc)) from None
    except RecursionError:
        raise ValueError("it is nested too deeply to read") from None
    return lowered, tuple(dict.fromkeys(rewrites))


def _sequential_equation(source: str, stored: Any, pseudo: dict) -> Gsas2SequentialEquation:
    """One stored equation, lowered onto the grammar or refused by name."""
    from ...params.expression import Expression

    text = str(getattr(stored, "expression", "") or "")
    blank = Gsas2SequentialEquation(source=source, text=text, expression=None)
    if not isinstance(stored, ExpressionObj):
        return _refused(blank, f"it is a {type(stored).__name__}, not a stored expression")
    if getattr(stored, "distance_atoms", None) or getattr(stored, "distance_dict", None):
        return _refused(blank, "it is a distance or angle between atoms, which GSAS-II "
                               "computes from the structure")
    free = getattr(stored, "freeVars", None) or {}
    bindings = _bound_columns(stored)
    if not isinstance(free, dict) or bindings is None:
        return _refused(blank, "its variables are not stored as this reader knows them")
    variables: dict[str, Parameter] = {}
    names: dict[str, str] = {}
    for label, row in free.items():
        if not (isinstance(row, (list, tuple)) and len(row) == 3
                and isinstance(row[0], str) and _float(row[1]) is not None):
            return _refused(blank, f"its variable {label!r} is not stored as "
                                   "[name, value, refine flag]")
        if not math.isfinite(_float(row[1])):
            return _refused(blank, f"its variable {label!r} has the stored value "
                                   f"{_float(row[1])!r}, which is not finite")
        variables[str(label)] = Parameter(value=_float(row[1]), vary=bool(row[2]))
        names[str(label)] = str(row[0])
    dependent = getattr(stored, "depVar", None)
    found = {"variables": variables, "names": names, "bindings": bindings,
             "dependent": dependent if isinstance(dependent, str) else None}
    misread = _misread_labels(variables, names, bindings)
    if misread:
        return _refused(Gsas2SequentialEquation(source=source, text=text, expression=None,
                                                **found), misread)
    try:
        expression, rewrites = lower_gsas2_expression(text, set(variables) | set(bindings))
    except ValueError as exc:
        return _refused(Gsas2SequentialEquation(source=source, text=text, expression=None,
                                                **found), str(exc))
    used = Expression(expression).names
    idle = [label for label in variables if label not in used]
    if idle:
        return _refused(Gsas2SequentialEquation(source=source, text=text, expression=None,
                                                **found),
                        f"it stores the variable {idle[0]!r}, which its text does not use")
    if not isinstance(dependent, str):
        return _refused(Gsas2SequentialEquation(source=source, text=text, expression=None,
                                                **found),
                        "its dependent column is not stored as a name")
    out = Gsas2SequentialEquation(source=source, text=text, expression=expression,
                                  rewrites=rewrites, **found)
    pv = pseudo.get(dependent)
    if pv is None:
        return out
    pv_text = str(getattr(pv, "expression", "") or "")
    pv_bound = _bound_columns(pv)
    try:
        if getattr(pv, "distance_atoms", None) or getattr(pv, "distance_dict", None):
            raise ValueError("it is a distance or angle between atoms, which GSAS-II "
                             "computes from the structure")
        if pv_bound is None:
            raise ValueError("its variables are not stored as this reader knows them")
        if getattr(pv, "freeVars", None):
            raise ValueError("it fits variables of its own")
        pv_expression, pv_rewrites = lower_gsas2_expression(pv_text, set(pv_bound))
    except ValueError as exc:
        return _refused(Gsas2SequentialEquation(
            source=source, text=text, expression=None, dependent_text=pv_text,
            dependent_bindings=pv_bound or {}, **found),
            f"its dependent is the pseudo-variable {dependent!r}, and {exc}")
    return Gsas2SequentialEquation(
        source=source, text=text, expression=expression, dependent_text=pv_text,
        dependent_expression=pv_expression, dependent_bindings=pv_bound,
        rewrites=tuple(dict.fromkeys(rewrites + pv_rewrites)), **found)


def _bound_columns(stored: Any) -> dict[str, str] | None:
    """A stored expression's labels and the column each reads; ``None`` where
    they are not stored as a mapping of names."""
    bound = getattr(stored, "assgnVars", None) or {}
    if not isinstance(bound, dict) or not all(isinstance(v, str) for v in bound.values()):
        return None
    return {str(k): str(v) for k, v in bound.items()}


def _misread_labels(variables: dict[str, Parameter], names: dict[str, str],
                    bindings: dict[str, str]) -> str | None:
    """Why an equation's labels cannot be variables of their own, or ``None``.

    GSAS-II keys a variable by its name, so two labels of one fitted name are
    one variable, where :func:`rietx.fit_trajectory` would fit two.  Labels of
    a name the equation holds are constants either way."""
    both = sorted(set(variables) & set(bindings))
    if both:
        return f"its label {both[0]!r} is both a variable it fits and a column it reads"
    labels: dict[str, list[str]] = {}
    for label, name in names.items():
        labels.setdefault(name, []).append(label)
    for name, same in labels.items():
        if len(same) > 1 and any(variables[label].vary for label in same):
            return (f"its labels {' and '.join(map(repr, same))} are one variable, {name!r}, "
                    "which GSAS-II fits as one; write one label for it")
    return None


def _pseudo_columns(equation: Gsas2SequentialEquation, payload: dict) -> list[str]:
    """One line per label of ``equation`` whose column is a pseudo-variable,
    with that column's own equation: its values are GSAS-II's to compute."""
    pseudo = payload.get("SeqPseudoVars") or {}
    if equation.refused or not isinstance(pseudo, dict):
        return []
    lines = []
    for label, column in (*equation.bindings.items(), *equation.dependent_bindings.items()):
        if column in pseudo:
            text = str(getattr(pseudo[column], "expression", "") or "")
            reads = _bound_columns(pseudo[column]) or {}
            lines.append(
                f"the equation {equation.text!r} reads {label!r} from the pseudo-variable "
                f"{column!r}, which GSAS-II computes as {text!r}"
                + (f" ({', '.join(f'{k} is {v!r}' for k, v in reads.items())})" if reads else "")
                + f"; give {label!r} the computed values.")
    return lines


def _refused(equation: Gsas2SequentialEquation, why: str) -> Gsas2SequentialEquation:
    from dataclasses import replace

    return replace(equation, expression=None, refused=why)


def _sequential_equations(source: str, payload: Any) -> list[Gsas2SequentialEquation]:
    """Every equation one sequential item stores, in the order stored."""
    if not isinstance(payload, dict):
        return []
    stored = payload.get("SeqParFitEqList") or []
    pseudo = payload.get("SeqPseudoVars") or {}
    if not isinstance(stored, (list, tuple)):
        return []
    equations = [_sequential_equation(source, eq, pseudo if isinstance(pseudo, dict) else {})
                 for eq in stored]
    shared = _shared_names(equations)
    from dataclasses import replace

    return [replace(eq, shared=tuple(label for label, name in eq.names.items()
                                     if name in shared))
            if any(name in shared for name in eq.names.values()) else eq
            for eq in equations]


def _shared_names(equations: list[Gsas2SequentialEquation]) -> dict[str, list[str]]:
    """Each variable name more than one of ``equations`` fits, with the text of
    each that does.  GSAS-II fits every equation of one item's list in one least
    squares, keyed by the variable's name, so such a name is one variable there
    (WP-2106 review).  Only a name some equation varies is fitted at all, so a
    name every equation holds is not counted; a held copy of a varied name is
    (GSAS-II looks every label up by its name, so the copy takes the fitted
    value).  :func:`rietx.fit_trajectory` fits one equation."""
    texts: dict[str, list[str]] = {}
    varied: set[str] = set()
    for eq in equations:
        for name in dict.fromkeys(eq.names.values()):
            texts.setdefault(name, []).append(eq.text)
        varied.update(eq.names[label] for label, par in eq.variables.items()
                      if par.vary and label in eq.names)
    return {name: t for name, t in texts.items() if len(t) > 1 and name in varied}


def read_gsas2_gpx(path: str | Path, *,
                   diagnostics: list[Diagnostic] | None = None) -> Gsas2Model:
    """Read a GSAS-II ``.gpx`` project file.

    Parameters
    ----------
    path
        The ``.gpx`` project. The whole file is refused when it names a Python object
        outside the list rietx allows.
    diagnostics
        A list that gains a :class:`Diagnostic` for each thing in the project that rietx
        has no place for. ``None`` collects none.

    Notes
    -----
    Returns what the file states — phases with their refine flags, histograms
    with their instrument coefficients and ranges, the sample broadening each
    phase fitted in each histogram, the constraints, and the variable list the
    last refinement used.  Call :func:`to_structure` for a
    :class:`~rietx.schemas.Structure`; the instrument facts stay on the model,
    because a ``Structure`` cannot hold them and inventing fields for them would
    be the union-with-blanks that ``ProjectModel`` exists to avoid.

    ``diagnostics`` collects what the reader **could not carry across**, by
    name: an image, a single-crystal histogram, a time-of-flight profile whose
    coefficients this build does not name, restraints.  Nothing is dropped in
    silence.

    Raises :class:`Gsas2GpxError` naming the file and the reason — including for
    a global outside :data:`ALLOWED_GLOBALS`, which refuses the file entire
    rather than reading part of a project.
    """
    p = Path(path)
    items = _read_tree(p)

    phases: list[Gsas2Phase] = []
    histograms: list[Gsas2Histogram] = []
    hap: dict[tuple[str, str], Gsas2Hap] = {}
    hap_source: list[tuple[str, dict]] = []
    reported: list[str] = []
    #: the lines of ``reported`` that have a code of their own
    own: dict[str, Diagnostic] = {}
    constraints_payload: Any = None
    covariance: dict = {}
    equations: list[Gsas2SequentialEquation] = []
    controls: dict = {}

    for item in items:
        headed = _labelled(item)
        if headed is None:
            reported.append("a tree item this reader could not label")
            continue
        label, payload = headed
        children = {str(c[0]): c[1] for c in item[1:]
                    if isinstance(c, (list, tuple)) and len(c) == 2}
        kind = item_kind(label)
        stance, what = TREE_ITEM_STANCE.get(kind, (None, ""))

        if kind == "PWDR":
            histograms.append(_histogram(label, payload, children))
        elif kind == "Phases":
            for child_label, data in children.items():
                if isinstance(data, dict):
                    phase = _phase(child_label, data)
                    phases.append(phase)
                    for hist_label, entry in (data.get("Histograms") or {}).items():
                        if isinstance(entry, dict):
                            hap_source.append((phase.name, (hist_label, entry)))  # type: ignore[arg-type]
        elif kind == "Covariance":
            covariance = payload if isinstance(payload, dict) else {}
        elif kind == "Constraints":
            constraints_payload = payload
        elif kind == "Controls":
            controls = payload if isinstance(payload, dict) else {}
        elif kind == "Restraints":
            restraints = _restraint_counts(payload)
            if restraints:
                stated = f"the project states restraints ({'; '.join(restraints)})"
                line = f"{stated}. This reader does not carry their targets and weights."
                reported.append(line)
                own[line] = Diagnostic(
                    level="warning", code="GSAS2_GPX_RESTRAINT_NOT_CARRIED",
                    message=f"{p}: {stated}. None is applied.",
                    suggestion="Take each target and weight from GSAS-II and "
                               "declare it on Phase.restraints.",
                    where=["restraints"])
        elif kind in _SEQUENTIAL_ITEMS:
            line = (f"{label!r} holds the per-histogram results of a sequential fit, "
                    f"which this reader does not carry. The equations stored with them "
                    f"are on model.sequential_equations.")
            reported.append(line)
            read = _sequential_equations(label, payload)
            if kind == "Sequential results" and payload:
                # GSAS-II's SeqRefine never calls SetPhaseData, so the cells and
                # coordinates are the start model's.  Its SetSeqResult does write
                # each pattern's fraction, widths and background to the histogram,
                # and the last pattern's covariance (v5.11.2).
                own[line] = Diagnostic(
                    level="warning", code="GSAS2_GPX_SEQUENTIAL_NOT_READ",
                    message=(f"{p}: the project holds the results of a sequential "
                             f"fit, one set per histogram, and this reader does "
                             f"not carry them. The cells and coordinates on "
                             f"model.phases are the model the sequence started "
                             f"from, and model.rwp is its last pattern's."
                             + (" The equations stored with them are on "
                                "model.sequential_equations." if read else "")),
                    suggestion="Read each histogram's values from GSAS-II's "
                               "sequential results table.",
                    where=["sequential_results"])
            for equation in read:
                equations.append(equation)
                if equation.refused:
                    reported.append(
                        f"the equation {equation.text!r} stored in {label!r} is not "
                        f"read into rietx's grammar: {equation.refused}.")
                reported.extend(_pseudo_columns(equation, payload))
            for name, texts in _shared_names(read).items():
                reported.append(
                    f"the equations {', '.join(map(repr, texts))} stored in {label!r} "
                    f"share the variable {name!r}, which GSAS-II fits as one across "
                    f"them. They are read one by one (Gsas2SequentialEquation.shared), "
                    f"and a fit of each returns its own {name!r}.")
        elif stance is Stance.REPORTED:
            reported.append(f"{label!r} is {what}. This reader does not carry it.")
        elif stance is None:
            reported.append(
                f"{label!r} is a tree item this reader has no stance on. "
                f"Nothing of it reached the model.")

    for phase_name, (hist_label, entry) in hap_source:
        hap[(phase_name, str(hist_label))] = _hap(phase_name, str(hist_label), entry)

    for hist in histograms:
        if hist.constant_wavelength:
            continue
        named = HISTOGRAM_TYPES.get(hist.kind)
        if named is None:
            reported.append(
                f"histogram {hist.name!r} states the type {hist.kind!r}, which "
                f"this reader cannot name. Its coefficients are on the model "
                f"under the file's own keys.")
        else:
            reported.append(
                f"histogram {hist.name!r} is {named} data. Its coefficients "
                f"are on the model under the file's own names.")

    ran_phases = {}
    ran_atoms: dict[int, tuple[str, int]] = {}
    for item in items:
        headed = _labelled(item)
        if headed is not None and headed[0] == "Phases":
            for child in item[1:]:
                if not (isinstance(child, (list, tuple)) and len(child) == 2):
                    continue
                data = child[1]
                if not isinstance(data, dict):
                    continue
                number = data.get("pId")
                if isinstance(data.get("ranId"), int):
                    ran_phases[data["ranId"]] = number if number is not None else child[0]
                for index, row in enumerate(data.get("Atoms", [])):
                    if isinstance(row, list) and row and isinstance(row[-1], int):
                        ran_atoms[row[-1]] = (str(child[0]), index)
    ran_histograms = {}
    for hist_item in items:
        headed = _labelled(hist_item)
        if headed is None or not headed[0].startswith("PWDR"):
            continue
        payload = headed[1]
        data = payload[0] if isinstance(payload, (list, tuple)) and payload else {}
        if isinstance(data, dict) and isinstance(data.get("ranId"), int):
            ran_histograms[data["ranId"]] = data.get("hId", "?")

    # each on the model too, for ``unsupported``'s reason
    corrections, settings, bodies = _unread_keys(items)
    for left_out, items_ in ((corrections_left_out, corrections),
                             (settings_left_out, settings)):
        notes: list[Diagnostic] = []
        left_out(notes, str(p), items_, held="The keys are in the file only.")
        for note in notes:
            line = "the file states " + "; ".join(text for text, _, _ in items_)
            reported.append(line)
            own[line] = note
    if bodies:
        line = f"rigid bodies of {', '.join(bodies)}"
        reported.append(line)
        # a constraint, so the constraints' code: the atoms themselves are read
        own[line] = Diagnostic(
            level="warning", code="GSAS2_GPX_CONSTRAINT_NOT_CARRIED",
            message=(f"{p}: a rigid body places atoms of {', '.join(bodies)}. The "
                     f"atoms are read at the positions their list gives, and "
                     f"nothing ties them together."),
            suggestion="Declare the body on Phase.rigid_bodies, or restrain its "
                       "distances and angles.",
            where=["constraints"])

    rvals = covariance.get("Rvals", {}) if isinstance(covariance, dict) else {}
    model = Gsas2Model(
        phases=tuple(phases),
        histograms=tuple(histograms),
        hap=hap,
        constraints=_constraints(constraints_payload, ran_phases, ran_histograms,
                                 ran_atoms),
        vary_list=tuple(str(v) for v in _sequence(covariance.get("varyList"))),
        esds=tuple(
            v for v in (_float(x) for x in _sequence(covariance.get("sig")))
            if v is not None),
        rwp=_float(rvals.get("Rwp")),
        gof=_float(rvals.get("GOF")),
        chi2=_float(rvals.get("chisq")),
        n_observations=int(rvals["Nobs"]) if rvals.get("Nobs") is not None else None,
        n_variables=int(rvals["Nvars"]) if rvals.get("Nvars") is not None else None,
        converged=(None if rvals.get("converged") is None
                   else bool(rvals["converged"])),
        version=(str(controls["LastSavedUsing"])
                 if controls.get("LastSavedUsing") is not None else None),
        saved_as=(str(controls["LastSavedAs"])
                  if controls.get("LastSavedAs") is not None else None),
        path=str(p),
        sequential_equations=tuple(equations),
        unsupported=tuple(reported))

    if diagnostics is not None:
        _report(model, diagnostics, own)
    return model


def _report_setting(named: str, phase: Gsas2Phase,
                    diagnostics: list[Diagnostic]) -> None:
    """What the file said about a two-setting symbol, in whichever of two ways.

    Read from the operators, this is a *repair with a record* — the reader's
    half of root CLAUDE.md's silent-correction rule, beside
    ``CIF_CELL_ANGLE_CORRECTED`` — so it reports at ``info``: nothing was lost
    and the answer improved.  Left unsettled, it is the ordinary assumption and
    goes out under the package-wide ``SPACE_GROUP_SETTING_ASSUMED``, from the
    same builder a fit uses, because a reader and a fit are reporting one fact.

    The operators settle a symbol whether or not they *overturn* it, so the
    message says which of the two happened.  ``F d d d`` written with origin
    choice 1's operators is read as ``'F d d d:1'``, which is what the bare
    symbol resolves to anyway; a message claiming the phase was built under
    something other than that reading would be a confident wrong statement of
    the kind the root rulebook's declared-name clause is about.
    """
    from ...crystallography.symmetry import setting_alternatives, setting_diagnostics

    if not phase.space_group:
        return
    where = [f"phases.{phase.number}.space_group"]
    if phase.space_group_from_operators:
        settled = phase.space_group_from_operators
        assumed, _ = setting_alternatives(phase.space_group)
        tail = (f"The bare symbol resolves to {settled!r} too, so the "
                f"operators confirm that reading."
                if settled == assumed else
                f"The bare symbol would have resolved to {assumed!r}.")
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_GPX_SETTING_FROM_OPERATORS",
            where=where,
            message=(
                f"{named}: phase {phase.name!r} names space group "
                f"{phase.space_group!r} and the project's operators state "
                f"{settled!r}. " + tail)))
        return
    try:
        diagnostics.extend(setting_diagnostics(
            phase.space_group, source=f"{named}: phase {phase.name!r}",
            where=where, cell=phase.cell,
            sites=[(a.species, a.x, a.y, a.z, a.occupancy)
                   for a in phase.atoms]))
    except ValueError:
        # an unresolvable symbol is `to_structure`'s refusal to make, naming the
        # file; a read that only lists what it could not carry must not raise
        return


def _restraint_counts(payload: Any) -> list[str]:
    """``"phase 'X': 12 Bonds, 3 Angles"`` for each phase that is restrained.

    GSAS-II keeps one dict per phase and one per kind of restraint in it, each
    ``{'wtFactor': 1.0, 'Use': True, 'Bonds': []}`` from the moment the
    restraint page is opened.  So a filled dict is no restraint: only a kind
    with a non-empty list, and not switched off, held anything.
    """
    out = []
    for phase, kinds in (payload.items() if isinstance(payload, dict) else ()):
        held = [f"{len(rows)} {name}"
                for kind in (kinds.values() if isinstance(kinds, dict) else ())
                if isinstance(kind, dict) and kind.get("Use", True)
                for name, rows in kind.items()
                if isinstance(rows, (list, tuple)) and rows]
        if held:
            out.append(f"phase {str(phase)!r}: {', '.join(held)}")
    return out


def _off_unless_order(value: Any) -> bool:
    """``General['SH Texture']`` holds no texture below order 2 or with every
    coefficient zero."""
    if not isinstance(value, dict):
        return not _states(value)
    row = value.get("SH Coeff", [False, {}])
    terms = row[1] if isinstance(row, (list, tuple)) and len(row) > 1 else {}
    return (_float(value.get("Order")) or 0) < 2 or not _states(terms)


def _states(value: Any) -> bool:
    """Whether a value says anything: a number that is not zero, ``True``, a
    string that is not blank, at any depth."""
    if isinstance(value, dict):
        return any(_states(v) for v in value.values())
    if isinstance(value, (list, tuple, np.ndarray)):
        return any(_states(v) for v in value)
    if isinstance(value, str):
        return bool(value.strip())
    return value is not None and bool(value)


_READ = (Stance.READ, "")
_PROGRAM = (Stance.IGNORED, "the program's own drawing, table or bookkeeping")
_FIGURE = (Stance.IGNORED, "a figure of the run, or an input to its plot")

#: What this reader does with each key of the dictionaries it opens, one level
#: down from :data:`TREE_ITEM_STANCE` (WP-1911).  A REPORTED key is named where
#: its value is not at the off state; the third element, where present, is the
#: test for that state, and ``_states`` is the default.  A key with no row is
#: named as unknown, because a meaning nobody established is never guessed.
#: ``Pawley ref`` and ``Peak List`` are single-peak and Pawley results, and a
#: Pawley phase is refused by name.
KEY_STANCES: dict[str, dict[str, tuple]] = {
    "phase": {
        **dict.fromkeys(("General", "Atoms", "Histograms", "pId", "magPhases"), _READ),
        **dict.fromkeys(("Drawing", "Draw Atoms", "ranId", "MCSA", "RMC",
                         "Pawley ref", "ISODISTORT"), _PROGRAM),
        "RBModels": (Stance.REPORTED, "rigid bodies that place its atoms"),
    },
    "General": {
        **dict.fromkeys(("Name", "Type", "Cell", "SGData", "AtomPtrs", "Isotope",
                         "doPawley"), _READ),
        **dict.fromkeys(("F000X", "F000N", "F000E", "Mydir", "MCSA controls", "BondRadii",
                         "AngleRadii", "vdWRadii", "Color", "Map", "Flip",
                         "NoAtoms", "HydIds", "Isotopes", "3Dproj", "Mass", "Z",
                         "AtomTypes", "AtomMass", "Data plot type", "POhkl",
                         "Pawley neg wt", "Pawley dmin", "Pawley dmax",
                         "MagDmin", "Lande g", "doDysnomia", "Compare",
                         "DisAglCtls"), _PROGRAM),
        "SpnIds": (Stance.REPORTED, "a table of ids named SpnIds"),
        "Super": (Stance.REPORTED, "a superspace (modulated) structure"),
        "Modulated": (Stance.REPORTED, "a modulated structure"),
        "SH Texture": (Stance.REPORTED, "a spherical-harmonics texture fitted "
                       "to all its histograms", _off_unless_order),
    },
    "HAP": {
        **dict.fromkeys(("Scale", "Size", "Mustrain", "HStrain", "Pref.Ori.",
                         "Extinction", "LeBail", "Use"), _READ),
        **dict.fromkeys(("Histogram", "Show", "newLeBail", "Fix FXU",
                         "FixedSeqVars", "Type", "hId"), _PROGRAM),
        "Babinet": (Stance.REPORTED, "a Babinet solvent correction"),
        "Layer Disp": (Stance.REPORTED, "a layer displacement"),
        "Flack": (Stance.REPORTED, "a Flack parameter"),
        # the first row is the untwinned crystal
        "Twins": (Stance.REPORTED, "twin laws", lambda rows: len(rows) < 2),
    },
    "Sample Parameters": {
        **dict.fromkeys(("Scale", "Absorption", "DisplaceX", "DisplaceY", "Shift",
                         "Transparency", "SurfRoughA", "SurfRoughB", "Layer Disp",
                         "Type", "Gonio. radius", "Temperature"), _READ),
        **dict.fromkeys(("Chi", "Phi", "Omega", "Azimuth"), (
            Stance.IGNORED, "a goniometer angle, which only a texture reads")),
        **dict.fromkeys(("Pressure", "Time", "FreePrm1", "FreePrm2", "FreePrm3"), (
            Stance.IGNORED, "a condition of the measurement; no intensity reads it")),
        **dict.fromkeys(("Contrast", "Trans", "SlitLen", "Thick", "Materials",
                         "Diffuse"), (Stance.IGNORED, "small-angle scattering's")),
        **dict.fromkeys(("ranId", "InstrName"), _PROGRAM),
    },
    "histogram": {
        **dict.fromkeys(("Instrument Parameters", "Sample Parameters", "Limits",
                         "Background"), _READ),
        **dict.fromkeys(("Comments", "Peak List", "Index Peak List",
                         "Unit Cells List", "Reflection Lists"), _FIGURE),
    },
    "histogram data": {
        "hId": _READ,
        **dict.fromkeys(("Yminmax", "Magnification", "Rb", "ranId", "sumwYo",
                         "refDelt", "histTitle", "Nobs", "Offset", "wRmin", "Dummy",
                         "wRb", "R", "delOffset", "Durbin-Watson", "wR",
                         "refOffset", "ValidatedRange"), _FIGURE),
        "wtFactor": (Stance.REPORTED, "a weight factor",
                     lambda value: _float(value) == 1.0),
        "BackFile": (Stance.REPORTED, "a measured background subtracted from it",
                     lambda row: not (isinstance(row, (list, tuple)) and row
                                      and str(row[0]).strip())),
    },
}

#: The REPORTED keys that change the intensities the file computed.
_KEYS_OF_INTENSITY = frozenset({"Super", "Modulated", "SH Texture",
                                "Babinet", "Flack", "Twins", "BackFile"})


def _unread_keys(items: list[list]) -> tuple[list[Item], list[Item], list[str]]:
    """What the dictionaries of the tree state under a key this reader does not
    carry: the corrections, the settings with the unknown keys last, and the
    phases that hold a rigid body."""
    bodies: list[str] = []
    corrections: list[Item] = []
    settings: list[Item] = []
    unknown: set[str] = set()

    def ask(level: str, held: Any, owner: str) -> None:
        if not isinstance(held, dict):
            return
        for key, value in held.items():
            key = str(key)
            if level == "histogram data" and key.count(":") == 2:
                continue          # ``p:h:Rf``: a figure per phase
            row = KEY_STANCES[level].get(key)
            if row is None:
                unknown.add(f"{level} {key!r}")
                continue
            if row[0] is not Stance.REPORTED:
                continue
            off = row[2](value) if len(row) > 2 else not _states(value)
            if not off and key == "RBModels":
                bodies.append(owner)
            elif not off:
                (corrections if key in _KEYS_OF_INTENSITY else settings).append(
                    (f"{row[1]} ({key!r}) on {owner}", "", ""))

    for item in items:
        labelled = _labelled(item)
        if labelled is None:
            continue
        label, payload = labelled
        kids = [c for c in item[1:] if isinstance(c, (list, tuple)) and len(c) == 2]
        if item_kind(label) == "Phases":
            for name, data in kids:
                if not isinstance(data, dict):
                    continue
                owner = f"phase {str(name)!r}"
                ask("phase", data, owner)
                ask("General", data.get("General"), owner)
                pairs = data.get("Histograms")
                for hist, hap in (pairs.items() if isinstance(pairs, dict) else ()):
                    ask("HAP", hap, f"{owner} in {str(hist)!r}")
        elif item_kind(label) == "PWDR":
            owner = f"histogram {label!r}"
            ask("histogram", dict((str(k), v) for k, v in kids), owner)
            if isinstance(payload, (list, tuple)) and payload:
                ask("histogram data", payload[0], owner)
            for name, data in kids:
                if name == "Sample Parameters":
                    ask("Sample Parameters", data, owner)
    if unknown:
        settings.append(("keys this reader does not know: "
                         + listed(sorted(unknown), 20), "", ""))
    return corrections, settings, bodies


def _report(model: Gsas2Model, diagnostics: list[Diagnostic],
            own: dict[str, Diagnostic]) -> None:
    """Append one diagnostic per kind of thing the read could not carry across.

    ``own`` holds the lines of ``model.unsupported`` with a code of their own,
    each with its diagnostic: losing one changes what the built structure
    means, and losing an image does not.
    """
    named = model.path or "<model>"
    items = [text for text in model.unsupported if text not in own]
    if items:
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_GPX_ITEM_NOT_READ",
            message=f"{named}: {' '.join(items)}"))
    diagnostics.extend(own.values())
    for hist in model.histograms:
        if hist.background is None:
            continue
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_GPX_BACKGROUND_NOT_CARRIED",
            message=(
                f"{named}: histogram {hist.name!r} fitted GSAS-II's "
                f"{hist.background.function!r} background with "
                f"{len(hist.background.coefficients)} terms"
                + (f", {hist.background.n_debye} Debye term(s)"
                   if hist.background.n_debye else "")
                + (f" and {hist.background.n_peaks} fitted peak(s)"
                   if hist.background.n_peaks else "")
                + ". The coefficients are on "
                  "model.histograms[...].background."),
            suggestion="Choose a background and refine it.",
            where=[f"histograms.{hist.number}.background"]))
    magnetic_phases = [p.name for p in model.phases if p.magnetic]
    histogram_names = {h.name for h in model.histograms}
    for phase in model.phases:
        _report_setting(named, phase, diagnostics)
        if phase.magnetic:
            diagnostics.append(Diagnostic(
                level="warning", code="GSAS2_GPX_PHASE_MAGNETIC",
                message=(
                    f"{named}: phase {phase.name!r} is a magnetic phase "
                    f"(GSAS-II phase type {phase.kind!r}). The project's "
                    f"other phases build, and the file's figures for any "
                    f"histogram they share with this one include its "
                    f"magnetic scattering."),
                suggestion="Read a magCIF of the structure with "
                           "Structure.from_cif.",
                where=[f"phases.{phase.number}"]))
        elif phase.magnetic_partner:
            # Issue #606.  What `magPhases` means is GSAS-II's and is not
            # documented, so the message states only what the file shows: on
            # the five public projects checked that carry it the value is one of the
            # project's own histogram names and the project holds no
            # magnetic phase — no magnetic scattering is modelled, and the
            # file's Rwp is a nuclear figure.  A magnetic phase in the project
            # is reported by the arm above, which is where the comparison
            # warning is true.
            names_histogram = phase.magnetic_partner in histogram_names
            held = (f"holds {len(magnetic_phases)} phase(s) that GSAS-II "
                    f"types magnetic ({', '.join(map(repr, magnetic_phases))})"
                    if magnetic_phases else
                    "holds no phase that GSAS-II types magnetic")
            diagnostics.append(Diagnostic(
                level="warning" if magnetic_phases else "info",
                code="GSAS2_GPX_PHASE_MAGNETIC",
                message=(
                    f"{named}: phase {phase.name!r} is nuclear and carries "
                    f"GSAS-II's magPhases entry "
                    f"({phase.magnetic_partner!r}"
                    + (", one of this project's histogram names"
                       if names_histogram else "")
                    + f"). The project {held}. The entry is kept on "
                      f"Gsas2Phase.magnetic_partner."),
                where=[f"phases.{phase.number}"]))
    if model.constraints:
        equivalences = sum(1 for c in model.constraints if c.is_equivalence)
        diagnostics.append(Diagnostic(
            level="warning", code="GSAS2_GPX_CONSTRAINT_NOT_CARRIED",
            message=(
                f"{named}: the refinement carried {len(model.constraints)} "
                f"constraint(s), of which {equivalences} are equivalences. "
                f"None is applied. They are on model.constraints."),
            suggestion="Restore each equivalence with Refinement.tie_equal "
                       "and match the other constraints by hand.",
            where=["constraints"]))


def _left_out(model: Gsas2Model, chosen: Gsas2Phase, terms: _Terms,
              diagnostics: list[Diagnostic]) -> None:
    """Name what the file states of ``chosen`` and its histograms beyond the
    structure (WP-1911), by :mod:`.import_loss`'s rule."""
    named = model.path or "<model>"
    corrections = list(terms.corrections)
    settings = list(terms.settings)
    fitted = []
    for (owner, hist), hap in model.hap.items():
        if owner != chosen.name:
            continue
        at = f"histogram {hist!r}"
        if not hap.used:
            settings.append(("that the phase is not used", "", at))
            continue
        fitted.append(hist)
        if hap.lebail:
            settings.append(("that its intensities are extracted (Le Bail)", "", at))
        for words, row, unit, path in (
                ("size", hap.size, "µm", ""),
                ("microstrain", hap.mustrain, "×10⁻⁶", "phases.0.microstrain")):
            # a generalized microstrain is Stephens', which _pair_terms sorts
            if row is not None and row.kind not in ("isotropic", "generalized"):
                settings.append((f"an anisotropic {words}: "
                                 f"{_broadening_phrase(row)} {unit}", path, at))
        if any(v.value for v in hap.hstrain):
            settings.append((
                "a lattice strain of " + ", ".join(f"{v.value:g}" for v in hap.hstrain)
                + ", which moves the cell away from the one read",
                "phases.0.cell", at))
    for hist in model.histograms:
        if model.hap and hist.name not in fitted:
            continue
        at = f"histogram {hist.name!r}"
        corrections += _specimen_corrections(hist, at)
        if hist.excluded_regions:
            settings.append(("excluded regions " + ", ".join(
                f"{lo:g} to {hi:g}" for lo, hi in hist.excluded_regions), "", at))
    corrections_left_out(diagnostics, named, corrections,
                         held="The numbers are on model.hap[...] and "
                              "model.histograms[...].sample.")
    beams = [(h, h.by_name()) for h in model.histograms
             if h.kind == "PXC" and (not model.hap or h.name in fitted)]
    beams = [(h, terms) for h, terms in beams if "Polariz." in terms]

    def turned(terms) -> float:
        return terms["Azimuth"].value if "Azimuth" in terms else 0.0

    polarization_left_out(diagnostics, named, [
        (terms["Polariz."].value, f"Polariz. {terms['Polariz.'].value:g}",
         h.wavelengths[0] if h.wavelengths else None, f"histogram {h.name!r}")
        for h, terms in beams if not turned(terms)], reader="gsas2.to_instrument")
    if mixed := [(h, terms) for h, terms in beams if turned(terms)]:
        polarization_unread(
            diagnostics, named, listed(
                f"Polariz. {terms['Polariz.'].value:g} at Azimuth {turned(terms):g} "
                f"in histogram {h.name!r}" for h, terms in mixed),
            "GSAS-II mixes the beam's two components at an azimuth other than 0")
    settings_left_out(diagnostics, named, settings,
                      held="The numbers are on model.histograms and model.hap.")


def _specimen_corrections(hist: Gsas2Histogram, at: str) -> list[Item]:
    """The absorption or the surface roughness GSAS-II applied to ``hist``.

    ``GSASIIstrMath.GetAbsorb`` reads ``Absorption`` in a Debye-Scherrer
    histogram alone and the roughness pair in any other, so a value the
    histogram's geometry never reads is not named.  Both belong to an
    ``Instrument``, and none is built from a ``.gpx``.
    """
    def value(name: str) -> float:
        entry = hist.sample.get(name)
        return entry.value if entry is not None else 0.0

    # a file that states no geometry leaves open which was read, so both are named
    items: list[Item] = []
    if value("Absorption") and "Bragg" not in hist.geometry:
        what = ("a µR, which is Geometry.mu_r" if hist.constant_wavelength
                else "µR per Å of wavelength")
        items.append((f"an absorption of {value('Absorption'):g} ({what})",
                      "instrument.geometry.mu_r", at))
    # at B = 0 the roughness is 1 whatever A
    if value("SurfRoughB") and "Debye" not in hist.geometry:
        items.append((f"a surface roughness of A {value('SurfRoughA'):g} and B "
                      f"{value('SurfRoughB'):g} (the a and b of RoughnessSuortti)",
                      "instrument.geometry.surface_roughness", at))
    return items


def _rows(row: Gsas2Broadening) -> tuple[Gsas2Value, ...]:
    """The numbers ``row.kind`` uses; the format writes both rows always."""
    if row.kind in ("generalized", "ellipsoidal"):
        return row.terms
    return row.values[:1] if row.kind == "isotropic" else row.values


def _broadening_phrase(row: Gsas2Broadening) -> str:
    axis = (f" along ({' '.join(str(v) for v in row.axis)})"
            if row.kind == "uniaxial" else "")
    return (f"{row.kind}{axis} "
            f"{'/'.join(f'{v.value:g}' for v in _rows(row))}")


#: Uiso (Å²) → Biso (Å²).  GSAS-II stores U on the atom record and rietx's
#: ``Atom.biso`` is B, so this factor is the whole conversion.
EIGHT_PI_SQUARED = 8.0 * 3.141592653589793 ** 2


#: GSAS-II's ``General['Isotope']`` value for natural abundance, its default.
_NATURAL = "Nat. Abund."


def _isotope_species(phase: Gsas2Phase, atom_type: str, named: str) -> str:
    """A site's rietx species: its GSAS-II atom type and the isotope chosen for it.

    ``Ni+2`` with ``General['Isotope']['Ni+2'] == '58'`` is ``58Ni2+``: the
    mass number in front, which is rietx's neutron key, and the charge
    normalised as for any type (``neutron.normalize_species`` reduces it to
    ``58Ni``).  ``Nat. Abund.`` (the default) and no entry leave the type as it
    is, and so do ``D`` and ``T``, which already name their isotope.  A choice
    that is not a mass number, or one the Sears table rietx scatters from does
    not carry, is refused naming the phase and the type, since reading it as
    natural abundance is the silent change of b issue #554 was.
    """
    from ...crystallography.neutron import b_coh
    from .fullprof import normalize_species

    species = normalize_species(atom_type)
    choice = phase.isotope.get(atom_type, _NATURAL).strip()
    if choice == _NATURAL or species in ("D", "T"):
        return species
    if not choice.isdigit():
        raise Gsas2GpxError(
            f"{named}: phase {phase.name!r} chooses isotope {choice!r} for atom "
            f"type {atom_type!r} (General['Isotope']), which is neither "
            f"{_NATURAL!r} nor a mass number, so which nucleus scatters there "
            f"is not something this reader can say")
    isotope = f"{int(choice)}{species}"
    try:
        b_coh(isotope)
    except KeyError as exc:
        raise Gsas2GpxError(
            f"{named}: phase {phase.name!r} chooses isotope {choice} for atom "
            f"type {atom_type!r} (General['Isotope']), and {exc.args[0]}. "
            f"Reading the site as natural abundance instead would change its "
            f"scattering length without saying so") from exc
    return isotope


#: The Laue classes without a mirror, where GSAS-II puts one coefficient on
#: (cos nβ + sin nβ)·√2·P̄_l^n/√(2π).  For n ≠ 0 that function has norm √2 over
#: the sphere, and this package's are orthonormal (WP-1960 § Pinned by Task 1).
_GSAS2_ROOT2_LAUE = frozenset({"-1", "2/m", "4/m", "-3", "6/m"})

_GSAS2_TERM = re.compile(r"C\((\d+),(-?\d+)\)")


def _gsas2_texture_defect(sg, n: int) -> str | None:
    """Why GSAS-II 5.8.4's harmonic C(l, n) is not invariant in ``sg``, or ``None``.

    Measured against GSAS-II's own functions over every member of each
    reflection's orbit, Friedel mates included
    (``tests/data/gsas2_sh_texture.json``'s ``noninvariant``; WP-1960 § Pinned
    by Task 1).  Such a function takes two values on one set of equivalent
    reflections, so GSAS-II's P depends on which representative it was handed,
    and no invariant basis reproduces it.  These are GSAS-II's defects, not
    reported upstream.
    """
    system = sg.crystal_system_str()
    if system in ("triclinic", "monoclinic"):
        return None if n == 0 else (
            "its azimuth for this class subtracts an index from a cell length, "
            "so on an oblique cell it is not an angle about the polar axis")
    if system == "trigonal" and sg.ext == "R":
        return "it puts the polar axis on c* rather than on [111] on rhombohedral axes"
    if _is_31m(sg) and n % 6 == 3:
        return ("it gives -31m the sin 3β function of -3m1, which -31m's "
                "operators do not leave invariant")
    return None


def _gsas2_texture(model: Gsas2Model, chosen: Gsas2Phase, sg,
                   named: str) -> tuple[tuple[int, dict[str, float], bool] | None,
                                        list[Diagnostic]]:
    """The texture to build ``chosen`` with, converted, and what to report.

    GSAS-II evaluates a ``Bragg-Brentano`` histogram's sample harmonic at
    ψ = 90° and this package at the plate normal, ψ = 0°.  So for one P,
    C = C_GSAS·‖K_GSAS‖·P_l(0) under ``bragg_brentano``, the conversion
    ``test_spherical_harmonics`` measures against GSAS-II's own ``SHPOcal``.
    GSAS-II's ``Debye-Scherrer`` angle follows θ and the goniometer angles
    (ψ = θ at its defaults), so no constant converts that one.
    """
    from ...crystallography.spherical_harmonics import (
        lowest_order,
        term_name,
        texture_names,
    )
    fitted = [(hist, hap.texture) for (owner, hist), hap in model.hap.items()
              if owner == chosen.name and hap.used and not hap.lebail]
    entries = [(hist, t) for hist, t in fitted if t is not None and t.order >= 2]
    if not entries or chosen.harmonic_texture_order:
        return None, []
    texture = entries[0][1]
    hists = ", ".join(repr(h) for h, _ in entries)

    # GSAS-II's P is 1 at every reflection in every histogram, since each
    # entry's coefficients are zero or its order is below a cubic class's first
    # term.  Leaving such a texture out changes nothing, whatever kept it out.
    floor = lowest_order(sg)
    flat = all(t.order < floor or not any(t.coefficients.values())
               for _, t in entries)

    def note(why: str):
        if flat:
            return None, []
        return None, [Diagnostic(
            level="warning", code="GSAS2_GPX_TEXTURE_NOT_CARRIED",
            message=(
                f"{named}: phase {chosen.name!r} carries a spherical-harmonics "
                f"texture of order {texture.order} in histogram(s) {hists}. "
                f"It was not carried because {why}. The file's numbers are "
                f"on model.hap[...].texture."),
            suggestion="Declare a texture yourself and refine it from zero.",
            where=["phases.0"])]

    # The one flag is a protocol, not a texture: histograms that agree on the
    # numbers and differ only in it merge free, as the writers merge a flag.
    if len(entries) < len(fitted) or any(
            (t.order, t.coefficients) != (texture.order, texture.coefficients)
            for _, t in entries[1:]):
        return note("the histograms state different coefficients (a histogram "
                    "the phase is fitted in with none states all zero)")
    by_name = {h.name: h for h in model.histograms}
    for hist_name, _ in entries:
        hist = by_name.get(hist_name)
        if hist is None or "Bragg" not in hist.geometry or not hist.constant_wavelength:
            return note(
                f"histogram {hist_name!r} "
                f"({hist.geometry if hist else 'absent from the file'}) has "
                f"a sample angle that follows θ and the goniometer angles "
                f"(ψ = θ at its default ones)")
    if texture.order % 2:
        return note(f"order {texture.order} is odd and GSAS-II generates "
                    f"even orders only")
    if texture.order < floor:
        return None, []
    allowed = set(texture_names(sg, texture.order, chosen.cell))
    laue = sg.laue_str()
    values: dict[str, float] = {}
    root2 = False  # whether any carried term took GSAS-II's √2
    defects: dict[str, list[str]] = {}
    unknown: list[str] = []
    for gname, value in texture.coefficients.items():
        m = _GSAS2_TERM.fullmatch(gname.replace(" ", ""))
        if m is not None and int(m[1]) > texture.order:
            continue  # GSAS-II evaluates only the names its order generates
        if m is None or term_name(int(m[1]), int(m[2])) not in allowed:
            if value != 0.0:  # a zero loses nothing, as a defective term's does
                unknown.append(gname)
            continue
        degree, n = int(m[1]), int(m[2])
        defect = _gsas2_texture_defect(sg, n)
        if defect:
            if value != 0.0:
                defects.setdefault(defect, []).append(gname)
            continue
        norm = math.sqrt(2.0) if laue in _GSAS2_ROOT2_LAUE and n != 0 else 1.0
        root2 = root2 or norm != 1.0
        p_l0 = float(np.polynomial.legendre.Legendre.basis(degree)(0.0))
        values[term_name(degree, n)] = value * norm * p_l0
    if unknown:
        return note(f"{', '.join(unknown)} name no term Laue class {laue} "
                    f"allows to order {texture.order}")
    if defects:
        return note(
            "GSAS-II 5.8.4's function for "
            + "; for ".join(f"{', '.join(terms)}, {why}" for why, terms in defects.items()))
    notes = [Diagnostic(
        level="info", code="GSAS2_GPX_TEXTURE_CONVERTED",
        message=(
            f"{named}: phase {chosen.name!r}'s spherical-harmonics texture "
            f"(histogram(s) {hists}, order {texture.order}) was carried with "
            f"each coefficient multiplied by P_l(0)"
            + (f" and by √2 on the n ≠ 0 terms (Laue class {laue})"
               if root2 else "")
            + ". The file's numbers are on model.hap[...].texture."),
        where=[f"phases.0.texture.{name}" for name in values])]
    return (texture.order, values, any(t.refined for _, t in entries)), notes


@dataclass(frozen=True)
class _Terms:
    """The terms of a phase's pairs that its structure takes, and the rest."""

    march: tuple[float, tuple[int, int, int]] | None = None
    extinction: float | None = None
    #: the fifteen coefficients in ``crystallography.stephens.S_NAMES`` order
    strain: tuple[float, ...] | None = None
    #: ``lor_size`` and ``lor_strain``, degrees 2θ
    size_deg: float | None = None
    strain_deg: float | None = None
    corrections: tuple[Item, ...] = ()
    settings: tuple[Item, ...] = ()


def _pair_terms(model: Gsas2Model, chosen: Gsas2Phase, sg) -> _Terms:
    """March-Dollase, extinction, size and strain, as rietx takes them.

    GSAS-II keeps each per phase and histogram and a phase here has one, so a
    term is carried where every histogram the phase was fitted in states the
    same number, the texture's rule.  Anything else is named with the reason.
    GSAS-II's own functions give rietx's values (``tests/test_gsas2_corrections.py``):

    * the March-Dollase ratio and its axis are rietx's unchanged;
    * the extinction coefficient is rietx's, a squared block size in µm², for
      constant-wavelength X-rays and neutrons.  GSAS-II evaluates the Laue part
      by a truncated series and rietx by its closed form
      (:mod:`rietx.model.extinction`);
    * the Stephens coefficients are converted by :func:`_stephens`.

    An isotropic size of s µm and microstrain of e ×10⁻⁶ are the Lorentzian
    FWHMs (180/π)·λ/(10⁴·s)/cosθ and (180/π)·10⁻⁶·e·tanθ (Scherrer with K = 1;
    Δd/d as an FWHM), ``lor_size`` and ``lor_strain``.  Those and the
    instrument's X and Y give the widths 137 stored reflection lists hold,
    within 0.1 % (WP-1911).
    """
    from ...schemas.structure import MARCH_R_MIN
    kinds = {h.name: h.kind for h in model.histograms}
    waves = {h.name: h.wavelengths[0] for h in model.histograms
             if h.constant_wavelength and h.wavelengths}
    pairs = [(hist, hap) for (owner, hist), hap in model.hap.items()
             if owner == chosen.name and hap.used
             # a single-crystal pair's extinction is another model, not a powder's
             and not hist.startswith("HKLF")]
    corrections: list[Item] = []
    settings: list[Item] = []
    DIFFERENT = "its histograms state different ones"

    def agreed(stated: list[tuple[str, Any]], off: Any, why_not, into: list[Item],
               path: str, words, differ=lambda values: DIFFERENT) -> Any:
        """The one value every histogram states, or ``None`` with each named."""
        if all(v == off for _, v in stated):
            return None
        values = [v for _, v in stated]
        why = (differ(values) if any(v != values[0] for v in values[1:])
               else next((w for hist, v in stated if (w := why_not(hist, v))), None))
        if why is None:
            return values[0]
        into += [(f"{words(v)} (not carried: {why})", path, f"histogram {hist!r}")
                 for hist, v in stated if v != off]
        return None

    def not_cw(hist: str, what: str) -> str | None:
        kind = kinds.get(hist, "")
        return None if kind in CW_TYPES else (
            f"rietx has no {what} for a histogram of type {kind or 'unknown'}")

    fitted = [(hist, hap) for hist, hap in pairs if not hap.lebail]
    march = agreed(
        [(hist, None if (po := hap.preferred_orientation) is None or po[1] == 1.0
          else (po[1], po[3])) for hist, hap in fitted],
        None,
        lambda hist, v: (not_cw(hist, "March-Dollase correction")
                         or (None if MARCH_R_MIN <= v[0] < math.inf and any(v[1])
                             else "it has no meaning as a ratio and a direction")),
        corrections, "phases.0.preferred_orientation",
        lambda v: f"a March-Dollase ratio of {v[0]:g} along "
                  f"({' '.join(str(h) for h in v[1])})",
    ) if not chosen.harmonic_texture_order else None
    extinction = agreed(
        [(hist, hap.extinction.value if hap.extinction is not None else 0.0)
         for hist, hap in fitted],
        0.0,
        lambda hist, v: (
            "GSAS-II's extinction was compared with rietx's at constant wavelength "
            "alone" if not_cw(hist, "") else None if 0.0 <= v < math.inf
            else "a squared block size cannot be negative"),
        corrections, "phases.0.extinction", lambda v: f"an extinction of {v:g} µm²")

    def strain_why(hist: str, v) -> str | None:
        return not_cw(hist, "Stephens strain") or _stephens(sg, *v)[1]

    # a Le Bail pair's widths are fitted too, so its strain counts
    strain = agreed(
        [(hist, None if (row := hap.mustrain) is None or row.kind != "generalized"
          or not any(t.value for t in row.terms)
          else (tuple(t.value for t in row.terms),
                row.values[2].value if len(row.values) > 2 else 1.0))
         for hist, hap in pairs],
        None, strain_why, settings, "phases.0.microstrain",
        lambda v: "an anisotropic microstrain: generalized "
                  f"{'/'.join(f'{t:g}' for t in v[0])} ×10⁻⁶")

    def isotropic(row, degrees) -> tuple[float, float, float]:
        """The file's number, its width in degrees and its Lorentzian share."""
        if (row is None or row.kind != "isotropic" or not row.values
                or not (stated := row.values[0].value)):
            return (0.0, 0.0, 1.0)
        return (stated, degrees(stated),
                row.values[2].value if len(row.values) > 2 else 1.0)

    def width_why(hist: str, v) -> str | None:
        return ("a width is a positive number" if not 0.0 < v[1] < math.inf else
                None if v[2] == 1.0 else
                f"its Lorentzian share is {v[2]:g}, and that split was not checked")

    def differing(values) -> str:
        return ("one size is another width at each wavelength, and its histograms "
                "have several" if len({v[::2] for v in values}) == 1 else DIFFERENT)

    widths = {}
    for row, words, unit, path, degrees in (
            ("size", "size", "µm", "lor_size",
             lambda hist, s: math.degrees(waves[hist] * 1e-4 / s)),
            ("mustrain", "microstrain", "×10⁻⁶", "lor_strain",
             lambda hist, e: math.degrees(1e-6 * e))):
        said = f"an isotropic {words} of {{0:g}} {unit}".format
        widths[path] = agreed(
            [(hist, isotropic(getattr(hap, row), functools.partial(degrees, hist)))
             for hist, hap in pairs if hist in waves], (0.0, 0.0, 1.0), width_why,
            settings, f"phases.0.{path}",
            lambda v, said=said, path=path:
                f"{said(v[0])}, which is {path} {v[1]:.4g}°", differing)
        for hist, hap in pairs:
            # no width in degrees without a constant wavelength
            if hist not in waves and (v := isotropic(
                    getattr(hap, row), lambda _: 0.0))[0]:
                settings.append((
                    f"{said(v[0])} (not carried: {not_cw(hist, 'width in degrees')})",
                    f"phases.0.{path}", f"histogram {hist!r}"))
    size, spread = widths["lor_size"], widths["lor_strain"]
    return _Terms(march=march, extinction=extinction,
                  strain=None if strain is None else _stephens(sg, *strain)[0],
                  size_deg=None if size is None else size[1],
                  strain_deg=None if spread is None else spread[1],
                  corrections=tuple(corrections), settings=tuple(settings))


#: GSAS-II's names for the Stephens coefficients it refines, in its order, by
#: gemmi's Laue class (``GSASIIspc.MustrainNames``, 5.12.0).  The monoclinic and
#: trigonal rows depend on the setting, so :func:`_stephens` finishes them.
_STEPHENS_NAMES: dict[str, str] = {
    "-1": "400 040 004 220 202 022 310 103 031 130 301 013 211 121 112",
    "2/m": "400 040 004 220 202 022",
    "mmm": "400 040 004 220 202 022",
    "4/m": "400 004 220 022", "4/mmm": "400 004 220 022",
    "-3": "400 004 202", "-3m": "400 004 202",
    "6/m": "400 004 202", "6/mmm": "400 004 202",
    "m-3": "400 220", "m-3m": "400 220",
}
_STEPHENS_MONOCLINIC = {"a": " 013 031 211", "b": " 301 103 121", "c": " 130 310 112"}

#: The integer GSAS-II writes in front of a monomial, by its sorted exponents
#: (``GSASIIspc.MustrainCoeff``).  rietx's coefficients multiply the bare
#: monomials, so each is GSAS-II's number times this.
_STEPHENS_FACTOR = {(4, 0, 0): 1.0, (3, 1, 0): 2.0, (2, 2, 0): 3.0, (2, 1, 1): 4.0}


def _stephens(sg, terms: tuple[float, ...], mix: float
              ) -> tuple[tuple[float, ...] | None, str | None]:
    """GSAS-II's generalized microstrain as rietx's fifteen S_HKL, or why not.

    Both programs give the constant-wavelength width as
    (180/π)·10⁻⁶·d²·√(Σ S·monomials)·tanθ (Stephens 1999, eq. 4), so one factor
    per monomial converts.  GSAS-II splits the width by a mixing number, whose
    1 is all Lorentzian and rietx's one shape.  Two of its terms take several
    values on one set of equivalent reflections, measured on GSAS-II's own
    function (``tests/data/gsas2_corrections.json``'s ``noninvariant``), so no
    strain the symmetry allows reproduces them.
    """
    from ...crystallography.stephens import S_NAMES, stephens_basis
    laue = sg.laue_str()
    rhombohedral = laue in ("-3", "-3m") and sg.ext == "R"
    names = ("400 220 310 211" if rhombohedral
             else _STEPHENS_NAMES.get(laue, "")
             + (_STEPHENS_MONOCLINIC.get(sg.monoclinic_unique_axis(), "")
                if laue == "2/m" else "")
             + (" 301" if _is_31m(sg) else "")).split()
    if len(names) != len(terms):
        return None, (f"GSAS-II refines {len(names)} coefficients in Laue class "
                      f"{laue} and the file states {len(terms)}")
    if mix != 1.0:
        return None, (f"its Lorentzian share is {mix:g}, and rietx's Stephens "
                      f"width is all Lorentzian")
    stated = dict(zip(names, terms, strict=True))
    if rhombohedral and stated["310"]:
        return None, ("GSAS-II's S310 term on rhombohedral axes writes one of its "
                      "six monomials twice and leaves one out")
    if not rhombohedral and laue == "-3m" and stated.get("301"):
        return None, ("GSAS-II's S301 term for -31m is one monomial, which the "
                      "class's operators do not leave invariant")
    basis = stephens_basis(sg)
    out = np.zeros(len(S_NAMES))
    for name, value in stated.items():
        if not value:       # a term the class forbids has no row to look up
            continue
        column = S_NAMES.index(f"s{name}")
        # one row holds each monomial, with the others its operators make of it
        row = basis[np.flatnonzero(basis[:, column])[0]]
        factor = _STEPHENS_FACTOR[tuple(sorted(map(int, name), reverse=True))]
        out += value * factor * row / row[column]
    return tuple(float(v) for v in out), None


def _is_31m(sg) -> bool:
    """Laue class -31m, on hexagonal axes with the mirror off the axes."""
    parts = sg.hm.split()
    return (sg.crystal_system_str() == "trigonal" and len(parts) == 4
            and parts[2] == "1")


def to_structure(model: Gsas2Model, *, phase: str | int | None = None,
                 diagnostics: list[Diagnostic] | None = None):
    """Build a :class:`~rietx.schemas.Structure` from a parsed ``.gpx``.

    **The refine flags are parsed and not yet carried** (WP-2341): the cell's
    single ``Cell[0]`` flag and each site's ``X``, ``F`` and ``U`` letters are
    read, and every parameter arrives left to the plan (``vary=None``).
    ``vary`` is now the caller's setting, and a flag from a file needs a record
    that it came from one before a plan can replace it, as ruled 2026-12-07
    (WP-2341 task B2).  Until then the file's flags would read as the caller's
    own fixes.

    ``Uiso`` becomes ``Biso`` through :data:`EIGHT_PI_SQUARED`.  Species are
    normalised to IUCr spelling (``Mn+3`` → ``Mn3+``), and a type the phase's
    ``General['Isotope']`` gives a mass number is built as that isotope
    (:func:`_isotope_species`: ``H`` with ``2`` is ``2H``), both reported as
    ``GSAS2_GPX_SPECIES_NORMALISED`` where ``diagnostics=`` is passed.

    **The phase scale is a start value**, 1e-3 on every build.  GSAS-II splits
    its scale between ``model.histograms[...].sample['Scale']`` and
    ``model.hap[...].scale`` on a normalisation of its own, so neither is
    copied.

    **March-Dollase, extinction, the sample's size and strain, and texture are
    carried** where every histogram of the phase states the same numbers, in rietx's
    convention (:func:`_pair_terms`, :func:`_gsas2_texture`).

    ``phase`` picks one of a multi-phase file by name or by GSAS-II's own phase
    number; with several phases and none named this raises rather than taking
    the first, following ``read_pattern``'s ``scan=`` rule that a selection is
    the caller's.

    Four refusals, each naming what it would otherwise have dropped:

    * **A magnetic phase.**  This reader does not read a ``.gpx`` magnetic
      block yet (the operators with their time-reversal signs and the site
      moments), so the nuclear half is all that could be imported and it would
      look complete.  A magCIF of the same structure is the route that reads
      (``Structure.from_cif``).
    * **A macromolecular phase**, whose atom records carry three more columns
      before the label than this reader reads.
    * **An anisotropic site.**  The six ``Uij`` are on the model, but which
      off-diagonal convention they follow is not settled by any file in this
      repo, and a wrong factor of two is a silently wrong Debye-Waller factor at
      high Q.  Lifting this needs one measurement rather than an opinion: feed
      the tensors through ``crystallography.wyckoff.adp_basis`` and see whether
      they lie in the site-symmetry subspace, which a wrong convention would
      break.  The ``.EXP`` reader makes the same refusal for the same reason.
    * **A Pawley phase**, whose intensities are the model and are not carried
      here; the cell and the extraction's own reflections stay on the file.

    And one the corpus taught rather than the specification: a phase with **no
    sites**, which GSAS-II fits by extracting intensities.  It names the phase;
    a schema refusal that got past it would name a
    ``Parameter`` and never the file, so the final build converts one.
    """
    import gemmi
    import numpy as np

    import rietx as rx

    from ...crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    from ...schemas.structure import MARCH_R_MIN, StephensStrain
    named = model.path or "<model>"
    if not model.phases:
        raise Gsas2GpxError(
            f"{named}: states no phases — a project written before any phase "
            f"was entered carries histograms alone")
    chosen = model.phase(phase)

    if chosen.magnetic:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} is magnetic (GSAS-II phase type "
            f"{chosen.kind!r}), and this reader does not read a `.gpx` "
            f"magnetic block yet: it would need the magnetic operators "
            f"with their time-reversal signs and each site's moment "
            f"components mapped onto "
            f"`Phase.magnetic_symmetry` and `Atom.moment`, and nothing in the "
            f"project tree is.  Importing its nuclear half would hand back a "
            f"structure that looks complete while the magnetic contribution "
            f"went unmentioned.  The numbers are on `model.phases`; a magCIF "
            f"of the same structure reads, through `Structure.from_cif`")
    if chosen.kind.lower().startswith("macro"):
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} is macromolecular (GSAS-II phase "
            f"type {chosen.kind!r}), whose atom records carry residue and "
            f"chain columns this reader does not read — so the phase would "
            f"arrive with the wrong columns rather than with none")
    if chosen.pawley:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} is a Pawley phase, whose refined "
            f"quantities are the reflection intensities rather than the sites. "
            f" Building a structure from its atoms would describe a model the "
            f"file did not fit.  rietx has its own Pawley mode "
            f"(`mode='pawley'`); the cell is on `model.phases`")
    aniso = [a.label for a in chosen.atoms if a.anisotropic]
    if aniso:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} has {len(aniso)} anisotropic "
            f"site(s) ({', '.join(aniso)}).  The six Uij values are on "
            f"`model.phases[…].atoms[…].uij`, but which off-diagonal "
            f"convention GSAS-II wrote them in is not settled by any file in "
            f"this repo, and a wrong factor of two is a silently wrong "
            f"Debye-Waller factor at high Q")
    if not chosen.atoms:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} states no sites.  GSAS-II fits a "
            f"phase with none by extracting its intensities, and rietx's own "
            f"Le Bail mode needs one dummy site to hang the phase on, so there "
            f"is no structure here to build — the cell and symmetry are on "
            f"`model.phases`")
    if not chosen.space_group:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} states no space-group symbol, so "
            f"there is no symmetry to build the structure under")
    # the operators' setting where the file settled one, so a bare two-setting
    # symbol is built under the group the file actually describes rather than
    # under gemmi's first reading of its name (WP-1118)
    symbol = chosen.resolved_space_group
    try:
        sg = gemmi.SpaceGroup(symbol)
    except (ValueError, RuntimeError) as exc:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} states the space-group symbol "
            f"{chosen.space_group!r}, which is not one this build resolves "
            f"({exc}).  The cell and sites are on `model.phases`") from exc
    carried, texture_notes = _gsas2_texture(model, chosen, sg, named)
    terms = _pair_terms(model, chosen, sg)

    rewrites: dict[str, tuple[str, list[int]]] = {}
    frozen: list[int] = []
    sites: list[dict] = []
    for i, atom in enumerate(chosen.atoms):
        species = _isotope_species(chosen, atom.species, named)
        if species != atom.species:
            rewrites.setdefault(atom.species, (species, []))[1].append(i)
        # GSAS-II's X flag means "refine as permitted by symmetry", and rietx
        # models exactly that: coordinates enter θ as site-symmetry DOFs and a
        # site with none of them refuses a vary request outright.  So the flag
        # is carried through the same basis GSAS-II was speaking about rather
        # than onto x/y/z directly — the ``.EXP`` reader's rule, and it fires on
        # the same kind of site.
        movable = len(coordinate_basis(stabilizer_rotations(
            sg, np.array([atom.x, atom.y, atom.z])))) > 0
        if atom.refine_xyz and not movable:
            frozen.append(i)       # by index: a label may repeat here
        sites.append(dict(
            label=atom.label, species=species, xyz=(atom.x, atom.y, atom.z),
            vary_xyz=atom.refine_xyz and movable,
            occupancy=atom.occupancy, vary_occupancy=atom.refine_occupancy,
            biso=(atom.uiso or 0.0) * EIGHT_PI_SQUARED, vary_biso=atom.refine_u))

    # Every schema object the conversion builds is built **here**, inside one
    # try, rather than as it goes.  The two shapes the corpus contains are
    # refused by name above; this is the class rather than a third instance,
    # because a schema refusal that reached a caller would name a ``Parameter``
    # and never the file — the one thing ``io/CLAUDE.md`` forbids a reader, and
    # a thing WP-1118 has already paid for once in ``read_gsas_prm``.
    # GSAS-II names an atom by its number, so a repeated label, or one that
    # cannot be a path segment, is legal there and renaming it loses nothing;
    # a phase here refuses one (WP-2140)
    renames = renamed_labels([site["label"] for site in sites],
                             [site["species"] for site in sites])
    for k, _, new in renames:
        sites[k]["label"] = new
    labels = [site["label"] for site in sites]
    if renames and diagnostics is not None:
        diagnostics.append(labels_renamed(named, chosen.name or "phase", renames, labels))
    try:
        a, b, c, alpha, beta, gamma = chosen.cell
        structure = rx.Structure(phases=[rx.Phase(
            name=chosen.name or "phase",
            space_group=symbol,
            cell=rx.Cell(
                a=rx.Parameter(value=a, min=1.0),
                b=rx.Parameter(value=b, min=1.0),
                c=rx.Parameter(value=c, min=1.0),
                alpha=rx.Parameter(value=alpha),
                beta=rx.Parameter(value=beta),
                gamma=rx.Parameter(value=gamma)),
            atoms=[rx.Atom(
                label=site["label"], species=site["species"],
                x=rx.Parameter(value=site["xyz"][0]),
                y=rx.Parameter(value=site["xyz"][1]),
                z=rx.Parameter(value=site["xyz"][2]),
                occ=rx.Parameter(value=site["occupancy"], min=0.0),
                biso=rx.Parameter(value=site["biso"]))
                for site in sites],
            texture=None if carried is None else rx.SphericalHarmonicTexture(
                order=carried[0],
                coefficients={name: rx.Parameter(value=c)
                              for name, c in carried[1].items()}),
            preferred_orientation=None if terms.march is None
            else rx.PreferredOrientation(
                axis=terms.march[1],
                r=rx.Parameter(value=terms.march[0], min=MARCH_R_MIN)),
            extinction=terms.extinction,
            microstrain=None if terms.strain is None
            else StephensStrain.from_values(terms.strain),
            lor_size=rx.Parameter(value=terms.size_deg or 0.0, min=0.0, unit="deg"),
            lor_strain=rx.Parameter(value=terms.strain_deg or 0.0, min=0.0,
                                    unit="deg"),
            scale=rx.Parameter(value=1e-3, min=0.0))])
    except ValueError as exc:
        raise Gsas2GpxError(
            f"{named}: phase {chosen.name!r} states values this build's "
            f"schema refuses ({exc}).  The file's own numbers are on "
            f"`model.phases`") from exc
    from ...crystallography.symmetry import check_phase_cell_ties
    try:
        check_phase_cell_ties(structure.phases[0], prefix="phases.0")
    except ValueError as exc:
        raise Gsas2GpxError(f"{named}: phase {chosen.name!r}: {exc}") from exc

    # a site whose own images coincide is one atom on its special position
    # (#1007), said here because this is the channel the schema lacks
    structure = merge_site_twins(structure, diagnostics=diagnostics,
                                 source=named)
    if diagnostics is not None:
        for raw, (canonical, places) in rewrites.items():
            choice = chosen.isotope.get(raw, _NATURAL)
            why = (f"The phase's General['Isotope'] sets isotope {choice} "
                   f"for that type."
                   if choice != _NATURAL and raw not in ("D", "T") else
                   "The label is now in IUCr spelling.")
            diagnostics.append(Diagnostic(
                level="info", code="GSAS2_GPX_SPECIES_NORMALISED",
                message=f"Species {raw!r} in {named} was read as "
                        f"{canonical!r}. {why}",
                where=[f"{_atom_paths.base(0, labels, i)}.species" for i in places]))
        if frozen:
            diagnostics.append(Diagnostic(
                level="info", code="GSAS2_GPX_COORDINATES_SYMMETRY_FIXED",
                message=(
                    f"{named}: {len(frozen)} site(s) carry GSAS-II's X refine "
                    f"flag but sit on fully fixed special positions "
                    f"({', '.join(sites[i]['label'] for i in frozen)})."),
                where=[f"{_atom_paths.base(0, labels, i)}.x" for i in frozen]))
        diagnostics.extend(texture_notes)
        _left_out(model, chosen, terms, diagnostics)
    return structure


def _select_histogram(model: Gsas2Model, dataset: int | None, where: str
                      ) -> tuple[Gsas2Histogram, str]:
    """The histogram ``dataset`` counts to, from 0, and the words naming it."""
    n = len(model.histograms)
    if not n:
        raise Gsas2GpxError(f"{where}: this project has no powder histogram, so "
                            f"it states no instrument")
    if dataset is None and n > 1 or dataset is not None and (
            isinstance(dataset, bool) or not isinstance(dataset, int)
            or not 0 <= dataset < n):
        have = "; ".join(f"dataset={k}: {h.name} ({h.kind or 'no type'})"
                         for k, h in enumerate(model.histograms))
        raise Gsas2GpxError(
            f"{where}: " + (f"this project has {n} histograms, and an instrument "
                            f"describes one. Pass dataset=N to read one"
                            if dataset is None else
                            f"dataset={dataset!r} names none of this project's {n} "
                            f"histogram{'' if n == 1 else 's'}, which are counted "
                            f"from 0") + f": {have}")
    hist = model.histograms[dataset or 0]
    return hist, f"{where}: histogram {hist.name!r}"


def to_instrument(model: Gsas2Model, instrument, *, dataset: int | None = None,
                  diagnostics: list[Diagnostic] | None = None):
    """The ``Instrument`` a ``.gpx``'s histogram states.

    Parameters
    ----------
    model
        The project as :func:`read_gsas2_gpx` read it.
    instrument
        What supplies everything the file does not, such as the background. A
        changed copy is returned, and the one passed in never changes. Its
        geometry is the file's kind: ``bragg_brentano`` for GSAS-II's
        Bragg-Brentano, any other for its Debye-Scherrer.
    dataset
        The histogram of a project that has several, counted from 0.
    diagnostics
        A list that gets one ``GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED``
        (``warning``) per term of the file the returned instrument computes
        differently, one ``GSAS2_GPX_ROUGHNESS_UNPHYSICAL`` (``warning``) for a
        roughness that strengthens the low angles, one ``GSAS2_GPX_PROFILE_ADJUSTED`` (``info``) per bound of the
        passed instrument widened and one for widths that go negative outside
        the range the file fits, and the notes :func:`~rietx.read_gsas2_instprm`
        gives on the same coefficients. ``None`` reads silently and returns the
        same instrument.

    Notes
    -----
    **The widths are the instrument's alone.** GSAS-II keeps the sample's size
    and strain per phase, and :func:`to_structure` puts them on the phase, as
    ``lor_size``, ``lor_strain`` or ``microstrain``. The two calls together
    give GSAS-II's widths.

    The file gives these, and each comes back held (``vary=False``). The first
    three are read by :func:`~rietx.read_gsas2_instprm`'s rules, and refused by
    them:

    - the wavelength, or the two of an X-ray doublet with ``I(L2)/I(L1)`` as
      the second line's weight, and the X-ray ``Polariz.``;
    - ``zero_shift``, GSAS-II's ``Zero`` in degrees with the same sign;
    - U, V, W, X, Y in degrees, and ``SH/L`` split evenly into ``axial_sl`` and
      ``axial_hl``;
    - on a Bragg-Brentano instrument, ``Shift`` (µm) as ``sample_displacement``
      (mm), scaled by the two goniometer radii so that the shift of each peak
      is the file's, and ``SurfRoughA`` and ``SurfRoughB`` as the a and b of
      ``RoughnessSuortti``;
    - on a capillary, ``Absorption`` as ``mu_r``.

    The background is the passed instrument's, and
    :func:`read_gsas2_gpx` reports the file's. Left out, each reported: a
    ``Transparency``, which no project has shown the unit of; and a capillary's
    ``DisplaceX`` and ``DisplaceY``. The peak positions stored in eleven projects have half the shift those numbers
    give in a twelfth, saved by a later GSAS-II.
    """
    from ...model.corrections import surface_roughness_suortti
    from ...schemas.instrument import (
        EmissionLine,
        Instrument,
        ProfileTCHZ,
        RoughnessSuortti,
    )
    from ..instrument_profile import _instprm_instrument

    if not isinstance(instrument, Instrument):
        raise TypeError(
            f"instrument must be a rietx.Instrument, which gives what the file "
            f"does not state, not {type(instrument).__name__}")
    hist, where = _select_histogram(model, dataset, model.path or "<model>")
    if not hist.constant_wavelength:
        raise Gsas2GpxError(
            f"{where}: is of type {hist.kind or 'unknown'}, and this call reads "
            f"the constant-wavelength types ({', '.join(CW_TYPES)}). For a "
            f"time-of-flight bank, save its instrument parameters from GSAS-II "
            f"and read them with rx.read_gsas2_instprm")
    kind, words, make = (
        ("neutron_cw", "neutron", "rx.Instrument.constant_wavelength_neutron")
        if hist.kind == "PNC" else
        ("xray_cw", "X-ray", "rx.Instrument.bragg_brentano or "
                             "rx.Instrument.debye_scherrer"))
    if instrument.source.kind != kind:
        raise Gsas2GpxError(
            f"{where}: Type {hist.kind} is constant-wavelength {words} data, and "
            f"the instrument passed has a {instrument.source.kind!r} source. "
            f"Pass a constant-wavelength {words} instrument, from {make}")
    if not isinstance(instrument.profile, ProfileTCHZ):
        raise Gsas2GpxError(
            f"{where}: the instrument passed has a "
            f"{type(instrument.profile).__name__} profile, and GSAS-II's "
            f"coefficients read into a ProfileTCHZ")
    plate = instrument.geometry.kind == "bragg_brentano"
    flat = "Bragg" in hist.geometry if hist.geometry else plate
    if flat != plate:
        raise Gsas2GpxError(
            f"{where}: is {hist.geometry}, and the instrument passed is "
            f"{instrument.geometry.kind!r}. The displacement, the absorption and "
            f"the axial divergence mean another thing there. Pass "
            + ("a bragg_brentano instrument" if flat else
               "an instrument of another geometry, such as debye_scherrer"))

    terms = {t.name: t.value for t in hist.terms}
    items = {"Type": hist.kind, **{k: repr(float(v)) for k, v in terms.items()
                                   if k not in ("Type", "Bank")}}
    try:
        stated = _instprm_instrument(items, _Named(where), diagnostics)
    except ValueError as exc:       # one error type per format
        raise Gsas2GpxError(str(exc)) from exc
    widths = {k: getattr(stated.profile, k).value for k in "uvwxy"}
    fitted = hist.limits
    inside, outside = judge_spans(negative_spans(**widths), fitted)
    if inside:
        raise Gsas2GpxError(
            f"{where}: the {' and the '.join(inside)}, inside the {fitted[0]:g} "
            f"to {fitted[1]:g}° the file fits. A negative width is not a shape. "
            f"Refine the instrument profile from rietx's own start instead")

    out = instrument.model_copy(deep=True)

    def hold(path: str, column: str, value: float, *, floored: bool = False) -> None:
        param = out
        for part in path.split("."):
            param = getattr(param, part)
        moved = hold_at(param, value, floored=floored)
        if moved and diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="GSAS2_GPX_PROFILE_ADJUSTED",
                where=[f"instrument.{path}"],
                message=(f"{where}: {column} gives {value:g}, " + "; and ".join(moved)
                         + ". The value is held (vary=False).")))

    if kind == "neutron_cw":
        hold("source.wavelength", "Lam", stated.source.wavelength.value, floored=True)
    else:
        out.source.lines = [EmissionLine.model_validate(line.model_dump())
                            for line in stated.source.lines]
        hold("source.polarization", "Polariz.", stated.source.polarization.value)
    hold("zero_shift", "Zero", stated.zero_shift.value)
    for name, value in widths.items():
        hold(f"profile.{name}", name.upper(), value, floored=name in "wx")
    if outside and diagnostics is not None:
        diagnostics.append(dip_outside(
            "GSAS2_GPX_PROFILE_ADJUSTED", where, outside,
            f"the {fitted[0]:g} to {fitted[1]:g}° the file fits" if fitted else
            "the range the file fits, which it does not state"))
    for name in ("axial_sl", "axial_hl"):
        hold(f"geometry.{name}", "SH/L", getattr(stated.geometry, name).value)

    def sample(name: str) -> float:
        entry = hist.sample.get(name)
        return entry.value if entry is not None else 0.0

    left: list[tuple[str, str, float | None, str | None]] = []
    geometry = out.geometry
    if flat:
        shift, radius = sample("Shift"), hist.gonio_radius
        if shift and not radius:
            left.append(("geometry.sample_displacement", (
                f"Shift = {shift:g} µm displaces the specimen, and the file "
                f"states no goniometer radius to turn it into an angle"), shift,
                "Refine instrument.geometry.sample_displacement."))
        elif shift or geometry.sample_displacement.value:
            hold("geometry.sample_displacement", "Shift", 1e-3 * shift
                 * float(geometry.goniometer_radius_mm) / float(radius or 1.0))
        if clear := sample("Transparency"):
            left.append(("geometry.sample_transparency", (
                f"Transparency = {clear:g} shifts the peaks as sin2θ, and no "
                f"project read so far shows its unit"), clear,
                "Refine instrument.geometry.sample_transparency."))
        elif geometry.sample_transparency.value:
            hold("geometry.sample_transparency", "Transparency", 0.0)
        rough_a, rough_b = sample("SurfRoughA"), sample("SurfRoughB")
        if not rough_b:             # at B = 0 the factor is 1 whatever A
            if geometry.surface_roughness is not None:
                left.append(("geometry.surface_roughness", (
                    "the file has no surface roughness, and the instrument passed "
                    "has one, which is kept"), None, None))
        else:
            start = hist.limits[0] if hist.limits else 5.0
            with np.errstate(all="ignore"):
                factor = float(surface_roughness_suortti(
                    np.array([max(start, 0.1)]), rough_a, rough_b)[0])
            if 0.0 < factor < math.inf:
                geometry.surface_roughness = RoughnessSuortti()
                hold("geometry.surface_roughness.a", "SurfRoughA", rough_a)
                hold("geometry.surface_roughness.b", "SurfRoughB", rough_b)
                # GSAS-II bounds neither, and real projects hold A at 1000
                if factor > 1.0 and diagnostics is not None:
                    diagnostics.append(Diagnostic(
                        level="warning", code="GSAS2_GPX_ROUGHNESS_UNPHYSICAL",
                        where=["instrument.geometry.surface_roughness"], value=factor,
                        message=(f"{where}: SurfRoughA {rough_a:g} and SurfRoughB "
                                 f"{rough_b:g} multiply the intensity at 2θ = "
                                 f"{start:g}° by {factor:.3g}, where a rough surface "
                                 f"weakens it. The pair is read as stated, because "
                                 f"the file's scale and B were fitted with it."),
                        suggestion=("Before you quote B or a phase fraction, set "
                                    "instrument.geometry.surface_roughness to None "
                                    "and refit.")))
            else:
                left.append(("geometry.surface_roughness", (
                    f"a surface roughness of A {rough_a:g} and B {rough_b:g} makes "
                    f"the intensity zero or negative inside the range fitted"),
                    rough_b, None))
    else:
        across, along = sample("DisplaceX"), sample("DisplaceY")
        if across or along:
            most = (f" and move peaks by up to "
                    f"{math.degrees(5e-4 * math.hypot(across, along) / hist.gonio_radius):.3f}"
                    f" or {math.degrees(1e-3 * math.hypot(across, along) / hist.gonio_radius):.3f}°"
                    if hist.gonio_radius else "")
            left.append(("geometry.capillary_offset_across_beam", (
                f"DisplaceX = {across:g} and DisplaceY = {along:g} µm put the "
                f"capillary off the centre{most}. GSAS-II's versions read the two "
                f"numbers by factors 2 apart, and the project does not say by which"),
                max(across, along, key=abs),
                f"Refine instrument.geometry.capillary_offset_across_beam from "
                f"{-5e-4 * across:.4g} mm and capillary_offset_along_beam from "
                f"{5e-4 * along:.4g} mm, or from twice both, with "
                f"goniometer_radius_mm set to the file's "
                f"{hist.gonio_radius or 0.0:g}. A cell refined without them is "
                f"biased."))
        else:
            for name, column in (("capillary_offset_across_beam", "DisplaceX"),
                                 ("capillary_offset_along_beam", "DisplaceY")):
                if getattr(geometry, name).value:
                    hold(f"geometry.{name}", column, 0.0)
        thick = sample("Absorption")
        if thick > 0.0 and geometry.kind == "debye_scherrer":
            geometry.mu_r = thick
        elif thick != (geometry.mu_r or 0.0):
            left.append(("geometry.mu_r", (
                f"Absorption = {thick:g} is the file's µR, and the instrument "
                f"passed is {geometry.kind!r} with mu_r = {geometry.mu_r}, which "
                f"is kept"), thick, None))
    if diagnostics is not None:
        diagnostics.extend(Diagnostic(
            level="warning", code="GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED",
            where=[f"instrument.{path}"], value=value,
            message=f"{where}: {message}.", suggestion=advice)
            for path, message, value, advice in left)
    return out


@dataclass(frozen=True)
class _Named:
    """What a reader of an ``.instprm`` calls its file, for a histogram."""

    name: str


def from_structure(structure, *,
                   diagnostics: list[Diagnostic] | None = None) -> str:
    """A phase CIF for GSAS-II's own importer — :func:`to_structure`'s inverse.

    GSAS-II has no text project format, so a model travels to it as the pair it
    imports: this CIF for the phases, and an ``.instprm``
    (:func:`~rietx.io.instrument_profile.write_gsas2_instprm`) for the machine.
    The cell, the symmetry items, the sites and their displacement parameters
    are the structure block's own parts (:mod:`rietx.io.cif.blocks`), and every
    tag is a ``gsas2`` row of :data:`rietx.io.cif.registry.TAGS`.  The file
    differs from that block in two ways, each measured on GSAS-II's importer
    (WP-1933, C-g; run offline at its commit ``6cce0570``):

    * ``_space_group_name_H-M_alt`` holds the symbol with **no setting
      suffix**.  GSAS-II takes it where the deprecated
      ``_symmetry_space_group_name_H-M`` is absent, and ``F d -3 m`` is the
      grammar its ``SpcGroup`` reads (WP-1118: 5.6.3 set a colon-suffixed
      symbol to ``P 1``).
    * The cell contents, the ``_atom_type`` loop and the site multiplicities
      are left out.  GSAS-II names a phase after ``_chemical_formula_sum``
      where the file states one, so the phase would lose its own name.  It
      checks a multiplicity before it moves an origin-1 phase to
      origin 2, and then warns of a disagreement that is not there.

    **The operations state the setting, because two readers disagree about one
    string** (WP-1118).  ``F d -3 m`` is two groups: GSAS-II resolves a bare
    two-origin symbol to origin choice **2** and calls choice 1 "a space group
    setting not compatible with GSAS-II", while gemmi resolves the same string
    to choice **1**.  ``_space_group_symop_operation_xyz`` needs no convention.
    GSAS-II checks its reading of the symbol against that loop, and
    :func:`~rietx.crystallography.cif.structure_from_cif` takes the group from
    it, so the round trip is exact.  ``_space_group_name_Hall`` names the same
    setting for a reader that takes it.

    **What no phase CIF states**, for any model: the refine flags, the phase
    scale and the sample broadening, so a GSAS-II project built from this file
    starts with its own.  What this model carries beyond that and loses (Stephens
    strain, preferred orientation, texture, extinction, restraints, a rigid
    body, a peak equation, intensities rietx does not take from the atoms) is named in
    ``GSAS2_CIF_FIELD_NOT_WRITTEN``, which is silent for a model carrying none
    (WP-2006 Ruling 9).
    An isotope other than deuterium is refused by name
    (:func:`gsas2_cif_species`), because GSAS-II's import reads it as a
    different element and says so only on stdout (issue #553). Every other
    species is written as the atom rietx computes: ``Cu+`` as ``Cu1+``, and
    an ion rietx's table lacks (``Fe+``) as the neutral element, named
    ``GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL``.
    A magnetic phase is refused instead (issue #470): the file would carry
    the magCIF loops, but GSAS-II's import drops them without a word, so a
    diagnostic here would be too quiet.
    """
    import gemmi

    from ...crystallography.symmetry import (
        get_spacegroup,
        refuse_distortion_modes,
        refuse_magnetic_phase,
        refuse_operation_list,
        refuse_parent_cell,
        refuse_propagation_vector,
        restate_in_hexagonal_axes,
        rhombohedral_restated_diagnostic,
        setting_alternatives,
    )
    from ..cif.blocks import (
        block_name,
        cell_pairs,
        site_rows,
        symmetry_items,
        write_operations,
        write_sites,
    )
    from ..cif.numbers import text
    from .export_loss import refuse_without_atoms

    refuse_without_atoms(structure, "write_gsas2_phase_cif()")
    doc = gemmi.cif.Document()
    rhombohedral: list[str] = []
    ambiguous: list[tuple[str, str]] = []
    deuterium: list[tuple[str, str]] = []
    taken_names: set[str] = set()
    for index, phase in enumerate(structure.phases):
        _refuse_non_finite(phase, index)
        _refuse_unquotable(phase, index)
        refuse_propagation_vector(
            phase, "a GSAS-II phase CIF",
            why="the tag that states one (_parent_propagation_vector) belongs "
                "to a magCIF, whose magnetic loops GSAS-II's CIF import drops "
                "without a warning (measured on GSAS-II 5.6.3)")
        refuse_operation_list(phase, "a GSAS-II phase CIF")
        refuse_distortion_modes(phase, "a GSAS-II phase CIF")
        refuse_parent_cell(phase, "a GSAS-II phase CIF")
        phase, restated = restate_in_hexagonal_axes(
            phase, "a GSAS-II phase CIF")
        if restated:
            rhombohedral.append(f"phases.{index}")
        # The block writer below does write the magCIF loops, but GSAS-II's
        # own CIF import (v5.6.3, scriptable `add_phase`, measured on MnF2)
        # reads that file back as a nuclear phase — no magnetic group, every
        # spin +1 — and says nothing, so writing it is the same silent drop
        # one program later.
        refuse_magnetic_phase(
            phase, "a GSAS-II phase CIF",
            why="GSAS-II's CIF import drops the file's magnetic loops without "
                "a warning (measured on GSAS-II 5.6.3)")
        # The species GSAS-II's importer reads as this site's (#553): a
        # refusal names the site. D is the one isotope respelling; a
        # digitless ion gains its 1 and an untabulated one loses its charge
        # (WP-1527).
        typed = []
        for j, atom in enumerate(phase.atoms):
            try:
                typed.append(gsas2_cif_species(atom.species))
            except ValueError as exc:
                raise ValueError(
                    f"{_atom_paths.base(index, phase.atoms, j)} ({atom.label!r}) in phase "
                    f"{phase.name!r}: {exc}") from None
        deuterium.extend((_atom_paths.base(index, phase.atoms, j), atom.species.strip())
                         for j, (atom, sp) in enumerate(
                             zip(phase.atoms, typed, strict=True))
                         if sp == "D")
        if typed != [atom.species for atom in phase.atoms]:
            phase = phase.model_copy(update={"atoms": [
                atom.model_copy(update={"species": sp})
                for atom, sp in zip(phase.atoms, typed, strict=True)]})
        sg = get_spacegroup(phase.space_group)
        resolved = sg.xhm()
        bare = resolved.split(":")[0]
        # every value formatted before the block exists, so a refusal leaves
        # no half-written block behind
        cell = cell_pairs(phase)
        sites = site_rows(phase)
        symmetry, triplets = symmetry_items(phase)
        block = doc.add_new_block(block_name(phase.name, index, taken_names))
        for tag, value in [*cell, *symmetry]:
            block.set_pair(tag, value)
        block.set_pair("_space_group_name_H-M_alt",
                       text("_space_group_name_H-M_alt", bare))
        write_operations(block, triplets)
        write_sites(block, *sites)
        # Asked of the **bare** symbol, which is what is being written: the
        # stored one may already name its setting, and that is exactly the
        # phase whose setting the bare tag cannot carry.
        taken, others = setting_alternatives(bare)
        # An R symbol's two settings are axis choices, and GSAS-II reads the
        # bare symbol on hexagonal axes as gemmi does (`SpcGroup("R -3 c")`
        # gives three centring vectors in 5.8.4, black box). A `:R` phase was
        # restated above, so only an origin choice is read two ways (#716).
        others = tuple(s for s in others if s.rpartition(":")[2] not in {"H", "R"})
        if others:
            note = f"{phase.name} is {resolved} and {bare} alone reads as {taken} here"
            if resolved == "P n -3:1":
                # its table of origin shifts spells this one key 'p n -3', so
                # the lookup misses (GSASIIspc.spg2origins, 5.6.3 to 2026-12-25)
                note += (", and GSAS-II imports it with wrong site multiplicities, "
                         "so restate it in origin 2 before writing")
            elif resolved.endswith(":1"):
                note += ", and GSAS-II moves its atoms to origin 2"
            ambiguous.append((f"phases.{index}.space_group", note))

    if diagnostics is not None:
        _report_cif(structure, ambiguous, diagnostics, deuterium)
        if rhombohedral:
            diagnostics.append(rhombohedral_restated_diagnostic(
                where=rhombohedral, level="info", code="GSAS2_CIF_RHOMBOHEDRAL_RESTATED",
                program="GSAS-II",
                lost="The crystal and its pattern are the same.",
                line="as hexagonal"))
        from ...crystallography.scattering import written_neutral_diagnostics
        diagnostics.extend(written_neutral_diagnostics(
            structure, level="info", code="GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL",
            program="GSAS-II"))
    return doc.as_string()


def gsas2_cif_species(species: str) -> str:
    """The ``_atom_site_type_symbol`` GSAS-II's CIF import reads as ``species``.

    Measured on GSAS-II 5.6.3's own importer (``GSASIIscriptable.add_phase``,
    run as a black box; issue #553): an ion in either order is taken as that
    ion (``Zr4+`` is stored ``Zr+4``), so it is written as it stands. Two
    spellings are not, and the importer's only notice is a line on stdout:

    * **an isotope**, which GSAS-II does not carry in the atom type at all. Its
      data-object docs put the choice in the phase's ``General["Isotope"]``,
      "dict of isotopes for each atom type", and a phase CIF has no tag the
      importer reads for it; ``7Li``, ``60Ni``, ``2H`` and ``7Li1+`` each came
      back as **H** ("Atom type 7li not found, using H"). The one isotope label
      it takes is ``D`` (b = 6.681 fm, Sears's 6.671), so ``2H`` is written as
      ``D``; every other isotope is refused by name.
    * **a digitless ion**: ``Cu+`` came back as **C** ("Atom type C+u not
      found, using C"). rietx computes the tabulated ion for it
      (:func:`~rietx.crystallography.scattering.written_species`, WP-1527), so
      it is written ``Cu1+``, which GSAS-II stores as ``Cu+1``.

    An ion rietx's table lacks is computed as the neutral atom, so ``Fe+`` is
    written ``Fe``, and :func:`from_structure` reports it as
    ``GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL``.
    """
    from ...crystallography.scattering import written_species

    written = written_species(species)[0]
    s = written.strip()
    if s in ("D", "2H"):
        return "D"
    m = re.fullmatch(r"(\d*)([A-Za-z]{1,2})(?:(\d*)([+-]))?", s)
    if m is None:
        return written
    mass, element, magnitude, sign = m.groups()
    if mass:
        raise ValueError(
            f"species {species!r} is an isotope, and GSAS-II's CIF import has "
            f"no tag for one: it keeps the isotope as a per-atom-type choice "
            f"in the phase's General['Isotope'], and it reads "
            f"{species!r} as hydrogen, saying so only on stdout (measured, "
            f"GSAS-II 5.6.3). Write the site as "
            f"{element + (magnitude or '') + (sign or '')!r} and choose "
            f"isotope {mass} for that type in GSAS-II (Phase > General > "
            f"Isotope), or use D for deuterium, the one isotope label it takes")
    return written


def _refuse_unquotable(phase, index: int) -> None:
    """A site name a CIF loop cannot carry, refused before the loop is built.

    The site loop (:func:`rietx.io.cif.blocks.site_rows`) adds a label and a species as **bare** loop
    values, so whitespace inside either splits one row into two and the block
    comes back "wrong number of values in loop" from any CIF reader, gemmi's
    included.  The ``.inp``, ``.pcr`` and ``.EXP`` writers each refuse the same
    shape by name, for the same reason one rank over.
    """
    for j, atom in enumerate(phase.atoms):
        site = _atom_paths.base(index, phase.atoms, j)
        for what, text in ((f"{site}.label", atom.label),
                           (f"{site}.species", atom.species)):
            if not text.strip() or any(ch.isspace() for ch in text):
                raise ValueError(
                    f"{what} is {text!r}, and a CIF loop carries a label and a "
                    f"species as bare values: whitespace inside one splits the "
                    f"row in two and no reader, GSAS-II's importer included, "
                    f"can parse the block back")


def _refuse_non_finite(phase, index: int) -> None:
    """A value ``repr`` would spell ``inf``, refused where it is still in hand.

    ``io/CLAUDE.md`` § Project writers' rule, and one of the two a CIF needs
    (:func:`_refuse_unquotable` is the other): every other shape this package
    can hold — an anisotropic site, a partial occupancy, a non-standard
    setting — GSAS-II's own importer reads.
    """
    numbers = [(f"phases.{index}.cell.{n}", getattr(phase.cell, n).value)
               for n in ("a", "b", "c", "alpha", "beta", "gamma")]
    for j, atom in enumerate(phase.atoms):
        site = _atom_paths.base(index, phase.atoms, j)
        for name in ("x", "y", "z", "occ", "biso"):
            numbers.append((f"{site}.{name}", getattr(atom, name).value))
        if atom.aniso is not None:
            numbers.extend(
                (f"{site}.aniso.{n}", v)
                for n, v in zip(("u11", "u22", "u33", "u12", "u13", "u23"),
                                atom.aniso.values(), strict=True))
    for path, value in numbers:
        if not math.isfinite(value):
            raise ValueError(
                f"{path} is {value!r}, and a file states numbers a program can "
                f"read: repr spells this 'inf' or 'nan' and no CIF reader "
                f"parses that")


def _carried_extras(phase) -> set[str]:
    """The optional terms of ``phase`` that change its pattern or its fit: a
    March r of 1, a texture or a strain block of zeros and an extinction of
    zero change neither, so a file without them loses nothing."""
    po, block, texture, extinction = (phase.preferred_orientation,
                                      phase.microstrain, phase.texture,
                                      phase.extinction)
    here = {
        "microstrain": block is not None and any(
            getattr(block, name).value != 0.0 for name in type(block).model_fields),
        "preferred_orientation": po is not None and po.r.value != 1.0,
        "texture": texture is not None and any(
            c.value != 0.0 for c in texture.coefficients.values()),
        "extinction": extinction is not None and extinction.value != 0.0,
        "restraints": bool(phase.restraints),
        "rigid_bodies": bool(phase.rigid_bodies),
        "peak_equations": bool(phase.peak_equations),
    }
    return {name for name, present in here.items() if present}


def _report_cif(structure, ambiguous: list[tuple[str, str]],
                diagnostics: list[Diagnostic],
                deuterium: list[tuple[str, str]] = ()) -> None:
    """What this CIF states in an unusual place, and what it cannot state."""
    if deuterium:
        respelled = [path for path, sp in deuterium if sp != "D"]
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_CIF_DEUTERIUM_AS_D",
            message=(
                f"{len(deuterium)} deuterium site(s) are written as D"
                + (f" ({', '.join(respelled)} respelled from 2H)"
                   if respelled else "")
                + ". GSAS-II scatters D at b = 6.681 fm and rietx uses "
                  "6.671 fm (Sears)."),
            where=[path for path, _ in deuterium]))
    if ambiguous:
        diagnostics.append(Diagnostic(
            level="info", code="GSAS2_CIF_SETTING_IN_OPERATORS",
            message=(
                f"{'; '.join(note for _, note in ambiguous)}. The file's "
                f"symmetry operations state the setting."),
            where=[path for path, _ in ambiguous]))
    # No phase CIF states the refine flags, the phase scale or the sample
    # broadening, for any model, so those are written down once in
    # write_gsas2_phase_cif's docstring and the help entry; the code names only
    # what this model carries and loses (WP-2006 Ruling 9)
    clauses = []
    extras = {
        "microstrain": "the Stephens anisotropic strain coefficients",
        "preferred_orientation": "the March-Dollase preferred orientation",
        "texture": "the spherical-harmonics texture",
        "extinction": "the primary-extinction coefficient",
        "restraints": "the soft restraints",
        "rigid_bodies": "the rigid bodies",
        "peak_equations": "the peak equations",
    }
    carried = [_carried_extras(p) for p in structure.phases]
    for name, what in extras.items():
        # a restraint across phases is the structure's, not a phase's (WP-1942)
        if any(name in c for c in carried) or (
                name == "restraints" and structure.restraints):
            clauses.append(what)
    # the export dialog's lines (WP-2378), per phase
    from .export_loss import PEAK_EQUATION, intensities_not_written, record

    intensities_not_written(diagnostics, structure, file="phase CIF",
                            program="GSAS-II", code="GSAS2_CIF_FIELD_NOT_WRITTEN")
    words = {"microstrain": "Anisotropic strain",
             "preferred_orientation": "Preferred orientation",
             "texture": "Spherical-harmonics texture",
             "extinction": "Extinction", "restraints": "Restraints",
             "rigid_bodies": "Rigid body", "peak_equations": PEAK_EQUATION}
    for i in range(len(structure.phases)):
        record(f"phases.{i}", "Refine flags")
        record(f"phases.{i}.scale", "Phase scale")
        record(f"phases.{i}", "Sample broadening")
        for name in extras:
            if name in carried[i]:
                record(f"phases.{i}.{name}", words[name])
    if structure.restraints:
        record("restraints", words["restraints"])
    if clauses:
        advice = []
        if clauses != [extras["peak_equations"]]:
            advice.append("Set these in GSAS-II before you compare results.")
        if extras["peak_equations"] in clauses:
            advice.append("rietx does not translate a peak equation into GSAS-II's "
                          "terms, so refine without one before you compare.")
        diagnostics.append(Diagnostic(
            level="warning", code="GSAS2_CIF_FIELD_NOT_WRITTEN",
            message="The phase CIF does not state " + ", ".join(clauses) + ".",
            suggestion=" ".join(advice),
            where=["phases"]))


def write_gsas2_phase_cif(structure, path: str | Path, *,
                          diagnostics: list[Diagnostic] | None = None) -> None:
    """Write the phase CIF GSAS-II imports.

    Parameters
    ----------
    structure
        The phases to write, one CIF data block each. A phase with a cell and no atoms
        is refused, and so is a magnetic one.
    path
        The file to write. An existing one is overwritten.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out.
        ``None`` collects none.

    Notes
    -----
    One data block per phase, which is what GSAS-II's importer offers a choice
    between.  See :func:`from_structure` for what crosses, and
    :func:`~rietx.write_gsas2_instprm` for the other half of the pair.
    """
    Path(path).write_text(from_structure(structure, diagnostics=diagnostics),
                          encoding="utf-8")


# ---------------------------------------------------------------------------
# The ``.instprm`` instrument-parameter file
# ---------------------------------------------------------------------------
#
# GSAS-II's other text format, and the only one it *writes* for someone else to
# read: a project is the binary ``.gpx`` above, while an instrument calibration
# travels as this.  The grammar lives here, beside the ``.gpx`` reader, for the
# reason ``projects/gsas.py`` holds the ``ICONS`` grammar the ``.EXP`` and
# ``.prm`` readers share — one record read two ways by two readers in one
# package is the thing this codebase most dislikes.  The ``Instrument`` this
# grammar is converted to and from lives in ``io/instrument_profile.py``, with
# the GSAS-I ``.prm`` pair it is the sibling of (WP-1118).
#
# Specification: GSAS-II's own ``GSASIIfiles.ReadInstprm``/``WriteInstprm``,
# read 2026-09-16 as **specification only**, which is the licence fence
# ``ATTRIBUTION.md`` records for GSAS-II.  No GSAS-II code is reproduced.

#: What GSAS-II's own reader tests the first line for, and the whole of that
#: test: ``if 'GSAS-II' not in instLines[0]: raise``.  A sniff here matches it
#: rather than the full header sentence, because real files write two different
#: headers (``#GSAS-II instrument parameter file; do not add/delete items!`` and
#: an older one adding ``or change order of items``) and both are this format.
INSTPRM_MARKER = "GSAS-II"

#: The header a single-bank file written here opens with, byte for byte what
#: GSAS-II writes for ``bank=None``.
INSTPRM_HEADER = ("#GSAS-II instrument parameter file; "
                  "do not add/delete items!")

#: The constant-wavelength keys, in the order GSAS-II's own importer builds
#: them (``GSASIIfiles.SetPowderInstParms``, with ``Bank`` appended after),
#: single line and doublet.  A file is one or the other: ``Lam`` and
#: ``Lam1``/``Lam2`` are alternatives, and the doublet carries the intensity
#: ratio the single line has no use for.  Nothing reads a file positionally,
#: so the order serves the *writer*.
#:
#: Corroborated in this repo rather than taken from the specification alone:
#: ``tests/data/gsas2_pbso4.gpx`` carries one histogram of each kind, and their
#: coefficient names are these two tuples exactly, in this order.
INSTPRM_CW_SINGLE: tuple[str, ...] = (
    "Type", "Lam", "Zero", "Polariz.", "U", "V", "W", "X", "Y", "Z",
    "SH/L", "Azimuth", "Bank")
INSTPRM_CW_DOUBLET: tuple[str, ...] = (
    "Type", "Lam1", "Lam2", "Zero", "I(L2)/I(L1)", "Polariz.", "U", "V", "W",
    "X", "Y", "Z", "SH/L", "Azimuth", "Bank")

#: The two sample kinds GSAS-II's ``Diff-type`` names, mapped onto this
#: package's :class:`~rietx.schemas.instrument.Geometry` kinds.  GSAS-II states
#: no third, so ``flat_plate_transmission`` has no spelling here and is refused
#: on the way out rather than written as one of these.
INSTPRM_DIFF_TYPES: dict[str, str] = {
    "Bragg-Brentano": "bragg_brentano",
    "Debye-Scherrer": "debye_scherrer",
}


@dataclass(frozen=True)
class InstprmBank:
    """One bank of an ``.instprm``: its number, and the items it states.

    ``number`` is ``None`` for a file whose header names no bank, which is what
    a single-detector calibration looks like.  ``items`` are the file's own key
    and value strings, unconverted: what a number *means* is the reader's
    question, not the grammar's, and a value GSAS-II leaves as text (``Diff-type``,
    ``InstrName``) is the same shape here as one that floats.
    """

    number: int | None
    items: dict[str, str]


def _instprm_bank_number(line: str) -> int | None:
    """The bank a ``#`` line opens, by GSAS-II's own reading of it.

    ``#Bank 6: GSAS-II instrument parameter file…`` is bank 6; a header with no
    ``Bank`` word opens the file's single unnumbered bank.  A malformed number
    is refused rather than skipped, because the alternative is reading one
    bank's coefficients under another bank's name.
    """
    if "Bank" not in line:
        return None
    field = line.split(":")[0].split()
    if len(field) < 2 or not field[1].lstrip("-").isdigit():
        raise ValueError(
            f"{line.strip()!r} opens a bank whose number this reader cannot "
            f"read; GSAS-II writes '#Bank <n>: …' and takes the integer after "
            f"the word")
    return int(field[1])


def read_instprm(text: str) -> tuple[InstprmBank, ...]:
    """Split an ``.instprm`` into its banks, keys and values.

    The grammar, and only the grammar: every value comes back as the file's own
    string.  Four rules, each GSAS-II's own and none of them guessed:

    * the **first line carries** ``GSAS-II``, which is the whole of that
      reader's file test;
    * a line beginning ``#`` opens a bank, numbered when it names one;
    * **every space is stripped** from a value line before it is read, so
      ``Gonio. radius`` is stored as ``Gonio.radius`` and a value never carries
      one;
    * one line may hold several items separated by ``;``, and a value delimited
      by ``'''`` or ``\"\"\"`` runs to its closing delimiter.

    Raises ``ValueError`` describing the line; the caller names the file, which
    is ``io/CLAUDE.md`` § Refusals' split between a parser and a reader.
    """
    lines = text.splitlines()
    # Read before the test, not inside the message: an empty file has no first
    # line, and indexing one there raised `IndexError` out of a reader whose
    # whole contract is a `ValueError` naming the file (``io/CLAUDE.md``
    # § Refusals).  A zero-byte file is the ordinary way a download fails.
    first = lines[0].strip() if lines else ""
    if not lines or INSTPRM_MARKER not in lines[0]:
        raise ValueError(
            f"the first line is {first!r} if there is one, and an "
            f"instrument-parameter file GSAS-II wrote opens on a header "
            f"carrying {INSTPRM_MARKER!r}")

    banks: list[InstprmBank] = []
    items: dict[str, str] = {}
    number: int | None = None
    opened = False
    il = 0
    while il < len(lines):
        line = lines[il]
        il += 1
        if line.startswith("#"):
            if opened:
                banks.append(InstprmBank(number=number, items=items))
                items = {}
            opened = True
            number = _instprm_bank_number(line)
            continue
        if not line.strip():
            continue
        delim = '"""' if '"""' in line else ("'''" if "'''" in line else "")
        if delim:
            key, _, rest = line.strip().partition(":")
            if rest.count(delim) >= 2:
                # Opened *and* closed on this line.  Scanning on for a closing
                # delimiter there is not swallows every item after it — the
                # whole rest of the bank, `Type` and the wavelength included —
                # into one value, and the bank is then refused for stating a
                # type it does state.
                items[key.strip()] = rest.replace(delim, "").strip()
                continue
            value = [rest.replace(delim, "")]
            while il < len(lines) and delim not in lines[il]:
                value.append(lines[il])
                il += 1
            if il < len(lines):
                value.append(lines[il].replace(delim, ""))
                il += 1
            items[key.strip()] = "\n".join(value).strip()
            continue
        for chunk in line.replace(" ", "").split(";"):
            if not chunk:
                continue
            key, sep, value = chunk.partition(":")
            if not sep:
                raise ValueError(
                    f"{line.strip()!r} is not one of this format's "
                    f"'item:value' lines")
            items[key] = value
    if opened:
        banks.append(InstprmBank(number=number, items=items))
    return tuple(banks)


def write_instprm(items: dict[str, str], *, bank: int | None = None) -> str:
    """Render items as ``.instprm`` text — :func:`read_instprm`'s inverse.

    ``bank`` writes the numbered header and the two-space indent GSAS-II uses
    for a multi-bank file, and ``None`` the plain header of a single-bank one.
    The values are strings because the *caller* owns how a number is spelled:
    this is a token format rather than a fixed-column one, so a value's own
    ``repr`` crosses exactly and there is no field budget to spend
    (``io/CLAUDE.md`` § Project writers).
    """
    if bank is None:
        head, indent = INSTPRM_HEADER, ""
    else:
        head, indent = f"#Bank {bank}: {INSTPRM_HEADER[1:]}", "  "
    rows = "".join(f"{indent}{k}:{v}\n" for k, v in items.items())
    return f"{head}\n{rows}"
