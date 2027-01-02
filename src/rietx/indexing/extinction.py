"""Extinction-symbol determination: which systematic absences the pattern shows.

:func:`determine_extinction_symbol` takes an indexed lattice and the pattern it
came from and returns a **ranked list of extinction classes**, each listing the
space groups it contains.  It closes the ``index → space group → Le Bail →
Rietveld`` workflow, and its founding rule is the FitReport's one rank up, in its
sharpest form:

**The observable is the extinction symbol, not the space group.**  Only
systematic absences reach a powder pattern, so every space group sharing an
absence set produces an *identical* pattern — centrosymmetric/non-centro\
symmetric pairs, enantiomorphs, and the mirror that separates ``P 63`` from
``P 63/m`` are all invisible here **by construction, not for want of counting
time**.  So :class:`~rietx.schemas.indexing.ExtinctionCandidate` carries a
``space_groups`` *list*, ``EXTINCTION_GROUPS_NOT_SEPARABLE`` fires whenever it
holds more than one, and nothing in this module can return one space group
from the data alone: only a declared :class:`ExtinctionPrior` (``restrict=``)
narrows a class, and ``EXTINCTION_PRIOR_APPLIED`` says what it removed.

**The classes are derived, never transcribed.**  Every gemmi setting whose
lattice matches the candidate is enumerated, its absence set is computed over the
hkl in range with ``ops.systematic_absences``, and the settings are grouped by
*identical* absence sets — the same discipline as ``wyckoff._compatible_lattice``
and ``stephens.strain_basis``.  It is therefore automatically right in
non-standard settings, which a transcription of *International Tables* A Table
3.2 is not: with the axes fixed by indexing, ``P n m a`` and ``P m n b`` are
different hypotheses about *this* cell, and both are enumerated.

**Three measured decisions shape the rest.**

1. *Count lines, not orbits.*  Two orbits routinely land at one 2θ (WP-1020's
   ``predicted_lines`` fix), and two reflections at one position are one
   observation and one Le Bail intensity.  Every count here — ``n_lines``,
   ``n_absent``, and the ``n_added`` of the nested comparison — is over distinct
   *positions*, which also makes the comparison immune to a class representative
   whose Laue group splits orbits more finely than the holohedry does.
2. *An absence you cannot see is not evidence.*  ``n_added`` counts only the
   **testable** forbidden lines: inside the fitted range, separated from
   every line the class still allows by ``model.forward._overlap_groups``' own
   FWHM criterion, **and left quiet by the class's own fitted pattern**
   (:func:`_model_is_quiet`, WP-1077).  Without the first two, a class whose
   extra absences all hide under allowed neighbours wins on parsimony alone —
   ΔBIC = −n·ln N with no measurement behind it — which is exactly the confident
   wrong singleton this milestone exists to prevent.  Without the third, the
   *refutation* becomes a measurement of the profile model; the story is under
   point 3.
3. *Direct absence evidence refutes; the fit only ranks — but it must be read
   against the right null model, and the plan's was wrong.*  The question is
   "does this forbidden position carry intensity nothing else explains?", and
   WP-1024's :func:`~rietx.indexing.workflow.absent_reflections` asks it
   against the fitted **background**.  That works for a lattice's phantom
   reflection, which sits in a gap; it fails here, because a forbidden position
   sits *inside* a dense predicted pattern.  Measured on the FAP lab pattern,
   whose space group is P 6₃/m: the forbidden 003 sits **0.89 FWHM** from the
   allowed (3,-1,2), which is ten times stronger, so its tail fills the window to
   **+27.6 σ** and the background test refutes the true class.  Asked against the
   class's own ``y_calc`` — background *plus every reflection the class still
   allows* — the same position reads **−3.9 σ**.  So the same function is called
   with ``y_calc`` in place of ``y_background``: one detector, one window, one
   threshold, referenced to the model that has to explain the data.  Where
   nothing is predicted nearby the two are the same test, which is why this is a
   generalisation rather than a second opinion.

   **Where something *is* predicted nearby, swapping the null model is not
   enough — the position is not evidence at all** (WP-1077).  A window filled by
   a neighbour's tail measures the accuracy of that tail, and a profile model is
   wrong there in a way counting statistics do not describe.  Measured on the
   round-robin corundum pattern (``tests/data/qarr/corundum.prn``, a corundum
   specimen rather than SRM 676a, R -3 c, 20-90°): at **sham** positions where no reflection of any kind is
   predicted, placed 1-3 FWHM from an allowed line, the same test clears 3 σ in
   **40-50 %** of cases, up to 24.7 σ — and it does so on the low-angle flank
   only (median +2.4 σ below a line against +0.1 σ above it), which names the
   cause as the unmodelled axial-divergence tail.  Freeing FCJ
   ``axial_sl``/``axial_hl`` in the shared profile fit takes Rwp 0.149 → 0.139
   and does **not** remove the refutation, so the repair is not a better
   profile.  It is :func:`_model_is_quiet`: a forbidden position is testable
   only where the class's own model predicts **less intensity than the test's
   own detection threshold**, so no error in a neighbour's tail — not even a
   total one — can manufacture a refutation.  Corundum's two flagged positions
   carry 20.0 σ and 25.7 σ of predicted neighbour tail; the seven the screen
   already read as absent carry 0.2-3.4 σ.  The bound is on a tail the model
   *draws*, so the class fits end at the closing windows (WP-1910,
   :func:`_screen_plan`).

**Scoring is a nested model comparison, not lowest Rwp.**  A class with fewer
absences has more reflections and always fits at least as well, so Rwp ranks the
least-constrained class first every time.  ``report.layer2.delta_bic`` and
``hamilton_justified`` are imported (not reimplemented — they are the same device
Layer 2 uses before adding a parameter) with the *more*-absent class as the
restricted model, and the reported ``delta_bic`` is BIC(class) − BIC(absence-free
lattice): negative favours the class, and the difference between two classes'
values is itself a ΔBIC because both share the reference.

**Nested only if each χ² is a minimum, and only over the lines it is charged
for** (WP-2076).  A Le Bail partition is not a minimum: a weak line in a gap
takes the rectified noise of its whole window, so the reference paid for false
peaks a class forbidding the line did not, and on a 1082-row synthetic sweep at
a correct cell main named a class excluding the true group on 318.  So every
compared fit is a Pawley (:data:`SCREEN_MODE`), and a class is scored on the
lattice less only its *testable* forbidden lines — the ``n_added`` its ΔBIC
counts.  Both halves were needed: Pawley alone lost round-robin corundum's
``R - c -``, because the reference's four untestable lines soaked up
neighbouring tails that the BIC did not charge for.  Under both, the wrong count
fell to 10 and corundum keeps its class at ΔBIC −46.

**Refutation is one-sided, and that is not a gap in the evidence.**  An extinction
symbol asserts *absences* and nothing else, so intensity at a forbidden position
contradicts it — while a class claiming **too few** absences asserts nothing that
the data can falsify.  ``P 1 c 1`` is a perfectly true statement about a P 2₁/c
pattern; it is merely not the most specific true one.  So a less restrictive class
is never ``refuted``, only outranked, and preferring the specific answer is exactly
what the nested comparison is for — which is also why the absence-free class always
survives to the end as the reference, and why :meth:`ExtinctionScreen.best_or_none`
needs a decisive *margin* rather than a refutation before it will answer at all.

Markvardsen, David, Johnson & Shankland (2001), *Acta Cryst.* **A57**, 47-54 is
the Bayesian formulation of this problem — a full posterior over **extinction
symbols** (their term and their unit of answer, which is the corroboration that
matters here) from the extracted intensities.  ΔBIC plus direct absence evidence
is the v1.0 form of the same logic; the posterior is a v2 fence.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

import gemmi
import numpy as np

from ..optimize.cancel import RefinementCancelled
from ..optimize.statistics import _chi2_absolute
from ..schemas.common import Diagnostic
from ..schemas.indexing import (
    CellCandidate,
    ExtinctionCandidate,
    ExtinctionPrior,
    ExtinctionScreen,
    PeakList,
)
from ..schemas.instrument import Instrument
from ..schemas.pattern import PatternData, require_two_theta
from ..schemas.plan import CLOSING_WINDOW_TOL
from ..schemas.results import require_two_theta_grid
from .fom import LINE_COINCIDENCE_RTOL, lattice_group
from .workflow import (
    ABSENT_SIGMA,
    ABSENT_WINDOW_FWHM,
    absent_mask,
    absent_reflections,
    structure_from_candidate,
)

#: The floor of the ΔBIC lead two classes need to be separated.  Kass & Raftery
#: (1995), *J. Am. Stat. Assoc.* **90**, 773, call a difference above 10 "very
#: strong" evidence; anything less is reported as an ambiguity rather than
#: resolved, which is the same posture ``ShiftScreen.separable`` takes one module
#: over.  Since WP-2076 the bar is max(this, :data:`SILENT_POSITIONS_UNDECIDED`·ln N
#: + d) (:func:`_decisive_margin`), so this floor binds only where 2·ln N + d < 10,
#: about N < 150 points.
DECISIVE_DELTA_BIC = 10.0

#: The number of silent positions' worth of ln N that never decides between two
#: extinction classes (the factor on ln N, not a count of positions; WP-2076,
#: ruled 2026-11-13).  Under the nested scoring a tested
#: forbidden position moves its class's ΔBIC by z² − ln N (Schwarz 1978), so a
#: position that shows nothing buys ln N and nothing else, and the d positions
#: where two classes differ carry χ²_d by chance, whose mean is d.
#: :meth:`~rietx.schemas.indexing.ExtinctionScreen.best_or_none` therefore
#: names the leading class only when its lead over the runner-up strictly
#: exceeds max(:data:`DECISIVE_DELTA_BIC`, value·ln N + d)
#: (:func:`_decisive_margin`).  The value 2 is ours, measured on one synthetic
#: family (rietx's forward model, Cu Bragg-Brentano, Ca/Si/O) and thirteen
#: real patterns, untested beyond.
SILENT_POSITIONS_UNDECIDED = 2

#: Background-subtracted Rwp of the **reference** fit (the absence-free class
#: under the frozen shared profile) above which the cell-free fit starts again
#: from other cells (:data:`PREFIT_RESTART_SCALES`), and above which, for the
#: best of those, the screen abstains, reported as
#: ``EXTINCTION_SCREEN_UNRELIABLE``.  The quantity is Toby's (2006, *Powder
#: Diffr.* **21**, 67) background-subtracted R_wp: the weighted misfit as a
#: fraction of the pattern's own *net* signal, so the bound is a statement about
#: the data rather than a count of anything.  A reference past it has not
#: modelled the *allowed* lines, and every absence test downstream reads that
#: misfit.
#: *(Chosen: WP-1910, 2026-12-29 — by Mike's review on PR #2674; it was 1/√2,
#: half of the net weighted power unexplained, and 0.55 is a measured number
#: with no such meaning.  Right cells that get a class read up to 0.526, and
#: false minima on corundum stop at 0.602.  Chosen on 38 measured patterns and
#: checked on 22 others.)*
REFERENCE_NET_RWP_MAX = 0.55

#: The factors on the given a, b and c, angles as given, at which the cell-free
#: fit starts again when the reference fit of its first cell is past
#: :data:`REFERENCE_NET_RWP_MAX` or could not be read.  The start with the
#: lowest Rwp is screened.
#: *(Chosen: WP-1910, 2026-12-29 — the starts of the rule Mike's review on
#: PR #2674 measured.)*
PREFIT_RESTART_SCALES = (0.99, 0.995, 1.005, 1.01)

#: Avogadro's number times 10⁻²⁴ cm³ per Å³, so that a density in g/cm³, a
#: cell volume in Å³ and a formula weight in g/mol give the formula units per
#: cell as Z = ρ·V·N_A_CM3_PER_A3 / M.  N_A = 6.022 140 76 × 10²³ mol⁻¹ is exact
#: in the SI since 2019 (CODATA 2018).
N_A_CM3_PER_A3 = 0.602214076

#: How far a measured density may put Z from a whole number, as a fraction of
#: Z (WP-2033, ruled by the maintainer on PR #1140).  The density is the
#: error of a **measurement**, not the 8 % scatter of a volume estimated from
#: atom counts, the 8 % the withdrawn ``INDEX_Z_NOT_INTEGER`` allowed (WP-2030).  The
#: figure is the one *International Tables* Vol. C (2006), ch. 3.2, §3.2.1,
#: p. 156 gives for assigning Z: measured and calculated density "should agree
#: within at least 1.5%" (Richards & Lindley, doi:10.1107/97809553602060000586).
#: Z ∝ ρ·V, so the fraction carries over, the cell's own volume being far
#: better known.  At Z ≳ 33 two whole numbers fit that window and the density
#: no longer names one, which :func:`declared_z` reports as ambiguity, never as
#: contradiction.
DENSITY_Z_TOLERANCE = 0.015

#: Crystal systems that share one *lattice*, keyed by the candidate's system.
#: The powder determines a lattice, not a crystal system: a hexagonal metric
#: carries both the trigonal-P and the hexagonal groups, and the trigonal ones
#: own absence classes (``P 3 c 1``, ``P 31 c``) that the hexagonal ones do not.
#: Excluding them would silently remove real hypotheses.  Every other row is
#: itself — a monoclinic *group* in an orthorhombic cell is pseudosymmetry, which
#: is the Bravais screen's question and not this one's.
_LATTICE_SYSTEMS: dict[str, tuple[str, ...]] = {
    "triclinic": ("triclinic",),
    "monoclinic": ("monoclinic",),
    "orthorhombic": ("orthorhombic",),
    "tetragonal": ("tetragonal",),
    "trigonal": ("trigonal", "hexagonal"),
    "hexagonal": ("hexagonal", "trigonal"),
    "cubic": ("cubic",),
}

_GLIDES = frozenset("abcnde")
_SCREW = re.compile(r"^[2346][1-5]$")
_ROTATION = re.compile(r"^-?[12346]$")


def _is_axis(token: str) -> bool:
    return bool(_ROTATION.match(token) or _SCREW.match(token))


def _is_plane(token: str) -> bool:
    return token == "m" or token in _GLIDES


def _is_position(token: str) -> bool:
    """Is this a readable H-M position — an axis, a plane, or ``axis/plane``?"""
    parts = token.split("/")
    if len(parts) == 2:
        return _is_axis(parts[0]) and _is_plane(parts[1])
    return _is_axis(token) or _is_plane(token)


# ----------------------------------------------------------------------
# enumerating the compatible groups
# ----------------------------------------------------------------------
def _well_formed(sg: gemmi.SpaceGroup) -> bool:
    """Is this a standard H-M setting whose positions can be read?

    gemmi's table carries a handful of CCP4 origin-shifted entries whose symbols
    are not H-M at all — ``P 21212(a)``, ``C 2 2 21a)``, ``I 2 3a``.  They are
    dropped, and dropping them loses nothing: each has the same absence set as
    its standard counterpart (measured over gemmi 0.7.5's whole table), so it
    joins the same class and would only add an unreadable string to
    ``space_groups`` and defeat the symbol derivation, which reads positions.
    """
    tokens = sg.xhm().split(":")[0].split()[1:]
    return bool(tokens) and all(_is_position(t) for t in tokens)


def _unique_axis(cell: tuple[float, ...]) -> str:
    """The monoclinic unique axis, read off the cell rather than assumed.

    The package's conventional monoclinic setting is b-unique (see
    ``fom.lattice_group``), but the setting is a property of the *cell* that
    reaches this function, and enumerating the wrong unique axis would compare a
    ``P 1 21/c 1`` hypothesis against axes it does not refer to.
    """
    devs = [abs(cell[3] - 90.0), abs(cell[4] - 90.0), abs(cell[5] - 90.0)]
    return "abc"[int(np.argmax(devs))] if max(devs) > 1e-6 else "b"


def compatible_groups(system: str, centring: str,
                      cell: tuple[float, ...]) -> list[gemmi.SpaceGroup]:
    """Every gemmi setting whose lattice is this candidate's.

    Filtered by crystal system (through :data:`_LATTICE_SYSTEMS`), by centring,
    and — for monoclinic — by the unique axis the cell itself declares.  The
    rhombohedral-axes settings (``R 3:R``) are excluded because an R lattice
    reaches this package in hexagonal axes; applying one to a hexagonal cell
    describes a different lattice, which is the same class of error as handing a
    Niggli-reduced cell's input centring to a symmetry finder (WP-1024).
    """
    systems = _LATTICE_SYSTEMS.get(system)
    if systems is None:
        raise ValueError(f"unknown crystal system {system!r}")
    axis = _unique_axis(cell)
    out = []
    for sg in gemmi.spacegroup_table():
        if sg.crystal_system_str() not in systems or sg.ext == "R":
            continue
        if sg.centring_type() != (centring or "P"):
            continue
        if sg.crystal_system_str() == "monoclinic" and \
                sg.monoclinic_unique_axis() != axis:
            continue
        if not _well_formed(sg):
            continue
        out.append(sg)
    return out


def _laue_order(sg: gemmi.SpaceGroup) -> int:
    """Order of the Laue group — the point group with inversion added.

    It is what decides how finely reflections split into orbits, so the class
    representative is chosen to maximise it: the reflection list then differs
    from the absence-free lattice's *only* by the absences, which is what makes
    the comparison nested.
    """
    rots = {tuple(map(tuple, op.rot)) for op in sg.operations()}
    return len(rots | {tuple(tuple(-v for v in row) for row in r) for r in rots})


def _order(sg: gemmi.SpaceGroup) -> int:
    """Order of the space group's point group, inversion included.

    gemmi keeps the inversion out of ``sym_ops`` and in ``is_centrosymmetric``,
    so multiplying it back in is what keeps ``P m -3 m`` (48) above ``P 4 3 2``
    (24) — without it the absence-free class's representative comes out as a
    lower-symmetry member, and the reference model would stop being the lattice
    group every other part of the indexer compares against.
    """
    ops = sg.operations()
    return len(ops.sym_ops) * (2 if ops.is_centrosymmetric() else 1)


# ----------------------------------------------------------------------
# what a declared fact admits, and the Laue partition of a class
# ----------------------------------------------------------------------
def is_polar(sg: gemmi.SpaceGroup) -> bool:
    """Does the point group leave a direction fixed?

    A group is polar exactly when its rotations share an invariant vector, which
    is the axis its origin floats along: :func:`~rietx.crystallography.wyckoff.
    floating_origin_basis` is non-empty (the ten classes 1, 2, m, mm2, 4, 4mm,
    3, 3m, 6, 6mm; Nye 1957, *Physical Properties of Crystals*, ch. 10).  That
    is the one derivation, in integers, shared with the floating-origin hold
    (WP-1912).  Inversion is a rotation part here, so a centrosymmetric group is
    never polar.
    """
    from ..crystallography.wyckoff import floating_origin_basis

    return len(floating_origin_basis(sg)) > 0


def admits(prior: ExtinctionPrior | None, sg: gemmi.SpaceGroup) -> bool:
    """Is this space group compatible with every fact the prior declares?

    Each fact is read off the group's own operators: Sohncke (proper motions
    only, the groups an enantiopure compound can occupy; Flack 2003, *Helv.
    Chim. Acta* **86**, 905) and centrosymmetric from gemmi, polar from
    :func:`is_polar`.  A declared Z needs the cell for a density, so the
    screen asks :func:`exclusion_reasons` with the Z it settled; this asks
    the three facts that need no cell.
    """
    return not exclusion_reasons(prior, sg)


def exclusion_reasons(prior: ExtinctionPrior | None, sg: gemmi.SpaceGroup,
                      z: int | None = None,
                      counts: dict[str, float] | None = None) -> list[str]:
    """The declared facts this space group fails, each named; empty admits it.

    The three facts that need no cell come first.  A declared model
    (``prior.ordered``) adds the content test, with ``z`` the formula units
    per cell the screen settled (:func:`declared_z`) and ``counts`` the
    declared formula's element counts (:func:`content_exclusion`); it runs
    only on a group the cheap facts left, since it derives the group's orbits.
    Without ``ordered`` a group that fails the count is kept and the screen
    says so (``ExtinctionCandidate.count_notes``).
    """
    if prior is None:
        return []
    out = []
    if prior.sohncke is not None and sg.is_sohncke() != prior.sohncke:
        out.append(f"sohncke={prior.sohncke}")
    if (prior.centrosymmetric is not None
            and sg.is_centrosymmetric() != prior.centrosymmetric):
        out.append(f"centrosymmetric={prior.centrosymmetric}")
    if prior.polar is not None and is_polar(sg) != prior.polar:
        out.append(f"polar={prior.polar}")
    if not out and prior.ordered and z is not None and counts:
        why = content_exclusion(sg, z, counts, ordered=True)
        if why is not None:
            out.append(f"z={z}, ordered: {why}")
    return out


def content_exclusion(sg: gemmi.SpaceGroup, z: int,
                      counts: dict[str, float], *,
                      ordered: bool = False) -> str | None:
    """Why ``z`` formula units of ``counts`` cannot occupy this group, or None.

    Each element's atoms per cell, Z times its count in the formula, must sit
    on whole orbits of the group: a sum of Wyckoff multiplicities in which a
    position with no free parameter counts at most once, since it is one
    orbit, and one with free parameters any number of times
    (:func:`~rietx.crystallography.site_classes.holds`).  The orbits are
    derived from the group's operators
    (:func:`~rietx.crystallography.site_classes.site_classes`, *International
    Tables for Crystallography*, Vol. A, 5th ed., ed. Hahn, 2002, sect.
    8.3.2), never read from a table.

    That is exact for an **ordered** model, where every site is one element
    at full occupancy, and it is the only reading this makes.  A disordered
    one (CuAu, Cu₃Au written with whole counts) can place its atoms on a
    shared site this test cannot see, so it **removes** a group only when
    the caller declares the model ordered (``ExtinctionPrior.ordered``);
    otherwise the screen only states the failure.  A formula count that is
    not a whole number reads two ways, and ``ordered`` is what tells them
    apart.  Without it, the count declares a site the element shares
    (``Cu0.5Au0.5`` at Z = 4, two Cu on the four sites of 4a) and that element
    is not counted.  With it no site is shared, so the fraction belongs to the
    formula unit (a hemihydrate's ``·0.5H2O``) and the element is counted
    whenever its atoms per cell, count × Z, are a whole number.  Where they are
    not (``Fe0.95O`` at Z = 4, 3.8 Fe), no ordered model holds them and the
    element is still not counted: removing every group would be a judgement
    on the declaration, which this does not make.  The test is per element,
    so two elements competing for one fixed position are not caught: it never
    removes a group an ordered structure can occupy.
    """
    from ..crystallography.site_classes import holds, site_classes

    classes = site_classes(sg)
    for element, n in counts.items():
        per_cell = _atoms_per_cell(n, z)
        if n != int(n) and (not ordered or per_cell.denominator != 1):
            continue                     # a shared site, declared as such
        count = int(per_cell)
        if not holds(classes, count):
            sizes = ", ".join(str(m) for m in sorted({c.multiplicity
                                                      for c in classes}))
            return f"{element} {count} per cell is no sum of its orbits ({sizes})"
    return None


def _atoms_per_cell(n: float, z: int):
    """``n`` atoms per formula unit times ``z``, as an exact ``Fraction``: the
    decimal as written, so 0.7 × 10 is 7 and not 7.000000000000001.

    The screen passes the parser's exact count
    (:func:`~rietx.crystallography.atomic_volume._exact_formula_counts`), which
    is taken as it stands.  A float, from a caller's own ``counts``, is read
    as the decimal it prints, which is the decimal as written for a count
    typed as a literal and not for one that came out of float arithmetic:
    ``(Mg0.7Fe0.3)2SiO4``'s float Fe is 0.6000000000000001 (#1271's review).
    """
    from fractions import Fraction

    return (n if isinstance(n, Fraction) else Fraction(str(n))) * int(z)


def uncounted_elements(z: int, counts: dict[str, float]) -> dict[str, float]:
    """The elements an ``ordered`` count cannot test, with their atoms per cell.

    A fractional formula count whose atoms per cell, count × Z, are not whole
    (``Fe0.95O`` at Z = 4, 3.8 Fe) fits no ordered model, and
    :func:`content_exclusion` skips the element rather than remove every group,
    which would be a judgement on the declaration.  This names what it skipped,
    so a reader of ``EXTINCTION_PRIOR_APPLIED`` can see the count did not cover
    the whole formula.
    """
    return {el: float(per_cell) for el, n in counts.items()
            if n != int(n)
            and (per_cell := _atoms_per_cell(n, z)).denominator != 1}


#: The clause that marks a :func:`special_site_note` of the "no sum" kind: Z is
#: no sum of the group's orbit multiplicities, so no formula unit sits whole.
#: The other kind names the special positions; a reader telling the two apart
#: (``diagnostics._special_lines``) asks :func:`_places_no_whole_unit`.
_NO_WHOLE_PLACEMENT = "no placement of whole formula units exists"


def _places_no_whole_unit(note: str) -> bool:
    """Is this :func:`special_site_note` the "no sum" kind (no placement exists)?"""
    return _NO_WHOLE_PLACEMENT in note


def special_site_note(sg: gemmi.SpaceGroup, z: int) -> str | None:
    """What ``z`` formula units need in this group when Z′ is not whole, or None.

    Z′ = Z / (the general multiplicity).  Where it is not a whole number,
    some formula units sit on special positions, and a molecule sitting on one
    must itself carry that site's symmetry.  Whether the formula unit is one
    molecule is not declared, and the atom count of :func:`content_exclusion`
    cannot see a molecule's symmetry, so this is a statement and never an
    exclusion (#935: a P 2₁ salt at Z = 2 against P 2₁/m, Z′ = 1/2, which
    needs each cation on an inversion centre or a mirror).

    The remainder is what the general positions leave: the smallest
    ``Z − k·(general multiplicity)`` the special positions can make, so as many
    general orbits as fit
    (:func:`~rietx.crystallography.site_classes.holds`, a fixed position once,
    a free one any number of times).  When none can, no placement of whole
    formula units exists, and the note says so instead of listing positions
    that cannot add up to it (P 2₁/m at Z = 3: the remainder 3 is no sum of 2s).
    """
    from fractions import Fraction

    from ..crystallography.site_classes import holds, site_classes

    classes = site_classes(sg)
    general = max(c.multiplicity for c in classes)
    if int(z) % general == 0:
        return None
    head = f"{sg.xhm()} holds Z = {z} with Z′ = {Fraction(int(z), general)}"
    special = [c for c in classes if c.multiplicity < general]
    rest = next((int(z) - k * general
                 for k in range(int(z) // general, -1, -1)
                 if holds(special, int(z) - k * general)), None)
    if rest is None:
        sizes = ", ".join(str(m) for m in sorted({c.multiplicity for c in classes}))
        return (f"{head}, and Z = {z} is no sum of this group's orbit "
                f"multiplicities ({sizes}): {_NO_WHOLE_PLACEMENT}, so the "
                "formula unit is not one molecule")
    on = [c for c in special if c.multiplicity <= rest]
    by_symmetry: dict[str, list[str]] = {}
    for c in on:
        by_symmetry.setdefault(c.site_symmetry or "?", []).append(c.wyckoff)
    sites = " or ".join(f"{sym} ({', '.join(w)})" for sym, w in by_symmetry.items())
    return (f"{head}: {rest} formula unit(s) per cell sit on special positions, "
            f"of site symmetry {sites}; a molecule there must carry that "
            "symmetry itself")


def density_zs(z_rho: float) -> list[int]:
    """Every whole Z within :data:`DENSITY_Z_TOLERANCE` of the density's Z."""
    import math

    tol = DENSITY_Z_TOLERANCE
    return [k for k in range(max(1, math.floor(z_rho / (1.0 + tol))),
                             math.ceil(z_rho / (1.0 - tol)) + 1)
            if abs(z_rho / k - 1.0) <= tol]


