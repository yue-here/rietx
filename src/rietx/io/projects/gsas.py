"""GSAS-I ``.EXP`` experiment files: someone else's converged refinement.

An ``.EXP`` is GSAS's whole experiment — the phases, the histograms, the
profile and background coefficients, and the refine flag on every one of them.
That last part is the reason this reader exists.  A CIF carries the converged
coordinates and a raw file carries the pattern, but neither says **which
parameters were free**, and that is the protocol: two refinements of one
specimen that free different sets are different experiments.  Before this
module the repo's own ``tests/test_acceptance_fap.py`` carried that protocol as
constants somebody read out of ``FAP.EXP`` by hand.

**The file is a card index, not a text file.**  Each record is exactly 80
characters, terminated by CR LF, and begins with a 12-character key by which
GSAS fetched it; the payload is read in fixed Fortran format from column 12.
Records are in alphabetical order by key because the key *is* the index.  Two
consequences this reader is built on:

* **Every field is read by column, never by splitting on whitespace.**  A
  fixed-format record whose optional numeric fields are blank collapses under
  ``str.split()`` into a shorter list whose entries then mean something else.
  ``ICONS`` is the record where that bites: its layout is
  ``LAM1 LAM2 ZERO [IREF] [IDAMP] POLA IPOLA KRATIO``, and a file that leaves
  ``IREF``/``IDAMP`` blank splits into six tokens that happen to line up, while
  one that writes ``IDAMP`` splits into seven that do not.  ``INST_XRY.PRM``
  and ``11bm_gsas.prm`` in ``tests/data`` are one of each.  **The record is
  GSAS's, not this file kind's**, so :func:`read_icons`,
  :func:`read_prcf_header` and :func:`split_records` are public and
  ``io/instrument_profile.py``'s ``.prm`` reader calls them: two readers
  parsing one record is how they come to disagree about it, which they did
  until WP-1118.
* **A record after the ``ZZZZZZZZZZZZ`` terminator is still a record.**  GSAS
  appends a history line past the end marker, so the terminator bounds nothing
  and is read as a record like any other.

**What "what the file stated" means here.**  Following ``TopasModel`` one
module over, :class:`GsasModel` is what the file says and not yet a
:class:`~rietx.schemas.Structure`: the caller decides which phase to take and
what to do with the histogram facts a ``Structure`` cannot hold.  A value the
file omits arrives as ``None`` rather than as a default, because a default
reads as an answer (WP-1076).

**Profile coefficients are named per function type, and the types disagree.**
CW function 2's fourth coefficient is ``LX`` and function 3's fourth is ``GP``,
so an index-to-name map that did not ask the type would mis-assign every width
in the file.  :data:`CW_PROFILE_COEFFICIENTS` is that map, and the coefficients
of a type this module cannot name keep their positions for names (``#1``) and
carry no unit.  A phase that used such a type is reported.  An unused default
set is not, since GSAS copies every set of the instrument file into the ``.EXP``.

**Two places where the specification contradicts itself, settled by GSAS's own
output.**  Both are recorded here because the next reader of the manual will
meet them:

* The CW function 2 paragraph lists eighteen coefficients twice, once as
  physics symbols (``… Ts, As, P, Ss, Ye …``) and once as GSAS names
  (``… trns, asym, shft, GP, stec …``), and the two are **transposed at
  positions 8 and 9**: ``shft`` is the sample shift Ss and ``GP`` is the
  Gaussian Scherrer term P.  GSAS's own EXPEDT listing prints ``#8(shft)``
  and ``#9(GP)``, and ``FAP.EXP`` puts its converged 4.90166 at index 8 where
  the refinement's sample displacement belongs.  The name tuple is authoritative
  and the physics tuple is the typo.  Function 3's two tuples agree, which is
  what shows this to be a slip rather than a convention.
* The ``ATmmmB`` key template is printed one space short of twelve characters.
  Real files write the full twelve.  Keys are matched by their fixed fields
  here, not by the manual's template string.

**Units are centidegrees** for constant-wavelength data (the manual says so for
the pattern axis, and the sample-shift relation ``s = -πR·Ss/36000`` carries the
factor of 100 for the coefficients).  A term this module can name gets its value
in degrees beside the file's own number; one whose unit is compound — the
Stephens-like ``L11…L23``, which multiply ``d²`` — is carried in the file's
units alone with :attr:`GsasProfileTerm.degrees` ``None``.

Specification: Larson, A. C. & Von Dreele, R. B. (2004), *GSAS — General
Structure Analysis System*, Los Alamos National Laboratory Report LAUR 86-748,
§ "File Structures in GSAS" for the records and § "CW profile functions" for the
coefficient names.  Record keys, column offsets and coefficient names are
specification facts (``io/CLAUDE.md`` § Adding a format); no GSAS or GSAS-II
source was consulted.  See ``ATTRIBUTION.md``.
"""

from __future__ import annotations

import contextvars
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from ... import _atom_paths
from ...crystallography.symmetry import setting_diagnostics
from ...crystallography.twins import labels_renamed, merge_site_twins, renamed_labels
from ...model.profiles.caglioti import GAUSSIAN_VARIANCE_TO_FWHM_SQUARED
from ...schemas.common import Diagnostic
from .coverage import Stance
from .import_loss import (
    Item,
    corrections_left_out,
    listed,
    polarization_left_out,
    polarization_unread,
    settings_left_out,
)

if TYPE_CHECKING:
    from ...schemas import Structure

#: One record: 80 characters, of which the first 12 are the fetch key.
RECORD_BYTES = 80
KEY_BYTES = 12

#: The record GSAS writes to mark the end of the index.  It bounds nothing —
#: a history line is appended after it — so this is recognised and then ignored.
TERMINATOR = "ZZZZZZZZZZZZ"

#: Which edition of the format this reader was written against.  Stated rather
#: than implied, so extending it to another is a declared piece of work.
SPEC = "Larson & Von Dreele (2004), GSAS, LAUR 86-748 (rev. 2004-09-26)"

#: The nine characteristic anodes ``IRAD`` selects among, in the manual's order.
#: ``0`` means "not one of these nine", which is a statement and not an absence.
IRAD_ANODES: tuple[str, ...] = ("Cr", "Fe", "Cu", "Mo", "Ag", "Ti", "Co", "Ta", "W")

#: Coefficient names per constant-wavelength profile function, from the
#: manual's own naming sentences.  **The order differs between types** — type 2
#: has ``LX`` fourth and type 3 has ``GP`` fourth — which is why this is keyed
#: by type and why the coefficients of a type absent from here stay unnamed.
#:
#: Types 4 and upward are deliberately absent.  The manual describes type 4 as
#: "between 14 and 27 coefficients … ``S400``, etc.", which does not enumerate
#: a layout, and there is no file in this repo to corroborate one against.
CW_PROFILE_COEFFICIENTS: dict[int, tuple[str, ...]] = {
    1: ("U", "V", "W", "asym", "F1", "F2"),
    2: ("GU", "GV", "GW", "LX", "LY", "trns", "asym", "shft", "GP",
        "stec", "ptec", "sfec", "L11", "L22", "L33", "L12", "L13", "L23"),
    3: ("GU", "GV", "GW", "GP", "LX", "LY", "S/L", "H/L", "trns", "shft",
        "stec", "ptec", "sfec", "L11", "L22", "L33", "L12", "L13", "L23"),
}

#: Power of centidegrees each named coefficient carries, for the conversion to
#: degrees.  A variance term is 2, a width or a position shift is 1, a ratio is
#: 0.  A name absent from here has a compound unit this module does not convert
#: (``L11``…``L23`` multiply ``d²``), and its ``degrees`` is ``None`` — an
#: absent conversion rather than an identity one, which would read as an answer.
CW_CENTIDEG_POWER: dict[str, int] = {
    "U": 2, "V": 2, "W": 2, "F2": 2,
    "GU": 2, "GV": 2, "GW": 2, "GP": 2,
    "LX": 1, "LY": 1, "trns": 1, "shft": 1, "asym": 1, "F1": 1,
    "stec": 1, "ptec": 1, "sfec": 1,
    "S/L": 0, "H/L": 0, "eta": 0,
}


def gaussian_fwhm_squared_degrees(term: "GsasProfileTerm") -> float:
    """``term`` (``GU``, ``GV`` or ``GW``) as a coefficient of the Gaussian
    FWHM² in degrees², which is what ``ProfileTCHZ.u/v/w`` hold.

    GSAS-I's ``GU``, ``GV`` and ``GW`` are the coefficients of a Gaussian
    *variance*, σ² = GU tan²θ + GV tanθ + GW (+ GP / cos²θ), in centidegrees²
    (Larson & Von Dreele 2004, § "CW profile functions", profile functions 3
    and 4: "The Gaussian variance of the peak, σ², varies with 2Θ as …").
    Γ² = 8 ln 2 · σ², so a ``GU/GV/GW`` in degrees² becomes a ``u/v/w`` by
    :data:`~rietx.model.profiles.caglioti.GAUSSIAN_VARIANCE_TO_FWHM_SQUARED`.
    :attr:`GsasProfileTerm.degrees` keeps the quantity the file states (a
    variance), as :attr:`~rietx.io.projects.gsas2.Gsas2Term.degrees` does for
    ``.gpx``.
    """
    if term.name not in ("GU", "GV", "GW") or term.degrees is None:
        raise ValueError(f"{term.name!r} is not a Gaussian variance coefficient "
                         f"(GU, GV, GW)")
    return term.degrees * GAUSSIAN_VARIANCE_TO_FWHM_SQUARED


class GsasExpError(ValueError):
    """A ``.EXP`` this reader will not read, naming the file and the reason.

    A project reader refuses where a pattern reader would repair: its answer is
    a whole model, and a caller cannot see which part of it came from the file
    (``io/CLAUDE.md`` § Project readers).
    """


class _UnreadableField(GsasExpError):
    """A non-blank fixed-width field that is not a number, before the file is named.

    :func:`_num` knows the record and the columns but not the file, so it raises
    this and :func:`_naming_the_file` puts the file's name in front at the
    reader's boundary.
    """


#: The optional fields :func:`_num` read as absent because they overflowed,
#: as ``(record key, first card column, end card column)``.  A list only
#: inside a reader :func:`_naming_the_file` wraps; ``None`` outside one.
_OVERFLOWS: contextvars.ContextVar[list[tuple[str, int, int]] | None] = (
    contextvars.ContextVar("gsas_overflows", default=None))


def _naming_the_file(error: type[ValueError]):
    """Re-raise an :class:`_UnreadableField` as ``error``, the file named first,
    and report every optional field :func:`_num` read as an overflow.

    One wrapper at each reader's entry point rather than a ``path=`` threaded
    through every field read: the ``.EXP`` and ``.prm`` readers share
    :func:`read_icons` and :func:`read_prcf_header`, and each owns its own
    refusal type.  The overflows go on the reader's own ``diagnostics=`` list
    as ``GSAS_FIELD_OVERFLOW``, after whatever the reader appended itself.
    """
    import functools

    def wrap(reader):
        @functools.wraps(reader)
        def read(path, *args, **kwargs):
            overflows: list[tuple[str, int, int]] = []
            token = _OVERFLOWS.set(overflows)
            try:
                result = reader(path, *args, **kwargs)
            except _UnreadableField as exc:
                raise error(f"{Path(path).name}: {exc}") from None
            finally:
                _OVERFLOWS.reset(token)
            diagnostics = kwargs.get("diagnostics")
            if diagnostics is not None:
                name = Path(path).name
                for key, lo, hi in overflows:
                    diagnostics.append(Diagnostic(
                        level="warning", code="GSAS_FIELD_OVERFLOW",
                        message=(
                            f"{name}: record {key!r} holds only asterisks in "
                            f"columns {lo}-{hi}, a Fortran overflow. The "
                            f"field is optional and is read as absent."),
                        where=[key]))
            return result
        return read
    return wrap


class _Payload(str):
    """A record's payload that remembers its key.

    A refusal of one field has to say which record the field is on, and a
    field read gets only the payload.  Slicing gives back a plain ``str``, so
    the key goes no further than the payload :func:`split_records` returned.
    """

    key: str

    def __new__(cls, text: str, key: str):
        obj = super().__new__(cls, text)
        obj.key = key
        return obj


@dataclass(frozen=True)
class GsasProfileTerm:
    """One profile coefficient: what it is called, what it is, and its flag.

    ``value`` is the file's own number in the file's own units.  ``degrees`` is
    the same quantity in degrees where the unit is a plain power of
    centidegrees, and ``None`` where it is not — never a silent identity.
    """

    name: str
    value: float
    refined: bool
    #: index in the file's coefficient list, 1-based as GSAS numbers them
    index: int
    degrees: float | None = None


@dataclass(frozen=True)
class GsasProfile:
    """A ``PRCF`` block: the profile function, its coefficients and its flags."""

    function: int
    n_coefficients: int
    cutoff: float
    damping: int
    terms: tuple[GsasProfileTerm, ...]

    def by_name(self) -> dict[str, GsasProfileTerm]:
        """The terms keyed by GSAS's own name for them."""
        return {t.name: t for t in self.terms}

    @property
    def refined_names(self) -> tuple[str, ...]:
        """The coefficients this histogram/phase refined, in file order."""
        return tuple(t.name for t in self.terms if t.refined)


@dataclass(frozen=True)
class GsasBackground:
    """A ``BAKGD`` block: which of GSAS's background functions, and its terms.

    ``function`` is GSAS's own numbering, whose members are not all polynomials
    — 5 is a reciprocal-Q expansion for air scatter and 7 is linear
    interpolation — so it is carried as a number and named in
    :data:`BACKGROUND_FUNCTIONS` rather than mapped onto a rietx background,
    which would be inventing a correspondence.
    """

    function: int
    n_coefficients: int
    coefficients: tuple[float, ...]
    refined: bool
    damping: int


