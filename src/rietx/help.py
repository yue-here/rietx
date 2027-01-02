"""WP-1202 — one authority for what a name in this package *means*.

A parameter path, a peak flag, a stage field, a reader option, an instrument
preset field and an indexing search setting are all things a person has to be
told about, and before this module each was told about in a different place or
nowhere at all: 169 ``title=`` strings in the frontend, two hand-written
TypeScript corpora, and no description of ``instrument.profile.w`` anywhere in
the tree.  The corpus lives here so the GUI, the CLI and the manual read the
same sentence.

Three rules govern what may be written down here, the first two of them the root
CLAUDE.md's "a derived flag rots silently" one rank over.

**A fact the package already computes is never restated.**  ``unit`` and
``default`` are pinned to the live :class:`~rietx.schemas.common.Parameter` by
``tests/test_help.py``, through :data:`UNIT_DISPLAY` for the spelling difference
between a schema (``deg^2``) and a page (``deg² 2θ``); the plan arm is
:data:`~rietx.strategy.staged.PLAN_INFO` projected, not paraphrased.  A retuned
default or a renamed unit fails a test rather than leaving a stale number in
print.

**Every arm is meta-tested against its live registry.**  The vocabularies are
closed and derivable (``PeakFlag``, the diagnostic codes,
``StageSpec``'s fields, ``READER_OPTIONS``, ``INSTRUMENT_PRESETS``,
``IndexingControls`` flattened one level, the fields of
:data:`RESULT_FIELD_TYPES`, ``IndexCaveat``, the registered indexing engines),
so a member added without an entry
fails coverage the day it lands.  That is why the arms are
keyed by name and the parameter families by glob rather than being one flat dict:
each key set has a different authority to be checked against.

**A description that states a formula or a threshold names where the real one
lives.**  ``description`` is authored, so a formula in one is a *copy* with
nothing holding it to the code, and the copy drifts silently because no test
reads prose.  WP-1437 measured what that costs: this module told users the
Lorentz-polarisation factor was ``(1 + K·cos²2θ)/(1 + K)`` while
:func:`~rietx.model.corrections.lorentz_polarization` computed
``K + (1 − K)·cos²2θ``, which at the K = 0.99 the same entry quoted for 11-BM
is a factor of 0.508 at 2θ = 90° and 0.878 at 30°.  The ratio *varies with
angle*, so no phase scale absorbs it and it biases ADPs and phase fractions.
The naming is the whole guard: a reader who can reach the computing function
can check it, and a session renaming that function finds the entry by grep.

``typical`` is the one field with no live authority.  It is a range a reader can
sanity-check their own number against, sourced from McCusker et al. (1999)
J. Appl. Cryst. 32, 36 and from this repository's own reference datasets, and it
is prose: no code reads it.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from fnmatch import fnmatchcase

from . import _atom_paths

__all__ = [
    "HelpEntry",
    "PARAMETER_HELP",
    "DIAGNOSTIC_HELP",
    "DIAGNOSTIC_VIEWS",
    "DIAGNOSTIC_VIEW_OF",
    "PEAK_FLAG_HELP",
    "PEAK_ORIGIN_HELP",
    "CELL_RELATION_HELP",
    "INDEXING_CAVEAT_HELP",
    "READER_OPTION_HELP",
    "SEARCH_FIELD_HELP",
    "RESULT_FIELD_HELP",
    "RESULT_FIELD_TYPES",
    "SOLVE_FIELD_HELP",
    "INSTRUMENT_FIELD_HELP",
    "STAGE_FIELD_HELP",
    "UNIT_DISPLAY",
    "explain",
    "help_for",
    "help_key_for",
    "help_registry",
    "indexing_engine_help",
    "plan_help",
]


@dataclass(frozen=True)
class HelpEntry:
    """What one name is, in the fields a reference entry always carries.

    ``anchor`` is ``page.html#heading-id``
    relative to the root of the manual in ``docs/docs/`` — so a consumer builds
    a link by joining it to :func:`rietx._about.docs_base` of the running
    version (``<DOCS_URL>/docs/dev`` or ``…/docs/X.Y``) and nothing has to know
    the manual's layout a second time.  The page carries its tab:
    ``theory/<chapter>.html`` for the equation behind a parameter,
    ``reference/…``, ``guides/…`` or ``concepts/…`` where the fact is about the
    API rather than the physics.  It carried the id alone until WP-1203 needed
    to *render* the link and found that an id names no page; every one of the
    thirty was on exactly one page of the built manual, which is what made the
    change mechanical.  WP-1986 moved every anchor off the old tree's site-root
    pages onto the new tree's, under the versioned base.  ``tests/test_help.py``
    checks it against the new tree's built HTML rather than the sources — a
    heading that fails to render still has an id in the Markdown — and checks
    the page as well as the id, which the bare form could not.

    ``label`` is the short form a chip carries where the name itself would not
    read — ``at bound`` for ``position_at_bound`` (WP-1209).  The GUI's
    ``labelFor`` (``gui/src/lib/help.ts``) draws it on the chip and the popover
    restores the name behind it; the glossary prints it as *Chip*.  It is the
    second authored field after ``typical``: nothing in the package reads it.
    ``tests/test_help.py`` names the arms whose members are chips and holds
    every entry there to a label of one to three words, unique within the arm;
    an arm that draws no chip carries ``None``.  The indexing caveats are the
    one arm whose label is a phrase read in a list rather than a chip, so the
    test holds them to the prototype's seven words (WP-2249).

    Attributes
    ----------
    title
        What the thing is called.
    description
        What it means, in a sentence or a few.
    unit
        Its unit as a page prints it. ``None`` where it has none.
    default
        Its default, as text. ``None`` where it has none, as for a cell edge.
    typical
        The values it usually takes, as text. For a plan preset it says when to
        choose it. ``None`` where nothing is stated.
    anchor
        Where the manual says more: a page and a heading, relative to the manual's
        root. ``None`` where no page does.
    label
        A name of a few words for a small button or tag. ``None`` where none is
        drawn.
    """

    title: str
    description: str
    unit: str | None = None
    default: str | None = None
    typical: str | None = None
    anchor: str | None = None
    label: str | None = None


#: How a :class:`~rietx.schemas.common.Parameter`'s ``unit`` is spelled for a
#: reader.  Data rather than convention because ``tests/test_help.py`` crosses
#: the two spellings with it: a schema unit absent from this table is a unit
#: nothing has decided how to print.
UNIT_DISPLAY: dict[str, str] = {
    "A": "Å",
    "deg": "deg 2θ",
    "deg^2": "deg² 2θ",
    "mm": "mm",
    "A^2": "Å²",
    "counts": "counts",
    "counts*deg": "counts·deg 2θ",
    "1e-12 A^-4": "10⁻¹² Å⁻⁴",
    "mu_B": "μ_B",
    "um^2": "µm²",
    # The time-of-flight arm.  Ten spellings for fourteen parameters, because
    # a flight time is µs and every coefficient is a polynomial in d, so each
    # power of Å rides along: ``TOFSource``'s four constants and
    # ``ProfileTOF``'s ten coefficients between them use all of these.
    "us": "µs",
    "us/A": "µs/Å",
    "us/A^2": "µs/Å²",
    "us*A": "µs·Å",
    "1/us": "µs⁻¹",
    "A/us": "Å/µs",
    "A^4/us": "Å⁴/µs",
    "us^2": "µs²",
    "us^2/A^2": "µs²/Å²",
    "us^2/A^4": "µs²/Å⁴",
}


# ----------------------------------------------------------------------
# Parameter families
#
# Keyed by the fnmatch glob a plan stage would use, matched with the same
# `fnmatchcase` `ParameterTable.set_vary` calls, so a key here is a string a
# reader can paste into a `turn_on` list.  Several globs may share one entry
# where they share a meaning: a, b and c are one cell edge described once.
# `tests/test_help.py` asserts that every path a live `ParameterTable` produces
# matches exactly one entry, and that every entry matches at least one path.
# ----------------------------------------------------------------------

_CELL_LENGTH = HelpEntry(
    title="Lattice parameter a, b, c",
    description=(
        "A lattice parameter that gives the length of a unit-cell axis. It sets "
        "every reflection position through the lattice metric. A powder pattern "
        "determines it better than any other parameter, and a systematic position "
        "error corrupts it first. An edge that the space-group setting ties to "
        "another (b to a in a tetragonal cell) is held and follows its source."
    ),
    unit="Å", default=None,
    typical="3-40 Å for an inorganic phase; refined shifts are 10-1000 ppm",
    anchor="theory/peak-positions.html#lattice-metric-and-bragg-s-law",
)
_CELL_ANGLE = HelpEntry(
    title="Lattice parameter α, β, γ",
    description=(
        "A lattice parameter that gives the angle between two cell axes. The "
        "space-group setting fixes some angles at 90° or 120°. Those angles are "
        "locked and cannot be freed. A monoclinic cell frees only its unique-axis "
        "angle."
    ),
    unit="deg", default=None,
    typical="90° or 120° when symmetry fixes it; 80-100° for a monoclinic β",
    anchor="theory/peak-positions.html#lattice-metric-and-bragg-s-law",
)
_BODY_ORIGIN = HelpEntry(
    title="Rigid-body origin",
    description=(
        "The position of a rigid body's origin, in fractional coordinates. Like an "
        "atom's x, y and z, it follows the refined origin shifts and is written "
        "back after each stage. Free those shifts with "
        "`phases.*.rigid_bodies.*.origin.dof.*`."
    ),
    unit=None, default=None,
    typical="0 to 1",
    anchor="theory/parameterisation.html#rigid-bodies",
)


_ATOM_COORD = HelpEntry(
    title="Fractional coordinate",
    description=(
        "An atom's position along a cell axis, as a fraction of the lattice "
        "parameter along that axis. You do not refine it directly. rietx ties x, y "
        "and z to the shifts that the site symmetry allows, so editing a position "
        "means editing the `dof.k` entries it follows. An atom on a fully fixed "
        "special position has no free direction, and its coordinates are locked."
    ),
    unit=None, default=None,
    typical="0 to 1",
    anchor="theory/parameterisation.html#site-symmetry-degrees-of-freedom",
)
_ATOM_ANISO_U = HelpEntry(
    title="Anisotropic displacement component",
    description=(
        "One component of the anisotropic displacement tensor `U^ij`, as stored in "
        "the CIF, in Å². Like the coordinates, it is tied to other entries. The "
        "refined quantities are the `adp.k` entries, which span the tensors that "
        "the site symmetry allows. rietx refuses a tensor you state outside that set."
    ),
    unit="Å²", default=None,
    typical="0.005-0.05 Å² on the diagonal; off-diagonal components are smaller",
    anchor="theory/intensities.html#debye-waller-factors-and-adp-representations",
)
_STEPHENS_S = HelpEntry(
    title="Stephens strain coefficient",
    description=(
        "One `S_HKL` coefficient of the Stephens (1999) anisotropic strain model. "
        "It multiplies the monomial `h^H k^K l^L`, taken literally. The unit is "
        "10⁻¹² Å⁻⁴. In Å⁻⁴ the physical values sit near 10⁻⁸, and a numerical "
        "derivative would step 100 times further than the value itself. Like the "
        "anisotropic displacement components, these coefficients are tied. The "
        "refined quantities are the `microstrain.dof.k` entries of the Laue-allowed "
        "subspace. The block is opt-in per phase. `phase.microstrain = "
        "StephensStrain.isotropic(1000, phase.cell)` declares it at 1000 ppm, and "
        "`sample_refine` frees it with the other sample widths. Declare it where "
        "reflections at similar 2θ stay broader along some directions than along "
        "others once `lor_strain` has refined. `FitReport.strain` measures that and "
        "names the broadest and narrowest directions. Anisotropic crystallite size "
        "and a peak split by too high a symmetry also widen some directions more, "
        "so rule them out before quoting the coefficients."
    ),
    unit="10⁻¹² Å⁻⁴", default="0.0",
    typical="0-500 for a sample with measurable anisotropic strain",
    anchor="theory/microstructure.html#stephens-anisotropic-strain",
)

#: The sentence the four time-of-flight rate entries share (issue #2074).  It is
#: arithmetic: the back-to-back pair's mean lies (α − β)/(αβ) = 1/β − 1/α past
#: the reflection's flight time, so a rate moves the peak as well as shaping it,
#: the way DIFA does.
_TOF_RATE_MOVES_PEAK = (
    "α and β also move the peak, because the pair's centroid sits 1/β − 1/α after "
    "the flight time. A free α or β therefore trades against TZERO, DIFC, DIFA "
    "and a free cell, and is best refined against a held calibration. A rate "
    "that runs toward infinity has switched its exponential off."
)

PARAMETER_HELP: dict[str, HelpEntry] = {
    # -- instrument --------------------------------------------------
    "instrument.zero_shift": HelpEntry(
        title="Zero-point shift",
        description=(
            "A constant offset added to every calculated 2θ. It absorbs the zero-point "
            "misalignment of the goniometer. It is a property of the diffractometer. "
            "Calibrate it on a standard with a certified cell, then hold it. Freed "
            "together with the lattice parameters and the specimen displacement, it is "
            "close to degenerate with both. Calibrating on a held cell is the step that "
            "separates the three."
        ),
        unit="deg 2θ", default="0.0",
        typical="|Δ| < 0.05 deg on an aligned diffractometer",
        anchor="theory/peak-positions.html#aberration-shifts",
    ),
    "instrument.polarization": HelpEntry(
        title="Polarisation factor",
        description=(
            "The K of the Lorentz-polarisation correction. Its polarisation numerator "
            "is K + (1 − K)·cos²2θ, computed by "
            "`model.corrections.lorentz_polarization`. K is the fraction of the beam "
            "polarised perpendicular to the diffraction plane. The beam optics fix it, "
            "so you declare it and no plan frees it. An unpolarised laboratory source "
            "gives 0.5. A diffracted-beam monochromator gives 1/(1 + cos²2θm), where "
            "2θm is the monochromator angle. That is 0.556 for graphite (002) at Cu Kα "
            "and 0.630 for the same crystal at Cr Kα. The APS 11-BM "
            "instrument-parameter files carry 0.99. A constant-wavelength neutron "
            "source has K = 1. The numerator is then 1, the factor is the bare Lorentz "
            "factor, and rietx force-fixes the entry."
        ),
        unit=None, default="0.5",
        typical="0.5 unmonochromated lab; 0.51-0.63 monochromated lab "
                "(graphite 002, Ag Kα to Cr Kα); 0.9-1.0 synchrotron",
        anchor="theory/corrections.html#lorentz-polarisation",
    ),
    "instrument.source.lines.*.wavelength": HelpEntry(
        title="Emission wavelength",
        description=(
            "The wavelength of one emission line. Bragg's law fixes only the product of "
            "the wavelength and the cell scale, so the two cannot be separated. A free "
            "wavelength with a free lattice parameter is a flat direction. The row "
            "reports `needs_held_cell`, and `set_vary` refuses to free the wavelength "
            "while any cell parameter is free. Refine it against a standard with a "
            "certified cell, or leave it at the tabulated value."
        ),
        unit="Å", default=None,
        typical="1.540598 Å Cu Kα1, 0.7093 Å Mo Kα1, 0.3-1.0 Å synchrotron",
        anchor="theory/peak-positions.html#the-wavelengthcell-degeneracy",
    ),
    "instrument.source.lines.*.weight": HelpEntry(
        title="Emission line weight",
        description=(
            "The intensity of one emission line relative to line 0. Line 0 is locked at "
            "1 because it is degenerate with the phase scales. Only a second or later "
            "line has a refinable weight. For a Kα doublet the starting value is the "
            "2j+1 degeneracy ratio. Refine it only when a monochromator or a filter has "
            "changed that ratio."
        ),
        unit=None, default="1.0",
        typical="0.5 for Kα2 against Kα1",
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "instrument.geometry.sample_displacement": HelpEntry(
        title="Specimen displacement",
        description=(
            "How far the specimen surface sits off the goniometer axis. It is positive "
            "toward the source and detector side of the focusing circle. On a "
            "Bragg-Brentano mount it shifts every line by −2s·cosθ/R (McCusker equation "
            "3), where s is the displacement and R the goniometer radius. This is "
            "usually the largest systematic position error in a laboratory pattern. Its "
            "cosθ shape is close to the constant shape of `zero_shift`, so freeing both "
            "on one pattern usually reports a correlation. It has no default bound. "
            "Where the scan cannot separate it from the zero and the cell, the fit "
            "reports `FLAT_DIRECTION`, though the cell's esd does not reliably grow to show "
            "it: the cell walked 3.6-6.6 esds on three of six flat-plate fits. Set a bound "
            "if you know your mount."
        ),
        unit="mm", default="0.0",
        typical="|s| < 0.05 mm on a carefully packed flat plate",
        anchor="theory/peak-positions.html#sample-displacement",
    ),
    "instrument.geometry.sample_transparency": HelpEntry(
        title="Specimen transparency",
        description=(
            "The coefficient of the sin 2θ position shift that a beam penetrating the "
            "specimen produces (McCusker equation 4). On a flat plate this is the "
            "transparency aberration. On a capillary the same sin 2θ shape is the "
            "along-beam offset instead. The parameter therefore belongs to a flat-plate "
            "geometry, and the report suggests it only there."
        ),
        unit=None, default="0.0",
        typical="0-0.01 for a dense oxide; larger for a low-absorbing organic",
        anchor="theory/peak-positions.html#sample-transparency",
    ),
    "instrument.geometry.axial_sl": HelpEntry(
        title="Axial divergence: specimen length",
        description=(
            "The Finger-Cox-Jephcoat axial-divergence ratio S/L. It is half the "
            "illuminated specimen's length along the goniometer axis, divided by the "
            "goniometer radius: 10 mm on a 200 mm radius is 0.025. It sets how strongly "
            "low-angle peaks lean toward low 2θ. Refine it on a standard, with "
            "`axial_hl` held at the slit's ratio or tied to this one: swapping the two "
            "gives the same pattern. Refined from zero (or "
            "from a positive lower bound it sits on), it starts at 0.02, at 0.015 "
            "when `axial_hl` is tied to it, or at 0.01 "
            "when `axial_hl` already sits at 0.02, where the fit can see which way to "
            "move it (see `axial_hl`), or lower where that tail would be longer than the "
            "low-angle peaks are wide. `Refinement.suggest` scores it from that start "
            "too."
        ),
        unit=None, default="0.0",
        typical="0.01-0.05",
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "instrument.geometry.axial_hl": HelpEntry(
        title="Axial divergence: detector slit",
        description=(
            "The Finger-Cox-Jephcoat axial-divergence ratio H/L. It is half the "
            "receiving slit's height divided by the goniometer radius: a slit 6 mm "
            "high on a 200 mm radius is 0.015. It is the second of the two terms of "
            "the axial asymmetry. Swapping it with `axial_sl` gives the same "
            "pattern, so no fit can measure the two apart. Set it from the instrument "
            "and it stays held. Left at 0, no slit height is declared, and the "
            "`instrument_calibrate` and `lab_bragg_brentano` plans tie it to `axial_sl` and "
            "refine one number. An instrument taken from such a fit carries the fitted "
            "value here, and a new fit reads it as one you set: put it back to 0 to tie "
            "the pair again. "
            "One ratio alone still smears the peaks. Only both at zero switch the "
            "asymmetry off. "
            "With both at zero and either refined, the peaks are computed with windows "
            "and integration points sized for a ratio of 0.02, so the curve differs from the same model with "
            "both held by up to about 5e-5 of the strongest peak. Refined from zero (or "
            "from a positive lower bound it sits on), it starts at 0.01, or at 0.02 "
            "when `axial_sl` already sits at 0.01, or lower as `axial_sl` does. `Refinement.suggest` scores it from "
            "that start too."
        ),
        unit=None, default="0.0",
        typical="0.01-0.05",
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "instrument.geometry.capillary_offset_along_beam": HelpEntry(
        title="Capillary offset along the beam",
        description=(
            "How far the capillary axis sits from the rotation centre along the beam "
            "direction. It shifts positions as sin 2θ, the same shape that flat-plate "
            "transparency has. The report suggests this parameter for a Debye-Scherrer "
            "geometry."
        ),
        unit="mm", default="0.0",
        typical="|d| < 0.05 mm on an aligned spinner",
        anchor="theory/peak-positions.html#capillary-displacement",
    ),
    "instrument.geometry.capillary_offset_across_beam": HelpEntry(
        title="Capillary offset across the beam",
        description=(
            "How far the capillary axis sits from the rotation centre perpendicular to "
            "the beam. It shifts positions as cos 2θ. Its shape therefore separates it "
            "from the along-beam offset, unlike the flat-plate pair."
        ),
        unit="mm", default="0.0",
        typical="|d| < 0.05 mm on an aligned spinner",
        anchor="theory/peak-positions.html#capillary-displacement",
    ),
    # Surface roughness is an opt-in Bragg-Brentano block and the two models
    # are alternatives, so each field is its own family: one entry over
    # `surface_roughness.*` would have to quote four different schema defaults.
    "instrument.geometry.surface_roughness.a": HelpEntry(
        title="Suortti roughness: surviving fraction",
        description=(
            "The a of the Suortti (1972) surface-roughness correction, R = [a + (1 − "
            "a)·exp(−b/sinθ)] / [a + (1 − a)·exp(−b)]. It is the fraction of intensity "
            "that survives even at grazing incidence, so 1 − a bounds how large the "
            "low-angle decrease can be. Refine it only together with `b`. At b = 0 "
            "the correction is the identity whatever a is."
        ),
        unit=None, default="0.5",
        typical=(
            "0.5-1. The default sits inside the range because at a = 1 the derivative "
            "with respect to b vanishes, and b could never move off its start"
        ),
        anchor="theory/corrections.html#surface-roughness",
    ),
    "instrument.geometry.surface_roughness.b": HelpEntry(
        title="Suortti roughness: layer depth",
        description=(
            "The dimensionless optical depth of the depleted surface layer in the "
            "Suortti (1972) correction. It sets the angles at which the "
            "intensity decreases. The size of the decrease comes from `a`. The correction "
            "is the identity at b = 0 and again at large b, so two values of b can reproduce "
            "the same decrease. `RefinementResult.roughness_intensity_decrease` therefore reads "
            "the modelled decrease and not b itself. A stage that frees b starts it at "
            "0.3, near where the data can see it, because b = 0 is the identity."
        ),
        unit=None, default="0.0",
        typical="0.1-0.5; past about 3 the correction is dead and its gradient flat",
        anchor="theory/corrections.html#surface-roughness",
    ),
    "instrument.geometry.surface_roughness.c": HelpEntry(
        title="Pitschke roughness: strength",
        description=(
            "The strength of the Pitschke et al. (1993) surface-roughness correction, R "
            "= 1 − c·u·(1 − u), with u = τ/sinθ. At c = 0 there is no correction. The "
            "paper's angle-independent porosity term is omitted here, because a "
            "constant prefactor is degenerate with the phase scale."
        ),
        unit=None, default="0.0",
        typical="0-4; beyond 4 R can go negative inside the valid range",
        anchor="theory/corrections.html#surface-roughness",
    ),
    "instrument.geometry.surface_roughness.tau": HelpEntry(
        title="Pitschke roughness: τ",
        description=(
            "The dimensionless roughness parameter τ = t₀/β of the Pitschke et al. "
            "(1993) correction. You refine τ directly, because diffraction data cannot "
            "constrain the particle size behind it. The correction is monotone only "
            "while sinθ ≥ 2τ, and it would amplify intensity beyond sinθ = τ. "
            "`ROUGHNESS_OUTSIDE_REGIME` reports that case, because a bound on τ cannot "
            "express a limit that depends on the fitted range."
        ),
        unit=None, default="0.05",
        typical="0.005-0.12, the span of the paper's own four specimens",
        anchor="theory/corrections.html#surface-roughness",
    ),
    "instrument.profile.u": HelpEntry(
        title="Caglioti U",
        description=(
            "The tan²θ term of the Gaussian variance, `Γ_G² = U·tan²θ + V·tanθ + W`. It "
            "carries the strain-like broadening of the instrument. A phase's "
            "`gauss_strain` adds to it, because variances add under convolution. "
            "Instrument and specimen therefore stack here, and neither replaces the "
            "other. Refining U while the specimen's `gauss_strain` is also free fits "
            "one quantity twice. In TOPAS it is the first value of `TCHZ_Peak_Type`. "
            "That macro's fourth value adds Z/cos²θ to the variance, and "
            "Z/cos²θ = Z·tan²θ + Z, so Z adds to U and to W exactly. In GSAS-II it is "
            "`U`, the coefficient of the Gaussian variance σ² in centidegrees², which "
            "is this U × 10⁴/(8 ln 2)."
        ),
        unit="deg² 2θ", default="0.0",
        typical="0-0.05 on a laboratory diffractometer",
        anchor="theory/profiles.html#thompson-cox-hastings-pseudo-voigt",
    ),
    "instrument.profile.v": HelpEntry(
        title="Caglioti V",
        description=(
            "The tanθ term of the Gaussian variance `Γ_G² = U·tan²θ + V·tanθ + W`, "
            "which `model.profiles.caglioti.gaussian_fwhm` computes. It is the Caglioti "
            "term that usually goes negative. U, V and Y have no floor of their own, "
            "because what must stay positive is the width, and the default solver holds "
            "both widths at every reflection. W and X are bounded below and cannot go "
            "negative. The width curve has its "
            "minimum at tanθ = −V/(2U). No specimen term adds to V, so V belongs to the "
            "instrument. A phase's `gauss_strain` adds to U instead. In TOPAS it is the "
            "second value of `TCHZ_Peak_Type`. In GSAS-II it is `V`, in the variance's "
            "centidegrees², this V × 10⁴/(8 ln 2)."
        ),
        unit="deg² 2θ", default="0.0",
        typical="−0.05 to 0",
        anchor="theory/profiles.html#thompson-cox-hastings-pseudo-voigt",
    ),
    "instrument.profile.w": HelpEntry(
        title="Caglioti W",
        description=(
            "The constant term of the Gaussian variance. It sets the width that the "
            "pattern would have at zero angle. Its lower bound is a small positive "
            "variance (1e-8 deg²) and is not 0. Below that clamp the width stops "
            "responding to U, V and W, and the fit stalls. Freeing W together with a "
            "free `gauss_size` fits the same constant twice at low angle. In TOPAS it is "
            "the third value of `TCHZ_Peak_Type` plus its fourth, the Z of a Z/cos²θ "
            "term, which adds to U and W alike. In GSAS-II it is `W`, in the variance's "
            "centidegrees², this W × 10⁴/(8 ln 2)."
        ),
        unit="deg² 2θ", default="0.001",
        typical="0.001-0.02 on a laboratory diffractometer",
        anchor="theory/profiles.html#thompson-cox-hastings-pseudo-voigt",
    ),
    "instrument.profile.x": HelpEntry(
        title="Lorentzian X",
        description=(
            "The 1/cosθ term of the Lorentzian FWHM, `Γ_L = X/cosθ + Y·tanθ`. The "
            "1/cosθ shape is Scherrer size broadening. A phase's `lor_size` adds to X, "
            "because Lorentzian FWHMs add under convolution. GSAS and FullProf swap the "
            "X and Y labels. Identify the term by its shape: 1/cosθ is size broadening. "
            "In TOPAS it is the sixth value of `TCHZ_Peak_Type`, which the TOPAS "
            "formula calls Y. In GSAS-II it is `X`, in centidegrees, this X × 100."
        ),
        unit="deg 2θ", default="0.001",
        typical="0.001-0.05 on a laboratory diffractometer",
        anchor="theory/profiles.html#thompson-cox-hastings-pseudo-voigt",
    ),
    "instrument.profile.y": HelpEntry(
        title="Lorentzian Y",
        description=(
            "The tanθ term of the Lorentzian FWHM. The tanθ shape is microstrain "
            "broadening, and a phase's `lor_strain` adds to it. An anisotropic strain "
            "block replaces the specimen part of this term with an hkl-dependent width. "
            "It locks `lor_strain`, and the width then reads zero for it whatever value "
            "it stores. The instrumental Y stays as it was. Y can go "
            "negative while X keeps the total width at or above zero. In TOPAS it is "
            "the fifth value of `TCHZ_Peak_Type`, which the TOPAS formula calls X. In "
            "GSAS-II it is `Y`, in centidegrees, this Y × 100."
        ),
        unit="deg 2θ", default="0.0",
        typical="0-0.05 on a laboratory diffractometer",
        anchor="theory/profiles.html#thompson-cox-hastings-pseudo-voigt",
    ),
    "instrument.profile.box_a": HelpEntry(
        title="Monochromator box: constant term",
        description=(
            "The constant term of the box width b(θ) = |box_a + box_b·tanθ|. Each "
            "line is the pseudo-Voigt convolved with a centred box of that full width, "
            "which flattens its top. A constant-wavelength diffractometer with no "
            "collimator between monochromator and specimen sees the monochromator as "
            "an extended source, and that source's image is the box. The width "
            "vanishes at the focusing angle, tanθ = −box_a/box_b, and grows on either "
            "side. It is an instrument term: refine it on a standard and carry it "
            "with `save_instrument_profile`. Opt-in, and refused beside "
            "`shape=\"voigt\"`. The two coefficients and their negatives are one "
            "law, so a stage that frees `box_a` stores the one with `box_a` "
            "not negative. With both at 0 the box columns "
            "are exactly zero, so seed one of them before freeing it."
        ),
        unit="deg 2θ", default="0.0",
        typical="−0.5 to 0.5",
        anchor="theory/profiles.html#monochromator-box-flat-topped-lines",
    ),
    "instrument.profile.box_b": HelpEntry(
        title="Monochromator box: tanθ term",
        description=(
            "The tanθ term of the box width b(θ) = |box_a + box_b·tanθ|, in degrees "
            "2θ per unit tanθ. It is the monochromator's coupling of direction to "
            "wavelength, and its sign is opposite that of `box_a` where the box "
            "narrows towards a focusing angle. Alone, with `box_a` at 0, it is a "
            "wavelength band: a width growing as tanθ from zero at 2θ = 0."
        ),
        unit="deg 2θ", default="0.0",
        typical="−0.5 to 0.5",
        anchor="theory/profiles.html#monochromator-box-flat-topped-lines",
    ),
    # ------------------------------------------------------------------
    # The time-of-flight bank.  Fourteen families, one per field, for the
    # reason the five Caglioti terms are five: each carries its own unit —
    # every coefficient is a polynomial in d, so no two powers of Å agree —
    # and `test_units_are_the_schemas_own` compares an entry's unit against
    # the schema's per path.  All fourteen appear on a `neutron_tof` source
    # and on no other; a constant-wavelength table produces none of them.
    # ------------------------------------------------------------------
    "instrument.source.difc": HelpEntry(
        title="TOF calibration DIFC",
        description=(
            "The linear term of the flight-time relation, `TOF = DIFC·d + DIFA·d² + "
            "TZERO + DIFB/d`. It equals `(m_N/h)(L1 + L2)·2 sin θ_bank`, so it holds "
            "the whole flight path and the bank angle. To leading order d = TOF/DIFC. "
            "No preset plan frees it, because it is a calibration, refined against a "
            "standard. Freeing it beside a free lattice parameter is the time-of-flight "
            "form of the wavelength-cell degeneracy. Free one of the two and hold the "
            "other."
        ),
        unit="µs/Å", default=None,
        typical="740 µs/Å on an 8.7° bank, 5000-13000 µs/Å at 90-150°",
        anchor="theory/peak-positions.html#time-of-flight",
    ),
    "instrument.source.difa": HelpEntry(
        title="TOF calibration DIFA",
        description=(
            "The quadratic term of the flight-time relation. It is small and often "
            "negative, and zero is a legitimate value on a well-behaved bank. Over a "
            "limited d range it imitates a cell scale better than any other term does. "
            "Refining it beside a free lattice parameter opens a flat direction that a "
            "single bank cannot close. Calibrate it on a standard with the certified "
            "cell held."
        ),
        unit="µs/Å²", default="0.0",
        typical="−20 to +2 µs/Å²; 0 on a bank that never needed one",
        anchor="theory/peak-positions.html#time-of-flight",
    ),
    "instrument.source.tzero": HelpEntry(
        title="TOF calibration TZERO",
        description=(
            "The constant offset of the flight-time relation, in microseconds. It is "
            "the emission-time origin of the moderator. It differs from "
            "`instrument.zero_shift`, an offset in degrees 2θ that a bank's table does "
            "not carry. GSAS ZERO, GSAS-II Zero and Mantid TZERO all name this "
            "quantity. The field uses Mantid's name because no one can mistake it for "
            "the angular offset."
        ),
        unit="µs", default="0.0",
        typical="|TZERO| < 100 µs on a calibrated bank",
        anchor="theory/peak-positions.html#time-of-flight",
    ),
    "instrument.source.difb": HelpEntry(
        title="TOF calibration DIFB",
        description=(
            "The 1/d term of the flight-time relation, GSAS-II's `difB`. Neither the "
            "GSAS manual nor Mantid's documented relation carries it, and it is zero in "
            "most projects. It exists so that a reader built to the three-term relation "
            "cannot drop a non-zero value without notice. Dropping one would move every "
            "peak with nothing said."
        ),
        unit="µs·Å", default="0.0",
        typical="0 on almost every bank",
        anchor="theory/peak-positions.html#time-of-flight",
    ),
    "instrument.source.profile_tof.alpha0": HelpEntry(
        title="TOF rise rate α₀",
        description=(
            "The d-independent part of the rate of the leading exponential, α(d) = α₀ + "
            "α₁/d. It describes the rise of the back-to-back pair, which is the "
            "short-flight-time side of the peak. A larger α gives a sharper leading "
            "edge. The shape has amplitude αβ/(α+β), and its width becomes infinite as "
            "either rate goes to zero. A fit therefore refuses an all-zero block. "
            + _TOF_RATE_MOVES_PEAK
        ),
        unit="µs⁻¹", default="0.0",
        typical="0-1 µs⁻¹; often left at 0 with all of α in α₁",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.alpha1": HelpEntry(
        title="TOF rise rate α₁",
        description=(
            "The 1/d term of the rise rate, and usually the whole of it. GSAS-II spells "
            "this one `alpha`. It enters as α₁/d, so the leading edge sharpens toward "
            "short d. That trend is the moderator pulse seen through the flight-time "
            "map. No specimen effect is involved. "
            + _TOF_RATE_MOVES_PEAK
        ),
        unit="Å/µs", default="0.0",
        typical="0.1-2 Å/µs",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.beta0": HelpEntry(
        title="TOF decay rate β₀",
        description=(
            "The d-independent part of the rate of the trailing exponential, β(d) = β₀ "
            "+ β₁/d⁴. Normally β < α, and that makes a time-of-flight peak lean toward "
            "long flight times. The asymmetry comes from the moderator, so it has no "
            "angular analogue in an axial-divergence correction. "
            + _TOF_RATE_MOVES_PEAK
        ),
        unit="µs⁻¹", default="0.0",
        typical="0.01-0.2 µs⁻¹",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.beta1": HelpEntry(
        title="TOF decay rate β₁",
        description=(
            "The 1/d⁴ term of the decay rate. The fourth power confines it to the "
            "short-d end of a bank. On a range that does not reach there, the data "
            "cannot see it. "
            + _TOF_RATE_MOVES_PEAK
        ),
        unit="Å⁴/µs", default="0.0",
        typical="0-0.05 Å⁴/µs",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.sig0": HelpEntry(
        title="TOF Gaussian variance σ₀²",
        description=(
            "The constant term of the Gaussian variance, σ²(d) = σ₀² + σ₁²·d² + σ₂²·d⁴. "
            "It is a variance and is used as written, so do not square a value read "
            "from a `.iparm` file again. It is the flight-time counterpart of Caglioti "
            "W. Like W, it is the width that the bank would show as its own abscissa "
            "goes to zero."
        ),
        unit="µs²", default="0.0",
        typical="0-500 µs²",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.sig1": HelpEntry(
        title="TOF Gaussian variance σ₁²",
        description=(
            "The d² term of the Gaussian variance, and normally the dominant one. Its "
            "square root, √σ₁², reads directly as µs per Å and is a constant Δd/d. The "
            "resolution of a time-of-flight bank improves (√σ₁² falls) as the bank "
            "angle goes back toward 180°."
        ),
        unit="µs²/Å²", default="0.0",
        typical="100-400 µs²/Å² (√σ₁² ≈ 10-20 µs/Å)",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.sig2": HelpEntry(
        title="TOF Gaussian variance σ₂²",
        description=(
            "The d⁴ term of the Gaussian variance, σ²(d) = σ₀² + σ₁²·d² + σ₂²·d⁴. It is "
            "the instrument's share of a variance that grows as d⁴. A calibration may "
            "write it negative, which is legal only while σ²(d) stays positive over the "
            "bank's d range. The `.iparm` reader checks it over the file's `I ITYP` "
            "flight-time window, the range the spectrum was fitted over, and reads such "
            "a value without the floor at zero. Check that your data stay inside that "
            "range."
        ),
        unit="µs²/Å⁴", default="0.0",
        typical="0-50 µs²/Å⁴; a facility file may write a small negative value",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.gam0": HelpEntry(
        title="TOF Lorentzian FWHM γ₀",
        description=(
            "The constant term of the Lorentzian FWHM, γ(d) = γ₀ + γ₁·d + γ₂·d². It is "
            "a FWHM, unlike the σ terms beside it, which are variances. With all three "
            "γ terms at zero the profile is pure Gaussian (GSAS type 1)."
        ),
        unit="µs", default="0.0",
        typical="0-20 µs; 0 on a type-1 bank",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.gam1": HelpEntry(
        title="TOF Lorentzian FWHM γ₁",
        description=(
            "The d term of the Lorentzian FWHM. It is GSAS-II's `X` for a TOF bank. "
            "GSAS-II's letters differ from GSAS's. A FWHM linear in d is a constant "
            "Δd/d. Lorentzian strain-like broadening takes that shape on a bank."
        ),
        unit="µs/Å", default="0.0",
        typical="0-30 µs/Å",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.profile_tof.gam2": HelpEntry(
        title="TOF Lorentzian FWHM γ₂",
        description=(
            "The d² term of the Lorentzian FWHM. It is GSAS-II's `Y` for a TOF bank. It "
            "carries the extra curvature of the Lorentzian width across d that γ₀ and "
            "γ₁ together do not follow."
        ),
        unit="µs/Å²", default="0.0",
        typical="0-5 µs/Å²",
        anchor="reference/instrument.html#time-of-flight-peak-shape",
    ),
    "instrument.source.incident_spectrum.p*": HelpEntry(
        title="Incident-spectrum coefficient",
        description=(
            "One coefficient of the moderator spectrum that a time-of-flight bank's "
            "data still carries. The coefficients are numbered P1, P2, … as in the GSAS "
            "manual (p. 128-129). The source's `incident_spectrum.itype`, read from the "
            "ITYP record of the file, says which function they belong to. Type 1 is a "
            "sum of exponentials of the flight time in milliseconds. Type 2 replaces "
            "its second term with a Maxwellian. Types 3-5 are Chebyshev polynomials. "
            "The units differ from coefficient to coefficient. P1 is an intensity, and "
            "the odd ones inside the exponentials are reciprocal powers of "
            "milliseconds, so the family declares no unit. The coefficients are held by "
            "default. GSAS refined the file's values against a vanadium run, and a "
            "smooth envelope in wavelength is degenerate with an isotropic displacement "
            "parameter."
        ),
        unit=None, default=None,
        typical=(
            "Whatever the instrument-parameter file states. A bank whose reduction "
            "already divided by vanadium declares ITYP 0 and has no coefficients at all"
        ),
        anchor="reference/instrument.html#incident-spectrum",
    ),
    "instrument.background.c*": HelpEntry(
        title="Background coefficient",
        description=(
            "One coefficient of the shifted-Chebyshev background, `y_bkg = Σ c_n "
            "T_n(x)`, with x the fitted 2θ range normalised to [−1, 1]. The model is "
            "linear in these coefficients, so their derivatives are the basis functions "
            "themselves, and you can free them from the first stage. Adding terms until "
            "Rwp stops falling is a poor test. A background flexible enough to imitate "
            "the peaks biases displacement parameters up and scales down while Rwp "
            "improves. Read `FitReport.background` instead."
        ),
        unit=None, default="0.0",
        typical="4-8 terms for a flat laboratory background; c0 is of the "
                "order of the observed background counts",
        anchor="theory/background.html#choosing-the-flexibility",
    ),
    "instrument.background.scale": HelpEntry(
        title="Measured-background scale",
        description=(
            "Multiplies the fixed curve that the `fixed_plus_chebyshev` background "
            "holds, `y_bkg = Σ c_n T_n(x) + s·f(2θ)`. In TOPAS terms, `bkg_file(\"f.xy\", "
            "@, s)` refines s and `bkg_file(\"f.xy\")` holds it at 1. The number is "
            "comparable to TOPAS's digit for digit because it scales the curve as "
            "stored. Free it for a measured blank. A blank is never on the specimen's "
            "scale, because the two scans differ in monitor normalisation and counting "
            "time, and the specimen attenuates the container's own scattering. The "
            "polynomial on top cannot correct this, because it is additive and the "
            "error is multiplicative. Free the scale only against a low-order "
            "polynomial. Expect `HIGH_CORRELATION` against c0 and read it as an "
            "expected report. The refined scale therefore depends on the polynomial "
            "order beside it, so quote that order with it. A curve another program computed for one phase, such as "
            "a DIFFaX faulted-minus-ideal term, scales with that phase. Store "
            "it as c*·D, with c* converting the program's units to counts at phase "
            "scale 1, and tie this scale to the phase scale with `Refinement.tie`. The "
            "stored curve does not follow the zero shift or any other peak-position "
            "correction."
        ),
        unit=None, default="1.0",
        typical="within 20-40 % of 1 for a measured blank; the phase "
                "scale, tied, for a computed curve",
        anchor="theory/background.html#a-measured-background",
    ),
    "instrument.background.air": HelpEntry(
        title="Air-scatter term",
        description=(
            "Scales an additive 1/(2θ) term for the low-angle air-scatter rise. The "
            "P-spline background carries it beside its spline coefficients. It is "
            "absent unless you declare it. The shape is broad, so "
            "freeing it without cause gives the background one more way to imitate a "
            "peak. An absent term has no path, so no plan can free it."
        ),
        unit=None, default="null",
        typical="absent; 1e-3 as a seed where the pattern rises towards low angle",
        anchor="theory/background.html#additive-background-models",
    ),
    "instrument.background.h*": HelpEntry(
        title="Manual background height",
        description=(
            "The height of one point of a manual background, a curve drawn "
            "through points placed on the pattern. The curve passes through every "
            "height: the natural cubic spline by default, or straight lines. The "
            "model is linear in the heights, so their derivatives are exact. A "
            "point is placed as an estimate of the background, and a new one is "
            "refined. Hold one with `Refinement.hold` only where you trust it, "
            "because a held curve above the background lowers the scale and raises "
            "Biso. The report reads each held point against the data "
            "(`BACKGROUND_POINT_ABOVE_DATA`). The esd of a height is rarely a "
            "number to report."
        ),
        unit=None, default="the height placed",
        typical="of the order of the observed background counts at the point",
        anchor="theory/background.html#a-manual-background",
    ),
    "instrument.peak_equations.*.*": HelpEntry(
        title="Instrument peak equation coefficient",
        description=(
            "A coefficient of one of the instrument's peak equations, which act on "
            "every phase's peaks as a function of the angle alone. A `shift` adds "
            "degrees 2θ to the position, such as a calibration curve in `two_theta`. "
            "A `tail_extent` is the signed length m, in degrees 2θ, of a one-sided "
            "exponential truncated at 0.001 that every line is convolved with, read "
            "at the line's drawn 2θ; m < 0 puts the tail below the line, where "
            "transparency and a beam footprint put it, and it moves the line's "
            "centroid by about 0.14·m. A tail cannot sit beside a monochromator box "
            "or under `shape='voigt'`. The equation may call a "
            "table from `Instrument.tables` by name, as in `z*G(two_theta)`. Its unit "
            "is whatever makes "
            "the expression come out in degrees. In a joint fit it is per pattern "
            "unless Declaration.shared names it, like every instrument parameter. No "
            "preset plan frees it, so a stage names `instrument.peak_equations.*` "
            "itself."
        ),
        unit=None, default=None,
        typical="set by the expression; a shift of hundredths of a degree",
        anchor="guides/peak_equation.html#declare-the-equations-and-fit",
    ),
    "instrument.extra_components.*.position": HelpEntry(
        title="Background-peak position",
        description=(
            "The centre, in °2θ, of an explicit Gaussian background term, such as a "
            "diffuse or amorphous hump or a cryostat or sample-container contribution. "
            "On a time-of-flight bank it is a flight time in µs. "
            "It has no default value and no default bounds. It is not a Bragg "
            "position, so only the data "
            "constrain it. Set min and max if you know the fitted range. A declared "
            "term is inert (height 0) until a stage frees it, and nothing "
            "in the package adds one on its own. Freeing position, height and width "
            "together amounts to a reflection with no cell behind it. "
            "`RefinementResult.hump_width_ratios` gives the fitted width in "
            "instrumental widths."
        ),
        unit="deg 2θ", default=None,
        typical="wherever the diffuse feature sits, for example 14.4 on NIST BT-1",
        anchor="theory/background.html#explicit-humps",
    ),
    "instrument.extra_components.*.height": HelpEntry(
        title="Background-peak height",
        description=(
            "The peak intensity of an explicit Gaussian background term, in the "
            "pattern's count units. Its lower bound is 0, the off state. At height 0 "
            "the term is zero everywhere, so a declared peak that no stage frees gives "
            "the same result, bit for bit, as no peak."
        ),
        unit="counts", default="0.0",
        typical="of the order of the hump's rise above the smooth background",
        anchor="theory/background.html#explicit-humps",
    ),
    # One entry for two members, and it has to be: the dot-path carries the
    # list index, never the `kind`, so no glob can tell a hump's width from a
    # peak's. `fwhm` is the only field name the two share (WP-1103).
    "instrument.extra_components.*.fwhm": HelpEntry(
        title="Extra-component width",
        description=(
            "The full width at half maximum, in °2θ, of a declared extra component. The "
            "two kinds treat it differently. A `hump` comes from disorder, so its width "
            "is many times the instrumental resolution, and that breadth makes it a "
            "background term. A fitted width that approaches the resolution is a "
            "reflection being absorbed; `RefinementResult.hump_width_ratios` says how near "
            "it is. A `peak` "
            "stands for a real reflection from something that is not one of your "
            "phases, so a sharp width is the point. No width guard fires for a peak. "
            "Its floor exists only because the profile divides by Γ. Each kind has a "
            "small positive floor, 0.1 for a hump and 0.005 for a peak. The floors come "
            "from the coarsest and the finest scan step that anything can be refined "
            "from. On a time-of-flight bank a hump's width is in µs, so give it: the "
            "default of 5.0 is read there as 5 µs, often narrower than one channel."
        ),
        unit="deg 2θ", default="5.0 for a hump, 0.1 for a peak",
        typical="a hump: several times the instrumental FWHM at that angle, ~6 "
                "on the BT-1 case it was measured on. A peak: the instrumental "
                "FWHM itself, since it is a reflection",
        anchor="theory/background.html#explicit-humps",
    ),
    "instrument.extra_components.*.center": HelpEntry(
        title="Extra-peak centre",
        description=(
            "The apparent centre, in °2θ, of a declared sharp peak that your phases "
            "cannot explain, such as a sample holder diffracting at its own specimen "
            "distance, a mount or an unidentified impurity line. It is the position of "
            "the primary emission line. The zero-point shift, the displacement and "
            "transparency shifts and the axial asymmetry are not applied to it. A "
            "holder sits at its own distance and has its own aberrations, and this "
            "parameter absorbs all of them. For the same reason you cannot read a "
            "d-spacing from it. Unlike a hump's position, it needs finite min and max. "
            "The evaluation window is frozen when the stage starts and is sized from "
            "those bounds. That freezing lets the centre refine without leaving its "
            "window. A declared peak is inert (area 0) until a stage "
            "frees it. Of the presets only `mccusker_structural` frees it, in its "
            "`extra_components` stage. Nothing adds a peak that you did not declare."
        ),
        unit="deg 2θ", default=None,
        typical="where you can see the intruding line, bounded a few tenths "
                "either side",
        anchor="theory/profiles.html#declared-extra-peaks",
    ),
    "instrument.extra_components.*.area": HelpEntry(
        title="Extra-peak area",
        description=(
            "The integrated intensity of a declared sharp peak, in the pattern's count "
            "units times °2θ. It is an area because that is what a reflection intensity "
            "is. The parameter is not called `scale` on purpose. Every `*.scale` path "
            "is force-fixed under Le Bail and Pawley, and a declared peak still has to "
            "refine there. Its lower bound is 0, the off state. At area 0 the term is "
            "zero everywhere, so a declared peak that no stage frees gives the same "
            "result, bit for bit, as no peak. An area that refines to its zero bound "
            "means the data do not see the peak. The centre then reports no esd. That "
            "absence is the evidence that the peak was not needed."
        ),
        unit="counts·deg 2θ", default="0.0",
        typical="the intruding line's integrated counts above the background",
        anchor="theory/profiles.html#declared-extra-peaks",
    ),
    "instrument.extra_components.*.eta": HelpEntry(
        title="Extra-peak mixing",
        description=(
            "The Lorentzian fraction of the pseudo-Voigt of a declared sharp peak. 0 is "
            "a pure Gaussian and 1 is a pure Lorentzian. Both ends are legitimate "
            "values, so the bound is [0, 1] with no floor inside it. The upper bound "
            "also sizes the frozen evaluation window. The half-width at which the "
            "discarded area of the profile stays within tolerance depends steeply on η: "
            "about 1 FWHM at η = 0 and about 16 FWHM at η = 1. If you know the peak is "
            "near-Gaussian, set the maximum of `eta` low and the window shrinks a great "
            "deal."
        ),
        unit=None, default="0.5",
        typical="0.3-0.9 for a lab peak; leave it fixed unless the peak is "
                "strong enough to carry a fourth parameter",
        anchor="theory/profiles.html#declared-extra-peaks",
    ),
    # -- phase -------------------------------------------------------
    "phases.*.cell.a": _CELL_LENGTH,
    "phases.*.cell.b": _CELL_LENGTH,
    "phases.*.cell.c": _CELL_LENGTH,
    "phases.*.cell.alpha": _CELL_ANGLE,
    "phases.*.cell.beta": _CELL_ANGLE,
    "phases.*.cell.gamma": _CELL_ANGLE,
    # the stored form's own family (``schemas.modulation.Q_GLOB``): spelled
    # out, since the skill's vocabulary walk reads help keys as literals
    "phases.*.modulation.vectors.*.q*": HelpEntry(
        title="Modulation vector component",
        description=(
            "`qx`, `qy` or `qz` of the modulation vector q: the value itself, in units "
            "of a*, b* or c* of the phase's conventional cell. It places every satellite "
            "H + m·q as the cell places the main reflections, so a cell stage refines "
            "it. The line Phase.modulation declares says which components are free, "
            "which follow another (`qy` = `qx` on (α,α,0)) and which are exact (`qx` = "
            "1/2 on (1/2,0,γ)); only a free one can be set or refined. Two limits on its "
            "esd: it holds for the minimum the fit found, and another start can end "
            "in another minimum at an equal Rwp, so refit from starts either side; "
            "and the satellites take the phase's own peak width, so where they are "
            "broader than the main reflections the esd leaves that misfit out."
        ),
        unit=None, default=None,
        typical="between 0 and 1",
        anchor="theory/peak-positions.html#a-refined-modulation-vector",
    ),
    # the parent cell's edges are cell lengths and angles too: ``phases.*.cell.a``
    # claims them on purpose, since fnmatch's ``*`` spans the dots
    # (``phases.0.parent_cell.cell.a``), and ``tests/test_help.py`` pins that
    "phases.*.parent_cell.strain.*": HelpEntry(
        title="Strain",
        description=(
            "Strain the parent forbids; seed it off zero."
        ),
        unit=None, default="0.0",
        typical="1e-4 to 1e-2",
        anchor="theory/peak-positions.html#a-child-s-cell-through-its-parent",
    ),
    "phases.*.scale": HelpEntry(
        title="Phase scale",
        description=(
            "The multiplier on this phase's calculated intensity. It is the only route "
            "by which the phase reaches the pattern. Quantitative phase analysis is "
            "computed from it through the Hill-Howard ZMV relation, so it carries the "
            "weight fractions. A scale that refines onto its lower bound means the data "
            "do not see the phase. The fit still reports convergence while the cell of "
            "the phase drifts unconstrained, and `PHASE_UNCONSTRAINED` names that case."
        ),
        unit=None, default="1.0",
        typical="positive, spanning several orders of magnitude between phases",
        anchor="theory/corrections.html#quantitative-phase-analysis-and-microabsorption",
    ),
    "phases.*.extinction": HelpEntry(
        title="Primary extinction",
        description=(
            "The Sabine primary-extinction coefficient, a squared mosaic-block size. A "
            "powder has no secondary extinction. It attenuates the strong low-angle "
            "reflections of a well-crystallised specimen. No plan frees it until "
            "`phase.extinction = 0.0` declares it. Declare it where those reflections "
            "stay calculated above observed. At 0 there is no correction, yet the "
            "pattern responds, so a plan needs no seed to free it."
        ),
        unit="µm²", default="0.0",
        typical="0 for a ground powder; 0.1 to 100 (blocks of 0.3 to 10 µm) "
                "where a strong reflection loses a visible share",
        anchor="theory/corrections.html#primary-extinction",
    ),
    "phases.*.lor_size": HelpEntry(
        title="Lorentzian size broadening",
        description=(
            "The specimen's 1/cosθ contribution to the Lorentzian FWHM. It is Scherrer "
            "broadening from finite crystallite size, and it adds to the instrumental "
            "X. Calibrate the instrument on a standard and hold U, V, W, X and Y. Then "
            "refine this parameter with its three companions, `lor_strain`, "
            "`gauss_size` and `gauss_strain`. The default upper bound is derived from "
            "the fitted 2θ range, since a line cannot be wider than the interval it was "
            "measured over. No default bound limits the crystallite size itself. "
            "`BOUND_HIT` reports the range bound if reached. Setting max to any finite "
            "value is your own claim and switches that default off. The size the width "
            "implies is in `RefinementResult.microstructure`, in Å. On a time-of-flight bank the same parameter holds K/L "
            "in Å⁻¹, because a white beam has no single wavelength to turn a size into "
            "an angle, and a bank fit stores that unit, `1/A`, on the parameter. A "
            "non-zero size stored in `deg` is refused on a bank, and one stored in "
            "`1/A` on a scan, each naming the conversion K/L = (π/180)·value/λ."
        ),
        unit="deg 2θ", default="0.0",
        typical="0-0.3 deg; 0.1 deg is roughly a 100 nm domain at Cu Kα",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.lor_strain": HelpEntry(
        title="Lorentzian strain broadening",
        description=(
            "The specimen's tanθ contribution to the Lorentzian FWHM. It is isotropic "
            "microstrain broadening, and it adds to the instrumental Y. Declaring a "
            "Stephens anisotropic strain block locks this parameter, because the "
            "isotropic direction of that block equals it. The default upper bound is "
            "derived from the fitted 2θ range, since a line cannot be wider than the "
            "interval it was measured over. It sits two orders of magnitude above any "
            "specimen, and `BOUND_HIT` reports it if reached. Setting max to any finite "
            "value, however large, is your own claim and switches that default off. The "
            "Δd/d the width implies is in `RefinementResult.microstructure`."
        ),
        unit="deg 2θ", default="0.0",
        typical="0-0.3 deg",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.gauss_size": HelpEntry(
        title="Gaussian size broadening",
        description=(
            "The specimen's 1/cos²θ contribution to the Gaussian variance. Gaussian "
            "variances add, so it stacks on the instrumental U and W and does not "
            "replace them. Most specimens are better described by the Lorentzian pair. "
            "Free this parameter when the peak shape is measurably more Gaussian than "
            "the standard's. It has the same default range bound as `lor_size`, "
            "squared. This parameter is a variance, so the limit on the width it "
            "contributes applies to its square root. On a time-of-flight bank it holds "
            "(K/L)² in Å⁻², the square of `lor_size`'s unit there, stored as `1/A^2`; "
            "a non-zero value stored in the other arm's unit is refused, as for "
            "`lor_size`."
        ),
        unit="deg² 2θ", default="0.0",
        typical="0-0.05 deg²",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.gauss_strain": HelpEntry(
        title="Gaussian strain broadening",
        description=(
            "The specimen's tan²θ contribution to the Gaussian variance, stacking on "
            "the instrumental U. Freeing it while U is also free fits one quantity "
            "twice, and the guard reports the correlation. It has the same default "
            "upper bound as `lor_strain`, squared. This parameter is a variance, so the "
            "limit on the width it contributes applies to its square root."
        ),
        unit="deg² 2θ", default="0.0",
        typical="0-0.05 deg²",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.magnetic_lor_size": HelpEntry(
        title="Magnetic Lorentzian size broadening",
        description=(
            "Extra 1/cosθ Lorentzian FWHM applied to the magnetic part of this phase's "
            "intensity and to nothing else. The magnetic peaks can therefore be broader "
            "than the nuclear ones. It is Scherrer broadening with the magnetic "
            "coherence length in place of the crystallite size. Antiphase and "
            "domain-wall boundaries, an incompletely grown order parameter near the "
            "Néel temperature and disorder that couples to the exchange all cut the "
            "magnetic coherence below the structural one. Zero is off. Refine it after "
            "the moment's own stage is done. The moment keeps refining beside it (issue "
            "#609) and enters that stage at the value step 1 left it rather than cold. Both lower the "
            "calculated peak height, so freed together from a cold start they trade "
            "against each other. A width whose esd exceeds its value can still be "
            "correlated with the moment. A plan that fits the moment with the widths "
            "held and then with them free has fitted it twice, and "
            "`RefinementResult.magnetic_width_rungs` holds both fits. Compare the "
            "lowest magnetic line's shape under each; if the shape does not decide, "
            "quote both moments, with the difference as a systematic. The "
            "width is identifiable only where the magnetic-to-nuclear intensity ratio "
            "differs across reflections. A k ≠ 0 structure with magnetic-only "
            "satellites measures it. A k = 0 collinear structure usually cannot, and "
            "the width then comes back with an esd larger than its value. "
            "`MAGNETIC_WIDTH_UNMEASURED` names that case. The parameter exists only on "
            "a phase that declares `magnetic_symmetry`. It is held fixed wherever no "
            "magnetic component is drawn, which means an X-ray pattern and Le Bail or "
            "Pawley."
        ),
        unit="deg 2θ", default="0.0",
        typical="0-0.3 deg; 0.1 deg is roughly a 100 nm magnetic domain at 2.4 Å",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.magnetic_lor_strain": HelpEntry(
        title="Magnetic Lorentzian strain broadening",
        description=(
            "Extra tanθ Lorentzian FWHM applied to the magnetic part of this phase's "
            "intensity alone. It is the strain partner of `magnetic_lor_size`, and a "
            "magnetic order parameter that varies across the specimen produces it. Zero "
            "is off. The same turn-on order applies: refine the moment first, then this "
            "term, then both. The same identifiability limits apply too. It is "
            "measurable only where some reflection is more magnetic than another. On a "
            "real k ≠ 0 dataset this term can carry the effect in place of the size "
            "term. The `magnetic_width` plan therefore frees both and lets the report "
            "say which was measured. The parameter exists only on a phase that declares "
            "`magnetic_symmetry`. It is held fixed on an X-ray pattern and under Le "
            "Bail or Pawley."
        ),
        unit="deg 2θ", default="0.0",
        typical="0-0.3 deg",
        anchor="theory/microstructure.html#isotropic-size-and-strain",
    ),
    "phases.*.preferred_orientation.r": HelpEntry(
        title="March-Dollase coefficient",
        description=(
            "The March-Dollase coefficient for preferred orientation along the declared "
            "hkl axis. At r = 1 there is no correction. Whether a value above or below "
            "1 means platy or needle-like crystallites flips between reflection and "
            "transmission geometry, so read r against the mount and not from the number "
            "alone. In a joint fit it is per pattern, because each pattern has its own "
            "mount, unless Declaration.shared names it. The March factor divides by r, "
            "so r = 0 is a pole. The default lower "
            "bound of 1e-6 keeps r off it, and there is no default upper bound. "
            "In a cubic phase the fit does not feel a small step away from r = 1, "
            "so a refinement that starts there stays there. Fit once from each side of 1, "
            "first from the `march_coefficient` the report's `texture` gives for the axis if "
            "it gives one. Where the two fits are about as good, the data do not fix r's side."
        ),
        unit=None, default="1.0",
        typical="0.6-1.4; a value outside 0.5-2 describes a texture few powder "
                "mounts produce",
        anchor="theory/corrections.html#preferred-orientation-march-dollase",
    ),
    "phases.*.peak_equations.*.*": HelpEntry(
        title="Peak equation coefficient",
        description=(
            "A coefficient of one of the phase's peak equations, named in its "
            "`coefficients` and read by its expression. The equation adds a term to "
            "each reflection's Lorentzian or Gaussian width or to its position, or "
            "multiplies its intensity, as its `target` says. Its unit is whatever "
            "makes the expression come out in the target's unit: degrees 2θ for a "
            "width or a shift, deg² for `gauss_fwhm_squared`, and none for an "
            "intensity factor. An expression may read `wavelength`, the emission "
            "line's λ in Å, so a size term written as `y*wavelength/cos(theta)` is "
            "one coefficient, in degrees per Å, at every wavelength. It may call a "
            "table from `Phase.tables` by name, as in `w*W(d)`. No preset plan "
            "frees it, so a stage names "
            "`phases.*.peak_equations.*` itself. A coefficient that is very small in "
            "its own unit refines better rescaled near 1, by writing its factor into "
            "the expression."
        ),
        unit=None, default=None,
        typical="set by the expression; a Lorentzian tanθ coefficient near "
                "lor_strain's",
        anchor="guides/peak_equation.html#declare-the-equations-and-fit",
    ),
    "phases.*.texture.*": HelpEntry(
        title="Texture coefficient",
        description=(
            "One coefficient `C_l^n` of the spherical-harmonics preferred-orientation "
            "correction, named `c<l>_<n>` after GSAS-II's C(l,n). With every "
            "coefficient at 0 there is no correction. The Laue class decides which "
            "coefficients exist. In a joint fit they are per pattern, because each "
            "pattern has its own mount, unless Declaration.shared names them. "
            "The texture index J = 1 + Σ C²/(2l+1) summarises their "
            "size, and J = 1 is a random powder. A Bragg-Brentano coefficient is "
            "GSAS-II's multiplied by `P_l(0)`, because rietx measures the sample angle "
            "from the plate normal. In -3m1 the metric makes hkl and `khl` coincide "
            "although they are inequivalent. A term of opposite sign on that pair is "
            "then measured only through their |F|² difference, and its esd says so."
        ),
        unit=None, default="0.0",
        typical="|C| under 1 at l = 2 for a lightly textured mount; several "
                "for a strongly platy one",
        anchor="theory/corrections.html#preferred-orientation-spherical-harmonics",
    ),
    "phases.*.atoms.*.x": _ATOM_COORD,
    "phases.*.atoms.*.y": _ATOM_COORD,
    "phases.*.atoms.*.z": _ATOM_COORD,
    "phases.*.atoms.*.dof.*": HelpEntry(
        title="Atom position shift",
        description=(
            "One direction in which an atom on its Wyckoff site is free to move. "
            "GSAS-II and FullProf refine x, y and z under constraints that hold an atom "
            "on its special position. rietx refines only the directions that the site "
            "symmetry leaves free, so the site symmetry holds exactly. The coordinates "
            "x, y and z are tied to these directions. Each value is a step from where "
            "the fit began, so it reads 0 again after a fit: quote the tied `x`, `y` "
            "or `z` row, which carries the coordinate and its own esd. "
            "A site with no free direction produces no `dof` entry, and "
            "its coordinates are locked. Free these parameters with "
            "`phases.*.atoms.*.dof.*`. In a polar space group, `Phase.floating_origin = "
            "\"hold\"` holds, for each direction in which the origin floats, the first "
            "atom shift along it that moves the origin, and the row says so. "
            "`\"centroid\"` holds nothing and restrains a data-weighted centroid of the "
            "sites instead, so every shift keeps an esd."
        ),
        unit=None, default=None,
        typical="0 to 1, in the same units as the coordinate it drives",
        anchor="theory/parameterisation.html#site-symmetry-degrees-of-freedom",
    ),
    "phases.*.rigid_bodies.*.origin.x": _BODY_ORIGIN,
    "phases.*.rigid_bodies.*.origin.y": _BODY_ORIGIN,
    "phases.*.rigid_bodies.*.origin.z": _BODY_ORIGIN,
    "phases.*.rigid_bodies.*.origin.dof.*": HelpEntry(
        title="Rigid-body origin shift",
        description=(
            "One direction in which a rigid body's origin is free to move, as for an "
            "atom on its site. The body translates as one, and the coordinates of every "
            "member atom follow. Each value is a step from where the fit began, as for "
            "an atom's position shift."
        ),
        unit=None, default=None,
        typical="a few hundredths, in the units of the coordinate it drives",
        anchor="theory/parameterisation.html#rigid-bodies",
    ),
    "phases.*.rigid_bodies.*.rotation.*": HelpEntry(
        title="Rigid-body rotation step",
        description=(
            "One component of the rotation vector, in radians, that turns a rigid body "
            "about its origin from the orientation it had at the start of the fit. The "
            "three components together give the rotation Exp(δω), applied to the stored "
            "orientation. All three are zero at the start of every fit. When the fit is "
            "written back, the rotation is composed into the body's stored quaternion. "
            "Each component is bounded to ±π."
        ),
        unit=None, default=None,
        typical="under 0.5 rad from a sensible start",
        anchor="theory/parameterisation.html#rigid-bodies",
    ),
    "phases.*.rigid_bodies.*.torsions.*.twist": HelpEntry(
        title="Rigid-body torsion step",
        description=(
            "The turn, in degrees, of a body's declared moving atoms about the line "
            "through its two axis atoms, measured from the stored angle of the torsion. "
            "A dihedral a–axis[0]–axis[1]–d whose d end is a moved atom changes by the "
            "same amount. One whose a end is moved changes by minus that amount. The "
            "value is zero at the start of every fit. At every stage's commit it is "
            "added into the stored angle of the torsion, wrapped into (−180, 180]."
        ),
        unit=None, default=None,
        typical="a few degrees to a few tens of degrees from a sensible start",
        anchor="theory/parameterisation.html#rigid-bodies",
    ),
    "phases.*.rigid_bodies.*.zmatrix.*.r": HelpEntry(
        title="Z-matrix bond length",
        description=(
            "The distance, in Å, at which one line of a rigid body's Z-matrix places "
            "its atom from the line it names first. Refined as the length itself, not "
            "a step, and moves only the atoms the line reaches. Kept above zero."
        ),
        unit=None, default=None,
        typical="within a few hundredths of an Å of the template",
        anchor="theory/parameterisation.html#z-matrix-bodies",
    ),
    "phases.*.rigid_bodies.*.zmatrix.*.angle": HelpEntry(
        title="Z-matrix bond angle",
        description=(
            "The angle, in degrees, between a Z-matrix line's atom and the second "
            "line it names, seen from the first. Refined as the angle itself and "
            "kept inside (0, 180), short of both ends."
        ),
        unit=None, default=None,
        typical="within a few degrees of the template",
        anchor="theory/parameterisation.html#z-matrix-bodies",
    ),
    "phases.*.rigid_bodies.*.zmatrix.*.dihedral": HelpEntry(
        title="Z-matrix dihedral angle",
        description=(
            "The dihedral angle, in degrees, of a Z-matrix line's atom about the bond "
            "from its first to its second named line, measured from the third. "
            "Refined as the angle itself; unbounded, it is wrapped into (−180, 180] "
            "at every stage's commit."
        ),
        unit=None, default=None,
        typical="a few degrees to a few tens of degrees from the template",
        anchor="theory/parameterisation.html#z-matrix-bodies",
    ),
    "phases.*.distortion_modes.modes.*.amplitude": HelpEntry(
        title="Distortion-mode amplitude",
        description=(
            "The amplitude, in Å, of one symmetry-adapted displacive mode of a child "
            "stated as its parent plus a distortion (the phase's `distortion_modes` record, "
            "built by "
            "`displacive_statement`). The atoms the mode moves sit at their base "
            "positions plus the sum of amplitude times mode vector over all modes, so the "
            "amplitude is absolute and those atoms have no coordinate parameters of their "
            "own. Unit: AMPLIMODES's, the mode normalised over a primitive cell of the "
            "child in the parent metric before any strain. The sign of the driving mode is a "
            "domain label; relative signs inside a basis are measured (Perez-Mato et al. "
            "2010, § 7). A block of amplitudes outside the identity irrep is not freed "
            "at the parent, since its gradient there is exactly zero or has not been shown to choose "
            "the sign reliably: start from the statement's seed."
        ),
        unit="Å", default=None,
        typical="0 to about 1.5 Å for an octahedral tilt",
        anchor="theory/parameterisation.html#distortion-mode-amplitudes",
    ),
    "phases.*.atoms.*.occ": HelpEntry(
        title="Site occupancy",
        description=(
            "The fraction of the site occupied by this species. It is close to "
            "degenerate with the displacement parameter of the site, because both "
            "reduce the scattered intensity. X-rays have little power to separate the "
            "two. Refine one or the other unless the data reach high Q. Constrain "
            "occupancies that must sum to 1 with a user tie. The default lower bound "
            "is 0, and there is no default upper bound. A refined value above 1 raises "
            "`OCCUPANCY_ABOVE_ONE`."
        ),
        unit=None, default="1.0",
        typical="0 to 1; above 1 when a mixed site declared as its lighter species "
                "refines site scattering",
        anchor="theory/intensities.html#the-structure-factor",
    ),
    "phases.*.atoms.*.biso": HelpEntry(
        title="Isotropic displacement parameter",
        description=(
            "The isotropic B of the atom, related to the mean-square displacement by B "
            "= 8π²·Uiso. It damps intensity as exp(−B·sin²θ/λ²), so the high-angle data "
            "determine it, and a too-flexible background biases it first. A negative B "
            "is unphysical. A refined B above about 5 Å² for a heavy atom usually "
            "points to an absorption or background error and not to a real "
            "displacement. There is no default bound. A negative B reports "
            "`BISO_NEGATIVE`, and one past the melting estimate of the phase reports "
            "`BISO_UNUSUALLY_LARGE`. A stage holds B where the fitted range cannot "
            "separate it from the scale of the phase (`SCALE_B_INSEPARABLE`). Give the "
            "parameter a min or max to bound it yourself."
        ),
        unit="Å²", default="0.5",
        typical="0.2-2 Å² for an inorganic framework at room temperature",
        anchor="theory/intensities.html#debye-waller-factors-and-adp-representations",
    ),
    "phases.*.atoms.*.u11": _ATOM_ANISO_U,
    "phases.*.atoms.*.u22": _ATOM_ANISO_U,
    "phases.*.atoms.*.u33": _ATOM_ANISO_U,
    "phases.*.atoms.*.u12": _ATOM_ANISO_U,
    "phases.*.atoms.*.u13": _ATOM_ANISO_U,
    "phases.*.atoms.*.u23": _ATOM_ANISO_U,
    "phases.*.atoms.*.adp.*": HelpEntry(
        title="Anisotropic displacement parameter",
        description=(
            "One allowed component of the anisotropic displacement tensor on this "
            "Wyckoff site. Unlike an atom's position shift, it is absolute. The tensor "
            "is the sum of the refined values times basis tensors that the site "
            "symmetry allows, so the site symmetry holds exactly. Positive-definiteness "
            "couples all six components, so it cannot be a bound. A tensor that loses "
            "it raises `ADP_NOT_POSITIVE_DEFINITE`, because the Debye-Waller factor "
            "then diverges at high Q. Free these parameters with "
            "`phases.*.atoms.*.adp.*`, alongside the `biso` pattern that every "
            "displacement stage carries. The tensor is opt-in per atom. "
            "`Structure.from_cif(path, aniso=True)` keeps a file's `U^ij`. "
            "`atom.aniso = AnisoU.isotropic(uiso, phase.cell)` declares one at the "
            "isotropic value, with Uiso = B/8π². The tensor replaces `biso`, so the "
            "assignment raises while `atom.biso.vary` is True. A powder "
            "pattern seldom determines six components per site. A declaration is worth "
            "trying on a site that scatters strongly for the radiation used, with data "
            "to high Q. Keep it only if the tensor stays positive-definite and each "
            "diagonal component's esd is small against its value."
        ),
        unit="Å²", default=None,
        typical="0.005-0.05 Å²",
        anchor="theory/intensities.html#debye-waller-factors-and-adp-representations",
    ),
    "phases.*.atoms.*.moment.crystalaxis_*": HelpEntry(
        title="Magnetic moment component",
        description=(
            "One crystal-axis component of this site's magnetic moment, in the magCIF "
            "`_atom_site_moment.crystalaxis_*` convention. The basis is right-handed, "
            "with unit vectors along the cell axes. On hexagonal axes the moment (1, 1, "
            "0) is therefore 1 μB and not √2 μB. rietx derives these three components. "
            "The moment enters the fit as `phases.*.atoms.*.moment.dof*`, a modulus and "
            "the angles that the site symmetry leaves free, and the components are "
            "written back from those at the end of a stage. They carry no esd. The esd "
            "of the magnitude is on the modulus entry."
        ),
        unit="μ_B", default=None,
        typical="1-5 μB for a 3d ion, up to 10 μB for a rare earth",
        anchor="theory/intensities.html#the-magnetic-structure-factor",
    ),
    "phases.*.atoms.*.moment.dof*": HelpEntry(
        title="Magnetic moment parameter",
        description=(
            "`dof0` is the modulus of the moment in μB. A fit measures it, and it "
            "carries the esd. Any further entries are angles in radians inside the "
            "subspace that the magnetic symmetry of the site allows. There is one angle "
            "on a two-dimensional subspace and two on a three-dimensional one. A powder "
            "average determines |m| and, on a uniaxial structure, the angle to the "
            "unique axis. It determines no more. The directions it cannot determine are "
            "held and named in `StageResult.held`, and they are not returned as small "
            "numbers. Where the unique axis is not the pole of the frame (rhombohedral "
            "axes, about [111]), the fit first turns the moment about that axis. That "
            "changes the reported direction. The axis and the turn are recorded in "
            "`StageResult.moment_flat_axes` and `StageResult.moment_turned`. Seeding "
            "the modulus at exactly zero is refused, because the magnetic structure "
            "factor squared is proportional to m² and the derivative is zero there."
        ),
        unit=None, default=None,
        typical=(
            "1-5 μB for the modulus. The angles are unbounded while a stage solves. "
            "They are reported with μ ≥ 0, the polar angle in [0, π] and the azimuth in "
            "(−π, π]"
        ),
        anchor="theory/parameterisation.html#moment-degrees-of-freedom",
    ),
    "phases.*.microstrain.s*": _STEPHENS_S,
    "phases.*.microstrain.dof.*": HelpEntry(
        title="Stephens strain parameter",
        description=(
            "One allowed direction of the Laue-permitted `S_HKL` subspace, derived from "
            "the space-group operators. These are the quantities that refine, and the "
            "fifteen `s` coefficients are tied to them. Seed an all-zero block onto the "
            "isotropic limit with `Stage.strain_seed`, because at S = 0 the square root "
            "in the width has unbounded slope. Positivity of σ²(M) couples all fifteen "
            "coefficients as a cone, so it cannot be a bound on each coefficient. The "
            "default Levenberg-Marquardt solver holds it as a linear inequality, one row "
            "per fitted reflection, in a joint fit too. It holds a block only from a start "
            "inside the cone, so a stage that frees a block starting outside first moves "
            "it onto the isotropic ray, recorded in `StageResult.strain_start_moved`. "
            "Under `solver=\"trf\"`, which moves and holds nothing, or for a block no "
            "stage frees, `STEPHENS_STRAIN_NOT_POSITIVE` reports a block outside the cone "
            "instead. Read "
            "that flag as 'these coefficients are not quotable, and the fit leaned on the "
            "clamp'. It is no evidence of anisotropy. The solver and the flag both read "
            "the fitted reflections only: between them σ² can still go negative, so the "
            "coefficients carried to other hkl, as a strain-surface render does, can "
            "leave the cone with no warning."
        ),
        unit=None, default=None,
        typical="the isotropic seed is ε²·[M²] for a strain ε of 1e-4 to 1e-3",
        anchor="theory/microstructure.html#the-positivity-cone-the-seed-and-the-guard",
    ),
    # A caller's own parameter, outside the model tree (WP-1981).
    "vars.*": HelpEntry(
        title="Named variable",
        description=(
            "A parameter of your own, declared with `Refinement.add_variable` and "
            "addressed as `vars.<name>`. It corresponds to the `prm` of TOPAS. Model "
            "parameters follow it through ties, so a constraint can name a shared "
            "quantity and need not pick one parameter as the master. The diffraction "
            "model reads no variable directly. A variable reaches the pattern only "
            "through the parameters tied to it. Its unit and bounds are the ones it was "
            "declared with. Declared with the bounds of the parameter it replaces, it "
            "gives the same answer. Declared without them, it can go where that "
            "parameter could not."
        ),
        unit=None, default=None,
        typical="the range of the parameters it drives",
        anchor="guides/tie.html#tie-to-a-quantity-of-your-own",
    ),
}


@dataclass(frozen=True)
class OptIn:
    """An opt-in correction whose parameters exist only once it is declared.

    ``owner`` is the glob of the object that carries the declaration, and each
    of ``families`` is a :data:`PARAMETER_HELP` key under it.  ``declaration``
    is the code a user runs, in the spelling the help entries use;
    ``tests/test_help.py`` executes it against a model that lacks the
    correction and checks that every family then has a row.  ``geometry``
    and ``source`` are the only ``Geometry.kind`` and ``Source.kind`` the
    schema accepts the declaration on, where it refuses the others.
    """

    name: str
    owner: str
    families: tuple[str, ...]
    declaration: str
    geometry: str | None = None
    source: str | None = None


#: The opt-in corrections, for answering an unknown path with the declaration
#: that would create it rather than with the nearest real path (WP-2087).
#: On a phase without extinction, ``phases.0.extinction`` was answered with
#: ``phases.0.lor_strain``.  ``tests/test_help.py`` crosses this list with
#: the families a model declaring nothing lacks, both ways, so a new opt-in
#: correction adds a row here or a reason there.
OPT_IN: tuple[OptIn, ...] = (
    OptIn("extinction", "phases.*", ("phases.*.extinction",),
          "phase.extinction = 0.0"),
    OptIn("March-Dollase preferred orientation", "phases.*",
          ("phases.*.preferred_orientation.r",),
          # the axis is the crystallites' habit, so it prints as a placeholder
          "phase.preferred_orientation = PreferredOrientation(axis=(h, k, l))"),
    OptIn("spherical-harmonics texture", "phases.*", ("phases.*.texture.*",),
          "phase.texture = SphericalHarmonicTexture(order=4)"),
    OptIn("Stephens anisotropic strain", "phases.*",
          ("phases.*.microstrain.s*", "phases.*.microstrain.dof.*"),
          "phase.microstrain = StephensStrain.isotropic(1000, phase.cell)"),
    # the tensor replaces biso, and the assignment raises while biso is free
    OptIn("an anisotropic displacement tensor", "phases.*.atoms.*",
          (*(f"phases.*.atoms.*.u{ij}" for ij in ("11", "22", "33", "12", "13", "23")),
           "phases.*.atoms.*.adp.*"),
          "atom.biso.vary = False; atom.aniso = AnisoU.isotropic("
          "atom.biso.value / (8 * math.pi**2), phase.cell)"),
    OptIn("monochromator box", "instrument.profile",
          ("instrument.profile.box_a", "instrument.profile.box_b"),
          "instrument.profile.box_a = Parameter(value=0.1); "
          "instrument.profile.box_b = Parameter(value=0.0)"),
    OptIn("Suortti surface roughness", "instrument.geometry",
          ("instrument.geometry.surface_roughness.a",
           "instrument.geometry.surface_roughness.b"),
          "instrument.geometry.surface_roughness = RoughnessSuortti()",
          geometry="bragg_brentano", source="xray_cw"),
    OptIn("Pitschke surface roughness", "instrument.geometry",
          ("instrument.geometry.surface_roughness.c",
           "instrument.geometry.surface_roughness.tau"),
          "instrument.geometry.surface_roughness = RoughnessPitschke()",
          geometry="bragg_brentano", source="xray_cw"),
)


def family_matches(path: str, glob: str) -> bool:
    """Whether ``glob``, a :data:`PARAMETER_HELP` key, names ``path`` at its depth.

    :func:`fnmatch.fnmatchcase` alone lets ``*`` cross dots, so
    ``phases.*.extinction`` would claim ``phases.0.atoms.O2.extinction``.
    """
    return path.count(".") == glob.count(".") and fnmatchcase(path, glob)


def undeclared_opt_in(path: str, known, instrument=None) -> tuple[OptIn, str] | None:
    """The opt-in correction an unknown ``path`` belongs to, and its owner's path.

    ``None`` unless the owner exists among the ``known`` paths and declares
    none of the correction's families.  A declared correction answers a typo
    in one of its own paths with the nearest real path, as any other path
    does, and so does an owner the model lacks (``phases.7`` on one phase).
    A row the schema accepts on one geometry or source only answers when
    ``instrument`` is given and is of that kind, since a path cannot say
    which geometry it is on.  A joint fit's ``pattern.N.`` prefix is carried
    onto the owner, and a shared row is read bare.
    """
    parts = path.split(".")
    scope = ""
    if len(parts) > 2 and parts[0] == "pattern" and parts[1].isdigit():
        scope, parts = f"pattern.{parts[1]}.", parts[2:]
    bare = ".".join(parts)
    known = {k[len(scope):] if scope and k.startswith(scope) else k for k in known}
    for row in OPT_IN:
        if not any(family_matches(bare, f) for f in row.families):
            continue
        if row.geometry is not None and (
                instrument is None or instrument.geometry.kind != row.geometry):
            return None
        if row.source is not None and (
                instrument is None or instrument.source.kind != row.source):
            return None
        owner = ".".join(parts[:row.owner.count(".") + 1])
        if not any(k.startswith(owner + ".") for k in known):
            return None
        tails = [owner + f[len(row.owner):] for f in row.families]
        if any(family_matches(k, t) for k in known for t in tails):
            return None
        return row, scope + owner
    return None


# ----------------------------------------------------------------------
# Named arms
#
# Each is keyed by a member of a closed vocabulary the package already owns,
# and `tests/test_help.py` crosses the keys against that vocabulary in both
# directions.  Entries carry no `unit` or `default`: these name states and
# settings, not measured quantities, except where a setting has a schema
# default, which is pinned like a parameter's.
# ----------------------------------------------------------------------

#: One entry per ``schemas.indexing.PeakFlag`` member.  A flag says what is
#: known about a fitted line; whether the line is still evidence for a lattice
#: is ``PEAK_UNUSABLE_FLAGS``, which the peaks route serves beside the
#: vocabulary rather than leaving a client to re-derive.
PEAK_FLAG_HELP: dict[str, HelpEntry] = {
    "position_unmeasured": HelpEntry(
        title="Position never determined",
        label="no position",
        description=(
            "The fit gave this line's position an uncertainty of 180° or more, the "
            "whole span of a 2θ axis. That is no position at all, and any window built "
            "from it matches whatever it is compared with. The line stays in the list "
            "so a report can say why it went. It is excluded from everything that "
            "matches positions."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "ghost_kbeta": HelpEntry(
        title="Kβ line of a stronger reflection",
        label="Kβ ghost",
        description=(
            "The line sits where the Kβ partner of a stronger reflection would be, and "
            "several other strong reflections carry a partner at the same intensity "
            "ratio. That agreement is the evidence. A single line at a predicted "
            "position is a coincidence and is not flagged. The line is excluded and "
            "Rachinger stripping is not applied, because stripping redistributes the "
            "counting noise and biases what is left. The line is unusable as evidence "
            "of a lattice."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "ghost_tungsten": HelpEntry(
        title="Tungsten L line from the tube",
        label="W ghost",
        description=(
            "The line sits at a tungsten L emission position, which an aged tube with a "
            "contaminated anode produces. Such lines are flagged jointly, as Kβ lines "
            "are, and excluded for the same reasons. The line is unusable."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "excluded": HelpEntry(
        title="Removed by hand",
        label="excluded",
        description=(
            "Someone removed this line by hand. It stays in the list so a report can "
            "say the line was seen and dropped. It is not offered as evidence."
        ),
    ),
    "fit_failed": HelpEntry(
        title="Group fit did not converge",
        label="fit failed",
        description=(
            "The fit over this line's group of peaks did not converge. The position and "
            "σ on the row are the starting values from peak detection, so they measure "
            "nothing. The line is unusable."
        ),
    ),
    "sigma_assumed": HelpEntry(
        title="Position uncertainty assumed",
        label="σ assumed",
        description=(
            "The position uncertainty was supplied and not measured. This happens to a "
            "list read from a publication or from another program. The line is still "
            "evidence, and its σ says how good it is, so it stays usable. Treat the "
            "precision as unknown and do not quote it."
        ),
    ),
    "unresolved_shoulder": HelpEntry(
        title="Never separated from its neighbour",
        label="shoulder",
        description=(
            "The component was kept in a group where it never moved half a FWHM away "
            "from its neighbour. It is weaker evidence than a resolved line but still "
            "evidence, so it stays usable."
        ),
    ),
    "position_at_bound": HelpEntry(
        title="Position refined to its limit",
        label="at bound",
        description=(
            "The fitted position reached the limit on how far it could move from its "
            "starting value. The reported position is the limit itself, and the fit did "
            "not find a minimum there. The component may not be a line of its own. A "
            "shoulder on the axial-divergence tail of a much stronger line ends here "
            "too, because the peak shape does not carry all of that tail. That tail is "
            "on the low-2θ side below 90° and the high-2θ side above it. On a list "
            "detection picked, one also flagged `axial_tail` is flagged "
            "`tail_shoulder`, and stays usable."
        ),
    ),
    "asymmetry_unmodelled": HelpEntry(
        title="Asymmetry the peak shape cannot fit",
        label="asymmetric",
        description=(
            "The residual over this line is asymmetric beyond what the fitted peak "
            "shape allows, so the position is biased towards the tail. Axial divergence "
            "at low 2θ is the usual cause."
        ),
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "not_separable": HelpEntry(
        title="Improves the fit as a shape only",
        label="not separable",
        description=(
            "The component improves the fit of its group, but the fit without it cannot "
            "be ruled out, so there is no evidence of a distinct reflection. It stays "
            "in the model because removing it would bias the position of the line it "
            "sits on. It is never offered to an indexing engine."
        ),
    ),
    "background_extrapolated": HelpEntry(
        title="Standing on extrapolated background",
        label="bkg extrapolated",
        description=(
            "The line's prominence is measured against a background level that was "
            "extrapolated and not observed. The intensity is real but may not belong to "
            "a line. The line stays usable, so you can weigh the evidence yourself."
        ),
        anchor="theory/background.html#model-free-estimation",
    ),
    "axial_tail": HelpEntry(
        title="Possibly a stronger line's axial tail",
        label="axial tail",
        description=(
            "A weak component lies within 3.5 fitted FWHM (`PEAK_AXIAL_TAIL_MAX_FWHM`) "
            "of a stronger component in its group, on the side that axial divergence "
            "points to. That side is low 2θ below 90° and high 2θ above it. The screen "
            "looks on one side only, because nothing else in a powder pattern flips "
            "sign at 90°. The line stays usable, since a real line can coincide with a "
            "tail; on a list detection picked, one that also sits on its position "
            "bound is flagged `tail_shoulder`, and stays usable too."
        ),
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "kalpha2_residual": HelpEntry(
        title="Sitting on a modelled Kα2 maximum",
        label="Kα2 residual",
        description=(
            "The component sits at the Kα2 position of a stronger component in its "
            "group. The position is predicted from the declared doublet splitting as "
            "δ(2θ) = 2·(λ₂/λ₁ − 1)·tanθ and is not found by a distance threshold. It is "
            "the residual of a doublet that the model already carries. The line stays "
            "usable, since a real line can coincide with it."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "unnamed_neighbour": HelpEntry(
        title="An unnamed component shares this window",
        label="unnamed neighbour",
        description=(
            "You named the components in this window, and peak detection found another "
            "that you did not name. Its intensity went into the components you fitted, "
            "so their positions are biased towards it. Reduced χ² is the only other "
            "sign. The line stays usable, because naming a subset is a legitimate "
            "request and the esd inflation by the square root of reduced χ² already "
            "carries the cost. Name the neighbour too, or narrow the range, if the "
            "position matters. On a strong line the component can be that line's own "
            "tail, which the peak shape does not follow."
        ),
    ),
    "no_intensity": HelpEntry(
        title="Refined to zero intensity",
        label="no intensity",
        description=(
            "The component reached its zero-intensity bound, or its fitted intensity is "
            "smaller than its own esd. It contributes nothing measurable to the window, "
            "and its position cannot be identified, because a peak reaches the data "
            "only through intensity times profile. The line is unusable. Unlike the "
            "flags that leave a line usable, there is no judgement left to make."
        ),
    ),
    "duplicate_line": HelpEntry(
        title="Line another group already fitted",
        label="duplicate",
        description=(
            "This component sits on a line that a neighbouring group fitted with a "
            "better-measured component, so it is one physical peak fitted twice. The "
            "copy stays in the list because it let its own group's window fit. It is "
            "unusable, because a list that offers one line twice gives a second line "
            "that no candidate cell explains."
        ),
    ),
    "weak_line": HelpEntry(
        title="Below the false-discovery bar",
        label="weak",
        description=(
            "The component's fitted intensity over its esd is below the bar set by the "
            "pattern's own false-discovery rate (Benjamini-Hochberg at q = 0.01, "
            "`PEAK_FDR_Q`, over the pattern's resolution elements). The list cannot "
            "tell such a line from noise at the rate it promises for every other line. "
            "It stays usable, because on real laboratory data many such lines are weak "
            "reflections that the true cell indexes. The flag is evidence to weigh and "
            "is no verdict. A search is never driven by it, though: the line is scored "
            "like any usable one, but an accepted cell need not index it. A line you "
            "placed by hand is never tested."
        ),
    ),
    "unresolved_split": HelpEntry(
        title="Split the data cannot resolve",
        label="split",
        description=(
            "This component sits closer to a comparable neighbour in its group than two "
            "lines of the fitted shape can and still show a dip between them. The data "
            "tell the pair apart only through the peak shape, so the pair is reported "
            "as one line. That line is the stronger component, with its position "
            "uncertainty widened to reach this one. This component stays in the list "
            "and is unusable."
        ),
    ),
    "width_capped": HelpEntry(
        title="Width ran into its bound",
        label="too wide",
        description=(
            "The fit tried to make this group broader than the limit of five times the "
            "pattern's own width law at that angle (`PEAK_WIDTH_BOUND_FACTORS`). It is "
            "a hump, such as background that the envelope did not follow, and is not a "
            "line of the phase that set the width law. It stays in the list and is "
            "unusable."
        ),
    ),
    "tail_shoulder": HelpEntry(
        title="A shoulder on a stronger line's tail, at its position bound",
        label="tail shoulder",
        description=(
            "The component carries both `axial_tail` and `position_at_bound`. It is a weak "
            "shoulder on the axial-divergence tail side of a much stronger component in its "
            "group, and the fit pushed it from detection's seed to its position bound. On "
            "three laboratory instruments (the IUCr CPD round robin, SRM 660c, SRM "
            "1976a) every such component sat below the stronger line's own reflection; "
            "untested on synchrotron or dense low-symmetry patterns. That is a finding "
            "on those patterns, not a property of the two flags: in a synthetic sweep "
            "the rule also flagged 16 of 112 real weak lines 0.6-1.0 FWHM below a strong "
            "one (S/L = 0.03). The flag reports it and the line stays usable; exclude it "
            "by appending `excluded` to its `flags` if you judge it a tail. Detection judges it on "
            "a list it picked; a position you named is never flagged."
        ),
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
}

#: One entry per value of :attr:`~rietx.schemas.indexing.ObservedPeak.origin`
#: (WP-1209).  Provenance, not a judgement — the schema's own words — and the
#: GUI draws a chip for the two that mean a person acted, so each carries a
#: ``label``.
PEAK_ORIGIN_HELP: dict[str, HelpEntry] = {
    "fitted": HelpEntry(
        title="Found by peak detection",
        label="fitted",
        description=(
            "Peak detection found a maximum or a shoulder here and the group fit kept "
            "it. Nobody has touched the line. Its position, width and area come from "
            "the fit, and so do its flags."
        ),
    ),
    "manual": HelpEntry(
        title="Placed by a person",
        label="added by you",
        description=(
            "Someone added this line from the plot or by typing a 2θ. Its position was "
            "still fitted, within the group it landed in. A person decided that a line "
            "exists here, so the peak picker's own screens never remove it."
        ),
    ),
    "edited": HelpEntry(
        title="Moved by a person",
        label="moved by you",
        description=(
            "Peak detection proposed this line, and a person dragged it or typed a new "
            "2θ. The group was refitted from the new starting position. The position "
            "shown comes from the refit and can differ from where you put the line."
        ),
    ),
}

#: One entry per way the GUI's candidate table relates one indexing candidate
#: to another reported row (WP-2240): ``same_cell``, the GUI's own reading of
#: two rows printing one cell, and each value of
#: :attr:`~rietx.schemas.indexing.SupercellCheck.relation`.  The table writes
#: the mark and the row it names (``≡ #1``, ``2× #1``, ``⊇ #1``), and its
#: popover gives that row's one-line summary with this entry's manual link,
#: where the explanation lives (the maintainer, 2026-11-23).
_CELL_RELATIONS = "reference/indexing-evidence.html#relations-between-candidates"

CELL_RELATION_HELP: dict[str, HelpEntry] = {
    "same_cell": HelpEntry(
        title="Same cell as another candidate",
        description=(
            "Written ≡ #k. This row prints candidate k's cell under another "
            "lattice label."
        ),
        anchor=_CELL_RELATIONS,
    ),
    "sublattice": HelpEntry(
        title="Supercell of another candidate",
        description=(
            "Written N× #k. One primitive cell of this lattice holds N of "
            "candidate k's, with N from 2 to 4."
        ),
        anchor=_CELL_RELATIONS,
    ),
    "containment": HelpEntry(
        title="Indexes every line another candidate does",
        description=(
            "Written ⊇ #k. This cell indexes every observed line candidate k "
            "indexes, and predicts more lines."
        ),
        anchor=_CELL_RELATIONS,
    ),
}

#: One entry per member of :data:`~rietx.schemas.indexing.IndexCaveat`, the
#: reasons a candidate's grade falls short (WP-2249).  ``label`` is the words
#: the GUI's Judge step prints in a list, where the name would read as code
#: ("figures of merit disagree" for ``fom_panel_disagrees``); the words are
#: the design prototype's.  Whether a caveat refutes or caps is
#: :data:`~rietx.schemas.indexing.INDEX_REFUTING_CAVEATS`'s to say, and the
#: rule each is written by is the manual's table, so the descriptions name
#: no threshold.
_CONFIDENCE_GATE = "reference/indexing.html#the-confidence-gate"

#: What the grade ``medium`` says, in the manual's words.  No entry is about
#: the grade itself, so two that a reader of one meets carry it: the caveat
#: of a cell some engine missed, and the run no fit tested.
_MEDIUM_MEANS = (
    "`medium` means that nothing has been found against the cell so far. Several "
    "cells can be `medium`, and the true one may not be listed."
)

INDEXING_CAVEAT_HELP: dict[str, HelpEntry] = {
    "engines_disagree": HelpEntry(
        title="Engines disagree",
        label="engines disagree",
        description=(
            "Some engine that ran did not find this lattice. It caps the grade. A cell "
            "only one engine found grades low whatever its caveats. That is a label on a "
            "listed cell, not evidence against it. " + _MEDIUM_MEANS
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "geometric_ambiguity": HelpEntry(
        title="Another cell fits as well",
        label="another cell fits as well",
        description=(
            "The candidate has an ambiguity partner, a different cell that indexes "
            "the same lines. It refutes the candidate."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "ambiguity_unchecked": HelpEntry(
        title="Not checked for another cell",
        label="not checked for another cell that fits",
        description=(
            "Nobody looked for a different cell that indexes the same lines: the "
            "candidate was outside the checked set, or the run stopped or the check "
            "refused the cell first. It caps the grade, since an unasked question is "
            "not evidence against the cell."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "fom_panel_disagrees": HelpEntry(
        title="Figures of merit disagree",
        label="figures of merit disagree",
        description=(
            "The figures of merit put different candidates first. It is written on "
            "every candidate of the run, so it says nothing about one cell. It caps "
            "the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "fom_panel_reduced": HelpEntry(
        title="Too few lines for the usual figures",
        label="too few lines for the usual figures",
        description=(
            "The peak list is too short for M₂₀ and F_N, so the panel ranks without "
            "them. It caps the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "position_precision_low": HelpEntry(
        title="Line positions too coarse",
        label="line positions too coarse",
        description=(
            "The fitted line positions are too imprecise to tell close cells apart. The "
            "run's PEAK_POSITION_PRECISION message gives the number. It caps the grade, "
            "since coarse lines are not evidence against a cell."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "not_validated": HelpEntry(
        title="Not checked by a whole-pattern fit",
        label="not checked by a whole-pattern fit",
        description=(
            "No whole-profile fit was run on this candidate: no pattern was "
            "supplied, or the candidate was outside the checked set or the time "
            "ran out first. It caps the grade, since an unasked question is not "
            "evidence against the cell."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "validation_failed": HelpEntry(
        title="Whole-pattern check failed",
        label="whole-pattern check failed",
        description=(
            "The whole-profile fit on this candidate ran and diverged. It refutes "
            "the candidate."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "validation_raised": HelpEntry(
        title="Whole-pattern check stopped with an error",
        label="whole-pattern check stopped with an error",
        description=(
            "The whole-profile fit on this candidate raised an error, so nothing was "
            "measured. It caps the grade. An error on every candidate points at what the "
            "fits share, the pattern, `two_theta_limits` and the instrument, not at "
            "the cells."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "predicted_but_absent": HelpEntry(
        title="Predicts lines the data lack",
        label="predicts lines the data lack",
        description=(
            "Among the first lines, this lattice predicts reflections that no "
            "extinction could remove, where the pattern has nothing. It caps the "
            "grade, since a correct cell's weak reflections can fall below "
            "detection."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "indexed_fraction_low": HelpEntry(
        title="Explains too little intensity",
        label="explains too little intensity",
        description=(
            "The share of the observed intensity this cell indexes is below the "
            "gate's bar, or could not be measured and the share of lines is below "
            "it, or neither share could be measured. It refutes the candidate."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "indexed_lines_low": HelpEntry(
        title="Explains too few lines",
        label="explains too few lines",
        description=(
            "The cell indexes enough of the intensity but too few of the lines, as a "
            "sub-cell missing a superstructure would. It caps the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "search_incomplete": HelpEntry(
        title="Search stopped early",
        label="search stopped early",
        description=(
            "The candidate's own crystal system was not searched to completion. It "
            "caps the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "shift_allowance_assumed": HelpEntry(
        title="Zero shift not measured",
        label="zero shift not measured",
        description=(
            "The zero shift was not measured, so the matching window was widened by "
            "an assumed allowance, and a cell found inside it may have absorbed the "
            "shift. It caps the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "bravais_ambiguous": HelpEntry(
        title="Lattice symmetry unclear",
        label="lattice symmetry unclear",
        description=(
            "The lattice-symmetry methods disagree, or call the lattice ambiguous, or "
            "could form no opinion. It caps the grade."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "volume_too_small": HelpEntry(
        title="Cell under 15 Å³",
        label="cell under 15 Å³",
        description=(
            "The cell volume is below 15 Å³, the floor every search keeps unless the "
            "caller lowers it. Check the wavelength, which scales every volume by its "
            "cube. A lower `min_volume` does not remove it. It caps the grade at medium."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "volume_too_large": HelpEntry(
        title="Predicts many more peaks than observed",
        label="predicts many more peaks than observed",
        description=(
            "The cell volume is over 1.5 times Smith's (1977) estimate for its crystal "
            "system, so the cell predicts many more lines than the pattern shows down "
            "to the 20th observed line, or the last on a shorter list. The search "
            "stops at the same bound, so check "
            "any `max_volume` you declared, and whether weak lines are missing from the "
            "peak list. It caps the grade at medium, since a true cell exceeds the bound when "
            "fewer than about half its lines were picked."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
    "supercell_refuted": HelpEntry(
        title="A smaller cell explains it",
        label="a smaller cell explains it",
        description=(
            "A supercell check on this candidate found that a smaller cell indexes "
            "the same lines. It refutes the candidate."
        ),
        anchor=_CONFIDENCE_GATE,
    ),
}

#: The words for each registered indexing engine (WP-2249), as the design
#: prototype writes them: (title, label).  The description is the registry's
#: own, projected by :func:`indexing_engine_help`, so it is written once.
_ENGINE_WORDS: dict[str, tuple[str, str]] = {
    "dichotomy": ("Dichotomy", "dichotomy"),
    "svd": ("SVD", "SVD"),
    "trial_error": ("Trial and error", "trial and error"),
}


def indexing_engine_help() -> dict[str, HelpEntry]:
    """The registered indexing engines as help entries (WP-2249).

    The description is :func:`~rietx.indexing.engines.engine_descriptions`
    projected, as :func:`plan_help` projects ``PLAN_INFO``: capitalised and
    closed with a full stop, and otherwise the registry's sentence.  The
    title and the label are authored, since the registry carries only the
    name.  ``tests/test_help.py`` holds :data:`_ENGINE_WORDS` equal to the
    registry both ways.
    """
    from .indexing.engines import engine_descriptions

    described = engine_descriptions()
    # every registered engine gets an entry, so one added through the public
    # ``register_engine`` at run time still reaches the corpus, under its name
    return {
        name: HelpEntry(
            title=_ENGINE_WORDS.get(name, (name, name))[0],
            label=_ENGINE_WORDS.get(name, (name, name))[1],
            description=_sentence(described[name]),
            anchor="reference/indexing.html#three-engines-and-why-the-default-is-all-of-them",
        )
        for name in sorted(described)
    }


def _sentence(fragment: str) -> str:
    """A registry fragment as a sentence: first letter up, a full stop at the end."""
    text = fragment.strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")


#: One entry per diagnostic code the package raises: what the code means and
#: why it fires, written once per code and never once per finding (WP-1985).
#: A :class:`~rietx.schemas.common.Diagnostic` carries the observation and the
#: action for its own case, and reads this entry as its ``explanation``.
#: ``tests/test_help.py`` holds the keys equal to the codes the source tree
#: raises, read by ``docs/reference_pages.diagnostic_index``.  A ``PEAK_*``
#: code is about the peak *list*, where a ``PeakFlag`` is a fact about one
#: line; several are the list-level summary of a flag.
DIAGNOSTIC_HELP: dict[str, HelpEntry] = {
    "ABSORPTION_ESTIMATE_UNAVAILABLE": HelpEntry(
        title="No absorption correction was applied",
        description=(
            "You gave a specimen radius or thickness, but the package could not estimate "
            "the absorption from it. The fit ran with no absorption correction. A flat "
            "plate in transmission still had the factor for its illuminated volume, "
            "which grows as the plate tilts and needs no thickness. Absorption trades against the scale and the displacement parameters, so "
            "they carry its error. Supply the absorption product yourself, measured or "
            "computed by hand for this specimen."
        ),
    ),
    "ABSORPTION_MU_R_OUT_OF_RANGE": HelpEntry(
        title="Capillary absorption is beyond the fitted range",
        description=(
            "The estimated absorption of the capillary lies beyond the range of the "
            "published fit used to correct it. The correction is then an extrapolation, "
            "so its size is unreliable. Absorption trades against the displacement "
            "parameters, so they carry the error. A more dilute specimen, a narrower "
            "capillary or a shorter wavelength brings the value back into range."
        ),
    ),
    "ADP_NOT_POSITIVE_DEFINITE": HelpEntry(
        title="An anisotropic displacement tensor is not an ellipsoid",
        description=(
            "A refined anisotropic displacement tensor has a negative eigenvalue, so it "
            "does not describe an ellipsoid. The Debye-Waller factor then grows without "
            "limit at high angle. The data usually do not support that many displacement "
            "parameters on the site. Return the site to an isotropic value, or check its "
            "occupancy and species, before you quote the tensor."
        ),
    ),
    "ATOM_LABELS_RENAMED": HelpEntry(
        title="Atom label renamed on reading",
        description=(
            "Each atom of a phase needs its own label, because restraints, rigid "
            "bodies, a series and an edit find an atom by its label. A label is "
            "also one segment of a parameter path, so it holds only ASCII letters, "
            "digits and _, and at least one of them is not a digit. The file "
            "broke one of these rules. GSAS-II, GSAS and FullProf name an atom "
            "by its number, TOPAS writes a mixed site as two sites with one "
            "name, and Jana allows a repeat, so their files may hold one. A CIF may not, but nothing "
            "else in it named the label. Of a repeated label, the first atom "
            "keeps it, the second takes the suffix _2 and the third _3. A label "
            "that cannot be a segment has each other character replaced by _ "
            "(O(1) becomes O_1_; a space or a non-ASCII letter becomes _ too), "
            "and a digits-only label takes its element in front (3 on an iron "
            "site becomes Fe3). A history saved by an earlier release is read the same "
            "way. No position, occupancy or displacement changes."
        ),
    ),
    "BACKGROUND_ORDER_AT_CAP": HelpEntry(
        title="Background order stopped at its limit",
        description=(
            "The scan for the Chebyshev order reached its largest allowed order. The "
            "residual in the peak-free channels was still serially correlated, so the "
            "data did not choose the order. Raising the limit does not help, because a "
            "peak-shape misfit leaks into those channels at every order. Check whether "
            "the background absorbs peak intensity, or switch to the penalised spline "
            "background."
        ),
    ),
    "BACKGROUND_POINT_ABOVE_DATA": HelpEntry(
        title="A held point of the manual background sits above the data",
        description=(
            "A point of the manual background was held at the height it was placed "
            "at, and the data around it read below the fitted curve. The reading is "
            "the mean of (obs − calc)/σ over the channels around the point, in "
            "standard errors of that mean. A placed point is an estimate, and in "
            "the troughs between broad peaks it still holds peak tails. A held "
            "curve above the background takes intensity from the peaks, so the "
            "scale comes out low and the displacement parameters high, while Rwp "
            "can still look reasonable. Calculated peak tails wider than the "
            "data's read the same way under a correct point, so look at the "
            "difference curve between the peaks before moving a point. Refine the "
            "named heights, or move the points down to the background. The check "
            "sees only the points. A curve wrong between them shows in the "
            "difference curve."
        ),
        anchor="theory/background.html#a-manual-background",
    ),
    "BACKGROUND_POINTS_HELD": HelpEntry(
        title="Heights of the manual background held where they were placed",
        description=(
            "The fit held some heights of the manual background at the values "
            "they were placed at, and the message names each one's 2θ and its "
            "reading against the data, in standard errors. The "
            "background-absorption screen measures how well the refined background "
            "terms could imitate a peak, so it cannot see a held height, and it "
            "left these out. A held point is an estimate. "
            "`BACKGROUND_POINT_ABOVE_DATA` reads each one against the data and "
            "fires where the curve sits above it."
        ),
        anchor="theory/background.html#a-manual-background",
    ),
    "BACKGROUND_SMOOTHING_AT_FLEXIBLE_END": HelpEntry(
        title="Baseline smoothing stopped at its most flexible setting",
        description=(
            "The scan for the arPLS baseline's smoothing strength tried every "
            "candidate from stiff to flexible. None left the peak-free channels "
            "with a serially uncorrelated residual, so the data did not choose the "
            "strength, and the most flexible candidate was returned. Hold that "
            "baseline fixed only knowing it is the grid's end, not a choice. The "
            "alternatives are a strength of your own, a co-refined background, or a "
            "measured blank."
        ),
    ),
    "BANK_LEAVE_ONE_OUT": HelpEntry(
        title="Leave-one-out shift",
        description=(
            "You asked for `leave_one_out=True`: each pattern was dropped in turn "
            "and the rest refitted from the joint answer. The message gives each "
            "shared parameter's shift in units of its joint esd. A shift of "
            "several esds names the pattern the joint answer compromises with. "
            "Each refit is capped, and one that stops short of converging reads "
            "no shift (no value). `cancel` stops it."
        ),
    ),
    "BANK_MISFIT_ABOVE_OTHERS": HelpEntry(
        title="One bank's misfit stands above the others",
        description=(
            "One pattern's reduced χ² is well above the other banks' median: its "
            "misfit is systematic. It pulls the shared scale, ADPs and occupancies "
            "by its share of the Bragg weight, printed with its share of the excess "
            "χ², and each shared column by its Fisher share (BANK_WEIGHT_SHARES). "
            "A sharper or better-counted bank "
            "shows a larger reduced χ² legitimately, so this says where to look, "
            "not that the bank is wrong. Crop its window, free its profile or "
            "background, add a missing phase or term (an impurity, a "
            "sample-environment line, a magnetic phase), or drop it. A smaller "
            "weight still biases the answer. Measured on ISIS (WISH, POLARIS, HRPD) and LANSCE NPDF banks fitted "
            "by rietx; on J-PARC SuperHRPD's published fits it fires on the 172° "
            "bank with no known truth. Untested beyond these."
        ),
    ),
    "BANK_REFERENCE_NOT_HIGHEST_ANGLE": HelpEntry(
        title="Low-angle reference",
        description=(
            "The DIFC held to fix the cell's scale is not the highest-angle bank's, "
            "which is free. A sample-position error moves a backscattering bank "
            "least, so the cell now carries the held bank's position error. Hold "
            "the highest-angle bank's DIFC and free the others'."
        ),
    ),
    "BANK_SIGMA_SUSPECT": HelpEntry(
        title="Bank esds suspect",
        description=(
            "Away from the reflections, the bank's channel-to-channel scatter is "
            "not the esd column it was read with. A joint fit weights each point "
            "by 1/σ², so if the scatter is counting noise this bank carries the "
            "wrong share of the weight against the others. The message prints the "
            "lag-2 and lag-3 readings: a reading that grows with lag is unmodelled "
            "signal between the reflections, not σ, so model the extra lines first. "
            "Otherwise check how σ was propagated through reduction before you "
            "quote the joint esds. Measured on ISIS (HRPD, WISH, POLARIS), SNS "
            "(POWGEN) and LANSCE (NPDF) banks fitted by rietx; J-PARC SuperHRPD "
            "and POLARIS read on the authors' published fits."
        ),
    ),
    "BANK_WEIGHT_SHARES": HelpEntry(
        title="Bank weight shares",
        description=(
            "Per pattern: the share of points, of χ², of Bragg weight (the pull on "
            "scale, displacement parameters and occupancies) and, for each shared "
            "parameter, of its Fisher information. A bank's χ² share follows its "
            "point count, not what it measures."
        ),
    ),
    "BISO_NEGATIVE": HelpEntry(
        title="A displacement parameter is negative",
        description=(
            "An isotropic displacement parameter is below zero, refined or as it was "
            "given. A value within an esd or two of zero says only that B is small. "
            "Further below, no real vibration does that, because the Debye-Waller factor would grow with angle instead of "
            "falling. The parameter is absorbing something else. A loss of low-angle "
            "intensity does this, and three corrections for it are opt-in: surface "
            "roughness on a Bragg-Brentano plate (`geometry.surface_roughness = "
            "RoughnessSuortti()`), absorption in a capillary (`geometry.mu_r` or "
            "`geometry.capillary_radius_mm`) and "
            "extinction (`phase.extinction = 0.0`). A wrong species or occupancy, or a "
            "background that bends at high angle, does it too. Correct that cause, or "
            "hold the parameter at a physical value."
        ),
    ),
    "BISO_UNUSUALLY_LARGE": HelpEntry(
        title="A displacement parameter is implausibly large",
        description=(
            "A refined isotropic displacement parameter exceeds the amplitude at which a "
            "solid with this cell would melt. That usually points at the model. A wrong "
            "species or occupancy, or a background that has taken high-angle intensity, "
            "can inflate it. So can absorption in a flat plate of finite thickness, "
            "which depresses high-angle intensity until `geometry.mu_t` or "
            "`geometry.thickness_mm` declares it. A "
            "mobile site, such as a "
            "cavity cation, can be genuinely this large. Check the model before you read "
            "the value as motion."
        ),
    ),
    "BOUND_HIT": HelpEntry(
        title="A parameter finished on a limit",
        description=(
            "The refined value finished on a lower or upper limit, and the fit would "
            "have taken it further. The number is the limit, so it is not a "
            "measurement. The limit is yours, one the package set for the stage, or "
            "one a tied parameter hands to its source. If you know it holds, keep it: "
            "the fit disagrees with it, so look for a tie, a correlated parameter or a "
            "wrong model that drives the value there. If it was a guess or a default, "
            "widen it and refit. A refit without the limit shows how far the value "
            "would go."
        ),
    ),
    "BRINDLEY_OUTSIDE_REGIME": HelpEntry(
        title="Particle absorption correction out of range",
        description=(
            "A phase absorbs too strongly for the Brindley correction. The correction is "
            "derived for fine to medium powders. Outside that range the corrected "
            "fractions can sit further from the truth than the uncorrected ones, while "
            "looking more authoritative. Grind the sample finer or use a shorter "
            "wavelength. Otherwise quote the uncorrected fractions and name "
            "microabsorption as a systematic error of unknown size."
        ),
    ),
    "BRML_ABSORBER_ENGAGED": HelpEntry(
        title="An automatic absorber was in the beam",
        description=(
            "The instrument inserted an absorber over some points. The stored "
            "intensities already include the correction, so the reader left them alone. "
            "It did carry the factor into the esds, because the counted quantity is the "
            "intensity before the correction. Nothing needs fixing, but those points "
            "rest on fewer counts than their height suggests."
        ),
    ),
    "CAPILLARY_OFFSET_UNAVAILABLE": HelpEntry(
        title="Capillary offset aberrations are held at zero",
        description=(
            "The capillary geometry has no goniometer radius, so the specimen-offset "
            "aberrations cannot be modelled and are held at zero. Zero here is an "
            "assumption and not a measurement. An unmodelled offset moves every axis of "
            "the cell by the same fraction. A ratio of axes can look accurate while the "
            "axes are not. On a calibrated synchrotron the cost is small. Give the "
            "radius if you know it."
        ),
    ),
    "CELL_DEGENERATE_PROBE": HelpEntry(
        title="The search tried a cell with no volume",
        description=(
            "During the cell search the optimiser tried trial cells with zero or "
            "negative volume. Each trial was rejected and answered with a large "
            "residual, so none entered the reported values. It happens when the data "
            "barely determine a cell stage. The reported values are unaffected. Many "
            "such trials suggest that the data barely constrain the cell."
        ),
    ),
    "CELL_RUNAWAY": HelpEntry(
        title="A cell parameter ran away during the fit",
        description=(
            "A free cell parameter left its safety window around the starting cell while "
            "the solver worked. It is usually degenerate with another free cell or "
            "parameter. The phase's cell was put back to its value at the start of the "
            "stage and held while the stage solved again, so the value is not a "
            "measurement. When this happens in the final stage, that cell and the "
            "parameters tied to it carry no esd. Fix one phase's cell, hold the other "
            "phase, or free the cell in a stage of its own. For a phase the data cannot "
            "see, PHASE_UNCONSTRAINED reports this instead."
        ),
    ),
    "CHILD_GROUP_UNNAMED": HelpEntry(
        title="Child cell group has no standard symbol",
        description=(
            "No Hermann-Mauguin symbol generates the group of the magnetic supercell in "
            "this cell choice. The phase carries its symmetry operations directly, under "
            "a bracketed label that names the closest group type. The statement is "
            "complete. The leading symbol of the label generates a different group, so "
            "check the cell transform before you compare it with a published symbol."
        ),
    ),
    "CHILD_VARY_RESET": HelpEntry(
        title="A stated child's free rows come back held",
        description=(
            "`displacive_statement` derives some of the child's rows: the six cell "
            "parameters when the cell is stated through the parent (`Phase.parent_cell`), "
            "and the coordinates of every atom a distortion mode moves. A derived row is "
            "not refined directly, so a `vary` flag the child carried on it (the GSAS and "
            "GSAS-II importers set every refined cell parameter free) is reset. The "
            "message names each reset row and what now refines it, only where something "
            "does: `phases.*.cell.*` frees the parent's cell edges, a strain is freed only "
            "by naming `phases.*.parent_cell.strain.*`, and the mode amplitudes move the "
            "atoms. A row nothing carries, such as an angle or a coordinate the child's "
            "group fixes, is named as fixed by the group. "
            "`DisplaciveStatement.held` lists the same pairs."
        ),
    ),
    "CIF_ADP_SYMMETRY_PROJECTED": HelpEntry(
        title="Anisotropic displacement moved onto its symmetry-allowed form",
        description=(
            "The file prints a site's anisotropic displacement parameters (`U^ij`) "
            "to fewer decimals than the symmetry relation between them needs, such "
            "as U12 = U11/2 on a hexagonal three-fold axis. The printed values then "
            "sit slightly off the form the site symmetry allows. The reader moved "
            "the tensor to the nearest allowed one within half a unit in the last "
            "printed digit of each component. The message names the sites and the "
            "components moved, and the change is no larger than the rounding in the "
            "file. A larger disagreement, or one that needs a component the file "
            "prints as zero, is left as written and refused when the parameter "
            "table is built."
        ),
    ),
    "CIF_ANISO_COLLAPSED": HelpEntry(
        title="Anisotropic displacement read as isotropic",
        description=(
            "The file carries anisotropic displacement parameters (`U^ij`) for some "
            "sites, and the reader keeps only each site's equivalent isotropic value "
            "unless asked, because reading a file must not change which parameters a "
            "refinement plan frees. The message counts the sites. Nothing is wrong "
            "for a refinement of the isotropic model. An ellipsoid figure of the "
            "structure draws these sites as spheres. Read the file again with "
            "aniso=True to keep the tensors."
        ),
    ),
    "CIF_CELL_ANGLE_CORRECTED": HelpEntry(
        title="Lattice angle set to its symmetry value",
        description=(
            "The file stores an angle that its space group fixes, and the stored value "
            "differs slightly from the fixed one. The reader used the exact value, "
            "because a cell that contradicts its symmetry cannot be refined. The "
            "deviation may be real. If it is, the symmetry is lower than the symbol "
            "claims, and the phase needs a space group that leaves this angle free."
        ),
    ),
    "CIF_CELL_FILLED_FROM_SYMMETRY": HelpEntry(
        title="Missing cell parameter taken from the space group",
        description=(
            "The file leaves out a cell length or angle, or writes it as ? or a "
            "full stop, and its space group "
            "determines it, such as b of a tetragonal cell or the 120° angle of a "
            "hexagonal one. The reader worked the value out from the numbers the "
            "file does state. The message names each missing item, its value and "
            "the space group. The value is right if the space group and the stated "
            "numbers are. Compare the cell with the source of the file, because the "
            "missing number would have been a check on both. A length or angle that "
            "symmetry leaves free is never filled in, and such a file is refused."
        ),
    ),
    "CIF_OCCUPANCY_AVERAGED": HelpEntry(
        title="Modulated site read at its average occupancy",
        description=(
            "In a modulated structure a site may exist over a part of the "
            "modulation period only, such as half of it. Its average occupancy "
            "cannot be above that fraction. The file lists a larger one, which is "
            "the occupancy inside that part. The structure built here is the "
            "average, so the site was read at the listed occupancy times the "
            "fraction. The message gives both numbers. The density and the weight "
            "fraction depend on this, so compare the composition with the file's "
            "formula."
        ),
    ),
    "CIF_CELL_TIE_CORRECTED": HelpEntry(
        title="Tied cell parameter set to its source",
        description=(
            "The space group makes one cell parameter equal to another, such as b "
            "and c to a on a cubic cell, or beta and gamma to alpha on rhombohedral "
            "axes. The file stores the two with slightly different values. They "
            "agree within the digits the file prints, so the reader used the source "
            "value for both. A refinement builds the tied parameter from its source "
            "anyway. A larger disagreement is left as written and the refinement "
            "refuses it. If the difference is real, the symmetry is lower than the "
            "symbol claims, and the phase needs a space group that leaves the "
            "parameter free. A cell stated through its parent structure is read the same "
            "way, against the symmetry operations the file lists, and there the larger "
            "disagreement is refused when the file is read."
        ),
    ),
    "CIF_EMPTY_BLOCK_SKIPPED": HelpEntry(
        title="Data blocks that state nothing were skipped",
        description=(
            "The file holds more than one data block, and the structure was read "
            "from the only one with atom sites. Every other block has no tags, or "
            "only _audit_ tags, which record how the file was made and state no "
            "cell, site or symmetry, such as an empty block a writer puts "
            "ahead of the structure. The message names each "
            "block skipped. Nothing is to be done. A file with two blocks holding "
            "atom sites, or one beside a block stating anything else, is refused, "
            "naming the blocks."
        ),
    ),
    "CIF_MAGNETIC_CENTERING_ASSUMED": HelpEntry(
        title="Magnetic centring loop missing",
        description=(
            "The file lists no magnetic centring translations, so the group is read as "
            "its operation list with no centring. A forgotten anti-centring (a "
            "translation combined with time reversal) would make this a different and "
            "smaller magnetic group. The moments would then refine under the wrong "
            "symmetry. Add the centring loop if the group has one."
        ),
    ),
    "CIF_MAGNETIC_MAGNITUDE_ESD_NOT_STORED": HelpEntry(
        title="Moment uncertainty not carried",
        description=(
            "The file gives a standard uncertainty for the size of a moment. A structure "
            "has no field for it, so the reader does not store it. The uncertainty "
            "belongs to the fit that produced it. A refinement of this structure reports "
            "its own with the magnetic results and writes it back to this item when it "
            "exports a CIF."
        ),
    ),
    "CIF_MAGNETIC_MOMENT_ON_ALLOWED": HelpEntry(
        title="Moment moved onto its symmetry-allowed form",
        description=(
            "The file prints a moment with fewer decimals than the symmetry relation "
            "between its components needs. The printed values then sit slightly off the "
            "form that the site symmetry allows. The reader moved the moment to the "
            "nearest allowed point within the printed precision. The change is no larger "
            "than the rounding in the file. A larger disagreement is refused."
        ),
    ),
    "CIF_MAGNETIC_NUCLEAR_GROUP": HelpEntry(
        title="Positions refine under the parent group",
        description=(
            "The atom positions refine under the parent nuclear group that the file "
            "names. That group contains the file's magnetic operators and gives every "
            "listed site the same orbit. The moments refine under the magnetic group. "
            "Where the parent is larger than the file's own group, the positions carry "
            "constraints that the file's operators do not impose. Check this where a "
            "structural distortion accompanies the magnetic order."
        ),
    ),
    "CIF_MAGNETIC_NUCLEAR_SETTING": HelpEntry(
        title="Positions refine under the file's own group",
        description=(
            "The parent group named by the file cannot carry the file's atoms. The "
            "positions refine instead under the group that the magnetic operators imply "
            "once time reversal is dropped. Common causes are an origin or axis choice "
            "that differs from the tabulated one, and a magnetic group that splits one "
            "parent site into two. The phase may carry its operations directly, so its "
            "symbol can differ from the one in the file."
        ),
    ),
    "CIF_MAGNETIC_NUMBER_MISMATCH": HelpEntry(
        title="Magnetic group number contradicts the operators",
        description=(
            "The group number stated in the file names a different magnetic group from "
            "the one that the file's operator lists make, so the file is refused. Either "
            "side can be wrong. A typing error in the number leaves the operators right. "
            "A missing centring translation makes the operators a smaller group, and the "
            "moments would then refine under the wrong symmetry. The message names both "
            "groups and how many operations each has per cell. Correct the one line that "
            "disagrees with the file's source, and read the file again."
        ),
    ),
    "CIF_MAGNETIC_PARENT_TAG_UNDEFINED": HelpEntry(
        title="Parent space group read from an undefined tag",
        description=(
            "The file names its parent space group under "
            "_parent_space_group.name_H-M, as FullProf writes it. The magnetic CIF "
            "dictionary defines only _parent_space_group.name_H-M_alt, and the "
            "undefined tag can mean nothing else, so the symbol was read from it. The "
            "phase is the one the dictionary's tag would have given. A magnetic file that "
            "states both tags with different settings is refused, and so is a nuclear "
            "file whose cell needs the parent to say which parameters are free. Any "
            "other nuclear file is read without the parent and reports "
            "`CIF_PARENT_CONTRADICTED`. Two symbols differ only if both can be read: one that "
            "cannot (the long form `P 21/n 21/m 21/a`) is named as unread, no difference is "
            "taken, and the dictionary's `_alt` item is the one used."
        ),
    ),
    "CIF_MAGNETIC_SPHERICAL_ESD_NOT_STORED": HelpEntry(
        title="Spherical moment uncertainties dropped",
        description=(
            "The file gives the moment in spherical form, with standard uncertainties. "
            "Converting to crystal-axis components is nonlinear, so the reader does not "
            "carry the uncertainties over. The components then show no error, and that "
            "does not mean the moment was fixed. Restate the row in crystal-axis or "
            "Cartesian form to keep the uncertainties."
        ),
    ),
    "CIF_MAGNETIC_SYMMFORM": HelpEntry(
        title="File records its own moment constraint",
        description=(
            "The file records the constraint on a moment that its producer applied. The "
            "package derives the allowed moment directions from the operator list and "
            "keeps the recorded form for reference. When both give the same number of "
            "free parameters, the finding is informational. When they differ, the "
            "refinement follows the operators. Check that the operator loop and the "
            "recorded form describe the same site symmetry."
        ),
    ),
    "CIF_MAGNETIC_UNIDENTIFIED": HelpEntry(
        title="Magnetic group not found in the database",
        description=(
            "The operator list does not match any magnetic space group in the tabulated "
            "database, so no UNI number is recorded. The operators are still the model, "
            "and the refinement is unaffected. The number is metadata. A list that is "
            "not closed under composition can cause this, as can a setting that the "
            "database does not recognise."
        ),
    ),
    "CIF_PARENT_NOT_KEPT": HelpEntry(
        title="Parent structure named in the file, not kept",
        description=(
            "The file describes a distorted or enlarged version of a parent structure "
            "and names that parent, with the transform between the two cells. The "
            "phase was read without it. Its atoms, symmetry and cell are the file's, "
            "and the cell refines under the phase's own space group, which fixes and "
            "ties what it needs to. The message says whether the file's symmetry "
            "operations fit the parent it names. To refine distortion amplitudes, state "
            "the phase against its parent with `displacive_statement`, which needs the "
            "parent's own structure."
        ),
    ),
    "CIF_PARENT_CONTRADICTED": HelpEntry(
        title="Parent structure the file contradicts, dropped",
        description=(
            "The file names a parent structure, with the transform between the two cells, "
            "and either the file's own symmetry operations are not operations of that "
            "parent under that transform, or it names two parent symbols of different settings. The "
            "child's own space group is tabulated, so it gives the cell its constraints "
            "and nothing built from the phase uses the parent: the phase was read "
            "without it. The statements disagree, and the reader picks none as the wrong "
            "one. Of two symbols, the message names the one the operations fit, where "
            "they fit only one. The parent's symbol, the transform or the child's space group may be the "
            "one to correct, and a space group edited by hand is an error the "
            "parent can show. Check it against the source of the structure "
            "before using the phase. A child whose group is not tabulated in the file's "
            "axes needs its parent to say which cell parameters are free, so there the "
            "same file is refused, as is a magnetic file and the writing of such a "
            "phase."
        ),
    ),
    "CIF_SITE_LISTED_TWICE": HelpEntry(
        title="One site listed twice, second dropped",
        description=(
            "Two sites of the same species lie on one symmetry orbit, to within 0.005 of "
            "a cell edge on every axis, and share their "
            "occupancy and other properties. The file lists the same atoms twice, and "
            "counting both would double them in the cell. The reader dropped the second. "
            "Nothing needs changing if the two labels are one site. If they are meant as "
            "two sites, their coordinates are closer than any two atoms can be. A pair "
            "that differs in any property is refused instead."
        ),
    ),
    "CIF_SITE_MULTIPLICITY_DISAGREES": HelpEntry(
        title="Stated multiplicity contradicts the coordinates",
        description=(
            "The file states a site multiplicity that differs from the one its "
            "coordinates give under the stated space group. Rounding in the coordinates "
            "does not explain the gap, and the column does not hold the order of the site "
            "symmetry, which some files write there. The atom count follows the coordinates, and so do "
            "the cell contents, the density and every weight fraction. Check the space "
            "group setting and the site against the source."
        ),
    ),
    "CIF_SITE_TWINS_MERGED": HelpEntry(
        title="Near-duplicate atoms merged onto a special position",
        description=(
            "A site sits slightly off a special position, so its symmetry images fall in "
            "tight pairs and would scatter as twice the atoms. The reader moved the site "
            "onto the special position. The usual cause is a relation such as (x, 2x, z) "
            "printed with one coordinate rounded. Check the coordinates against the "
            "source. The occupancy is kept, so the site's atoms per cell change with its "
            "multiplicity, and the message gives both counts. The reader merges only where "
            "the occupancy at the position, summed over the atoms sharing it and each "
            "times the images before over the images after, is above 1; otherwise it "
            "keeps the stated site and says `SITE_TWINS_KEPT`."
        ),
    ),
    "CIF_SPECIES_NORMALISED": HelpEntry(
        title="Atom type symbol rewritten",
        description=(
            "The file writes an atom type in a form that the scattering tables do not "
            "read. Examples are a site label in the type-symbol field and a charge "
            "written before its digit. The reader rewrote the symbol to the standard "
            "form and kept the ion where the file gave one. A file with no type symbols "
            "has its species read off the atom labels, as the CIF dictionary says: "
            "Fe3+17 is Fe3+, and C1A is C."
        ),
    ),
    "CIF_SPECIES_NOT_IN_FORMULA": HelpEntry(
        title="Element not in the file's chemical formula",
        description=(
            "The file has no element column, so each element was read off its atom label. "
            "The file's chemical formula does not have the elements named here. A "
            "label can also spell another element: the hydrogen of an OH group "
            "labelled Ho1 reads as holmium. The atom keeps the element that was read, and "
            "the calculated intensities use it. A minor element that the formula "
            "leaves out gives the same message, and then the element is right."
        ),
    ),
    "CIF_SPECIES_UNREAD": HelpEntry(
        title="No element read for the atom",
        description=(
            "The file gives no element that the scattering tables know for these atoms. "
            "Most often it has no element column, and the label is a name such as Ow1 or "
            "Wat1 for water, or M1 for a metal site. The label is kept as the species, and "
            "a pattern cannot be calculated until each atom has an element. A site that "
            "two elements share needs one atom for each."
        ),
    ),
    "COMPARISON_UNCONVERGED": HelpEntry(
        title="A comparison rests on a fit short of its optimum",
        description=(
            "ΔBIC and the t-ratios beside it compare two optima. One of the two fits "
            "stopped before its convergence test passed, or the fuller fit ended with a "
            "cost more than 2 above the fit it contains. The cost is the data χ² plus any "
            "restraint and penalty rows. A model that contains another cannot fit worse at "
            "its optimum, so that fit had not reached its minimum. The margin of 2 is the "
            "lower edge of Kass and Raftery's (1995) \"positive evidence\" band, so an "
            "excess inside it cannot change a ΔBIC verdict. The ΔBIC can "
            "then have either sign. Run the named fit on to convergence and compare again. "
            "A fit stopped on its budget can sit on its optimum, so the comparison is "
            "flagged and not refused."
        ),
    ),
    "CONSTRAINT_ACTIVE": HelpEntry(
        title="A constraint held the optimum on its edge",
        description=(
            "In the final stage the optimiser held some steps against a built-in "
            "inequality constraint. Examples are the positivity of the strain broadening, "
            "the positive Gaussian instrument width, and the bounds of a tied parameter or "
            "of a parametric equation's target. The final values sit on "
            "the edge of the allowed region. They are admissible but not "
            "measured: the constraint set them. A constraint the search met and left "
            "is not reported. Where the constraint carries load at the final values, "
            "the message names the parameters it holds there, and the "
            "result marks them as on a bound. A tied parameter held on its own limit "
            "also gets a BOUND_HIT or FLOOR_HIT warning that names it."
        ),
    ),
    "COVARIANCE_DIRECTION_DISCARDED": HelpEntry(
        title="A combination of parameters is not measured",
        description=(
            "The data do not constrain one combination of several parameters. The solver "
            "discards that direction, and each parameter on it has no esd: the result, "
            "the CIF and the GUI show it as undetermined. A tie or a derived quantity "
            "built on them has none either, unless the data determine that combination: "
            "a zero shift tied to the sum of three such parameters keeps its esd, as do "
            "a bond, a cell volume or a moment pair's quadrature sum built that way. "
            "Free fewer of "
            "the parameters in one stage, hold the ones you know independently, or widen "
            "the fitted range, and refit for their esds. Esds of other parameters are "
            "unaffected. In a polar space group the parameters can be the coordinates "
            "along the polar axis, whose origin no data fix. The warning then says so. "
            "Fix the origin with `Phase.floating_origin`: `\"hold\"` holds one "
            "coordinate and `\"centroid\"` restrains the centroid of the sites."
        ),
    ),
    "COVARIANCE_UNAVAILABLE": HelpEntry(
        title="The esd calculation failed",
        description=(
            "The solver returned, but the calculation of the esds raised an error "
            "afterwards. The refined values stand. Every esd, correlation and "
            "derived uncertainty is missing from the result. Refit "
            "from the returned values with fewer free parameters or a restraint, and "
            "quote the esds from that fit."
        ),
    ),
    "DATA_SUPPORT_BELOW_PREFERRED": HelpEntry(
        title="Fewer observations per parameter than preferred",
        description=(
            "The pattern gives between three and five independent reflections for each "
            "structural parameter refined. McCusker et al. (1999) ask for at least "
            "three and prefer five. The fit meets the first and not the second, so the "
            "esds are large and still to be read as they stand."
        ),
    ),
    "DATA_SUPPORT_LOW": HelpEntry(
        title="Too few observations for the parameters",
        description=(
            "The pattern gives fewer than three independent reflections for each "
            "structural parameter refined, the least McCusker et al. (1999) accept. A "
            "refinement with too many parameters does not fail. It reports large esds, "
            "while the count of profile points hides the shortage. Hold the least "
            "determined parameters, or extend the 2θ range to add reflections. More "
            "points across the same peaks do not help. Restraints support the fit too, "
            "but the ratio counts reflections alone, so it does not change."
        ),
    ),
    "DECLARED_RANGE_NOT_RESTORED": HelpEntry(
        title="Old parameter left without a range",
        description=(
            "An older release stored this parameter with no limits, because it was set "
            "by hand. The current release gives such a parameter a default range. A "
            "stored value lies outside that range, so the parameter was left as stored "
            "and still refines without limits. No value changed. If the value is right, "
            "set a range that holds it before the next fit. If it is wrong, do not quote "
            "it as a measurement."
        ),
    ),
    "DECLARED_RANGE_RESTORED": HelpEntry(
        title="Old parameter given its default range",
        description=(
            "An older release stored this parameter with no limits, because it was set "
            "by hand. The reopened model gives it the range and unit that the current "
            "release declares for it. No stored value moved. A refinement from the "
            "reopened model can differ from the original run if the new range binds. Set "
            "a range on the parameter to keep a different one."
        ),
    ),
    "DISPERSION_NEGLECTED": HelpEntry(
        title="Anomalous scattering is switched off",
        description=(
            "The model has anomalous scattering turned off. The message gives, element by "
            "element, how much it would change the scattering power at this wavelength. "
            "The correction is a fixed constant and not a refined parameter. Leaving it out "
            "mis-scales every reflection of that element, and unequal effects between "
            "phases bias the weight fractions. Turn it back on. If the wavelength sits "
            "at an absorption edge, supply measured values."
        ),
    ),
    "DISTORTION_LATTICE_SHIFTED": HelpEntry(
        title="Mode amplitudes that carry atoms a lattice translation",
        description=(
            "A child refined on its mode amplitudes converged where the amplitudes move "
            "some atoms by a whole lattice translation, or onto another image of the "
            "same element, from the structure they describe. The crystal, the pattern "
            "and chi2 are those of a smaller amplitude vector, but the parameters' own "
            "block norms can reach tens of angstroms. At fit close the fitted structure "
            "is decomposed onto the modes as `mode_amplitudes` decomposes a child: each "
            "atom is paired with a reference image of its element in the record's "
            "reference metric, modulo the child lattice. The distortion totals report "
            "the decomposed amplitudes, with the esd and T2 carried through the same "
            "linear map. The message names each translated atom with its lattice "
            "vector and gives both sets of block norms. The parameters keep the values "
            "the fit left. The suggestion's `set_values` writes the decomposed "
            "amplitudes back, which changes neither the structure nor the pattern."
        ),
    ),
    "DISTORTION_READING_UNDECIDED": HelpEntry(
        title="Mode amplitudes with no settled smaller reading",
        description=(
            "A child refined on its mode amplitudes converged where the amplitudes move "
            "some atoms past their nearest reference images, so a smaller amplitude "
            "vector might describe the structure, but which one is not settled. An atom "
            "may have two images equally near, as on a mirror or halfway along an edge, "
            "two atoms of one element may trade places at equal cost, or the nearest "
            "images, taken atom by atom, may not rebuild the crystal. The fit, the "
            "structure and the pattern are not in doubt, only the size of the distortion "
            "quoted from it: the totals are then the refined parameters' own. The message "
            "says which of these it was, naming the atoms and lattice translations that "
            "tie, and gives the refined block norms. The caller decides: keep the "
            "amplitudes, or set another vector and rerun. The suggestion gives one only "
            "where it rebuilds the same crystal, and that vector, once set, does not "
            "raise this warning or DISTORTION_LATTICE_SHIFTED. Where it gives none, a "
            "shorter vector may still exist."
        ),
    ),
    "EXTINCTION_CONDITIONS_PARTIAL": HelpEntry(
        title="Reflection conditions list is incomplete",
        description=(
            "The printed reflection conditions for this extinction class do not name "
            "every absence the class implies. The screen worked from the full set of "
            "absences, so its result is unaffected. Only the readable summary is short. "
            "Take the space groups listed with the class as the reliable statement."
        ),
    ),
    "EXTINCTION_FORBIDDEN_INTENSITY": HelpEntry(
        title="Intensity found where the class forbids it",
        description=(
            "The pattern carries intensity, at positions this extinction class says must "
            "be empty, that the class's own Pawley fit cannot explain. If the intensity "
            "is real, the class is wrong and its space groups are unsupported. A flagged "
            "position can also be an impurity line, a broad container hump or the result "
            "of a cell held slightly off. Check those before you drop the class."
        ),
    ),
    "EXTINCTION_GROUPS_NOT_SEPARABLE": HelpEntry(
        title="Several space groups share one pattern",
        description=(
            "The leading extinction symbol covers more than one space group. These "
            "groups differ only by symmetry elements that produce no systematic "
            "absences, such as a centre of symmetry, a mirror or a handedness. Their "
            "powder patterns are identical, so longer counting cannot separate them. "
            "Choose between them with chemistry or a structure solution."
        ),
    ),
    "EXTINCTION_PRIOR_APPLIED": HelpEntry(
        title="Declared facts removed space groups from the extinction classes",
        description=(
            "You declared facts about the specimen (chirality, centrosymmetry, "
            "polarity, or the formula units per cell as a Z or a density), and they "
            "removed space groups from some classes. Each removed group is named with "
            "the fact it fails. A declared Z tests whether some element's atoms "
            "per cell can sit on whole orbits of a group (a position with no free parameter "
            "is one orbit, used once), the test of an ordered model. A group that fails "
            "the count is kept and named, since a disordered alloy written with whole counts "
            "fails it on its true group, and is removed only when you declare the model "
            "`ordered`. A Z with no formula has no atoms to count, so it removes "
            "nothing, and the message says so. "
            "Where Z is not a whole multiple of a kept group's general multiplicity "
            "(Z′ below one), the group stays and the message names the special "
            "positions a formula unit then needs, since a molecule there must carry "
            "that symmetry. The declaration only filters the members of each class. "
            "Every class was still fitted, and no ΔBIC moved. It is a warning when the "
            "class the data rank first was emptied: either the chemistry is doing what a "
            "powder cannot, or the declaration is wrong. It is also a warning when a "
            "declared density does not give the declared Z on this cell; nothing is then "
            "filtered by Z. `best_or_none()` abstains in both cases. Check the "
            "declaration before you read the answer."
        ),
    ),
    "EXTINCTION_SCREEN_FAILED": HelpEntry(
        title="The extinction screen could not run",
        description=(
            "The reference Pawley fit that every extinction class is compared against "
            "failed, or the cell predicts no reflections in the measured range. No class "
            "was screened, so an empty ranking says nothing about the symmetry. Every "
            "class would fail the same way. Validate the cell first, then check the "
            "wavelength and the 2θ range."
        ),
    ),
    "EXTINCTION_SCREEN_UNRELIABLE": HelpEntry(
        title="The extinction screen's reference fit is too poor to read absences against",
        description=(
            "The absence-free reference fit leaves more than half of the pattern's net "
            "signal, taken against its own background, unexplained. It has not modelled "
            "the allowed lines, so every refutation and ΔBIC below it may measure that "
            "misfit. The classes are ranked, but `best_or_none()` abstains. Any of these "
            "can cause it, in no order: the cell (at synchrotron resolution, about 1 % "
            "off is outside the basin the cell-free Pawley fit can refine it from, and a "
            "few tenths of a per cent with `refine_cell=False`; re-index it from a "
            "better start), a phase the reference does not "
            "model, weak data (for a perfect fit the quantity is about √(N/(N+S)), N the "
            "channels and S the weighted net Bragg power, so it passes the bound whenever "
            "S < N; counting longer helps and re-indexing does not), the range, the "
            "wavelength and the width law. `ExtinctionScreen.perfect_fit_rwp_net` is that "
            "perfect-fit value, and the message says from the pair which failed: past the "
            "bound too, either the data are weak or the envelope sits inside the lines "
            "over that range (the pair cannot tell which; counting longer helps only the "
            "first); below it, the reference misfits them. The bound, "
            "1/√2 (at most half of the net weighted power unexplained), was measured on "
            "synthetic Si and P 2₁/c, 11-BM NAC, the GSAS-II fluorapatite and PbSO₄ "
            "patterns and the round-robin corundum; every right cell of the four real patterns reads 0.12-0.19 on the default path "
            "(cell refined; ≤ 0.36 was measured with the cell held), "
            "and cells outside the refinable basin read 1.0-2.3 (corundum at ×1.02, "
            "fluorapatite at ×0.99, NAC at ×0.99 and ×1.02, PbSO₄ at ×1.02, Si at ×1.01) "
            "but one: PbSO₄ X-ray at ×0.99 reads 0.45, passes, and returns a wrong class. "
            "Untested beyond them, and a second phase carrying half the net weighted power "
            "trips it at a right cell. The net is taken against the peak picker's rolling "
            "low-quantile envelope, which rides up into the lines where they form a "
            "continuum (low symmetry, high angle), so a good reference fit over such a "
            "range can read above the bound: GSAS-II's own fit of the PbSO₄ X-ray pattern "
            "reads 0.436 against the envelope and 0.245 against its fitted background over "
            "110-160°. The gate does "
            "not reach a local misfit: on the round-robin corundum at the SRM 676a cell "
            "(`R -3 c`) the shared profile fit's `profile_rwp` is 0.149 over 20–90°, where "
            "`R - c -` wins, and 0.227 over 5–150° with declared widths, where `R - - -` "
            "wins, with this code silent in both (measured on that one pattern)."
        ),
    ),
    "EXTINCTION_SYMBOL_AMBIGUOUS": HelpEntry(
        title="The extinction symbol is not settled",
        description=(
            "The data do not pick one extinction symbol. A second class may score within "
            "the decisive margin, max(10, 2·ln N + d) with N the points fitted and d the "
            "tested positions where the two differ, the leading class may have no absence that is testable "
            "in this range, some classes may never have been fitted, or no class could "
            "be screened at all. A wider range or narrower peaks helps with the first two. "
            "Counting longer helps only where a weak line may hide. Rwp is "
            "no guide, because it favours the class with more reflections."
        ),
    ),
    "FLAT_DIRECTION": HelpEntry(
        title="Parameters the data cannot separate",
        description=(
            "Two parameters are correlated so completely that the data measure only one "
            "combination of them. A finding that names more than two joins every pair that "
            "shares a parameter. This is a statement about the rank of the problem and "
            "not about a strong correlation. Each esd already includes the correlation, "
            "so it is large, and neither value is a measurement on its own. Where the data "
            "do not move their difference at all, neither has an esd. Fix one at an independently known value and refine "
            "the other. A wider range or a second "
            "pattern can separate them. A finding that names one parameter is a "
            "March-Dollase r standing at 1 in a cubic phase. The pattern does not "
            "change with r there to first order, so the data cannot move it. Fit once "
            "from each side of 1, first from the `march_coefficient` the report's `texture` "
            "gives for its axis if it gives one. Where the two fits are about as good, the "
            "data do not fix r's side. Two pairs are "
            "exceptions. No data fix the origin along a polar axis, so for two "
            "coordinates there set `Phase.floating_origin`: `\"hold\"` holds one and "
            "`\"centroid\"` restrains the centroid of the sites. For the two "
            "axial-divergence ratios, swapping them gives the same pattern, so no data say which is "
            "which. Fix `axial_hl` at half the slit's height over the goniometer radius, "
            "or tie the two. A pair started at one value also stays there, so refit "
            "from unequal values before you tie them."
        ),
    ),
    "FLOOR_HIT": HelpEntry(
        title="A parameter finished at zero",
        description=(
            "A scale, a width or a similar quantity finished on its lower limit of zero, "
            "because the data push it lower than it can go. The value is a floor and not "
            "a measurement of zero. The other esds are marginal over it. Quote an upper "
            "limit for the parameter. If it belongs to a phase or term the data do not "
            "support, remove it. A declared peak at zero area has no measured centre "
            "either: the feature is not in the specimen, or the limits on the centre do "
            "not cover it. For a phase the data cannot see, PHASE_UNCONSTRAINED "
            "reports this instead."
        ),
    ),
    "FULLPROF_BINDING_LIMIT_NOT_APPLIED": HelpEntry(
        title="A FullProf limit the file's answer rests on was not applied",
        description=(
            "The FullProf file holds a hard limit on a refined parameter, and the "
            "file's own value sits on that limit or past it. FullProf holds a limited "
            "parameter inside its interval during least squares. A value on the limit "
            "is a refinement that ended against it. A value past the limit is one "
            "FullProf, rerun on this file, would hold at the limit. The reader could "
            "not carry the limit "
            "over, and the message says why: the value builds no parameter in "
            "FullProf's units, the limit reaches a value where the model is "
            "undefined, or the file refines an overall B beside a limited Biso. The built parameter is free to leave the limit, so the two fits "
            "can differ by it. Hold the parameter inside the limit, or compare the two "
            "fits knowing they differ there. Beside a refined overall B only the "
            "second applies, because the built B is the sum of the two."
        ),
    ),
    "FULLPROF_LIMITS_NOT_APPLIED": HelpEntry(
        title="A FullProf parameter limit was not applied",
        description=(
            "The FullProf file holds hard limits on some refined parameters, one line "
            "each after the phases, counted by its `Nre` flag. The reader sets a limit "
            "as the built parameter's min and max where FullProf's own rule maps it "
            "onto one: a cell length or angle, a Biso or the March coefficient r. "
            "This limit did not map, and the message says why. A scale or an "
            "occupancy is never in FullProf's units, a coordinate refines through its "
            "site's free directions, and a limit on a width, the zero shift or the "
            "background is never set. The file's value is inside the limit. Set the parameter's min and "
            "max yourself where it should stay inside the limit. The file's numbers do "
            "not fit a B read as Biso plus a refined overall B."
        ),
    ),
    "FULLPROF_PROFILE_ADJUSTED": HelpEntry(
        title="A FullProf profile value or its box was adjusted",
        description=(
            "A W between 0 and 1e-8 was raised to 1e-8, the smallest Gaussian variance "
            "this package holds. Or the file's value lies outside a min or max of the "
            "instrument you passed, and the bound was moved to take it. The value is "
            "held either way, so the bound matters only if a later stage frees the "
            "parameter. The same note names a width that goes negative outside the range "
            "the file fits. It is read as stated, and a fit that reaches those angles "
            "warns."
        ),
    ),
    "FULLPROF_INSTRUMENT_TERM_NOT_REPRODUCED": HelpEntry(
        title="The instrument computes a term differently from the FullProf file",
        description=(
            "The message names the term and gives the file's value. The absorption stays "
            "yours: on a capillary, set `mu_r` where the file's value is right. FullProf "
            "computes the axial divergence its own way and only below its `AsyLim` "
            "angle, so refine the two axial terms against your data. The empirical "
            "asymmetry `Asy1` to `Asy4` has no counterpart here and is left out, so "
            "refine `zero_shift` with the cell. The background is the file's only where "
            "the file gives it as points over the whole range it fits. Otherwise yours "
            "stays, so check that it suits the pattern."
        ),
    ),
    "FULLPROF_OVERALL_B_ADDED_TO_ATOMS": HelpEntry(
        title="A FullProf overall B was added to each atom's B",
        description=(
            "A FullProf phase can state one overall B (`Bov`) besides each atom's own "
            "Biso, and FullProf adds the two. This package has one B per atom, so each "
            "is read as the sum, and the message gives the value added. A limit the "
            "file puts on a Biso moves by the same amount."
        ),
    ),
    "FULLPROF_PHASE_HELD_AT_ZERO_IN_PATTERN": HelpEntry(
        title="A phase is held out of one pattern, as the FullProf file states",
        description=(
            "A FullProf file that refines several patterns lists, for each phase, the "
            "patterns it contributes to. This phase does not contribute to this "
            "pattern. A joint refinement gives every pattern the same phases, so the "
            "phase is there with a scale of 0, held. Free that scale only to ask "
            "whether the pattern shows the phase after all."
        ),
    ),
    "FULLPROF_BACKGROUND_STRAIGHTENED": HelpEntry(
        title="A manual background's spline was written as straight lines",
        description=(
            "FullProf states a background through points as a list of 2θ, height "
            "and refine code, and draws straight lines between them. Its code for "
            "a cubic spline through the points is ambiguous: its manual and its "
            "release notes give the same codes different meanings. So the FullProf "
            "writer writes a manual background's cubic spline as straight lines "
            "through the same points and heights. Between points the two curves "
            "differ, most where the background bends. Place more points where it "
            "bends, or switch the manual background to straight lines before you "
            "export, so that both programs draw the same curve."
        ),
    ),
    "EXPORT_SETTING_CHANGED": HelpEntry(
        title="A setting the other program's file cannot hold",
        description=(
            "The file for another program could not state this setting as rietx "
            "computes it. The writer wrote the closest equivalent that program has, "
            "or left the setting out, and the message says which. That program will "
            "compute a slightly different pattern from this file until you set it "
            "there. A writer does this only when called with strict=False, as the "
            "GUI's export does."
        ),
    ),
    "IMPORT_CORRECTION_NOT_CARRIED": HelpEntry(
        title="A term of the file's intensities is not in the structure",
        description=(
            "The other program's fit used a term that changes the peak intensities, "
            "such as a preferred orientation, an extinction or an absorption. The "
            "reader does not carry it, so the structure has none. The message gives "
            "each term with its value. rietx computes other intensities from the "
            "same atoms until you declare it. Biso and the scale take up the difference. "
            "An X-ray polarisation is named where a rietx preset sets another one. "
            "A CIF that counts hydrogens without their positions is named here too. So is "
            "a CIF of a modulated structure. rietx builds its average, which has no "
            "satellite peaks, and cannot refine the modulation's waves. A Pawley fit can "
            "refine its wave vector, declared as Phase.modulation."
        ),
    ),
    "IMPORT_FIELD_NOT_CARRIED": HelpEntry(
        title="The file departs from the usual refinement",
        description=(
            "The file states something unusual that this structure does not hold, such as an "
            "excluded region, an anisotropic broadening or a phase the fit did not use. "
            "The message gives each with its value. A record or key that the reader does "
            "not know is named here too. The wavelength, the peak widths and the refine "
            "flags are in nearly every file, so they are not named. They stay on the "
            "model the reader returns."
        ),
    ),
    "EXPORT_FIELD_NOT_WRITTEN": HelpEntry(
        title="Part of the model is not in the other program's file",
        description=(
            "The file for FullProf or GSAS leaves out part of this model. The "
            "message names what is missing and says what the file holds in its "
            "place, if anything. The suggestion says what to do in the other "
            "program. Restraints, rigid bodies and refine flags do not move the "
            "calculated pattern, but the other program refines without them. For "
            "anything else named, it computes a different pattern from the file. "
            "FullProf has "
            "backgrounds of its own, but rietx does not translate a fitted "
            "background into one. It writes only a background of points you placed, "
            "and any other kind becomes two held points at height 10. GSAS keeps a phase's sample "
            "broadening, preferred orientation and extinction with its data, and the "
            "experiment file is written before any data are added. GSAS keeps a "
            "texture with the phase, in records rietx does not write. A peak equation "
            "is rietx's own, and is not translated. A phase whose "
            "peak intensities are refined one by one, or held at extracted values, "
            "is written with the atoms the model holds and without those intensities."
        ),
    ),
    "EXPORT_NOT_READ_BACK": HelpEntry(
        title="The other program reads this file; rietx does not",
        description=(
            "The file states this setting exactly, in the other program's own terms, "
            "so that program computes the same pattern rietx does. rietx's own reader "
            "of the format does not read that form back. It refuses the file, or reads "
            "an occupancy less than 0.5 % off as full. Keep the rietx project as the record. A writer does this only "
            "when called with strict=False, as the GUI's export does."
        ),
    ),
    "FULLPROF_LIMITS_NOT_WRITTEN": HelpEntry(
        title="A bound was not written to the FullProf file",
        description=(
            "The FullProf writer states a bound on a lattice parameter or on a "
            "Biso, as a hard limit on that parameter's own refine code, one line each "
            "after the phases. FullProf then holds the parameter inside it in least "
            "squares, and reading the file back gives the same bound. This bound could "
            "not be written, and the message says why. A held parameter has no refine "
            "code for a limit to name, a limit needs both ends, and a cell entry that "
            "the space group ties or fixes takes no bound of its own. Read back, the "
            "parameter has no bound. Set it in FullProf, or free the parameter before "
            "writing so that the limit can be written."
        ),
    ),
    "FULLPROF_MAGNETIC_PHASE_OMITTED": HelpEntry(
        title="A FullProf magnetic phase was left out",
        description=(
            "The FullProf file holds a magnetic phase, and `nuclear_only=True` asked for "
            "the nuclear phases alone. The built structure has no magnetic scattering. "
            "Its pattern and its fit quality are not comparable with the file's. Leave "
            "the setting off to have the reader map the magnetic phase, or refuse it "
            "with a reason."
        ),
    ),
    "FULLPROF_MAGNETIC_PHASE_READ": HelpEntry(
        title="A FullProf magnetic phase was merged in",
        description=(
            "FullProf describes a magnetic structure as a second phase beside the "
            "nuclear one. The reader checked that the two describe the same crystal and "
            "merged them into one phase with a magnetic group and moments. The magnetic "
            "phase's own scale, positions and displacement parameters are not kept "
            "apart, so refine the merged phase as one. A site that frees only part of "
            "its moment comes in with the whole moment free."
        ),
    ),
    "FULLPROF_OCCUPANCY_UNCHECKED": HelpEntry(
        title="The setting check had nothing to compare",
        description=(
            "FullProf does not write the origin choice of a space group that has two, so "
            "the reader picks one and tests the pick against the site occupancies. A "
            "phase with one site gives that test nothing to compare, because FullProf's "
            "occupancy carries an arbitrary factor for each phase. The origin passed "
            "without being verified, so it may be the wrong one. Check it against the "
            "published structure. A group with one origin setting raises nothing."
        ),
    ),
    "FULLPROF_OCCUPANCY_UNEQUAL": HelpEntry(
        title="A FullProf phase was read as fully occupied",
        description=(
            "FullProf's occupancy column gives each site's occupancy up to one factor "
            "shared by the phase. Here the sites differ by more than the digits the file "
            "prints allow, and by less than 0.5 %. Either a site is partly vacant or its "
            "value was typed to too few digits, such as 1/48 as 0.0208, which FullProf "
            "rewrites as 0.02080. The numbers do not say which, so every site was built "
            "fully occupied. A value that FullProf refined was not typed short, so check "
            "its codeword. If a site is vacant, set its occupancy. A difference of 0.5 % "
            "or more is refused. A magnetic phase read as moments is held to the same rule, "
            "on its own occupancy column and on its scale times the square of its "
            "occupancy factor, which should equal the nuclear phase's. The built phase has "
            "one scale, so refine the moments before you quote one."
        ),
    ),
    "FULLPROF_ORIGIN_CHOICE": HelpEntry(
        title="A FullProf space group setting was chosen",
        description=(
            "FullProf writes a space group symbol with no origin choice suffix. The "
            "reader added one: origin choice 2 where the bare symbol allows two. A wrong "
            "choice moves the special positions and changes the multiplicities, so the "
            "structure would be a different one. The choice is tested against the site "
            "occupancies."
        ),
    ),
    "FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED": HelpEntry(
        title="A FullProf R phase was read on rhombohedral axes",
        description=(
            "The file states an R space group symbol with no axes suffix beside a "
            "rhombohedral cell, with three equal edges and three equal angles. The "
            "reader took the cell's word and read the phase on rhombohedral axes. "
            "FullProf reads a bare R symbol on hexagonal axes and imposes 90°, 90° and "
            "120° as the angles, so in FullProf the same file is a different cell. "
            "Older rietx versions wrote such files. Check the cell against the "
            "structure you meant, and treat any value FullProf refined from this file "
            "as belonging to the hexagonal reading."
        ),
    ),
    "FULLPROF_RHOMBOHEDRAL_RESTATED": HelpEntry(
        title="A rhombohedral phase was restated for FullProf",
        description=(
            "FullProf reads a rhombohedral space group symbol as hexagonal whatever the "
            "cell says, and it has no suffix to say otherwise. The writer therefore "
            "restated the phase in the hexagonal cell of the same lattice, and rescaled "
            "the scale to match. The crystal and its pattern are unchanged. Every lattice "
            "parameter and coordinate goes out held, so FullProf returns the values you "
            "sent until you free the hexagonal parameters you mean to refine."
        ),
    ),
    "FULLPROF_SPECIES_NORMALISED": HelpEntry(
        title="A FullProf scattering label was respelled",
        description=(
            "FullProf writes the scattering label in the author's case, and it can put "
            "the charge sign first. The reader respelled the label in the standard "
            "element-and-charge form. On a neutron file, an isotope set by a user "
            "scattering length is read as that isotope. The structure holds one "
            "spelling, and the original label stays on the parsed model so you can check "
            "it against the file."
        ),
    ),
    "FULLPROF_SPECIES_WRITTEN_NEUTRAL": HelpEntry(
        title="A FullProf ion was written as neutral",
        description=(
            "The X-ray scattering table has no entry for this ion, so rietx computed the "
            "neutral atom for it. The FullProf file therefore names the neutral element "
            "and the ion's charge is not in the file. Both programs scatter from the "
            "neutral atom. Respell the site in FullProf if you want the ion."
        ),
    ),
    "FULLPROF_TIE_DROPPED": HelpEntry(
        title="A FullProf constraint was not carried over",
        description=(
            "The FullProf file ties two values together with a shared codeword, and the "
            "built structure does not reproduce that tie. The structure has more free "
            "parameters than the refinement the file records, so the two refinements can "
            "disagree. Re-declare the constraint on the refinement to restore it. The "
            "message names the call."
        ),
    ),
    "GEOMETRY_UNSTATED": HelpEntry(
        title="The instrument states no geometry",
        description=(
            "The instrument does not say whether it is a flat plate in reflection, a "
            "flat plate in transmission or a capillary. It was built that way, or read "
            "from a GSAS file that states no geometry. Each geometry has "
            "its own peak-position errors and its own absorption, so with none stated "
            "the fit applied and refined none of them, and the default plan freed "
            "nothing a geometry would add. An unmodelled specimen displacement on a "
            "flat plate moves the cell. Set the geometry's kind on the instrument you "
            "have, which keeps the axial divergence a file gave, or build the instrument "
            "with one of the three presets."
        ),
    ),
    "POLARIZATION_DEFAULT_CONTRADICTED": HelpEntry(
        title="The polarisation K was held at a default the beam contradicts",
        description=(
            "K is the fraction of the beam polarised perpendicular to the diffraction "
            "plane. The pattern cannot fix it, so rietx supplies one: 0.5 for an "
            "unpolarised tube beam, and 0.99, a synchrotron's, for a custom wavelength. "
            "This fit held one of the two, and something you or the file said disagrees. "
            "Either the wavelength is a tube's and K was 0.99, or a monochromator "
            "crystal is in the beam and K was 0.5. A Kα1 line alone counts as the "
            "second, because a crystal selects it. A wrong K bends every intensity with "
            "angle, and Biso takes it up: about 1 to 2 Å² too high for the first, and "
            "about 0.2 Å² too low for the second at Cu Kα. Rwp hardly shows it. K behind "
            "a mosaic crystal is 1/(1 + cos²2θm), and behind a perfect one "
            "1/(1 + |cos 2θm|), 0.56 and 0.53 for Ge (111) at Cu Kα."
        ),
    ),
    "GSAS2_CIF_DEUTERIUM_AS_D": HelpEntry(
        title="Deuterium was written as D for GSAS-II",
        description=(
            "GSAS-II's CIF import reads an isotope label such as 2H as hydrogen and says "
            "so only on screen. The one isotope label it accepts is D, so deuterium "
            "sites are written as D. GSAS-II uses its own scattering length for D. It "
            "differs slightly from the value rietx uses. A GSAS-II refinement of this "
            "file starts a little away from the rietx answer on those sites."
        ),
    ),
    "GSAS2_CIF_FIELD_NOT_WRITTEN": HelpEntry(
        title="A phase CIF cannot state the whole model",
        description=(
            "A phase CIF has no tags for several optional phase corrections that this "
            "model carries: Stephens strain, preferred orientation, texture, extinction, "
            "restraints, a rigid body or a peak equation. Nor can it state peak intensities that "
            "rietx refined or held without the atoms. The message names those present and away "
            "from the value that changes nothing. GSAS-II builds its project "
            "without them, so the refinement you start there is not the protocol this "
            "model carries. Set them in GSAS-II before you compare results. No phase "
            "CIF states refine flags, the phase scale or sample broadening, so those "
            "are never named."
        ),
    ),
    "GSAS2_CIF_RHOMBOHEDRAL_RESTATED": HelpEntry(
        title="A rhombohedral phase was restated for GSAS-II",
        description=(
            "GSAS-II's CIF import gives up on a rhombohedral-axes space group symbol. "
            "The writer restated the phase in the hexagonal cell of the same lattice. "
            "The crystal and its pattern are unchanged, so nothing is owed. Expect a "
            "hexagonal cell in the GSAS-II project."
        ),
    ),
    "GSAS2_CIF_SETTING_IN_OPERATORS": HelpEntry(
        title="The setting is stated in the operators",
        description=(
            "GSAS-II and rietx read a bare symbol with two origin choices in opposite "
            "ways. GSAS-II takes choice 2 and rietx takes choice 1. The CIF states the "
            "bare symbol, because GSAS-II cannot rely on a suffix, and the symmetry "
            "operators. Both programs check the symbol against the operators. rietx reads "
            "the phase back in the setting they state. GSAS-II moves an origin 1 phase "
            "to origin 2, so its coordinates there differ from the ones in rietx."
        ),
    ),
    "GSAS2_CIF_SPECIES_WRITTEN_NEUTRAL": HelpEntry(
        title="A GSAS-II ion was written as neutral",
        description=(
            "The X-ray scattering table has no entry for this ion, so the CIF names the "
            "neutral element that rietx computed with. The ion's charge is not in the "
            "file, and GSAS-II will scatter from the neutral atom. Respell the site in "
            "GSAS-II if you want to refine the ion."
        ),
    ),
    "GSAS2_GPX_BACKGROUND_NOT_CARRIED": HelpEntry(
        title="A GSAS-II background was not converted",
        description=(
            "GSAS-II fits its background with its own functions, including Debye terms "
            "and fitted peaks, and none has an exact counterpart here. The function name "
            "and coefficients stay on the parsed model and nothing is converted. Choose "
            "a background and refine it. An Rwp you compute is not comparable with the "
            "file's until the backgrounds match."
        ),
    ),
    "GSAS2_GPX_CONSTRAINT_NOT_CARRIED": HelpEntry(
        title="GSAS-II constraints were not applied",
        description=(
            "The project holds constraints between parameters, and the built structure "
            "applies none of them. It has more free parameters than the GSAS-II "
            "refinement had. An equivalence can be restored with one tie on the "
            "refinement. A constraint equation or a new variable has no single call that "
            "restores it, so read it and match your free set by hand. A rigid body is "
            "named here too. Its atoms are read where the file lists them."
        ),
    ),
    "GSAS2_GPX_COORDINATES_SYMMETRY_FIXED": HelpEntry(
        title="A GSAS-II flag sits on a fixed site",
        description=(
            "The GSAS-II coordinate flag means refine as symmetry permits. These sites "
            "sit on special positions where symmetry permits no movement, so nothing of "
            "them was free in GSAS-II either. The reader holds the coordinates. The "
            "parameter count matches the file's."
        ),
    ),
    "GSAS2_GPX_ITEM_NOT_READ": HelpEntry(
        title="Part of the GSAS-II project was not read",
        description=(
            "A project file holds a whole GSAS-II session, and this reader takes the "
            "powder part. Images, single-crystal histograms "
            "and tree items it has no rule for are named in the message and carried "
            "nowhere. A time-of-flight histogram is kept, with its profile coefficients "
            "under the file's own names. The built structure uses none of these, so "
            "there is nothing to do."
        ),
    ),
    "GSAS2_GPX_PHASE_MAGNETIC": HelpEntry(
        title="A magnetic phase appears in the GSAS-II project",
        description=(
            "The project holds a phase that GSAS-II types as magnetic, or a nuclear "
            "phase linked to a magnetic partner. This reader does not read the magnetic "
            "block, so a magnetic phase cannot be built. Its nuclear half alone would "
            "look complete. Other phases build, but where they share a histogram with a "
            "magnetic phase the file's figures include magnetic scattering. A magCIF of "
            "the structure carries the moments."
        ),
    ),
    "GSAS2_GPX_RESTRAINT_NOT_CARRIED": HelpEntry(
        title="GSAS-II restraints were not applied",
        description=(
            "The project restrains bonds, angles or other quantities, and the built "
            "structure has none of those restraints. A refinement from it can move atoms "
            "the GSAS-II refinement held near a target. Declare each one on "
            "Phase.restraints before you quote a coordinate. A phase whose restraint "
            "lists are empty or switched off raises nothing."
        ),
    ),
    "GSAS2_GPX_SEQUENTIAL_NOT_READ": HelpEntry(
        title="A sequential fit's results were not read",
        description=(
            "The project holds a GSAS-II sequential fit, which stores one set of refined "
            "values per histogram in a table of its own. This reader does not read that "
            "table. The cells and coordinates it reads are the model the sequence started "
            "from, and the project's Rwp is the last pattern's. Read each pattern's cell and "
            "coordinates from GSAS-II's sequential results table before you quote one."
        ),
    ),
    "GSAS2_GPX_SETTING_FROM_OPERATORS": HelpEntry(
        title="The setting was read from the operators",
        description=(
            "The project names a space group symbol that exists in more than one "
            "setting. GSAS-II also stores the symmetry operators, so the reader takes "
            "the setting from them and assumes nothing. The built phase can carry a "
            "longer symbol than the one the file wrote. The setting is the one the file "
            "states."
        ),
    ),
    "GSAS2_GPX_SPECIES_NORMALISED": HelpEntry(
        title="A GSAS-II atom type was respelled",
        description=(
            "GSAS-II writes the charge sign first and keeps the isotope outside the atom "
            "type. The reader respelled each label in the standard element-and-charge "
            "form, with a mass number in front for an isotope. The structure holds one "
            "spelling, and the original label stays on the parsed model so you can check "
            "it against the file."
        ),
    ),
    "GSAS2_GPX_TEXTURE_CONVERTED": HelpEntry(
        title="A GSAS-II texture was converted",
        description=(
            "GSAS-II places the sample angle of its spherical-harmonics texture "
            "differently from rietx for a Bragg-Brentano histogram, and it normalises "
            "some terms differently. Each coefficient was multiplied by the factor that "
            "maps one onto the other. Compare coefficients with GSAS-II only through "
            "that conversion, and fit under the `bragg_brentano` geometry."
        ),
    ),
    "GSAS2_GPX_TEXTURE_NOT_CARRIED": HelpEntry(
        title="A GSAS-II texture was not carried over",
        description=(
            "The phase has a spherical-harmonics texture that cannot be converted "
            "exactly. The cause is named in the message, such as a different geometry, "
            "histograms that disagree, or terms GSAS-II itself evaluates inconsistently. "
            "The built phase has no texture, so intensities the texture explained are "
            "left unexplained. Declare a texture yourself and refine it from zero. A "
            "texture with every coefficient at zero changes nothing and is not reported."
        ),
    ),
    "GSAS2_GPX_INSTRUMENT_TERM_NOT_REPRODUCED": HelpEntry(
        title="The instrument leaves out a term of the GSAS-II project",
        description=(
            "The message names the term and gives the file's value. GSAS-II's versions "
            "read a capillary's displacement by different factors, so refine the two "
            "capillary offsets with the cell."
        ),
    ),
    "GSAS2_GPX_ROUGHNESS_UNPHYSICAL": HelpEntry(
        title="The project's surface roughness strengthens the low angles",
        description=(
            "A rough surface weakens them. The project's scale and B were fitted with "
            "this pair, so refit without it before you quote either."
        ),
    ),
    "GSAS2_GPX_PROFILE_ADJUSTED": HelpEntry(
        title="A bound was moved to take a GSAS-II project's value",
        description=(
            "The file's value lies outside a min or max of the instrument you passed. "
            "The value is held. The same note names a width that goes negative outside "
            "the range the file fits."
        ),
    ),
    "GSAS2_INSTPRM_CONVENTION_ASSUMED": HelpEntry(
        title="Axial divergence was split evenly",
        description=(
            "GSAS-II states axial divergence as one combined number, and this package "
            "models it as two. The reader split the number evenly between them. A single "
            "number allows no other split. If you know your slits are unequal, set the "
            "two values yourself."
        ),
    ),
    "GSAS2_INSTPRM_FIELD_DROPPED": HelpEntry(
        title="Some time-of-flight keys were read and not kept",
        description=(
            "The file holds keys that the instrument has no place for. Some are labels. "
            "Others are terms with no published law. The reader accepts these only at "
            "zero, so dropping them changes no calculated pattern. A non-zero value of "
            "such a term stops the read with an error."
        ),
    ),
    "GSAS2_INSTPRM_LORENTZ_READ": HelpEntry(
        title="The Lorentzian width terms were read by a measured law",
        description=(
            "GSAS-II's documentation names the time-of-flight keys Z, X and Y but gives "
            "no law for them. Run against GSAS-II's own simulation, they are the bank "
            "profile's Lorentzian width γ = gam0 + gam1·d + gam2·d² in µs, so Z, X and "
            "Y were read as gam0, gam1 and gam2. The widths match GSAS-II's. The peak "
            "shapes built from them differ from GSAS-II's by up to 0.33 % of peak height "
            "where the Lorentzian is 40 % of the width, and by more where it is larger. "
            "A fit beside a GSAS-II one differs by that much for this reason alone."
        ),
    ),
    "GSAS2_INSTPRM_FIELD_NOT_READ": HelpEntry(
        title="The file states items the instrument cannot hold",
        description=(
            "The file lists items that the instrument has no field for, such as a bank "
            "number, an instrument name or a polarisation on a neutron bank. They were "
            "read and not kept. The message names each one. If one matters to your work, "
            "set the equivalent value yourself."
        ),
    ),
    "GSAS2_INSTPRM_FIELD_NOT_WRITTEN": HelpEntry(
        title="The exported file omits part of the instrument",
        description=(
            "This instrument carries something a GSAS-II instrument-parameter file "
            "cannot state: a geometry value away from what reading the file back gives "
            "(specimen absorption, displacement, transparency), a Voigt peak shape, an "
            "extra component or a peak equation. The message names each. Set them in GSAS-II before you "
            "quote a number refined with this file, and keep your own copy of the full "
            "instrument. No such file holds the background or a refine flag, so those "
            "are never named."
        ),
    ),
    "GSAS2_INSTPRM_VALUE_DEFAULTED": HelpEntry(
        title="Items missing from the file took default values",
        description=(
            "The file omits items that GSAS-II always writes for a bank, so those values "
            "came from this package's defaults and not from your calibration. GSAS-II's "
            "header tells users not to delete items, so a missing one usually means "
            "someone edited the file by hand. Set the named items from your calibration "
            "before you quote a cell, a width or a scale."
        ),
    ),
    "GSAS2_INSTPRM_VALUE_FLOORED": HelpEntry(
        title="GSAS-II will raise a small axial divergence",
        description=(
            "The combined axial-divergence value is below the smallest one GSAS-II uses "
            "when it evaluates a profile. The file records your value as you gave it. "
            "GSAS-II replaces it with its floor, so it models more axial divergence than "
            "you wrote. The difference is about 4% of the tallest peak on one "
            "synchrotron pattern and too small to see on a laboratory one. To compare "
            "profiles, set both axial terms to 0.001 here and refit."
        ),
    ),
    "GSAS2_INSTPRM_VALUE_MERGED": HelpEntry(
        title="Two axial-divergence values became one",
        description=(
            "GSAS-II models axial divergence with one number, and this instrument holds "
            "two that differ. The writer saves their sum, and GSAS-II splits it evenly. "
            "That is a different low-angle peak shape. Refit here with the two equal, or "
            "refine SH/L in GSAS-II, before you quote a cell or a width from this file."
        ),
    ),
    "GSAS_BANK_COMMENTED": HelpEntry(
        title="A commented-out bank record was used",
        description=(
            "The file has no active bank record, so the reader used a commented one. "
            "GSAS bank records give the axis in centidegrees. The same rows read as "
            "plain text put the axis 100 times too high. If the line was commented out "
            "to disable the bank, the file holds no other bank to read."
        ),
    ),
    "GSAS_EXP_BACKGROUND_NOT_CARRIED": HelpEntry(
        title="A GSAS background function was not converted",
        description=(
            "GSAS offers several background functions, including a reciprocal-Q "
            "expansion for air scatter and interpolation between fixed points. None is a "
            "rietx background. The function number and coefficients stay on the parsed "
            "model and nothing is converted. Choose a background and refine it. An Rwp "
            "you compute is not comparable with the file's until the backgrounds match."
        ),
    ),
    "GSAS_EXP_COORDINATES_SYMMETRY_FIXED": HelpEntry(
        title="A GSAS flag sits on a fixed site",
        description=(
            "The GSAS coordinate flag means refine as symmetry permits. These sites sit "
            "on special positions where symmetry permits no movement, so nothing of them "
            "was free in GSAS either. The reader holds the coordinates. The parameter "
            "count matches the file's."
        ),
    ),
    "GSAS_EXP_HISTOGRAM_NOT_READ": HelpEntry(
        title="A GSAS histogram was only partly read",
        description=(
            "The histogram is single-crystal data, time-of-flight or energy-dispersive "
            "data, or it states no radiation type. Its profile functions number their "
            "coefficients differently from the constant-wavelength ones rietx names. The "
            "histogram stays on the parsed model with its ranges, but its profile "
            "coefficients are left unnamed. Naming them under the wrong order would put "
            "every width on the wrong term. The built structure does not use them, so "
            "there is nothing to do."
        ),
    ),
    "GSAS_EXP_PHASE_MAGNETIC": HelpEntry(
        title="A magnetic phase appears in the GSAS file",
        description=(
            "GSAS types some phases as magnetic. This reader does not read the magnetic "
            "block of a `.EXP` file, so it refuses to build that phase. Its nuclear half "
            "alone would look complete. The cell and sites stay readable on the parsed "
            "model. A magCIF of the structure carries the moments."
        ),
    ),
    "GSAS_EXP_REFINE_FLAG_MERGED": HelpEntry(
        title="A GSAS flag is wider than the structure",
        description=(
            "GSAS has one refine flag for the whole cell and one for a site's three "
            "coordinates, each meaning refine as symmetry permits. Some members of such "
            "a group are held in your structure and others are free. The writer sets the "
            "flag free where any member varies, so the file frees a parameter you held. "
            "Reading the file back gives every member the same flag. Hold or free the "
            "whole group first."
        ),
    ),
    "GSAS_EXP_SPECIES_NORMALISED": HelpEntry(
        title="A GSAS atom type was respelled",
        description=(
            "GSAS writes the scattering type in upper case, and it writes an isotope as "
            "the element, the valence and the isotope number after an underscore. The "
            "reader respelled the type in the standard form, with the mass number in "
            "front for an isotope. The structure holds one spelling, and the original "
            "stays on the parsed model."
        ),
    ),
    "GSAS_EXP_SPECIES_WRITTEN_NEUTRAL": HelpEntry(
        title="A GSAS ion was written as neutral",
        description=(
            "The X-ray scattering table has no entry for this ion, so rietx computed the "
            "neutral atom for it. The `.EXP` file therefore names the neutral element "
            "and the ion's charge is lost. GSAS will scatter from the neutral atom. "
            "Respell the type in GSAS if you want the ion."
        ),
    ),
    "GSAS_EXP_VALUE_NARROWED": HelpEntry(
        title="Written values lost trailing digits",
        description=(
            "A `.EXP` file reads each number from a fixed-width field. A value whose "
            "shortest exact decimal is longer than the field was written to the "
            "precision the field holds. The rounding is normally far smaller than the "
            "refined uncertainty. Displacement parameters are the usual case, because "
            "GSAS stores a different form of them. It matters only if you compare "
            "numbers bit for bit."
        ),
    ),
    "GSAS_FIELD_OVERFLOW": HelpEntry(
        title="A GSAS field holds only asterisks",
        description=(
            "Fortran prints asterisks when a number is too wide for its field. GSAS had "
            "a value here and could not write it. The field is optional, so the reader "
            "treats it as absent. A missing value on the model does not mean the file "
            "left it out, and an overflowed U is read as 0. Take the value from GSAS's "
            "own listing before you quote a number that uses it."
        ),
    ),
    "GSAS_IPARM_FIELD_DROPPED": HelpEntry(
        title="Some instrument records were read and not kept",
        description=(
            "The file holds records or fields with no slot in the instrument model. "
            "Examples are the correlation matrix of the incident-spectrum coefficients, "
            "a checksum with no published algorithm, and labels. The reader names them "
            "once for the whole file. The calibration and the profile that the model "
            "does hold are unaffected."
        ),
    ),
    "GSAS_IPARM_LEGACY_LAYOUT": HelpEntry(
        title="The file used a legacy LANSCE layout",
        description=(
            "The file departs from the layout in the GSAS manual, in a way found in "
            "older instrument files from LANSCE. You called the legacy reader by name, "
            "and it accepted the departure. The standard reader refuses the same file. "
            "Check the values taken against the source of the file, because each finding "
            "names the departure it accepted."
        ),
    ),
    "GSAS_IPARM_PROFILE_DECLINED": HelpEntry(
        title="A peak-shape set was not read",
        description=(
            "A time-of-flight bank can hold several peak-shape sets. Only the default "
            "set is read, so any other set is skipped. A bank with no set at all comes "
            "back with every profile coefficient at zero, and a fit refuses it by name. "
            "So does a bank whose default set is a peak shape this package does not "
            "compute. "
            "Enter the profile yourself, or read it from another file for the same bank."
        ),
    ),
    "GSAS_IPARM_PROFILE_READ": HelpEntry(
        title="Peak-shape coefficients were read in an assumed order",
        description=(
            "The default peak-shape set was read into the instrument. The GSAS manual "
            "names the coefficients but never says that the record holds them in that "
            "order, so the order is an assumption. One cutoff value is read and not "
            "used. Check the values against a known profile before you refine from them."
        ),
    ),
    "GSAS_IPARM_SET_NUMBER_ASSUMED": HelpEntry(
        title="A peak-shape set without its number was read as set 1",
        description=(
            "The file wrote a bank's peak-shape set without the set number that the "
            "GSAS manual puts in column 11. Instrument files written at ISIS do this. "
            "The bank holds no other set, so the set can only be set 1, the default, "
            "and it was read as set 1. Nothing to do. Where a bank also holds a "
            "numbered set, the unnumbered one is skipped instead."
        ),
    ),
    "GSAS_IPARM_TRAILING_ZEROS_READ": HelpEntry(
        title="A number ran past its columns into trailing zeros",
        description=(
            "The reader takes each value from the columns the GSAS manual gives it. "
            "Here the last value on a record ran past its columns, into columns that "
            "belong to no field, and the extra characters are zeros. The number in "
            "the value's own columns and the whole number are the same, so the value "
            "was read. Nothing to do. Any other overrun is still refused."
        ),
    ),
    "GSAS_PRM_FIELD_DROPPED": HelpEntry(
        title="Some parameter-file fields were read and not kept",
        description=(
            "The .prm file holds fields with no place in the instrument model, such as "
            "refine flags, damping controls and profile coefficients beyond the ones "
            "mapped. A frozen calibration has no use for them. They are dropped only "
            "where they sit at a neutral value or are inert for this source, and the "
            "message says what each record held."
        ),
    ),
    "GSAS_PRM_FIELD_NOT_WRITTEN": HelpEntry(
        title="The exported .prm omits part of the instrument",
        description=(
            "This instrument carries something a GSAS .prm file cannot state: a geometry "
            "value away from what reading the file back gives (the kind, the specimen "
            "displacement, transparency or absorption), a Voigt peak shape, an extra "
            "component or a peak equation. The message names each. It names the geometry "
            "only where GSAS-II, which picks one from the number of wavelengths, would "
            "pick the wrong one. Set the named terms in the other program before you "
            "quote a number refined with this file. Reading any such file back into "
            "rietx gives an instrument that states no geometry, with every refine flag "
            "off, so keep your own copy of the full instrument."
        ),
    ),
    "GSAS_PRM_PROFILE_SET_DEFAULTED": HelpEntry(
        title="The bank offered several profile sets",
        description=(
            "A .prm bank can hold more than one profile set, and you named none, so the "
            "reader took set 1. GSAS-II's importer makes the same choice. Only the "
            "pseudo-Voigt function is read. If another set describes your data, name it "
            "with `profile_set=`."
        ),
    ),
    "GSAS_PRM_VALUE_NARROWED": HelpEntry(
        title="Values were shortened to fit the file",
        description=(
            "A .prm file stores numbers in fixed-width fields. Some of your values need "
            "more characters than a field holds, so the writer saved them to the "
            "precision that fits. A converged calibration does this routinely. The "
            "message names the largest change."
        ),
    ),
    "HARMONIC_HELD": HelpEntry(
        title="A harmonic weight was declared but not refined",
        description=(
            "The weight of a declared wavelength harmonic was held, so it did not enter "
            "the fit. The number you see is the value you declared and not a measurement "
            "of the beam. Free the weight in a stage after the profile and the scale "
            "have settled to measure it. Until then, do not quote it as a property of "
            "the beam."
        ),
    ),
    "HIGH_CORRELATION": HelpEntry(
        title="Parameters are strongly correlated",
        description=(
            "Two refined parameters are strongly correlated, so the data constrain their "
            "combination better than either one alone. Each esd is larger than it would "
            "be if the other were known, and already includes that. The two are not "
            "independent measurements. A finding that names more than two joins every pair "
            "that shares a parameter, and gives the lowest and highest |ρ| between any two "
            "of them. identifiability.correlation.rho(a, b) on the result gives any one pair's, "
            "or None where one of the two has no esd. "
            "The finding asks for nothing."
        ),
    ),
    "HISTORY_ATOM_REFERENCES_KEPT": HelpEntry(
        title="Stored reference names no atom",
        description=(
            "Each restraint of a structure must name an atom the phase has. A history "
            "from an earlier release can hold one that names none. It is read as "
            "stored, as 'index 7' where it numbered a missing atom 7. A Rietveld fit or "
            "an edit is refused until you put it right. Up to release 1.14 a "
            "parameter name held the atom's place in the list, so a stored name or stage "
            "pattern may number a missing atom too. It reaches nothing, as before, and "
            "stops no fit. A pattern over the atoms 'O*' reached nothing then. By label "
            "it would reach the oxygens, so it is left out of the plan."
        ),
    ),
    "HISTORY_RESTRAINT_IMAGE_UNSTATED": HelpEntry(
        title="Stored restraint with no single symmetry image",
        description=(
            "Release 1.15 and earlier named the symmetry image in a restraint by a "
            "number. The number counted a list that gets shorter when the atom sits on "
            "a special position. The history reader turns each number into a CIF "
            "symmetry code. It names a restraint here when the file does not say which "
            "image was meant: the number fits two images, or the restraint has a "
            "translation and no operation, or the translation is too long for a code. "
            "The history opens and its curves are drawn as they were. A call that "
            "uses the restraint, such as fit, evaluate or suggest, and an edit are "
            "refused until you set the code. One edit sets the code of every restraint "
            "named."
        ),
    ),
    "HISTORY_MOMENT_ION_UNSTATED": HelpEntry(
        title="Stored moment site with no oxidation state",
        description=(
            "A magnetic form factor depends on the ion, and a bare element label "
            "('Fe') states none. Release 1.14.0 read such a label as the element's "
            "most common ICSD ion and saved it as written; this release refuses a "
            "bare label and picks no ion for it. The history opens as stored and its "
            "saved numbers stay readable, but the next fit, and every other "
            "Refinement.edit, refuses the structure until the ion of each named "
            "site is stated. The message names the ion 1.14.0 fitted the label as, "
            "or says that 1.14.0 refused it, and lists the ions the table carries "
            "for the element. If the record "
            "holds 1.14.0's own note on the site, the message quotes it as "
            "information; it does not choose for you."
        ),
    ),
    "HISTORY_CELL_TIE_CORRECTED": HelpEntry(
        title="Tied cell parameter in a history set to its source",
        description=(
            "The space group makes one cell parameter equal to another, such as b "
            "to a on a tetragonal cell. A history written by an earlier release "
            "stores the two with different values. Every fit of that model built "
            "the tied parameter from its source, so loading reads it that way and "
            "no number the history produced changes. This release refuses "
            "such a cell, so the stored value could not otherwise be refined."
        ),
    ),
    "HISTORY_OTHER_CHANNELS": HelpEntry(
        title="A history step drawn on other points than its fit used",
        description=(
            "`replay` draws a step's model on the points the pattern keeps now. "
            "This step's fit counted other points, most often because an excluded "
            "region was added or removed since. A step made before rietx recorded "
            "its excluded regions cannot say which. The step's Rwp and the drawn curve's are then taken "
            "over two sets of points, so the difference between them says nothing "
            "about the model. The refined values are the fit's. To see the curve "
            "the step had, exclude the regions its fit excluded and replay again."
        ),
    ),
    "HISTORY_CLASHING_STEP_SKIPPED": HelpEntry(
        title="Step in a history file left out for another of the same number",
        description=(
            "Before 1.15, two windows or scripts could write one history at the "
            "same time. Each numbered its next step by its own count, so the file "
            "can hold two different steps under one number. Loading keeps the "
            "later line of each number. The file does not record which program "
            "wrote a line. So the loaded steps can come from both programs, and a "
            "step can follow one it was not made from. A tag or a note can sit on "
            "the other program's step. Each step's own values and "
            "statistics are as they were written. Nothing was deleted, and the "
            "steps left out are still in the file. A copy made to read them can "
            "mix the two programs' steps in the same way."
        ),
    ),
    "HISTORY_EARLIER_TREE_SKIPPED": HelpEntry(
        title="Earlier tree in a history file skipped",
        description=(
            "A history file holds one refinement's tree. Releases before 1.11 "
            "appended a second refinement to a reused history file, so an old file "
            "can hold two or more trees. Loading it returns the last tree, the most "
            "recent run, and skips each earlier one. A refinement continued from the "
            "loaded tree adds its nodes to the last tree. Nothing was deleted, and the "
            "skipped tree's lines are still in the file."
        ),
    ),
    "HISTORY_LAST_LINE_SKIPPED": HelpEntry(
        title="Half-written last step in a history file skipped",
        description=(
            "A history file gains one line per step. This one ends in half a line, "
            "because the program writing it was stopped, or the file was not copied "
            "whole. Every line before it was read. Look at the last step, and run "
            "again what is missing after it. The next "
            "write moves the half line to a file beside the log, whose name ends in "
            ".torn. A damaged line anywhere else is an error, because nobody can say "
            "what was lost there."
        ),
    ),
    "HOLD_BLOCKED_PLAN": HelpEntry(
        title="A hold overrode part of the plan",
        description=(
            "A stage of the plan asked to refine a parameter that you had held. The hold "
            "won, so the parameter kept the value you gave it and has no esd. The run "
            "did what you declared. The plan therefore did less than its name suggests. "
            "If you meant the plan to refine these parameters, release the hold first. "
            "`instrument_calibrate` passes over an X-ray tube's wavelength without this "
            "finding, and `blocked_by_hold` on the stage still lists it."
        ),
    ),
    "HUMP_TOO_NARROW": HelpEntry(
        title="A bank's background hump is narrow",
        description=(
            "On a time-of-flight bank, a declared background hump is narrower than four "
            "of the bank's instrumental peak widths at its flight time. At that width it "
            "may be a reflection with no cell or structure behind it. A free hump improves "
            "Rwp whether or not anything is there. A real unindexed line needs a second "
            "phase. Both widths are in µs. A hump given no width keeps the 5.0 default, "
            "read there as 5 µs, and this reports that too. The factor of 4 is applied "
            "unmeasured on a bank, so compare the hump's width with the reflections near it "
            "yourself. A bank's residual peaks are in `FitReport.tof_residual_peaks`. An "
            "angle-scanned pattern gets no such warning: "
            "`RefinementResult.hump_width_ratios` holds its humps' widths."
        ),
    ),
    "INDEX_ABSTAINED": HelpEntry(
        title="No candidate cell was found",
        description=(
            "The search listed no cell in the systems it covered. That is evidence only "
            "where the search finished: `search_complete` says so for each system. A "
            "search cut short by its budget, a volume or axis limit below the true cell, "
            "or too few lines gives the same empty list."
        ),
    ),
    "INDEX_BRAVAIS_AMBIGUOUS": HelpEntry(
        title="Lattice symmetry is not settled",
        description=(
            "The lattice reads as a higher symmetry only at a loose tolerance, or two "
            "symmetry tools disagree about it at their tightest settings. This is what "
            "pseudosymmetry looks like. The reported system is the lower one, which is "
            "the safe reading. Refine in the lower symmetry and test the higher one "
            "against the data."
        ),
    ),
    "INDEX_BUDGET_EXHAUSTED": HelpEntry(
        title="The time limit cut the search short",
        description=(
            "The whole-run time limit ended the search, or the validation fits used up "
            "their share of it. Some systems were searched in part, some were never "
            "reached, and some candidates were not validated, or not checked for another "
            "cell that fits as well. A missing cell or a "
            "missing system is then no evidence of absence. Raise the limit, or narrow "
            "the systems to where the cell can live."
        ),
    ),
    "INDEX_CANDIDATES_TRUNCATED": HelpEntry(
        title="The candidate list was cut to a maximum",
        description=(
            "The search found more distinct lattices than the list reports, so "
            "lower-ranked cells are left out. The limit exists because each reported "
            "candidate costs a validation fit. An engine that returned a full pool may also "
            "have held more. The limit keeps cells found by two engines before cells found "
            "by one, so the message names each engine and crystal system whose own first "
            "cell is left out. The omitted cells were never judged and rejected. Raise "
            "`max_candidates` to see further down the ranking."
        ),
    ),
    "INDEX_DATA_INSUFFICIENT": HelpEntry(
        title="Data cannot support an indexing search",
        description=(
            "The peak list has fewer than four usable lines, too few to test even a "
            "cubic cell, so no search ran. Extend the 2θ range or count for longer."
        ),
    ),
    "INDEX_DOMINANT_ZONE": HelpEntry(
        title="Lowest lines carry large indices on one axis",
        description=(
            "No cell was found with the standard table of indices, but one appeared when "
            "larger indices were allowed. This happens when one cell axis is much "
            "shorter or longer than the others, so the lowest observed lines have large "
            "indices along it. The lines that would pin that direction lie below the "
            "measured range or are too weak to detect. Measure to lower angle, or use "
            "the dichotomy engine, which assumes no index limit."
        ),
    ),
    "INDEX_GEOMETRIC_AMBIGUITY": HelpEntry(
        title="Different lattices give the same line positions",
        description=(
            "At least one other lattice explains the observed line positions as well as "
            "this one. A powder pattern records only the length of each reciprocal "
            "vector, so the information that separates the lattices is absent from the "
            "measurement. Neither cell can be quoted with confidence. Look for the "
            "reflections that only one of the lattices predicts, at the 2θ positions "
            "listed."
        ),
    ),
    "INDEX_INLIER_RETRY": HelpEntry(
        title="The search was run again, accepting a cell that leaves lines unindexed",
        description=(
            "The default run found no lattice that two engines agree on while a cell "
            "could leave at most two search lines unindexed. The search ran again, "
            "accepting a cell that indexes at least 60 % of the search lines and the five "
            "strongest. That is the reading of a list that carries foreign lines: an "
            "impurity, a container halo or unresolved shoulders. The answer rests on the "
            "second rule, so read each candidate's `n_search_unindexed` and "
            "`unindexed_two_theta`. A cell that leaves the weak lines is the phase, and "
            "the residue is a second phase or the picker's junk. Pass `n_unindexed='inliers'` "
            "to search this way from the start, or an integer to forbid the retry."
        ),
    ),
    "INDEX_MULTIPLE_SOLUTIONS": HelpEntry(
        title="More than one cell passes every check",
        description=(
            "Two or more candidate lattices each satisfy the full confidence gate. The "
            "evidence does not choose between them, so no single cell is returned. "
            "Naming one would be a guess with a confidence attached. Compare their "
            "figures of merit, and their validation fits where neither cell predicts "
            "every reflection of the other (a candidate's `supercell_checks` says), since "
            "such a cell fits at least as well. Extend the 2θ range, because one "
            "high-angle reflection often separates them."
        ),
    ),
    "INDEX_NOT_VALIDATED": HelpEntry(
        title="Candidates were not checked against the pattern",
        description=(
            "No whole-pattern fit ran, or every one that ran stopped with an error, so no "
            "candidate was tested against the whole profile. The figure-of-merit panel sees only the strongest lines. It is "
            "blind to impurity peaks and to reflections a cell predicts where the "
            "pattern has none. Every candidate is capped below high confidence. "
            + _MEDIUM_MEANS + " To "
            "validate them, pass the data and the instrument and leave `validate` on. "
            "Where the fits stopped with an error, read it first, then check "
            "the pattern, `two_theta_limits` and the instrument."
        ),
    ),
    "INDEX_PREDICTED_BUT_ABSENT": HelpEntry(
        title="The cell predicts lines the pattern lacks",
        description=(
            "Inside de Wolff's window (up to the 20th usable line), this lattice "
            "predicts lines that no extinction could remove where the picker's envelope "
            "shows nothing. An oversized cell does this, because it has a translation it "
            "is not using, and M₂₀ cannot see it. The code caps the grade and never "
            "refutes: a correct cell's weak general reflections below detection count "
            "too. Glides and screws are left out of the count, so a correct cell reads "
            "near 0: 0 on synthetic Si, a synthetic tetragonal set and the "
            "round-robin corundum, 2 on the round-robin magnetite and PbSO₄, against 7 to 79 for "
            "the wrong cells tested (Si's cubic I √2·a₀ 11–12, cubic P 2a₀ 76–79); "
            "measured on those patterns, untested beyond them. Do not check it with "
            "Rwp: a converged fit of a cell that predicts every reflection of another "
            "fits at least as well (0.164 against 0.164 for a doubled cell on rietx's "
            "synthetic LaB6 pattern). Without a peak list the "
            "count is the fitted background's, over the whole range. Absences that "
            "sit only above the window are reported at info level and cap nothing. "
            "Compare the "
            "smaller cell that indexes the same lines, and run the extinction screen "
            "before you reject this one."
        ),
    ),
    "INDEX_PRIOR_USED": HelpEntry(
        title="A declared prior steered the search",
        description=(
            "You supplied a cell, a crystal system or a space group as a prior. A prior "
            "changes the order of the search and seeds one engine. Every search range "
            "stays as declared, and a prior outside the axis box is never checked. A "
            "prior-only cell is listed after the ranked cells with its grade lowered. "
            "Treat it as your hypothesis tested against the lines."
        ),
    ),
    "INDEX_SEARCH_INCOMPLETE": HelpEntry(
        title="A search did not finish its domain",
        description=(
            "An engine stopped before it exhausted its search domain. It ran out of time "
            "for a system, outgrew a size limit on its grid, or was stopped by the "
            "overall time limit. Finding no cell there is then no evidence that none "
            "exists. More time helps only when time was the cause. A size limit is eased "
            "by narrowing the search. A trial-and-error search names the lattice "
            "centrings a stopped system never entered: a cell with one of them cannot "
            "be among its candidates."
        ),
    ),
    "INDEX_SHIFT_ALLOWANCE": HelpEntry(
        title="Search tolerance widened for a 2θ shift",
        description=(
            "No systematic 2θ shift was measured, so the search assumed one and widened "
            "its matching window. Without that, a zero-point shift or specimen "
            "displacement can leave the true cell unindexed. The cell found in a widened "
            "window absorbs the shift. Refit the winner with a shift template and quote "
            "that cell."
        ),
    ),
    "INDEX_SHIFT_DETECTED": HelpEntry(
        title="A systematic 2θ shift follows one cause",
        description=(
            "The line positions show a systematic 2θ shift, and one physical template "
            "fits it clearly better than the others. The causes differ in how they "
            "change with angle. Folding the shift into the cell biases the cell, so carry "
            "the template into the cell refinement. A displaced specimen shifts lines as "
            "an instrument error does. Check the shift on a standard before you correct "
            "the instrument."
        ),
    ),
    "INDEX_SHIFT_FROM_PAIRS": HelpEntry(
        title="A 2θ shift was measured from line pairs",
        description=(
            "The size of a systematic 2θ shift was measured from pairs of harmonic "
            "reflections in the peak list, with no reference positions. That size set "
            "the search window. The pair method fixes the amplitude but cannot name the "
            "cause, because a zero-point shift and a specimen displacement agree on the "
            "pairs about equally well. Reference positions, from an internal standard "
            "or a known cell, can tell them apart."
        ),
    ),
    "INDEX_SHIFT_MODEL_AMBIGUOUS": HelpEntry(
        title="A 2θ shift is present, cause unclear",
        description=(
            "The pattern shows a systematic 2θ shift, but the candidate causes fit about "
            "equally well over this range. The size of the shift is measured. Its cause "
            "is unidentified, so do not correct an instrument fault from these data. The "
            "cell is safe to within the spread between the competing templates. Measure "
            "to higher angle, where they separate."
        ),
    ),
    "INDEX_SINGLE_ENGINE": HelpEntry(
        title="Only one indexing engine ran",
        description=(
            "Confidence in an indexed cell comes from independent engines agreeing on "
            "it. With one engine, every candidate grades low by construction. Low here "
            "means unconfirmed and says nothing against the cell. Run the default engine "
            "set to get a graded answer. A single-engine run is a probe."
        ),
    ),
    "INDEX_SUPERCELL_REFUTED": HelpEntry(
        title="A smaller cell explains the same lines",
        description=(
            "This lattice indexes every observed line that a higher-ranked candidate "
            "indexes, and it predicts more lines than that candidate does. The extra "
            "lines it predicts, which no extinction could remove, are seen no more often "
            "than chance would place them. So it ranks below the smaller cell. A real "
            "superstructure with extra lines too weak to pick escapes this test. Check "
            "the pattern at the listed positions if the chemistry suggests one. "
            "Measured: it refutes Si's cubic I √2·a₀ (0 of 12 extra lines seen) and "
            "kept every truth tested as a child, the lowest at p = 0.0072; on the "
            "finished acceptance searches it put brucite's and 11-BM NAC's truths "
            "first. Untested beyond those patterns. A cell whose own lines are seen more "
            "often than the smaller cell's is never refuted: an oversized cell cannot "
            "do that. On dense low-symmetry patterns chance alone covers most of the "
            "range, and three synthetic truths were refuted before this rule."
        ),
    ),
    "INDEX_SYSTEMS_NOT_COVERED": HelpEntry(
        title="Some crystal systems were not searched",
        description=(
            "The search covered only some crystal systems. A failure to find a cell "
            "means only that none was found in those systems. It says nothing about the "
            "specimen, and it is no evidence of a mixture. Where the list has enough lines "
            "to determine a cell in a missing system, search it before you draw a "
            "conclusion. Where it has too few, the message says so, and more lines are "
            "the remedy. Where the list supports no search at all, nothing was searched, "
            "and INDEX_DATA_INSUFFICIENT says why."
        ),
    ),
    "INDEX_VALIDATION_FAILED": HelpEntry(
        title="The validation fit of a candidate failed",
        description=(
            "The whole-pattern fit that validates this candidate raised an "
            "error, so nothing was measured for it. The candidate is neither supported "
            "nor refuted, and `validation_raised` caps its grade. Read the error "
            "first. If every candidate fails alike, check what the fits share: "
            "the pattern, `two_theta_limits` and the instrument."
        ),
    ),
    "INDEX_VOLUME_TOO_LARGE": HelpEntry(
        title="The cell predicts many more peaks than observed",
        description=(
            "The cell volume is over 1.5 times Smith's (1977) estimate for the lines "
            "observed. A cell that large predicts many more lines than the pattern "
            "shows down to its 20th line (its last on a shorter list). The grade is "
            "capped at medium, since a true cell exceeds the bound when fewer than "
            "about half its lines were picked. The search "
            "stops at the same bound, so a cell this large is reported only under a "
            "declared `max_volume` above it. Check the peak list for missed weak lines "
            "first, since each one raises the estimate. Otherwise narrow `max_volume` "
            "to the envelope `assess_peak_list` supplied, which drops the cell, or "
            "measure more lines."
        ),
    ),
    "INDEX_VOLUME_TOO_SMALL": HelpEntry(
        title="The cell is under 15 Å³",
        description=(
            "The cell volume is below 15 Å³, so the grade is capped at medium. The "
            "search keeps that floor unless you lower `min_volume`, and lowering it does "
            "not remove this caveat. A wrong "
            "wavelength scales every volume by its cube, so check it first. Then compare "
            "the cell with each larger candidate that indexes the same lines, or read "
            "`formula_units` under a declared formula. A few real cells are this small: "
            "the primitive cell of copper or iron holds one atom in about 11.8 Å³, and "
            "some high-pressure phases are as small."
        ),
    ),
    "INDEX_WEAK_LINE_RETRY": HelpEntry(
        title="The search was run again without the weak lines",
        description=(
            "The full peak list, inlier retry included, gave no lattice that two "
            "engines agree on. The lines under 5 % of the strongest were set aside and "
            "the search ran again on the rest. This is the second attempt of the 2004 "
            "indexing round robin (Bergmann et al.). If that search found agreement, "
            "the candidates are its own, ranked and scored on the kept lines only. "
            "Otherwise they are the full list's. A trace second phase, or a peak the "
            "picker split, adds weak lines the host's cell cannot index. Check the "
            "set-aside lines against the leading candidate's predicted positions. A line "
            "it does not predict is a second phase, a picker's artefact or an ordering "
            "line of a supercell. A supercell of the leading cell predicts the last kind. "
            "Declaring "
            "`n_unindexed` forbids both retries."
        ),
    ),
    "INSTRUMENT_WIDTH_HELD": HelpEntry(
        title="Instrument width terms held beside specimen widths",
        description=(
            "The plan freed an instrument width and a specimen width with the same "
            "angular shape: U with the Gaussian strain or size, X with the Lorentzian "
            "size, Y with the Lorentzian strain or a Stephens anisotropic strain "
            "block. The data fix only each pair's sum, so "
            "the last stage held the instrument width at the value an earlier stage "
            "left, or at its start. The message names that stage. The specimen widths "
            "are the remainder of a split that the plan's stage order chose. Two starts "
            "can disagree on them by several of their own esds, so they are not a "
            "measurement of the specimen. To measure them, calibrate the instrument on a "
            "standard with the `instrument_calibrate` plan, load it with "
            "`load_instrument_profile`, and refine the sample with `sample_refine`."
        ),
    ),
    "JANA_CONSTRAINTS_NOT_CARRIED": HelpEntry(
        title="Jana's constraint commands were not carried",
        description=(
            "The REFINE section of the .m50 holds constraint commands, which tie or "
            "fix parameters beyond the .m40 refinement keys. "
            "The reader applies none of them. Tie or hold those parameters yourself to "
            "reproduce the Jana protocol."
        ),
    ),
    "JANA_COORDINATES_SYMMETRY_FIXED": HelpEntry(
        title="Jana coordinate keys on symmetry-fixed coordinates",
        description=(
            "A site's only coordinate keys are on coordinates its symmetry fixes, for "
            "example x, y and z on an inversion centre, or z at (x, y, 0). Those keys "
            "name no coordinate that can refine. Nothing to do."
        ),
    ),
    "JANA_KEYS_MAY_BE_IGNORED": HelpEntry(
        title="Jana's refinement keys may not be the refined set",
        description=(
            "Jana's automatic mode ignores the .m40 refinement keys of everything but "
            "scales and occupancies, and the Jana98 manual gives it as the default. The "
            ".m50 did not switch it off, so the keys kept on the model may not be the "
            "set the Jana run refined. Check the run's protocol before reusing it."
        ),
    ),
    "JANA_NOT_CARRIED": HelpEntry(
        title="Parts of a Jana set were not carried",
        description=(
            "The message lists what the Jana files state that the structure does not "
            "hold: the .m50 cell, taken where the .m41 states none for the "
            "phase; a stated neutron scattering length or tabulated form factor, which "
            "rietx replaces with its own; and the number of .m40 lines after the declared atoms. Where the .m50 cell "
            "was taken, check that it is the cell the run refined."
        ),
    ),
    "JANA_PRINTED_DIGIT_REPAIRED": HelpEntry(
        title="A Jana value was read within its last printed digit",
        description=(
            "Each number in a Jana file stands for any value within half a unit of its "
            "own last printed digit. An occupancy that lies that close to a full site is "
            "read as full, and a `U^ij` that lies that close to the form its site's "
            "symmetry allows is moved onto it, as the CIF reader does. Further off, a "
            "tensor or an occupancy above full is refused, naming the site, and an "
            "occupancy below full is read as a partial site. The message names the "
            "sites; where an occupancy is printed to few digits, check that the site is "
            "meant to be full."
        ),
    ),
    "K_SEARCH_AT_CHANCE": HelpEntry(
        title="No propagation vector stands above chance",
        description=(
            "The k-search scored every propagation vector on its grid against the "
            "unexplained peaks and held each score to Boole's bound: the score that no "
            "vector on the grid reaches by chance more often than alpha (0.01 by default), "
            "whatever the correlation between vectors. No vector reaches it, so the "
            "positions do not establish any of them. A vector with a third in it, such as "
            "(1/3, 1/3, 0), is not on the default grid, and its own peaks can end here: "
            "search strata=rietx.indexing.kvector.kgrid_strata(group, denominator=48) as "
            "well. The ranked list is still returned, "
            "each row with its adjusted p, and each row is a hypothesis. More peaks, a "
            "second pattern of the same specimen, a temperature series, or a vector known "
            "from elsewhere can settle it. A moment or modulation model that also fits "
            "intensities can test one row at a time."
        ),
    ),
    "K_SEARCH_CROWDED": HelpEntry(
        title="The unexplained peaks crowd the nuclear lines",
        description=(
            "The peaks the k-search kept sit nearer the nuclear lines than peaks placed at "
            "random outside the windows would: a one-sided Kolmogorov-Smirnov test of each "
            "peak's distance to its nearest nuclear line gives a p below alpha. That is "
            "what an imperfect nuclear profile leaves: a peak width, shape, asymmetry or "
            "zero the model has wrong puts shoulders beside the lines, and a vector scored "
            "on them describes the misfit. A real propagation vector whose satellites sit "
            "close to nuclear lines, a long period a few grid steps from the zone centre, "
            "gives the same crowding, so the test does not rule one out. Refine the nuclear "
            "profile until the residue is flat beside the lines and search again, or test "
            "the vector by refinement. The rows are returned either way."
        ),
    ),
    "K_SEARCH_CUT": HelpEntry(
        title="The budget stopped the k-search before it covered the grid",
        description=(
            "The k-search reads its budget (a count of vectors scored by default, or a "
            "time limit the caller chose) before every block of vectors, and the "
            "budget ran out first: one stratum was cut part-way, or some strata were not "
            "started. The rows and the chance level cover exactly the vectors scored. A "
            "vector in the part not searched could score above every row listed, so the "
            "ranking is not a search of the grid. Pass budget=\"full\" for an unbounded "
            "search, or restrict strata= to strata chosen before the search. A stratum "
            "chosen from this ranking makes every adjusted p too small, because the bound "
            "counts only the vectors scored."
        ),
    ),
    "K_SEARCH_FEW_PEAKS": HelpEntry(
        title="Too few unexplained peaks to establish the leading propagation vector",
        description=(
            "The best vector matches every unexplained peak and still scores under the "
            "chance threshold. Its adjusted p, the bound on how often a vector with as "
            "many satellite lines matches this many peaks this well by chance, is above "
            "alpha, so the search neither finds such a vector nor rules it out. A vector with fewer lines, such as a special point, "
            "would score higher on peaks that sat on its satellites, and the ranking shows "
            "that none does. Measure more peaks (longer counting, a paired pattern), or "
            "search only a stratum named before the search by a symmetry argument or "
            "another measurement."
        ),
    ),
    "K_SEARCH_NO_PEAKS_KEPT": HelpEntry(
        title="No unexplained peak was left for the k-search to score",
        description=(
            "The k-search sets aside every peak within one nuclear FWHM of a nuclear "
            "line, since by position a satellite there cannot be told from the line's "
            "shoulder. Here that left no peak (or none was passed), so the search "
            "returned before scoring any propagation vector: there are no rows, and "
            "best_or_none() is None. That is not a finding of no magnetic order. k = 0 is "
            "not on the search grid, because a k = 0 structure puts its magnetic intensity "
            "on the nuclear lines, so unexplained intensity there is what k = 0 order "
            "leaves. A nuclear profile the model has wrong, or a long period close to the "
            "zone centre, leaves the same. Test a k = 0 magnetic model by refinement, or "
            "refine the nuclear profile until the residue beside the lines is flat and "
            "search again."
        ),
    ),
    "K_SEARCH_PARTNER": HelpEntry(
        title="The cell's metric pairs this propagation vector with another",
        description=(
            "A near-symmetry of the cell's metric, within the tolerance passed, maps this "
            "propagation vector onto another one that no symmetry of the space group "
            "relates to it. The satellites of this vector and of vectors near the other "
            "one can then agree within a match radius, so the positions alone may not say "
            "which the peaks belong to. On a pseudo-tetragonal cell the swap of the two "
            "near-equal axes is the usual case. Score the other vector and its "
            "neighbourhood, and keep every vector that matches as a hypothesis. A moment or "
            "modulation model, which reads intensities, or a sharper instrument separates "
            "them. On a k-search result it rides only when the top row clears alpha."
        ),
    ),
    "K_SEARCH_UNCONFIRMED": HelpEntry(
        title="A propagation vector clears chance, and positions do not confirm it",
        description=(
            "The leading propagation vector of the k-search scores above Boole's bound: "
            "its adjusted p is at most alpha, so peaks placed at random would rarely match "
            "this well. Positions still do not confirm a vector. Peaks a profile misfit "
            "leaves are not placed at random, and a vector near a partner image of the "
            "metric can match the same peaks. When peaks are left unmatched, the true "
            "vector may be one the grid does not hold, such as (1/3, 1/3, 0): search "
            "strata=rietx.indexing.kvector.kgrid_strata(group, denominator=48) as well. "
            "So best_or_none() returns None, and the "
            "message names the vector and its adjusted p. Declare it as "
            "Phase.propagation_vector and refine a moment or modulation model against the "
            "whole profile; test every row that clears, and its partners, the same way."
        ),
    ),
    "K_VECTOR_UNSEPARATED": HelpEntry(
        title="Two propagation vectors fit equally well",
        description=(
            "The two best candidate propagation vectors differ in fit quality by less "
            "than the gap that counts as a tie. Fit quality is ΔBIC against the nuclear "
            "fit, counting N/f² observations: N fitted points and f the Bérar-Lelann "
            "factor, since neighbouring points of one peak share their misfit. The data "
            "do not choose between them, so the winner is not established. Treat both as "
            "open. Look for reflections that one vector predicts and the other does not."
        ),
    ),
    "LANDE_G_ASSUMED": HelpEntry(
        title="Landé g taken from the free ion",
        description=(
            "The site's species states its magnetic ion but nothing states its Landé "
            "g, which a rare-earth or actinide ion needs. The package used the "
            "Hund's-rule value for the free ion. The magnetic form "
            "factor of a rare-earth or actinide ion depends on g, so a different value "
            "changes the calculated intensities and the refined moment. State g for the "
            "site if you know the value in the compound."
        ),
    ),
    "LAUE_CLASS_NOT_SEPARABLE": HelpEntry(
        title="The leading class spans more than one Laue class",
        description=(
            "The space groups the leading extinction class admits fall in more than one "
            "Laue class. They share every position and absence and differ only in which "
            "reflections are equivalent, which sets the intensity partition inside "
            "overlapped multiplets. A powder pattern does not expose that. Carry one "
            "structure solution per Laue class, not one per group."
        ),
    ),
    "LEBAIL_ALTERNATION_STOPPED": HelpEntry(
        title="The Le Bail passes stopped",
        description=(
            "A Le Bail fit alternates between extracting intensities and refining the "
            "other parameters. The alternation stops at a fixed point when Rwp no longer "
            "falls. If a pass raised Rwp, or the pass limit arrived while Rwp was still "
            "falling, the answer depends on the starting state. The kept pass is the "
            "best one. Where the limit stopped it, allow more passes. The passes "
            "also stop at one whose Rwp is above the background alone's. Compare the two "
            "numbers. A start with the cell or the widths too far off does this, and "
            "`pawley` mode can fit from it. A phase too weak to see can do it with its "
            "cell right."
        ),
    ),
    "LEBAIL_CYCLES_AT_CAP": HelpEntry(
        title="A Le Bail partition hit its cap",
        description=(
            "The partition solves for the intensities until they stop moving, under "
            "the cap `lebail_cycles`. A partition in the last stage reached the cap first, so "
            "the intensities and any width that depends on them are not settled. "
            "Raise `lebail_cycles` on the stage."
        ),
    ),
    "LOW_ANGLE_ASYMMETRY_UNCALIBRATED": HelpEntry(
        title="The lowest lines are magnetic, so nothing checks the asymmetry",
        description=(
            "A magnetic-only line the data sees lies below every nuclear-only one. Lines "
            "of different phases within 0.4 of the narrower line's width are read as one "
            "line, magnetic or nuclear by its share of magnetic intensity, and the message "
            "says which lines those are. A line too weak to see does not "
            "join two lines that are further apart than that. Where a phase's intensities are extracted (Le Bail "
            "or Pawley), the share of a line that holds a magnetic and a nuclear member "
            "is not known, since the fit puts their intensity where the data leave it: "
            "such a line is neither called "
            "magnetic nor taken as the nuclear-only anchor, and when it is the lowest "
            "line the finding still comes and says so. The share is known after all when "
            "exactly one phase of the line is in Pawley mode and each Rietveld phase "
            "of it has a seen line of its own elsewhere, nuclear-only for the nuclear "
            "intensity it brings and magnetic-only for the magnetic. The "
            "axial asymmetry of a constant-wavelength pattern is largest at low angle, "
            "and a magnetic line's shape also carries the moment's form factor and any "
            "magnetic broadening, so no nuclear-only line in this sample says how much "
            "asymmetry the instrument has there. An asymmetry refined against those "
            "lines, or left at a value that misses them, moves the moment without "
            "saying so. The finding lists each such line's position shift (the best-fit "
            "rigid shift of the drawn profile, observed minus drawn, with its "
            "counting-noise esd; not a centroid, which depends on the window and on "
            "the line's asymmetry), the shift at the first nuclear-only line, "
            "and what a cot 2theta shape through the "
            "magnetic lines predicts there. `value` is the lowest line's shift in "
            "degrees. It decides nothing: one tied asymmetry refined on such a "
            "pattern has matched the lowest line on one sample and drawn a tail the "
            "line lacks on another."
        ),
    ),
    "MAGNETIC_FORM_FACTOR_COMPUTED_TAIL": HelpEntry(
        title="Magnetic form factor on its computed tail",
        description=(
            "Each of Brown's magnetic form-factor rows is a fit over a stated "
            "range of s = sinθ/λ: 0–1.5 Å⁻¹ for his 3d, 4d and actinide rows, "
            "0–1.2 Å⁻¹ for his rare-earth rows. Past it a row is blended over "
            "0.2 Å⁻¹ onto a free-ion curve computed for rietx on the row's own "
            "footing (labelled computed, not peer-reviewed), which runs to "
            "s = 6 Å⁻¹. The fit's reflection list reaches past the range for "
            "the rows named. Out there a crystal's form factor departs from "
            "any free ion's: covalency expands the density, and the aspherical "
            "⟨j4⟩ term the dipole approximation drops can exceed ⟨j0⟩. "
            "Little rests on it: past Brown's ranges f² is 6 × 10⁻⁵ (Mn²⁺) "
            "to 7 × 10⁻³ (Nd³⁺) of its low-angle value, so this is a record "
            "and nothing is owed."
        ),
    ),
    "MAGNETIC_SITE_CHARGE_NOT_STATED": HelpEntry(
        title="X-ray scattering factor of a moment site with no charge",
        description=(
            "A site that carries a moment has a bare element species ('Fe'). On an "
            "X-ray pattern its scattering factor is the neutral atom's, the reading "
            "of a bare symbol in the International Tables and every Rietveld program, "
            "while its magnetic form factor reads the moment's ion. This is a record: "
            "write the species with its charge ('Fe3+') if the ion's X-ray scattering "
            "factor is wanted."
        ),
    ),
    "MAGNETIC_P1_MISMATCH": HelpEntry(
        title="Magnetic phase disagrees with its own P 1 list",
        description=(
            "The phase was restated with every atom of its cell listed, each with its "
            "own moment, and the two statements gave different reflection intensities. "
            "They are one structure, so they must agree to rounding: the difference "
            "means the package's bookkeeping of one of them is wrong, and a fit or an "
            "export of the phase would carry that error. Sites are first placed exactly "
            "on their special positions, so coordinates printed a few 1e-5 off are not "
            "the cause. The message gives the largest difference and the line it is "
            "on. A fit of the phase is refused: do not fit it, compare restate_in_p1() "
            "of it with the phase by hand, and open an issue. Fitting the P 1 "
            "restatement is no way round it, since that holds every parameter. Writing "
            "it to a magnetic CIF or a TOPAS file is refused unless verify=False. At "
            "read and write the lines are compared to d = 1 Å; a fit whose data reach "
            "lower compares them, once, down to the data's lowest d or 0.5 Å."
        ),
    ),
    "MAGNETIC_P1_CHECK_CAPPED": HelpEntry(
        title="Magnetic phase checked only down to 0.5 Å",
        description=(
            "The fit's data reach a d-spacing below 0.5 Å. The magnetic phase was "
            "checked against its own P 1 list down to 0.5 Å only, so the lines below "
            "were fitted unchecked. The cap is there for cost, which grows as the "
            "inverse cube of d, and magnetic scattering is weak that far out. "
            "The message gives the data's lowest d and the d checked to. If the data "
            "really reach that far, build the Refinement (or SequentialRefinement, "
            "JointRefinement) with magnetic_check_to_data_dmin=True to check down to "
            "it. A lowest d far below what the instrument measures usually means a "
            "wrong wavelength or calibration."
        ),
    ),
    "MAGNETIC_P1_CHECK_SKIPPED": HelpEntry(
        title="Magnetic phase not compared with its P 1 list",
        description=(
            "An atom of the magnetic phase is of an element with no tabulated "
            "neutron scattering length (Sears 1992), so the model that compares "
            "the phase with its own P 1 list cannot be built, and the "
            "comparison was not run. Nothing was found wrong: the phase reads, "
            "writes and fits as it would have, and the test for atoms counted "
            "twice was run and reports what it finds as MAGNETIC_SITES_OVERLAP. "
            "The message names the element. To have the "
            "comparison, run it on a copy of the phase with a tabulated element "
            "on that site and keep the phase as it is. At a read the code can also "
            "mean that the model refuses the phase for another reason, which the "
            "message gives: neither test was run, and a fit refuses the phase too."
        ),
    ),
    "MAGNETIC_SITES_OVERLAP": HelpEntry(
        title="Two atoms of the cell on one point",
        description=(
            "Two or more atoms of the magnetic phase's cell lie within 0.3 Å of one "
            "another and their occupancies add up to more than one, so all are counted "
            "where at most one atom can be. The usual cause is one orbit listed twice under two "
            "labels, or two species placed on one site each at full occupancy. A single "
            "site can do it too: a little off a special position, it overlaps its own "
            "image. It then belongs on that position, or is split about it and needs a "
            "lower occupancy. A site "
            "split over two nearby positions with occupancies adding to one is not "
            "reported."
        ),
    ),
    "MAGNETIC_SUBGROUP_PREFERRED": HelpEntry(
        title="A subgroup fits better than the winner",
        description=(
            "After the ranking chose a winner, a maximal magnetic subgroup of it was "
            "refitted from the winner's solution. It fitted better by more than the tie "
            "width, in ΔBIC counting N/f² observations (N fitted points, f the winner's "
            "Bérar-Lelann factor). The ranking had not treated the subgroup as a "
            "competitor, so the "
            "ranked list is unchanged. The data prefer the lower symmetry, and you "
            "choose between the two by hand."
        ),
    ),
    "MAGNETIC_WIDTH_UNMEASURED": HelpEntry(
        title="Magnetic broadening not measured",
        description=(
            "A freed magnetic broadening term came back with too little support to "
            "quote, or with no error estimate. Such a term can be separated only where "
            "the ratio of magnetic to nuclear intensity changes from one reflection to "
            "the next, for example in satellites with no nuclear counterpart. Elsewhere "
            "it is not a coherence length. A correlated width can still move the moment: "
            "`RefinementResult.magnetic_width_rungs` holds the moment with the widths "
            "held and with them free, when the plan fitted both. The bar of three error "
            "bars was tried for a width on calculated patterns only, and is untested on "
            "measured ones."
        ),
    ),
    "MAGNETIC_WIDTH_UNMODELLED": HelpEntry(
        title="Magnetic peaks too narrow, moment lowered",
        description=(
            "The residual under the magnetic reflections is negative at the peak centres "
            "and positive in both tails, and the nuclear-only reflections do not show "
            "it. The calculated magnetic peaks are narrower than the observed ones. The "
            "fit compensates by lowering the moment, so the refined moment is biased "
            "low. Free the magnetic broadening with `plan=\"magnetic_width\"` and refit. "
            "The check was measured on Cr2WO6 and LaMnO3, and is untested beyond them. An "
            "impurity or a wrong peak shape under the magnetic lines could look the same."
        ),
    ),
    "MICROABSORPTION_SKIPPED": HelpEntry(
        title="Microabsorption correction not applied",
        description=(
            "A particle radius was given for at least one phase, but the correction "
            "could not run. Typical causes are a phase with no radius, no wavelength, or "
            "no attenuation table for the source, or a phase with no weight fraction "
            "(no reflection in range, or a scale a stage held), which the mixture's mean "
            "attenuation needs. A phase fitted by Pawley inside a Rietveld fit has no "
            "weight fraction either. A phase with a calibrated cell mass (PONKCS) has "
            "no composition, so its attenuation is unknown. The correction cannot run "
            "while either is in the model. Without the correction "
            "the fractions of strong and weak "
            "absorbers are biased. Supply a radius for every phase from microscopy or "
            "particle-size analysis, and not from peak broadening; for an unmeasured phase, "
            "reach one of its reflections or remove it. With a structure-free phase, "
            "quote the fractions uncorrected, with that caveat."
        ),
    ),
    "MODULATION_MORE_THAN_ONE_VECTOR": HelpEntry(
        title="More than one modulation vector",
        description=(
            "Phase.modulation holds one vector. A structure with two has mixed "
            "satellites at q1 ± q2 that nothing in rietx computes yet. Two vectors that "
            "a symmetry operation relates, such as (α,0,0) and (0,α,0) in a tetragonal "
            "group, can come from domains that each carry one, or from one crystal. "
            "If the pattern shows no satellite at q1 ± q2 of two such "
            "vectors, declare one, and the reflection list generates the satellites of "
            "every arm. Otherwise rietx cannot fit all of the phase's satellites yet."
        ),
    ),
    "MODULATION_WITH_PROPAGATION_VECTOR": HelpEntry(
        title="Modulation beside a propagation vector",
        description=(
            "Phase.propagation_vector is a commensurate k that no fit moves, and "
            "Phase.modulation declares a "
            "vector whose free components refine. One order label serves both, so on one phase "
            "the satellites of k would be drawn at the positions of q. Declare one. "
            "A phase that really has both cannot be "
            "fitted whole yet on this cell. "
            "In the supercell of k the satellites of k are main reflections, so "
            "declare that cell with the modulation alone, its q in that cell's axes."
        ),
    ),
    "MOMENT_ANGLE_STATIONARY": HelpEntry(
        title="Moment angle sits where the pattern is even in it",
        description=(
            "A moment angle finished at a direction the pattern is even about. That is "
            "a direction the site symmetry fixes, or one the powder average cannot tell "
            "from its mirror image, such as a moment at 90° to the axis of a uniaxial "
            "structure (Shirane 1959), whatever the site symmetry. The test finds the "
            "direction, not which of the two it is. The "
            "pattern is even in that angle there, so its slope is zero and an error "
            "estimate read from it would depend on where the solver stopped. A test "
            "showed that moving the angle onto that direction costs no more than "
            "noise allows. The angle then leaves the error calculation, so the other "
            "estimates no longer depend on where the solver stopped. The message gives "
            "the angle's distance from the direction. "
            "A single-pattern fit computes the profile "
            "interval of each such site's moment size, because the size's error "
            "estimate assumes the angles sit on the direction. It stores the interval "
            "in `RefinedParameter.interval`. Quote the size by that "
            "interval. On a position two magnetic atoms share, the interval is the "
            "moment per position's. That moment's "
            "error estimate leaves these angles out too, at their fitted "
            "values, and the moment rows name them in `cosited_esd_excludes`. "
            "Where the profile found a fit better than the answer by a whole "
            "threshold or more, the fit did not reach its minimum: the message gives "
            "the better point, and the size is quoted only after a refit from it. "
            "The fit computes no interval for the angle, because each one costs tens "
            "of refits. To quote the angle, ask for its interval with "
            "`Refinement.profile_interval`. Where that interval includes the "
            "direction, the data cannot tell the moment from one along it. Where it "
            "does not, quote the angle with its interval. "
            "The size's coverage and that threshold were measured on one family, a "
            "simulated two-site `Pnma` set, and are untested beyond it."
        ),
    ),
    "MOMENT_ANGLE_FLAT_ROTATION": HelpEntry(
        title="Moment angle stopped on a rotation the powder cannot see",
        description=(
            "A uniaxial powder cannot see a rotation of the moment about its unique "
            "axis (Shirane 1959). When both angles are free, the fit turns the moment "
            "about that axis and holds the azimuth, so the polar angle measures the "
            "angle to the axis. Here that rotation was left free by your setup: the "
            "azimuth held, turned off or left out of the stage, or an angle driven "
            "by a variable that also moves something else. A free angle then slides "
            "along the rotation, and its slope vanishes where its path touches the "
            "cone about the axis, a point no symmetry fixes. The stationary-angle "
            "test passed that point, so the angle has no error estimate, but it is "
            "not a direction the symmetry fixes. The message names the axis, the "
            "angle to it, the test's statistic and what left the rotation free. "
            "The angle's and the moment size's profile intervals are quoted as "
            "usual, conditional on that choice. The guard's floor and its overlap "
            "cut were measured on simulated rhombohedral moments (one family) and "
            "are untested beyond it."
        ),
    ),
    "MOMENT_MINIMA_TIED": HelpEntry(
        title="Starts stopped at different moment sizes that fit equally well",
        description=(
            "A class with several magnetic sites is refined from several starts, and "
            "they stopped at places whose moment sizes differ on two or more sites. "
            "These places fit the pattern within the gap that counts as a tie. The "
            "message gives the range each size spans over them, then the places with "
            "their error estimates. The moments the solution reports continue from the "
            "lowest place, picked by χ² alone, and their error estimates do not include the range. "
            "Quote the places together, never one alone. The sizes at one place belong "
            "together, so a value inside the range need not fit. Two sites related by a "
            "translation that leaves the magnetic intensity unchanged are the usual "
            "cause of a wide range, and the pattern then measures the size of the sum "
            "and of the difference of their moments, not the size on either site. A "
            "narrow range means the places nearly agree. Whether they are one "
            "arrangement of the sizes is not tested: two nearly equal moments exchanged "
            "look the same. "
            "The gap is a ΔBIC that counts N/f² observations of the class's own best "
            "fit. The dBIC column of the solution counts those of the nuclear reference, "
            "so the two numbers are on different scales. Where the class's fit gave no "
            "error estimates, the reference's count is used, and the message says so. "
            "The message gives the sum and the difference only where exactly two sites "
            "differ, each has an error estimate or no moment at every place listed, and "
            "every two places agree on them within three combined errors. The two carry no error estimate "
            "themselves: a moment direction the pattern barely determines moves them, "
            "most where the smaller one is near zero. Where `MOMENT_PAIR_DEGENERATE` "
            "names the same two sites, only its quadrature sum is measured, and neither "
            "is given. "
            "Only classes the solve leaves open are checked: the best one, those tied "
            "with it, the best of a propagation vector that `K_VECTOR_UNSEPARATED` "
            "names, a subgroup that `MAGNETIC_SUBGROUP_PREFERRED` names, and the classes "
            "named when a fit ran out of iterations. For any other class, read "
            "`MagneticTrial.minima`. "
            "The range holds only the places the starts reached, and the true sizes can "
            "lie outside it. When the moments have components along more than one axis, "
            "other arrangements can fit as well, the true one among them. If the two "
            "sites are equivalent in a higher symmetry than the parent was stated in, "
            "two exchanged places are one structure. Otherwise only data that see the "
            "two sites apart separate them. An exchange between two atoms that the "
            "magnetic cell splits from one parent site is not reported, and one of "
            "nearly equal moments is missed where every start stops on the same side "
            "or the error estimates are as wide as the exchange. How often it is "
            "missed was measured on synthetic two-site neutron sets only, and is "
            "untested beyond them."
        ),
    ),
    "MOMENT_UNSUPPORTED": HelpEntry(
        title="Moment the data do not support",
        description=(
            "A refined moment size is under three times its error estimate, or at "
            "its floor of 0.001 Bohr magnetons. The data then cannot tell this "
            "moment from no moment. The magnetic intensity goes as the square of the "
            "size, so near zero the size has almost no effect on the pattern, and "
            "its error estimate is no interval: a fit that ends on zero can report an "
            "estimate of 10 000 Bohr magnetons. Read the moment as unsupported. For "
            "a limit, `Refinement.profile_interval` gives the size's likelihood "
            "interval, which stays at or above zero where the data cannot see the "
            "moment's sign. For a shared position (below) the limit is the upper end "
            "of the interval on its moment that each of its rows carries where one "
            "was computed (`RefinedParameter.interval`), because a size alone is "
            "not determined. "
            "The FitReport's "
            "moment rows give the same verdict as `supported`. On a position two "
            "magnetic atoms share, the size is their moment per position, and the "
            "test is whether holding it at zero and refitting the rest raises chi2 by "
            "more than 9 times chi2_red times the esd factor squared; the row carries "
            "that rise as `cosited_delta_chi2_zero`. The cut of 9 was measured on simulated pairs (Fe3+/Cr3+ on a P 1 cell and "
            "four MAGNDATA k = 0 entries read by rietx) with a true moment of zero. "
            "For a real moment it was measured on one simulated family, an Fe3+/Ru5+ "
            "pair at 0.5 Bohr magnetons: it missed the moment in 15 of 100 fits over 8 "
            "to 130 degrees 2theta, and in all of 171 with only the satellites below "
            "35 degrees. It is untested beyond them."
        ),
    ),
    "MOMENT_PAIR_DEGENERATE": HelpEntry(
        title="Two moments cannot be told apart",
        description=(
            "A powder pattern cannot always separate the sizes of two moments. These two "
            "are almost fully correlated, or neither size has an error of its own "
            "because a direction the fit could not measure runs through both. Only the "
            "quadrature sum of their sizes is measured. Each size alone is an artefact. "
            "The message also says what each size would be if the two were equal, for "
            "comparison with a refinement that ties them. Quote the "
            "combined value with its error, or add a constraint that the physics "
            "justifies."
        ),
    ),
    "NEUTRON_RESONANT_ABSORBER": HelpEntry(
        title="A neutron resonant absorber is in the structure",
        description=(
            "The structure contains an element whose scattering length is complex and "
            "varies with wavelength near a nuclear resonance. The table carries only the "
            "real thermal value. Away from the resonance that value is right. Near it, "
            "both the amplitude and the phase of the element's contribution are wrong, "
            "and no agreement index shows it. The message gives the resonance's "
            "wavelength beside yours. If they are close, do not quote an occupancy or "
            "displacement parameter on that site."
        ),
    ),
    "NEUTRON_STRONG_ABSORBER": HelpEntry(
        title="A strong neutron absorber is in the structure",
        description=(
            "The structure contains cadmium, europium, samarium or gadolinium. Each "
            "absorbs over 2500 barn per atom at 1.798 Å, so a specimen a few tenths of "
            "a millimetre thick can stop most of the beam. An absorption the model does "
            "not carry is read as a smaller scale and a displacement parameter that is "
            "too low. Declare the specimen's µR or µt on the geometry, which also ends this "
            "warning. A sample made with a weakly absorbing isotope avoids the problem. "
            "Other strong absorbers, such as ¹⁰B and ¹⁶⁴Dy, are not checked."
        ),
    ),
    "OCCUPANCY_ABOVE_ONE": HelpEntry(
        title="Occupancy refined above a full site",
        description=(
            "A refined site occupancy is above 1, so the model puts more scatterers on "
            "the site than it holds. An occupancy has no default upper bound, so the "
            "fit was free to go there. This is expected when the occupancy stands in "
            "for site scattering: a mixed Fe-Mg site declared as Mg reads about 2.2 at "
            "full Fe. Otherwise it usually means a wrong species, a wrong site "
            "multiplicity, or a displacement parameter pulling the other way, because "
            "the two compete for the same intensity. The fit is not changed."
        ),
    ),
    "ORIGIN_FIXED_ON_POLAR_AXIS": HelpEntry(
        title="A floating origin was fixed",
        description=(
            "The space group has an axis along which shifting every atom changes no "
            "intensity, so the data cannot fix the position along it. The package fixed "
            "it by holding one atom's coordinate or by restraining the weighted centroid "
            "of the sites. The other coordinates along that axis are quoted relative to "
            "that choice. A held coordinate has no esd. Release the hold only if you "
            "accept a flat direction in the fit."
        ),
    ),
    "ORIGIN_NOT_FIXED": HelpEntry(
        title="A floating origin could not be fixed",
        description=(
            "The space group has an axis along which the whole structure can slide "
            "without changing any intensity. The package could not hold an origin there, "
            "because no atom has a free coordinate that a shift along the axis moves. "
            "The fit keeps a flat direction. The coordinates along that axis are not "
            "measurements. Hold what the tied coordinates follow, or tie one of them to "
            "a constant."
        ),
    ),
    "PARAMETRIC_FORM_REJECTED": HelpEntry(
        title="A parametric equation does not fit its target",
        description=(
            "The equation that sets a parameter across the patterns of a joint fit "
            "leaves a misfit that freeing the parameter in each pattern would remove. "
            "Several equations can also be rejected together when none is rejected "
            "alone. The esds of the coefficients assume the form is right, so they are "
            "too small. Add the next term to the basis, or narrow the subset to where "
            "the form holds."
        ),
    ),
    "PARAMETRIC_GLOB_SKIPPED": HelpEntry(
        title="Equation glob skipped paths",
        description=(
            "A parametric equation whose target is a glob was expanded into one "
            "equation per matched path, each with its own coefficients. A path the "
            "glob matched was held for the floating origin, which no stage frees, so "
            "it was skipped and left out of the equation. Paths the space group "
            "ties or locks are skipped without a message, since the symmetry that "
            "fixes them is no news to whoever wrote the glob. Nothing needs doing "
            "unless the skipped path was meant to be driven: then declare it on its "
            "own."
        ),
    ),
    "PARAMETRIC_OUT_OF_RANGE": HelpEntry(
        title="An equation put a parameter outside its bounds",
        description=(
            "A tie, a formula or a parametric equation gives a parameter a value "
            "outside that parameter's own limits. The default solver holds such a "
            "limit when the equation is linear in what the fit frees and starts "
            "inside it. TRF holds none, and no solver holds the limit of any other "
            "formula. The fit finishes. The result keeps the equation's value and "
            "its esd, and the model holds the limit the value crossed. The package "
            "places some values itself: an atom of a rigid body, a cell built from "
            "its parent's, a coordinate a distortion mode moves. For those the model "
            "keeps the fitted value and loses the limit, so set the limit on the "
            "body, the parent cell or the amplitude. Do not quote "
            "the parameter as a measurement. Refit from values inside the limit with "
            "the default solver, or write a formula with the limited value as a "
            "variable of its own and set the limit there. For a parametric equation, "
            "narrow the subset to where the form holds, lower the order of the "
            "polynomial, or use a basis that stays inside the range."
        ),
    ),
    "PARAMETRIC_TARGET_UNSEEN": HelpEntry(
        title="Equation sets a parameter in unseen patterns",
        description=(
            "In some patterns the phase that a parametric equation controls is too weak "
            "or absent to be seen. There the parameter's value and esd come from the "
            "equation and not from the data. The test of the form cannot check the "
            "equation in those patterns. Quote the equation's coefficients. If the "
            "equation should hold only where it is measured, narrow the subset to the "
            "patterns that see the phase."
        ),
    ),
    "PARENT_STRAIN_HELD": HelpEntry(
        title="A parent cell refined with its strain held",
        description=(
            "A stage freed the cell edges of a phase whose cell is stated through its "
            "parent (`Phase.parent_cell`) while one of its lattice strains stayed held. "
            "The cell glob frees the parent's edges and never a strain, because while "
            "the child's atoms and moments keep the parent's symmetry a strain at zero is a "
            "stationary point, and a distortion gives it only a small gradient there. The child's cell is then the "
            "parent's carried through the transform with no shear beyond the held value. "
            "To test for a shear, seed the strain off zero with `set_values` and free "
            "`phases.*.parent_cell.strain.*` in a stage's `turn_on`."
        ),
    ),
    "WAVELENGTH_DIFFERS_FROM_FILE": HelpEntry(
        title="The pattern file states another wavelength than the fit used",
        description=(
            "The pattern file states the Kα line, or the anode, of one laboratory tube, and "
            "the instrument has another tube's. Peak positions fix d/λ alone, so every cell "
            "length is wrong in proportion if the instrument is the wrong one. The closest "
            "two anodes are 8 % apart. A synchrotron wavelength on either side is not "
            "compared, since a calibration moves one from the header's. The fit used the "
            "instrument's."
        ),
    ),
    "PATTERN_SCAN_AT_FIXED_INCIDENCE": HelpEntry(
        title="The scan moved 2θ alone, so the beam met the specimen at one angle",
        description=(
            "The file states a scan of 2θ alone. A capillary is measured that way, and "
            "a `debye_scherrer` instrument settles the note. On a flat plate the incident "
            "beam stayed at one angle α. A thick plate's intensities are then the "
            "symmetric scan's times 2 sin β/(sin α + sin β), with β = 2θ − α, and its "
            "displacement shift has another form. rietx models the symmetric scan alone. "
            "A Biso from such a fit comes out low, by about 0.05 Å² at 1° of incidence "
            "and 0.45 Å² at 10°, and Rwp hardly shows the smaller one."
        ),
    ),
    "PATTERN_MEASURED_WITH_AUTOMATIC_SLIT": HelpEntry(
        title="The scan used an automatic divergence slit",
        description=(
            "An automatic (variable) divergence slit opens with angle, so the beam "
            "covers the same length of specimen at every angle. The intensities are "
            "then those of a fixed slit times sin θ, weak at low angle. A structure "
            "model assumes a fixed slit. Fitted uncorrected, the scan gives Biso too "
            "low, often negative, and wrong phase fractions. Le Bail and Pawley fits "
            "are not affected in their cell. The reader changed no value, because a "
            "file converted to a fixed slit can still name the slit it was measured "
            "with. `Geometry.divergence_slit` tells a fit of the slit."
        ),
    ),
    "PATTERN_COLUMNS_IGNORED": HelpEntry(
        title="Columns past the third were not read",
        description=(
            "The two- and three-column text reader found more than three numbers on "
            "each data row. It read the first three as x, y and the esd of y, and did "
            "not read the rest. The file does not say what its third column holds. "
            "Where it is an esd the read is right, as in the ILL D1B spreadsheet "
            "export. Where it is something else, such as a weight (1/y) or a second "
            "pattern, every point is weighted wrongly and no esd from the fit can be "
            "quoted. Check the third column, and re-export two columns (x, y) or three "
            "(x, y, σ) if it is not the esd."
        ),
    ),
    "PATTERN_COUNTS_DIVIDED_BY_TIME": HelpEntry(
        title="Counts were divided by each point's own counting time",
        description=(
            "The scan counted for longer at some angles than at others, as a pre-set "
            "counts scan does. The file stores raw counts beside the time each took, "
            "so the counts of two regions are on different scales. The reader "
            "divided every point and its esd by that point's time. The pattern is now "
            "in counts per second, and the longer counted points keep their smaller "
            "relative esds."
        ),
    ),
    "PATTERN_COUNTS_DIVIDED_BY_MONITOR": HelpEntry(
        title="Counts were divided by each point's own beam-monitor count",
        description=(
            "The incident beam, or the share of the detector that reached an angle, "
            "changed along the scan, and the file stores raw counts beside the beam "
            "monitor's count at each point. So the counts of two regions are on "
            "different scales. The reader divided every point and its esd by that "
            "point's monitor count, then multiplied all of them by the median one. A point "
            "measured with more beam keeps its smaller relative esd."
        ),
    ),
    "PATTERN_DEAD_CHANNELS": HelpEntry(
        title="A run of channels measured nothing",
        description=(
            "A run of channels reads far below the local background, and its error "
            "bars shrank with it. This is the signature of a dead or masked detector "
            "cell, or of a gap between detector modules that a program filled with one "
            "value. Weights go as one over the squared error, so those channels outvote "
            "live ones and pull the background down to meet them. Exclude the interval "
            "before you fit."
        ),
    ),
    "PATTERN_DUPLICATE_POINTS": HelpEntry(
        title="Repeated points were dropped",
        description=(
            "The file lists some positions twice with the same intensity, and the reader "
            "kept one of each pair. This is a file artefact and loses no information. "
            "The point count after the read is lower than the number of lines in the "
            "file. A repeat with a different intensity stops the read instead."
        ),
    ),
    "PATTERN_INTENSITY_BASIS_UNKNOWN": HelpEntry(
        title="A flight-time file did not say what a channel holds",
        description=(
            "This is a time-of-flight bank, and the file does not settle whether a "
            "channel holds the counts it recorded or those counts already divided by "
            "the channel width: it says nothing usable, its y unit is a count divided "
            "by something other than the channel width (`Counts per microAmp.hour`), "
            "or, in a NeXus/HDF5 file, the signal's unit and the axis's "
            "`@distribution` flag disagree, and the message quotes both. The two differ by the channel width W(T), which grows with the "
            "flight time on most banks. That is a slope across the bank, not a scale, "
            "and a displacement parameter pays for it if it is wrong. Set "
            "`pattern.intensity_basis` by hand from how the bank was reduced: "
            "'counts' if the export multiplied by the bin width, 'density' if a "
            "channel holds counts per µs. Until you do, a fit of the bank is "
            "refused with a `ValueError` that names the argument."
        ),
    ),
    "PATTERN_INTENSITY_NET": HelpEntry(
        title="The intensities are the file's net column",
        description=(
            "The pdCIF held no gross intensity column, so the reader took "
            "`_pd_proc_intensity_net`, which the pdCIF dictionary defines as the values "
            "after background subtraction. The numbers are used as the file states them. "
            "Whether a background still needs refining is your call. The value is the "
            "column's smallest y/σ. A subtracted pattern comes near 0 between its peaks. A "
            "smallest value well above that means that a background was left in, or that "
            "the range holds no empty baseline, and the data cannot say which. Where "
            "`PATTERN_WEIGHT_SCALES_AS_ESD` also fires, σ here is the file's weight column "
            "itself, as the message says."
        ),
    ),
    "PATTERN_INTENSITY_NOT_COUNTS": HelpEntry(
        title="Intensities no count can take, weighted as counts",
        description=(
            "The pattern carries no usable esds, so each point is weighted by the Poisson σ = "
            "√max(y, 1), which holds for raw counts. Some intensities lie between 0 and "
            "1, or below 0, and no count does, so the column is not raw counts. The "
            "fallback gives each such point σ = 1. On a pattern scaled below one count "
            "that is every point, and the fit is unweighted. A column proportional to "
            "counts and never below 1 is weighted correctly up to one factor, which "
            "moves χ² but no parameter or esd, so it is not reported. The message "
            "counts the points and how many are below 0, and gives the 2θ (flight "
            "time on a time-of-flight pattern) of their first three runs, as `where` "
            "does; the code's value is the count. Every "
            "such point is one where the pattern's `y()` is below 0 or between 0 and "
            "1. If the intensities were scaled or had a background "
            "subtracted, supply esds carried from the raw counts."
        ),
    ),
    "PATTERN_INTENSITY_SCALED": HelpEntry(
        title="The intensity scale could not be established",
        description=(
            "The file does not settle how its intensities relate to raw counts. They may "
            "be a rate already divided by a counting time, or counts each taken for a "
            "different time or a different count of the beam monitor, or, on a flight-time pattern, "
            "a density divided by a charge or a monitor besides the channel width, or "
            "left with negative values by a subtraction. Without usable esds in the file "
            "the weights fall back to Poisson statistics. Those suit counts and are "
            "wrong by the square root of whatever divided them: a counting time is one "
            "factor for the whole pattern, a channel width can vary along it. The reader "
            "cannot tell which case this is, so re-export in counts or supply the esds "
            "before you quote a number from the fit. Where the message names a beam monitor, "
            "the reader left the values as the file has them: divide each and its esd as the "
            "message says."
        ),
    ),
    "PATTERN_ROWS_DROPPED": HelpEntry(
        title="Some rows were not read as data",
        description=(
            "Rows of the file are missing from the pattern, for one of three "
            "reasons. Every reader drops a point whose 2θ, count or σ "
            "is NaN or infinite, and names the first three runs of dropped "
            "points by their 2θ. "
            "On a time-of-flight pattern, read flight time for 2θ. "
            "A NaN is what a reduction writes where it divided by a zero monitor or "
            "detector efficiency, so these points hold no measurement. The two- and "
            "three-column text reader also takes the most common number of values "
            "per line as the file's layout, and it skips numeric lines with a "
            "different count, naming the first three by line. A header table or a limits row "
            "usually causes this. If a skipped line was a real measurement, the file "
            "mixes layouts. Re-export it with the same number of values on every row. "
            "It also names the first three lines inside the data that do not "
            "read as a row of numbers, such as '10.2 n/a'. "
            "Text above and below the data is skipped without a report. A line inside the data is a lost point or a "
            "note, and the reader cannot tell which. The message and `where` name "
            "three and count the rest."
        ),
    ),
    "PATTERN_FEWER_POINTS_THAN_DECLARED": HelpEntry(
        title="The file holds fewer points than it declares",
        description=(
            "The file states how many points its scan has, and it holds fewer. The points "
            "that are there were read, each at its own 2θ or flight time, and the message "
            "gives both counts and where the pattern ends. A copy that was cut short and a "
            "scan that was stopped early look the same. Compare the file with its original. "
            "A cut can fall inside a number, which makes the last intensity wrong too."
        ),
    ),
    "PATTERN_SCAN_REVERSED": HelpEntry(
        title="The scan was stored in descending order",
        description=(
            "The file stores its points from the highest value to the lowest, and the "
            "reader reversed them. This is the same measurement written backwards, so "
            "nothing is lost. A point's position in the file no longer matches its "
            "position in the pattern."
        ),
    ),
    "PATTERN_SIGMA_CONSTANT": HelpEntry(
        title="Every point has the same error estimate",
        description=(
            "The error estimate is identical on every point, so every point gets equal "
            "weight and the fit is unweighted. The reader kept the values, because a "
            "uniform error is legal. Goodness of fit and χ² mean something only if every "
            "point has that error. A placeholder in the error field is the usual cause. "
            "If it is one, set the pattern's error estimate to None and refit, which "
            "weights by counting statistics."
        ),
    ),
    "PATTERN_SIGMA_FROM_DENSITY": HelpEntry(
        title="σ derived for a flight-time signal stated per µs",
        description=(
            "The NeXus/HDF5 signal states its unit as a count over µs and nothing else, "
            "holds no negative value, and the file gives no esds: no errors dataset, or "
            "one with no positive entry, as the message says. Such a channel holds the "
            "count N it recorded divided by its own width W, so the counted quantity is "
            "y·W and the reader set σ = √max(y·W, 1)/W, the Poisson σ of that count, "
            "floored at one count as every Poisson σ is. The file states no width, so W "
            "is the spacing of the file's finite flight times, the width the flight-time "
            "model multiplies a counts bank by: exact on a constant step, and on a step "
            "that grows with the flight time a centred estimate, one-sided at the two end "
            "channels, where W is off by about Δt/2t and σ by about Δt/4t. "
            "The message gives W's range. √y would be √W too large, a factor that grows "
            "across a logarithmic bank. A density that is not a count over µs alone "
            "(counts/us/uAh, 1/us) or holds a negative value gets no σ "
            "(PATTERN_INTENSITY_SCALED). If the channels in fact hold counts and only "
            "the unit says per µs, set pattern.intensity_basis to 'counts' and "
            "pattern.sigma to None."
        ),
    ),
    "PATTERN_SIGMA_NONPOSITIVE": HelpEntry(
        title="Points with an error estimate of zero or below",
        description=(
            "The file's error column gives some points an esd of zero or a negative "
            "one. Zero claims an exact intensity and a negative esd has no meaning, so "
            "neither gives a weight. These points are left out of the fit, and the "
            "file's numbers are kept as written. The message counts them, says how "
            "many record an intensity of zero and gives the 2θ (flight time on a "
            "time-of-flight pattern) of their first three runs, as `where` does; "
            "the code's value is the count, and the pattern's `sigma` finds every "
            "one. A column with no positive esd at "
            "all is not read, and the Poisson σ = √max(y, 1) is used instead. Where "
            "the points are channels that counted zero, and the writer computed "
            "σ = √0, read the file with `nonpositive_sigma='poisson'` to keep them at "
            "σ = √max(y, 1), one count at a zero count. "
            "`RefinementResult.sigma_rule` counts what the fit weighted by each rule."
        ),
    ),
    "PATTERN_SUB_POISSON": HelpEntry(
        title="Whole-number intensities with less noise than counts carry",
        description=(
            "The NeXus/HDF5 reader read a scan of whole numbers as counts, weighted by "
            "the Poisson σ = √max(y, 1). Measured counts scatter from point to point by "
            "about that σ, and this scan scatters far less. The code's value is the "
            "ratio of the two: about 1 for raw counts, 0 for a scan with no noise. "
            "It is measured from the second difference across every other point, "
            "which cancels a sloping background, with the median ignoring the points "
            "on peaks. A simulated pattern on a background fires it. So can counts "
            "that were smoothed, interpolated or scaled down before rounding: counts "
            "scaled by s read about √s. A simulated pattern with no background, or "
            "crowded with peaks, can read above the threshold, so silence does not "
            "show that a scan was measured. The reader keeps the values "
            "and the Poisson σ. A fit to such a scan gives a χ² and GoF that measure "
            "no counting error. The esds are scaled by χ², so a uniform scale cancels "
            "from them, but those of a simulated or smoothed scan measure no counting "
            "error either. A scan too short or too empty to judge, with fewer "
            "than about 100 points that have counts within two steps, is not checked."
        ),
    ),
    "PATTERN_TOTAL_SCATTERING": HelpEntry(
        title="The file holds a total-scattering function, not a pattern",
        description=(
            "The file holds a reduced total-scattering function: G(r), the pair "
            "distribution function on a real-space axis r in Å, or S(Q) or F(Q) on "
            "a scattering-vector axis Q in Å⁻¹. Neither axis is 2θ. rietx does not "
            "read total-scattering data yet (issue #192), so the file is refused "
            "rather than read as a powder pattern, which would fit a Bragg model to "
            "it and report a plausible Rwp. The file is recognised by its own "
            "column labels (an #L line naming r and G, or Q and S or F), by a "
            "PDFgetX2 or PDFgetX3 header, or, with neither, by a .gr, .sq or .fq "
            "suffix alone; the message says which. Refine the diffraction pattern "
            "the reduction started from instead. A 2θ scan that only carries one of "
            "those suffixes opens under any other name."
        ),
    ),
    "PATTERN_UNDERSAMPLED": HelpEntry(
        title="Too few steps across each peak",
        description=(
            "The typical peak is covered by too few measured points across its width. "
            "The intensities were not sampled finely enough, and nothing done after the "
            "measurement recovers them. Integrated intensities, displacement parameters "
            "and phase fractions can all be affected. The fit still runs. Measure again "
            "with a smaller step."
        ),
    ),
    "PATTERN_WEIGHT_SCALES_AS_ESD": HelpEntry(
        title="A weight column that looks like esds",
        description=(
            "A pdCIF file's `_pd_proc_ls_weight` column grows with the intensity y. For "
            "counts a weight 1/σ² falls as 1/y and an esd grows as √y, so the column "
            "probably holds esds. Of 81 real deposited patterns, 15 had this fault. The reader still "
            "takes the column as 1/σ², as the pdCIF dictionary defines it. If it holds esds, "
            "the σ read is wrong at every point and the strongest points weigh the most. "
            "Then χ², Rwp and the esds are wrong, and the refined values shift. The message "
            "gives the "
            "median of the σ read and of the column, each against √y; a column of esds on "
            "counts has a median near 1·√y. The code's value is the power b in "
            "w ∝ y^b, fitted over the points above zero, and the warning fires above 1/4, "
            "midway between a constant weight (0) and an esd (1/2). If the column holds "
            "esds, write 2θ, intensity and the right σ to a three-column `.xye` file and "
            "read that, because a project reads the original file again when it opens. The "
            "check is silent on a flat pattern, and on a subtracted one whose background "
            "carried most of the variance. A short, flat, noisy pattern can fire it by "
            "chance."
        ),
    ),
    "PATTERN_WEIGHT_UNUSABLE": HelpEntry(
        title="A weight column could not give σ",
        description=(
            "A pdCIF file's `_pd_proc_ls_weight` column, or a GSAS-II `.gpx` histogram's "
            "weight array, holds a negative entry or no positive entry (a pdCIF column "
            "may also hold a missing one, `?` or `.`), so it cannot be read as "
            "w = 1/σ². "
            "The reader fell back to the Poisson σ = √max(y, 1), as it does for a file "
            "with no weights, and did not repair the column: it drops the whole column, "
            "not only the bad entries, even where most weights are positive. "
            "A pdCIF column with a positive entry and no negative one still excludes the "
            "points of its zeros, which `PATTERN_ZERO_WEIGHT_EXCLUDED` counts. "
            "A pdCIF message counts the negative and the missing entries separately and the "
            "code's value is their sum; a `.gpx` message counts the negative ones only "
            "and the value is that count. The value is 0 when the column holds no "
            "positive weight and no bad entry. "
            "If the file's counting time varies across the scan, the Poisson σ is not "
            "the deposit's; quote χ² and esds accordingly, or supply σ yourself."
        ),
    ),
    "PATTERN_X_AXIS_ASSUMED": HelpEntry(
        title="The scan axis was assumed to be 2θ",
        description=(
            "The file does not state its scan axis in a form the reader recognises, so "
            "the x values were read as 2θ in degrees. Another axis read this way parses "
            "without error and refines to a cell that is wrong by a factor or a "
            "geometry. Check the axis in the file or the instrument software before you "
            "trust the cell."
        ),
    ),
    "PATTERN_X_AXIS_IMPLAUSIBLE": HelpEntry(
        title="The axis reaches 0° or below",
        description=(
            "The x axis starts at or below 0°, where no Bragg reflection lies. Points "
            "there may be the direct beam, the far side of the detector or a header row "
            "read as data. The reader kept them. Check that the axis is 2θ in degrees, "
            "and exclude the interval before you fit."
        ),
    ),
    "PATTERN_ZERO_WEIGHT_EXCLUDED": HelpEntry(
        title="Points of no weight became excluded regions",
        description=(
            "The pdCIF dictionary defines a `_pd_proc_ls_weight` of zero as a data point "
            "not used for refinement, so it excludes its point whichever item gives σ, unless "
            "the column holds a negative entry or no positive one. "
            "A run of `.` weights at an end of the scan, on points whose calculated intensity is `.` too, is a range the file's authors left out "
            "of their fit, as GSAS writes it. The message gives its share of the scan and how to fit "
            "those points. A GSAS-II `.gpx` histogram's zero weight "
            "takes a point out of every sum. FullProf and GSAS-II give a count of zero or "
            "below in a FullProf `Ins = 0` file no weight. The reader turned each run of such points "
            "into an excluded region, so the fit leaves out exactly those points, and "
            "every other point keeps its σ. The code's value is the number of points "
            "excluded. Their σ is the file's own or the Poisson value, and the fit never reads it; "
            "remove a region from `excluded_regions` only if you mean to fit those points."
        ),
    ),
    "PAWLEY_OFF_DATA_RIDGED": HelpEntry(
        title="Pawley intensities taken from the restraint",
        description=(
            "Some reflections have no emission line centred inside the fitted data. They "
            "stay in the list so that a stage can move them onto the data. A restraint "
            "pulls their intensities towards zero, so the value comes from the restraint "
            "and not from the data, except that under an instrument tail "
            "a line's tail can carry part of its area onto the data, which then share "
            "in its value. The reflection table and its CSV leave `intensity` blank for them, "
            "their esd in the history is infinite, and `extracted_phase` and the Fourier maps "
            "leave them out. Widen the fitted range if you need them."
        ),
    ),
    "PEAK_POSITION_AT_BOUND": HelpEntry(
        title="Positions pressed against their bound",
        description=(
            "Components whose fitted position ran into its bound, half the "
            "group's seed FWHM from where detection or a re-seed put it. "
            "The reported position is the bound's: the fit stopped on its "
            "bound, and its uncertainty is the curvature there, which leaves "
            "out how far past the bound the fit would have moved. Each "
            "entry gives the bound in degrees and the component's intensity "
            "over its esd. The value counts those still usable above the "
            "false-discovery bar."
        ),
    ),
    "PEAK_NO_INTENSITY": HelpEntry(
        title="Components with no intensity",
        description=(
            "Components excluded from usable() and kept in the peak list so a "
            "report can say why. Three causes, and each entry says which: the "
            "fit's intensity is on its zero bound, it is under one esd, or "
            "the caller marked it by hand whatever its intensity. On the "
            "zero bound the position and its esd are not measurements; "
            "whether a position under one esd is worth indexing on is a "
            "reading of PEAK_NO_INTENSITY_SIGMA."
        ),
    ),
    "PEAK_ASYMMETRY_UNMODELLED": HelpEntry(
        title="Asymmetry the peak shape does not carry",
        description=(
            "Lines show asymmetric residuals beyond the fitted shape, so their positions "
            "are pulled towards the tail. Declaring the axial divergence terms is the "
            "usual fix."
        ),
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "PEAK_AXIAL_TAIL": HelpEntry(
        title="Weak lines that may be axial tails",
        description=(
            "Weak components lie within 3.5 FWHM of a stronger group-mate on the side "
            "axial divergence points. They may be real lines and are reported rather "
            "than removed; on a list detection picked, those the fit also pushed to "
            "their position bound are flagged `tail_shoulder`, and stay usable."
        ),
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
    "PEAK_CONTAMINATION_LINE": HelpEntry(
        title="Contamination lines excluded",
        description=(
            "Several strong reflections carry a line at their Kβ or tungsten position at "
            "one common ratio, so the beam is leaking that line and those lines were "
            "left out of indexing. The message gives the ratio and how many reflections "
            "agree on it, and `where` names each line and the reflection it copies. An "
            "unfiltered tube sits near 0.14 and a filter only cuts it, so a ratio well "
            "above that suggests real reflections. The wavelength alone decides that a "
            "tube was used, so a synchrotron tuned near Cu Kα is searched too: declare "
            "`source.kbeta = \"monochromator\"` for any monochromated beam, then pick the "
            "peaks again. "
            "`flag_contamination=False` on `index_pattern`, `pick_peaks` or `fit_peaks` "
            "keeps every line. The lines are excluded and never stripped, because "
            "stripping redistributes the counting noise. Only the eight strongest "
            "reflections are searched for copies."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "PEAK_EXPECTED_FALSE_LINES": HelpEntry(
        title="How many kept lines are expected to be noise",
        description=(
            "The pattern's own false-discovery bar on each component's intensity over "
            "its esd, and the expected number of noise lines among those kept, a lower "
            "bound, since detection selected every component first. Components under the "
            "bar are flagged weak and stay usable. A component that absorbs a shape or "
            "background misfit carries real intensity and is not reached."
        ),
    ),
    "PEAK_KALPHA2_ALIAS": HelpEntry(
        title="Kα2 candidates dropped before fitting",
        description=(
            "Detection found candidates at the Kα2 positions of stronger lines and "
            "dropped them before any fit. The drop is reported because a genuine weak "
            "line can alias onto one."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "PEAK_KALPHA2_RESIDUAL": HelpEntry(
        title="Components on a modelled Kα2 maximum",
        description=(
            "Components sit where the Kα2 partner of a stronger line is already "
            "modelled, so they are that doublet's residual rather than new lines. "
            "Reported rather than removed."
        ),
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "PEAK_LIST_TOO_SHORT": HelpEntry(
        title="Too few usable lines to index",
        description=(
            "The list has fewer usable lines than the classical figures of merit are "
            "defined on. It can still be searched. Those figures are left out of the "
            "ranking, which caps confidence and refutes no cell. Every candidate is ranked "
            "on the same remaining figures, so the order stays meaningful. On an indexing "
            "result the message also names the crystal systems with enough lines to "
            "determine a cell. A search narrows the requested systems to those. If that "
            "would leave none, it searches the request as given, except on four lines, "
            "which are searched in cubic only. Widen the 2θ range or count for longer."
        ),
        anchor="reference/peaks.html#enough-lines-and-precise-enough",
    ),
    "PEAK_NOT_SEPARABLE": HelpEntry(
        title="Components refuted as distinct lines",
        description=(
            "Components improved their group's fit but did not survive the nested "
            "comparison against a fit without them. They stay in the model and are "
            "withheld from indexing."
        ),
    ),
    "PEAK_POSITION_PRECISION": HelpEntry(
        title="Line positions too coarse",
        description=(
            "The fitted positions are too coarse to tell close cells apart, and the "
            "message gives the median σ(Q)/Q. The search runs and every candidate is "
            "capped at medium. A coarse position comes from a wide or weak peak, or from "
            "an instrument left undeclared at the pick."
        ),
        anchor="reference/peaks.html#enough-lines-and-precise-enough",
    ),
    "PEAK_SHOULDER_SEEDED": HelpEntry(
        title="Extra components seeded from the residual",
        description=(
            "The width census found groups wider than the instrument's own law allows, "
            "so extra components were seeded into them from the residual. Check that the "
            "added lines are real before indexing on them."
        ),
    ),
    "PEAK_SIGMA_ASSUMED": HelpEntry(
        title="Position uncertainties were assumed",
        description=(
            "The list came as positions without a pattern, so rietx did not measure "
            "σ(2θ). The message gives the σ the list carries, which is 0.02° unless you passed your "
            "own. The esds of every cell the search reports rest on it and on the shift "
            "allowance added to it. Pick the peaks from the pattern to measure it."
        ),
    ),
    "PEAK_UNRESOLVED_SHOULDER": HelpEntry(
        title="Components that never separated",
        description=(
            "Lines were kept in groups where they stayed within half a FWHM of a "
            "neighbour. Their positions are correlated with their neighbours' and are "
            "less precise than their σ alone suggests."
        ),
    ),
    "PEAK_UNRESOLVED_SPLIT": HelpEntry(
        title="Splits reported as one line",
        description=(
            "Pairs of comparable components closer than two lines of the fitted shape "
            "can be and still show a dip. Each pair is reported as one line whose "
            "position uncertainty reaches both."
        ),
    ),
    "PEAK_WIDTH_CAPPED": HelpEntry(
        title="Components broader than the width law allows",
        description=(
            "Components whose width ran into five times the pattern's own width law. "
            "They are humps rather than lines and are withheld from indexing."
        ),
    ),
    "PEAK_WIDTH_LAW_MISMATCH": HelpEntry(
        title="Fitted widths disagree with the instrument",
        description=(
            "The fitted widths do not follow the declared instrumental width law. Either "
            "the specimen is broadened, which is a finding, or the declared instrument "
            "is wrong, which is a setup error. The message carries the ratio so the two "
            "can be told apart. On a refinement the census is compared with the fitted "
            "widths, size and strain included, so it fires only when no phase's widths "
            "came within the factor. A phase the data cannot see is left out of that "
            "comparison. Under an instrument tail each line's width is the tailed "
            "line's own full width at half maximum. On a refinement the check does not "
            "run, and its absence says "
            "nothing about the widths, where a phase's width is set per reflection (a "
            "Stephens microstrain block or a width peak equation), where a "
            "monochromator box is convolved with each line, on a "
            "time-of-flight pattern, where the instrument's width law is not finite and "
            "positive, or where the pattern has no line to measure."
        ),
        anchor="theory/profiles.html#the-instrument-sample-width-split",
    ),
    "PEAK_EQUATION_SHARED_ACROSS_WAVELENGTHS": HelpEntry(
        title="A peak equation's coefficient is shared across wavelengths",
        description=(
            "In a joint fit of patterns at different wavelengths, a peak equation's "
            "coefficient is one number in degrees for every pattern. The right value "
            "in degrees can differ with wavelength. A size-like term scales with λ, "
            "and a strain-like one, such as a tan θ term, does not. The package "
            "converts its own size terms, but cannot tell which kind an equation "
            "holds. For a wavelength-dependent term, give each pattern its own "
            "coefficient with Declaration(per_pattern=[...]) and refit. Or write the "
            "λ into the expression, as y*wavelength/cos(theta), and keep y shared. This "
            "warning skips an equation that reads wavelength. It then also skips a "
            "size term written in degrees in that equation, as + x/cos(theta)."
        ),
    ),
    "PEAK_WIDTH_NOT_POSITIVE": HelpEntry(
        title="A peak equation takes a width below zero",
        description=(
            "A phase's width peak equation makes the Gaussian variance Γ_G² or the "
            "Lorentzian FWHM Γ_L negative at some reflections in the fitted range. A "
            "term in an equation may be negative, as a TCHZ v or w often is, but the "
            "total width may not. The forward model floors a negative Γ_G², and a "
            "negative Γ_L is no peak shape, so those reflections do not carry the "
            "equation's width. Bound the coefficients, or write the term so that it "
            "cannot go negative, and refit."
        ),
    ),
    "PHASE_HELD_IN_PATTERNS": HelpEntry(
        title="A phase was held in some patterns of a joint fit",
        description=(
            "In a joint fit where a phase's structure or scale is per pattern, the "
            "last stage held them in the patterns that cannot see the phase. The "
            "message counts those patterns, and the held rows are named in where. In "
            "those patterns the structure rows keep the values the stage started from "
            "and carry no esd, and a held scale keeps the value handed in, so the "
            "pattern measures no fraction of the phase. The patterns that see the "
            "phase refine their own. A pattern that sees no phase at all also holds "
            "its own instrument parameters that reach it only through phase peaks, "
            "such as its zero shift and profile widths, and one finding names them "
            "with those patterns. This "
            "records what the fit did and asks for nothing. PHASE_UNCONSTRAINED "
            "covers a phase that no pattern sees."
        ),
    ),
    "PHASE_UNCONSTRAINED": HelpEntry(
        title="The data cannot see this phase",
        description=(
            "The scale of a phase is too close to zero for the data to tell it from an "
            "absent phase, or none of its reflections lie in the fitted range. Its other "
            "parameters were then either refined against nothing or held at the values "
            "you supplied. Neither kind of value is a result. A wrong starting cell, "
            "zero shift or wavelength that puts the phase's lines off its peaks reads the same as "
            "an absent phase. To tell them apart, look near the phase's own tick marks "
            "for peaks that no other phase explains. Peaks beside the ticks, or displaced from all of them, mean the cell, "
            "the zero shift or the wavelength is off. No such peaks mean the phase is absent, or too weak "
            "to refine. That is expected where it has not formed yet. Take it out of that "
            "pattern's model. In a series, `prepare=` does so for the patterns where it "
            "does not exist. With no reflection in the "
            "range, widen the range. Beside a phase fitted by Pawley there is a further case: a "
            "phase whose lines all lie under Pawley lines usually reads this way, "
            "present in the specimen or not, because the Pawley intensities can draw "
            "them. "
            "With no reflection in range, the scale is held too, the "
            "phase has no weight fraction, and the other fractions are relative to the "
            "phases seen in range. When no phase is seen at all and the residual is "
            "noise (Durbin-Watson d at or above Hill and Flack's Q), the instrument "
            "terms that act only through the peaks are held as well, for example the "
            "zero shift, the specimen displacement and the profile widths. With no line "
            "of any phase in range they are held whatever d reads. The message names "
            "every one. A low d says the residual has structure, so they stay free: "
            "either the model missed the peaks or the background cannot follow the data. "
            "A scale on its floor or a cell that ran away on the same phase is the same "
            "cause, so this warning says so itself. A weak phase's scale can pass the threshold while "
            "its structure is held and fall under it with the structure free. The message "
            "then gives both numbers. In a series it also says which cell "
            "the next pattern starts the phase from."
        ),
    ),
    "PLAN_FREES_NO_MOMENT": HelpEntry(
        title="The plan never refines the magnetic moment",
        description=(
            "The structure carries a magnetic moment and no stage of the plan frees "
            "it. Every moment stays at the value you supplied, with no esd, and is "
            "not a result. The nuclear parameters can absorb part of what a wrong "
            "moment misplaces, so read them with that in mind too. Its `where` lists the "
            "modulus path of each held site, then the phase's `scale`, which is not a "
            "site: the moment and the nuclear values share that scale, and its presence "
            "keeps the level at warning under every purpose the scale reaches "
            "(`structure`, `qpa`). The presets "
            "`mccusker_default` and `mccusker_structural` free no moment. Use "
            "`magnetic_structural`, or name `phases.*.atoms.*.moment.dof*` in a "
            "stage. A moment you hold with `hold` is left out of this check."
        ),
    ),
    "QPA_ESD_UNAVAILABLE": HelpEntry(
        title="No weight fraction has an esd",
        description=(
            "A phase scale refined to a value at which its uncertainty could not be "
            "measured, usually zero. Every weight fraction divides by a sum that "
            "includes that scale, so none of them has an esd. A scale at zero usually "
            "means the phase is not in the specimen. Remove the phase to give the other "
            "fractions their esds. A profile interval gives an admissible range for one "
            "fraction."
        ),
    ),
    "QPA_FRACTION_RANGE": HelpEntry(
        title="Weight fractions a width profile admits",
        description=(
            "Pinning the phase's peak width at each width on a grid and refitting "
            "gives the weight fractions the data admit at a statistically acceptable "
            "fit. The value is how far the farthest of them lies from the fit's "
            "fraction, in units of the 95 % interval of the fit's own esd. Below 1, "
            "the profile confirms the esd. Well above 1, the esd describes only the "
            "minimum where the fit stopped: the scale of a weak phase trades against "
            "its width, and the data do not choose. Then quote the range and the "
            "widths that produced it. A width the specimen justifies, a background "
            "that takes the broad hump, or longer counting can narrow the range. "
            "If the pinned refit found a lower χ² than the fit, the fit did not "
            "reach the lowest basin and this is not a range of the fraction: read "
            "the lower fit first as an unmodelled background or broad feature, and "
            "quote the range only from an admissible fit."
        ),
    ),
    "QPA_INTENSITY_FACTOR": HelpEntry(
        title="A weight fraction ignores an intensity factor",
        description=(
            "A phase carries an `intensity_factor` peak equation, so each of its "
            "reflections' intensities is multiplied by a number. The weight fraction "
            "is computed from the phase's scale, which absorbs that factor. A factor "
            "that averages 0.83 makes the scale, and so the fraction relative to the "
            "other phases, about 1/0.83 = 1.2× too high. A factor averaging above 1 "
            "makes it too low. The message quotes the factor's range and mean over the "
            "phase's reflections in range. Write the factor so it averages 1, or "
            "multiply the phase's scale by the mean factor before reading its "
            "fraction."
        ),
    ),
    "QPA_UNAVAILABLE": HelpEntry(
        title="Weight fractions cannot be formed",
        description=(
            "The refined scales, weighted by the cell contents, sum to zero or less, so "
            "there is nothing to normalise into weight fractions. An empty result says "
            "nothing about the composition. A phase scale at zero means that phase "
            "contributed no intensity. Check whether the phase belongs in the model, and "
            "whether its starting cell put its peaks where the data have none."
        ),
    ),
    "RAS_ATTENUATOR_PRESENT": HelpEntry(
        title="An attenuator factor was found and not applied",
        description=(
            "The Rigaku file carries an attenuator factor that changes along the "
            "scan. No specification says whether the stored intensity already "
            "includes it, and applying it twice or not at all are both wrong. The reader "
            "left the intensities alone. Esds are affected too, so check the export "
            "against the instrument software before you quote a scale, a phase fraction "
            "or a displacement. A factor that is the same at every point is not "
            "reported, but it does make the scale differ from one scan of a series to "
            "the next."
        ),
    ),
    "READER_OPTION_IGNORED": HelpEntry(
        title="A reader option does not apply here",
        description=(
            "You passed an option that the format of this file does not take, so the "
            "file was read as if you had not given it. That is normal when a form "
            "carries a value across a change of file. It matters when you meant to "
            "select a scan or a data block. Check which reader claimed the file."
        ),
    ),
    "RECIPE_BACKGROUND_PEAK_DEGENERATE": HelpEntry(
        title="A background peak spans the whole fit range",
        description=(
            "The recipe declares a background peak whose width reaches the fitted range, "
            "so it never falls to half height inside the window. It then carries no "
            "curvature that the polynomial background lacks. Expect the two to correlate "
            "almost completely, and the stage to spend its budget on that valley. Use a "
            "peak or extra polynomial terms, not both."
        ),
    ),
    "RECIPE_BACKGROUND_HELD_AT_ZERO": HelpEntry(
        title="The background is held at zero",
        description=(
            "The recipe states how many Chebyshev terms its background has, gives no "
            "coefficients and does not refine them, so the terms stay at zero. If the "
            "pattern has a background, the phase scale and the displacement parameters absorb "
            "part of it and come out wrong. State the coefficients, or set the "
            "background's refine flag. Zero is right for a pattern whose background was "
            "already subtracted."
        ),
    ),
    "RECIPE_BACKGROUND_RESEEDED": HelpEntry(
        title="Background coefficients start at zero",
        description=(
            "The recipe states how many Chebyshev terms its background has, refines them "
            "and gives no coefficients, so they start at zero and refine. Where a recipe "
            "states "
            "them, they are carried: GSAS-II's chebyschev-1 basis is this package's, "
            "and the coefficients are restated on this package's fitted range so the "
            "curve is the same."
        ),
    ),
    "RECIPE_BOUND_HONOURED": HelpEntry(
        title="A recipe limit was applied",
        description=(
            "The recipe states a minimum or maximum for a parameter. The recipe format's "
            "own documentation says GSAS-II does not apply these, and this refinement "
            "does. A parameter that finishes on one of these limits is a difference from "
            "the reference engine and not a fault in the translation."
        ),
    ),
    "RECIPE_CONVENTION_ASSUMED": HelpEntry(
        title="A combined divergence value was halved",
        description=(
            "The recipe states axial divergence as one combined number, and this package "
            "holds two. The number was halved between them. No recipe available can tell "
            "that apart from an uneven split, so the two values are assumed. Where the recipe flags the number for "
            "refinement, only `axial_sl` is freed and `axial_hl` holds its half: swapping "
            "the two gives the same pattern, so a fit freeing both could return either."
        ),
    ),
    "RECIPE_DISPERSION_DECLINED": HelpEntry(
        title="Anomalous scattering was switched off",
        description=(
            "The bundled dispersion table has no value at the recipe's wavelength for one of "
            "its elements, so the correction was turned off for all of them. The message says "
            "whether the wavelength is outside the table's range or on that element's "
            "absorption edge. Weight fractions and displacement parameters are biased without it, "
            "most of all on an edge, and the fit can still look good. The message gives the "
            "line that restores the correction from values you supply."
        ),
    ),
    "RECIPE_ENGINE_DEFAULT_DECLINED": HelpEntry(
        title="A null broadening value was read as zero",
        description=(
            "The recipe includes a size or strain block but leaves its magnitude empty. "
            "GSAS-II fills that with its own project default, and this package reads it "
            "as no broadening. The instrument terms will differ from the reference "
            "engine's by however much that default contributed. If the block is flagged "
            "for refinement, give it a non-zero start."
        ),
    ),
    "RECIPE_FIELD_DROPPED": HelpEntry(
        title="A recipe field has no counterpart here",
        description=(
            "The recipe holds a field that this package has no place for, so it was left "
            "out. Examples are a constant Lorentzian width term at zero and a refinement "
            "cycle count. None of them moves a converged answer, so the fit is the one the "
            "recipe describes. Only this message records what the recipe said. Where the "
            "message says another field is absent, the name is probably that field "
            "misspelled, and its value or refine flag is missing from the fit. Correct the "
            "recipe and read it again."
        ),
    ),
    "RECIPE_FIT_RANGE_CHANNELS": HelpEntry(
        title="The fit range became a channel set",
        description=(
            "A recipe states its fit range as two angles, while an engine fits channels, "
            "and the two can disagree by a channel at the edges. The count in the "
            "message is what this package fits, using an inclusive mask at both ends. "
            "Check it against the reference engine's count before you compare any Rwp."
        ),
    ),
    "RECIPE_FLAG_DROPPED": HelpEntry(
        title="A recipe refine flag was not honoured",
        description=(
            "The recipe flags a parameter for refinement that has no counterpart here, "
            "or it flags the Lorentzian share of a broadening effect while that share puts one "
            "half at its off state. The flag was not applied, so this fit "
            "has fewer free parameters than the reference engine's, and what the "
            "parameter would have absorbed lands in its neighbours. Keep that in mind "
            "when you compare esds and χ²."
        ),
    ),
    "RECIPE_FLAG_TRANSLATED": HelpEntry(
        title="A mixing parameter became two coefficients",
        description=(
            "GSAS-II describes a broadening effect with a magnitude and a Lorentzian "
            "share. This package has no share, only separate Lorentzian and Gaussian "
            "coefficients, so a flag on either became two free coefficients. Where the recipe "
            "flags the magnitude and the share, they hold the same two free directions under "
            "different names. Where it flags one of the two, this fit has one free parameter "
            "more than the reference engine's. Look for those two in the result."
        ),
    ),
    "RECIPE_NOTHING_REFINED": HelpEntry(
        title="The recipe flags no parameter for refinement",
        description=(
            "No parameter in the recipe is marked as refinable, so the plan frees "
            "nothing. The run evaluates the model at its declared values, a simulation, "
            "so read its agreement statistics as such."
        ),
    ),
    "RECIPE_PLAN_STAGED": HelpEntry(
        title="Flagged parameters are freed in stages",
        description=(
            "A recipe says which parameters refine and gives no order. This package "
            "frees them over several stages in the standard turn-on order, and the last "
            "stage refines the full flagged set. Freeing everything in one step can send a "
            "cell far from the answer."
        ),
    ),
    "RECIPE_SCALE_RESEEDED": HelpEntry(
        title="A held phase scale is not the recipe's",
        description=(
            "The recipe holds this phase's scale fixed. A scale factor's normalisation "
            "belongs to each program, so the recipe's value cannot be carried across. The "
            "reader put a start value in its place, set so that the calculated intensity "
            "matches the data in total and split evenly between the phases, and no stage "
            "refines it. Free the scale, or set it yourself, before you quote a scale, a "
            "weight fraction or a Biso."
        ),
    ),
    "RECIPE_SCHEMA_UNTESTED": HelpEntry(
        title="The recipe version has not been tested",
        description=(
            "The recipe declares a schema version that this reader was not checked "
            "against. It was read anyway, because the format allows extra fields. A field "
            "whose meaning changed is read with its old meaning, so if a value looks wrong, "
            "read that version's change notes."
        ),
    ),
    "RECIPE_VALUE_DEFAULTED": HelpEntry(
        title="The recipe states no polarisation",
        description=(
            "The recipe leaves out `Polariz.`, so the polarisation factor K is 0.99, the "
            "APS 11-BM synchrotron's. A wrong K moves every Biso and weight fraction. For a "
            "laboratory tube with no monochromator, set `instrument.polarization` to 0.5 before the fit."
        ),
    ),
    "RECIPE_ZERO_WEIGHT_EXCLUDED": HelpEntry(
        title="Zero-weight channels became excluded regions",
        description=(
            "A recipe excludes a point by giving it zero weight, and that has no finite "
            "error estimate. The reader turned those channels into excluded regions, so "
            "the pattern holds more channels than the fit uses."
        ),
    ),
    "RESOLUTION_NOT_POSITIVE": HelpEntry(
        title="The instrument width goes negative",
        description=(
            "An instrument width is negative somewhere in the fitted range. The "
            "Gaussian one is a variance, a quadratic in tan θ, and the model clamps it "
            "to a tiny floor and carries on. That reports a resolution far finer than "
            "any diffractometer. The Lorentzian one, X/cos θ + Y tan θ, is a FWHM, "
            "and a negative one is not a peak shape. Do not quote the widths, or the "
            "size and strain derived from them. Refit the resolution on a standard "
            "with its certified cell held fixed, or load a measured profile. If the "
            "pattern is that standard and the finding names U, V and W, constrain them and "
            "refit. Hold the three at the instrument's known values where you have them. "
            "Where its peaks are mostly Lorentzian you can instead hold U and V at 0, so that "
            "W is one constant Gaussian width."
        ),
    ),
    "RESOLUTION_UNCONSTRAINED": HelpEntry(
        title="Resolution refined on a Lorentzian pattern",
        description=(
            "The Gaussian resolution terms were refined on a pattern whose peaks are "
            "mostly Lorentzian. There the data do not determine them. What they "
            "converged to is an artefact of the fit and not a measurement of the "
            "instrument. Do not quote the widths, or any size or strain read from them. "
            "Measure the instrument on a standard, and hold that profile in this fit."
        ),
    ),
    "LINEAR_RESTRAINT_STALE": HelpEntry(
        title="A ratio restraint was computed for other occupancies",
        description=(
            "A linear restraint built by `elemental_ratio_restraint` reads each phase's "
            "occupancies once, when it is built, and its coefficients keep those values. "
            "An occupancy of one of those phases has moved since, so the fit was held "
            "to a ratio computed for the old composition. Nothing was changed. Rebuild the "
            "restraint from the refined occupancies and refit, or hold those occupancies "
            "in the stages that carry the restraint."
        ),
    ),
    "RESTRAINTS_NOT_APPLIED_OUTSIDE_RIETVELD": HelpEntry(
        title="Declared restraints did not act in this mode",
        description=(
            "The structure declares restraints, and this fit left them out. A restraint "
            "acts where the peak intensities are calculated from the structure. Le Bail and "
            "Pawley refine the intensities instead and hold the atoms. No row left out here "
            "names a parameter this fit moved. A Rietveld fit of the same structure applies "
            "them."
        ),
    ),
    "RESTRAINED_PATH_REFINED_OUTSIDE_RIETVELD": HelpEntry(
        title="A restrained parameter was refined without its restraint",
        description=(
            "The structure declares a restraint on a parameter such as a cell length or a "
            "width, and this fit refined that parameter with no restraint on it. Le Bail and "
            "Pawley fits leave out every declared restraint. Do not quote the value as "
            "restrained. Fit in Rietveld mode, with the phase's intensities calculated from its "
            "structure, to apply the row, or hold the parameter at the value you know."
        ),
    ),
    "RESTRAINT_BODY_CONTACTS_UNCHECKED": HelpEntry(
        title="A torsion or Z-matrix internal moved, and the body's own contacts are not checked",
        description=(
            "A rigid body's torsion turned during the run, or a Z-matrix body's length, "
            "angle or dihedral moved, and the anti-bump checks do not "
            "search the pairs inside that body's own molecule (its atoms, plus their images "
            "under the site's symmetry when its origin sits on a special position). The builder, "
            "`anti_bump_restraints`, skips those pairs by default, and the end-of-run contact "
            "check always skips them, because a rigid body keeps its template distances. "
            "A torsion breaks that: it turns part of the molecule about a bond, and two atoms "
            "on either side of the bond can come together. Only a row you wrote for that pair "
            "restrains it, and nothing reports it. The message says how many rows the list "
            "holds inside the body. Read the distances between the body's "
            "own atoms in `result.geometry.distances`, bonds included: a folded pair can be "
            "short enough to be listed as a bond. Where a torsion brought two of its atoms closer than "
            "you allow, add an anti-bump row for that pair, with a minimum you state for it, or "
            "restrain or hold the torsion. Keep such a row off the two end atoms of a torsion: "
            "they sit 2.5 to 3.9 Å apart in real molecules, and a floor there pushes the "
            "torsion towards anti. A Z-matrix body's internals do the same: a freed dihedral, "
            "angle or length moves its atoms relative to each other, and the message names "
            "each internal that moved, with its line and atom."
        ),
    ),
    "RESTRAINT_ON_FIXED_BODY_GEOMETRY": HelpEntry(
        title="A restraint measures geometry a rigid body holds fixed",
        description=(
            "A bond, angle, torsion or planarity restraint names atoms that all belong to one "
            "copy of one rigid body, and no torsion the body declares changes the quantity. "
            "For a body with no torsion whose origin sits on a special position, the copy is "
            "its molecule: its atoms plus their images under the site's symmetry, so a "
            "restraint joining the body to its own image is reported too. "
            "The body places those atoms from its template, so the distance, angle or plane "
            "is the template's whatever the fit does: the restraint's row is a constant, and "
            "it restrains nothing. A quantity is either restrained or refined, never both by "
            "accident, so the compile warns and keeps the row: a refiner may keep one "
            "restraint set across a with-body and a without-body comparison, where the row "
            "is the template's penalty. A declared torsion "
            "changes the quantity when it turns some of the restrained atoms, other than its "
            "two axis atoms, and not the others; whether the torsion is free in a stage does "
            "not matter. A restraint across two bodies, between a body atom and a free "
            "atom, or between two copies of a body is not reported, nor one on a body built "
            "from a Z-matrix, whose bond lengths, bond angles and dihedral angles can change it. "
            "Drop the restraint, declare "
            "a torsion that changes it, take the atoms out of the body and restrain them "
            "as free atoms, or keep the row."
        ),
    ),
    "RESTRAINT_PAIRS_STALE": HelpEntry(
        title="Some contacts have no anti-bump row",
        description=(
            "At the end of the run, a phase's anti-bump restraints were checked against "
            "the final coordinates, and some contacts closer than their minimum distance "
            "have no row in the pair list. The list is built once, from the starting "
            "coordinates, so a pair that drifted inside its minimum from outside the list "
            "is not restrained. A contact already inside its minimum when the run "
            "started, such as a bond you left out of the list, is not reported. Either rebuild the list with "
            "`anti_bump_restraints` from these coordinates, or with a wider margin, and refit; or, if "
            "the contact is real (a hydrogen bond, say), lower that species pair's minimum distance."
        ),
    ),
    "RIGID_BODY_UNSUPPORTED": HelpEntry(
        title="A rigid body motion is not measured",
        description=(
            "A free rotation or shift of a rigid body has no effect on the pattern. The "
            "usual cause is a turn that moves only zero-occupancy atoms, a turn about "
            "an axis the template is symmetric under, or a shift of the only body of a "
            "phase along an axis where its space group leaves the origin free. The value and the esds of the body "
            "atoms are not measurements. Hold what the suggestion names and refit."
        ),
    ),
    "ROUGHNESS_OUTSIDE_REGIME": HelpEntry(
        title="Roughness model used outside its valid range",
        description=(
            "The Pitschke roughness model holds only where sin θ is above its parameter "
            "τ. The lowest reflection fitted is below that limit, where the model raises "
            "intensity instead of lowering it. Restrict the fit to higher angle, or use "
            "the Suortti model."
        ),
    ),
    "ROUGHNESS_PAST_TURNOVER": HelpEntry(
        title="Roughness parameter is empirical at low angle",
        description=(
            "At the lowest reflection fitted, sin θ is between τ and 2τ. There the "
            "Pitschke model is still valid, and its depression of the intensity already "
            "falls again towards low angle. So τ describes this pattern's intensities "
            "and is not a measured roughness."
        ),
    ),
    "ROUGHNESS_UNCONSTRAINED": HelpEntry(
        title="Roughness correction ended switched off",
        description=(
            "The Suortti roughness correction is exactly off at b = 0 and at a = 1, and "
            "the fit stopped at one of them. The correction then changes no intensity, "
            "but the esds of the scale and Biso depend on which of the two it stopped "
            "at. Drop the roughness terms and refit before you quote those esds. The values stand. `RefinementResult.roughness_intensity_decrease` gives "
            "the size of a correction that is not off."
        ),
    ),
    "SCALE_B_INSEPARABLE": HelpEntry(
        title="Scale and displacement cannot be separated",
        description=(
            "Over the fitted range the scale of a phase and its displacement parameters "
            "act on the data in the same way. This happens when the phase has few "
            "reflections, for example all at one d-spacing. The package held the "
            "displacement parameters at the values you supplied. The weight fraction is "
            "therefore conditional on those values, and its esd carries none of their "
            "uncertainty. Supply the values from elsewhere, or widen the range to a "
            "second d-spacing. On a capillary, absorption is exactly a constant times a "
            "displacement factor, so an absorption you did not "
            "declare in `geometry.mu_r` would shift B. With B held, it lands on this "
            "phase's weight fraction instead."
        ),
    ),
    "SEQUENTIAL_CANCELLED": HelpEntry(
        title="The series stopped before the last pattern",
        description=(
            "The series was cancelled part way. The pattern being fitted was abandoned "
            "and the remaining patterns were never started. The fits that finished are "
            "complete and stand on their own. The trajectory is truncated, so its last "
            "point is not the end of the ramp. Run the series again to extend it. A "
            "series stopped after its last pattern was reached lacks none, and the "
            "message says so."
        ),
    ),
    "SEQUENTIAL_MOMENT_HOLD": HelpEntry(
        title="A magnetic moment is indistinguishable from none",
        description=(
            "In some patterns the refined moment lies within the noise of its own esd. "
            "That reads as a moment the data do not support, and says nothing about a "
            "small moment. It fires only where a pattern is unsupported. Patterns where "
            "the modulus has no esd give no verdict, and the message counts them beside "
            "the held ones. When the plan frees no moment, `PLAN_FREES_NO_MOMENT` fires "
            "on each pattern instead. Each list names four patterns at most, and the "
            "record names every one. "
            "The value shown is the modulus the fit reached. Quote these points as held."
        ),
    ),
    "SEQUENTIAL_MOMENT_ONSET": HelpEntry(
        title="The magnetic onset is only a bracket",
        description=(
            "The series locates where a moment stops being supported by the data. The "
            "result is a bracket between two patterns, set by their spacing. It is no "
            "fitted critical point. When `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` names "
            "the same site, do not quote the bracket. Otherwise run both directions "
            "and compare before you quote it. Quote it as where the moment loses "
            "support: for a continuous transition the moment drops below detection "
            "before it vanishes, so the last supported pattern bounds the ordering "
            "temperature and does not locate it."
        ),
    ),
    "SEQUENTIAL_MOMENT_ONSET_UNRESOLVED": HelpEntry(
        title="The magnetic onset cannot be quoted",
        description=(
            "The series gives no onset to quote for this site. One of three things "
            "happened. The supported side of the bracket stopped at its iteration cap, "
            "so its modulus had not finished falling. The verdicts switch back and "
            "forth, so there is no single bracket; the message gives the range the "
            "switches span. Under `direction=\"both\"`, the forward and backward chains "
            "disagree. The message says which. Disagreement means one chain's warm "
            "start carried a moment across the transition that the other did not."
        ),
    ),
    "SEQUENTIAL_MOMENT_ONSET_UNCHECKED": HelpEntry(
        title="One chain gave no verdict on the magnetic onset",
        description=(
            "You asked for both directions, and one chain gave no verdict on any "
            "pattern for this site, so the other chain's onset reading was not checked "
            "against it. Nothing disagrees: the other chain's rows keep their level, and "
            "its bracket points here rather than asking for the run you made. Quote that "
            "bracket as one pass's alone, and read the status and magnetic row of the "
            "silent chain's entries to find out why it gave no verdict."
        ),
    ),
    "SEQUENTIAL_PATH_CHECK_INCOMPLETE": HelpEntry(
        title="The forward and backward comparison covered part of the series",
        description=(
            "The comparison of the forward and backward chains ran, on less than the "
            "whole series. A pattern may have failed in one chain, or a parameter may "
            "have had no esd in both chains on any pattern. The named patterns and "
            "parameters are unchecked, and every other gap in `direction_gaps` stands."
        ),
    ),
    "SEQUENTIAL_PATH_CHECK_NOT_RUN": HelpEntry(
        title="The forward and backward comparison did not run",
        description=(
            "You asked for both directions, and the comparison of the two chains did "
            "not run. The forward chain may have been cancelled, or the backward chain "
            "cancelled or raised. `direction_gaps` is then `None`, and no trajectory has "
            "been checked against its refinement order. Rerun in both directions to "
            "completion before you quote per-pattern esds as the uncertainty."
        ),
    ),
    "SEQUENTIAL_RESEED": HelpEntry(
        title="A pattern was refitted from the initial model",
        description=(
            "The warm start from the neighbouring pattern failed, so this pattern was "
            "refitted from the initial model. Its starting values did not come from its "
            "neighbour, so it is no evidence that the trajectory is continuous at this "
            "point. Check whether the specimen or the model changed there. The warm start "
            "fails when the fit diverges, raises, carries an error-level finding or fits "
            "no better than the background alone. A pattern the chain stepped over does "
            "not carry this finding."
        ),
    ),
    "SEQUENTIAL_UNRECOVERED": HelpEntry(
        title="A pattern failed every restart",
        description=(
            "The fit on this pattern was still rejected after every restart the chain "
            "tried: it diverged, or it carries an error-level finding, and the message "
            "names which. Its values are not a "
            "measurement, so do not interpolate across it. It seeded no later pattern "
            "and was left out of the series median, so its neighbours are unaffected. "
            "Fit the pattern on its own to find out why."
        ),
    ),
    "SERIES_PATTERN_FAILED": HelpEntry(
        title="A pattern could not be fitted",
        description=(
            "Every attempt to fit this pattern raised an error, so it has no entry in "
            "the series. The gap is a missing measurement and is not a zero or a held "
            "value. The last attempt usually started from the initial model, which "
            "points at the pattern itself and clears its neighbour. Fit it on its own "
            "and read the error."
        ),
    ),
    "SITE_SNAPPED_TO_SPECIAL_POSITION": HelpEntry(
        title="Site lies close to a special position",
        description=(
            "A site lies within rounding distance of a special position but not on it. "
            "The package expands the site at the special position, so its multiplicity "
            "is the special one. Where the file states that multiplicity, the "
            "coordinates are moved onto the position as well. The multiplicity sets how "
            "many atoms the site puts in the cell, so it changes the density and every "
            "weight fraction. If it matches the source, the coordinates were only "
            "rounded. A CIF site whose printed digits already round to the position, "
            "within `rietx.crystallography.cif.CIF_PRINTED_ROUNDING` of the last digit, "
            "is read on it and not reported, so this fires on a deviation the file "
            "printed."
        ),
    ),
    "SITE_DOFS_RENUMBERED": HelpEntry(
        title="Coordinate directions of a site renumbered",
        description=(
            "A site's coordinates moved onto or off a special position so that its "
            "coordinate degrees of freedom changed (`dof.1` is y on the general position "
            "and z on a mirror at y = 1/4, in either direction), and a hold, tie or free "
            "path sat on one of them. Each follows its direction to the new number. Where "
            "the position couples coordinates, as (x, 2x, z) does x and y, a hold on x "
            "holds the coupled direction, the one direction that moves x; a free path "
            "follows only where every coordinate that direction moves was free; a tie, "
            "which needs a single direction, is dropped. One on a direction the position "
            "fixes is dropped. An atom set to refine (`vary=True`) that a fit carried "
            "onto a position fixing every coordinate has `vary` unset afterwards. "
            "The message names every one that followed and every one "
            "that was dropped. Nothing was moved: "
            "this is the bookkeeping of a site whose symmetry changed without a merge, "
            "for instance onto a mirror within 5e-5, after a fit wrote the coordinate "
            "back, or off one by an `edit` or a `checkout`."
        ),
    ),
    "SITE_MULTIPLICITY_KEPT": HelpEntry(
        title="A fit kept a site's multiplicity that its answer would change",
        description=(
            "A fit decides each site's multiplicity once, from the coordinates it "
            "starts at, and keeps it for every stage and for the compile its result "
            "is measured on. GSAS-II does the same for a whole refinement. This site "
            "ended within the site tolerance of a special position it started off (1e-4 "
            "fractional, an offset of 5e-5 on a mirror). A fresh compile of the "
            "returned coordinates therefore counts it at fewer positions. A site that "
            "leaves a special position, as a rigid body's pose can move one, gets its "
            "full orbit at the next compile and is not reported. The usual case is a half-occupied general atom, written as "
            "a split pair across a mirror, that the data do not resolve: the fit stops "
            "on the mirror. The result, its statistics and its weight fractions use the "
            "fitted count. So do later calls on the same `Refinement` or "
            "`JointRefinement`, and the next pattern of a series, until the site's "
            "coordinates, occupancy or space group change. A return to the step in "
            "the history and a replay of it use the fitted count too. "
            "`write_cif` states the site as one atom on the position, at the occupancy "
            "that keeps the fitted content, and says so in the file. A new "
            "`Refinement` uses the fresh count, and so does a structure written on its "
            "own, as by `Structure.to_cif` or `write_topas_inp`. "
            "An anisotropic tensor stays as fitted, also where the position forbids "
            "one of its components to one atom (U12 on a mirror normal to b): that "
            "component is held from then on, and a new `Refinement` refuses it. "
            "Restating the site as one atom gives it the tensor the position allows, "
            "with a warning that names both. "
            "An atom a rigid body places can end there with the body's origin off the "
            "position. The body keeps the freedoms it was fitted with, and a new "
            "`Refinement` refuses it (`RIGID_BODY_NOT_INVARIANT`). "
            "The message gives the atoms per cell both ways. The suggestion gives the "
            "occupancy that keeps the fitted content on the special position, and the "
            "distance that keeps the site counted as split."
        ),
    ),
    "SITE_TWINS_KEPT": HelpEntry(
        title="Near-duplicate atoms left as stored",
        description=(
            "A site lies within 5e-4 (fractional, per coordinate) of a special position, "
            "so its symmetry images fall in tight pairs, and the occupancy at that "
            "position, summed over the atoms sharing it and each times the images before "
            "over the images after, is at most 1. The numbers read two ways: one atom "
            "stated off its special position, or a split pair of part-atoms (#1088). "
            "Nothing was moved, and the model counts the second reading. The message "
            "gives the atoms per cell each reading implies, and the suggestion gives the "
            "occupancy to state on the special position for each. Every boundary applies "
            "the same gate: a project file, a CIF, a stored history and a model edit."
        ),
    ),
    "SITE_TWINS_MERGED": HelpEntry(
        title="Near-duplicate atoms merged onto a special position",
        description=(
            "A site lay within 5e-4 (fractional, per coordinate) of a special position, "
            "so its symmetry images fell in tight pairs, and the occupancy at that "
            "position, summed over the atoms sharing it and each times the images before "
            "over the images after, is above 1: the unchanged site would put more than "
            "one atom at one place. The site was moved onto the special position its "
            "orbit collapses to. Coordinates the position fixes lose `vary`, and an "
            "anisotropic tensor is projected onto the tensors the position allows; the "
            "message says each. This changes the multiplicity, so it changes the density "
            "and every weight fraction. A CIF read says the same thing as "
            "`CIF_SITE_TWINS_MERGED`, and the two never both fire. The occupancy is kept, "
            "so the site's atoms per cell change with its multiplicity, and the message "
            "gives both counts. Check the coordinate against its source, since a special "
            "position stated a few 1e-5 off is the usual cause. To keep a genuinely "
            "displaced atom, state it more than 5e-4 (fractional) from the position. "
            "A hold or tie on a coordinate degree of freedom that the position "
            "renumbers follows it, or is dropped and named in the message."
        ),
    ),
    "SIZE_NORMALISED_ACROSS_WAVELENGTHS": HelpEntry(
        title="Shared size term scaled across wavelengths",
        description=(
            "A size-broadening coefficient scales with wavelength. A joint fit over "
            "several wavelengths therefore shares the crystallite size and gives each "
            "pattern its own coefficient. The shared value is the coefficient at the "
            "first pattern's wavelength, or K/L in inverse angstroms when a "
            "time-of-flight bank is listed. Nothing is wrong. Read the crystallite size, "
            "which is one number for the specimen, instead of the raw coefficient."
        ),
    ),
    "SOLVE_B_TIED_PER_PARENT_SITE": HelpEntry(
        title="Supercell displacement parameters tied to the parent",
        description=(
            "A supercell trial holds the cell at the value derived from the parent, "
            "except where a tie of the nuclear fit moves it. It "
            "also ties the displacement parameters of the child atoms that come from one "
            "parent atom. This is always done when the parent's group cannot state the "
            "class (for example a propagation vector that lowers the crystal class), and "
            "on any other supercell trial only with `tie_to_parent=True`. The nuclear "
            "reference that each trial is compared with is treated the same way, so the "
            "comparison is fair. Read the refined cell and displacement parameters as the "
            "parent's, and not as measurements of the supercell. `tie_to_parent=False` "
            "does not free such a child. To rank it with its own cell and displacement "
            "parameters, pass `nuclear_group=\"magnetic\"` without `tie_to_parent=True`: "
            "the same child is then refined untied. That setting also lowers the nuclear group of every class the "
            "parent's group could have stated."
        ),
    ),
    "SPACE_GROUP_SETTING_ASSUMED": HelpEntry(
        title="Space group setting chosen by default",
        description=(
            "The symbol names a space group that the tables hold in more than one "
            "setting, and it does not name the setting. The package took the first, "
            "which is origin choice 1 for a group with two origins. A symbol typed into "
            "a phase and a CIF whose operators and Hall symbol fix no setting (absent, a "
            "? placeholder, or an entry that cannot be used) are read the same way. The "
            "settings put different numbers of atoms on the same coordinates, so the "
            "choice changes the cell contents and every weight fraction while leaving "
            "Rwp alone. If the setting taken is the one you meant, write it into the "
            "symbol. Otherwise name the setting your coordinates use."
        ),
    ),
    "SPECIES_FALLBACK_NEUTRAL": HelpEntry(
        title="An ion was scattered as a neutral atom",
        description=(
            "The ion named for a site has no entry in the form-factor table. The model "
            "scattered it as the neutral atom. Its electron count differs, by the "
            "fraction the message gives at zero angle. The two form factors draw "
            "together as the angle rises, so the first reflections are the ones most "
            "off. The scale, occupancies and displacement parameters absorb the "
            "difference, with little change in Rwp. The suggestion names the "
            "tabulated ion between the two, where there is one, since it comes closer. "
            "Writing the neutral atom as "
            "the species accepts it and ends the warning."
        ),
    ),
    "SPECIMEN_ABSORPTION_TOF": HelpEntry(
        title="Absorption was applied along the bank",
        description=(
            "Specimen absorption was applied to each reflection at its own wavelength, "
            "and the message quotes the range of µR across the fitted window. µ follows "
            "the wavelength on a neutron bank, so one number cannot describe it. It was "
            "computed from the refined composition and the declared capillary radius, "
            "and it is not a refinable parameter in this build. Without a capillary "
            "radius no correction runs, and this line does not appear."
        ),
    ),
    "STAGE_FREED_NOTHING": HelpEntry(
        title="A stage freed nothing in one pattern",
        description=(
            "A refinement stage freed parameters in other patterns of a joint fit and "
            "none in this one. The stage's parameter globs matched only the other "
            "patterns, so this pattern kept its starting values for that stage. "
            "Nothing is wrong if it has no such component. Otherwise its parameters go "
            "by other names, so widen the globs or scope the stage to one pattern."
        ),
    ),
    "STAGE_MAX_ITER": HelpEntry(
        title="The fit stopped on its iteration limit",
        description=(
            "A stage the answer comes from ran out of iterations before it converged, so "
            "its values are where the solver stood and not the best fit. That is the last "
            "stage, or the one that last refined a parameter the plan then fixed. Fit again from the answer, or "
            "raise `max_iter` on that stage. If it stops there again, free fewer "
            "parameters at once. Any other stage that stops on its limit is not reported "
            "here, because the last stage refines its parameters again. Its status is in "
            "`StageResult.status` and in the printed summary."
        ),
    ),
    "STAGE_NOT_FINITE": HelpEntry(
        title="A stage stopped on a model that is not finite",
        description=(
            "The model held a NaN or an infinity at a point the solver reached, so the "
            "solver had no step left to take. The stage ended at the values it started "
            "from and changed nothing. The column that went non-finite is often not the "
            "parameter that ran away. Hold some of the parameters the stage frees, or "
            "start it nearer its answer."
        ),
    ),
    "STAGE_PATH_NOT_FREE": HelpEntry(
        title="A stage named a fixed parameter",
        description=(
            "A stage asked to refine a parameter that symmetry or the model fixes, or "
            "that follows another parameter. Nothing was freed for it, yet the fit "
            "converged. The parameter kept its value. Free the parameter it follows, or "
            "for a coordinate free the directions that the site symmetry allows. If the "
            "model holds it fixed, there is nothing to refine. A pattern that names one "
            "atom site, such as `phases.0.atoms.O1.dof.*`, gets the same report when it "
            "frees nothing at that site. An atom on a fully fixed special position has "
            "no directions, so its `dof.*` pattern matches no parameter. A pattern "
            "that names one phase's cell, such as `phases.0.cell.*`, gets it too. On "
            "a phase whose cell is derived from its parent's, it reaches no free "
            "row, and `phases.0.parent_cell.cell.*` frees the parent's edges."
        ),
    ),
    "STAGE_PATH_UNKNOWN": HelpEntry(
        title="A stage named a parameter the model lacks",
        description=(
            "A stage asked to refine a parameter by a name that no parameter of the "
            "model has. The usual causes are a typing slip, a retired spelling, an "
            "opt-in correction the model does not declare, and a constant-wavelength "
            "zero or width asked of a time-of-flight bank. Nothing "
            "was freed, yet the fit converged. A wildcard pattern that matches nothing "
            "stays silent, because some models lack a component. One that picks a phase or "
            "an atom the model lacks is reported, such as `phases.0.atoms.O5.dof.*` after "
            "O5 was renamed. Correct the name, "
            "declare the correction, or use a wildcard if the stage should reach a "
            "component that only some models declare."
        ),
    ),
    "STAGE_SLOW_DESCENT": HelpEntry(
        title="A stage stopped while still falling slowly",
        description=(
            "The stage's cost was still falling when it stopped, but so slowly that "
            "another 300 evaluations would have moved its parameters by less than one "
            "esd. The stage counts as converged. The stop says how fast the cost was "
            "falling, not how far the minimum is, so a crawl along a shallow or "
            "constrained direction can stop well above it. A high correlation or a "
            "bound hit reported for the same parameters names such a direction, and "
            "its own entry gives the remedies."
        ),
    ),
    "STAGE_WINDOWS_STALE": HelpEntry(
        title="A stage's peaks outgrew the windows it was solved on",
        description=(
            "Each stage computes every peak over a window of points, sized when the "
            "stage starts. A peak that moves or broadens while the stage solves spills "
            "past its window, and the model loses that part of its intensity. The stage "
            "can then fit the loss rather than the data, and still report that it "
            "converged. This fires when the windows drop more of the intensity, at the "
            "stage's answer, than each window is allowed to drop. It reports only the "
            "stages whose answer reaches the result: the last one, and the one before "
            "a plan's closing stage. An earlier stage records its loss too, and every "
            "stage after it refits its answer on fresh windows. A stage that ends past "
            "its fraction first solves once more on windows sized at its answer, "
            "where that answer fits the data better than the stage's start. An earlier "
            "stage of a Rietveld plan whose answer does not goes back to its start on "
            "wider windows. So this "
            "fires when the second solve's windows are stale too, when the answer was "
            "no better than the start, on a stage that declares its own "
            "`window_slack_deg`, which keeps its windows, or in a joint fit, which "
            "does not re-solve. "
            "Treat the result as "
            "unconfirmed, and refit from starting values nearer the data. A stage "
            "whose first solve was stale and whose second was not records the first "
            "loss as StageResult.window_refit_loss, and this does not fire."
        ),
    ),
    "STANDARD_WIDTH_HELD": HelpEntry(
        title="A standard kept the peak width its certificate states",
        description=(
            "You built this phase with `Structure.from_standard`, and its NIST "
            "certificate states a crystallite size. The fit fixed the matching width, "
            "`lor_size`, and the strain beside it. The rest of each peak's width is "
            "the instrument's, which is what a calibration should save. The size is an "
            "information value without an uncertainty. To measure the width yourself, "
            "build the standard with `own_width=False`, or give `lor_size` back to the "
            "plan with `set_vary(path, None)`."
        ),
    ),
    "STEPHENS_ESD_FACE_DEPENDENT": HelpEntry(
        title="An anisotropic strain esd rests partly on a convention",
        description=(
            "At the answer some reflection's strain variance sits at or near zero, on "
            "the edge of the allowed set. Its width grows as the variance's square "
            "root, which has no slope there, so the fit reads the variance at a small "
            "floor to take the derivative. The named esd moved by more than 5 % when "
            "that floor was lowered tenfold, and the finding's value is the ratio. "
            "The floor sets less than half its variance, so the number is kept, and "
            "that part of it is the floor's convention: at a ratio of 0.9, about a "
            "fifth of its variance."
        ),
        anchor="theory/microstructure.html#the-positivity-cone-the-seed-and-the-guard",
    ),
    "STEPHENS_ESD_UNAVAILABLE": HelpEntry(
        title="An anisotropic strain coefficient has no esd",
        description=(
            "At the answer some reflection's strain variance sits at zero, on the "
            "edge of the allowed set. Its width grows as the variance's square root, "
            "which has no slope there, so the fit reads the variance at a small floor "
            "to take the derivative. When the floor was lowered tenfold, the named "
            "coefficient's esd fell below 0.74 of itself, so the floor set more "
            "than half its variance. Such an esd is mostly the floor's number, not "
            "the data's, and the result leaves it out, with the coefficients that "
            "follow it. Quote those values without an esd."
        ),
        anchor="theory/microstructure.html#the-positivity-cone-the-seed-and-the-guard",
    ),
    "STEPHENS_STRAIN_NOT_POSITIVE": HelpEntry(
        title="Anisotropic strain coefficients are unphysical",
        description=(
            "The refined anisotropic strain coefficients give a negative variance at "
            "some reflections. A variance cannot be negative, so the coefficients lie "
            "outside the physical set. Those reflections receive no strain broadening, "
            "so the fit leaned on that clamp, and the finding states the share of the "
            "phase's m·|F|² they carry. The fit's χ², cells and phase fractions lean "
            "on those reflections too. A negative value is not evidence of large "
            "anisotropy. Under `solver=\"trf\"`, refit with the default "
            "Levenberg-Marquardt driver, which holds the variance at or above zero, in "
            "a joint fit too. That driver moves a block that starts a stage outside "
            "the physical set onto the isotropic limit, recorded in "
            "`StageResult.strain_start_moved`. Under it, this finding means no stage "
            "freed the block, or a later stage's reflections left the set, so free "
            "the block in the last stage. Either refit "
            "makes the coefficients admissible, not measured, so compare a few starts. "
            "Do not quote the coefficients."
        ),
    ),
    "TEXTURE_NOT_POSITIVE": HelpEntry(
        title="Texture series gives a negative pole density",
        description=(
            "The truncated spherical-harmonics series goes below zero somewhere on the "
            "sphere. A pole density cannot be negative, so the coefficients lie outside "
            "the physical set. You cannot quote them as a pole density. The result is no "
            "evidence that the specimen is textured. Lower the order, or hold the "
            "highest terms. The default solver keeps the density positive at the "
            "reflections, from a start where it is positive there."
        ),
    ),
    "TOF_CHANNEL_WIDTH_APPLIED": HelpEntry(
        title="The channel width was in the model",
        description=(
            "The pattern declares that its channels hold counts, so the calculated "
            "Bragg sum was multiplied by each channel's width, measured from the "
            "pattern's own flight times. The message quotes the width at both ends of "
            "the window, or the one width when every channel has it. If the export had "
            "already divided by the bin width, declare `'density'` instead. Where the "
            "widths vary across the window, applying them twice biases the displacement "
            "parameters the other way. Where every channel has the same width, it is a "
            "scale, and applying it twice moves only the phase scale."
        ),
    ),
    "TOPAS_BLOCK_SKIPPED": HelpEntry(
        title="A TOPAS block is not a phase",
        description=(
            "A `str` block states a cell or sites, and either no space group, or no phase "
            "name beside a magnetic group. The reader cannot treat it as a phase. It is kept on the parsed model and "
            "not built. Building a structure refuses while other phases build, because "
            "dropping a block that has a cell would leave the phase fractions short. "
            "State the missing name or space group in the file and read it again."
        ),
    ),
    "TOPAS_CELL_COUPLING_DROPPED": HelpEntry(
        title="Tied TOPAS lattice parameters are independent here",
        description=(
            "The file ties one lattice parameter to another, for example by copying one "
            "into the other. The reader copies the value and not the tie. The space "
            "group does not tie the two edges either, so they can refine apart. That is "
            "a different refinement from the one in the file. Tie the edges on the "
            "refinement before you fit."
        ),
    ),
    "TOPAS_CELL_VALUE_MISSING": HelpEntry(
        title="Cell value missing from the TOPAS file",
        description=(
            "The phase leaves out a cell length or angle that its space group does not "
            "determine, such as be of a monoclinic cell. A missing length was read as a, "
            "and a missing angle as 90°. Neither comes from the file. A wrong value moves "
            "the peaks, and a fit started from it can stop at a wrong cell. A value the "
            "space group determines, such as b of a cubic cell, is not reported."
        ),
    ),
    "TOPAS_FEATURES_NOT_IMPORTED": HelpEntry(
        title="The TOPAS import is partial",
        description=(
            "The file states something that changes the calculated intensities or the "
            "refined structure, such as a texture, an absorption correction, a restraint "
            "or a scale modifier, and the import does not carry it. The cell and "
            "coordinates are the file's values, but the model around them is not. "
            "Restate what is named before you quote a fraction, a displacement or an "
            "occupancy as the file's. A call to a macro the file never defines looks "
            "like a spelling error, and it is reported too. The peak shape, the widths "
            "and the peak-position corrections are not named, because rietx fits its "
            "own. The parsed model's coverage lists those as well."
        ),
    ),
    "TOPAS_FEATURE_REFUSED": HelpEntry(
        title="A TOPAS construct blocks building the structure",
        description=(
            "The file states a construct that would misrepresent the refinement if it "
            "were left out. Examples are a rigid body, a stacking-fault model, a "
            "magnetic structure and time-of-flight data. The reader parses the file and "
            "keeps its numbers, but building a structure refuses. The parsed phases show "
            "what the file states. Do not quote an occupancy, a coordinate or a fraction "
            "from them as an ordinary model of free atoms."
        ),
    ),
    "TOPAS_FIELD_NOT_WRITTEN": HelpEntry(
        title="Part of the model was left out of the TOPAS file",
        description=(
            "The TOPAS file does not state part of this model, and the message names "
            "it. A phase term, such as extinction, texture or a preferred orientation, "
            "changes the pattern TOPAS computes, so state it in TOPAS before you "
            "quote a number it refines from this file. So do peak intensities that "
            "rietx refined or held without the atoms, and so does an instrument term, "
            "such as the zero shift, which is named when the file was written without the measured pattern. Restraints, "
            "rigid bodies and refine flags do not move the calculated pattern, but "
            "TOPAS refines without them."
        ),
    ),
    "TOPAS_FIRST_RUN_READ": HelpEntry(
        title="Only the first TOPAS run was read",
        description=(
            "A conditional in the input tests the run number, and the file asks for more "
            "than one run. Later runs process the same file into different text. The "
            "reader used the branches the first run takes, so the model is the first "
            "run's. Where the conditional gates only output commands the model is "
            "unaffected. Read the other branches for the run you want."
        ),
    ),
    "TOPAS_MAGNETIC_GROUP_READ": HelpEntry(
        title="A magnetic group was read from its number",
        description=(
            "The file gives a magnetic space group as a BNS or OG number. The reader "
            "resolved it to symmetry operators in the standard setting of that number. "
            "Where the file states no nuclear space group, the reader derived it from "
            "those operators with time reversal dropped. Coordinates and moments are "
            "assumed to be in that setting. Supply your own operators if the file uses "
            "another setting."
        ),
    ),
    "TOPAS_MAGNETIC_PART_MERGED": HelpEntry(
        title="Two TOPAS phases were merged",
        description=(
            "The file writes a magnetic-only part as a second phase beside the nuclear "
            "one. The reader checked that the two share scale, cell, space group and "
            "site positions, then put the moments onto the nuclear phase. The second "
            "phase's own scale is not kept apart, so refine the merged phase as one. A "
            "file whose two phases disagree is refused."
        ),
    ),
    "TOPAS_MOMENT_CONVENTION": HelpEntry(
        title="TOPAS moment components were read as cell fractions",
        description=(
            "TOPAS gives the components of a moment as fractions of the lattice "
            "parameters a, b and c. The reader multiplies each by its lattice parameter "
            "to store crystal-axis components in Bohr magnetons. This follows the TOPAS "
            "reference and agrees with TOPAS's own calculated intensities on a "
            "monoclinic cell. A different reading gives different magnetic intensities "
            "on a non-cubic cell."
        ),
    ),
    "TOPAS_MOMENT_G_HELD": HelpEntry(
        title="A refined Landé factor is held fixed",
        description=(
            "The TOPAS file refines the Landé g factor on a magnetic site. rietx holds g "
            "at a fixed number, so the built model has fewer free parameters than the "
            "file's refinement. The factor sets the weight of the orbital part of the "
            "magnetic form factor. Set another value on the structure to test it, and "
            "remember that g did not move when you compare fits."
        ),
    ),
    "TOPAS_ORIGIN_TRANSLATED": HelpEntry(
        title="A TOPAS origin suffix was translated",
        description=(
            "TOPAS writes the origin or axes choice of a space group as a trailing "
            "letter. The reader translated that letter into the extension the symmetry "
            "tables use. Dropping the letter would select the other origin without a "
            "warning, because a bare symbol means origin choice 1. The built phase has "
            "the space group the file meant."
        ),
    ),
    "TOPAS_PHASE_UNNAMED": HelpEntry(
        title="A TOPAS phase without a name was given one",
        description=(
            "A `str` block states a space group and a cell but no `phase_name`. Its "
            "phase is named `phase N`, where N counts the `str` blocks of the file from "
            "1. Pass that name as `phase=`."
        ),
    ),
    "TOPAS_PHASE_RESTATED_IN_P1": HelpEntry(
        title="A magnetic phase was written in P1",
        description=(
            "TOPAS has no magnetic space group number for some phases, such as a "
            "supercell, a family group without a tabulated number, or a non-standard "
            "setting. The writer listed every atom of the cell in P1 and tied each copy "
            "to the parameter it copies. The file is long, and each copy follows its "
            "parent."
        ),
    ),
    "TOPAS_PHASE_TERM_READ": HelpEntry(
        title="A parameter was read as a phase term",
        description=(
            "TOPAS has no keyword for extinction or the magnetic Lorentzian widths of a "
            "phase. The reader takes parameters with the names rietx writes for them as "
            "those terms. A parameter of your own that happens to share one of those "
            "names is read the same way. If the name means something else in your file, "
            "set the phase term back on the built structure."
        ),
    ),
    "TOPAS_PROFILE_ADJUSTED": HelpEntry(
        title="A TOPAS profile value or its box was adjusted",
        description=(
            "Reading a `TCHZ_Peak_Type` call into an instrument changed one profile "
            "parameter in one of two ways. A W between 0 and 1e-8 was raised to 1e-8, the "
            "smallest Gaussian variance this package holds, as it does for a stored W. Or "
            "the instrument you passed had a min or max the file's value lies outside, "
            "and the bound was moved to take the value: W's and X's min to the value "
            "itself, any other bound to the value plus or minus (|value| + 1). The "
            "value is held either way. The bound matters only if a later stage frees "
            "the parameter. The same note names a width that goes negative outside "
            "the range the file fits. It is read as stated, and a fit that reaches "
            "those angles warns."
        ),
    ),
    "TOPAS_SPECIES_NORMALISED": HelpEntry(
        title="A TOPAS atom label was respelled",
        description=(
            "TOPAS writes an ionic charge sign first. The reader reordered it into the "
            "standard form with the digit first, so the scattering tables find the ion. "
            "The atom and its charge are the same as in the file. The structure holds "
            "only this spelling."
        ),
    ),
    "TOPAS_SPECIES_WRITTEN_NEUTRAL": HelpEntry(
        title="A TOPAS ion was written as neutral",
        description=(
            "The X-ray scattering table has no entry for this ion, so rietx computed the "
            "neutral atom for it. The TOPAS file therefore names the neutral element and "
            "the ion's charge is lost. A site that carries a moment keeps its ion. "
            "Respell the site in TOPAS if you want to refine the ion."
        ),
    ),
    "TOPAS_TOF_FLAG_HELD": HelpEntry(
        title="A refined coefficient of the TOPAS bank arrives held",
        description=(
            "The file refines a time-of-flight width or calibration term through a "
            "macro's arguments or an expression, such as the width in `TOF_PV`. The "
            "bank's coefficient is derived from those arguments, so no one declaration "
            "carries its refine flag, and it is built held at the file's value. The "
            "built model then has one free parameter fewer per name the file refines. "
            "Freeing the named coefficients is not the file's refinement either: where "
            "one name feeds several coefficients, it frees a larger space than the "
            "file's. Compare a fit with the file's with that in mind."
        ),
    ),
    "TOPAS_VALUE_UNSETTLED": HelpEntry(
        title="A TOPAS value was read that may not be the one TOPAS uses",
        description=(
            "The message quotes the statement in the file and the number or law the reader "
            "used. There are four causes. An `existing_prm` changes a parameter in a way "
            "the reader does not follow, such as inside a loop, so the change was left "
            "out. Or the file gives one parameter several values, as a `local` may have "
            "one for each phase, and the reader used the first. Or the reader cannot read a "
            "`weight_percent`, a cell limit or an emission line's `la` or `lo`, and it was "
            "read as absent. `TopasModel.wavelength` is `None` where it depends on that "
            "line. Or an occupancy is a name with no number, or a name that is also a "
            "keyword of a site, and it was read as 1. Any other value of the structure that "
            "the reader cannot read is refused. For an equation, run the file in TOPAS with a `: 0` after it, and "
            "read the output file, where the value stands in place of the `0`. For any of "
            "them, write the value as a number in place of the equation, name or macro, "
            "which drops any tie it states. A law of `D_spacing` has no one value, so keep it "
            "as an equation and give it a name of its own."
        ),
    ),
    "VARIABLE_NOT_FREED": HelpEntry(
        title="A variable was never refined",
        description=(
            "No stage of the plan freed a variable, so it kept its starting value. In "
            "a joint fit the variable is a coefficient of a parametric equation. A "
            "stage that frees the equation's target frees its coefficients. In a "
            "single fit a variable that other parameters are tied to is freed only by "
            "a stage naming its `vars.<name>` path. The "
            "parameters that follow the variable are set from its start, and the data "
            "did not measure them. The result has no row for the variable in "
            "`parameters`. Add a stage that frees it before you quote what it sets. "
            "To say the start is meant, fix the variable with `set_vary(path, False)`, "
            "and it is not named."
        ),
    ),
    "WARM_REFIT_REJECTED": HelpEntry(
        title="A re-fit fell back to the staged plan",
        description=(
            "A second `fit` on a model its last fit had converged runs the plan as one "
            "stage, `warm_refit`, because a converged model needs no staged approach. "
            "Here that one-stage fit diverged, carried an error-level finding or fitted "
            "no better than the background alone, and the message says which. It was discarded, the model went back to where it "
            "started, and the staged plan ran from there. The result is the staged "
            "plan's answer, so nothing needs redoing. No ordinary fit has been seen to "
            "fire it. `staged=True` skips the one-stage attempt."
        ),
    ),
    "WAVELENGTH_CALIBRATION": HelpEntry(
        title="A refined wavelength moved from its declared value",
        description=(
            "You freed the wavelength, and it moved from its declared value by the "
            "amount shown. The shift measures the calibration error of the monochromator "
            "against the cell that was held. A shift inside its own esd measured "
            "nothing. A shift beyond the beamline's known drift more likely points at a "
            "modelling error, such as an unmodelled harmonic or a zero shift traded "
            "against the wavelength. Compare it with the calibration history before you "
            "quote the cell."
        ),
    ),
    "WAVELENGTH_HELD": HelpEntry(
        title="The calibration did not refine the wavelength",
        description=(
            "`instrument_calibrate` left the wavelength where it was, and the message says "
            "why. On a synchrotron or a reactor beam a monochromator sets the "
            "wavelength, and a calibration can measure it only against a standard whose "
            "cell you fixed at its certified value. In a mixture the sample's cell is "
            "open, and would pull the wavelength. In a joint fit `instrument_calibrate` "
            "refines only a wavelength you set to refine. A wavelength wrong by some "
            "fraction makes every cell refined later wrong by the same fraction, and the "
            "fit's agreement does not show it."
        ),
    ),
    "XRDML_ATTENUATOR_APPLIED": HelpEntry(
        title="A beam attenuator factor was applied",
        description=(
            "An attenuator foil sat in front of the detector over some points. The "
            "stored counts are what the detector saw behind the foil, so the reader "
            "multiplied them by the factor. Esds follow the same factor. The correction "
            "is large and invisible in the file's own numbers. That is why it is "
            "reported."
        ),
    ),
    "XYDATA_INTER_APPLIED": HelpEntry(
        title="FullProf's INTER multipliers were applied",
        description=(
            "The file opens with FullProf's XYDATA heading, and its INTER line "
            "states a multiplier other than 1. The FullProf manual defines `fac_x` as "
            "a multiplier of the x values and `fac_y` as a multiplier of the "
            "intensities and their esds, which FullProf applies before it uses the "
            "data. The reader applied them the same way, so the pattern's numbers "
            "are the file's numbers times the factors. A file with no esd column "
            "gets the Poisson esd of the multiplied intensity, as in FullProf. "
            "Compare the pattern against the file's own columns only after "
            "multiplying."
        ),
    ),
}


#: The rendered views a diagnostic can name (WP-1133), each as
#: ``function.panel``, with the words a reader is shown.  Each view has a
#: reference inside its frame: the eye judges a misfit only against something
#: drawn beside it (WP-1130 § Finding 8).  ``plot_for_vlm`` gives each panel's
#: axes its name as the matplotlib ``gid``, and
#: ``tests/test_diagnostic_views.py`` renders the montage and fails on a name
#: no panel carries.
DIAGNOSTIC_VIEWS: dict[str, str] = {
    "plot_for_vlm.overview": (
        "the top panel of rietx.viz.plot_for_vlm, observed and calculated "
        "intensity over the whole pattern"
    ),
}

#: The view that shows a code's finding, read by ``Diagnostic.view``.  It is
#: the same for every finding with the code, so it is looked up and never
#: stored (WP-1985's rule for ``explanation``).  A code is listed only where a
#: fit firing it was rendered and the finding read off that panel; the fits are
#: in ``tests/test_diagnostic_views.py``.  A code not listed reads ``None``,
#: which says no view was checked for it, not that none would help.  The one
#: finding known to have no view is a background level: a uniform factor of
#: two leaves a smooth decay with no visual signature (WP-1130).  Empty since
#: WP-2005 removed the one code that had a view.
DIAGNOSTIC_VIEW_OF: dict[str, str] = {}


#: One entry per field of :class:`~rietx.schemas.plan.StageSpec`.  These are
#: settings for one stage of a plan, not refined quantities, so ``default`` is
#: the schema's default and ``typical`` says what a preset actually uses.
STAGE_FIELD_HELP: dict[str, HelpEntry] = {
    "name": HelpEntry(
        title="Stage name",
        description=(
            "A label for the stage. It appears in the stage table, in the history node "
            "that the stage commits and in any diagnostic that says where a finding "
            "came from."
        ),
    ),
    "turn_on": HelpEntry(
        title="Parameters freed this stage",
        description=(
            "Wildcard patterns for the parameter paths that the stage frees when it "
            "starts. For example, `phases.*.cell.*` frees every lattice parameter of "
            "every phase. Staging is cumulative, so a parameter freed here keeps "
            "refining in every later stage unless a later stage's `turn_off` fixes it. Paths contain no square brackets, because "
            "the matching reads brackets as a character class. The order the presets free "
            "each parameter family in is listed on the plans page, as advice for writing "
            "a plan."
        ),
        default="[]",
        typical="one or two patterns per stage",
        anchor="theory/parameterisation.html#from-tree-to-vector",
    ),
    "turn_off": HelpEntry(
        title="Parameters fixed this stage",
        description=(
            "Wildcard patterns for the parameter paths that the stage fixes after it "
            "frees its `turn_on` patterns. For example, `instrument.profile.*` keeps "
            "the profile a Pawley fit settled while the structure refines. A fixed "
            "parameter stays fixed in later stages until a later stage frees it again, "
            "and the closing stage keeps it fixed too. The `.rxt` document writes the "
            "patterns as a `fix` clause. A parameter set to refine stays free. To keep "
            "a parameter fixed in every plan, use `Refinement.set_vary(path, False)` "
            "instead."
        ),
        default="[]",
        typical="empty; one pattern where a stage takes back what an earlier one freed",
        anchor="theory/parameterisation.html#from-tree-to-vector",
    ),
    "max_iter": HelpEntry(
        title="Iteration budget",
        description=(
            "The approximate number of solver iterations for this stage. Both solvers "
            "cap function evaluations, so the number is scaled by a measured worst-case "
            "rejection rate (`NFEV_PER_ITERATION`) before it reaches the solver. It "
            "must be at least 1: to read the model at its values without a fit, call "
            "`Refinement.evaluate`."
        ),
        default="100",
        typical="20-100",
        anchor="theory/convergence.html#the-criterion",
    ),
    "ftol": HelpEntry(
        title="Stage stopping tolerance",
        description=(
            "This stage's own relative tolerance on the decrease in cost. It overrides "
            "the plan's schedule. Empty takes the value from the plan: every declared "
            "stage but the last stops at the plan's `intermediate_ftol`, and the last "
            "declared stage and the closing stage stop at the solver's 1e-9 or, "
            "sooner, on the plan's `shift_over_esd_tol`. A stage that declares its "
            "own value stops on it alone. The history records the tolerance a stage ran at and "
            "not the one it declared, so a cherry-pick replays what happened."
        ),
        default="null",
        typical="leave empty unless reproducing a specific run",
        anchor="theory/convergence.html#the-criterion",
    ),
    "lebail_cycles": HelpEntry(
        title="Le Bail cycles",
        description=(
            "The most cycles of intensity partitioning that run before and after each "
            "solve in `lebail` mode. A Newton iteration of the partition counts as one "
            "cycle. The partition stops earlier once it meets `lebail_tol`, and at a "
            "tolerance of 0 it runs exactly this many cycles of the older rule that "
            "`lebail_tol` describes. The setting is "
            "ignored in `pawley` mode, where the solve refines every intensity from a "
            "flat start, and in `rietveld` mode, where the intensities come from the "
            "structure."
        ),
        default="25000",
        typical="leave as it is; set 3 with a tolerance of 0 for the fixed count of "
                "earlier releases",
        anchor="theory/forward-model.html#three-intensity-models",
    ),
    "lebail_tol": HelpEntry(
        title="Le Bail stop",
        description=(
            "The share of the Bragg counts a Newton step of the partition may still "
            "move and end the partition. Each reflection counts by the area it lays on "
            "the pattern. Newton converges quadratically, so the intensities are then "
            "at their fixed point to about the square of this share. Plain cycles start "
            "the partition until one moves 1e-3, so a share of 1e-3 or more stops it "
            "on a plain cycle, short of the fixed point. 0 switches the solve off. "
            "The partition then runs exactly `lebail_cycles` cycles of an older rule, which "
            "drops the counts below the background, so intensities read high at low counts."
        ),
        default="1e-7",
        typical="leave as it is",
        anchor="theory/forward-model.html#three-intensity-models",
    ),
    "seed": HelpEntry(
        title="Starting value for parameters at zero",
        description=(
            "Sets the starting value of every parameter that the stage frees and that "
            "sits exactly on a lower bound of 0 or above. A parameter that can go "
            "negative is never seeded. The Suortti roughness correction is the identity "
            "at b = 0, so the roughness stage uses this to start b near where the data "
            "can see it. That is the only shipped stage that seeds. For a Stephens "
            "strain block use `strain_seed`, which has the opposite problem."
        ),
        default="0.0",
        typical="0.3 where a stage frees surface roughness; 0 elsewhere",
    ),
    "strain_seed": HelpEntry(
        title="Stephens strain seed",
        description=(
            "Microstrain in ppm of the isotropic ray that a freed Stephens block is put "
            "on before solving. It does two jobs. It starts an all-zero block: at S = 0 "
            "the square root in the width law has unbounded slope, so the block needs a "
            "starting value of its own, and `seed` cannot supply it, because it reaches "
            "only parameters bounded below at 0 and these coefficients can go negative. "
            "And under the default LM driver it is where a block that starts the stage "
            "outside the positivity cone is moved, because LM holds the cone only from a "
            "start inside it. A stage that names none moves such a block to 1000 ppm. "
            "`StageResult.strain_start_moved` records the move."
        ),
        unit="ppm", default="0.0",
        typical="100-1000 ppm where a stage frees an anisotropic strain block",
        anchor="theory/microstructure.html#the-positivity-cone-the-seed-and-the-guard",
    ),
    "restraint_weight_scale": HelpEntry(
        title="Restraint weight",
        description=(
            "The weight `c_w` in `S = S_y + c_w·S_G` (McCusker et al. 1999, equation "
            "7). It sets how strongly the geometric restraints count against the "
            "diffraction data in this stage. Hold it high early and reduce it as the "
            "model improves. A value of 1.0 leaves the restraints unscaled. A value of "
            "0.0 silences them without removing them, so the restraint count behind the "
            "statistics cannot change mid-plan."
        ),
        default="1.0",
        typical="1-100 early, falling to 1 in the last stage",
        anchor="theory/parameterisation.html#weighting-the-restraints",
    ),
    "window_slack_deg": HelpEntry(
        title="Peak window margin",
        description=(
            "Extra 2θ on each side of a reflection's integration window. A declared "
            "value is the same for every reflection. Empty gives 0.3° on the stage whose "
            "answer is the result. On a stage that a later stage refits, empty sizes it "
            "per reflection from the position parameters the stage frees: three of the "
            "peak's FWHM for each "
            "kind of shift it can move (the zero, a specimen offset, the cell or a "
            "wavelength) and half a point step, at most 0.3° in all. A stage whose peaks "
            "then move past those windows solves once more on fresh ones, and a declared "
            "value never does. A fit whose starting model may sit far from the data "
            "declares it, such as the Pawley validation that an indexing "
            "candidate goes through."
        ),
        unit="deg 2θ", default="null",
        typical="leave empty outside indexing validation",
    ),
    "lorentz_window_tol": HelpEntry(
        title="Lorentzian window tolerance",
        description=(
            "Time-of-flight only. The fraction of each peak's Lorentzian "
            "component, per side, this stage's frozen windows may leave "
            "outside, overriding the plan's schedule. Empty takes it from the "
            "plan, which runs every declared stage but the last at "
            "`intermediate_lorentz_window_tol`, and the last and the closing "
            "stage at 1e-4. The exponential wings and the Gaussian part are "
            "never loosened, and a Gaussian-branch bank or a 2θ pattern "
            "ignores it."
        ),
        default="null",
        typical="leave empty; 1e-4 to force a stage to the answer tolerance",
    ),
    "tie_axial_ratios": HelpEntry(
        title="Tie the axial ratios",
        description=(
            "`auto` ties the axial-divergence ratio H/L to S/L before this stage "
            "solves, so the pair refines as one number. It does so only where H/L is 0, "
            "which means no receiving-slit height is declared, and S/L refines in the "
            "stage. A ratio you fixed, held or tied, or an H/L you set to a value, to "
            "refine or to a tighter bound than S/L, stays as you left it. The tie stays after the stage, and "
            "`StageResult.tied` records it. `Refinement.untie` removes it. `False` "
            "makes no tie."
        ),
        default="false",
        typical="auto on the stage that refines S/L",
        anchor="theory/profiles.html#finger-cox-jephcoat-axial-divergence",
    ),
}

#: One entry per ``io.formats.base.READER_OPTIONS`` key.  ``ReaderOption.help``
#: stays as it is: it is a ``capabilities()`` contract written for a client
#: enumerating what a reader accepts.  These entries are the text a person
#: reads beside the control.
READER_OPTION_HELP: dict[str, HelpEntry] = {
    "axis": HelpEntry(
        title="Axis",
        description=(
            "What the x column of a plain two- or three-column file is: `two_theta`, "
            "2θ in degrees, or `tof`, a flight time in microseconds. A file that "
            "states no unit cannot say which, because both are ascending columns of "
            "numbers, so the reader takes 2θ unless you declare otherwise. A "
            "time-of-flight bank with no header needs `tof`. The pattern's metadata "
            "records the declaration under `declared_axis`. A file that states its "
            "own unit and disagrees with the declaration is refused, and the message "
            "quotes both."
        ),
        typical="unset; `tof` for a time-of-flight bank exported without a header",
    ),
    "bank": HelpEntry(
        title="Detector bank",
        description=(
            "Which detector bank of a GSAS file to read, given as the number in the "
            "file's own `BANK` record. The instrument-parameter file uses the same "
            "number for its per-bank records. A bank is a detector and not a scan. It "
            "has its own scattering angle, its own DIFC, DIFA and zero calibration, and "
            "its own resolution. A time-of-flight diffractometer is several banks (ISIS "
            "GEM writes six). A file with more than one bank is refused until you name "
            "one, because answering with the first would choose for you."
        ),
        typical="unset for a single-bank file; the bank's own number otherwise",
    ),
    "block": HelpEntry(
        title="Data block",
        description=(
            "Which block of a multi-block file to read, matched against part of the "
            "block name. A pdCIF with both a `_meas` block and a `_calc` block gives a "
            "different pattern for each. The project therefore records this option "
            "beside the file name."
        ),
        typical="`_meas` for measured data in a pdCIF",
    ),
    "nonpositive_sigma": HelpEntry(
        title="Zero or negative esds",
        description=(
            "What a point whose esd in the file is zero or negative becomes. Such an "
            "esd gives no weight. `exclude` leaves the point out of the fit and "
            "reports it as `PATTERN_SIGMA_NONPOSITIVE`. `poisson` weights it by "
            "σ = √max(y, 1), which is one count at a zero count: use it for a file "
            "that wrote σ = √0 for a channel that counted nothing. The file's numbers "
            "are kept either way, and `RefinementResult.sigma_rule` counts the points "
            "each rule weighted. Taken by the formats whose σ is a column of the file: "
            "plain columns, GSAS, pdCIF and `.chi`."
        ),
        default="exclude",
        typical="`exclude`; `poisson` for raw counts with zeros written as σ = 0",
    ),
    "scan": HelpEntry(
        title="Scan index",
        description=(
            "Which measurement to read from a file that holds several, counting from 0. "
            "A vendor file often stores a whole session. The scans of a multi-range "
            "file are separate measurements, so rietx reads one of them and never joins "
            "them. Joining would mix two weighting regimes. A file with more than one "
            "scan is refused until you name one, and the refusal lists each scan with "
            "its range. In Python, `list_scans(path)` gives the same list."
        ),
        typical="unset for a file of one scan; the scan's own number otherwise",
    ),
}

#: One entry per field any ``gui.imports.INSTRUMENT_PRESETS`` geometry accepts.
#: These are constructor arguments for building an :class:`Instrument`, not
#: parameter paths: the wizard sends a geometry and an anode, and the package
#: owns the physics that follows.
INSTRUMENT_FIELD_HELP: dict[str, HelpEntry] = {
    "radiation": HelpEntry(
        title="Radiation",
        description=(
            "The tube anode that the pattern was measured with. It selects the Kα1 and "
            "Kα2 wavelengths from the package's NIST-scale table, and the weight of the "
            "doublet. An error of about 100 ppm in the cell can hide behind this "
            "setting. Read it off the instrument, because the peak positions cannot "
            "tell you."
        ),
        typical="Cu Kα1/Kα2, or Mo, Co, Ag, Cr or Fe; Kα1 alone for a beam with "
                "Kα2 removed. In Python, `CuKa` and `CuKa1`, and the same for the others",
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "wavelength": HelpEntry(
        title="Wavelength",
        description=(
            "The incident wavelength. Only the Debye-Scherrer preset takes it, in "
            "place of an anode. In the New project form, choose `Custom wavelength` "
            "in the `Radiation` list to type it. A synchrotron or neutron "
            "beamline states it in the data file or the beamline record."
        ),
        unit="Å",
        typical="0.3-1.0 Å synchrotron, 1.0-2.5 Å constant-wavelength neutron",
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "polarization": HelpEntry(
        title="Polarisation factor",
        description=(
            "The factor K of the Lorentz-polarisation correction "
            "(`lorentz_polarization`). Only the Debye-Scherrer preset takes it. Left "
            "empty beside a custom wavelength, it is 0.99, the APS 11-BM "
            "instrument-parameter value. Left empty beside an anode, it is 0.5, an "
            "unpolarised beam. Neither flat-plate preset has "
            "the field. Bragg-Brentano derives K from `monochromator_two_theta`, and "
            "transmission is unpolarised with K = 0.5."
        ),
        typical="0.99 on a synchrotron; 0.5 for a tube's unpolarised beam",
        anchor="theory/corrections.html#lorentz-polarisation",
    ),
    "goniometer_radius_mm": HelpEntry(
        title="Goniometer radius",
        description=(
            "The radius of the 2θ circle. The specimen-displacement shift divides by it "
            "(McCusker et al. 1999, equation 3). Declaring it turns a refined "
            "displacement into millimetres. Without it the displacement is an arbitrary "
            "coefficient."
        ),
        unit="mm",
        typical="217.5 mm is a common laboratory value and the default",
        anchor="theory/peak-positions.html#sample-displacement",
    ),
    "monochromator_two_theta": HelpEntry(
        title="Monochromator 2θ",
        description=(
            "The take-off angle of a diffracted-beam monochromator crystal. It fixes "
            "the polarisation factor K at 1/(1 + cos²2θm), which is 0.556 for graphite "
            "(002) at Cu Kα. `Instrument.bragg_brentano` does that conversion. Leave it "
            "empty if there is no monochromator, which gives the unpolarised K = 0.5. "
            "The angle 26.6° belongs to Cu Kα. Graphite (002) diffracts other anodes at "
            "other angles, so compute it for your anode."
        ),
        unit="deg",
        typical="26.6° for graphite (002) at Cu Kα; 9.6-39.9° for the same "
                "crystal from Ag Kα to Cr Kα",
        anchor="theory/corrections.html#lorentz-polarisation",
    ),
    "ka2_ratio": HelpEntry(
        title="Kα2 to Kα1 ratio",
        description=(
            "The intensity of the Kα2 line relative to Kα1. 0.5 is the 2j+1 degeneracy "
            "ratio and the right starting value for every anode. Change it only when a "
            "monochromator or a filter has altered the doublet."
        ),
        default="0.5",
        typical="0.5",
        anchor="theory/peak-positions.html#wavelength-scales",
    ),
    "capillary_radius_mm": HelpEntry(
        title="Capillary radius",
        description=(
            "The radius of the capillary bore, measured inside the glass. It is an "
            "input for estimating µR and is never refined."
        ),
        unit="mm",
        typical="0.1-0.5 mm",
        anchor="theory/corrections.html#capillary-cylindrical-absorption",
    ),
    "packing_fraction": HelpEntry(
        title="Packing fraction",
        description=(
            "The fraction of the bore, or of the specimen slab, that solid occupies. It "
            "is an input for estimating µR and µt and is never refined. A tapped powder "
            "falls at 0.3-0.6, and random close packing of spheres is 0.64."
        ),
        default="0.6",
        typical="0.3-0.6",
        anchor="theory/corrections.html#attenuation-coefficients",
    ),
    "mu_r": HelpEntry(
        title="µR",
        description=(
            "The capillary absorption parameter. It is the linear attenuation "
            "coefficient times the bore radius. Leave it empty for no correction, "
            "because µR = 0 is the off state. It cannot be refined. It is exactly a "
            "reparameterisation of the phase scale and the displacement parameters, so "
            "the fit statistic cannot move. Its whole effect is a shift of every B by "
            "c(µR)·λ²/2."
        ),
        typical="0-1 for a typical capillary mount",
        anchor="theory/corrections.html#capillary-cylindrical-absorption",
    ),
    "mu_t": HelpEntry(
        title="µt",
        description=(
            "The flat-plate absorption parameter. It is the linear attenuation "
            "coefficient times the specimen thickness. What an empty value means "
            "depends on the geometry. On a Bragg-Brentano mount, empty is a thick "
            "specimen. There µt = 0 is a specimen of no thickness, and it is refused. "
            "In transmission, µt = 0 is legal and means a non-absorbing plate that "
            "still carries the sec θ footprint factor. Declaring a thickness for a "
            "genuinely thick specimen makes the fit worse and biases every B downwards."
        ),
        typical="empty for a thick reflection specimen; 1-5 for a thin "
                "transmission mount",
        anchor="theory/corrections.html#flat-plate-absorption",
    ),
    "thickness_mm": HelpEntry(
        title="Specimen thickness",
        description=(
            "For a reflection mount, the depth of the powder layer, excluding the "
            "holder. It is an input for estimating µt only. Leave it empty for a thick "
            "specimen."
        ),
        unit="mm",
        typical="0.1-2 mm for a transmission mount",
        anchor="theory/corrections.html#flat-plate-absorption",
    ),
}


#: One entry per control :class:`~rietx.schemas.indexing.IndexingControls`
#: carries, flattened one level: the eighteen fields of its ``search`` block
#: plus the five beside it.  These are search settings, not refined
#: quantities, so ``default`` is the schema's own value rendered as JSON and
#: ``tests/test_help.py`` crosses every one of them.
#:
#: The prose arrived from ``gui/src/lib/controls.ts`` in WP-1203, where it had
#: been the form's ``title=`` strings.  It moved rather than being rewritten:
#: the form was the only place several of these measurements were written down,
#: and a paraphrase here would have been a second account of them.
SEARCH_FIELD_HELP: dict[str, HelpEntry] = {
    "systems": HelpEntry(
        title="Crystal systems to search",
        description=(
            "Which crystal systems the search covers. Below 20 usable lines, a requested "
            "system with fewer than 5 lines per metric degree of freedom is dropped, "
            "unless no requested system is left. They run in decreasing symmetry, "
            "so a cubic answer arrives in seconds and a triclinic one in minutes. "
            "Restricting the systems says nothing about the specimen. The result lists "
            "the systems it searched and makes no claim about the others."
        ),
        typical="all seven; narrow only when a prior tells you the system",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "centrings": HelpEntry(
        title="Bravais centrings",
        description=(
            "Which lattice centrings to try within each system. Clearing one tick "
            "narrows the search, and the result records it. At least one must stay "
            "ticked in every system you search. Monoclinic A and I, and orthorhombic "
            "A and B, are searched only when a python call or a project file asks for "
            "them."
        ),
        typical="all of them; a wrongly excluded centring costs the true cell",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "preset": HelpEntry(
        title="Search preset",
        description=(
            "The named ceiling on the whole run. `quick`, the default, runs every "
            "engine and system under a measured ceiling and reports any truncation "
            "prominently. `full` has no ceiling. A whole-run budget that you type "
            "overrides the preset, and the result then records `custom`."
        ),
        typical="`quick` for a first look, `full` when the answer matters",
        anchor="reference/indexing.html#presets-budgets-and-the-three-states-of-a-system",
    ),
    "total_budget_seconds": HelpEntry(
        title="Whole-run budget",
        description=(
            "Wall-clock ceiling on the whole run, covering search, probe and validation "
            "together. Empty leaves the ceiling to the preset. A value here overrides "
            "the preset's ceiling, and the result records the preset as `custom`."
        ),
        unit="s",
        typical="empty; a few minutes to bound an interactive run",
        anchor="reference/indexing.html#presets-budgets-and-the-three-states-of-a-system",
    ),
    "budget_seconds": HelpEntry(
        title="Time per engine and system",
        description=(
            "Wall-clock time for one engine on one crystal system. It does not bound "
            "the whole run. Under a whole-run limit, no engine gets more than an "
            "equal share of the search's time on one system, whatever this value. "
            "An engine that this limit stops reports that system as incomplete. A "
            "negative result from an incomplete search is no evidence against a "
            "cell."
        ),
        unit="s",
        default="30.0",
        typical="30 s; raise it for a triclinic search you intend to trust",
        anchor="reference/indexing.html#presets-budgets-and-the-three-states-of-a-system",
    ),
    "min_d_axis": HelpEntry(
        title="Shortest principal d-spacing",
        description=(
            "The shortest principal d-spacing a candidate cell may have. It bounds "
            "d(100). For an oblique cell that is slightly stronger than a bound on the "
            "axis a."
        ),
        unit="Å",
        default="2.0",
        typical="2 Å for an inorganic phase",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "max_d_axis": HelpEntry(
        title="Longest principal d-spacing",
        description=(
            "The longest principal d-spacing a candidate cell may have. Raising it "
            "costs exponentially, because the domain grows and an exhaustive search "
            "covers all of it."
        ),
        unit="Å",
        default="25.0",
        typical="25 Å; raise it only for a genuinely large cell",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "min_volume": HelpEntry(
        title="Smallest cell volume",
        description=(
            "The smallest cell volume a candidate may have. It removes the tiny cells "
            "that index a few lines by coincidence."
        ),
        unit="Å³",
        default="15.0",
        typical="15 Å³",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "max_volume": HelpEntry(
        title="Largest cell volume",
        description=(
            "The largest cell volume a candidate may have, used exactly as you give it. "
            "Empty takes the per-system envelope of Smith (1977) from the data-quality "
            "report, with the calibration slack that the engines apply to a mean line."
        ),
        unit="Å³",
        typical="empty; state it only when you know the volume",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "n_unindexed": HelpEntry(
        title="Unindexed lines allowed",
        description=(
            "How many search lines a cell may leave unindexed. Empty (the "
            "default) is two. A run where no two engines agree on a lattice "
            "is searched again accepting a cell that indexes 60 % of the "
            "search lines and the five strongest; `'inliers'` searches that "
            "way from the start. A number forbids the retry. Raising it "
            "manufactures cells, because every tolerated line is one more "
            "coincidence that a wrong metric is allowed. Four is a "
            "statement that you know something about the specimen, such as "
            "an impurity."
        ),
        typical="empty; `'inliers'` on a pattern with a known impurity",
        anchor="reference/indexing.html#driven-lines-and-the-inlier-rule",
    ),
    "n_search_lines": HelpEntry(
        title="Lines that drive the search",
        description=(
            "How many of the strongest observed lines drive the search. Raising it is "
            "not free. A cell must index all but the allowance of these lines, so every "
            "extra foreign line can refute the true cell. On a 68-line list the "
            "certified lattice is lost at 32."
        ),
        default="20",
        typical="20; foreign lines live in the tail of a list",
        anchor="reference/indexing.html#driven-lines-and-the-inlier-rule",
    ),
    "k_sigma": HelpEntry(
        title="Matching window in σ",
        description=(
            "The matching window in units of each line's own σ. Three is a calibrated "
            "99.7 % window and needs no tuning. The systematic 2θ allowance is the "
            "other half of the window, and a displaced pattern needs that half."
        ),
        default="3.0",
        typical="3",
        anchor="reference/peaks.html#the-systematic-shift-and-the-window-it-opens",
    ),
    "shift_allowance_deg": HelpEntry(
        title="Systematic 2θ allowance",
        description=(
            "A systematic 2θ allowance that you have measured. It is the amplitude that "
            "the matching window has to span. The residual scatter left after fitting a "
            "template is a different quantity. The two differ by 4.3× on a certified "
            "pattern, and declaring the scatter finds no cell at all. Zero lets the "
            "engines assume their own allowance and caps the confidence they may "
            "report."
        ),
        unit="deg 2θ",
        default="0.0",
        typical="0 unless an internal standard measured the shift",
        anchor="reference/peaks.html#the-systematic-shift-and-the-window-it-opens",
    ),
    "shift_template": HelpEntry(
        title="Shift template",
        description=(
            "The physical cause of the 2θ shift, if you know it. A candidate that "
            "survives the search is refitted with this correction. The refit stops a "
            "widened search from reporting a biased cell."
        ),
        typical="`cos_theta` for specimen displacement, `constant` for a zero-point shift",
        anchor="reference/peaks.html#the-systematic-shift-and-the-window-it-opens",
    ),
    "max_candidates": HelpEntry(
        title="Candidates reported",
        description=(
            "How many candidates the final list holds after the engines are merged and "
            "ranked. It also sets the validation cost, since every reported candidate "
            "needs a validation fit. Each engine hands five times this number to the "
            "merge, so the cap never decides a rank."
        ),
        default="12",
        typical="12",
        anchor="reference/indexing.html#the-result-object",
    ),
    "seed": HelpEntry(
        title="Random seed",
        description=(
            "The seed of the stochastic engine's random number generator. Every result "
            "records it, so you can reproduce a run from what it reports."
        ),
        default="0",
        typical="0",
        anchor="reference/indexing.html#the-search-specification",
    ),
    "prior_cells": HelpEntry(
        title="Analogue cells",
        description=(
            "Cells from a structural analogue, each given as a b c α β γ. The cell's "
            "crystal system moves to the front of the queue, its metric seeds the "
            "stochastic engine, and the cell itself is checked against the lines. A "
            "prior steers the search. A wrong one costs time and cannot rule out the "
            "true cell, and the result records what it changed."
        ),
        typical="empty; one analogue cell when the chemistry suggests one",
        anchor="reference/indexing.html#priors-from-a-structural-analogue",
    ),
    "prior_spacegroups": HelpEntry(
        title="Analogue space groups",
        description=(
            "Space-group symbols from a structural analogue, such as `R -3 c`. Each "
            "moves its crystal system to the front of the queue and, beside a matching "
            "prior cell, supplies its centring."
        ),
        typical="empty",
        anchor="reference/indexing.html#priors-from-a-structural-analogue",
    ),
    "engines": HelpEntry(
        title="Engines to run",
        description=(
            "Which searches run. Keep the default of all of them. High confidence means "
            "that every engine that ran found the same lattice, so a subset narrows "
            "what the answer can say."
        ),
        typical="all of them",
        anchor="reference/indexing.html#three-engines-and-why-the-default-is-all-of-them",
    ),
    "validate_candidates": HelpEntry(
        title="Pawley validation",
        description=(
            "Pawley validation of the top candidates. Turning it off caps every "
            "candidate at medium confidence, because the figure-of-merit panel cannot "
            "see a reflection predicted where the pattern has no intensity. Turn it off "
            "only to save time on a first look."
        ),
        default="true",
        typical="on",
        anchor="reference/indexing.html#the-pawley-validation",
    ),
    "check_top": HelpEntry(
        title="Candidates checked in depth",
        description=(
            "How many candidates get the per-candidate checks: the ambiguity search and "
            "the Pawley validation fit. Empty takes the package default plus "
            "every candidate that the confidence gate could promote."
        ),
        typical="empty",
        anchor="reference/indexing.html#the-pawley-validation",
    ),
    "formula": HelpEntry(
        title="Specimen formula",
        description=(
            "The specimen's chemical formula, written as a chemist writes it, with `·` "
            "before water of crystallisation. Each candidate then shows Z, the formula "
            "units its volume holds by Hofmann's (2002) average atomic volumes. Z moves "
            "no search and no rank. A correct inorganic cell reads 0.4 to 0.9 of its "
            "true Z, so read Z as a guide rather than a test."
        ),
        typical="empty",
        anchor="reference/indexing.html#a-volume-window-from-the-formula",
    ),
    "temperature": HelpEntry(
        title="Pattern temperature",
        description=(
            "The temperature the pattern was measured at, which scales the formula's "
            "volumes for thermal expansion. Empty reads 298 K. It needs a formula."
        ),
        unit="K",
        typical="empty at room temperature",
        anchor="reference/indexing.html#a-volume-window-from-the-formula",
    ),
}


#: The result types whose fields :data:`RESULT_FIELD_HELP` describes, named as
#: data so ``tests/test_help.py`` can resolve each to its class and cross the
#: arm against its ``model_fields``.  The first four are the types whose fields
#: record what a fit *did*: ``StageResult``, ``SeriesEntry`` and
#: ``RefinementResult`` are the action-record types the generality record's
#: § Acceptance names, and ``SeriesResult`` is where WP-2003's demoted step
#: statistic lands.  ``ResidualPeak`` and ``FlankEvidence`` are the report's
#: rows WP-1977 put evidence on in place of a suggestion, the seat the
#: generality record's § Demotion names for a statistic with its meaning.
#: ``StrainAnalysis`` is here because its ratio means two things, and two of
#: its fields say which (WP-2348).
#: Names rather than classes, because this module imports nothing but the
#: standard library at its top.
RESULT_FIELD_TYPES: tuple[str, ...] = (
    "RefinementResult", "StageResult", "SeriesEntry", "SeriesResult",
    "ResidualPeak", "TOFResidualPeak", "FlankEvidence", "StrainAnalysis")

#: One entry per field of every type in :data:`RESULT_FIELD_TYPES`, keyed
#: ``"<Type>.<field>"`` (WP-2037).  A number in a result field costs nothing
#: until somebody reads it, where a diagnostic is a message on every run that
#: raises it, so a statistic demoted out of the diagnostics moves into a field
#: and keeps its explanation here.  :func:`explain` answers these keys beside
#: the diagnostic codes.  A field's default is its empty state, so instead of
#: quoting it an entry says what the empty state *means* — ``None`` is "not
#: measured here", never "no" (WP-1076).  ``unit`` is the field's own where it
#: has one.
RESULT_FIELD_HELP: dict[str, HelpEntry] = {
    # ---------------------------------------------------------- RefinementResult
    "RefinementResult.status": HelpEntry(
        title="Solver exit",
        description=(
            "How the solver stopped: `converged`, `max_iter` or `diverged`. It makes "
            "no claim that the fit is good, since a model that matches nothing can "
            "converge. Quality is in `diagnostics`. `usable` is `converged` with no "
            "error-level diagnostic. A refinement raises none at that level today, so "
            "compare `statistics.rwp` with `statistics.rwp_without_phases`."
        ),
        anchor="theory/convergence.html#the-criterion",
    ),
    "RefinementResult.mode": HelpEntry(
        title="Intensity mode",
        description=(
            "How the fit treated the peak intensities. `rietveld` computes them from "
            "the structure; `lebail` and `pawley` extract them from the pattern and "
            "refine no structure. `pawley` refines them in the least squares. `lebail` "
            "shares the counts out between solves, so it needs a cell and widths near "
            "the answer and ends at a higher Rwp. In a `rietveld` fit, a phase whose "
            "`Phase.intensities` is `pawley` refines one intensity per reflection. "
            "One whose value is `extracted` takes them from a table held from an "
            "earlier extraction. The field still reads `rietveld` for such a fit."
        ),
        anchor="theory/forward-model.html#a-pawley-phase-beside-rietveld-phases",
    ),
    "RefinementResult.parameters": HelpEntry(
        title="Refined parameters",
        description=(
            "Every parameter the fit determined: the free ones and the tied or derived "
            "ones that follow them, each with its value, its esd and whether it sits on "
            "a bound. A parameter no stage freed, or one the fit held because the data "
            "could not see it, is absent."
        ),
    ),
    "RefinementResult.statistics": HelpEntry(
        title="Agreement indices",
        description=(
            "The agreement indices of the answer as Toby (2006) defines them: Rwp, Rp, "
            "Rexp, χ² and the goodness of fit, beside the point and parameter counts "
            "they rest on and the largest shift over esd in the final step. "
            "`rwp_without_phases` is the Rwp of the declared background with no phase, "
            "refitted from scratch over the same channels and esds. If `rwp` is no lower, "
            "the phases explain nothing of the pattern. A coefficient the fit held stays "
            "held, one with limits stays inside them, and declared humps and sharp peaks "
            "keep the fit's values."
        ),
    ),
    "RefinementResult.stages": HelpEntry(
        title="Stage records",
        description=(
            "One record per stage the fit ran, in order, ending with the closing stage "
            "where the plan has one. Each says what the stage freed, what it held and "
            "why, and what it cost. `None` after you return to a step in the History, "
            "which keeps no record of its stage."
        ),
        anchor="theory/estimation.html#staged-strategy-and-series",
    ),
    "RefinementResult.diagnostics": HelpEntry(
        title="Findings",
        description=(
            "Every finding the fit raised, each with a code, a level, a message, the "
            "paths it is about and a suggested action. A `warning` is to be answered "
            "before quoting what it names; an `error` means the values are not a "
            "refinement of this model. `rietx.help.explain` says what a code means."
        ),
    ),
    "RefinementResult.provenance": HelpEntry(
        title="Provenance",
        description=(
            "What produced the result: the package and schema versions, the backend "
            "and its precision, the solver, the version of the report thresholds and "
            "when it was made."
        ),
    ),
    "RefinementResult.node_id": HelpEntry(
        title="History node",
        description=(
            "The history node this fit committed, which `Refinement.checkout` can "
            "restore. `None` when the refinement ran with history disabled."
        ),
    ),
    "RefinementResult.tree_id": HelpEntry(
        title="History tree",
        description=(
            "The history tree that node belongs to. A tree is pinned to one pattern by "
            "its data fingerprint. `None` when the refinement ran with history disabled."
        ),
    ),
    "RefinementResult.two_theta": HelpEntry(
        title="Fitted channels",
        description=(
            "The 2θ of every channel the fit used, in order. A channel outside the fit "
            "range or inside an excluded region is absent, so this can be shorter than "
            "the pattern file. `None` on a time-of-flight fit, whose channels are in "
            "`tof`."
        ),
        unit="deg 2θ",
    ),
    "RefinementResult.tof": HelpEntry(
        title="Fitted channels, in flight time",
        description=(
            "The flight time of every channel a time-of-flight fit used, in order. It "
            "takes the place of `two_theta`, which is `None` on such a fit, and "
            "`axis` says which of the two is set. A channel outside the fit range or "
            "inside an excluded region is absent."
        ),
        unit="µs",
    ),
    "RefinementResult.y_obs": HelpEntry(
        title="Observed intensity",
        description=(
            "The observed intensity at each fitted channel, in the pattern's "
            "own intensity units. It is what the residual was computed against."
        ),
    ),
    "RefinementResult.y_calc": HelpEntry(
        title="Calculated intensity",
        description=(
            "The calculated intensity at each channel at the refined values, background "
            "included. The weighted difference between `y_obs` and this is what the "
            "fit minimised."
        ),
    ),
    "RefinementResult.y_background": HelpEntry(
        title="Background curve",
        description=(
            "The background part of `y_calc` at each channel: the whole declared "
            "background, any background humps included."
        ),
    ),
    "RefinementResult.y_background_esd": HelpEntry(
        title="Background curve esd",
        description=(
            "On a fit with refined Pawley intensities, the esd of `y_background` at "
            "each fitted channel, from the data rows alone: how firmly the data fix "
            "the curve. That is a Pawley fit, or a Rietveld fit with a phase whose "
            "`Phase.intensities` is `pawley`. It is a precision "
            "and not a check that the curve is right. An element is `None` where a "
            "direction the data do not fix reaches that channel, and the whole field "
            "is `None` on any other fit."
        ),
    ),
    "RefinementResult.sigma": HelpEntry(
        title="Channel weights",
        description=(
            "The σ each channel was weighted by: the file's esd column where it has "
            "one, else the Poisson estimate, widened only where a measured background "
            "adds its own counting statistics. Read it through `RefinementResult.sig`, "
            "which every weighted residual in the package divides by."
        ),
    ),
    "RefinementResult.ticks": HelpEntry(
        title="Reflection positions",
        description=(
            "Where the model puts each reflection, keyed by phase name: the Bragg "
            "angle plus the zero shift and the geometry's own shift. Every emission "
            "line's image is listed, so a Kα2 reflection has a tick of its own."
        ),
        unit="deg 2θ",
    ),
    "RefinementResult.tick_hkl": HelpEntry(
        title="Reflection indices",
        description=(
            "Which reflection each tick in `ticks` is, as Miller indices h k l, paired "
            "with the positions by index. A satellite carries a fourth number, its "
            "order. A key is absent rather than empty where the ticks have no index, as "
            "for peaks declared by their centre."
        ),
    ),
    "RefinementResult.radiation": HelpEntry(
        title="Radiation",
        description=(
            "The source the fit used: its kind and each emission line's wavelength at "
            "the answer, primary first, so a refined wavelength is recorded as "
            "refined. `Radiation.dispersion` holds the f′ and f″ each phase was "
            "computed with, per emission line. `RefinementResult.plot` names the "
            "source on the 2θ axis. `None` means not recorded, as in a result saved "
            "before the field existed."
        ),
        anchor="reference/figures.html#the-fit-figure",
    ),
    "RefinementResult.qpa": HelpEntry(
        title="Weight fractions",
        description=(
            "The weight fraction of each modelled phase from the refined scales (Hill "
            "and Howard, 1987), with esds from the correlated scale block. The "
            "fractions are of the crystalline phases in the model, so they sum to one "
            "whatever else the specimen holds. Where the answer did not refine a phase's "
            "scale, its row names that scale in `conditional_on`. "
            "`None` in Le Bail and Pawley fits, and "
            "where the fractions could not be formed, which `QPA_UNAVAILABLE` reports. "
            "A phase fitted by Pawley inside a Rietveld fit has no structure to give "
            "its Z·M·V. Its fraction is `None`, `structure_free_phases` lists it, and "
            "the other fractions sum to one among the phases fitted from a structure. "
            "The same goes for a phase that states a cell and no atoms. "
            "A phase holding extracted intensities is treated the same way until its "
            "cell mass is calibrated on a weighed mixture (PONKCS; Scarlett and "
            "Madsen, 2006). A calibrated phase's row names the calibration in "
            "`cell_mass_calibration`. Every fraction's esd is then conditional on that "
            "constant, and `weight_fraction_calibration_stderr` gives the constant's "
            "own share."
        ),
        anchor="theory/corrections.html#quantitative-phase-analysis-and-microabsorption",
    ),
    "RefinementResult.phase_agreement": HelpEntry(
        title="Per-phase R-factors",
        description=(
            "Each phase's Bragg R-factor and structure-factor R-factor, with the number "
            "of reflections behind them (`optimize.statistics.structure_r_factors`). "
            "A reflection centred outside the fitted range or in an excluded region is "
            "left out. The observed intensities are partitioned by the model's own prediction, so "
            "a low value is not evidence that a phase is present. Empty outside "
            "Rietveld mode. A phase fitted by Pawley inside a Rietveld fit has no row."
        ),
    ),
    "RefinementResult.texture": HelpEntry(
        title="Texture evidence",
        description=(
            "For each phase with a spherical-harmonics texture, the texture index and "
            "the smallest pole-density multiplier over its reflections and over the "
            "whole sphere. A negative minimum is an unphysical texture, which "
            "`TEXTURE_NOT_POSITIVE` reports. Empty when no phase declares one, outside "
            "Rietveld mode and in a joint fit."
        ),
    ),
    "RefinementResult.data_support": HelpEntry(
        title="Observations against parameters",
        description=(
            "How many independent observations the pattern holds: the reflections "
            "measured, the count corrected for overlap, and each per structural "
            "parameter (`optimize.statistics`). Its `shells` split both counts by d. "
            "Where a shell's overlap-corrected count falls behind its count, its "
            "reflections share their intensity with stronger neighbours. It gates "
            "nothing. `None` for a joint "
            "fit, and for a result recorded before the field."
        ),
    ),
    "RefinementResult.absorption": HelpEntry(
        title="Absorption correction",
        description=(
            "The specimen absorption correction the fit applied, for a capillary or a "
            "flat plate, with the change in Biso it is equivalent to. That change, not "
            "Rwp, is what the correction buys. `None` when no correction applied, and "
            "outside Rietveld mode."
        ),
    ),
    "RefinementResult.instrument_at_defaults": HelpEntry(
        title="Instrument values at package defaults",
        description=(
            "The instrument values this fit held at a value equal to a package default, "
            "keyed by path: an unstated geometry, a polarisation held at 0.5 or 0.99, a "
            "Kα2/Kα1 ratio held at 0.5, and, where the fit has a specimen displacement, "
            "the 217.5 mm goniometer radius its millimetres scale with. Only the value is "
            "checked, so a value you typed that equals one of these is listed too. A refined value is measured and "
            "never listed. Empty when no held value equals a default; `None` for a "
            "result stored before the field. A joint fit lists every pattern's, a "
            "pattern's own keyed `pattern.<h>.` and a shared one bare, as in "
            "`parameters`."
        ),
    ),
    "RefinementResult.air_scatter_chi2_share": HelpEntry(
        title="χ² share of an undeclared air-scatter term",
        description=(
            "The fraction of this fit's χ² a 1/(2θ) air-scatter column would remove "
            "from a P-spline background that declares none, in one step on the final "
            "residual with the Bragg model held. It is `0.0` where that step removes "
            "nothing, or where the term, bounded at zero, could only take a negative "
            "coefficient. It is no verdict on a rise: a spline too stiff for its "
            "background reads a few hundredths where the pattern has none. "
            "`None` for any other background, one with no smoothing penalty, one that "
            "already declares the term, and a time-of-flight bank. A joint fit has one per pattern, on "
            "`patterns[h].air_scatter_chi2_share`."
        ),
    ),
    "RefinementResult.roughness_intensity_decrease": HelpEntry(
        title="Largest surface-roughness correction",
        description=(
            "The largest fraction of intensity the surface-roughness correction removes "
            "at any reflection of this fit. Set it beside the counting error of the "
            "lowest-angle reflections: the data did not measure a correction smaller "
            "than that, so `a`, `b` or τ is then no roughness to quote. It reads near "
            "zero where the pattern starts above the angles where roughness acts. "
            "`None` where the geometry declares no roughness. A joint fit has one per pattern, on "
            "`patterns[h].roughness_intensity_decrease`."
        ),
    ),
    "RefinementResult.hump_width_ratios": HelpEntry(
        title="Width of each background hump",
        description=(
            "Each declared background hump's fitted FWHM divided by the instrument's "
            "FWHM at its position, keyed by the hump's `fwhm` path. Diffuse or amorphous "
            "scattering is many instrument widths wide. A value near 1 is as sharp as a "
            "reflection, so the hump may sit on a line of a phase you have not declared. "
            "No limit is applied, because a real feature can be a few widths wide. An "
            "entry of `None` means the instrument's width cannot be evaluated at that "
            "angle. An empty table means no hump is declared. `None` on a time-of-flight "
            "bank, where `HUMP_TOO_NARROW` reports a narrow hump. A joint fit has one "
            "table per pattern, on `patterns[h].hump_width_ratios`."
        ),
    ),
    "RefinementResult.low_angle_residual": HelpEntry(
        title="Residual below the first reflection",
        description=(
            "How large the misfit is below the first reflection, where no phase, "
            "emission line or declared peak puts intensity. `first_reflection` is the "
            "2θ of the lowest reflection the data can see, and the `n_channels` fitted "
            "channels below `below` (two of its FWHM lower) are read. `chi2_ratio` is "
            "their mean squared weighted residual over the whole pattern's reduced χ², "
            "so 1 means the misfit there is like the rest of the pattern's. A high ratio "
            "has several causes: air scatter, a beam-stop tail, or a real diffuse "
            "component. The ratio does not say which, and a mean over a few channels is "
            "noisy. `fit_range` says what a 2θ limit or an excluded region left out. "
            "`None` when no channel lies below, when no reflection carries intensity, "
            "and on a time-of-flight bank. A joint fit has one per pattern, on "
            "`patterns[h].low_angle_residual`."
        ),
    ),
    "RefinementResult.overlap_groups": HelpEntry(
        title="Overlapping reflections of a Pawley fit",
        description=(
            "Every group of reflections that lie within half a peak width of a neighbour, "
            "one `OverlapGroup` each. `hkl` and `phase_index` list its reflections. "
            "`intensity` is their summed intensity and `stderr` the esd of the sum. "
            "The members' own esds added in quadrature overstate it, because the members "
            "are negatively correlated. A `stderr` of `None` means the data do not "
            "determine the sum either. A group of two phases has a sum that belongs to "
            "neither phase alone. Reflections whose d-spacings agree in every cell of the "
            "space group are refined as one intensity, and their sums are in "
            "`ReflectionState.merged_groups`. An empty list means no reflections overlap. "
            "`None` outside a Pawley fit. A joint fit has one list per pattern, on "
            "`patterns[h].overlap_groups`."
        ),
    ),
    "RefinementResult.restraints": HelpEntry(
        title="Restraint deviations",
        description=(
            "Each soft restraint's deviation from its target in units of its σ, and "
            "the pooled restraint χ². A large deviation is a restraint fighting the "
            "data, however good Rwp looks. `None` when the model declared none."
        ),
    ),
    "RefinementResult.geometry": HelpEntry(
        title="Bond geometry",
        description=(
            "Bond distances and angles of the refined structure, each with an esd "
            "propagated through the whole covariance beside the diagonal-only one. An "
            "esd that cannot be measured is absent rather than zero. `None` outside "
            "Rietveld mode and when the result did not come from a fit."
        ),
    ),
    "RefinementResult.distortion_totals": HelpEntry(
        title="Irrep blocks of a child on mode amplitudes",
        description=(
            "One `DistortionTotal` per irrep block, every mode sharing one irrep, k and "
            "isotropy group, of each phase stated on mode amplitudes: A_τ, the norm of the "
            "block's amplitudes in Å, with its esd from the block's own covariance, "
            "labelled 'linearised; undefined at A_τ = 0 and Rice-biased below about 2 "
            "esd'; Hotelling's T² with the mode count m and no p, because χ² is even in "
            "an amplitude that breaks the parent's symmetry, so where the block's truth "
            "may be zero T² is about 4 × the likelihood ratio and a χ²_m p is wrong "
            "exactly there; whether the block alone has the child's group; the sign "
            "convention; the largest displacement; and the Γ1 strain between the refined "
            "parent cell and the record's fixed reference, per parent axis with its esd "
            "(`reference_strain`), since A_τ is read in that reference and never "
            "re-decomposed: a parent cell stated off the crystal's rescales every A_τ (by "
            "1/(1 + ε) for a cubic parent). A correlation inside one irrep "
            "block is a basis artefact; A_τ, its esd, T² and the block comparison are "
            "basis-invariant. `Refinement.distortion_block_tests` refits with any blocks "
            "held at 0 and reports ΔBIC at N/f² and Λ = Δχ²/(χ²_red·f²) with its p. Λ is "
            "Hamilton's F form on rietx's esd scale; it holds its size on white-noise "
            "nulls; under model misfit it can call a block that absorbs misfit, so it is "
            "not a test of zero. With a bar it adds `A_det`, measured +2 % (five-mode Γ "
            "block), +9 to +12 % (ten-mode zone-boundary block) and +48 % (one mode of a "
            "57-mode P1 child) off the 50 % point at bar 6 on LaMnO₃ white noise, and "
            "uncalibrated on misfit; a bar needs the caller's `detectability_probe` (Å), "
            "which has no default. `None` when no phase carries `distortion_modes`, and on "
            "a joint fit's result, whose builder writes none of the per-phase technique "
            "fields (geometry, cell volumes and this one alike)."
        ),
        anchor="reference/parameter-table.html#what-the-fit-reports-about-the-blocks",
    ),
    "RefinementResult.magnetic_width_rungs": HelpEntry(
        title="A moment with the magnetic widths held and free",
        description=(
            "One row per moment of a plan that refined it with every magnetic width "
            "held at the value it had, then freed a width in a later stage; moments tied "
            "to move together share a row. It holds the names of the first stage with "
            "the widths held and the last with one free, |m| and its esd from each, "
            "Δ|m| in μ_B, the widths with their esds, and any other path free after the "
            "held stage and not in it. A variable that drives only magnetic widths is "
            "left out of that list; one that drives a width and something else is in it. "
            "The row carries no verdict. In the linear regime the "
            "shift, in the held fit's esds, is ρ/√(1−ρ²) times the width's own "
            "value/esd, so it measures how strongly the width correlates with the "
            "moment, not whether the width is real. Settle the low-angle asymmetry, "
            "then compare the lowest magnetic line's shape with the widths held and "
            "free; if the shape does not decide, quote both moments, with the "
            "difference as a systematic. The field is `None` when the plan never "
            "fitted the moment with the widths held, as when its only stages with the "
            "moment free also free a width. Also `None` on a joint fit's result and on "
            "`run_stage`'s."
        ),
    ),
    "RefinementResult.cell_volumes": HelpEntry(
        title="Cell volumes",
        description=(
            "Each phase's unit-cell volume with its esd through the covariance of the "
            "cell parameters, in every mode, since a Le Bail cell is a measurement too. "
            "`None` when the result did not come from a fit."
        ),
        unit="Å³",
    ),
    "RefinementResult.fit_range": HelpEntry(
        title="Fit range",
        description=(
            "Which part of its file the fit fitted: the file's range and point "
            "count, the 2θ limits and excluded regions as asked and as applied, "
            "the fitted channels and the counts on each side. `outside` holds one "
            "span per stretch the limits and excluded regions cut (a channel "
            "left out only for a σ of zero or below is in no span; `sigma_rule` "
            "counts it), with its share of the file's "
            "counts, its level and slope at the cut against the fitted median, "
            "its largest excess over the background envelope, and the "
            "reflections the model put in it or within 3 of their own FWHM of its "
            "edge (`straddle_fwhm`). Past a range end that list reaches about half "
            "a degree (`reflections_searched`), so it counts no more than the cut "
            "touches. Facts, with no "
            "threshold: nothing reads them to decide anything. A joint fit has "
            "one per pattern, on `PatternResult.fit_range`, and `None` here. `None` "
            "too for a time-of-flight bank (its cuts are in microseconds) and for a "
            "result no fit made."
        ),
    ),
    "RefinementResult.microstructure": HelpEntry(
        title="Size and strain",
        description=(
            "Each phase's coherent domain size and microstrain as physical numbers, "
            "with the Gaussian and Lorentzian readings given separately and the Scherrer "
            "constant used. A width "
            "within 1.645 esds of zero reads as a one-sided 95 % bound instead, a size's "
            "`lower` or a strain's `upper`, read off the esd with no refit. Empty when "
            "the fit had no compiled model to read a wavelength from."
        ),
    ),
    "RefinementResult.identifiability": HelpEntry(
        title="Degeneracy evidence",
        description=(
            "What the final Jacobian says about parameters the data cannot separate: "
            "how much of each structural column the background or an extra peak could "
            "imitate, how far surface roughness and the displacement parameters could "
            "imitate each other, the strongest correlations, the soft modes and the held "
            "parameters the free ones could absorb. A soft mode is a combination of parameters. Near an eigenvalue of 0 "
            "its parameters trade freely, and their separate esds are not independent. "
            "A stored result keeps what the fit measured and cannot recompute "
            "it. `None` when the result did not come from a fit that ran the guards."
        ),
    ),
    "RefinementResult.parametric": HelpEntry(
        title="Parametric coefficients",
        description=(
            "The coefficients of every parametric equation a joint fit refined, in the "
            "caller's units at the equation's reference, each with its esd from the "
            "joint covariance or `None` where that gives none. `None` when no "
            "parametric equation was declared."
        ),
    ),
    "RefinementResult.parametric_form": HelpEntry(
        title="Parametric form tests",
        description=(
            "For each parametric equation, in declaration order, whether its form "
            "survives the data. `None` exactly when `parametric` is."
        ),
    ),
    "RefinementResult.parametric_form_joint": HelpEntry(
        title="Joint parametric form test",
        description=(
            "The form test of every tested parametric equation at once: the χ² that "
            "freeing each equation's target in every pattern would remove. It catches "
            "two wrong equations that each pass while the other is freed. `None` "
            "unless two or more equations were tested."
        ),
    ),
    "RefinementResult.parametric_equations": HelpEntry(
        title="Resolved parametric equations",
        description=(
            "Each parametric equation as the fit resolved it, with its coefficients' "
            "covariance in the caller's units, in declaration order. "
            "`RefinementResult.parametric_value` evaluates one at any coordinate. "
            "`None` exactly when `parametric` is, and on a result written before the "
            "field."
        ),
    ),
    "RefinementResult.n_extra_components": HelpEntry(
        title="Declared extra components",
        description=(
            "How many additive non-Bragg components the instrument declared, background "
            "humps and sharp peaks together, whether or not any was freed. `0` means "
            "none was declared; `None` means nothing counted, as in a joint fit or a "
            "result recorded before the field."
        ),
    ),
    "RefinementResult.n_background_components": HelpEntry(
        title="Declared background components",
        description=(
            "How many of the declared extra components land in the background. This is "
            "the background flexibility the caller granted, which a reader comparing "
            "two Rwp values needs to see. `0` means none; `None` means nothing counted."
        ),
    ),
    "RefinementResult.sigma_rule": HelpEntry(
        title="Which σ weighted the fit",
        description=(
            "How many fitted points the file's own esd weighted (`n_file_sigma`), how "
            "many the Poisson σ = √max(y, 1) weighted (`n_poisson_sigma`), and how "
            "many points inside the fitted range left the fit because their esd was "
            "zero or negative (`n_nonpositive_excluded`). The first two add up to the "
            "fit's point count. `None` means nothing counted: a joint fit, which "
            "counts per pattern, or a result recorded before the field existed."
        ),
    ),
    "RefinementResult.patterns": HelpEntry(
        title="Per-pattern results",
        description=(
            "One slice per pattern of a joint fit, each with its own "
            "curves, statistics and diagnostics, while `statistics` is then the pooled "
            "figure. Empty for an ordinary fit. `RefinementResult.for_pattern` gives "
            "one slice in a single fit's shape."
        ),
    ),
    # --------------------------------------------------------------- StageResult
    "StageResult.name": HelpEntry(
        title="Stage name",
        description=(
            "The stage's name from the plan. The stage a plan appends to converge the "
            "answer is named by `strategy.staged.CLOSING_STAGE_NAME`."
        ),
    ),
    "StageResult.status": HelpEntry(
        title="Stage solver exit",
        description=(
            "How the solver stopped in this stage: `converged`, `max_iter` or "
            "`diverged`. Earlier stages of a plan stop at a looser tolerance on "
            "purpose (`ftol`), so the last stage's exit is the one about the answer."
        ),
        anchor="theory/convergence.html#the-criterion",
    ),
    "StageResult.lebail_cycles_run": HelpEntry(
        title="Le Bail cycles run",
        description=(
            "The cycles each partition of the stage ran, in order: before the solve, "
            "then after it. A Newton iteration counts as one cycle. A stage whose solve "
            "stopped has only the partition before it. It is empty where none ran: a "
            "Rietveld or a Pawley stage."
        ),
    ),
    "StageResult.lebail_settled": HelpEntry(
        title="Le Bail partition settled",
        description=(
            "Whether each of the stage's partitions met `lebail_tol` under its cap of "
            "`lebail_cycles`. It is empty where nothing was asked: another mode, or "
            "a fixed count."
        ),
    ),
    "StageResult.n_iterations": HelpEntry(
        title="Residual evaluations",
        description=(
            "The residual evaluations the stage's solve made, the starting one "
            "included, and both solves where the stage solved twice. The name says "
            "iterations but the count is evaluations, the unit a stage's `max_iter` "
            "budget is converted to through `NFEV_PER_ITERATION`."
        ),
    ),
    "StageResult.cost_initial": HelpEntry(
        title="Starting cost",
        description=(
            "The least-squares cost when the stage started: half the sum of squared "
            "weighted residuals over every row, the penalty and restraint rows included "
            "(`model.rows`)."
        ),
    ),
    "StageResult.cost_final": HelpEntry(
        title="Final cost",
        description=(
            "The least-squares cost where the stage stopped, on the same terms as "
            "`cost_initial`. The pair says how much the stage improved the fit."
        ),
    ),
    "StageResult.freed": HelpEntry(
        title="Parameters refined",
        description=(
            "The parameter paths this stage's `turn_on` patterns freed, less any the "
            "stage held. A locked, tied or held path is never here, and "
            "`ParameterRow.held_because` says why."
        ),
    ),
    "StageResult.ftol": HelpEntry(
        title="Tolerance the stage ran at",
        description=(
            "The relative cost-decrease tolerance this stage stopped at. `None` means "
            "the solver's own default, which a plan's last declared stage and its "
            "closing stage take; an earlier stage takes the plan's `intermediate_ftol` "
            "unless it declares its own."
        ),
        anchor="theory/convergence.html#the-criterion",
    ),
    "StageResult.shift_over_esd_tol": HelpEntry(
        title="Shift test the stage stopped on",
        description=(
            "The fraction of its esd that every free parameter's undamped shift had to "
            "fall under for this stage to stop. A plan's last declared stage and its "
            "closing stage take the plan's `shift_over_esd_tol`, 0.1 by default, the "
            "convergence test of McCusker et al. (1999). `None` means the stage stopped "
            "on its `ftol` alone: an earlier stage, a stage declaring its own `ftol`, "
            "or a plan that sets the field to `None`."
        ),
        anchor="theory/convergence.html#the-stop-on-the-last-stage",
    ),
    "StageResult.shift_over_esd": HelpEntry(
        title="Shift test's reading",
        description=(
            "The largest shift over its esd the shift test last read, the number "
            "it compared with `shift_over_esd_tol`. `None` means no test ran."
        ),
        anchor="theory/convergence.html#the-stop-on-the-last-stage",
    ),
    "StageResult.predicted_chi2_reduction": HelpEntry(
        title="Predicted reduction in χ²",
        description=(
            "How far the last step the shift test read was predicted to lower χ², "
            "as a fraction of χ². Over `predicted_chi2_reduction_tol`, 0.01 by default, "
            "the test does not stop a stage. `None` means no shift test ran, or a "
            "result from before 1.16."
        ),
        anchor="theory/convergence.html#the-stop-on-the-last-stage",
    ),
    "StageResult.window_area_tol": HelpEntry(
        title="Profile window fraction",
        description=(
            "The fraction of each peak's area this stage's profile windows dropped. "
            "`None` means `model.forward.WINDOW_AREA_TOL`, which every declared stage "
            "takes, and the closing stage runs at the plan's `closing_window_tol`, "
            "a number by then: `\"auto\"`, the default, is settled when the fit "
            "starts, to 1e-3 where the fit frees a magnetic width. "
            "`model.forward.recorded_window_tol` turns this into what `compile_model` "
            "needs to reproduce the result's curves. A time-of-flight bank's stages "
            "all record `None`: its windows are sized by `lorentz_window_tol`."
        ),
    ),
    "StageResult.lorentz_window_tol": HelpEntry(
        title="Lorentzian window tolerance",
        description=(
            "Time-of-flight only. The fraction of each peak's Lorentzian component, "
            "per side, this stage's windows were sized to leave outside, read off "
            "the model it ran on: the stage's own `lorentz_window_tol` where it "
            "declares one, otherwise the plan's `intermediate_lorentz_window_tol` on "
            "an intermediate stage and 1e-4 on the last declared stage and the "
            "closing stage. `None` where no Lorentzian window was sized, on a 2θ pattern or "
            "a Gaussian-branch bank."
        ),
    ),
    "StageResult.window_loss": HelpEntry(
        title="Intensity outside stale windows",
        description=(
            "The share of the Bragg intensity this stage's profile windows dropped at "
            "its answer, against windows sized there. The windows are sized where the "
            "stage starts, so a peak that moved or broadened spills past them. "
            "Negative where the peaks narrowed. Above the stage's window fraction it "
            "feeds `STAGE_WINDOWS_STALE` on the last stage and the one before a closing "
            "stage; an earlier stage records it without a warning, since the stages "
            "after it refit its answer. Where a stage's first solve passed its window "
            "fraction, the stage solved once more on fresh windows, and this is the "
            "second solve's (`window_refit_loss` holds the first). Magnetic windows and "
            "extra peaks are not measured. `None` means nobody looked. A joint fit "
            "records its worst pattern."
        ),
    ),
    "StageResult.window_refit_loss": HelpEntry(
        title="Stale windows before a re-solve",
        description=(
            "The share of the Bragg intensity this stage's first windows dropped at its "
            "first answer, where that passed the stage's window fraction. The stage then "
            "solved once more, and `window_loss` is the second solve's. It solved from "
            "that answer on windows sized there. A start with the cell 0.3 % off can "
            "move peaks past their windows this way. If the answer fitted no better than the "
            "stage's start, an earlier stage of a Rietveld plan went back to its start, "
            "on windows with 0.3° of room each side. `None` means no window re-solve ran: "
            "the stage solved once, or once more only because its Pawley groups changed "
            "(`pawley_regrouped`). A stage with a declared `window_slack_deg` or a "
            "joint-fit stage never re-solves for its windows."
        ),
    ),
    "StageResult.pawley_regrouped": HelpEntry(
        title="Pawley groups before a re-solve",
        description=(
            "How many of this stage's Pawley intensities changed overlap group, or "
            "moved onto or off the data, during its first solve. Each intensity is one "
            "reflection, or one set of reflections the lattice forces to coincide. The "
            "equal-split restraint groups reflections by the peaks where the stage "
            "starts, so a stage that moves or reshapes the peaks can end under groups "
            "for peaks it no longer draws. The stage then solved once more from that "
            "answer on groups built there. Its iterations are then both solves', and "
            "its cost, Rwp and `window_loss` the second solve's. One re-solve serves "
            "this and `window_refit_loss` together, and both can be set. `None` means "
            "no regroup re-solve ran: another mode, nothing changed group, a stage "
            "a later one follows (the next stage regroups), or a joint-fit stage."
        ),
    ),
    "StageResult.rwp": HelpEntry(
        title="Stage Rwp",
        description=(
            "The stage's Rwp at the values it ended on, measured on the stage's own "
            "frozen windows. It is the number the `stage_end` event carries. A joint "
            "fit pools it over its patterns. The last stage's differs from "
            "`statistics.rwp`, which is measured on a compile at the answer. Stages "
            "that fit different ranges or modes cannot be compared by it. `None` "
            "means a result stored before the field."
        ),
    ),
    "StageResult.termination": HelpEntry(
        title="Stage stopping test",
        description=(
            "Which test ended the stage's solve, where `status` says only whether it "
            "converged. The default solver writes `ftol_runs`, `no_descent` or "
            "`exhausted_fp64` when it met its own convergence test. It writes "
            "`slow_descent` when the cost was still falling, but so slowly that "
            "another 300 evaluations would have moved the parameters by less than "
            "one esd. It writes `shift_over_esd` when every free parameter's undamped "
            "shift was under `shift_over_esd_tol` of its esd and the step's predicted "
            "fall in cost was within `predicted_chi2_reduction_tol`. All three "
            "have `status` `converged`, and `STAGE_SLOW_DESCENT` names "
            "a stage stopped the slow way. It writes `max_nfev`, with `status` "
            "`max_iter`, when the budget ran out. `solver=\"trf\"` writes "
            "scipy's `ftol`, `xtol`, `ftol+xtol` and `max_nfev`. A model "
            "that stopped being finite writes `non_finite_residual` or "
            "`non_finite_jacobian`, with `status` `diverged`. `None` means "
            "a result stored before the field, or a stage with nothing free."
        ),
        anchor="theory/convergence.html#the-criterion",
    ),
    "StageResult.n_constraint_truncations": HelpEntry(
        title="Steps held on a constraint",
        description=(
            "How many solver steps were held on a linear-inequality constraint, such "
            "as the Stephens strain cone, because the step for the bounds alone crossed "
            "it. Always zero under the TRF solver. It counts the search, rejected steps "
            "included, so it does not say where the answer sits. `CONSTRAINT_ACTIVE` "
            "reports a constraint the final values sit on."
        ),
    ),
    "StageResult.n_degenerate_cell_probes": HelpEntry(
        title="Degenerate cells refused",
        description=(
            "How many trial cells this stage's residual refused as degenerate, with "
            "zero or negative volume, pushing the solver back rather than failing. The "
            "cell parameters carry no bounds of their own, so an underdetermined cell "
            "can reach one often."
        ),
    ),
    "StageResult.n_lapack_fallbacks": HelpEntry(
        title="Decompositions repeated",
        description=(
            "How many matrix decompositions this stage repeated with LAPACK's "
            "QR-iteration driver because the default driver stopped without "
            "converging (`optimize.lapack`). The answer is the one a converging build "
            "computes."
        ),
    ),
    "StageResult.held": HelpEntry(
        title="Held by the stage",
        description=(
            "Parameter columns this stage held fixed although its plan freed them, "
            "because the data could not determine them: the structural parameters of "
            "a phase too weak to see, for example. They are never in `freed`, and the "
            "stage's other fields say which test held which."
        ),
    ),
    "StageResult.held_reach": HelpEntry(
        title="Stopped with a held column",
        description=(
            "For each held column that drives other entries through a tie, the entries "
            "it stopped with it: holding a cubic `a` also stops `b` and `c`. A column "
            "that moved nothing else is absent, so `held` and these values together are "
            "every value the stage froze."
        ),
    ),
    "StageResult.scale_b_held": HelpEntry(
        title="Displacements held against the scale",
        description=(
            "For each phase, by index, whose displacement parameters this stage held "
            "because the fitted range cannot separate them from the phase's scale, the "
            "separation measured (`refine._scale_b_separation`, against "
            "`refine.SCALE_B_SEPARATION_FLOOR`). An empty mapping is a stage that "
            "looked and held nothing; `None` means nobody looked, as in a joint fit."
        ),
    ),
    "StageResult.width_twins_held": HelpEntry(
        title="Instrument widths held",
        description=(
            "For each instrument width term this stage held because a free specimen "
            "width has the same angular dependence, the specimen columns it pairs with "
            "(`refine._width_twin_flats`). The data see only the total width, so the "
            "instrument side is held where the stage found it. An empty mapping held "
            "nothing; `None` means a result stored before the field."
        ),
    ),
    "StageResult.released": HelpEntry(
        title="Released within the stage",
        description=(
            "Paths held at the start of the stage and freed again within it, because "
            "their phase rose above support while the stage solved, which then solved "
            "once more with them free. They refined, so they are not in `held`."
        ),
    ),
    "StageResult.moment_flat_axes": HelpEntry(
        title="Flat moment axes",
        description=(
            "For each magnetic site, keyed `phases.i.atoms.j`, whose moment azimuth "
            "this stage held as part of a flat combination of its two angles, the flat "
            "rotation axis as a unit vector in crystal-axis components. Empty on every "
            "fit where no such site was held."
        ),
    ),
    "StageResult.moment_turned": HelpEntry(
        title="Moments turned",
        description=(
            "The sites of `moment_flat_axes` whose moment the stage turned about the "
            "flat axis before holding it, a move the data cannot see that changes the "
            "direction the fit reports. A site held where it was is in "
            "`moment_flat_axes` alone."
        ),
    ),
    "StageResult.blocked_by_hold": HelpEntry(
        title="Blocked by a hold",
        description=(
            "Paths this stage's `turn_on` matched and did not free, because the "
            "parameter is fixed (`vary=False` on the model, or `Refinement.set_vary` "
            "with `False`). A fix outranks a plan's pattern and lasts until a later "
            "`set_vary` changes it. It feeds `HOLD_BLOCKED_PLAN`."
        ),
    ),
    "StageResult.fixed": HelpEntry(
        title="Parameters fixed",
        description=(
            "The parameter paths this stage's `turn_off` patterns fixed after its "
            "frees: the free paths they took, never a row that was already fixed. "
            "Empty when the stage declares no `turn_off`."
        ),
    ),
    "StageResult.kept_by_setting": HelpEntry(
        title="Kept by a setting",
        description=(
            "Paths this stage's `turn_off` patterns matched and left free, because the "
            "parameter is set to refine (`vary=True` on the model). A parameter set to "
            "refine is refined in every fit, so a plan's fix does not take it."
        ),
    ),
    "StageResult.fixed_by_mode": HelpEntry(
        title="Fixed by the mode",
        description=(
            "Paths set to refine (`vary=True` on the model) that this stage's intensity "
            "mode fixed. Le Bail and Pawley fit no structure, so they fix every atom "
            "row, the phase scale and texture whatever the setting says."
        ),
    ),
    "StageResult.unknown_paths": HelpEntry(
        title="Paths naming nothing",
        description=(
            "The literal paths in this stage's `turn_on`, and any retired spellings, "
            "that name no parameter of the model: a typo or a renamed path, so what the "
            "stage meant to refine did not refine. An empty list is a stage that was "
            "checked; `None` means nobody looked. It feeds `STAGE_PATH_UNKNOWN`."
        ),
    ),
    "StageResult.unreached_patterns": HelpEntry(
        title="Patterns a stage missed",
        description=(
            "Joint fits only: for each pattern, by index, the globs of this stage "
            "that matched rows on another pattern and none on this one. A "
            "single-pattern fit writes an empty mapping; `None` means nobody looked. "
            "It feeds `STAGE_FREED_NOTHING`."
        ),
    ),
    "StageResult.seeded": HelpEntry(
        title="Rows lifted before solving",
        description=(
            "Each row this stage moved before solving, with the value it started at. An "
            "axial ratio the stage newly frees at zero starts at 0.02 (`axial_sl`), 0.01 "
            "(`axial_hl`) or 0.015 (a tied pair), or lower where that tail would be longer "
            "than the low-angle peaks are wide. A freed row sitting on a floor starts at the "
            "stage's `seed`, and an all-zero "
            "Stephens block is put on its isotropic ray by `strain_seed`, as is a block "
            "moved there because it started outside its cone (`strain_start_moved`). An "
            "empty mapping lifted nothing; `None` means a result stored before the field."
        ),
    ),
    "StageResult.tied": HelpEntry(
        title="Ties the stage made",
        description=(
            "Each parameter this stage tied before solving, with the one it now "
            "follows. Only a stage with `tie_axial_ratios=\"auto\"` makes one: the "
            "axial-divergence ratio H/L onto S/L, where no slit height is declared. The "
            "tie stays for later stages and later fits, which record an empty mapping. "
            "`None` means a result stored before the field."
        ),
    ),
    "StageResult.strain_start_moved": HelpEntry(
        title="Stephens starts moved inside the cone",
        description=(
            "Each Stephens strain DOF this stage moved onto the isotropic ray before "
            "solving, with the value the block held when the stage first moved it. On a "
            "stage that starts from your model that is your value. On a later stage it "
            "is the previous stage's answer. Under the default "
            "LM driver a block that starts a stage outside the physical cone would be "
            "fitted with no cone at all, so the stage starts it on the ray, at its "
            "`strain_seed` or at 1000 ppm, and `seeded` holds the values written. The "
            "coefficients it held before did not reach the solve. `solver=\"trf\"` moves "
            "nothing. An empty mapping moved nothing; `None` means a result stored "
            "before the field."
        ),
    ),
    "StageResult.moment_angle_tests": HelpEntry(
        title="Stationary-angle tests",
        description=(
            "The stationary-angle test the stage's covariance ran, one round per entry "
            "in order. An angle a round zeroed stayed free and kept its value but "
            "carries no esd. `None` means no test ran, for example because no moment "
            "angle was free beside its modulus. It feeds `MOMENT_ANGLE_STATIONARY`."
        ),
    ),
    "StageResult.cell_reset": HelpEntry(
        title="Cells put back",
        description=(
            "The free cell parameters this stage put back at their starting values, "
            "because a cell parameter of their phase left the safety window while it "
            "solved (`params.vector.CELL_SAFETY_FRACTION`). `CELL_RUNAWAY` names them "
            "and says what followed. An empty list is every stage of an ordinary fit; "
            "`None` means a result stored before the field."
        ),
    ),
    "StageResult.collapsed": HelpEntry(
        title="Restored and held",
        description=(
            "The free parameters this stage restored to their starting values and "
            "held, because its first solve found them flat: a phase whose scale fell "
            "under support, or a moment direction that stopped moving the pattern. "
            "Their first-solve values were a walk, not a measurement. A parameter an "
            "earlier stage moved is here too, back at the value the fit began with, where "
            "no phase it reaches is seen any longer. A subset of `held`; `None` means a "
            "result stored before the field."
        ),
    ),
    # --------------------------------------------------------------- SeriesEntry
    "SeriesEntry.index": HelpEntry(
        title="Position in the series",
        description=(
            "The pattern's position in the series as given, counting from zero. It is "
            "the series axis when no coordinate was given."
        ),
    ),
    "SeriesEntry.label": HelpEntry(
        title="Pattern label",
        description=(
            "The pattern's name in the series: the label the run was given, else its "
            "source file's name, made unique because it also names the pattern's "
            "history file."
        ),
    ),
    "SeriesEntry.x": HelpEntry(
        title="Series coordinate",
        description=(
            "The pattern's series coordinate, such as a temperature, time or pressure, "
            "in the caller's units. `None` when the caller gave none, and `index` is "
            "then the axis."
        ),
    ),
    "SeriesEntry.carried": HelpEntry(
        title="Whether the chain carried the pattern on",
        description=(
            "`True` where this pattern's fit may start the next one and joins the "
            "running median. `False` where the chain stepped over it: the kept attempt "
            "diverged, carries an error-level finding, or fits no better than the "
            "background alone, as on a blank frame. The last is no failure, and "
            "`statistics.rwp` beside `statistics.rwp_without_phases` shows it. `None` in a "
            "series stored before the field."
        ),
        anchor="reference/series-ladder.html#quarantine",
    ),
    "SeriesEntry.status": HelpEntry(
        title="Pattern solver exit",
        description=(
            "The solver's exit for the attempt kept on this pattern. `diverged` after "
            "the last rung of the ladder means the pattern is quarantined: it seeds no "
            "successor and joins no median, and `SEQUENTIAL_UNRECOVERED` says so. A "
            "`converged` or `max_iter` attempt carrying an error-level finding is "
            "quarantined the same way."
        ),
    ),
    "SeriesEntry.statistics": HelpEntry(
        title="Pattern agreement indices",
        description=(
            "The agreement indices of the kept attempt, the same table as "
            "`RefinementResult.statistics`. Every entry the chain builds carries one; "
            "`None` means none was recorded."
        ),
    ),
    "SeriesEntry.parameters": HelpEntry(
        title="Pattern parameters",
        description=(
            "The refined parameters of the kept attempt, as "
            "`RefinementResult.parameters` holds them. `SeriesResult.trajectory` reads "
            "one path across every entry."
        ),
    ),
    "SeriesEntry.qpa": HelpEntry(
        title="Pattern weight fractions",
        description=(
            "The weight fractions of the kept attempt, as `RefinementResult.qpa` holds "
            "them. `None` outside Rietveld mode and where the fractions could not be "
            "formed."
        ),
        anchor="theory/corrections.html#quantitative-phase-analysis-and-microabsorption",
    ),
    "SeriesEntry.phase_agreement": HelpEntry(
        title="Pattern R-factors",
        description=(
            "Each phase's Bragg and structure-factor R-factors on this pattern, copied "
            "from its result. A low value on a weak phase is not evidence the phase is "
            "present, because the observed intensity is partitioned by the model's own "
            "prediction. Empty outside Rietveld mode."
        ),
    ),
    "SeriesEntry.restraints": HelpEntry(
        title="Restraint deviations",
        description=(
            "Each soft restraint's deviation from its target on this pattern, in units "
            "of its σ, copied from its result. A deviation that grows along the series "
            "is a restraint the data come to contradict. `None` when no phase declared "
            "restraints."
        ),
    ),
    "SeriesEntry.absorption": HelpEntry(
        title="Absorption correction",
        description=(
            "The absorption correction this pattern's fit applied, with the change in "
            "Biso it is equivalent to, copied from its result. `None` when no "
            "correction applied, and outside Rietveld mode."
        ),
    ),
    "SeriesEntry.microstructure": HelpEntry(
        title="Size and strain",
        description=(
            "Each phase's coherent domain size and microstrain on this pattern, as "
            "physical numbers, copied from its result. Empty when the fit had no "
            "compiled model to read a wavelength from."
        ),
    ),
    "SeriesEntry.air_scatter_chi2_share": HelpEntry(
        title="χ² share of an undeclared air-scatter term",
        description=(
            "The fraction of this pattern's χ² a 1/(2θ) air-scatter column would "
            "remove from a P-spline background that declares none, copied from its "
            "result. `None` where that question does not apply."
        ),
    ),
    "SeriesEntry.roughness_intensity_decrease": HelpEntry(
        title="Largest surface-roughness correction",
        description=(
            "The largest fraction of intensity the surface-roughness correction removes "
            "at any reflection of this pattern, copied from its result. `None` where "
            "the geometry declares no roughness."
        ),
    ),
    "SeriesEntry.hump_width_ratios": HelpEntry(
        title="Width of each background hump",
        description=(
            "Each declared background hump's fitted width in instrument widths on this "
            "pattern, copied from its result. A value that falls towards 1 along the "
            "series is a hump closing onto a line."
        ),
    ),
    "SeriesEntry.low_angle_residual": HelpEntry(
        title="Residual below the first reflection",
        description=(
            "How large the misfit is below this pattern's first reflection, set against "
            "the whole pattern's, copied from its result. `None` where no fitted "
            "channel lies there."
        ),
    ),
    "SeriesEntry.overlap_groups": HelpEntry(
        title="Overlapping reflections of a Pawley fit",
        description=(
            "Each group of this pattern's overlapping Pawley reflections with its "
            "summed intensity and the sum's esd, copied from its result. `None` "
            "outside a Pawley fit."
        ),
    ),
    "SeriesEntry.magnetic": HelpEntry(
        title="Moment evidence",
        description=(
            "The evidence for each magnetic site's moment on this pattern: whether the "
            "data support it, its esd and what the powder average cannot determine. A "
            "signed moment parameter alone draws an unsupported moment as a small one. "
            "Empty when no phase declares a moment or the pattern carries no magnetic "
            "term, and never because no moment was found."
        ),
    ),
    "SeriesEntry.diagnostics": HelpEntry(
        title="Pattern findings",
        description=(
            "The findings of this pattern's own fit. Findings about the series as a "
            "whole are on `SeriesResult.diagnostics`."
        ),
    ),
    "SeriesEntry.n_iterations": HelpEntry(
        title="Pattern evaluations",
        description=(
            "The residual evaluations spent on this pattern over every attempt, each "
            "rung of the escalation ladder included. It is what a warm start actually "
            "buys, measured rather than assumed."
        ),
    ),
    "SeriesEntry.reseeded": HelpEntry(
        title="Warm start rejected",
        description=(
            "Whether the warm start was rejected and the pattern refitted from the "
            "initial models, the `cold` rung. A reseeded point can be a good fit, but "
            "it is not evidence that the trajectory is continuous there. "
            "`SEQUENTIAL_RESEED` reports it."
        ),
    ),
    "SeriesEntry.rwp_warm": HelpEntry(
        title="Warm attempt's Rwp",
        description=(
            "The Rwp the first, warm attempt reached, recorded whenever the ladder "
            "escalated. With `reseeded` set too, a cold restart rescued the pattern; "
            "alone, the warm attempt stayed the best tried. `None` when the ladder did "
            "not escalate or the first attempt raised."
        ),
    ),
    "SeriesEntry.rung": HelpEntry(
        title="Winning rung",
        description=(
            "Which attempt produced this entry's values: `warm`, a one-stage refit from "
            "the neighbour; `warm_staged`, the full plan from the warm state; or "
            "`cold`, the full plan from the initial models. The first pattern is always "
            "`cold`, having no neighbour to start from. Of several attempts the entry "
            "keeps one that neither diverged nor carries an `error` code, then one the "
            "first-rung bound did not cut, then the one with the lower least-squares "
            "cost, which Rwp replaces where the two attempts minimised different "
            "objectives."
        ),
    ),
    "SeriesEntry.rungs_tried": HelpEntry(
        title="Rungs tried",
        description=(
            "Every rung attempted on this pattern, in ladder order. One entry means the "
            "pattern fitted first time; `n_iterations` is the cost of these less the "
            "ones in `rungs_raised`."
        ),
    ),
    "SeriesEntry.rungs_raised": HelpEntry(
        title="Rungs that raised",
        description=(
            "The rungs whose fit raised an exception rather than returning, each with "
            "the exception's type and message. The ladder escalates past a raised rung "
            "as past a diverged one. Empty wherever no rung raised."
        ),
    ),
    "SeriesEntry.rwp_over_median": HelpEntry(
        title="Rwp over the median",
        description=(
            "This pattern's Rwp divided by the median Rwp of the patterns accepted "
            "before it in the walk. A record, not a verdict: no threshold reads it "
            "unless you pass `reseed_factor`, which escalates a warm fit above that "
            "ratio. No code flags a pattern for its misfit, so read this ratio and "
            "the GoF down the series and inspect the entries well above their "
            "neighbours. The first patterns are compared against a median of one or two "
            "values, so an early ratio says as much about its neighbours: accepted Rwp "
            "0.30 and 0.10 give a median of 0.20, against 0.10 for 0.10 and 0.10. Rwp "
            "tracks the expected Rwp, so a ratio above 1 can be falling counts under a "
            "right model. Compare GoF and the expected Rwp with an accepted neighbour "
            "to tell them apart. A blank frame read GoF 1.00 against 1.06 with expected "
            "Rwp 0.159 against 0.040, a right model over counts fallen 4x a similar GoF, "
            "and an unmodelled phase GoF 16.7. `None` for the first pattern walked."
        ),
    ),
    "SeriesEntry.warm_gof_over_seed": HelpEntry(
        title="Warm GoF over its seed",
        description=(
            "The first warm attempt's GoF divided by the GoF of the pattern its warm "
            "start came from. A record and no trigger: nothing retries a pattern on it. "
            "GoF divides the misfit by the pattern's own noise, so falling counts do not "
            "raise it the way they raise Rwp, but more counts at the same systematic "
            "misfit do: compare the counts before reading a jump as a worse fit. A warm "
            "fit that kept a minor phase's c 0.34 Å off read about 2.0, where a right fit "
            "reads about 1. A high ratio is a reason to rerun that pattern with "
            "`staged=True`. Under a caller's `first_rung_factor`, a first rung "
            "the bound cut short still sets it, so a high ratio there can be an early "
            "stop rather than a wrong basin; the ladder climbs that rung anyway, and "
            "`rungs_tried` shows it. Recorded under `staged=True` and "
            "`reseed=False` too. `None` without a warm start or when the first attempt "
            "raised."
        ),
    ),
    "SeriesEntry.seeded_from": HelpEntry(
        title="Warm start from",
        description=(
            "The index of the pattern whose fitted state this pattern's warm rungs "
            "started from: the last pattern accepted before it in the walk. A pattern "
            "that stayed diverged after every rung is skipped, so its successor names "
            "the pattern before it. It says where the warm start came from even when "
            "the kept attempt is the cold rung. `None` where there was no warm start."
        ),
    ),
    "SeriesEntry.floored": HelpEntry(
        title="Moments floored",
        description=(
            "The moment modulus paths this pattern's kept attempt received at the "
            "floor, because the pattern it warm-started from did not support them. "
            "Empty when the kept attempt started cold and on a series with no moment. "
            "`SEQUENTIAL_MOMENT_HOLD` names these patterns."
        ),
    ),
    "SeriesEntry.held_values": HelpEntry(
        title="Values you held",
        description=(
            "Each path you held on this pattern with `ref.hold` in the `constrain` "
            "hook, named variables included, with the value it was held at. A site "
            "coordinate DOF is left out, since its value is a step from where the fit "
            "began; read the coordinate's own row. A held parameter has no row in "
            "`parameters`, so read its value along the series here. A value that "
            "differs from its neighbours' was set for this pattern by a hook, or the "
            "path was free on the pattern before. `None` where nothing was held, and "
            "in a series saved before the field."
        ),
    ),
    "SeriesEntry.held_shift_over_esd": HelpEntry(
        title="Held shift/esd",
        description=(
            "How many esds this pattern's data would move each path you held, if you "
            "freed it alone with the fit's free parameters, keyed by held path as "
            "`held_values` is, site coordinate DOFs included. It "
            "is the shift/esd of that refit's first cycle, signed, with the esd read as "
            "the convergence test reads it. Every esd on the pattern assumes the held "
            "values are right, and this says whether the data agree. Where they do it "
            "scatters about zero by about √χ²_red from pattern to pattern, more where "
            "the residuals are serially correlated. A value far beyond that scatter, "
            "with one sign on every pattern, says the data want the held value moved. "
            "Either the calibration no longer fits, or another misfit (peak asymmetry, "
            "displacement) projects onto the held column, so check the fit before "
            "freeing it. A trend along the series can be a drifting calibration. No "
            "threshold is applied. `None` where nothing was held; a path reads `None` "
            "where no fit could free it, the data cannot see it, or the measurement "
            "itself failed."
        ),
    ),
    "SeriesEntry.ties_and_restraints_dropped": HelpEntry(
        title="Ties and restraints dropped",
        description=(
            "Each tie and restraint this pattern was fitted without, because `prepare` or "
            "`constrain` removed the background term, atom or phase it named, or because "
            "symmetry fixes or ties the tied parameter on this pattern. Its values come from "
            "another model than its neighbours', so read this list before comparing them. "
            "Empty where none was dropped. `None` in a series saved before the field."
        ),
    ),
    "SeriesEntry.pattern_paths": HelpEntry(
        title="This pattern's own paths",
        description=(
            "This pattern's own dot-path for each path of the entry that its model numbers "
            "differently, keyed by the entry's path. Every path of a series reads one "
            "numbering, so a trajectory follows one phase by name and one atom by label "
            "where a `prepare` hook added or removed either. `{}` where the two agree; "
            "`None` in a series saved before 1.11, whose paths are each pattern's own."
        ),
    ),
    "SeriesEntry.node_id": HelpEntry(
        title="Pattern history node",
        description=(
            "The history node of this pattern's kept fit. Each pattern has a tree of "
            "its own, pinned to it by its data fingerprint. `None` when the series ran "
            "without history."
        ),
    ),
    "SeriesEntry.tree_id": HelpEntry(
        title="Pattern history tree",
        description=(
            "The history tree this pattern's fit is in, one tree per pattern. `None` "
            "when the series ran without history."
        ),
    ),
    # -------------------------------------------------------------- SeriesResult
    "SeriesResult.mode": HelpEntry(
        title="Series intensity mode",
        description=(
            "The intensity mode every pattern of the series was fitted in. One protocol "
            "over every pattern is what makes their trajectories comparable."
        ),
    ),
    "SeriesResult.entries": HelpEntry(
        title="Pattern summaries",
        description=(
            "One summary per pattern that returned a fit, in series order: its refined "
            "values, agreement indices, findings and how the chain reached it. Curves "
            "are not kept; `SequentialRefinement.results_` holds each full result."
        ),
        anchor="theory/estimation.html#staged-strategy-and-series",
    ),
    "SeriesResult.x_label": HelpEntry(
        title="Series axis name",
        description=(
            "The name of the series coordinate, such as temperature or time, for plots "
            "and trajectories. When no coordinate was given the pattern index is the "
            "axis, and this says so."
        ),
    ),
    "SeriesResult.direction": HelpEntry(
        title="Chain direction",
        description=(
            "Which way the chain ran: `forward`, `backward`, or `both`, which runs it "
            "each way and compares the two trajectories. Under `both` the entries are "
            "the forward chain's and the comparison is `direction_gaps`."
        ),
    ),
    "SeriesResult.backward": HelpEntry(
        title="Reverse chain",
        description=(
            "The reverse chain's own series result when `direction` is `both`, so the "
            "trajectory each gap in `direction_gaps` compares against can be read. "
            "`None` for a one-way run."
        ),
    ),
    "SeriesResult.diagnostics": HelpEntry(
        title="Series findings",
        description=(
            "Findings about the series as a whole, such as reseeds and patterns that "
            "failed. Each pattern's own findings stay on its entry and are counted in "
            "`code_counts`. The steps between patterns are `steps`, and the gaps "
            "between the two directions `direction_gaps`, not findings."
        ),
    ),
    "SeriesResult.steps": HelpEntry(
        title="Steps between patterns",
        description=(
            "Every parameter's change between consecutive patterns, in combined esds "
            "of the two fits, largest first: the path, the two patterns, the signed step "
            "and its size in esds, which is `None` where either fit measured no esd. A "
            "step may be a phase transition, a sample shift, a beam dump or a wrong "
            "model, and only the sample history can say which; rietx enforces no "
            "threshold on it. A symmetry-mode refinement across the step is what "
            "separates a transition from the rest. `fit(verify_steps=k)` refits the "
            "two patterns of the k pairs with the largest steps cold and "
            "independently and records `cold_ratio` on each of their rows: "
            "near 1 the step is in the data, near 0 the chain made it. A ratio on a "
            "row only a fraction of an esd in size divides noise by noise, so read "
            "it beside `size_esd`. "
            "Steps into or out of a rejected pattern are left out; `None` means a "
            "document written before the field."
        ),
    ),
    "SeriesResult.direction_gaps": HelpEntry(
        title="Gaps between the two directions",
        description=(
            "Under `direction=\"both\"`, every parameter's forward minus backward value "
            "at every pattern both chains fitted, in combined esds, largest first, with "
            "the attempt each chain kept beside each gap. A phase's weight fraction is "
            "listed too, as a percentage under `qpa.<phase>`. The size is `None` where "
            "either chain measured no esd, and for a fraction whose two fits left "
            "different phases out of the sum. rietx sets no threshold on it. Where a gap is "
            "large against its esds, the data alone do not fix that parameter, and the "
            "chain's order decides it. Hold the parameter, restrain it, or quote the "
            "spread between the two directions as its uncertainty; a weight fraction "
            "can only be quoted with its spread. A gap whose two "
            "chains kept different attempts measures the restart ladder as well as the "
            "order. A parameter near zero with an esd near zero can show thousands of "
            "esds with no physical size, so read the two values too. `None` when the "
            "comparison did not run, or in a document written before the field."
        ),
    ),
    "SeriesResult.direction_costs": HelpEntry(
        title="Costs of the two directions",
        description=(
            "Under `direction=\"both\"`, one row per pattern both chains fitted: each "
            "chain's weighted sum of squares `S_y` = Σw·Δ², the data term the fit "
            "minimised (χ² units, not Rwp, which goes as its square root), which chain "
            "is lower, the gap (forward minus backward, so negative means the forward "
            "fit is lower) and the gap over the lower `S_y`, with each chain's number of "
            "free parameters and kept attempt. Largest relative gap first. rietx sets "
            "no threshold on it and picks neither chain. At one pattern with the same "
            "number of free parameters, the lower `S_y` is the better fit to that "
            "pattern, so quote that chain's values there. A lower `S_y` with more free "
            "parameters is not a better fit. Two chains that agree in cost can share "
            "one wrong answer, which no comparison of the two can see. With a "
            "measured background each fit's σ is its own, so the two costs can weight "
            "the residual differently. `None` when the comparison did not run, or in "
            "a document written before the field."
        ),
    ),
    "SeriesResult.code_counts": HelpEntry(
        title="Per-pattern codes counted",
        description=(
            "Every per-pattern diagnostic code and path, with the number of patterns "
            "it fired on and the worst level it carried, largest count first. A code "
            "that names a place in its own pattern, such as a 2θ span, has no path. One "
            "occurrence says a pattern has a problem. The same code on most of the "
            "series says the model or the plan has it, and refitting single patterns "
            "reproduces it. rietx sets no threshold on the count. Read the top rows "
            "against the series: a count that starts at one pattern and holds to the "
            "end can mark where the sample changed. Each occurrence stays on its "
            "entry. `None` means a document written before the field."
        ),
    ),
    "SeriesResult.relative_paths": HelpEntry(
        title="Paths that are steps",
        description=(
            "The paths whose values are steps from where each fit began rather than "
            "positions, such as coordinate DOFs and rigid-body rotations. A comparison "
            "across patterns must not read them as positions. `None` means a document "
            "written before the field."
        ),
    ),
    "SeriesResult.angle_paths": HelpEntry(
        title="Moment angle paths",
        description=(
            "The moment angle DOFs, whose differences across patterns are taken modulo "
            "a full turn. Recorded as `relative_paths` is, and `None` means the same."
        ),
    ),
    "SeriesResult.dihedral_paths": HelpEntry(
        title="Z-matrix dihedral paths",
        description=(
            "The Z-matrix dihedral angles (degrees), whose differences across patterns are "
            "taken modulo 360°. Recorded as `angle_paths` is, and `None` means the same."
        ),
    ),
    "SeriesResult.phase_names": HelpEntry(
        title="Series phase names",
        description=(
            "The phase each path of the series names by number: phase `i` is "
            "`phase_names[i]`. The series' own structure's phases, then each phase a "
            "`prepare` hook added, in the order the walk met it. `None` in a series "
            "saved before 1.11."
        ),
    ),
    "SeriesResult.atom_labels": HelpEntry(
        title="Series atom labels",
        description=(
            "The atom labels of each phase of the series: `atom_labels[i]` belongs to "
            "`phase_names[i]`, and holds each atom any pattern had. In a series saved "
            "before 1.15 a path names atom `j` of phase `i` by number, `atom_labels[i][j]`. "
            "`None` in a series saved before 1.11."
        ),
    ),
    "SeriesResult.failures": HelpEntry(
        title="Patterns that failed",
        description=(
            "Every pattern on which every rung of the ladder raised an exception, so "
            "the chain has no entry for it: its index, its label, its coordinate and the "
            "last exception. An empty list means every pattern returned a fit."
        ),
    ),
    "SeriesResult.n_failed": HelpEntry(
        title="Failure count",
        description=(
            "How many patterns failed outright, the length of `failures`, for a caller "
            "that wants a number rather than a list to count."
        ),
    ),
    "SeriesResult.provenance": HelpEntry(
        title="Series provenance",
        description=(
            "What produced the series: the package version, backend, solver, version "
            "of the report thresholds and when it ran. `None` on the reverse chain in "
            "`backward`, which carries none of its own."
        ),
    ),
    # ---------------------------------------------------------- ResidualPeak
    "ResidualPeak.two_theta": HelpEntry(
        title="Position",
        description="Where the peak of the difference curve sits.",
        unit="deg",
    ),
    "ResidualPeak.height_over_sigma": HelpEntry(
        title="Height",
        description=(
            "Observed minus calculated at the peak, in units of the local esd: "
            "positive where the observed curve is above the calculated one, negative "
            "where it is below."
        ),
        anchor="reference/report.html#residual-peaks",
    ),
    "ResidualPeak.phase": HelpEntry(
        title="Nearest reflection's phase",
        description=(
            "The phase whose reflection is drawn nearest the peak, as `result.ticks` "
            "names it, or `(extra)` for a peak declared on the instrument. Where two "
            "reflections share a position, one is named. Near does not mean that the "
            "reflection explains the peak. `None` where nothing has a tick."
        ),
    ),
    "ResidualPeak.hkl": HelpEntry(
        title="Nearest reflection",
        description=(
            "That reflection's Miller indices, with the satellite order after them where "
            "it has one. `None` for a declared extra peak."
        ),
    ),
    "ResidualPeak.reflection_two_theta": HelpEntry(
        title="Nearest reflection's position",
        description="Where the fit draws that reflection, on whichever emission line is nearest.",
        unit="deg",
    ),
    "ResidualPeak.reflection_offset_fwhm": HelpEntry(
        title="Distance to the nearest reflection",
        description=(
            "The peak's position minus the reflection's, divided by that reflection's "
            "drawn width at half maximum. Negative below the reflection. A misfit of "
            "position, width or shape leaves peaks within a few widths of a line, and a "
            "foreign line can fall anywhere. `None` for a declared extra peak, and in a "
            "report built without the compiled model, which holds the widths."
        ),
        anchor="reference/report.html#residual-peaks",
    ),
    "ResidualPeak.flank": HelpEntry(
        title="Against the drawn peaks",
        description=(
            "Where a peak above the calculated curve sits against the peaks the model draws. "
            "`on_flank` says the observed curve rises from it into a drawn peak with "
            "no valley as deep as `build_report`'s `min_peak_sigma` (default 5σ), so "
            "the data do not resolve the two. With an `offset_fwhm` near 0 the "
            "peak is on the line's own top, which is drawn too weak or too broad. "
            "Off the top, five causes leave such a shoulder. A shape or asymmetry misfit leaves one on most strong "
            "lines, on one side, at a similar offset in FWHM: compare "
            "`lines_with_lobe` with `lines_as_strong`. A lobe under the detection "
            "level is not counted, so a low count does not rule a shape misfit out. "
            "An unmodelled Kα2 sits above "
            "each line at the Kα1-Kα2 separation for its angle. A symmetry lower "
            "than the model's splits the lines of some hkl classes and not others, "
            "the split growing with tanθ. A class of lines drawn narrower than it is "
            "leaves a lobe on both sides of each line of that class and on no other "
            "line, and a lobe on each side of the same apex tells it from a "
            "foreign line. Magnetic satellites of a structure with a short "
            "correlation length are the published physical case (Rodríguez-Carvajal 1993); "
            "one hkl class under anisotropic size broadening does the same on "
            "nuclear lines. A foreign line is a lone shoulder that "
            "fits none of these. `None` means not "
            "measured: every peak below the calculated curve."
        ),
        anchor="reference/report.html#residual-peaks",
    ),
    # ---------------------------------------------------------- TOFResidualPeak
    "TOFResidualPeak.tof": HelpEntry(
        title="Position",
        description="Where the peak of the difference curve sits, as a flight time.",
        unit="µs",
    ),
    "TOFResidualPeak.height_over_sigma": HelpEntry(
        title="Height",
        description="As `ResidualPeak.height_over_sigma`, in units of the local esd.",
    ),
    "TOFResidualPeak.phase": HelpEntry(
        title="Nearest reflection's phase",
        description=(
            "As `ResidualPeak.phase`: the phase whose reflection is drawn nearest the peak."
        ),
    ),
    "TOFResidualPeak.hkl": HelpEntry(
        title="Nearest reflection",
        description=(
            "As `ResidualPeak.hkl`: the Miller indices of the nearest reflection."
        ),
    ),
    "TOFResidualPeak.reflection_tof": HelpEntry(
        title="Nearest reflection's position",
        description=(
            "The top of that reflection's drawn profile, as a flight time. `None` on a "
            "report built without the compiled model."
        ),
        unit="µs",
    ),
    "TOFResidualPeak.reflection_offset_fwhm": HelpEntry(
        title="Distance to the nearest reflection",
        description=(
            "The peak's position minus `reflection_tof`, divided by that reflection's "
            "drawn width, as `ResidualPeak.reflection_offset_fwhm`."
        ),
        anchor="reference/report.html#on-a-time-of-flight-bank",
    ),
    "TOFResidualPeak.flank": HelpEntry(
        title="Against the drawn peaks",
        description=(
            "As `ResidualPeak.flank`, with the drawn peak in `peak_tof` and "
            "`peak_fwhm_us`."
        ),
        anchor="reference/report.html#on-a-time-of-flight-bank",
    ),
    # ---------------------------------------------------------- FlankEvidence
    "FlankEvidence.on_flank": HelpEntry(
        title="Unresolved from a drawn peak",
        description=(
            "Whether the observed curve rises from the residual peak into a drawn "
            "peak without falling `min_peak_sigma` (default 5σ) below its running "
            "maximum on the way. False "
            "where the data resolve the two, or where no drawn peak lies uphill."
        ),
    ),
    "FlankEvidence.peak_two_theta": HelpEntry(
        title="Drawn peak position",
        description=(
            "The apex of the drawn peak reached by walking uphill along the "
            "calculated curve. `None` where the walk reaches the pattern edge or an "
            "apex less prominent than `min_peak_sigma` (default 5σ)."
        ),
        unit="deg",
    ),
    "FlankEvidence.peak_prominence_over_sigma": HelpEntry(
        title="Drawn peak strength",
        description=(
            "That peak's prominence in the calculated curve, in units of the esd at "
            "its apex, to set beside the residual's own height."
        ),
    ),
    "FlankEvidence.peak_fwhm_deg": HelpEntry(
        title="Drawn peak width",
        description="That peak's width in the calculated curve at half its prominence.",
        unit="deg",
    ),
    "FlankEvidence.offset_fwhm": HelpEntry(
        title="Offset",
        description=(
            "(residual − apex) divided by the drawn peak's width. Negative below "
            "the apex."
        ),
    ),
    "FlankEvidence.valley_over_sigma": HelpEntry(
        title="Deepest valley",
        description=(
            "The deepest fall of the observed curve between the residual and the "
            "apex, below the highest point it had reached, in esd. Under "
            "`min_peak_sigma` (default 5) is `on_flank`."
        ),
    ),
    "FlankEvidence.lines_as_strong": HelpEntry(
        title="Lines as strong",
        description=(
            "How many drawn peaks are at least as prominent as this one, this one "
            "included. `None` where `on_flank` is False."
        ),
    ),
    "FlankEvidence.lines_with_lobe": HelpEntry(
        title="Lines with a lobe",
        description=(
            "How many of those carry an `on_flank` row on the same side, this one "
            "included. A lobe under the detection level is no row and is not counted. "
            "`None` where `on_flank` is False."
        ),
    ),
    "FlankEvidence.peak_tof": HelpEntry(
        title="Drawn peak flight time",
        description="`peak_two_theta` on a time-of-flight bank's row, where that is `None`.",
        unit="µs",
    ),
    "FlankEvidence.peak_fwhm_us": HelpEntry(
        title="Drawn peak width",
        description="`peak_fwhm_deg` on a time-of-flight bank's row, where that is `None`.",
        unit="µs",
    ),
    # ---------------------------------------------------------- StrainAnalysis
    "StrainAnalysis.phase_index": HelpEntry(
        title="Phase",
        description=(
            "Which phase the row reads, as its index in the structure's list."
        ),
    ),
    "StrainAnalysis.n_reflections_used": HelpEntry(
        title="Reflections used",
        description=(
            "Reflections the model draws with some intensity. Unless they lie at more "
            "d-spacings than `n_patterns`, nothing is read."
        ),
    ),
    "StrainAnalysis.r2": HelpEntry(
        title="Directional share",
        description=(
            "The share of the width variation the Stephens patterns explain beyond an "
            "isotropic strain: the fall in χ² they buy, over the fall a width of its own for "
            "every reflection buys. A specimen broadened equally in every direction scores near "
            "zero. `None` where too few reflections had leverage to read."
        ),
    ),
    "StrainAnalysis.delta_bic": HelpEntry(
        title="Evidence for direction",
        description=(
            "The evidence for the Stephens patterns over one isotropic strain, as a "
            "difference in the Bayesian information criterion (BIC), each d-spacing's "
            "width counting as one observation. Kass & Raftery (1995) call a difference "
            "above 10 very strong. How large the effect is, `anisotropy` says. A wrong cell "
            "or zero can read as direction, so settle the peak positions first. Where "
            "`n_reflections_used` is only one above `n_patterns`, noise alone passes 10 in 3 "
            "phases of 100 at nine patterns and 9 at fifteen. `None` where nothing was read."
        ),
        anchor="reference/report.html#directional-strain",
    ),
    "StrainAnalysis.anisotropy": HelpEntry(
        title="Broadest over narrowest",
        description=(
            "The fitted ratio of the broadest strain width to the narrowest. Where the "
            "widths include a Y held from a standard it is a lower bound "
            "(`instrument_y_refined`). `None` where no two reflections contrast, or where "
            "either width lies under 3 of its esds, so the data do not tell it from zero. "
            "`None` does not mean the specimen is isotropic: read `delta_bic`. On simulated "
            "patterns with a planted ratio of 2 it read up to 1.5 times that, and up to 5.6 "
            "times on weaker strain with the profile refined too."
        ),
        anchor="reference/report.html#directional-strain",
    ),
    "StrainAnalysis.broadest_hkl": HelpEntry(
        title="Broadest direction",
        description=(
            "The hkl of the broadest strain width, among reflections with enough leverage "
            "to be named. `None` where that width lies under 3 of its esds."
        ),
    ),
    "StrainAnalysis.narrowest_hkl": HelpEntry(
        title="Narrowest direction",
        description=(
            "The hkl of the narrowest strain width, named as `broadest_hkl` is. `None` "
            "wherever `anisotropy` is."
        ),
    ),
    "StrainAnalysis.narrowest_over_esd": HelpEntry(
        title="Narrowest over its esd",
        description=(
            "The narrowest strain width over its esd. Under 3 the data do not tell the width "
            "from zero, so no ratio is quoted. The esd is the width fit's own. It leaves out "
            "what that fit holds, such as the instrument's widths. `None` where fewer than two "
            "directions could be read."
        ),
        anchor="reference/report.html#directional-strain",
    ),
    "StrainAnalysis.n_patterns": HelpEntry(
        title="Stephens coefficients",
        description=(
            "The number of independent Stephens coefficients the phase's Laue class allows."
        ),
    ),
    "StrainAnalysis.gram_condition": HelpEntry(
        title="Pattern conditioning",
        description=(
            "The condition number of those coefficients' patterns over the reflections "
            "read. Large means the patterns resemble one another, so the ratio and the "
            "directions stand and the single coefficients do not. `None` where too few "
            "reflections had leverage to read."
        ),
    ),
    "StrainAnalysis.instrument_y_included": HelpEntry(
        title="Read with Y",
        description=(
            "Whether the widths read include the instrument's Lorentzian tanθ width, "
            "`instrument.profile.y`. True where the phase's own strain width reached zero "
            "along a direction and Y is positive, so the phase alone gave no ratio. What the "
            "ratio then means depends on where Y came from: read `instrument_y_refined`. "
            "`None` where fewer than two directions could be named."
        ),
        anchor="reference/report.html#directional-strain",
    ),
    "StrainAnalysis.instrument_y_refined": HelpEntry(
        title="Y refined here",
        description=(
            "Whether a stage of this refinement refined the instrument's Y. True: Y holds "
            "the specimen's strain, with any instrumental tanθ width the pattern has. "
            "False: Y is the value the fit was given. A Y held from a standard is "
            "instrument width alone, so a ratio read with it is a lower bound on the "
            "specimen's. A Y an earlier refinement of the same specimen left also reads "
            "False, and holds strain. `None`: the report was built without the record."
        ),
        anchor="reference/report.html#directional-strain",
    ),
    "StrainAnalysis.settled": HelpEntry(
        title="Width fits settled",
        description=(
            "Whether the width fits behind the row met their stop, which aims at the second decimal "
            "of `r2`. False: one ran out "
            "of steps or met a number that is not finite, so the numbers are where it stopped. `None` where too few "
            "reflections had intensity to read."
        ),
        anchor="reference/report.html#directional-strain",
    ),
}


#: One entry per field of :class:`~rietx.solve.solution.SolveSpecSpec`, the
#: structure-solution run's settings (#562 S2b).  Settings, not refined
#: quantities: ``default`` is the schema's own value rendered as JSON, crossed
#: by ``tests/test_solve_entry.py`` as the search arm's are by
#: ``tests/test_help.py``, and ``None`` for the search settings, which have no
#: default: the engine chooses none of them (yue-here/rietx#1224).  ``typical``
#: quotes what the engine's tests ran at, as a measurement, not a
#: recommendation.  Not yet in :func:`help_registry`: the route's arms are the
#: GUI's (``gui/src/lib/help.ts``), and the solve form is S7b's.
SOLVE_FIELD_HELP: dict[str, HelpEntry] = {
    "engine": HelpEntry(
        title="Solve engine",
        description=("The search that runs. One is built, parallel tempering in direct "
                     "space (tempering); charge flipping is planned."),
        typical='"tempering"'),
    "seeds": HelpEntry(
        title="Seeds",
        description=("The independent starts, by index. A candidate's seeds say how many of "
                     "them reached it. Run seeds as separate processes with one index each "
                     "and merge the results; the merge is the in-process answer."),
        typical="four in the engine's tests"),
    "control_seeds": HelpEntry(
        title="Control seeds",
        description=("Seeds run with every prior at zero weight: the data alone. Each "
                     "candidate reports its RMSD from the control arm's best structure and "
                     "that structure's chi-squared. Empty runs no control, and both read "
                     "none."),
        typical="two in the engine's tests"),
    "replicas": HelpEntry(
        title="Replicas per seed",
        description=("Temperatures on the planned geometric ladder of one seed. The top "
                     "temperature is the spread of J over random structures, measured on "
                     "each run."),
        typical="6 in the engine's tests"),
    "sweeps": HelpEntry(
        title="Sweeps per seed",
        description=("One move per replica per sweep, for each seed and control seed."),
        typical="2 000 recovered a rigid 14-atom fragment, 20 000 NAC's six free sites"),
    "race_sweeps": HelpEntry(
        title="First race round",
        description=("When a composition is declared, its site-class assignments race: each "
                     "runs this many sweeps, the better half by lowest J continues until "
                     "each chain's total is twice the last round's, until one is left. A "
                     "multiple of 1 000, the boundary a round continues from."),
        typical="2 000 on NAC"),
    "span": HelpEntry(
        title="Ladder span",
        description=("Top over bottom temperature of the geometric ladder "
                     "(tempering.Ladder.planned's span). Above 1."),
        typical="30 on the engine's two cases"),
    "step": HelpEntry(
        title="Move sizes",
        description=("The move size at the bottom and the top rung, geometric between "
                     "(Ladder.planned's step). Two positive lengths."),
        unit="Å",
        typical="[0.05, 1.0] on the engine's two cases"),
    "swap_every": HelpEntry(
        title="Swap cadence",
        description=("Sweeps between two rounds of neighbour swaps on the ladder "
                     "(tempering.temper's swap_every)."),
        typical="10 in the engine's tests"),
    "exchange": HelpEntry(
        title="Exchange probability",
        description=("The probability that a move on a free site is an exchange with a free "
                     "site of the same class holding another species, instead of a "
                     "displacement (tempering.temper's exchange). In [0, 1]."),
        typical="0.1 on NAC"),
    "n_random": HelpEntry(
        title="Random structures for the ladder",
        description=("How many uniform random structures the top temperature is measured "
                     "from (tempering.random_spread's n). At least 2."),
        typical="64 in the engine's tests"),
    "cluster_tol": HelpEntry(
        title="Clustering tolerance",
        description=("The RMSD after the best equivalent alignment within which two "
                     "polished states are one solution (cluster.cluster's tol)."),
        unit="Å",
        typical="0.35 in the engine's tests"),
    "polish_maxiter": HelpEntry(
        title="Polish iterations",
        description=("The cap on L-BFGS-B iterations when each rung's best state is taken "
                     "to its local minimum (tempering.polish's maxiter)."),
        typical="200 in the engine's tests"),
    "seed": HelpEntry(
        title="Base seed",
        description=("Every unit's random generator is drawn from this, the unit's kind and "
                     "its index, so seed k is the same chain in any run that names it.")),
    "heartbeat_sweeps": HelpEntry(
        title="Heartbeat",
        description=("Sweeps between two solve_step events inside a unit, each carrying the "
                     "leader, its change and the ladder's acceptance; none sends no "
                     "heartbeat. Changes nothing the run computes."),
        default=None),
    "checkpoint_every_s": HelpEntry(
        title="Checkpoint interval",
        description=("The shortest time between two checkpoint writes at the engine's "
                     "boundaries; 0 writes at every one. A finished unit and a stop always write. "
                     "Read only with a checkpoint path, and changes nothing the run "
                     "computes."),
        unit="s",
        default="0.0"),
    "total_budget_seconds": HelpEntry(
        title="Whole-run ceiling",
        description=("Wall-clock seconds for the whole run, or none. A run the ceiling stops "
                     "returns what it has, every candidate marked partial, and names the "
                     "units it did not reach."),
        unit="s"),
}


def plan_help() -> dict[str, HelpEntry]:
    """The plan presets as help entries, projected from ``PLAN_INFO``.

    ``PLAN_INFO`` is already the authority for what a preset is for, held in
    bijection with ``PLAN_PRESETS`` by its own meta-test, so this projects it
    rather than restating it: ``when_to_use`` becomes ``typical``, which is the
    field a reader scans to choose.  ``modes`` has no field on
    :class:`HelpEntry` and rides beside the entry in :func:`help_registry`.
    """
    from .strategy.staged import PLAN_INFO

    return {
        name: HelpEntry(
            title=info.title,
            description=info.description,
            typical=info.when_to_use,
            anchor="theory/estimation.html#staged-strategy-and-series",
        )
        for name, info in PLAN_INFO.items()
    }


def help_key_for(path: str) -> str | None:
    """The family glob that claims a parameter dot-path, or ``None``.

    Parameters
    ----------
    path
        A parameter's dot-path, such as ``"phases.0.cell.a"``.

    Notes
    -----
    Matching is :func:`fnmatch.fnmatchcase` against the keys of
    :data:`PARAMETER_HELP`, the same call ``ParameterTable.set_vary`` makes.
    ``tests/test_help.py`` asserts that every path a live ``ParameterTable``
    produces matches exactly one family, so the first match is the only match;
    a path from outside that vocabulary may match none, and gets ``None``
    rather than a guess.

    This is what :attr:`~rietx.schemas.params.ParameterRow.help_key` carries.
    A row holds the key rather than the entry because an entry describes a
    *family*, so inlining one repeats a paragraph once per atom: measured at
    3.4x the ``/api/params`` payload on an ordinary two-phase model (20.8 kB to
    70.0 kB), against 40.7 kB for the whole registry fetched once (221 kB
    since every diagnostic code carries its explanation, WP-1985, still one
    fetch: 1.0 ms to build and 0.4 ms to parse).  The server
    still owns the match, so no client re-derives it.
    """
    for glob in PARAMETER_HELP:
        if fnmatchcase(path, glob):
            return glob
    return None


def help_for(path: str) -> HelpEntry | None:
    """The entry for a parameter dot-path, or ``None`` if no family claims it.

    Parameters
    ----------
    path
        A parameter's dot-path, such as ``"phases.0.cell.a"``. The answer is ``None``
        where no entry covers it.

    Notes
    -----
    :func:`help_key_for` with the lookup done, for a caller holding one path
    rather than a table of them.
    """
    key = help_key_for(path)
    return None if key is None else PARAMETER_HELP[key]


#: How a leaf is spelled where its family's title spells it: the cell angles'
#: title writes α, β, γ for the ``alpha``, ``beta``, ``gamma`` of the path.
_LEAF_SYMBOL = {"alpha": "α", "beta": "β", "gamma": "γ"}

#: A path that names a *group* of parameters rather than one (a writer that
#: holds or frees a cell or a position as one flag), and the words for it.
_GROUP_WORDS = {"cell": "Cell", "xyz": "Fractional coordinates"}

#: Titles whose first word keeps its capital mid-sentence: a person's name,
#: an acronym or a symbol.
_PROPER_START = ("Caglioti", "Gaussian", "Lorentzian", "March-Dollase",
                 "Pitschke", "Stephens", "Suortti", "TOF", "Z-matrix")

#: How many atom labels a phrase lists before it counts the rest.
_ATOMS_LISTED = 4


def _setting_words(paths, structure=None, *, start: bool = True,
                   place: bool = True) -> str:
    """Name parameter dot-paths in the words a person reads (WP-2378).

    A diagnostic keeps its paths in ``where``; its message names the same
    parameters as the GUI names them: the family's :attr:`HelpEntry.title`,
    each atom by its label and each phase by its name, read off
    ``structure``.  The paths of one family in one phase are named once, so
    the three bounded cell lengths of a phase read "Lattice parameter a, b, c
    of fluorapatite" and seven bounded Biso read "Isotropic displacement
    parameter of CA1, CA2, P1, O1 and 3 more in fluorapatite".  Several groups
    are joined by "; ".

    ``start=False`` lower-cases the first letter for a phrase set inside a
    sentence, unless the title starts with a name (Caglioti, Stephens).
    ``place=False`` leaves out the atoms and the phase, for a list that
    already groups by them (the export dialog's).  A path no family claims is
    named by its last word, so no message spells a dot-path.
    """
    groups: dict[tuple, dict] = {}
    for path in paths:
        parts = path.split(".")
        phase = int(parts[1]) if (len(parts) > 1 and parts[0] == "phases"
                                  and parts[1].isdigit()) else None
        at = _atom_paths.split(path)
        atom = None if at is None else at.atom
        entry = help_for(path)
        key = (id(entry) if entry is not None else parts[-1], phase)
        group = groups.setdefault(key, {"entry": entry, "leaf": parts[-1],
                                        "phase": phase, "leaves": [],
                                        "atoms": []})
        if parts[-1] not in group["leaves"]:
            group["leaves"].append(parts[-1])
        if atom is not None and atom not in group["atoms"]:
            group["atoms"].append(atom)
    phrases = list(dict.fromkeys(_group_words(g, structure, place)
                                 for g in groups.values()))
    text = "; ".join(phrases)
    if not start and text and not text.startswith(_PROPER_START):
        text = text[0].lower() + text[1:]
    return text


def _group_words(group: dict, structure, place: bool = True) -> str:
    """One family in one phase, for :func:`_setting_words`."""
    entry = group["entry"]
    if entry is None:
        leaf = group["leaf"]
        words = _GROUP_WORDS.get(leaf, leaf.replace("_", " ").capitalize())
    else:
        words = entry.title
        members = [glob.rsplit(".", 1)[-1] for glob, e in PARAMETER_HELP.items()
                   if e is entry]
        several = len(members) > 1 or "*" in members[0]
        if several:
            shown = [_LEAF_SYMBOL.get(leaf, leaf) for leaf in group["leaves"]]
            tail = ", ".join(_LEAF_SYMBOL.get(m, m) for m in members)
            stem = (words[:-len(tail)].rstrip() if words.endswith(" " + tail)
                    else words)
            words = f"{stem} {', '.join(shown)}"
    phases = getattr(structure, "phases", None) or []
    phase = group["phase"]
    if phase is None or not place:
        return words
    ph = phases[phase] if phase < len(phases) else None
    phase_name = ph.name if ph is not None else f"phase {phase + 1}"
    if not group["atoms"]:
        return f"{words} of {phase_name}"
    atoms = getattr(ph, "atoms", None) or []
    places = [(name, _atom_paths.place(name, atoms)) for name in group["atoms"]]
    labels = [atoms[j].label if j is not None else
              f"atom {int(name) + 1}" if name.isdecimal() else name
              for name, j in places]
    rest = len(labels) - _ATOMS_LISTED
    if rest > 0:
        listed = f"{', '.join(labels[:_ATOMS_LISTED])} and {rest} more"
    elif len(labels) > 1:
        listed = f"{', '.join(labels[:-1])} and {labels[-1]}"
    else:
        listed = labels[0]
    return f"{words} of {listed} in {phase_name}"


def explain(name: str) -> HelpEntry | None:
    """What a diagnostic code or a result field means, or ``None`` with no entry.

    ``name`` is a diagnostic code (``"BOUND_HIT"``) or a result field as
    ``"<Type>.<field>"`` (``"RefinementResult.status"``), the keys of
    :data:`DIAGNOSTIC_HELP` and :data:`RESULT_FIELD_HELP`.  One lookup serves
    both because the two key sets cannot collide: a code is UPPER_SNAKE with no
    dot, and every field key has one (``tests/test_help.py`` holds them
    disjoint).

    ``None`` covers a code a newer or older package raised, read from a stored
    file, and a field this build's types do not have: the registry describes
    this build, and an old file must always open.
    """
    entry = DIAGNOSTIC_HELP.get(name)
    return entry if entry is not None else RESULT_FIELD_HELP.get(name)


def help_registry() -> dict[str, object]:
    """The whole corpus as JSON-able data, for ``GET /api/help``.

    The parameter arm is a list rather than a mapping because several globs
    share one entry where they share a meaning, and the grouping is what a
    glossary or a filter wants: one object per entry, carrying every glob that
    reaches it, in the order the registry declares.  A row that already carries
    its own ``help`` needs none of this; the route exists for the arms no row
    carries.
    """
    from .strategy.staged import PLAN_INFO

    grouped: list[dict[str, object]] = []
    index: dict[int, dict[str, object]] = {}
    for glob, entry in PARAMETER_HELP.items():
        got = index.get(id(entry))
        if got is None:
            got = {"paths": [], **asdict(entry)}
            index[id(entry)] = got
            grouped.append(got)
        got["paths"].append(glob)  # type: ignore[union-attr]

    plans = plan_help()
    return {
        "parameters": grouped,
        "peak_flags": {k: asdict(v) for k, v in PEAK_FLAG_HELP.items()},
        "diagnostics": {k: asdict(v) for k, v in DIAGNOSTIC_HELP.items()},
        "peak_origins": {k: asdict(v) for k, v in PEAK_ORIGIN_HELP.items()},
        "cell_relations": {k: asdict(v) for k, v in CELL_RELATION_HELP.items()},
        "indexing_caveats": {k: asdict(v) for k, v in INDEXING_CAVEAT_HELP.items()},
        "indexing_engines": {k: asdict(v) for k, v in indexing_engine_help().items()},
        "stage_fields": {k: asdict(v) for k, v in STAGE_FIELD_HELP.items()},
        "reader_options": {k: asdict(v) for k, v in READER_OPTION_HELP.items()},
        "instrument_fields": {k: asdict(v) for k, v in INSTRUMENT_FIELD_HELP.items()},
        "search_fields": {k: asdict(v) for k, v in SEARCH_FIELD_HELP.items()},
        "plans": {k: {**asdict(v), "modes": list(PLAN_INFO[k].modes)}
                  for k, v in plans.items()},
        "result_fields": {k: asdict(v) for k, v in RESULT_FIELD_HELP.items()},
    }