def declared_z(prior: ExtinctionPrior | None,
               volume: float) -> tuple[int | None, float | None]:
    """The Z the member filter uses, and the Z a declared density implies.

    ``volume`` is the screen's cell, in Å³.  A declared density gives
    Z = ρ·V·N_A / M through the formula weight (gemmi's standard atomic
    weights).  The definition ρ = Z·M / (N_A·V), N_A exact in the SI
    (BIPM, *The International System of Units*, 9th ed., 2019), is the manual's
    Theory tab, "Volume from a formula".  It must sit within
    :data:`DENSITY_Z_TOLERANCE`, the error of a measured density, of the
    declared ``z``, or, with no ``z``, of exactly one whole number, which is
    then the Z.  Otherwise the first value is None and
    nothing is filtered by Z.  Which of two ways that happens is
    :func:`density_zs`: none within the window is a **contradiction**
    (:meth:`~rietx.schemas.indexing.ExtinctionScreen.density_contradicts_z`,
    and the screen abstains); several is an **ambiguity**, which a measured
    density meets above Z ≈ 33 and which is no statement about the cell.
    """
    if prior is None:
        return None, None
    if prior.density is None:
        return prior.z, None
    from ..crystallography.atomic_volume import formula_counts
    from ..optimize.qpa import atomic_weight

    weight = sum(n * atomic_weight(el)
                 for el, n in formula_counts(prior.formula).items())
    z_rho = float(prior.density) * float(volume) * N_A_CM3_PER_A3 / weight
    if prior.z is not None:
        return (prior.z if abs(z_rho / prior.z - 1.0) <= DENSITY_Z_TOLERANCE
                else None), z_rho
    near = density_zs(z_rho)
    return (near[0] if len(near) == 1 else None), z_rho