#: What each GSAS background function is, in this package's words.  Used to
#: name the function in a diagnostic; 3 and 9 are vacant in the manual.
BACKGROUND_FUNCTIONS: dict[int, str] = {
    1: "shifted Chebyshev polynomial of the first kind",
    2: "cosine Fourier series with a leading constant",
    4: "exponential expansion in Q², for thermal diffuse scattering",
    5: "reciprocal expansion in Q², for low-angle air scatter",
    6: "a mixture of functions 4 and 5",
    7: "linear interpolation between terms equally spaced in 2θ",
    8: "linear interpolation between terms equally spaced in 1/2θ",
}


@dataclass(frozen=True)
class GsasAtom:
    """One ``AT`` pair: the site, and which of its parameters were free.

    GSAS states the refine flags as **letters** on the second record — ``X``
    means the coordinates refined, ``U`` the displacement, ``F`` the occupancy
    — so a blank is the file saying "held" rather than the file saying nothing.
    """

    label: str
    species: str
    x: float
    y: float
    z: float
    occupancy: float
    multiplicity: int
    #: ``Uiso`` in Å², or ``None`` for an anisotropic site
    uiso: float | None
    #: ``U11 U22 U33 U12 U13 U23`` in Å², or ``None`` for an isotropic site
    uij: tuple[float, float, float, float, float, float] | None
    refine_occupancy: bool
    refine_xyz: bool
    refine_u: bool
    #: damping codes for occupancy, coordinates and displacement
    damping: tuple[int, int, int]

    @property
    def anisotropic(self) -> bool:
        return self.uij is not None


@dataclass(frozen=True)
class GsasCell:
    """The ``ABC``/``ANGLES`` pair, their esds, and the one refine flag.

    GSAS refines the cell as reciprocal metric tensor elements under a single
    flag, so there is one ``refined`` for the whole cell rather than six.
    """

    a: float
    b: float
    c: float
    alpha: float
    beta: float
    gamma: float
    refined: bool
    damping: int
    esd_a: float | None = None
    esd_b: float | None = None
    esd_c: float | None = None
    esd_alpha: float | None = None
    esd_beta: float | None = None
    esd_gamma: float | None = None
    volume: float | None = None
    volume_esd: float | None = None


@dataclass(frozen=True)
class GsasPhase:
    """One ``CRS`` block: a phase as the file states it."""

    number: int
    name: str
    space_group: str
    cell: GsasCell
    atoms: tuple[GsasAtom, ...]
    #: GSAS's phase type: 1 nuclear, 2 and 3 magnetic, 4 macromolecular.
    #: ``None`` where the file states no ``EXPR NPHAS`` record, which is the
    #: honest empty state rather than a default of 1 (WP-1076).  Defaulting to
    #: nuclear reads as an *answer* about a file that said nothing, and it is
    #: the one answer that silences the magnetic refusal — whose whole argument
    #: is that the nuclear half would look complete
    kind: int | None = None
    #: the ``CHMF`` unit-cell contents, per species
    formula: tuple[tuple[str, float], ...] = ()

    @property
    def magnetic(self) -> bool:
        return self.kind in (2, 3)


@dataclass(frozen=True)
class GsasIcons:
    """One ``ICONS`` record, read by column: the source and its constants.

    ``ICONS`` is not a ``.EXP`` record — it is a **GSAS** record, written the
    same way into an experiment file's ``HST`` block and into an
    instrument-parameter file's ``INS`` block, so both readers in this package
    get it from here rather than each parsing it (WP-1118).  The layout is
    ``3F10.0`` ``LAM1 LAM2 ZERO``, ``2X``, ``3A1`` refine flags, ``4X``,
    ``I1`` damping, ``F10.0`` ``POLA``, ``I5`` ``IPOLA``, ``F10.0`` ``KRATIO``.

    Reading it by column is the whole point.  A file that leaves ``IREF`` and
    ``IDAMP`` blank splits into six tokens that happen to land on the right
    meanings; one that writes ``IDAMP`` splits into seven that do not, and
    ``tests/data`` holds one of each (``11bm_gsas.prm`` and ``INST_XRY.PRM``).
    Polarization and a Kα2/Kα1 ratio are both conventionally 0.5 and sit two
    fields apart, so a reader that takes the wrong one agrees with the right
    one on some files and disagrees on others.

    Every field is ``None`` where the record leaves it blank, because a field
    GSAS did not write is not a field holding zero (WP-1076).
    """

    lam1: float | None
    lam2: float | None
    zero: float | None
    refine_zero: bool
    damping: int | None
    polarization: float | None
    polarization_type: int | None
    ka2_ratio: float | None

    @property
    def wavelengths(self) -> tuple[float, ...]:
        """The lines this record states, primary first, dropping blanks and zeros.

        ``LAM2 = 0`` *is* "no second line", which is why a zero drops out here
        rather than arriving as a wavelength of zero.
        """
        return tuple(w for w in (self.lam1, self.lam2) if w)


def read_icons(payload: str, *,
               required: tuple[str, ...] = ()) -> GsasIcons:
    """Read one ``ICONS`` payload — the record past its 12-byte key.

    ``required`` names the fields the caller refuses when blank, so that one
    which overflowed is refused as an overflow (:func:`_num`) rather than
    arriving as ``None`` and being refused as blank.
    """
    return GsasIcons(
        lam1=_num(payload, 0, 10, required="lam1" in required),
        lam2=_num(payload, 10, 10),
        zero=_num(payload, 20, 10),
        # the three refine flags sit at 32-35; the zero-point's is the third
        refine_zero=_flag(payload, 34),
        damping=_int(payload, 39, 1),
        polarization=_num(payload, 40, 10,
                          required="polarization" in required),
        polarization_type=_int(payload, 50, 5),
        ka2_ratio=_num(payload, 55, 10),
    )


@dataclass(frozen=True)
class GsasHistogram:
    """One ``HST`` block: the machine, the pattern it points at, and the fit.

    Wavelengths, polarization and the Kα2/Kα1 ratio come off ``ICONS`` by
    column, through :func:`read_icons`.  ``ka2_ratio`` is ``None`` where the
    field is blank, which is a file that states no ratio — not one that states
    zero, and not the 0.5 that sits one field earlier in ``FAP.EXP`` as the
    *polarization*.
    """

    number: int
    #: GSAS's four-character ``HTYP``, e.g. ``PXC`` for powder X-ray CW
    kind: str
    data_file: str | None
    instrument_file: str | None
    bank: int | None
    wavelengths: tuple[float, ...]
    zero: float
    refine_zero: bool
    polarization: float | None
    polarization_type: int | None
    ka2_ratio: float | None
    anode: str | None
    excluded_regions: tuple[tuple[float, float], ...]
    two_theta_range: tuple[float, float] | None
    n_channels_total: int | None
    n_channels_used: int | None
    scale: float | None
    refine_scale: bool
    background: GsasBackground | None
    #: the histogram's own default profile sets, from the instrument file
    default_profiles: tuple[GsasProfile, ...] = ()
    rwp: float | None = None
    rp: float | None = None

    @property
    def is_powder(self) -> bool:
        return self.kind[:1] == "P"

    @property
    def is_constant_wavelength(self) -> bool:
        return self.kind[2:3] == "C"


@dataclass(frozen=True)
class GsasHap:
    """One ``HAP`` block: what a phase did in one histogram.

    The profile coefficients that were actually refined live here rather than
    on the histogram, because GSAS refines them per phase-and-histogram pair.
    """

    phase: int
    histogram: int
    phase_fraction: float | None
    refine_phase_fraction: bool
    profile: GsasProfile | None
    #: March-Dollase rows: (coefficient, (h, k, l), refined, kind).  **Read at
    #: ``FAP.EXP``'s layout, not the manual's.**  The manual prints ``PREFO`` as
    #: ``4F10.5, 4X, A1, 2I5`` (flag at payload column 44, integers at 45 and
    #: 50); the one file here writes five ``F10`` fields, ``3X``, two flag
    #: letters and two ``I5``, and the two disagree.  This reads the file's:
    #: the flag at 53, the integer at 55.  A record in the manual's layout
    #: therefore reads its flag as ``False`` (column 53 falls inside its second
    #: ``I5``).  Which quantity the first letter and first integer are is not
    #: established by any file here, and nothing downstream reads either.
    #: **So the ratio is named at the build and not carried** (WP-1911).  LAUR
    #: 86-748 p. 136 prints the correction as rietx computes it, then a second
    #: form for an axis along the beam and a sum over several axes.  One field
    #: chooses between the forms, and no public file with a ratio other than 1
    #: and a computed pattern says which.  GSAS-II's importer of an ``.EXP``
    #: (``ReadEXPPhase``) reads the harmonic records alone.
    preferred_orientation: tuple[tuple[float, tuple[float, float, float], bool, int], ...] = ()
    extinction: float | None = None
    refine_extinction: bool = False


@dataclass(frozen=True)
class GsasModel:
    """What a ``.EXP`` states.

    Deliberately not a :class:`~rietx.schemas.Structure` yet — the file states
    a whole experiment, and which phase and which histogram a caller wants is
    the caller's question.  Instrument facts (wavelengths, the profile
    coefficients and their flags, the excluded regions) are read off
    :attr:`histograms` and :attr:`hap`; a ``Structure`` cannot carry them, and
    inventing fields for them here would be the union-with-blanks that
    ``ProjectModel`` exists to avoid.
    """

    title: str = ""
    version: int | None = None
    phases: tuple[GsasPhase, ...] = ()
    histograms: tuple[GsasHistogram, ...] = ()
    #: keyed ``(phase number, histogram number)``
    hap: dict[tuple[int, int], GsasHap] = field(default_factory=dict)
    #: the run's own converged figures
    rwp: float | None = None
    rp: float | None = None
    #: GSAS's ``GDNFT`` figure, which is **reduced χ²** and not its root — the
    #: record states so in words.  GSAS-II is *not* the same convention, which
    #: this field claimed until WP-1118 measured it: its ``Rvals['GOF']`` is the
    #: **square root** of reduced χ²
    reduced_chi2: float | None = None
    n_variables: int | None = None
    n_observations: int | None = None
    path: str | None = None
    #: One line per thing the **read** could not carry across, in this
    #: package's words.  On the model rather than only on the ``diagnostics``
    #: channel for ``TopasModel.skipped_blocks``' reason: a fact about the
    #: answer should not depend on the caller having asked for messages.
    unsupported: tuple[str, ...] = ()

    def histogram(self, number: int | None = None) -> GsasHistogram:
        """The histogram numbered ``number``, or the only one there is.

        Raises rather than picking when a file carries several and the caller
        named none: which histogram's wavelength is "the" wavelength is not a
        question this reader may answer for someone (``io/CLAUDE.md``'s
        ``scan=`` rule, one registry over).
        """
        if number is not None:
            for h in self.histograms:
                if h.number == number:
                    return h
            have = ", ".join(str(h.number) for h in self.histograms) or "none"
            raise GsasExpError(
                f"{self.path or '<model>'}: no histogram {number} — this file "
                f"carries {have}")
        if len(self.histograms) == 1:
            return self.histograms[0]
        if not self.histograms:
            # "pass histogram=N" is no advice about a file that carries none,
            # and this is the shape a .EXP written before any data was loaded
            # really has
            raise GsasExpError(
                f"{self.path or '<model>'}: states no histograms at all — "
                f"there is no wavelength, no range and no profile to read.  "
                f"The phases are on `model.phases`")
        have = ", ".join(f"{h.number} ({h.kind})" for h in self.histograms)
        raise GsasExpError(
            f"{self.path or '<model>'}: {len(self.histograms)} histograms "
            f"({have}) and none named — pass histogram=N.  Which one's "
            f"wavelength is the experiment's is not a question this reader "
            f"can answer for you")

    def profile(self, *, phase: int | None = None,
                histogram: int | None = None) -> GsasProfile:
        """The refined profile for one phase-and-histogram pair.

        This is where the protocol lives: the coefficient values *and* which of
        them GSAS was free to move.
        """
        hist = self.histogram(histogram).number
        if phase is None:
            phases = [p for (p, h) in self.hap if h == hist]
            if len(phases) != 1:
                raise GsasExpError(
                    f"{self.path or '<model>'}: histogram {hist} has "
                    f"{len(phases)} phases and none named — pass phase=N")
            phase = phases[0]
        entry = self.hap.get((phase, hist))
        if entry is None or entry.profile is None:
            raise GsasExpError(
                f"{self.path or '<model>'}: no profile coefficients for phase "
                f"{phase} in histogram {hist}")
        return entry.profile


def _records(path: Path) -> list[tuple[str, str]]:
    """Every ``(key, payload)`` in the file, in file order.

    Decoding is ``latin-1`` because the payload is a byte field — a stray high
    byte in a title must not fail the read of a numeric record.  The splitting
    itself is :func:`split_records`, shared with the ``.prm`` reader.
    """
    raw = path.read_bytes()
    if not raw:
        raise GsasExpError(f"{path.name}: the file is empty")
    return split_records(raw.decode("latin-1"))