def laue_classes(space_groups: list[str]) -> dict[str, list[str]]:
    """The members grouped by Laue class, in the order they are listed.

    Members of one extinction class share every position and every absence;
    what a Laue class changes is which reflections are *equivalent*, so two
    Laue classes in one extinction class differ only in how intensity is
    partitioned inside an overlapped multiplet (P 6/m against P -3 1 m), which
    a powder pattern does not expose.
    """
    out: dict[str, list[str]] = {}
    for name in space_groups:
        out.setdefault(gemmi.find_spacegroup_by_name(name).laue_str(),
                       []).append(name)
    return out


# ----------------------------------------------------------------------
# the class label
# ----------------------------------------------------------------------
def _absence_token(token: str) -> str:
    """The absence-generating part of one H-M position, or ``"-"``.

    A screw axis and a glide plane extinguish; a rotation, a rotoinversion and a
    mirror do not.  ``63/m`` therefore reduces to ``63`` and ``21/c`` stays whole.
    """
    parts = token.split("/")
    axis = parts[0] if _SCREW.match(parts[0]) else ""
    plane = parts[1] if len(parts) > 1 and parts[1] in _GLIDES else ""
    if not plane and token in _GLIDES:
        plane = token
    if axis and plane:
        return f"{axis}/{plane}"
    return axis or plane or "-"


def extinction_symbol(groups: list[gemmi.SpaceGroup], system: str,
                      centring: str) -> str:
    """An IT-style extinction symbol for a class, **derived** from its members.

    Built from the member carrying the fewest absence-generating elements — the
    one whose symbol is already the extinction symbol, which is IT's own
    convention read backwards — with every non-extinguishing position replaced by
    ``-``.  ``{P 63, P 63/m, P 63 2 2}`` → ``P 63 - -``; ``{P m 21 b, P 2 m b,
    P m m b}`` → ``P - - b``, because the 2₁'s condition is subsumed by the b
    glide's and only the glide is an independent element.  Monoclinic keeps its
    ``1`` placeholders (``P 1 21/c 1``), as IT writes them.

    **A label, not a key.**  It is derived rather than transcribed, so for an
    enantiomorphic pair — ``{P 41 3 2, P 43 3 2}`` — the choice between the two
    screw letters is arbitrary and is made by sorting the derived string;
    ``space_groups`` is the answer, and ``representative`` identifies the class.
    """
    def key(sg: gemmi.SpaceGroup):
        toks = [_absence_token(t) for t in sg.xhm().split(":")[0].split()[1:]]
        return (sum(t != "-" for t in toks), _order(sg), " ".join(toks), sg.number)

    src = min(groups, key=key)
    raw = src.xhm().split(":")[0].split()[1:]
    toks = [t if (system == "monoclinic" and t == "1") else _absence_token(t)
            for t in raw]
    n = 1 if system == "triclinic" else 3
    toks = (toks + ["-"] * n)[:n]
    return " ".join([centring or "P", *toks])


# ----------------------------------------------------------------------
# the reflection conditions
# ----------------------------------------------------------------------
#: Zones (planes through the origin) and axes the conditions are stated on, with
#: the two free indices each is parameterised by.  The list is the *derivation's*
#: vocabulary, not a table of answers: every condition is fitted to the absence
#: set and kept only if it reproduces it exactly.  The unusual-looking entries
#: are the symmetry images a fixed-axis cell makes distinct — ``h-2hl`` is the
#: hexagonal image of ``hhl`` under the threefold, ``hk-k`` a cubic image — and
#: without them a c-glide in ``P 63/m m c`` or an n-glide in ``P m -3 n`` is
#: reported half-explained.
_ZONES = (
    ("0kl", 0, ("k", "l"), (1, 2)),
    ("h0l", 1, ("h", "l"), (0, 2)),
    ("hk0", 2, ("h", "k"), (0, 1)),
    ("hhl", -1, ("h", "l"), (0, 2)),
    ("h-hl", -2, ("h", "l"), (0, 2)),
    ("hkk", -3, ("h", "k"), (0, 1)),
    ("hkh", -4, ("h", "k"), (0, 1)),
    ("hk-k", -5, ("h", "k"), (0, 1)),
    ("hk-h", -6, ("h", "k"), (0, 1)),
    ("h-2hl", -7, ("h", "l"), (0, 2)),
    ("-2hhl", -8, ("k", "l"), (1, 2)),
)
_AXES = (
    ("h00", 3, ("h",), (0,)),
    ("0k0", 4, ("k",), (1,)),
    ("00l", 5, ("l",), (2,)),
    ("hh0", 6, ("h",), (0,)),
    ("hhh", 7, ("h",), (0,)),
)
#: Linear forms tried, simplest first, against moduli 2, 3, 4 and 6.
_FORMS2 = (((1, 0), "{0}"), ((0, 1), "{1}"), ((1, 1), "{0}+{1}"),
           ((1, -1), "{0}-{1}"), ((2, 1), "2{0}+{1}"), ((1, 2), "{0}+2{1}"),
           ((2, -1), "2{0}-{1}"), ((3, 1), "3{0}+{1}"))
_FORMS1 = (((1,), "{0}"),)
_MODULI = (2, 3, 4, 6)