def split_records(text: str) -> list[tuple[str, str]]:
    """Split GSAS card-index text into ``(12-byte key, payload)`` pairs.

    The card index is the format, not the file kind: an experiment file and an
    instrument-parameter file are both a list of 80-column records, each a
    12-character key by which GSAS fetched it and a fixed-format payload from
    column 12.  Both readers in this package split here, so a payload offset
    means the same thing in either (WP-1118).

    Real files terminate their records with CR LF and some do not terminate
    them at all, so both are read: the text is split on line breaks where there
    are any, and sliced into 80-character cards where there are none.  Blank
    records are dropped; short ones are not padded, since :func:`_num` reads a
    missing field as the blank it is.

    **The split is on CR and LF by name**, not ``str.splitlines()``, which also
    breaks on ``\\x0b`` and on ``\\x85`` — a byte cp1252 spells ``…``.  One of
    those in a ``DESCR`` title splits that card in two, and the halves are then
    read as records with keys the file never wrote.  ``registry._matches_gsas_exp``
    measures the *bytes* for this reason (``bytes.splitlines`` breaks on CR and
    LF alone), so reading the text more loosely here would let the sniff accept
    a file this function then mis-splits.
    """
    if "\n" in text or "\r" in text:
        flat = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = [ln for ln in flat.split("\n") if ln.strip()]
    else:
        lines = [text[i:i + RECORD_BYTES]
                 for i in range(0, len(text), RECORD_BYTES)]
        lines = [ln for ln in lines if ln.strip()]
    return [(ln[:KEY_BYTES], _Payload(ln[KEY_BYTES:], ln[:KEY_BYTES]))
            for ln in lines]


def _is_overflow(field: str) -> bool:
    """Whether a fixed-width field is a Fortran formatted-output overflow.

    A Fortran ``Fw.d`` or ``Iw`` edit descriptor given a value too wide for
    ``w`` columns writes ``w`` asterisks instead.  So a field whose every
    column is ``*`` is not garbage: the writer had a value and ran out of room
    for it.  Two columns is the floor, since one ``*`` is as likely a stray.
    """
    return len(field) >= 2 and field == "*" * len(field)


def _num(payload: str, start: int, width: int, *,
         required: bool = False, edit: str = "F") -> float | None:
    """One fixed-width numeric field, or ``None`` when it is blank.

    Blank is the distinction this whole reader rests on: a field GSAS did not
    write is not a field holding zero.  So a field that is **written and is not
    a number** is refused, never read as ``None``.  Reading it as ``None`` would
    turn a misaligned or corrupt record into a field the file left out, and
    every optional field downstream would then answer "not stated" about a
    record that stated something.  The refusal names the record key, the card
    columns (0-based, end exclusive, the ``.prm`` reader's own convention) and
    the text.  The file cannot be trusted by column past such a record, which
    is why this is a refusal and not a dropped field (``GsasExpError``'s own
    rule: a project reader refuses where a pattern reader would repair).

    **What this cannot see** is a number that spills across a field boundary
    and leaves two readable halves.  A left-aligned ``46.60`` starting two
    columns before a 10-wide boundary reads as ``46`` and ``.60``.  Both are
    numbers, so no per-field test can tell them from two right-justified
    values.  Only a split that leaves one half unreadable (``1.2E`` / ``+02``)
    is caught.

    **A Fortran overflow is the one written, unreadable field with a known
    cause** (:func:`_is_overflow`: every column ``*``).  The record is neither
    misaligned nor corrupt, and the refusal above would claim more than that
    evidence allows, so the policy turns on ``required``:

    * a **required** field (a cell edge, a coordinate, ``ICONS``'s ``LAM1`` in
      a ``.prm``: anything :func:`_required` or a reader's own check refuses
      when blank) is refused, and the message says overflow.  The value was
      real and is gone, and no substitute is the file's;
    * an **optional** field (an esd, a history ``RPOWD`` Rwp, anything whose
      absence the reader already tolerates) reads as ``None``, as a blank one
      does, and the reader reports it as ``GSAS_FIELD_OVERFLOW`` on its
      ``diagnostics=`` list, naming the record key and the columns.  Refusing
      the whole file over a lost esd would withhold every number the file
      did state, and the diagnostic is what keeps "absent" from reading as
      "the file left it out".

    Read outside a reader :func:`_naming_the_file` wraps, an optional overflow
    is ``None`` with nothing reported: there is no channel to report it on.
    """
    field = payload[start:start + width]
    chunk = field.strip()
    if not chunk:
        return None
    try:
        return float(chunk)
    except ValueError:
        key = getattr(payload, "key", None)
        record = f"record {key.strip()!r}" if key else "a record"
        lo, hi = KEY_BYTES + start, KEY_BYTES + start + width
        if _is_overflow(field):
            if required:
                raise _UnreadableField(
                    f"{record} holds {chunk!r} in columns {lo}-{hi}, a "
                    f"Fortran overflow: the value was too wide for its "
                    f"{edit}{width} field.  GSAS had the value and did not write "
                    f"it, and this field is not optional") from None
            if (overflows := _OVERFLOWS.get()) is not None:
                overflows.append((key.strip() if key else "?", lo, hi))
            return None
        raise _UnreadableField(
            f"{record} holds {chunk!r} in columns {KEY_BYTES + start}-"
            f"{KEY_BYTES + start + width}, which is not a number.  A field GSAS "
            f"did not write is blank; this one is written and unreadable, so "
            f"the record is misaligned or corrupt, and reading it as absent "
            f"would report a value the file stated as one it left out"
        ) from None


def _int(payload: str, start: int, width: int, *,
         required: bool = False) -> int | None:
    value = _num(payload, start, width, required=required, edit="I")
    return None if value is None else int(value)


def _flag(payload: str, index: int) -> bool:
    """A single-character refine flag: ``Y`` refines, anything else holds."""
    return payload[index:index + 1].strip().upper() == "Y"


def _text(payload: str, start: int = 0, width: int | None = None) -> str:
    chunk = payload[start:] if width is None else payload[start:start + width]
    return chunk.strip()


@dataclass(frozen=True)
class GsasPrcfHeader:
    """A ``PRCF`` header record: which profile function, and how many terms.

    Format ``2I5, F10.5, 4X, I1, 20A1`` — the function type, how many
    coefficients follow on the continuation records, the peak cutoff, a damping
    code, then one ``Y``/``N`` per coefficient.  The flags are the protocol:
    they are what says which widths the refinement was free to move.  An
    instrument-parameter file writes the same header with nothing in the flag
    columns, because a calibration has refined nothing yet.

    The count is what a correct reader consumes, never the number of
    continuation records present: a file that skips a record must not silently
    shorten the list it produces.
    """

    function: int | None
    n_coefficients: int
    cutoff: float | None
    damping: int
    flags: str


def read_prcf_header(payload: str, *,
                     required: tuple[str, ...] = ()) -> GsasPrcfHeader:
    """Read one ``PRCF`` header payload — the record past its 12-byte key.

    ``required`` as for :func:`read_icons`.
    """
    return GsasPrcfHeader(
        function=_int(payload, 0, 5, required="function" in required),
        n_coefficients=_int(payload, 5, 5) or 0,
        cutoff=_num(payload, 10, 10),
        damping=_int(payload, 24, 1) or 0,
        flags=payload[25:],
    )


def _profile(payload: str, coefficients: list[float], *, path: str,
             where: str) -> GsasProfile:
    """Build a :class:`GsasProfile` from a ``PRCF`` header and its coefficients."""
    header = read_prcf_header(payload, required=("function",))
    function = header.function
    n_cof = header.n_coefficients
    cutoff = header.cutoff
    damping = header.damping
    flags = header.flags

    if function is None:
        raise GsasExpError(
            f"{path}: {where} states no profile function type — the "
            f"coefficients below it cannot be named without one")
    # A function with no table keeps its numbers under their positions, ``#1``
    # upward, with no unit: naming them by another function's list would
    # mis-assign every width.
    names = CW_PROFILE_COEFFICIENTS.get(function, ())

    if len(coefficients) < n_cof:
        raise GsasExpError(
            f"{path}: {where} declares {n_cof} profile coefficients and its "
            f"continuation records carry {len(coefficients)}.  Reading the "
            f"short list would hand back a profile whose `n_coefficients` and "
            f"`terms` disagree, so a lookup of a name the header promised "
            f"raises far from the file instead of here")

    terms = []
    for i in range(n_cof):
        name = names[i] if i < len(names) else f"#{i + 1}"
        power = CW_CENTIDEG_POWER.get(name)
        value = coefficients[i]
        degrees = None if power is None else value * (1e-2 ** power)
        terms.append(GsasProfileTerm(
            name=name, value=value, refined=flags[i:i + 1].strip().upper() == "Y",
            index=i + 1, degrees=degrees))
    return GsasProfile(function=function, n_coefficients=n_cof,
                       cutoff=0.0 if cutoff is None else cutoff,
                       damping=damping, terms=tuple(terms))


def _continuation(block: dict[str, str], stem: str, *, path: str = "<model>",
                  where: str = "") -> list[float]:
    """Every ``4E15.6`` value on the continuation records of ``stem``.

    GSAS splits a coefficient list four to a record and numbers the records
    from 1, so they are collected in key order rather than by counting: a file
    that skips a number must not silently shift the list it produces.

    The suffix must be **digits**, not merely different from the stem: the
    header record's own key differs from its stem only by padding, and
    admitting it prepends the header's own fields to the coefficient list —
    which is silent, because the result is the right length and the wrong
    values shifted by one.

    **Position is the name here**, so a field that cannot be read is refused
    rather than skipped.  Dropping one compacts the list, and every coefficient
    after it then answers to the name of the one before — the profile comes
    back the wrong length with plausible numbers under the wrong labels, which
    is the failure this module exists to prevent.  Two shapes are refused: a
    field that is not a number, and a value that follows a blank, since only
    the tail of the last record is legitimately blank.
    """
    values: list[float] = []
    blank_seen = False
    for suffix in sorted(k for k in block
                         if k.startswith(stem) and k != stem
                         and k[len(stem):].strip().isdigit()):
        payload = block[suffix]
        for i in range(0, 60, 15):
            chunk = payload[i:i + 15].strip()
            if not chunk:
                blank_seen = True
                continue
            if blank_seen:
                raise GsasExpError(
                    f"{path}: {where or stem} record {suffix!r} states a value "
                    f"at column {i + KEY_BYTES} after a blank field — GSAS "
                    f"writes these four to a record and leaves only the last "
                    f"record short, so the list cannot be laid out and every "
                    f"coefficient after the gap would take another's name")
            try:
                values.append(float(chunk))
            except ValueError:
                what = ("a Fortran overflow: the value was too wide for its "
                        "E15 field" if _is_overflow(payload[i:i + 15])
                        else "which is not a number")
                raise GsasExpError(
                    f"{path}: {where or stem} record {suffix!r} holds "
                    f"{chunk!r} at column {i + KEY_BYTES}, {what}.  Skipping "
                    f"it would shift every later coefficient onto the name of "
                    f"the one before it") from None
    return values


def _required(value: float | None, *, path: str, where: str,
              what: str) -> float:
    """``value``, or a refusal naming the record the blank field sits on.

    :func:`_num` answers ``None`` for a field that is blank (an unreadable one
    it refuses itself), and that is right for an optional one — an absent ``KRATIO`` is a file stating
    no ratio.  A cell edge or a coordinate is not optional: it is declared
    ``float`` on the model, and letting the ``None`` through means the failure
    surfaces two modules away as a schema error naming neither the file nor the
    field (``io/CLAUDE.md``: a reader raises naming the file, never its
    parser's exception).
    """
    if value is None:
        raise GsasExpError(
            f"{path}: {where} states no {what} — the field is blank, and this "
            f"one is not optional")
    return value


def _read_phase(number: int, block: dict[str, str], path: str,
                kind: int | None) -> GsasPhase:
    """One ``CRS`` block: cell, symmetry and sites, with their refine flags."""
    abc = block.get("ABC")
    angles = block.get("ANGLES")
    if abc is None or angles is None:
        raise GsasExpError(
            f"{path}: phase {number} states no "
            f"{'ABC' if abc is None else 'ANGLES'} record, so it has no cell")
    sig_abc = block.get("ABCSIG", "")
    sig_ang = block.get("ANGSIG", "")
    volume = block.get("CELVOL", "")
    where = f"phase {number}'s cell"
    cell = GsasCell(
        a=_required(_num(abc, 0, 10, required=True), path=path, where=where, what="a"),
        b=_required(_num(abc, 10, 10, required=True), path=path, where=where, what="b"),
        c=_required(_num(abc, 20, 10, required=True), path=path, where=where, what="c"),
        alpha=_required(_num(angles, 0, 10, required=True), path=path, where=where,
                        what="alpha"),
        beta=_required(_num(angles, 10, 10, required=True), path=path, where=where,
                       what="beta"),
        gamma=_required(_num(angles, 20, 10, required=True), path=path, where=where,
                        what="gamma"),
        refined=_flag(abc, 34), damping=_int(abc, 39, 1) or 0,
        esd_a=_num(sig_abc, 0, 10), esd_b=_num(sig_abc, 10, 10),
        esd_c=_num(sig_abc, 20, 10),
        esd_alpha=_num(sig_ang, 0, 10), esd_beta=_num(sig_ang, 10, 10),
        esd_gamma=_num(sig_ang, 20, 10),
        # CELVOL is 2F15.3 in every file here, against the manual's printed
        # 2F10.3.  Reading it at the printed width truncates 523.755 to 52.0,
        # which is a plausible number and so would not have shown up as an
        # error -- the file is the authority where the two disagree.
        volume=_num(volume, 0, 15), volume_esd=_num(volume, 15, 15))

    atoms = []
    for key in sorted(k for k in block if k.startswith("AT") and k.endswith("A")):
        head = block[key]
        tail = block.get(key[:-1] + "B")
        if tail is None:
            raise GsasExpError(
                f"{path}: phase {number} atom record {key!r} has no matching "
                f"'B' record, so the file states no displacement parameter "
                f"for it")
        # 'A': 2X, A8 type, 4F10.6 x/y/z/frac, A8 name, I4 mult, 1X, 3A1 damping
        species = _text(head, 2, 8)
        # 'B': 6F10.6 Uij, 2X, 4A1 codes -- CODE(1) I/A, then F, X, U flags
        codes = tail[62:66]
        isotropic = codes[0:1].strip().upper() != "A"
        uij = tuple(_num(tail, 10 * i, 10) or 0.0 for i in range(6))
        site = f"phase {number} atom record {key!r}"
        atoms.append(GsasAtom(
            label=_text(head, 50, 8) or species,
            species=species,
            x=_required(_num(head, 10, 10, required=True), path=path, where=site, what="x"),
            y=_required(_num(head, 20, 10, required=True), path=path, where=site, what="y"),
            z=_required(_num(head, 30, 10, required=True), path=path, where=site, what="z"),
            occupancy=_required(_num(head, 40, 10, required=True), path=path, where=site,
                                what="occupancy"),
            multiplicity=_int(head, 58, 4) or 0,
            uiso=uij[0] if isotropic else None,
            uij=None if isotropic else uij,
            refine_occupancy="F" in codes.upper(),
            refine_xyz="X" in codes.upper(),
            refine_u="U" in codes.upper(),
            damping=tuple(int(c) if c.isdigit() else 0 for c in head[63:66])))

    # ``CHMF`` is ``2X, A8, F10.2`` — the same lead-in the ``ATmmmA`` record
    # above uses for its own species token, which is what settles it.  Read two
    # columns short (species at 0 and the content at 8) both fields still come
    # out right on this repo's one fixture, because every content in it ends
    # ``.00``: ``'  CA            5.00'`` sliced at ``[8:18]`` is ``'        5.'``,
    # which floats to 5.0.  A partially occupied site — a solid solution, the
    # ordinary case — is where it bites, and 5.25 arrived as 5.0.  The species
    # field moves with it by the same two columns.  The corpus hiding a wrong
    # offset is this module's own ``ICONS`` story one record along (WP-1118).
    formula = tuple(
        (_text(block[k], 2, 8), _num(block[k], 10, 10) or 0.0)
        for k in sorted(k for k in block if k.startswith("CHMF")))

    return GsasPhase(
        number=number, name=_text(block.get("PNAM", "")),
        space_group=_text(block.get("SG SYM", "")),
        cell=cell, atoms=tuple(atoms), kind=kind, formula=formula)


def _names_profile(kind: str) -> bool:
    """Whether this build may name a histogram's profile coefficients.

    One predicate, read by the histogram loop and by the HAP loop, because a
    ``HAP`` block holds the coefficients that were *refined* and the histogram
    block only the instrument file's defaults — so a gate that differed between
    them would decline the defaults and name the refined set anyway.  ``"SXC"``
    is the case: single-crystal data, whose third letter is the ``C`` a
    constant-wavelength test looks for.
    """
    return bool(kind) and kind[:1] != "S" and kind[2:3] == "C"


def _read_histogram(number: int, block: dict[str, str], kind: str,
                    path: str) -> GsasHistogram:
    """One ``HST`` block: the machine, the pattern and the fit's own numbers."""
    icons = read_icons(block.get("ICONS", ""))

    excluded = []
    for key in sorted(k for k in block if k.startswith("EXC")):
        lo, hi = _num(block[key], 0, 10), _num(block[key], 10, 10)
        if lo is None or hi is None or lo == hi:
            continue          # GSAS writes a degenerate 0-0 pair as a spacer
        excluded.append((lo, hi))

    chans = block.get("CHANS", "")
    # Both halves or neither: the field is declared ``tuple[float, float] |
    # None``, and a ``TRNGE`` with one blank field handed back
    # ``(None, 129.98)`` under that annotation — a caller unpacking it into two
    # floats gets a ``None`` far from the record it came off (WP-1076).
    trnge = block.get("TRNGE", "")
    span = (_num(trnge, 0, 10), _num(trnge, 10, 10))
    two_theta_range = None if None in span else span
    rpowd = block.get("RPOWD", "")
    scale = block.get("HSCALE", "")

    background = None
    if (head := block.get("BAKGD")) is not None:
        coefficients = _continuation(
            block, "BAKGD", path=path,
            where=f"histogram {number} background")
        background = GsasBackground(
            function=_int(head, 0, 5) or 0,
            n_coefficients=_int(head, 5, 5) or 0,
            coefficients=tuple(coefficients),
            refined=_flag(head, 14), damping=_int(head, 15, 5) or 0)

    profiles = []
    for key in sorted(k for k in block
                      if k.startswith("PRCF") and len(k.rstrip()) == 5):
        setno = key.rstrip()[-1]
        values = _continuation(
            block, f"PRCF{setno}", path=path,
            where=f"histogram {number} profile set {setno}")
        profiles.append(_profile(block[key], values, path=path,
                                 where=f"histogram {number} profile set {setno}"))

    anode = None
    if (irad := _int(block.get("IRAD", ""), 0, 5)):
        if 1 <= irad <= len(IRAD_ANODES):
            anode = IRAD_ANODES[irad - 1]

    return GsasHistogram(
        number=number, kind=kind,
        data_file=_text(block.get("HFIL", "")) or None,
        instrument_file=_text(block.get("IFIL", "")) or None,
        bank=_int(block.get("BANK", ""), 0, 5),
        wavelengths=icons.wavelengths,
        zero=icons.zero or 0.0,
        refine_zero=icons.refine_zero,
        polarization=icons.polarization,
        polarization_type=icons.polarization_type,
        ka2_ratio=icons.ka2_ratio,
        anode=anode,
        excluded_regions=tuple(excluded),
        two_theta_range=two_theta_range,
        n_channels_total=_int(chans, 40, 10),
        n_channels_used=_int(chans, 20, 10),
        scale=_num(scale, 0, 15),
        refine_scale=_flag(scale, 19),
        background=background,
        default_profiles=tuple(profiles),
        rwp=_num(rpowd, 0, 10), rp=_num(rpowd, 10, 10))


#: What this reader does with each kind of ``.EXP`` record (WP-1911), as a
#: pattern over the 12-character key: ``coverage.py``'s rule and vocabulary.
#: A key is matched after its trailing blanks are cut, with every phase, atom,
#: histogram and continuation number written ``#``.  READ reaches
#: :class:`GsasModel`.  IGNORED carries the argument for the silence.  REPORTED
#: is named at read, where its first number is not zero.  A key no row matches
#: is named too, since a meaning nobody established is never guessed.
RECORD_STANCES: tuple[tuple[str, Stance, str], ...] = (
    (r"VERSION|DESCR|EXPR  HTYP#+|EXPR NPHAS|REFN (GDNFT|RPOWD|STATS)",
     Stance.READ, "the title, the phase and histogram types and the figures"),
    (r"CRS# *(PNAM|ABC|ANGLES|ABCSIG|ANGSIG|CELVOL|SG SYM|CHMF ?#+|AT ?.*[AB])",
     Stance.READ, "a phase: name, cell, symmetry and sites"),
    (r"HST *#+ *(ICONS|EXC ?.*|CHANS|TRNGE|RPOWD|HSCALE|BAKGD ?#*|PRCF.*|IRAD"
     r"|HFIL|IFIL|BANK)", Stance.READ, "a histogram and its instrument"),
    (r"HAP# ?#+ ?(PRCF ?#*|PHSFR|EXTPOW|PREFO ?#+)", Stance.READ,
     "a phase in a histogram: widths, fraction, extinction and orientation"),

    (r"HSTRY *#+|GNLS .*|REFN .*|EXPR *(NHST|NATYP)|DSGL CDAT ?#+",
     Stance.IGNORED, "the run's own log and counters, cycles and print options"),
    (r"EXPR ATYP ?#+", Stance.IGNORED,
     "the count, radii and colour of each atom type, for the program's tables "
     "and drawings"),
    (r"AFAC .*", Stance.IGNORED,
     "the program's copy of its scattering-factor table, written for every "
     "atom type; settings_left_out says rietx uses its own"),
    (r"CRS# *(NATOM|SPAXIS)", Stance.IGNORED,
     "a count of the AT records, and the axis a drawing or a magnetic phase "
     "takes"),
    (r"HAP# ?#+ ?(NAXIS|ZONE)", Stance.IGNORED,
     "a count of the PREFO records, and a selection for a printed list"),
    (r"HST *#+ *(HNAM|I HEAD|I ITYP|ICONR|EPHAS|NPHAS|NEXC|NFOBS|NREF|MAXRF"
     r"|MNREF|BIGFO|R-FAC|WREXP|EXMNMX|ODMNMX|TRMNMX|RSP.*)", Stance.IGNORED,
     "a title, a count, a residual, or the instrument file's starting value of "
     "a record that is read"),
    (r"HST *#+ *(CHI|OMEGA|PHI|DETAZM)", Stance.IGNORED,
     "a specimen or detector angle, which only a texture's ODF reads, and an "
     "ODF record is named"),

    (r"HST *#+ *ABSCOR", Stance.REPORTED, "an absorption or roughness correction"),
    (r"HAP# ?#+ ?RADDAM", Stance.REPORTED, "a radiation-damage correction"),
)


def record_stance(key: str) -> tuple[Stance, str] | None:
    """This reader's stance on a 12-character record key, or ``None``."""
    shape = re.sub(r"\d", "#", key.rstrip()).lstrip()
    for pattern, stance, words in RECORD_STANCES:
        if re.fullmatch(pattern, shape):
            return stance, words
    return None


def _unread_records(records: list[tuple[str, str]], named: str,
                    ) -> tuple[list[str], list[Diagnostic]]:
    """The records this reader does not carry: lines for ``unsupported``, and
    their diagnostics."""
    corrections: dict[str, list[str]] = {}
    unknown: list[str] = []
    for key, payload in records:
        if key == TERMINATOR or not key.strip():
            continue
        known = record_stance(key)
        if known is None:
            unknown.append(" ".join(key.split()))
        elif known[0] is Stance.REPORTED:
            values = [t for t in payload.split()[:2] if _nonzero(t)]
            if values:
                corrections.setdefault(known[1], []).append(
                    f"{' '.join(key.split())} = {' '.join(values)}")
    notes: list[Diagnostic] = []
    lines = [f"{words} ({', '.join(where)})"
             for words, where in corrections.items()]
    corrections_left_out(notes, named, [(line, "", "") for line in lines],
                         held="The records are in the file only.")
    if unknown:
        text = ("records this reader does not know: "
                + listed(sorted(set(unknown)), 20))
        lines.append(text)
        settings_left_out(notes, named, [(text, "", "")],
                          held="The records are in the file only.")
    return lines, notes


def _nonzero(token: str) -> bool:
    try:
        return float(token) != 0.0
    except ValueError:
        return False