def _zone_mask(hkl: np.ndarray, code: int) -> np.ndarray:
    """Membership of one zone or axis, by the code in :data:`_ZONES`/:data:`_AXES`."""
    h, k, ell = hkl[:, 0], hkl[:, 1], hkl[:, 2]
    return {
        0: h == 0, 1: k == 0, 2: ell == 0,
        -1: h == k, -2: k == -h, -3: k == ell, -4: h == ell,
        -5: k == -ell, -6: h == -ell, -7: k == -2 * h, -8: h == -2 * k,
        3: (k == 0) & (ell == 0), 4: (h == 0) & (ell == 0),
        5: (h == 0) & (k == 0), 6: (h == k) & (ell == 0),
        7: (h == k) & (k == ell),
    }[code]


def _fit_condition(hkl, absent, labels, cols, forms) -> str | None:
    values = [hkl[:, c] for c in cols]
    for coefs, template in forms:
        combo = sum(c * v for c, v in zip(coefs, values))
        for m in _MODULI:
            if np.array_equal(absent, (combo % m) != 0):
                return f"{template.format(*labels)} = {m}n"
    return None


def reflection_conditions(hkl: np.ndarray, absent: np.ndarray
                          ) -> tuple[list[str], bool]:
    """Human-readable conditions for an absence set, and whether they cover it.

    Returns ``(["0kl: k = 2n", …], complete)``.  Every string is *fitted*: the
    modulus rule must reproduce the absences on its zone exactly, or it is not
    reported.  Zones are fitted off-axis (an axis inside a zone carries its own,
    stronger condition — Pbca's ``00l: l = 2n`` is not implied by ``0kl: k = 2n``)
    and a zone equivalent to one already reported is skipped, so the list reads
    like IT's rather than repeating each cubic permutation.

    ``complete`` is False when some absence no fitted rule explains remains.
    Measured over gemmi 0.7.5's whole table, that happens for **1 of 550**
    settings (``C 4 2 21``, a non-standard tetragonal C setting) — but the flag
    travels rather than being assumed away, because the absence set, not this
    prose, is what the screen actually uses.
    """
    absent = np.asarray(absent, dtype=bool)
    on_axis = np.count_nonzero(hkl == 0, axis=1) >= 2
    out: list[str] = []
    explained = np.zeros(len(hkl), dtype=bool)
    for group, forms, is_zone in ((_ZONES, _FORMS2, True),
                                  (_AXES, _FORMS1, False)):
        for name, code, labels, cols in group:
            in_zone = _zone_mask(hkl, code)
            mask = in_zone & ~on_axis if is_zone else in_zone
            if not mask.any() or not absent[mask].any():
                continue
            if not (absent[mask] & ~explained[mask]).any():
                continue                      # a symmetry image of a stated zone
            cond = _fit_condition(hkl[mask], absent[mask], labels, cols, forms)
            if cond is None:
                continue
            out.append(f"{name}: {cond}")
            explained |= mask & absent
            # the rule holds on the zone's own axes too whenever it predicts them
            # correctly — that is what makes an axial condition *implied* rather
            # than independent, and keeps ``P 1 21/c 1`` from reporting
            # ``00l: l = 2n`` beside ``h0l: l = 2n``
            axial = in_zone & on_axis
            if is_zone and axial.any() and _fit_condition(
                    hkl[axial], absent[axial], labels, cols, forms) is not None:
                explained |= axial & absent
    return out, not bool((absent & ~explained).any())


# ----------------------------------------------------------------------
# classes
# ----------------------------------------------------------------------
@dataclass
class AbsenceClass:
    """One extinction class before any fit: its groups, symbol and conditions."""

    symbol: str
    representative: str
    space_groups: list[str]
    conditions: list[str] = field(default_factory=list)
    conditions_complete: bool = True


def absence_classes(candidate: CellCandidate, wavelength: float,
                    two_theta_max: float, two_theta_min: float = 0.0,
                    ) -> list[AbsenceClass]:
    """Group every compatible space group by its absence set over the hkl in range.

    Two classes that differ only outside the measured range are **one class**
    here, and that is the honest statement: the data cannot separate them.  It is
    also why :attr:`ExtinctionScreen.two_theta_range` is part of the answer.

    The representative is the member with the largest Laue group (see
    :func:`_laue_order`); the absence-free class's representative is therefore the
    lattice group itself, which is what makes it the reference model.
    """
    groups = compatible_groups(candidate.system, candidate.centring,
                               candidate.cell)
    if not groups:
        return []
    hkl = _hkl_in_range(candidate.cell, wavelength, two_theta_max, two_theta_min)
    lattice = gemmi.find_spacegroup_by_name(
        candidate.lattice_group or lattice_group(candidate.system,
                                                 candidate.centring))
    allowed = ~np.asarray(lattice.operations().systematic_absences(hkl), dtype=bool)
    hkl_lattice = hkl[allowed]

    buckets: dict[bytes, list[gemmi.SpaceGroup]] = {}
    for sg in groups:
        key = np.asarray(sg.operations().systematic_absences(hkl_lattice),
                         dtype=bool).tobytes()
        buckets.setdefault(key, []).append(sg)

    out = []
    for key, members in buckets.items():
        rep = max(members, key=lambda s: (_laue_order(s), _order(s),
                                          s.is_reference_setting(), -s.number))
        conds, complete = reflection_conditions(
            hkl_lattice, np.frombuffer(key, dtype=bool))
        out.append(AbsenceClass(
            symbol=extinction_symbol(members, candidate.system,
                                     candidate.centring),
            representative=rep.xhm(),
            space_groups=[s.xhm() for s in sorted(members,
                                                  key=lambda s: (s.number,
                                                                 s.xhm()))],
            conditions=conds, conditions_complete=complete))
    return out


def _hkl_in_range(cell, wavelength: float, two_theta_max: float,
                  two_theta_min: float = 0.0) -> np.ndarray:
    """Every integer hkl whose d falls in range — the same box and the same 0.1 %
    boundary slack ``generate_reflections`` uses, so the two enumerations agree."""
    from ..crystallography.lattice import d_spacings

    d_min = wavelength / (2.0 * np.sin(np.radians(max(two_theta_max, 1e-6) / 2.0)))
    ranges = [np.arange(-int(np.floor(x / d_min)) - 1,
                        int(np.floor(x / d_min)) + 2) for x in cell[:3]]
    grid = np.meshgrid(*ranges, indexing="ij")
    hkl = np.column_stack([g.ravel() for g in grid]).astype(np.int64)
    hkl = hkl[~np.all(hkl == 0, axis=1)]
    d = d_spacings(hkl, *cell)
    keep = d >= d_min * 0.999
    if two_theta_min > 0.0:
        d_max = wavelength / (2.0 * np.sin(np.radians(max(two_theta_min, 1e-3)
                                                      / 2.0)))
        keep &= d <= d_max * 1.001
    return hkl[keep]


# ----------------------------------------------------------------------
# lines, and which of them a class forbids
# ----------------------------------------------------------------------
def line_index(two_theta: np.ndarray) -> tuple[np.ndarray, int]:
    """Label each reflection with the **line** it belongs to, coincidences merged.

    Two orbits at one 2θ are one line: one observation, one Le Bail intensity, one
    thing a figure of merit may count (WP-1020's ``predicted_lines``).  The
    tolerance is :data:`~rietx.indexing.fom.LINE_COINCIDENCE_RTOL`, nine orders
    below any measurement precision, so it merges exact coincidences and nothing
    else — reflections that merely *overlap* are a different question, answered by
    :func:`testable_mask`.
    """
    tt = np.asarray(two_theta, dtype=np.float64)
    order = np.argsort(tt, kind="stable")
    labels = np.empty(len(tt), dtype=np.int64)
    n, anchor = -1, None
    for i in order:
        if anchor is None or tt[i] - anchor > LINE_COINCIDENCE_RTOL * max(
                abs(tt[i]), 1e-12):
            n += 1
            anchor = tt[i]
        labels[i] = n
    return labels, n + 1


def _orbit_absences(sg: gemmi.SpaceGroup, orbits: list[np.ndarray]) -> np.ndarray:
    """Is *every* member of each orbit systematically absent under ``sg``?

    Asking the orbit rather than its representative is not pedantry.  The orbits
    come from the **holohedry**, and a class need not have holohedral symmetry:
    under ``P a -3`` the reflections 012 and 021 sit in one m-3m orbit at one 2θ,
    and one of them is extinguished while the other is not.  The *line* is present.
    """
    flat = np.vstack(orbits)
    absent = np.asarray(sg.operations().systematic_absences(flat), dtype=bool)
    offsets = np.cumsum([0] + [len(o) for o in orbits[:-1]])
    return np.logical_and.reduceat(absent, offsets) if len(flat) else absent


def testable_mask(forbidden_tt: np.ndarray, allowed_tt: np.ndarray,
                  fwhm_forbidden: np.ndarray, fwhm_allowed: np.ndarray,
                  data_tt: np.ndarray) -> np.ndarray:
    """Which forbidden positions the data can actually check.

    A forbidden position is testable when it is **covered** — the fitted pattern
    has channels within ±½ FWHM of it, so an interior exclusion or the end of the
    scan does not read as an absence — and **separable**: it shares no
    ``model.forward._overlap_groups`` group with a line the class still allows.
    The overlap criterion is imported rather than restated so "overlapped" means
    one thing package-wide, and the allowed set includes **every emission line**,
    because a Kα2 image sitting on a forbidden Kα1 position would otherwise be
    read as intensity the class forbids.
    """
    from ..model.forward import _overlap_groups

    tt = np.concatenate([np.asarray(forbidden_tt, dtype=np.float64),
                         np.asarray(allowed_tt, dtype=np.float64)])
    width = np.concatenate([np.asarray(fwhm_forbidden, dtype=np.float64),
                            np.asarray(fwhm_allowed, dtype=np.float64)])
    is_forbidden = np.zeros(len(tt), dtype=bool)
    is_forbidden[:len(forbidden_tt)] = True
    order = np.argsort(tt, kind="stable")
    blocked = np.zeros(len(tt), dtype=bool)
    for group in _overlap_groups(tt[order], width[order]):
        idx = order[group]
        if not is_forbidden[idx].all():
            blocked[idx] = True

    data = np.asarray(data_tt, dtype=np.float64)
    covered = np.array([
        bool(np.any(np.abs(data - p) <= 0.5 * max(float(w), 1e-6)))
        for p, w in zip(forbidden_tt, fwhm_forbidden)], dtype=bool)
    return covered & ~blocked[:len(forbidden_tt)]


def _model_is_quiet(two_theta: np.ndarray, y_calc: np.ndarray,
                    y_background: np.ndarray, sigma: np.ndarray,
                    positions: np.ndarray, fwhm: np.ndarray, *,
                    k_sigma: float) -> np.ndarray:
    """Which forbidden windows the class's **own model** leaves below threshold.

    The other half of testability, and the half :func:`testable_mask` cannot
    see (WP-1077; the measurement is in the module docstring, point 3).
    ``testable_mask`` asks a question about *positions* — is this one covered,
    and is it separable from its neighbours — and a position can pass both while
    the window it opens is filled by a neighbour's **tail**.  What the absence
    test then reads there is how well the profile model describes that tail, and
    it describes it badly: on real laboratory data the residual on a strong
    line's low-angle flank reaches 25 σ of counting noise at positions where no
    reflection at all is predicted.

    So the window must be quiet in the *model* at the same significance the
    observation is required to be quiet at — same ±:data:`ABSENT_WINDOW_FWHM`
    window, same propagated σ, same ``k_sigma`` as
    :func:`~rietx.indexing.workflow.absent_reflections`, which is what makes the
    pair one test rather than two thresholds.  Read the criterion as its
    consequence: a position survives only when a **total** failure of the
    neighbour's tail could not by itself clear the detection threshold, so no
    refutation this screen reports can be manufactured by the profile.

    The scaling is right rather than convenient.  The model's error in a tail is
    a fraction of that tail's intensity while the noise it is measured against
    goes as its square root, so the same fractional error is *more* significant
    on a pattern with more counts — and this gate tightens with counting time in
    exactly that way, which a fixed intensity ratio would not.
    """
    tt = np.asarray(two_theta, dtype=np.float64)
    model = (np.asarray(y_calc, dtype=np.float64)
             - np.asarray(y_background, dtype=np.float64))
    sig = np.asarray(sigma, dtype=np.float64)
    out = np.zeros(len(np.asarray(positions)), dtype=bool)
    for i, (pos, width) in enumerate(zip(np.asarray(positions, dtype=np.float64),
                                         np.asarray(fwhm, dtype=np.float64))):
        inside = np.abs(tt - pos) <= ABSENT_WINDOW_FWHM * max(float(width), 1e-6)
        if not np.any(inside):
            continue                     # outside the fitted range: not evidence
        noise = float(np.sqrt((sig[inside] ** 2).sum()))
        out[i] = float(model[inside].sum()) < k_sigma * noise
    return out


# ----------------------------------------------------------------------
# the screen
# ----------------------------------------------------------------------
#: The decomposition of every fit the screen **compares**: the shared profile
#: fit, the reference and each class (WP-2076).  A Pawley fit minimises χ² over
#: the intensities, so a class whose reflections are a subset of the reference's
#: can never fit better than it, and ΔBIC reads the absences.  A Le Bail
#: partition does not minimise χ²: a weak or forbidden line in a gap takes the
#: rectified noise of its whole window, so on the sweep behind WP-2076 the class
#: fitted below the reference on 2410 of 14 788 class fits and named a class
#: excluding the true group on 318 of 1082 rows at a correct cell.
SCREEN_MODE = "pawley"


def _screen_plan(instrument: Instrument | None = None):
    """The one stage every class is fitted with: the background, and nothing else.

    The profile is **frozen** at the shared pre-fit's values, and that is what
    makes the comparison nested: two classes then differ only in their reflection
    set, where refitting the widths per class would let a restricted class buy
    back a missing reflection by broadening its neighbour.  The background stays
    free because removing reflections genuinely changes what the background must
    carry, and holding it would charge that difference to the class.

    **"The background" includes every declared hump** (#931).  A
    :class:`~rietx.schemas.instrument.HumpComponent` joins the reported
    background, but ``instrument.background.*`` does not reach it, so it used to
    be held at whatever the caller's pre-fit left it at.  That pre-fit runs in
    the absence-free lattice group, where every forbidden position *is* a
    reflection, and a Le Bail reflection at a forbidden position under a
    container halo takes the halo's centre: the hump comes back too low and too
    wide, and the class that forbids the line is then refuted by the halo it
    was handed.  Measured on a synthetic pyrochlore with a 1°-wide halo on (200)
    at 0.1 % of the strongest line: the declared hump refined to 52 counts and
    1.32° against a true 90 and 1.0°, and ``F d - -`` was refuted on 3 of 3
    noise seeds; freed here, it is returned on 3 of 3, while an
    instrument-width line at the same position still refutes it.  A declared
    *peak* (``"ticks"``) is not background and stays held.

    **It ends in a closing stage, because the absence test reads tails**
    (WP-1910).  A declared stage cuts every peak where 2 % of its area is left
    (``forward.WINDOW_AREA_TOL``), so past the cut the class's model is the
    background alone, and :func:`_model_is_quiet` calls a window quiet that a
    neighbour's tail fills in the data.  That residue refuted the *true* class:
    on synthetic PbSO₄ (P n m a, 0.7 Å) at 10⁵ counts the forbidden (1 1 0)
    read 3.6-4.6 σ over a model of 0.0, in a fit whose GoF was 1.07.  At the
    closing windows (:data:`~rietx.schemas.plan.CLOSING_WINDOW_TOL`, within
    0.1 σ of the uncut peak at every point on four real patterns) the class is
    fitted at GoF 1.01 and stands.  WP-2002 left the stage out because a screen
    returns a ranking and no refined value; the ranking reads the cut.

    **A window the tail fills stays unread, even at 598 σ** (WP-1910).
    Reading it against twice the calculated tail was built and taken out: with
    the cell held 4·10⁻⁴ to 5·10⁻³ off, a neighbour stands beside its
    calculated place, and the rule refuted the true class of corundum and of
    the synthetic P 2₁/c where the screen had named it.
    """
    from ..model.components import COMPONENT_AGGREGATE
    from ..strategy.staged import RefinementPlan, Stage

    paths = ["instrument.background.*"]
    if instrument is not None:
        paths += [f"instrument.extra_components.{i}.*"
                  for i, c in enumerate(instrument.extra_components or ())
                  if COMPONENT_AGGREGATE.get(c.kind) == "background"]
    return RefinementPlan(stages=[Stage("bkg", paths)],
                          closing_window_tol=CLOSING_WINDOW_TOL)


def _with_background_width_humps(instrument: Instrument) -> Instrument:
    """The instrument with every declared hump held to a *background* width.

    Freeing a hump per class (:func:`_screen_plan`) must not let it narrow onto
    a forbidden line and explain a real violation away.  So each hump's width is
    floored, for the screen only, at
    :data:`~rietx.strategy.staged.HUMP_MIN_WIDTH_MULT` times the instrument FWHM
    at its position, the narrowest width read as background.
    """
    from ..model.components import COMPONENT_AGGREGATE
    from ..strategy.staged import HUMP_MIN_WIDTH_MULT
    from .peaks import predicted_fwhm

    humps = [i for i, c in enumerate(instrument.extra_components or ())
             if COMPONENT_AGGREGATE.get(c.kind) == "background"]
    if not humps:
        return instrument
    out = instrument.model_copy(deep=True)
    for i in humps:
        hump = out.extra_components[i]
        floor = HUMP_MIN_WIDTH_MULT * float(predicted_fwhm(
            np.array([float(hump.position.value)]), out)[0])
        if hump.fwhm.value < floor:             # the value first: assignment
            hump.fwhm.value = floor             # is validated against the bound
        if hump.fwhm.min is None or hump.fwhm.min < floor:
            hump.fwhm.min = floor
    return out


def _fit_class(candidate: CellCandidate, data: PatternData, instrument: Instrument,
               symbol: str, two_theta_limits, omit=None):
    """One class's screen fit: ``symbol``'s reflections, less any ``omit`` hkl."""
    from ..model.forward import _omitting_reflections
    from ..refine import Refinement

    instrument = _with_background_width_humps(instrument)
    ref = Refinement(structure_from_candidate(candidate, space_group=symbol),
                     instrument, history=False)
    # ``telemetry=False``: the screen fits one model per candidate class, and
    # a recorder on each would write a dozen run directories for one screen
    # (WP-1403).  The job a reader wants listed is the indexing run.
    with _omitting_reflections(() if omit is None else omit):
        result = ref.fit(data, mode=SCREEN_MODE, plan=_screen_plan(instrument),
                         two_theta_limits=two_theta_limits, telemetry=False)
    return ref, result


def _background_unseeded(background) -> bool:
    """Is this the preset's all-zero start, which a Le Bail extraction hands to
    the reflections (``auto_background``'s ``seed`` docstring, WP-1542)?

    The seed was added for the Le Bail prefit and is carried over unchanged to
    the Pawley one (WP-2062), with no Pawley measurement that needs it: on
    PbSO₄ the two starts reach one cell and one ranking (:func:`_prefit`).

    Only the two coefficient-only kinds can be unseeded; a fixed or measured
    curve, and a manual background's placed points, are the caller's
    declaration and are never replaced.
    """
    if getattr(background, "kind", None) not in ("chebyshev", "pspline"):
        return False
    return all(float(c.value) == 0.0 for c in background.coefficients)


def _prefit(data: PatternData, candidate: CellCandidate, instrument: Instrument,
            symbol: str, two_theta_limits, cancel=None):
    """The screen's own cell-free Pawley fit of the lattice group (``refine_cell``).

    ``pawley_default`` — background, zero, **cell**, then the widths — from a
    seeded background when the caller's is the preset's all-zero start.  This is
    the route the extinction-screen harness measured on PbSO₄ (#726): the true
    ``P c - n`` at ΔBIC −560 where a cell stage inside the shared fit alone gave
    −296, and where that stage plus a seeded background gave a confident wrong
    ``P c - -``.  Returns the fitted instrument, the candidate at the refined
    cell, and the prefit's Rwp.

    The replacement is a seeded **P-spline whatever the kind it replaces**: the
    all-zero start is the preset's own Chebyshev, which a caller who declared one
    cannot be told from, and a seeded Chebyshev of the preset's order returned
    ``R - - -`` on the certified corundum cell and at every offset up to ×1.005
    where the seeded P-spline returns ``R - c -`` (WP-1910's fixture).  A
    Chebyshev with any non-zero coefficient is a declaration and is kept.
    Both measurements were made on the Le Bail prefit this replaced (WP-2062,
    2026-12-02).  On PbSO₄ the Pawley prefit from an unseeded background lands
    on the seeded cell to 3 parts in 10⁶ and ranks the same two classes first.
    ``cancel`` reaches the fit, which raises
    :class:`~rietx.optimize.cancel.RefinementCancelled` out of it.
    """
    from ..background.auto import auto_background
    from ..refine import Refinement
    from ..strategy.staged import resolve_plan

    ins = instrument
    if _background_unseeded(ins.background):
        ins = ins.model_copy(deep=True)
        ins.background = auto_background(data, two_theta_limits=two_theta_limits,
                                         seed=True).background
    ref = Refinement(structure_from_candidate(candidate, space_group=symbol),
                     ins, history=False)
    # the prefit's answer is the cell and widths every class is then compared
    # at, so it pays for no closing stage (WP-2002, the sixth round's Q1 and
    # Q2), unlike the class fits, whose tails the absence test reads.
    # Pawley, like the screen's own fits (WP-2062, ruled 2026-12-02).  On the
    # eleven screens WP-2076 settled the partition on, ten answered as under Le
    # Bail and the synthetic P 2₁/c started 0.5 % long abstains where Le Bail
    # named its class; the ruling accepted that loss
    plan = replace(resolve_plan("pawley_default", SCREEN_MODE), closing_window_tol=None)
    result = ref.fit(data, mode=SCREEN_MODE, plan=plan,
                     two_theta_limits=two_theta_limits, telemetry=False,
                     cancel=cancel if hasattr(cancel, "is_set") else None)
    cell = tuple(float(v) for v in
                 ref.fitted_structure.phases[0].cell.lengths_angles())
    return (ref.fitted_instrument, candidate.model_copy(update={"cell": cell}),
            float(result.statistics.rwp))