@_naming_the_file(GsasExpError)
def read_gsas_exp(path: str | Path, *,
                  diagnostics: list[Diagnostic] | None = None) -> GsasModel:
    """Read a GSAS-I ``.EXP`` experiment file.

    Parameters
    ----------
    path
        The ``.EXP`` file.
    diagnostics
        A list that gains a :class:`Diagnostic` for each thing in the file that rietx
        has no place for. ``None`` collects none.

    Notes
    -----
    Returns what the file states — phases with their refine flags, histograms
    with their wavelengths and excluded regions, and the profile coefficients
    each phase refined in each histogram.  Call :func:`to_structure` for a
    :class:`~rietx.schemas.Structure`; the instrument facts stay on the model,
    because a ``Structure`` cannot hold them and inventing fields for them
    would be the union-with-blanks that ``ProjectModel`` exists to avoid.

    ``diagnostics`` collects what the reader **could not carry across**, by
    name: a background function with no rietx counterpart, a histogram whose
    radiation type this build does not read.  Nothing is dropped in silence.

    Raises :class:`GsasExpError` naming the file and the reason, never a bare
    parser exception.
    """
    p = Path(path)
    try:
        records = _records(p)
    except OSError as exc:
        raise GsasExpError(f"{p.name}: cannot be read ({exc})") from exc

    if not any(key.startswith(("CRS", "HST")) or key.strip() in ("VERSION",)
               or key.strip().startswith("EXPR")
               for key, _ in records):
        raise GsasExpError(
            f"{p.name}: holds no GSAS experiment records — a .EXP is an "
            f"80-character card index whose keys include VERSION, EXPR, CRS "
            f"(phases) and HST (histograms), and none of those is present")

    overall: dict[str, str] = {}
    phase_blocks: dict[int, dict[str, str]] = {}
    hist_blocks: dict[int, dict[str, str]] = {}
    hap_blocks: dict[tuple[int, int], dict[str, str]] = {}

    for key, payload in records:
        if key == TERMINATOR:
            continue
        head, rest = key[:3], key[3:]
        if head == "CRS" and rest[:1].isdigit():
            phase_blocks.setdefault(int(rest[0]), {})[key[4:].strip()] = payload
        elif head == "HST" and key[3:6].strip().isdigit():
            hist_blocks.setdefault(int(key[3:6]), {})[key[6:].strip()] = payload
        elif head == "HAP" and rest[:1].isdigit() and key[4:6].strip().isdigit():
            hap_blocks.setdefault(
                (int(rest[0]), int(key[4:6])), {})[key[6:].strip()] = payload
        else:
            overall[key.strip()] = payload

    # ``EXPR NPHAS`` states a type per phase: 1 nuclear, 2 and 3 magnetic,
    # 4 macromolecular.  Read rather than inferred from the records present,
    # because a magnetic phase's nuclear half parses perfectly.
    kinds: dict[int, int] = {}
    if (nphas := overall.get("EXPR NPHAS")) is not None:
        for i in range(9):
            if (k := _int(nphas, 5 * i, 5)):
                kinds[i + 1] = k

    # ``EXPR  HTYPn`` carries twelve histogram types a record, and **n is which
    # twelve**: record 2 states histograms 13-24.  Reading the record number is
    # what keeps a file with more than twelve histograms honest — mapping every
    # record onto 1-12 gives histogram 13 no type at all while overwriting
    # histogram 1's with it, and a type is what decides whether the profile
    # coefficients are named at all.
    htypes: dict[int, str] = {}
    for key, payload in overall.items():
        if key.startswith("EXPR  HTYP"):
            group = key[len("EXPR  HTYP"):].strip()
            base = (int(group) - 1) * 12 if group.isdigit() else 0
            for i in range(12):
                token = payload[2 + 5 * i:2 + 5 * i + 4].strip()
                if token:
                    htypes[base + i + 1] = token

    phases = tuple(
        _read_phase(n, phase_blocks[n], p.name, kinds.get(n))
        for n in sorted(phase_blocks))

    reported: list[str] = []
    histograms = []
    for n in sorted(hist_blocks):
        kind = htypes.get(n, "")
        block = hist_blocks[n]
        if not _names_profile(kind):
            if not kind:
                # The same rule as the phase type above: an absent HTYP is the
                # file saying nothing, and reading the coefficients under a
                # constant-wavelength function's names would be assuming the
                # one answer that makes them look right.  The numbers stay
                # readable on the record; what is declined is naming them.
                reported.append(
                    f"histogram {n} states no HTYP record, so its radiation "
                    f"type is unknown. Its profile coefficients are left "
                    f"unnamed.")
            elif kind[:1] == "S":
                reported.append(
                    f"histogram {n} is single-crystal data ({kind!r}). Its "
                    f"profile coefficients are left unnamed.")
            else:
                reported.append(
                    f"histogram {n} has type {kind!r}, and only "
                    f"constant-wavelength types are named. Its profile "
                    f"coefficients are left unnamed.")
            block = {k: v for k, v in block.items() if not k.startswith("PRCF")}
        histograms.append(_read_histogram(n, block, kind, p.name))

    hap: dict[tuple[int, int], GsasHap] = {}
    for (ph, hs), block in sorted(hap_blocks.items()):
        profile = None
        head = block.get("PRCF")
        if head is not None and _names_profile(htypes.get(hs, "")):
            where = f"phase {ph} in histogram {hs}"
            profile = _profile(
                head, _continuation(block, "PRCF", path=p.name, where=where),
                path=p.name, where=where)
            if profile.function not in CW_PROFILE_COEFFICIENTS:
                reported.append(
                    f"{where} used profile function {profile.function}, whose "
                    f"coefficients this build does not name. They are left "
                    f"unnamed.")
        prefo = []
        for key in sorted(k for k in block if k.startswith("PREFO")):
            row = block[key]
            # The columns read, and why they are not the manual's, are in
            # ``GsasHap.preferred_orientation``'s docstring.
            prefo.append((
                _num(row, 0, 10) or 1.0,
                (_num(row, 10, 10) or 0.0, _num(row, 20, 10) or 0.0,
                 _num(row, 30, 10) or 0.0),
                _flag(row, 53), _int(row, 55, 5) or 0))
        phsfr = block.get("PHSFR", "")
        extpow = block.get("EXTPOW", "")
        hap[(ph, hs)] = GsasHap(
            phase=ph, histogram=hs,
            phase_fraction=_num(phsfr, 0, 15),
            refine_phase_fraction=_flag(phsfr, 19),
            profile=profile,
            preferred_orientation=tuple(prefo),
            extinction=_num(extpow, 0, 15),
            refine_extinction=_flag(extpow, 19))

    rpowd = overall.get("REFN RPOWD", "")
    gdnft = overall.get("REFN GDNFT", "")
    unread, notes = _unread_records(records, str(p))
    model = GsasModel(
        title=_text(overall.get("DESCR", "")),
        version=_int(overall.get("VERSION", ""), 0, 5),
        phases=phases, histograms=tuple(histograms), hap=hap,
        rwp=_num(rpowd, 0, 10), rp=_num(rpowd, 10, 10),
        reduced_chi2=_reduced_chi2(gdnft),
        n_variables=_n_variables(gdnft),
        # From ``REFN STATS``' own words rather than from the fields ``RPOWD``
        # carries past its declared ``2F10.4``: those extras are real but
        # undocumented, and reading an undocumented field positionally is how
        # a reader returns a plausible wrong number (``io/CLAUDE.md``).
        n_observations=_n_observations(overall.get("REFN STATS", "")),
        path=str(p),
        unsupported=(*reported, *unread))

    if diagnostics is not None:
        _report(model, diagnostics, unread)
        diagnostics.extend(notes)
    return model


def _reduced_chi2(record: str) -> float | None:
    """GSAS's ``GDNFT`` figure, which the record itself calls reduced χ².

    The record is free text ("Reduced CHI**2 =  3.224     for   28 variables")
    rather than a fixed-format numeric, so it is read by its own words.  Worth
    stating plainly because the quantity is **reduced χ² and not its root**, so
    reading it as a goodness-of-fit reports the square of the number meant
    (issue #103).

    **The two GSAS generations disagree here**, which this docstring got wrong
    until WP-1118 measured it while writing the ``.gpx`` reader: GSAS-II's
    ``Rvals['GOF']`` is ``sqrt(chisq / (Nobs - Nvars))`` — its own documentation
    says the root, and it matches to six figures on all six tutorial projects
    stating the four numbers.  So a caller moving between the two formats
    converts rather than copies, and `Gsas2Model.gof` is named for what it is.
    """
    if "=" not in record:
        return None
    try:
        return float(record.split("=", 1)[1].split()[0])
    except (IndexError, ValueError):
        return None


def _n_variables(record: str) -> int | None:
    parts = record.split()
    if "for" in parts:
        try:
            return int(parts[parts.index("for") + 1])
        except (IndexError, ValueError):
            return None
    return None


def _n_observations(record: str) -> int | None:
    """The count out of ``REFN STATS``' sentence, "There were 5750 observations".

    Free text, like ``GDNFT`` above, and read by its words for the same reason:
    the manual declares the record as a sentence rather than as fields.
    """
    parts = record.split()
    if "were" in parts:
        try:
            return int(parts[parts.index("were") + 1])
        except (IndexError, ValueError):
            return None
    return None


def _report(model: GsasModel, diagnostics: list[Diagnostic],
            unread: Iterable[str] = ()) -> None:
    """Append one diagnostic per thing the read could not carry across.

    ``unread`` holds the lines of ``model.unsupported`` about records, which
    :func:`_unread_records` reports.

    Every message names the construct rather than describing it generally, so
    a caller learns *what* is missing from their model and not merely that
    something is.
    """
    named = model.path or "<model>"
    unread = set(unread)
    for text in model.unsupported:
        if text in unread:
            continue
        diagnostics.append(Diagnostic(
            level="info", code="GSAS_EXP_HISTOGRAM_NOT_READ",
            message=f"{named}: {text}"))
    for hist in model.histograms:
        bkg = hist.background
        if bkg is None:
            continue
        what = BACKGROUND_FUNCTIONS.get(bkg.function)
        diagnostics.append(Diagnostic(
            level="info", code="GSAS_EXP_BACKGROUND_NOT_CARRIED",
            message=(
                f"{named}: histogram {hist.number} fitted GSAS background "
                f"function {bkg.function}"
                + (f" ({what})" if what else "")
                + f" with {bkg.n_coefficients} terms. The coefficients are "
                f"on model.histograms[...].background."),
            suggestion="Choose a background and refine it.",
            where=[f"histograms.{hist.number}.background"],
            value=float(bkg.function)))
    for phase in model.phases:
        if phase.magnetic:
            diagnostics.append(Diagnostic(
                level="warning", code="GSAS_EXP_PHASE_MAGNETIC",
                message=(
                    f"{named}: phase {phase.number} ({phase.name!r}) is a "
                    f"magnetic phase (GSAS phase type {phase.kind}). Its cell "
                    f"and sites are on model.phases."),
                suggestion="Read a magCIF of the structure with "
                           "Structure.from_cif.",
                where=[f"phases.{phase.number}"]))
        # A `.EXP` states `SG SYM` and no operators, so where the symbol names
        # two settings the file has not chosen between them and neither can this
        # reader.  Saying so at *read* is the point: a fit says it too, but a
        # caller who only converts a model never reaches one (issue #101).
        if phase.space_group:
            try:
                diagnostics.extend(setting_diagnostics(
                    phase.space_group,
                    source=f"{named}: phase {phase.number} ({phase.name!r})",
                    where=[f"phases.{phase.number}.space_group"],
                    cell=(phase.cell.a, phase.cell.b, phase.cell.c,
                          phase.cell.alpha, phase.cell.beta, phase.cell.gamma),
                    sites=[(a.species, a.x, a.y, a.z, a.occupancy)
                           for a in phase.atoms]))
            except ValueError:
                # an unresolvable symbol is `to_structure`'s refusal to make,
                # with the file's name on it; listing what a read could not
                # carry must not raise
                pass


#: The coefficients of an anisotropic broadening, zero in an isotropic fit.
_ANISOTROPIC_TERMS = frozenset({"stec", "ptec", "L11", "L22", "L33", "L12", "L13",
                                "L23"})


def _left_out(model: GsasModel, chosen: GsasPhase,
              diagnostics: list[Diagnostic]) -> None:
    """Name what the file states of ``chosen`` and its histograms beyond the
    structure (WP-1911), by :mod:`.import_loss`'s rule."""
    named = model.path or "<model>"
    corrections: list[Item] = []
    settings: list[Item] = []
    for (ph, hs), hap in sorted(model.hap.items()):
        if ph != chosen.number:
            continue
        at = f"histogram {hs}"
        for ratio, axis, _, _ in hap.preferred_orientation:
            if ratio != 1.0:
                corrections.append((
                    f"a March-Dollase ratio of {ratio:g} along "
                    f"({' '.join(f'{v:g}' for v in axis)}) "
                    "(GSAS's manual prints rietx's formula and a second one, for "
                    "an axis along the beam, and which this record uses is not "
                    "established)",
                    "phases.0.preferred_orientation", at))
        if hap.extinction:
            corrections.append((f"an extinction parameter of {hap.extinction:g}",
                                "phases.0.extinction", at))
        terms = [f"{t.name} {t.value:g}" for t in (hap.profile.terms if hap.profile
                                                   else ())
                 if t.name in _ANISOTROPIC_TERMS and t.value]
        if terms:
            settings.append((f"an anisotropic broadening ({', '.join(terms)})",
                             "phases.0.microstrain", at))
    for hist in model.histograms:
        # GSAS writes the end of the fitted range as a region too (to 1000)
        first, last = hist.two_theta_range or (float("-inf"), float("inf"))
        inside = [(lo, hi) for lo, hi in hist.excluded_regions
                  if lo > first and hi < last]
        if inside:
            settings.append(("excluded regions "
                             + ", ".join(f"{lo:g} to {hi:g}" for lo, hi in inside),
                             "", f"histogram {hist.number}"))
    corrections_left_out(diagnostics, named, corrections,
                         held="The numbers are on model.hap[...].")
    beams = [h for h in model.histograms if h.is_powder and h.is_constant_wavelength
             and h.kind[1:2] == "X" and h.polarization is not None
             and (not model.hap or (chosen.number, h.number) in model.hap)]
    # IPOLA 0 is the convention read_gsas_prm takes POLA in, as rietx's K
    polarization_left_out(diagnostics, named, [
        (h.polarization, f"POLA {h.polarization:g}",
         h.wavelengths[0] if h.wavelengths else None, f"histogram {h.number}")
        for h in beams if not h.polarization_type])
    if typed := [h for h in beams if h.polarization_type]:
        polarization_unread(
            diagnostics, named, listed(f"POLA {h.polarization:g} under IPOLA "
                                       f"{h.polarization_type} in histogram {h.number}"
                                       for h in typed),
            "what an IPOLA other than 0 means is not established here")
    settings_left_out(diagnostics, named, settings,
                      held="The numbers are on model.histograms and model.hap.")


#: Uiso (Å²) → Biso (Å²).  GSAS stores U on the ``ATmmmB`` record and rietx's
#: ``Atom.biso`` is B, so this factor is the whole conversion.
EIGHT_PI_SQUARED = 8.0 * 3.141592653589793 ** 2


def normalize_species(token: str) -> str:
    """``NI+2_58`` → ``58Ni2+``: GSAS's atom type in rietx's spelling.

    The GSAS technical manual gives the type as ``aasv_nnn`` — chemical symbol,
    valence sign, valence, then an underscore and the isotope number (Larson &
    Von Dreele, LAUR 86-748, 2004, ``EXPR ATYPnn``, printed p. 182) — and its
    EXPEDT walkthrough spells the example: "a TYPE of 'NI+2_58' (note the
    underscore '_')" loads the Ni²⁺ X-ray and ⁵⁸Ni neutron data. So the
    isotope number is split off at the underscore *before* the charge is
    normalised (:func:`.fullprof.normalize_species`, which deletes every
    character outside ``[A-Za-z0-9+-]`` and so joined the two into a "+258"
    ion, issue #555), and goes in front as rietx's mass number: ``LI+1_7`` →
    ``7Li1+``, ``H_2`` → ``2H``, ``NI_58`` → ``58Ni``. A blank ``nnn`` is the
    manual's natural abundance. A token whose isotope part is not a number is
    returned as it stands, to fail loudly at the lookup rather than be guessed.
    """
    from .fullprof import normalize_species as _element_and_charge
    stem, underscore, isotope = token.strip().partition("_")
    if not underscore:
        return _element_and_charge(stem)
    isotope = isotope.strip()
    if not isotope:
        return _element_and_charge(stem)
    if not isotope.isdigit():
        return token.strip()
    return f"{int(isotope)}{_element_and_charge(stem)}"