def _reference_net_rwp(result) -> tuple[float | None, float | None]:
    """The gate's quantity, and the value a perfect fit would give it.

    The first is the reference fit's weighted misfit over the net
    signal, the net taken against the **picker's** envelope rather than the
    fit's own background.

    Toby (2006)'s background-subtracted R_wp, with one change that is the whole
    point: the fit's background is a parameter of the very fit being judged,
    and a fit that has lost the peaks can buy a small ratio by moving it — sink
    the background and let the Le Bail intensities carry the pedestal, and the
    ratio divides by the pedestal (seen on a real synchrotron pattern whose
    prefit walked the cell out of its basin; ``tests/test_extinction_gate.py``
    builds the mechanism).
    ``peaks._debiased_envelope`` (a rolling low quantile, debiased) is fixed
    before any candidate exists, so no fit can move the denominator.

    The second is √(N/D), N the fitted channels and D that denominator.  A fit
    that leaves only the counting noise has Σw·(y_obs − y_calc)² ≈ N, and on a
    background channel the net is that noise too, so D ≈ N + S with S the
    weighted net Bragg power: a perfect fit reads √(N/(N + S)), which is above
    :data:`REFERENCE_NET_RWP_MAX` exactly when S < N·(1/bound² − 1), 2.3 N.  The pair separates
    misfit from the rest: below the bound the reference misfits (the ratio of
    the two is √(χ²/N)); past it too, no model could pass, because the data
    are weak or the envelope sits inside the lines (see below), and the pair
    cannot tell which.  Both are
    ``None`` when the pattern carries no net signal at all.

    **The envelope's known weakness: a continuum of lines** (review of #939,
    round 1).  The envelope is a rolling low quantile, and where the lines run
    together (low symmetry, high angle) no window holds a background channel:
    the quantile lands in the tails, the debiasing median is pulled up with it,
    the net shrinks and the ratio of a good fit rises.  GSAS-II's own Rietveld
    fit of the PbSO₄ X-ray histogram (Hill 1992, ``tests/data/gsas2_pbso4.gpx``)
    reads 0.136 against the envelope and 0.128 against its fitted background over
    15-60°, but 0.436 and 0.245 over 110-160°
    (``test_the_envelope_rides_up_where_the_lines_form_a_continuum``).  Over a
    whole range the low-angle lines carry most of the weighted power, so the
    two PbSO₄ readings differ by 12 % (0.155 and 0.138, 15-160°): the bias
    matters when the fitted range is high angle or the lines are a continuum
    everywhere.  The perfect-fit value reads the same denominator and rises
    with it, so there a "weak data" reading may be the envelope's.  The
    envelope is not changed here.  When a good reference fit of a low-symmetry
    pattern reads above the bound, it is a cause to check beside those the
    diagnostic lists.
    """
    from .peaks import _debiased_envelope

    tt = require_two_theta_grid(result, "determine_extinction_symbol()")
    y_obs = np.asarray(result.y_obs, dtype=np.float64)
    w = 1.0 / np.asarray(result.sigma, dtype=np.float64) ** 2
    net = y_obs - _debiased_envelope(tt, y_obs)
    denom = float(w @ (net * net))
    if not denom > 0.0:
        return None, None
    diff = y_obs - np.asarray(result.y_calc, dtype=np.float64)
    return (float(np.sqrt(float(w @ (diff * diff)) / denom)),
            float(np.sqrt(len(y_obs) / denom)))


def _gate_passed(net: float | None) -> bool:
    """Is the reference fit good enough to read an absence against?"""
    return net is not None and net <= REFERENCE_NET_RWP_MAX


class _FitRaised(Exception):
    """A fit made before any class was asked raised; ``which`` names it."""

    def __init__(self, which: str, exc: Exception):
        self.which = which
        self.text = f"{type(exc).__name__}: {str(exc).rstrip('.')}"
        super().__init__(self.text)


def _shared_fits(data: PatternData, candidate: CellCandidate, ins: Instrument,
                 symbol: str, two_theta_limits):
    """The shared profile fit and the reference fit at one cell:
    ``(profile Rwp, reference fit, its result, frozen instrument, net Rwp,
    perfect-fit net Rwp)``."""
    from ..refine import Refinement
    from .workflow import validation_plan

    try:
        pre = Refinement(structure_from_candidate(candidate, space_group=symbol),
                         ins, history=False)
        tt_max = float(np.max(data.tt()))
        if two_theta_limits is not None:
            tt_max = min(tt_max, float(two_theta_limits[1]))
        plan = validation_plan(candidate, ins, two_theta_max=tt_max)
        profile = pre.fit(data, mode=SCREEN_MODE, plan=plan,
                          two_theta_limits=two_theta_limits,
                          telemetry=False)      # the screen's own, not a run
        frozen = pre.fitted_instrument
        ref_fit, ref_result = _fit_class(candidate, data, frozen, symbol,
                                         two_theta_limits)
        net, perfect = _reference_net_rwp(ref_result)
    except RefinementCancelled:
        raise
    except Exception as exc:                          # noqa: BLE001
        raise _FitRaised("reference", exc) from exc
    return float(profile.statistics.rwp), ref_fit, ref_result, frozen, net, perfect


def _settle_cell(screen: ExtinctionScreen, data: PatternData, given: CellCandidate,
                 ins: Instrument, symbol: str, two_theta_limits, refine_cell: bool,
                 cancel):
    """The cell every class is screened at, with its reference fit, on ``screen``.

    With ``refine_cell`` the cell-free fit runs from the given cell.  When the
    reference fit there is past :data:`REFERENCE_NET_RWP_MAX`, or a fit raised
    so that it cannot be read, the cell-free fit runs again from the given a, b
    and c times each of :data:`PREFIT_RESTART_SCALES`, and the start with the
    lowest ``prefit_rwp`` is kept (WP-1910; Mike's review on PR #2674).  A start
    whose later fits raise gives way to the next lowest.  Nothing else is
    compared: the bound is read again on the kept one by the caller.
    Returns ``(candidate, reference fit, its result, frozen instrument)``.
    """
    if not refine_cell:
        kept, fits = given, _shared_fits(data, given, ins, symbol, two_theta_limits)
    else:
        starts: list[tuple] = []            # (prefit Rwp, fitted instrument, candidate)
        fitted: dict[int, tuple | None] = {}  # start → its later fits, None if they raised
        failures: list[_FitRaised] = []

        def start(scale: float) -> None:
            cell = tuple(v * scale for v in given.cell[:3]) + tuple(given.cell[3:])
            try:
                fitted_ins, refined, rwp = _prefit(
                    data, given.model_copy(update={"cell": cell}), ins, symbol,
                    two_theta_limits, cancel)
            except RefinementCancelled:
                raise
            except Exception as exc:                  # noqa: BLE001
                failures.append(_FitRaised("cell-free prefit", exc))
            else:
                starts.append((rwp, fitted_ins, refined))

        def later_fits(at: int):
            if at not in fitted:
                try:
                    fitted[at] = _shared_fits(data, starts[at][2], starts[at][1],
                                              symbol, two_theta_limits)
                except _FitRaised as failure:
                    failures.append(failure)
                    fitted[at] = None
            return fitted[at]

        start(1.0)
        n_starts, at = 1, 0
        fits = later_fits(0) if starts else None
        if fits is None or not _gate_passed(fits[4]):
            for scale in PREFIT_RESTART_SCALES:
                if cancel is not None and bool(cancel):
                    raise RefinementCancelled()
                start(scale)
            n_starts += len(PREFIT_RESTART_SCALES)
            best_first = sorted(range(len(starts)),
                                key=lambda k: np.nan_to_num(starts[k][0], nan=np.inf))
            at = next((k for k in best_first if later_fits(k) is not None), None)
            if at is None:
                raise failures[0]
            fits = fitted[at]
        screen.prefit_rwp, _instrument, kept = starts[at]
        screen.n_prefit_starts = n_starts
        screen.cell = kept.cell
        screen.relative_cell_change = tuple(
            kept.cell[k] / given.cell[k] - 1.0 for k in range(3))
    (screen.profile_rwp, ref_fit, ref_result, frozen,
     screen.reference_rwp_net, screen.perfect_fit_rwp_net) = fits
    return kept, ref_fit, ref_result, frozen