def gsas_species(species: str) -> str:
    """``7Li1+`` → ``LI+1_7``: the inverse of :func:`normalize_species`.

    The manual's type grammar, ``aasv_nnn`` (printed p. 182): the symbol in
    upper case, "the valence as a sign and a numerical value, e.g. 'TI+4'"
    (``AFAC aaaa``, printed p. 181), then ``_`` and the isotope number. So
    ``Zr4+`` → ``ZR+4``, ``Mn`` → ``MN``, ``7Li`` → ``LI_7``, ``D`` → ``H_2``.
    **From the manual only**: no GSAS run has checked it (issue #555).

    The species spelled is the one rietx computes
    (:func:`~rietx.crystallography.scattering.written_species`, WP-1527).  A
    one-charge ion without its digit is the tabulated ion, so ``Cu+`` →
    ``CU+1``.  An ion rietx's table lacks is computed as the neutral atom, so
    ``Fe+`` → ``FE``, and :func:`from_structure` reports it as
    ``GSAS_EXP_SPECIES_WRITTEN_NEUTRAL``.  A valence-labelled species
    (``Cval``, ``Siva``) is refused: rietx scatters it from the
    Waasmaier-Kirfel table, and the grammar has no label for it.
    """
    from ...crystallography.scattering import written_species

    s = written_species(species)[0].strip()
    mass = ""
    if s in ("D", "T"):
        mass, s = ("2" if s == "D" else "3"), "H"
    m = re.fullmatch(r"(\d*)([A-Za-z]{1,2})(?:(\d*)([+-]))?", s)
    valence = re.fullmatch(r"([A-Z][a-z]?)(val|va)", s)
    if not m and valence:
        raise ValueError(
            f"species {species!r} is the valence-electron form factor rietx "
            f"scatters {valence[1]} from (the Waasmaier-Kirfel table), and a "
            f"GSAS atom type ('aasv_nnn') has no label for one: its valence "
            f"is a charge ('TI+4'). Write {valence[1]!r} for the neutral atom "
            f"if GSAS's own {valence[1]} form factor will do")
    if not m:
        raise ValueError(
            f"species {species!r} is not an element, an ion or an isotope, and "
            f"a GSAS atom type ('aasv_nnn') names one of those")
    lead, element, magnitude, sign = m.groups()
    mass = mass or lead
    return (f"{element.upper()}{sign or ''}{magnitude or ''}"
            + (f"_{mass}" if mass else ""))


def to_structure(model: GsasModel, *, phase: int | None = None,
                 diagnostics: list[Diagnostic] | None = None):
    """Build a :class:`~rietx.schemas.Structure` from a parsed ``.EXP``.

    **The refine flags are parsed and not yet carried** (WP-2341): the cell's
    single ``ABC`` flag and each site's ``X`` and ``U`` letters are read, and
    every parameter arrives left to the plan (``vary=None``).  ``vary`` is now
    the caller's setting, and a flag from a file needs a record that it came
    from one before a plan can replace it, as ruled 2026-12-07 (WP-2341 task
    B2).  Until then the file's flags would read as the caller's own fixes.

    ``Uiso`` becomes ``Biso`` through :data:`EIGHT_PI_SQUARED`.  Species are
    title-cased to IUCr spelling (``CA`` → ``Ca``), reported as
    ``GSAS_EXP_SPECIES_NORMALISED`` where ``diagnostics=`` is passed — the channel
    and code shape ``structure_from_cif`` uses.

    **The phase scale is a start value**, 1e-3 on every build.  GSAS's
    ``model.histograms[...].scale`` and ``model.hap[...].phase_fraction`` are
    on its own normalisation, so neither is copied.

    ``phase`` picks one of a multi-phase file; with several phases and none
    named this raises rather than taking the first, following ``read_pattern``'s
    ``scan=`` rule that a selection is the caller's.

    Three refusals, each naming what it would otherwise have dropped:

    * **A magnetic phase** (GSAS phase type 2 or 3).  This reader does not
      read a ``.EXP`` magnetic block yet (the operators with their
      time-reversal signs and the site moments), so the nuclear half is all
      that could be imported and it would look complete.  A magCIF of the
      same structure is the route that reads (``Structure.from_cif``).
    * **A macromolecular phase** (type 4).  Its sites are on ``ATmmmm`` records
      with a different layout, which this reader does not read at all, so the
      phase would arrive with no atoms rather than with wrong ones.
    * **An anisotropic site.**  The six ``UIJ`` numbers are on the model, but
      which off-diagonal convention they follow is not settled by any file in
      this repo, and a wrong factor of two is a silently wrong Debye-Waller
      factor at high Q.  This is the refusal ``fullprof.to_structure`` makes
      about a ``β`` block, for the same reason and with the same remedy: a
      corroborating file.

    A **negative Uiso**, which a real refinement reaches, is read as the file
    states it: ``Atom.biso`` has no default bound (WP-1534).  A schema refusal that got past the checks above would name a
    ``Parameter`` and never the file, so the final build converts one.
    """
    import gemmi
    import numpy as np

    import rietx as rx

    from ...crystallography.wyckoff import coordinate_basis, stabilizer_rotations
    if not model.phases:
        raise GsasExpError(
            f"{model.path or '<model>'}: states no phases — a .EXP written "
            f"before any phase was entered carries histograms alone")

    if phase is None:
        if len(model.phases) != 1:
            named = ", ".join(f"{p.number}:{p.name!r}" for p in model.phases)
            raise GsasExpError(
                f"{model.path or '<model>'}: {len(model.phases)} phases "
                f"({named}) and none named — pass phase=N.  Which of them the "
                f"structure is is the caller's choice, not this reader's")
        chosen = model.phases[0]
    else:
        matches = [p for p in model.phases if p.number == phase]
        if not matches:
            have = ", ".join(str(p.number) for p in model.phases)
            raise GsasExpError(
                f"{model.path or '<model>'}: no phase {phase} — this file "
                f"carries {have}")
        chosen = matches[0]

    if chosen.kind is None:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}) has no phase type — the file states no "
            f"'EXPR NPHAS' record, so nothing says whether it is nuclear, "
            f"magnetic or macromolecular.  Reading it as nuclear is the one "
            f"assumption that would silence the magnetic refusal below, so it "
            f"is refused instead.  The cell and sites are on `model.phases`")
    if chosen.magnetic:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}) is magnetic (GSAS phase type {chosen.kind}), "
            f"and this reader does not read a `.EXP` magnetic block yet: it "
            f"would need the magnetic operators with their time-reversal "
            f"signs and each site's moment components mapped onto "
            f"`Phase.magnetic_symmetry` and "
            f"`Atom.moment`, and no `.EXP` record is.  Importing its nuclear "
            f"half would hand back a structure that looks complete while the "
            f"magnetic contribution went unmentioned.  The numbers are on "
            f"`model.phases`; a magCIF of the same structure reads, through "
            f"`Structure.from_cif`")
    if chosen.kind == 4:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}) is macromolecular (GSAS phase type 4), whose "
            f"sites are written on ATmmmm records this reader does not read — "
            f"so the phase would arrive with no atoms rather than with wrong "
            f"ones")
    aniso = [a.label for a in chosen.atoms if a.anisotropic]
    if aniso:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} has "
            f"{len(aniso)} anisotropic site(s) ({', '.join(aniso)}).  The six "
            f"UIJ values are on `model.phases[…].atoms[…].uij`, but which "
            f"off-diagonal convention GSAS wrote them in is not settled by any "
            f"file in this repo, and a wrong factor of two is a silently wrong "
            f"Debye-Waller factor at high Q")
    cell = chosen.cell

    # GSAS's own words for the X flag are "XYZ's are to be refined **as
    # permitted by symmetry**", and rietx models exactly that: coordinates
    # enter θ as site-symmetry DOFs, and a site with none of them refuses a
    # vary request outright.  So the flag is carried through the same basis
    # GSAS was speaking about rather than onto x/y/z directly — otherwise
    # fluorapatite's F4, on a zero-freedom special position with its X flag
    # set, makes the whole import raise on a file GSAS refined happily.
    # gemmi's own refusal names neither the file nor the phase, and a partially
    # entered experiment carries no `SG SYM` record at all, so the symbol is
    # crossed here rather than left to raise from two modules away.
    try:
        sg = gemmi.SpaceGroup(chosen.space_group)
    except (ValueError, RuntimeError) as exc:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}) states the space-group symbol "
            f"{chosen.space_group!r}, which is not one this build resolves "
            f"({exc}).  The cell and sites are on `model.phases`") from exc
    frozen: list[int] = []

    rewrites: dict[str, tuple[str, list[int]]] = {}
    sites: list[dict] = []
    for i, atom in enumerate(chosen.atoms):
        species = normalize_species(atom.species)
        if species != atom.species:
            rewrites.setdefault(atom.species, (species, []))[1].append(i)
        xyz = np.array([atom.x, atom.y, atom.z])
        movable = len(coordinate_basis(stabilizer_rotations(sg, xyz))) > 0
        if atom.refine_xyz and not movable:
            frozen.append(i)       # by index: a label may repeat here
        sites.append(dict(
            label=atom.label, species=species, xyz=(atom.x, atom.y, atom.z),
            vary_xyz=atom.refine_xyz and movable,
            occupancy=atom.occupancy, vary_occupancy=atom.refine_occupancy,
            biso=(atom.uiso or 0.0) * EIGHT_PI_SQUARED, vary_biso=atom.refine_u))

    # Every schema object the conversion builds is built **here**, inside one
    # try, rather than as it goes — the shape ``gsas2.to_structure`` uses and
    # for the same reason: a schema refusal that reached a caller would name a
    # ``Parameter`` and never the file, which is the one thing
    # ``io/CLAUDE.md`` forbids a reader.  The shape the corpus contains (an
    # anisotropic site) is refused by name above; this is the class rather
    # than a second instance.
    # GSAS names an atom by its number, so a repeated label, or one that
    # cannot be a path segment, is legal there and renaming it loses nothing;
    # a phase here refuses one (WP-2140)
    renames = renamed_labels([site["label"] for site in sites],
                             [site["species"] for site in sites])
    for k, _, new in renames:
        sites[k]["label"] = new
    labels = [site["label"] for site in sites]
    if renames and diagnostics is not None:
        diagnostics.append(labels_renamed(
            model.path or "<model>", chosen.name or f"phase {chosen.number}",
            renames, labels))
    try:
        structure = rx.Structure(phases=[rx.Phase(
            name=chosen.name or f"phase {chosen.number}",
            space_group=chosen.space_group,
            cell=rx.Cell(
                a=rx.Parameter(value=cell.a, min=1.0),
                b=rx.Parameter(value=cell.b, min=1.0),
                c=rx.Parameter(value=cell.c, min=1.0),
                alpha=rx.Parameter(value=cell.alpha),
                beta=rx.Parameter(value=cell.beta),
                gamma=rx.Parameter(value=cell.gamma)),
            atoms=[rx.Atom(
                label=site["label"], species=site["species"],
                x=rx.Parameter(value=site["xyz"][0]),
                y=rx.Parameter(value=site["xyz"][1]),
                z=rx.Parameter(value=site["xyz"][2]),
                occ=rx.Parameter(value=site["occupancy"], min=0.0),
                biso=rx.Parameter(value=site["biso"]))
                for site in sites],
            scale=rx.Parameter(value=1e-3, min=0.0))])
    except ValueError as exc:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}) states values this build's schema refuses "
            f"({exc}).  The file's own numbers are on `model.phases`") from exc
    from ...crystallography.symmetry import check_phase_cell_ties
    try:
        check_phase_cell_ties(structure.phases[0], prefix="phases.0")
    except ValueError as exc:
        raise GsasExpError(
            f"{model.path or '<model>'}: phase {chosen.number} "
            f"({chosen.name!r}): {exc}") from exc

    # a site whose own images coincide is one atom on its special position
    # (#1007), said here because this is the channel the schema lacks
    structure = merge_site_twins(structure, diagnostics=diagnostics,
                                 source=model.path or "<model>")
    if diagnostics is not None:
        named = model.path or "<model>"
        for raw, (canonical, places) in rewrites.items():
            why = ("The isotope number after the underscore is the mass "
                   "number, now in front." if "_" in raw else
                   "The upper-case token is now in IUCr spelling.")
            diagnostics.append(Diagnostic(
                level="info", code="GSAS_EXP_SPECIES_NORMALISED",
                message=f"Species {raw!r} in {named} was read as "
                        f"{canonical!r}. {why}",
                where=[f"{_atom_paths.base(0, labels, i)}.species" for i in places]))
        if frozen:
            diagnostics.append(Diagnostic(
                level="info", code="GSAS_EXP_COORDINATES_SYMMETRY_FIXED",
                message=(
                    f"{named}: {len(frozen)} site(s) carry GSAS's X refine "
                    f"flag but sit on fully fixed special positions "
                    f"({', '.join(sites[i]['label'] for i in frozen)})."),
                where=[f"{_atom_paths.base(0, labels, i)}.x" for i in frozen]))
        _left_out(model, chosen, diagnostics)
    return structure