def determine_extinction_symbol(data: PatternData, candidate: CellCandidate,
                                instrument: Instrument, *,
                                peaks: PeakList | None = None,
                                two_theta_limits: tuple[float, float] | None = None,
                                k_sigma: float = ABSENT_SIGMA,
                                max_classes: int | None = None,
                                refine_cell: bool = True,
                                restrict: ExtinctionPrior | dict | None = None,
                                cancel=None) -> ExtinctionScreen:
    """Rank the extinction classes of a lattice.

    Parameters
    ----------
    data
        The pattern, on a 2θ axis. A time-of-flight pattern is refused.
    candidate
        The cell to screen, such as an entry of ``IndexingResult.candidates``. Its
        crystal system and centring are taken as given.
    instrument
        The instrument the pattern was measured with. Its peak widths are refined once,
        then held while the classes are compared.
    peaks
        The peak list the cell was indexed from. The starting peak width is taken from
        it where the instrument's is far off. ``None`` starts from the instrument's.
    two_theta_limits
        The ``(low, high)`` range in degrees 2θ to fit. ``None`` is the whole pattern.
    k_sigma
        How much intensity rules a class out: the sum above the calculated pattern at a
        line the class forbids, in units of its esd.
    max_classes
        The most classes to fit, those that forbid the fewest lines first. The rest come
        back with ``screened=False``, and ``best_or_none`` then answers ``None``.
        ``None`` fits every class.
    refine_cell
        ``True`` refines the cell first and screens at the refined one. ``False`` holds
        the candidate's cell, and an error of a few parts in 10⁴ in it can then rule
        out the true class.
    restrict
        What you know of the specimen, as an ``ExtinctionPrior`` or its dict, such as
        ``{"centrosymmetric": False}``. It takes space groups off each class's list and
        does not change the ranking. ``None`` states nothing.
    cancel
        A ``CancelToken`` another thread can set. The screen stops and returns with
        ``status="cancelled"``, and the classes it did not reach have
        ``screened=False``. ``None``: no token.

    Notes
    -----
    2θ only: every step below is a whole-pattern fit, which is the forward
    model.  Every fit, the cell-free prefit included, is a Pawley
    (:data:`SCREEN_MODE`, WP-2076, WP-2062).

    The pipeline, and the reason for each step:

    1. **one shared profile fit** of the absence-free lattice group
       (``workflow.validation_plan``: background, one shift parameter, then the
       widths) — every class is then fitted with that instrument frozen, so no
       class can compensate a missing reflection with a wider peak;
    2. **the reference fit**: the absence-free class under the same one-stage
       protocol as every other class, which is what makes the χ² values
       comparable;
    3. **one Pawley fit per class**, weakest claim first, and its score: ΔBIC
       and Hamilton against the reference, read off a fit of the lattice less
       only the forbidden lines this class can be tested at (a second fit,
       when some of its forbidden lines are untestable).  Scoring the class's
       own fit charged it, or credited it, for lines its ``n_testable`` does
       not count: on round-robin corundum the reference's untestable lines soak
       up neighbouring tails, and Pawley alone then lost ``R - c -`` (WP-2076);
    4. **the absence test** at each class's own testable forbidden positions,
       read against **that class's own calculated pattern** — one position
       carrying intensity the class cannot account for refutes it, with the hkl
       named.

    ``candidate.system`` is taken as given, deliberately: when the Bravais screen
    reported ``INDEX_BRAVAIS_AMBIGUOUS`` its ``system`` is the *conservative*
    reading, and a screen run in the higher symmetry would enumerate classes the
    lattice may not have.

    ``refine_cell=True`` (default) runs a cell-free ``pawley_default`` Pawley fit of
    the lattice group first (:func:`_prefit`, from a seeded background when the
    caller's is the preset's all-zero start), and screens every class at its
    refined cell with its fitted instrument as the shared fit's start
    (``ExtinctionScreen.cell`` is that cell, ``prefit_rwp`` its Rwp); the
    classes still differ only in their reflection sets.  ``refine_cell=False``
    holds the cell at ``candidate.cell``.  A cell error then leaves a tan θ
    position error the shared fit's one shift cannot absorb, and the true class
    can be refuted at an absent-line position.

    **How wrong the cell may be depends on the pattern** (WP-1910, measured
    2026-12-28 on three, every axis scaled together).  The true class ranked
    first, unrefuted, over these errors in ppm, with the shift each edge gives a
    line at the top of the fitted range:

    - synthetic P 2₁/c, FWHM 0.065° at 70°: held −550 to +1700 (0.04° and
      0.14°), refined first −2800 to +2600;
    - GSAS-II fluorapatite, FWHM 0.11° at 90°: held −6250 to +3000 (0.72° and
      0.34°), refined first −5750 to +7000;
    - round-robin corundum, FWHM 0.22° at 90°: held −5100 to +8500 (0.59° and
      0.96°), refined first −5000 to +14250, counted from the SRM 676a
      certified cell, which this specimen is not.

    Past an edge the screen abstains or returns a wrong class: the synthetic
    held 600 ppm short returns ``P 1 21 1``.  The ranges are no guarantee for
    another pattern.  The refined ones are one fit's.  With the restart below,
    in steps of 0.25 % (2026-12-30), they are −1.25 to +1.25 %, −1.5 to +1.5 %
    and −1.5 to +2.25 %.

    **A poor cell-free fit starts again** (WP-1910, Mike's review on PR #2674).
    When the reference fit after it is past :data:`REFERENCE_NET_RWP_MAX`, or a
    fit raised so that there is none to read, the cell-free fit runs again from
    the given a, b and c times each of :data:`PREFIT_RESTART_SCALES`, and the
    start with the lowest Rwp is screened.
    ``ExtinctionScreen.n_prefit_starts`` counts the starts and
    ``relative_cell_change`` says how far the screened cell is from the given
    one.  A false minimum that fits well is never started again, and that
    distance is then the only sign of it.  With ``refine_cell=False`` the
    caller holds the cell and nothing starts again.

    **The reference fit is gated** (:data:`REFERENCE_NET_RWP_MAX`): when the
    absence-free class's own fit is past it at the cell kept, every absence
    test would read that misfit, so the screen still ranks the classes but
    sets ``status="unreliable"``, says
    ``EXTINCTION_SCREEN_UNRELIABLE`` and :meth:`ExtinctionScreen.best_or_none`
    abstains.  A cell no start could bring into its basin usually lands
    here rather than on a confident wrong class, but not always.
    ``perfect_fit_rwp_net`` beside it is what a fit leaving only the noise
    would read, and the diagnostic says from the pair whether the data are too
    weak for the bound or the reference misfits them.  The denominator is the
    picker's envelope, which rides up into the lines where they form a
    continuum (:func:`_reference_net_rwp`), so a good reference fit of a
    low-symmetry pattern over a high-angle range can read above the bound.

    ``restrict`` declares facts about the specimen — chirality (Sohncke),
    centrosymmetry, polarity, and the content per cell as a ``z`` or a
    ``density`` with its ``formula`` — as an :class:`ExtinctionPrior` (or its
    dict).  The content is settled on the screened cell (:func:`declared_z`)
    and tested by :func:`content_exclusion`, which removes a group only under
    ``ordered=True`` and otherwise states the failure
    (``ExtinctionCandidate.count_notes``); :func:`special_site_note` names
    what a kept member at a Z′ that is not whole needs.
    It filters each class's members (``space_groups`` keeps the admitted ones,
    ``excluded_groups`` the rest) and changes nothing else: every class is
    fitted and ranked on the data exactly as without it, and
    ``EXTINCTION_PRIOR_APPLIED`` names every group it removed.
    :meth:`ExtinctionScreen.best_or_none` then answers among the classes the
    declaration leaves a member in, and abstains when the data decisively prefer
    one it emptied.

    Cost is one or two refinements per surviving class (~0.1 s each on a
    3750-point pattern), after **two** profile fits: the cell-free Pawley
    prefit and the shared one, and four more prefits where the first is poor (a whole screen of the round-robin corundum over 3501 fitted
    points took 0.3 s, numpy, warm Apple-silicon Mac, 2026-12-02, as with the Le
    Bail prefit; ``refine_cell=False`` skips the first).  Those times precede
    the class fits' closing stage (WP-1910), which makes a screen 1.4 to 4
    times as long (119 s to 470 s on the lab PbSO₄ pattern's 130 fits).  ``max_classes`` caps it; the classes left
    unfitted are reported with ``screened=False`` and, because an unasked question
    must not read as a clean answer, :meth:`ExtinctionScreen.best_or_none` then
    abstains.
    """
    from ..crystallography.symmetry import reflection_orbits
    from ..report.layer2 import delta_bic, hamilton_justified
    from .diagnostics import extinction_class_diagnostics, extinction_diagnostics
    from .peaks import predicted_fwhm
    from .workflow import seed_widths

    # Before the try below, deliberately: that block turns a raise into an
    # EXTINCTION_SCREEN_FAILED diagnostic, which is right for a fit that would
    # not converge and wrong for a pattern this whole function cannot read.
    require_two_theta(data, "determine_extinction_symbol()",
                      instrument=instrument)

    symbol = candidate.lattice_group or lattice_group(candidate.system,
                                                      candidate.centring)
    wavelength = float(instrument.source.lines[0].wavelength.value)
    prior = (ExtinctionPrior.model_validate(restrict)
             if isinstance(restrict, dict) else restrict)
    if prior is not None and not prior.declared():
        prior = None                    # a prior declaring nothing is no prior
    screen = ExtinctionScreen(
        lattice_group=symbol, cell=candidate.cell, system=candidate.system,
        centring=candidate.centring, wavelength=wavelength, prior=prior)

    ins = instrument
    if peaks is not None:
        ins, _seeded = seed_widths(ins, peaks)

    # A failure *here* is about the cell, the instrument or the data — every
    # class would inherit it — so it comes back as a failed screen with a reason
    # rather than as a traceback, the same way ``validate_by_pawley`` reports a
    # candidate the physics refuses.
    given = candidate
    try:
        candidate, ref_fit, ref_result, frozen = _settle_cell(
            screen, data, given, ins, symbol, two_theta_limits, refine_cell, cancel)
    except RefinementCancelled:
        # a stop pressed during a cell-free fit: no class was asked, so the
        # screen is an unasked question rather than a failure with a reason
        screen.status = "cancelled"
        return screen
    except _FitRaised as failure:
        screen.status = "failed"
        screen.diagnostics = [Diagnostic(
            level="error", code="EXTINCTION_SCREEN_FAILED",
            message=(f"The {failure.which} fit of the lattice group {symbol} "
                     f"raised {failure.text}, so no class could be "
                     "screened against it."
                     + (f" The fits from the {len(PREFIT_RESTART_SCALES)} other "
                        "cells tried raised too." if refine_cell else "")),
            where=[f"{given.system} {given.centring}, cell "
                   f"{tuple(round(v, 4) for v in given.cell)}"],
            suggestion=("Validate the cell first with index_pattern's "
                        "validate_by_pawley, and check that the wavelength is "
                        "not on an absorption edge."))]
        return screen

    rows = ref_fit.reflection_table()
    primary = [r for r in rows if r.line == 0]
    if not primary:
        # Reached when the cell predicts nothing in the measured range.  It used
        # to be reached by accident instead: ``generate_reflections`` raised an
        # einsum shape error on the empty hkl set and the ``except`` above dressed
        # it up as the reason.  Now that an empty range is answered rather than
        # raised, this branch is the live one — and a "failed" status carrying no
        # diagnostic is a state with no writer for its reason, so it says why.
        #
        # The gate is read first.  A prefit outside its basin can blow the
        # widths up until no peak keeps its area in range (FAP at ×0.99: W at
        # its 32 400 deg² bound), and which reflections survive the window
        # filter then flips on rounding.  That is a reference that models
        # nothing, the gate's verdict, never "this cell predicts no lines"
        # (WP-2076; Linux CI and 6 of 12 nudged starts on macOS).  Only a
        # lattice that does predict lines in range reaches the gate here.
        from ..crystallography.symmetry import generate_reflections

        tt_data = require_two_theta_grid(ref_result,
                                         "determine_extinction_symbol()")
        screen.two_theta_range = (float(tt_data.min()), float(tt_data.max()))
        predicted = len(generate_reflections(
            symbol, tuple(candidate.cell), wavelength, screen.two_theta_range[1],
            screen.two_theta_range[0]).hkl)
        screen.reference_rwp = float(ref_result.statistics.rwp)
        if predicted and not _gate_passed(screen.reference_rwp_net):
            screen.status = "unreliable"
            screen.diagnostics = extinction_diagnostics(screen)
            return screen
        screen.status = "failed"
        screen.diagnostics = [Diagnostic(
            level="error", code="EXTINCTION_SCREEN_FAILED",
            message=(f"The lattice group {symbol} predicts no reflections in "
                     f"the measured 2θ range, so no absence class could be "
                     f"screened."),
            where=[f"{candidate.system} {candidate.centring}, cell "
                   f"{tuple(round(v, 4) for v in candidate.cell)}"],
            suggestion=("Check that the cell is not far too small for the "
                        "range measured, and that the wavelength is the one "
                        "the pattern was collected at."))]
        return screen
    tt_ref = np.array([r.two_theta for r in primary], dtype=np.float64)
    hkl_ref = np.array([(r.h, r.k, r.l) for r in primary], dtype=np.int64)
    labels, n_lines = line_index(tt_ref)
    orbits = reflection_orbits(symbol, hkl_ref)
    fwhm_ref = predicted_fwhm(tt_ref, frozen)
    tt_all = np.array([r.two_theta for r in rows], dtype=np.float64)
    line_of_row = _row_line_labels(rows, primary, labels)
    # one representative reflection per line, and the reduction offsets the
    # per-line "is every orbit here absent?" test uses
    by_line = np.argsort(labels, kind="stable")
    starts = np.flatnonzero(np.concatenate(
        [[True], np.diff(labels[by_line]) > 0]))
    first_row_of_line = by_line[starts]
    fwhm_all = predicted_fwhm(tt_all, frozen)
    tt_data = require_two_theta_grid(ref_result, "determine_extinction_symbol()")

    screen.two_theta_range = (float(tt_data.min()), float(tt_data.max()))
    screen.reference_rwp = float(ref_result.statistics.rwp)
    if not _gate_passed(screen.reference_rwp_net):
        # the classes are still ranked, so the reader sees what the screen
        # would have said; ``best_or_none`` reads the status and abstains
        screen.status = "unreliable"
    screen.reference_chi2 = _chi2_absolute(ref_result.statistics)
    screen.reference_lines = int(n_lines)
    screen.n_points = int(ref_result.statistics.n_points)

    classes = absence_classes(candidate, wavelength, screen.two_theta_range[1],
                              screen.two_theta_range[0])
    screen.n_classes = len(classes)

    # the declared Z, settled on the cell the classes are screened at
    from ..crystallography.atomic_volume import _exact_formula_counts
    from ..crystallography.lattice import cell_volume

    screen.z, screen.z_from_density = declared_z(
        prior, float(cell_volume(*candidate.cell)))
    if screen.z_from_density is not None and prior.z is None:
        screen.z_candidates = density_zs(screen.z_from_density)
    counts = (_exact_formula_counts(prior.formula)
              if prior is not None and prior.formula else None)

    # 3a — what each class forbids, and which of those the data can test.  No
    # fit yet: this is what orders the screen and what ``n_added`` counts.
    entries: list[ExtinctionCandidate] = []
    evidence: list[dict] = []
    for cls in classes:
        sg = gemmi.find_spacegroup_by_name(cls.representative)
        orbit_absent = _orbit_absences(sg, orbits)
        absent_line = np.logical_and.reduceat(orbit_absent[by_line], starts)
        forbidden = np.flatnonzero(absent_line)
        admitted, reasons = [], {}
        for g in cls.space_groups:
            why = exclusion_reasons(prior, gemmi.find_spacegroup_by_name(g),
                                    screen.z, counts)
            if why:
                reasons[g] = "; ".join(why)
            else:
                admitted.append(g)
        entry = ExtinctionCandidate(
            symbol=cls.symbol, representative=cls.representative,
            space_groups=admitted,
            excluded_groups=[g for g in cls.space_groups if g not in admitted],
            exclusion_reasons=reasons,
            laue_classes=laue_classes(admitted), conditions=list(cls.conditions),
            conditions_complete=cls.conditions_complete,
            n_lines=int(n_lines - len(forbidden)), n_absent=int(len(forbidden)))
        first_of_line = first_row_of_line[forbidden]
        tt_forbidden = tt_ref[first_of_line]
        fwhm_forbidden = fwhm_ref[first_of_line]
        keep = np.zeros(len(forbidden), dtype=bool)
        if len(forbidden):
            is_forbidden_row = np.isin(line_of_row, forbidden)
            keep = testable_mask(tt_forbidden, tt_all[~is_forbidden_row],
                                 fwhm_forbidden, fwhm_all[~is_forbidden_row],
                                 tt_data)
        # ``n_testable`` is deliberately NOT set here.  Its other half asks
        # whether this class's own fitted pattern leaves the window quiet, so it
        # is not knowable until the class is fitted — and a geometric count
        # published in the meantime would be an over-estimate reading as a
        # measurement.  It stays None until 3b, which is what ``screened``
        # already says about every other number on the row.
        entries.append(entry)
        evidence.append({"keep": keep, "tt": tt_forbidden, "fwhm": fwhm_forbidden,
                         "first": first_of_line, "lines": forbidden})

    # 3b — one Pawley fit per class, weakest claim first, and the absence test
    # read against **that class's own** calculated pattern
    budget = len(entries) if max_classes is None else max(int(max_classes), 1)
    order = sorted(range(len(entries)),
                   key=lambda i: (entries[i].n_absent, entries[i].symbol))
    scoring_fits: dict[frozenset, object] = {}      # charged lines → its fit
    # a fit that raised says nothing about the absences, so its class stays
    # unrefuted and unscored and the screen abstains naming the error, as it
    # does on a class a cap or a stop left unasked
    fit_errors: dict[str, str] = {}
    for rank, i in enumerate(order):
        entry, ev = entries[i], evidence[i]
        if rank >= budget or (cancel is not None and bool(cancel)):
            continue                       # left unscreened, and it says so
        if entry.n_absent == 0:                       # the reference itself
            result = ref_result
        else:
            try:
                _fit, result = _fit_class(candidate, data, frozen,
                                          entry.representative,
                                          two_theta_limits)
            except Exception as exc:                  # noqa: BLE001
                fit_errors[entry.symbol] = (
                    f"the {SCREEN_MODE} fit of {entry.representative} raised "
                    f"{type(exc).__name__}: {str(exc).rstrip('.')}")
                continue
        entry.screened = True
        entry.rwp = float(result.statistics.rwp)
        entry.gof = float(result.statistics.gof)
        # testability is settled here, not in 3a: a position is evidence only
        # where *this class's* fitted pattern leaves the window below the
        # detection threshold, so nothing but the absence can trip the test
        clear = np.asarray(ev["keep"], dtype=bool)
        keep = clear.copy()
        if keep.any():
            keep[keep] = _model_is_quiet(
                tt_data, np.asarray(result.y_calc),
                np.asarray(result.y_background), np.asarray(result.sigma),
                ev["tt"][keep], ev["fwhm"][keep], k_sigma=k_sigma)
        # what a filled window holds beyond the model: no verdict, since a
        # neighbour misplaced or misshapen leaves as much, so the number is
        # reported and the reader weighs it (#2649)
        filled = clear & ~keep
        if filled.any():
            _, ratio = absent_mask(
                tt_data, np.asarray(result.y_obs), np.asarray(result.y_calc),
                np.asarray(result.sigma), ev["tt"][filled], ev["fwhm"][filled],
                k_sigma=k_sigma)
            if np.isfinite(ratio).any():
                entry.filled_residual_sigma = float(np.nanmax(ratio))
        entry.n_testable = int(keep.sum())
        tested = np.flatnonzero(keep)
        entry.tested_two_theta = [round(float(ev["tt"][j]), 4) for j in tested]
        entry.tested_hkl = [tuple(int(v) for v in hkl_ref[ev["first"][j]])
                            for j in tested]
        # the score: the lattice less only the lines this class is charged for
        scored = result
        if entry.n_testable == 0:
            scored = ref_result
        elif entry.n_testable < entry.n_absent:
            # two classes differing only in untestable lines are scored on one
            # reflection set, so the refit is shared rather than repeated
            lines = frozenset(int(v) for v in ev["lines"][keep])
            if lines not in scoring_fits:
                # a raise is cached too, so a class sharing this line set
                # neither repeats a failing refit nor reads it as a fit
                try:
                    charged = np.isin(labels, ev["lines"][keep])
                    scoring_fits[lines] = _fit_class(
                        candidate, data, frozen, symbol, two_theta_limits,
                        omit=hkl_ref[charged])[1]
                except Exception as exc:          # noqa: BLE001
                    scoring_fits[lines] = exc
            scored = scoring_fits[lines]
        # a raised scoring refit leaves no score, but this class's own fit
        # stands, so the absence test below still reads it: a refutation on
        # evidence holds, and only a class it leaves standing is unscored
        raised = scored if isinstance(scored, Exception) else None
        if raised is None:
            entry.chi2 = _chi2_absolute(scored.statistics)
            # an exact fit, which no measured pattern gives, leaves no ratio;
            # the field keeps its 0.0 because the ranking sorts on it
            gain = delta_bic(entry.chi2, screen.reference_chi2,
                             screen.n_points, entry.n_testable)
            entry.delta_bic = 0.0 if gain is None else gain
            entry.absences_rejected = hamilton_justified(
                entry.chi2, screen.reference_chi2, screen.n_points,
                int(scored.statistics.n_free_parameters), entry.n_testable)

        if not entry.n_testable:
            continue
        # the absence test, against **this class's own** calculated pattern: the
        # null model has to contain the neighbours, and y_calc is what does
        pos = ev["tt"][keep]
        absent_tt, _ratio = absent_reflections(
            tt_data, np.asarray(result.y_obs), np.asarray(result.y_calc),
            np.asarray(result.sigma), pos, ev["fwhm"][keep], k_sigma=k_sigma)
        # each position either came back absent or did not; those that did not
        # carry intensity this class forbids, and no fit can explain them away
        quiet = set(absent_tt)
        loud = [j for j, p in enumerate(pos) if float(p) not in quiet]
        entry.n_present = len(loud)
        idx = np.flatnonzero(keep)[loud]
        entry.forbidden_two_theta = [round(float(ev["tt"][j]), 4) for j in idx]
        entry.forbidden_hkl = [tuple(int(v) for v in hkl_ref[ev["first"][j]])
                               for j in idx]
        if entry.n_present:
            entry.refuted = True
            entry.refuted_reason = (
                f"{entry.n_present} of {entry.n_testable} testable forbidden "
                f"position(s) carry intensity this class cannot account for, "
                f"first {entry.forbidden_hkl[0]} at "
                f"{entry.forbidden_two_theta[0]:.3f}°")
        elif raised is not None:
            entry.screened = False
            fit_errors[entry.symbol] = (
                f"the {SCREEN_MODE} fit of {symbol} without the "
                f"{entry.n_testable} testable forbidden line(s) of "
                f"{entry.symbol} raised {type(raised).__name__}: "
                f"{str(raised).rstrip('.')}")

    screen.n_screened = sum(1 for e in entries if e.screened)
    if cancel is not None and bool(cancel) and screen.status != "unreliable":
        # the gate's verdict outranks the stop: ``best_or_none`` abstains on
        # "unreliable" and not on "cancelled", so overwriting it would hand
        # back the class the gate withheld
        screen.status = "cancelled"
    if screen.z is not None:
        # what the declared Z says of each kept member, on the classes the data
        # leave standing: it derives each group's orbits, seconds for a cubic
        # F class, and a refuted class's answer is never read
        for entry in entries:
            if not entry.refuted:
                _content_notes(entry, screen.z, counts, prior)
    for entry in entries:
        entry.diagnostics = extinction_class_diagnostics(entry)
    screen.candidates = sorted(
        entries, key=lambda e: (e.refuted, not e.screened, e.delta_bic,
                                e.n_absent))
    screen.diagnostics = extinction_diagnostics(screen, fit_errors)
    return screen