# ------------------------------------------------------------------ writing it
#
# :func:`write_field` and :func:`write_record` are **public and shared**, for
# the reason :func:`read_icons` is: the card index is GSAS's, not this file
# kind's, so an instrument-parameter file writes its fields the same way an
# experiment file does and ``io/instrument_profile.py``'s ``.prm`` writer calls
# them rather than carrying a second copy.  Two writers spelling one record two
# ways is how they come to disagree about it, which the two readers did until
# WP-1118.

#: The column widths the writer fills, each quoted from the read above rather
#: than restated.  A number is the ten columns :func:`_num` slices off ``ABC``,
#: ``ANGLES`` and the atom records; a species or a site label is the eight
#: :func:`_text` takes; a payload is what a card has left once its key is
#: written.  A ``.prm``'s ``PRCF`` fields are wider, which is why
#: :func:`write_field` takes the width rather than holding one.
_WRITE_NUMBER = 10
_WRITE_LABEL = 8
_WRITE_PAYLOAD = RECORD_BYTES - KEY_BYTES

#: The two counts the *format* cannot exceed, as opposed to this build:
#: ``EXPR NPHAS`` states nine phase types in nine ``I5`` fields, and the
#: ``ATmmmA`` key numbers a site in three columns.
_WRITE_MAX_PHASES = 9
_WRITE_MAX_ATOMS = 999

#: The ``VERSION`` this writer stamps — the edition :data:`SPEC` names, which
#: is the one ``FAP.EXP`` states.  Written rather than left blank because the
#: field says which layout the records below follow.
_WRITE_VERSION = 6


def write_field(value: float, width: int, *, what: str,
                narrowed: list[tuple[str, float, float]]) -> str:
    """``value`` as the most precise text that fits ``width`` columns.

    The inverse of :func:`_num`, and the rule both GSAS writers rest on: **the
    field is the contract**.  A GSAS card is read by column, so a number is
    worth exactly as many characters as its field has and the writer's job is
    to spend them.  ``%g`` descending from seventeen significant digits gives
    the shortest text that fits, which — where the value's own ``repr`` fits —
    *is* that ``repr``, so every realistic cell edge, coordinate and occupancy
    crosses bit-identically and only a value needing more than its field is
    narrowed at all.

    A narrowed value is **recorded** rather than dropped in silence: the caller
    gets one diagnostic naming how many and the worst of them
    (:func:`from_structure`).  A non-finite one is **refused**, because ``inf``
    fits ten columns and reads back as a float — a cell edge of infinity would
    round-trip perfectly into a structure no program can refine.

    **The decimal point is always written**, and this is the one place a round
    trip through *this* package cannot catch the mistake.  A Fortran ``F`` or
    ``E`` edit descriptor supplies the decimal point from its own ``d`` when
    the input field has none, which is why punched data could leave it out —
    so ``90`` in an ``F10.6`` field is 9e-5 to the program this file is *for*,
    while :func:`_num`'s ``float`` reads 90 and every test here passes.  Real
    GSAS files write ``0.333333`` and ``0.000000E+00`` for the same reason.
    """
    if not math.isfinite(value):
        raise ValueError(
            f"{what} is {value!r}, which no GSAS field can state.  The token "
            f"Python writes for it fits the column and reads back as a float, "
            f"so the file would round-trip into a model nothing can refine "
            f"rather than failing here, where the value is still in hand")
    for digits in range(17, 0, -1):
        text = f"{value:.{digits}g}".upper()
        if "." not in text:
            mantissa, _, exponent = text.partition("E")
            text = mantissa + "." + (f"E{exponent}" if exponent else "")
        if len(text) <= width:
            if float(text) != value:
                narrowed.append((what, value, float(text)))
            return text.rjust(width)
    raise ValueError(
        f"{what} is {value!r}, which no {width}-column GSAS field can hold at "
        f"any precision")


def write_record(key: str, payload: str = "") -> str:
    """One 80-character card: a twelve-character key and its payload.

    The width is structural — GSAS read these files by direct access and
    ``registry._matches_gsas_exp`` measures it — so a payload that would
    overrun is a refusal rather than a truncation.  Cutting a title at column
    80 is a repair, and a repair a writer cannot report is one it may not make.

    Two more refusals, both about the *characters* rather than the count, and
    both placed here because this is the one function that spells a card.

    **A line break is refused.**  :func:`split_records` splits on CR and LF, so
    one inside a payload cuts the card in two and the halves are read as
    records with keys the writer never wrote — the same accident that
    function's docstring names from the reading side, arriving here through a
    ``title`` or a ``phase.name``.

    **A character ``latin-1`` cannot spell is refused.**  A ``.EXP`` is a byte
    format and :func:`write_gsas_exp` encodes one, so a Greek α in a phase name
    otherwise raised ``UnicodeEncodeError`` at the encode, naming a byte offset
    into the whole file rather than the field the caller can fix.
    """
    if len(key) != KEY_BYTES:                                # pragma: no cover
        raise ValueError(f"{key!r} is not a {KEY_BYTES}-character record key")
    if len(payload) > _WRITE_PAYLOAD:
        raise ValueError(
            f"a .EXP card's payload is {_WRITE_PAYLOAD} columns and record "
            f"{key.strip()!r} needs {len(payload)}: {payload.strip()!r}.  The "
            f"80-character width is what GSAS fetched these records by, so it "
            f"is not a field this writer may overrun")
    if "\r" in payload or "\n" in payload:
        raise ValueError(
            f"record {key.strip()!r} carries a line break: "
            f"{payload.strip()!r}.  A card index is split on CR and LF, so the "
            f"card would be read back as two records under keys nothing wrote "
            f"— a silent corruption rather than a failure")
    try:
        payload.encode("latin-1")
    except UnicodeEncodeError as exc:
        raise ValueError(
            f"record {key.strip()!r} carries {payload[exc.start:exc.end]!r}, "
            f"which latin-1 cannot spell: {payload.strip()!r}.  A .EXP is a "
            f"byte format and this is the field that has to change, which an "
            f"encode error over the finished file could not say") from None
    return f"{key}{payload}".ljust(RECORD_BYTES)


def _merged_flag(params, *, what: str, merged: list[str]) -> bool:
    """One GSAS refine flag for several rietx parameters.

    GSAS states one flag for the whole cell and one ``X`` letter for a site's
    three coordinates, both meaning "refine **as permitted by symmetry**" —
    which is why :func:`to_structure` spreads each of them over the six or
    three parameters it arrives as.  Writing one back is therefore a merge, and
    the flag is set where **any** member varies: a file saying "this cell
    refined" and freeing one parameter too many carries more of the caller's
    protocol than one saying it did not refine at all.

    Where the members disagree the group is *named*, so the caller learns which
    held parameter the file now frees here rather than from GSAS.
    """
    flags = [bool(p.vary) for p in params]
    if any(flags) and not all(flags):
        merged.append(what)
    return any(flags)


def _write_label(text: str, *, what: str) -> str:
    """A species token or a site label, in its eight columns.

    Whitespace *inside* the field is fine — this is a fixed-column format, so
    :func:`_text` recovers ``"C a"`` intact, where the whitespace-tokenized
    ``.inp`` and ``.pcr`` writers both have to refuse it.  Whitespace at either
    end is not: :func:`_text` strips, so it would come back a different name.
    """
    if not text.strip():
        raise ValueError(
            f"{what} is {text!r}, and a blank site label reads back as the "
            f"site's species — GSAS's own fallback for a record that names "
            f"none, so the atom would return under another name rather than "
            f"failing here")
    if text != text.strip():
        raise ValueError(
            f"{what} is {text!r}, which has whitespace at one end.  A .EXP "
            f"field is fixed-width and is read back stripped, so the name "
            f"would come back as {text.strip()!r} — a silent rename.  Space "
            f"*inside* the name is fine, this format being columns rather "
            f"than tokens")
    if len(text) > _WRITE_LABEL:
        raise ValueError(
            f"{what} is {text!r}, which is {len(text)} characters against the "
            f"{_WRITE_LABEL} an A8 field holds.  Truncating it would hand the "
            f"site back under a name nobody chose")
    return f"{text:<{_WRITE_LABEL}}"


def _unwritten_terms(phase) -> list[tuple[str, str, str, str, list[str]]]:
    """The phase terms away from their off state that this writer leaves out.

    GSAS keeps the widths, March-Dollase and extinction with a histogram
    (``HAPp h PRCF``, ``PREFO``, ``EXTPOW``), and the file has none.  It keeps
    a spherical-harmonics texture on the phase, in ``CRSp  OD`` records
    (EXPGUI's ``readexp.tcl``, ``ODF*-get``/``-set``, revision 1.2 at
    https://github.com/ccdc-opensource/dash/blob/5f72b6f6e078/expcli/readexp.tcl),
    which this writer does not write.

    One row per term: its words in a message, its value there (empty where it
    is not a number or two), its line in the export dialog and that line's
    path under the phase, and its parameters' paths there.  A Stephens block
    replaces ``lor_strain``, whose stored value rietx then ignores
    (``CompiledModel.lor_strain_term``).
    """
    from ...help import UNIT_DISPLAY

    def unit(param) -> str:
        return f" {UNIT_DISPLAY.get(param.unit, param.unit)}" if param.unit else ""

    block = phase.microstrain
    broadening: list[str] = []
    values: list[str] = []
    for shape, prefix in (("Lorentzian", "lor"), ("Gaussian", "gauss")):
        widths = {word: getattr(phase, f"{prefix}_{word}")
                  for word in ("size", "strain")
                  if getattr(phase, f"{prefix}_{word}").value != 0.0
                  and not (f"{prefix}_{word}" == "lor_strain" and block is not None)}
        if not widths:
            continue
        broadening += [f"{prefix}_{word}" for word in widths]
        # the pair shares a unit on a 2θ axis, said once; on a flight-time one not
        units = [unit(p) for p in widths.values()]
        tail = units[0] if len(set(units)) == 1 else ""
        said = [f"{word} {p.value:.3g}{'' if tail else u}"
                for (word, p), u in zip(widths.items(), units, strict=True)]
        values.append(f"{shape} {', '.join(said)}{tail}")
    if block is not None:
        strain = [f"microstrain.{name}" for name in type(block).model_fields
                  if getattr(block, name).value != 0.0]
        broadening += strain
        values += ["anisotropic strain"] if strain else []
    po, texture, extinction = (phase.preferred_orientation, phase.texture,
                               phase.extinction)
    r = f"{po.r.value:.6g}" if po is not None else ""
    if r == "1":  # six digits rounded it onto its off state
        r = repr(po.r.value)
    rows = [
        ("sample broadening", "; ".join(values), "Sample broadening", "",
         broadening),
        ("preferred orientation", f"r = {r}",
         "Preferred orientation", "preferred_orientation.r",
         ["preferred_orientation.r"] if po is not None and po.r.value != 1.0
         else []),
        ("texture", "", "Spherical-harmonics texture", "texture",
         [f"texture.{name}" for name, c in texture.coefficients.items()
          if c.value != 0.0] if texture is not None else []),
        ("extinction", (f"{extinction.value:.3g}{unit(extinction)}"
                        if extinction is not None else ""), "Extinction", "extinction",
         ["extinction"] if extinction is not None and extinction.value != 0.0
         else []),
    ]
    return [row for row in rows if row[-1]]


def from_structure(structure: Structure, *, title: str = "",
                   diagnostics: list[Diagnostic] | None = None) -> str:
    """Serialise ``structure`` as GSAS-I ``.EXP`` text — the inverse of
    :func:`to_structure`.

    Carries exactly what :func:`to_structure` reads back: per phase, the space
    group, the six cell edges, and every atom's coordinates, occupancy,
    displacement and ``vary``.  ``Biso`` goes back through
    :data:`EIGHT_PI_SQUARED` to the ``Uiso`` the ``ATmmmB`` record holds.  Two
    fields are *derived* rather than carried, because GSAS states them and a
    ``Structure`` does not: each site's ``multiplicity``, from its own orbit
    under the space group, and the ``CHMF`` unit-cell contents, which are the
    occupancies summed over those multiplicities.

    **This is the first writer here whose columns are fixed**, and that changes
    two things the ``.inp`` and ``.pcr`` writers did not have to decide.

    *A field is a budget.*  :func:`write_field` spends every column it has, so a
    value whose own ``repr`` fits ten characters crosses bit-identically and
    one that does not is written to the precision the field holds and
    **named** — ``GSAS_EXP_VALUE_NARROWED``, once per file with the worst of
    them, rather than once per value, since on a converged model most refined
    numbers narrow and a row that fires on every file is one a reader learns to
    skip.  A ``Uiso`` divided out of a ``Biso`` is the usual case: ten columns
    hold it to about 1e-7 of itself, five orders below any esd a refinement
    reports.

    *A flag can be narrower than the model.*  GSAS refines the cell under one
    flag and a site's coordinates under one letter, so writing back the six and
    the three ``vary`` values is a merge (:func:`_merged_flag`): the flag is
    set where any member varies, and a group whose members disagree is named,
    ``GSAS_EXP_REFINE_FLAG_MERGED``.

    Space groups are written ``get_spacegroup(phase.space_group).xhm()``, never
    the phase's stored spelling, so a setting a reader *resolved* is not
    laundered back into an ambiguous symbol ([1324] and both sibling writers).
    ``SG SYM`` takes the whole payload, so the ``:2``/``:R`` suffix reaches
    this package's reader intact. Whether GSAS itself reads ``R -3 c:R`` or
    ``F d -3 m:2`` as that setting is not measured: no GSAS run has checked
    it, and FullProf, measured, stops on an axis suffix
    (WP-1911 Part A).

    **What does not carry**, because :func:`to_structure` never builds it: the
    instrument, the histograms and everything on them — wavelengths, the
    profile coefficients, the background, the excluded regions, the converged
    figures of merit.  The file states ``EXPR NHST`` of zero, which is the
    honest shape rather than an omission: it is exactly what a ``.EXP`` written
    before any data was loaded looks like, and this reader already has a
    sentence for one.  The phase scale does not carry either: the read seeds
    it in the other direction, since GSAS's is on its own normalisation
    (:func:`to_structure`).  Those are absent from every file written here, so no diagnostic
    names them.  A phase's sample broadening, preferred orientation, texture
    and extinction are left out too, and each one that is away from its off
    state is named, ``EXPORT_FIELD_NOT_WRITTEN`` (:func:`_unwritten_terms` has
    where GSAS keeps each, #2582).  The same code names a phase whose
    intensities rietx does not take from its atoms
    (:func:`~.export_loss.intensities_not_written`), a peak equation, which is
    not translated, and the restraints and rigid bodies (WP-1911).

    A species is written as the atom rietx computes, in the manual's type
    grammar (:func:`gsas_species`).  Where rietx computes the neutral atom for
    an ion its table lacks (``Fe+``), the file states the neutral element, and
    the label is named, ``GSAS_EXP_SPECIES_WRITTEN_NEUTRAL``.

    Four refusals besides the two in :func:`_write_label`.  More than
    :data:`_WRITE_MAX_PHASES` phases or :data:`_WRITE_MAX_ATOMS` sites in one,
    both limits of the format's own key and record layout rather than of this
    build.  An **anisotropic site**, which :func:`to_structure` refuses on the
    way in because no file here settles GSAS's off-diagonal convention — so
    writing six numbers under a convention this module declines to read would
    be worse than declining to write them.  And a **non-finite** value, in
    :func:`write_field`.
    """
    import numpy as np

    from ..._about import DIST_NAME
    from ...crystallography.symmetry import (
        expand_positions,
        get_spacegroup,
        refuse_distortion_modes,
        refuse_magnetic_phase,
        refuse_operation_list,
        refuse_parent_cell,
        refuse_propagation_vector,
    )
    from .export_loss import refuse_without_atoms

    refuse_without_atoms(structure, "write_gsas_exp()")
    if len(structure.phases) > _WRITE_MAX_PHASES:
        raise ValueError(
            f"a .EXP states its phase types on one 'EXPR NPHAS' record of "
            f"{_WRITE_MAX_PHASES} I5 fields, and this structure has "
            f"{len(structure.phases)} phases.  A tenth has nowhere to be "
            f"typed, and an untyped phase is what to_structure refuses on the "
            f"way back in")

    narrowed: list[tuple[str, float, float]] = []
    merged: list[str] = []
    cards = [
        write_record("     VERSION", f"{_WRITE_VERSION:5d}"),
        write_record("      DESCR ", f"  {title}"),
        # HSTRY is GSAS's own record for "which program touched this file",
        # and the reader ignores it — so the provenance line goes there rather
        # than into DESCR, which is the caller's title.
        write_record("    HSTRY  1", f"  written by {DIST_NAME}"),
        write_record(" EXPR NPHAS ", "".join(
            f"{1 if i < len(structure.phases) else 0:5d}"
            for i in range(_WRITE_MAX_PHASES))),
        write_record(" EXPR  NHST ", f"{0:5d}"),
    ]

    for n, phase in enumerate(structure.phases, start=1):
        where = f"phases.{n - 1}"
        if len(phase.atoms) > _WRITE_MAX_ATOMS:
            raise ValueError(
                f"phase {phase.name!r} has {len(phase.atoms)} sites, and the "
                f"ATmmmA record numbers a site in three columns — site "
                f"{_WRITE_MAX_ATOMS + 1} has no key")
        refuse_operation_list(phase, "a GSAS `.EXP`")
        refuse_distortion_modes(phase, "a GSAS `.EXP`")
        refuse_parent_cell(phase, "a GSAS `.EXP`")
        refuse_magnetic_phase(phase, "a GSAS `.EXP`")
        refuse_propagation_vector(
            phase, "a GSAS `.EXP`",
            why="the GSAS manual's phase records state no propagation vector")
        sg = get_spacegroup(phase.space_group)
        cell = phase.cell
        edges = (cell.a, cell.b, cell.c)
        angles = (cell.alpha, cell.beta, cell.gamma)
        cell_refined = _merged_flag(
            edges + angles, what=f"{where}.cell", merged=merged)

        try:
            cards.append(write_record(f"CRS{n}    PNAM", f"  {phase.name}"))
        except ValueError as exc:
            # a CIF can give its phase a name longer than a card (WP-2432)
            raise ValueError(f"{exc}.  Set {where}.name to a name of at most "
                             f"{_WRITE_PAYLOAD - 2} latin-1 characters") from None
        cards.append(write_record(f"CRS{n}   NATOM", f"{len(phase.atoms):5d}"))
        cards.append(write_record(f"CRS{n}  ABC   ", "".join(
            write_field(p.value, _WRITE_NUMBER, what=f"{where}.cell.{k}",
                   narrowed=narrowed)
            for k, p in zip("abc", edges, strict=True))
            # the flag sits at payload column 34 and the damping code at 39
            + "    " + ("Y" if cell_refined else "N") + "    0"))
        cards.append(write_record(f"CRS{n}  ANGLES", "".join(
            write_field(p.value, _WRITE_NUMBER, what=f"{where}.cell.{k}",
                   narrowed=narrowed)
            for k, p in zip(("alpha", "beta", "gamma"), angles, strict=True))))
        cards.append(write_record(f"CRS{n}  SG SYM", f"  {sg.xhm()}"))

        contents: dict[str, float] = {}
        for i, atom in enumerate(phase.atoms):
            site = _atom_paths.under(where, phase.atoms, i)
            if atom.aniso is not None:
                raise ValueError(
                    f"{site} ({atom.label!r}) is anisotropic, and to_structure "
                    f"refuses an anisotropic .EXP site on the way in: which "
                    f"off-diagonal convention GSAS writes UIJ in is settled by "
                    f"no file in this repo, and a wrong factor of two is a "
                    f"silently wrong Debye-Waller factor at high Q.  Writing "
                    f"six numbers under a convention this module declines to "
                    f"read back would be the same guess in the other "
                    f"direction")
            try:
                typ = gsas_species(atom.species)
            except ValueError as exc:
                raise ValueError(f"{site} ({atom.label!r}): {exc}") from None
            species = _write_label(typ, what=f"{site}.species")
            label = _write_label(atom.label, what=f"{site}.label")
            xyz = (atom.x, atom.y, atom.z)
            multiplicity = len(expand_positions(
                sg, np.array([atom.x.value, atom.y.value, atom.z.value])))
            contents[typ] = (contents.get(typ, 0.0)
                             + atom.occ.value * multiplicity)
            head = (f"  {species}" + "".join(
                write_field(p.value, _WRITE_NUMBER, what=f"{site}.{k}",
                       narrowed=narrowed)
                for k, p in zip(("x", "y", "z"), xyz, strict=True))
                + write_field(atom.occ.value, _WRITE_NUMBER, what=f"{site}.occ",
                         narrowed=narrowed)
                + label + f"{multiplicity:4d}" + " 000")
            # 'I' for isotropic, then the F/X/U letters, at payload column 62
            codes = ("I"
                     + ("F" if atom.occ.vary else " ")
                     + ("X" if _merged_flag(xyz, what=f"{site}.xyz",
                                            merged=merged) else " ")
                     + ("U" if atom.biso.vary else " "))
            tail = (write_field(atom.biso.value / EIGHT_PI_SQUARED, _WRITE_NUMBER,
                           what=f"{site}.biso", narrowed=narrowed)
                    + " " * 52 + codes)
            cards.append(write_record(f"CRS{n}  AT{i + 1:3d}A", head))
            cards.append(write_record(f"CRS{n}  AT{i + 1:3d}B", tail))

        # The unit-cell content is *derived* and `to_structure` discards
        # `formula` outright, so narrowing one loses nothing a round trip could
        # show — it does not join the count of values that did.
        derived: list[tuple[str, float, float]] = []
        for j, (species, total) in enumerate(contents.items(), start=1):
            cards.append(write_record(
                f"CRS{n}  CHMF{j:2d}",
                f"  {_write_label(species, what=f'{where}.atoms species')}"
                + write_field(total, _WRITE_NUMBER, what=f"{where}.atoms",
                         narrowed=derived)))

    cards.append(write_record(TERMINATOR, "  Last EXP file record"))

    # a .EXP with no histogram holds no histogram-phase record, so the phase
    # scale and every term GSAS keeps there (the sample broadening, preferred
    # orientation, extinction) are left out, as are the phase's texture
    # records; the export dialog lists each in use (WP-2378), and a Python
    # caller is told of each but the scale, which no file written here holds
    # (#2582)
    from .export_loss import (
        CODE_NOT_WRITTEN,
        PEAK_EQUATION,
        and_list,
        constraints_left_out,
        intensities_not_written,
        not_written,
        peak_equations,
        record,
    )
    left_out: list[str] = []
    named: list[str] = []
    terms: list[str] = []
    for i, phase in enumerate(structure.phases):
        at = f"phases.{i}"
        record(f"{at}.scale", "Phase scale")
        here: list[str] = []
        for what, value, line, line_at, paths in _unwritten_terms(phase):
            record(f"{at}.{line_at}" if line_at else at, line)
            left_out += [f"{at}.{path}" for path in paths]
            here.append(f"{what} ({value})" if value else what)
            if what not in terms:
                terms.append(what)
        if here:
            named.append(f"the {and_list(here)} of {phase.name!r}")
    if left_out:
        with_histogram = [t for t in terms if t != "texture"]
        why = []
        if with_histogram:
            kept = ("such terms" if with_histogram == terms
                    else f"the {and_list(with_histogram)}")
            why.append(f"GSAS keeps {kept} with a histogram, and this file has none.")
        if "texture" in terms:
            why.append("rietx does not write GSAS's texture records.")
        not_written(
            diagnostics, where=left_out, file=".EXP",
            what="; ".join(named),
            instead=" ".join([*why, "The file holds nothing instead."]),
            suggestion=("In GSAS, set what is missing after you add the data and "
                        "before you compare results."))
    equations = peak_equations(structure)
    if equations:
        for path, _ in equations:
            record(path, PEAK_EQUATION)
        not_written(
            diagnostics, where=[path for path, _ in equations], file=".EXP",
            what="; ".join(f"the {words}" for _, words in equations),
            instead="rietx does not translate a peak equation into GSAS's terms.",
            suggestion=("Refine without the equation in rietx before you compare "
                        "results with GSAS."))
    intensities_not_written(diagnostics, structure, file=".EXP", program="GSAS")
    constraints_left_out(diagnostics, structure, code=CODE_NOT_WRITTEN,
                         file=".EXP", program="GSAS")
    if diagnostics is not None:
        from ...help import _setting_words

        if narrowed:
            what, value, written = max(
                narrowed, key=lambda row: abs(row[2] - row[1]) / (abs(row[1]) or 1.0))
            # `what` is a dot-path, kept in `where`; the message names it in
            # words, as the export dialog shows it (WP-2378)
            diagnostics.append(Diagnostic(
                level="info", code="GSAS_EXP_VALUE_NARROWED",
                message=(
                    f"{len(narrowed)} value(s) need more than "
                    f"{_WRITE_NUMBER} characters and were narrowed to fit "
                    f"the fixed columns of a .EXP. The largest change is the "
                    f"{_setting_words([what], structure, start=False)}: "
                    f"{value!r} → {written!r}."),
                where=[row[0] for row in narrowed]))
        if merged:
            # the export dialog's line per group (WP-2378)
            for group in merged:
                record(group, f"Refine flags of {_setting_words([group], start=False, place=False)}",
                       "all freed")
            diagnostics.append(Diagnostic(
                level="warning", code="GSAS_EXP_REFINE_FLAG_MERGED",
                message=(
                    f"{len(merged)} group(s) hold some members and free "
                    f"others ({_setting_words(merged, structure, start=False)}). "
                    f"They were written free, "
                    f"so the file frees a parameter this structure holds."),
                suggestion="Hold or free the whole group before you write.",
                where=list(merged)))
        from ...crystallography.scattering import written_neutral_diagnostics
        diagnostics.extend(written_neutral_diagnostics(
            structure, level="info", code="GSAS_EXP_SPECIES_WRITTEN_NEUTRAL",
            program="GSAS"))
    return "\r\n".join(cards) + "\r\n"


def write_gsas_exp(structure: Structure, path: str | Path, *, title: str = "",
                   diagnostics: list[Diagnostic] | None = None) -> None:
    """Write ``structure`` to ``path`` as a GSAS-I ``.EXP``.

    Parameters
    ----------
    structure
        The phases to write, with no instrument or data. A phase with a cell and no
        atoms is refused, and so is an anisotropic site.
    path
        The file to write. An existing one is overwritten.
    title
        A line of your own for the experiment's title. Empty leaves it blank.
    diagnostics
        A list that gains a :class:`Diagnostic` naming what the file leaves out or
        rounds to fit its columns. ``None`` collects none.

    Notes
    -----
    ``latin-1``, because a ``.EXP`` is a byte format — the same decoding
    :func:`_records` reads one with.  See :func:`from_structure` for exactly
    what carries and what does not.
    """
    Path(path).write_bytes(
        from_structure(structure, title=title,
                       diagnostics=diagnostics).encode("latin-1"))