def _differing_positions(a: ExtinctionCandidate, b: ExtinctionCandidate
                         ) -> list[tuple[float, tuple[int, int, int]]]:
    """The tested forbidden positions one of two classes has and the other lacks.

    Read off :attr:`~rietx.schemas.indexing.ExtinctionCandidate.tested_two_theta`
    at 1e-3° (WP-2076), because two classes can name different hkl at one
    position.  Sorted by 2θ, one reflection each.  These are the positions the
    margin between the two rests on, so they are where a line, if one were
    seen, would settle it, and their count is the d of :func:`_decisive_margin`.
    """
    seen = {}
    keys = []
    for c in (a, b):
        k = {round(float(t), 3) for t in c.tested_two_theta}
        keys.append(k)
        for h, t in zip(c.tested_hkl, c.tested_two_theta):
            seen.setdefault(round(float(t), 3), tuple(h))
    return sorted((t, seen[t]) for t in keys[0] ^ keys[1])


def _decisive_margin(n_points: int, a: ExtinctionCandidate,
                     b: ExtinctionCandidate) -> tuple[float, int]:
    """The lead over ``b`` that ``a`` must strictly exceed to be named, and d.

    max(:data:`DECISIVE_DELTA_BIC`, :data:`SILENT_POSITIONS_UNDECIDED`·ln N + d),
    N the points both ΔBIC were taken at and d the tested positions where the
    two classes differ (:func:`_differing_positions`).  Ruled by Yue
    2026-11-13 (WP-2076).  ln N is guarded at N ≥ 2, as
    :func:`~rietx.report.layer2.delta_bic` guards it.
    """
    d = len(_differing_positions(a, b))
    silent = SILENT_POSITIONS_UNDECIDED * math.log(max(float(n_points), 2.0)) + d
    return max(DECISIVE_DELTA_BIC, silent), d


def _content_notes(entry: ExtinctionCandidate, z: int,
                   counts: dict[str, float] | None,
                   prior: ExtinctionPrior) -> None:
    """Fill the statements the declared Z makes about each kept member.

    The count a group's orbits cannot hold is a statement here, and the
    group's removal only under ``prior.ordered`` (:func:`exclusion_reasons`),
    which has then already run it.
    """
    for g in entry.space_groups:
        member = gemmi.find_spacegroup_by_name(g)
        why = (content_exclusion(member, z, counts)
               if counts and not prior.ordered else None)
        if why is not None:
            entry.count_notes[g] = why
        note = special_site_note(member, z)
        if note is not None:
            entry.special_positions[g] = note


def _row_line_labels(rows, primary, labels) -> np.ndarray:
    """The line label of every (emission line, reflection) row.

    A Kα2 row inherits its reflection's line, which is what lets the overlap test
    see a second-emission-line image sitting on a forbidden Kα1 position.
    """
    by_hkl: dict[tuple[int, int, int], int] = {}
    for j, r in enumerate(primary):
        by_hkl[(r.h, r.k, r.l)] = int(labels[j])
    return np.array([by_hkl.get((r.h, r.k, r.l), -1) for r in rows],
                    dtype=np.int64)


__all__ = ["DECISIVE_DELTA_BIC", "DENSITY_Z_TOLERANCE", "N_A_CM3_PER_A3", "PREFIT_RESTART_SCALES", "REFERENCE_NET_RWP_MAX", "AbsenceClass",
           "absence_classes", "admits", "compatible_groups", "content_exclusion",
           "declared_z", "density_zs", "determine_extinction_symbol", "exclusion_reasons",
           "extinction_symbol", "is_polar", "laue_classes", "line_index",
           "reflection_conditions", "special_site_note", "testable_mask"]
