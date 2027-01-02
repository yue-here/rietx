"""FitReport schemas — the agent-facing contract, versioned by
``FitReport.thresholds_version``.

Three gated layers (docs/DESIGN.md, "Outputs & fit assessment"):

* **Layer 0** — model-free, always trustworthy (:mod:`.layer0`);
* **Layer 1** — gated linear misfit attribution (:mod:`.layer1`), present only
  when the report is built with the compiled model *and* the fit is mature
  enough to linearise;
* **Layer 2** — typed, advisory suggested actions (:mod:`.layer2`), subject to
  the staged-strategy engine's veto.

Thresholds are pinned here (and echoed in ``Provenance``) so agent behaviour
is reproducible across versions.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field, model_validator

from ..schemas.common import Base, Diagnostic
from ..schemas.results import (
    CorrelationPair,
    GeometryTable,
    PhaseMicrostructure,
    RefinementResult,
    RestraintReport,
    SoftMode,
)
from ..schemas.structure import Phase

# Any change a consumer could observe bumps the last component by one, and
# its note in ``docs/contracts/report-thresholds.md`` says what changed — no
# classification, no digest (WP-1117).
THRESHOLDS_VERSION = "1.37"

#: WP-1343 — the ``MAGNETIC_WIDTH_UNMODELLED`` family.  The statistic is the
#: centre-versus-tails sign split of the *weighted* residual at a phase's
#: magnetic-only reflections **minus** the same split at its nuclear-only
#: ones, and these four numbers are its whole tuning surface.
#:
#: The tail ring runs from ``VALIDITY_RADIUS_FWHM`` (0.4 FWHM: the report's own
#: linearisation radius, where a peak's misfit stops being a shift and starts
#: being a shape) out to this multiple of the drawn FWHM.  2.0 because a
#: Lorentzian's half-area sits inside ±0.5 FWHM and the excess of a
#: *broader* observed peak is concentrated between 0.4 and 2 FWHM — further
#: out the ring is background and dilutes the mean it contributes to.
MAGNETIC_WIDTH_TAIL_FWHM = 2.0
#: How far from pure a reflection may be and still serve as one of the two
#: sets: the *nuclear* control needs a magnetic fraction
#: p²⟨|F_⊥|²⟩/(⟨|F_N|²⟩ + p²⟨|F_⊥|²⟩) at or below this, the *magnetic* set one
#: at or above 1 − this.  On a k = 0 structure most nuclear reflections carry
#: some magnetic intensity, and a half-magnetic reflection belongs to neither
#: set: putting it in the control would subtract part of the very signal being
#: looked for.  Both sides read the fraction rather than
#: ``CompiledPhase.nuclear_mask``, which marks only the rows a k = 0 magnetic
#: group's absences added — on a k ≠ 0 supercell the strongest magnetic
#: reflections are in the child's own list with the mask at 1.0 and ⟨|F_N|²⟩
#: exactly zero (measured: 12 such rows against 3 masked ones on a Pnma →
#: P2₁/m ``2a,b,a+c`` cell).
MAGNETIC_WIDTH_PURITY = 0.05
#: Below this fraction of the phase's strongest |F|² a row's is the round-off of
#: a structure factor that is zero, and it is in neither set (#1831; ruled by
#: Mike, 2026-12-15: a numerical floor, for the magnetic and the nuclear set
#: alike).  Without it a row both of whose terms cancel is read by the ratio of
#: two round-offs.  The value is one ulp of the strongest row.  Measured over 20
#: k ≠ 0 children, round-off reaches 7.3e-30 and the weakest real row is 1.3e-7,
#: so on a child built exactly any value between classifies every row the same
#: way (``tests/test_magnetic_width_roundoff_rows.py``).  A child read from
#: rounded coordinates does not cancel, and its forbidden rows can stay in
#: either set, 1e-9 to 1e-8 of the strongest.  ``magnetic._magnetic_fraction``
#: reads the floor on the sum of both parts: a row under it has no magnetic
#: fraction, for the tick rows and the low-angle finding too (WP-2018).
MAGNETIC_WIDTH_ROUNDOFF_F2 = 2.0 ** -52
#: How many times its own noise the differential split must exceed before the
#: diagnostic fires.  3.0 is this package's standing significance bar
#: (``MIN_COEF_SIGNIFICANCE`` one layer over) and the noise is *measured* —
#: the scatter of the nuclear-only channels actually read, which the magnetic
#: misfit under test cannot inflate (``magnetic_width_findings``; the 1.13
#: note in ``docs/contracts/report-thresholds.md``) — so a fit with GoF 3 is
#: judged against its own residual rather than an assumed unit variance.
MAGNETIC_WIDTH_SIGMA = 3.0
#: Magnetic-only reflections needed before the statistic is quoted at all.
#: Two, because one reflection's centre-vs-tails split is one number with no
#: internal check and any local misfit — an unmodelled impurity line, a
#: mis-placed background hump — would produce it.
MAGNETIC_WIDTH_MIN_REFLECTIONS = 2

#: linearisation is only meaningful for peak shifts well inside the peak; past
#: this fraction of FWHM the answer is "re-detect the peak", not "shift it"
VALIDITY_RADIUS_FWHM = 0.4
#: below this local R² the five-term shape basis does not explain the region's
#: misfit, so its coefficients are not reported as causes
MIN_REGION_R2 = 0.5
#: local reduced χ² below which a region is simply fitted — there is no misfit
#: to attribute, and the R² gate (which would legitimately read ~0 on pure
#: noise) is not applied
MIN_REGION_CHI2_RED = 1.5
#: condition number of the **scale-normalised** Gram matrix above which the
#: region's basis is too collinear for the individual coefficients to be
#: separable.  Normalising matters: the raw Gram's condition is dominated by
#: the units of ∂Ω/∂pos vs Ω and says nothing about resolvability.
MAX_GRAM_CONDITION = 1e4
#: |coef|/esd needed before a coefficient is called nonzero
MIN_COEF_SIGNIFICANCE = 3.0
#: how many times more unexplained variance the runner-up template must leave
#: before the best one is called distinguishable.  Compared on *residual* sums
#: of squares, not on R² differences: every template scores R² ≈ 0.99 against
#: a clean trend, so absolute R² gaps are ~10⁻³ and meaningless, while the
#: residual ratio spans 1.0 (indistinguishable) to 10 (decisive) on the same
#: data.
SEPARABILITY_MIN_SS_RATIO = 2.0

#: March-Dollase texture diagnostic (:mod:`.texture`).  ``TEXTURE_MIN_STRENGTH``
#: is the departure of the fitted r from 1 (r ≈ 1 is no texture however good
#: the "fit").  ``TEXTURE_MIN_REFLECTIONS`` is arithmetic: a trial fits a scale,
#: a temperature factor and r, so three heights leave no degree of freedom to
#: test a texture and the fourth is the first that can disagree.
TEXTURE_MIN_STRENGTH = 0.03
TEXTURE_MIN_REFLECTIONS = 4

#: The lead that settles a texture question, in ΔBIC: of the best axis over no
#: texture before texture is detected, and over the next axis before the axis is
#: named.  Kass & Raftery (1995, *J. Am. Stat. Assoc.* **90**, 773) call a
#: difference above 10 "very strong" evidence.
TEXTURE_DELTA_BIC = 10.0

#: How many of its own esds a fitted strain width must stand from zero before it
#: is named, the number :data:`~rietx.schemas.plan.PHASE_SUPPORT_SIGMA` asks of a
#: phase's scale.
#: *(Chosen: WP-2004, 2026-12-24 — of the width and not its square, since a
#: pattern answers near zero in proportion to a Lorentzian width)*
STRAIN_WIDTH_SIGMA = 3.0

#: Le Bail gap (WP-1057), the structural-vs-profile triage statistic:
#: the share of the ratio that the gap's partition may predict it has still to
#: gain when it stops (``misfit_tol`` of
#: :meth:`~rietx.model.forward.CompiledModel.lebail_update`).  The ratio is
#: quoted to two decimals, so it is
#: wanted to 0.5 %, half a unit of the second decimal at 1.  The prediction can
#: read low, so it is asked for a fifth of that.  *(Chosen: WP-2004, 2026-12-23
#: — over 504 partitions of up to 4 003 reflections, run on to their settled
#: value, the ratio stopped at most 0.44 % off; at 0.002 it stopped 0.53 % off.
#: Traced again on 13 after #1552, 2027-01-01: 0.20 % and 0.26 %.)*
LEBAIL_GAP_TOL = 1e-3

#: a fit worse than this is "immature": Layer 1 abstains from parameter-level
#: statements entirely
MATURITY_MAX_RWP = 0.35
#: total χ² share carried by misfitting regions below which there is nothing
#: worth attributing (a converged fit always has a region or two over the
#: noise threshold by chance — that is not grounds to abstain)
MATURITY_MIN_MISFIT_SHARE = 0.2
#: fraction of the *misfitting* χ² that must sit in gate-passing regions;
#: below it, most of what is wrong cannot be read reliably ⇒ abstain
MATURITY_MIN_EXPLAINED_FRACTION = 0.4


# ----------------------------------------------------------------------
# Layer 0
# ----------------------------------------------------------------------
class Region(Base):
    two_theta_lo: float
    two_theta_hi: float
    #: Rwp over the region's channels; ``None`` where every count there is
    #: zero, since Rwp divides by the counts
    local_rwp: float | None
    chi2_share: float          # fraction of total Σw·Δ² inside this region
    max_abs_delta_over_sigma: float
    n_reflections: int


class FlankEvidence(Base):
    """Where a residual peak above the calculated curve sits against the peaks
    the model draws (WP-1977, #1106, #1217).  Built by
    :func:`.layer0.build_layer0` for every such row, by the walk
    :func:`.layer0.on_drawn_flank` makes.

    From the residual peak the walk goes uphill along ``y_calc`` to the apex
    of the drawn peak it sits under.  That apex counts only when its
    prominence in ``y_calc`` is at least ``min_peak_sigma`` times σ there and
    it is not the pattern's edge.  ``on_flank`` says the observed curve rises
    from the residual into that peak with no valley of ``min_peak_sigma`` σ.
    The data then do not resolve the residual from the peak.  A shape or
    asymmetry misfit, an unmodelled Kα2, a split of the line by lower symmetry,
    a class of lines drawn narrower than it is and a foreign line all look like
    that, and the evidence here is what separates them (``rietx.help.explain("ResidualPeak.flank")``).

    ``peak_two_theta`` and the four fields after it are ``None`` where no
    drawn peak lies uphill of the residual, and ``on_flank`` is then False.
    ``peak_fwhm_deg`` is the drawn curve's width at half its prominence, and
    ``offset_fwhm`` is (residual − apex)/that width, negative below the apex.
    ``valley_over_sigma`` is the deepest fall of ``y_obs`` on the way, below
    the highest point it had reached, in σ.

    ``lines_as_strong`` counts the drawn peaks whose prominence is at least
    this one's, this one included.  ``lines_with_lobe`` counts those carrying
    an ``on_flank`` row on the same side, this one included.  A shape misfit
    leaves a lobe on every line strong enough to show it, so 6 of 6 reads
    differently from 1 of 20.  Both counts are ``None`` where ``on_flank`` is
    False.  "Same side" is the whole test of similarity: each row's
    ``offset_fwhm`` is there to compare.
    """

    on_flank: bool
    peak_two_theta: float | None
    peak_prominence_over_sigma: float | None
    peak_fwhm_deg: float | None
    offset_fwhm: float | None
    valley_over_sigma: float | None
    lines_as_strong: int | None
    lines_with_lobe: int | None
    #: The drawn peak's flight time and width, in µs, on a time-of-flight
    #: row (:class:`TOFResidualPeak`, #1978).  There ``peak_two_theta`` and
    #: ``peak_fwhm_deg`` are ``None`` and these two take their place, ``None``
    #: on the same terms.  ``None`` on every angular row.
    peak_tof: float | None = None
    peak_fwhm_us: float | None = None


class ResidualPeak(Base):
    """One peak of the difference curve; the list is ``FitReport.residual_peaks``.

    The list holds every peak that stands ``build_report``'s
    ``min_peak_sigma`` esds from zero and from the residual on both its sides,
    largest first, wherever it lies.  It sorts none of them into causes.
    :class:`StageReport` carries the two counts.

    ``height_over_sigma`` is positive where the observed curve is above the
    calculated one and negative where it is below.  The four fields after it
    name the nearest reflection of ``result.ticks`` (every emission line; one
    of them where two share the position): the phase, as that tick row is
    keyed; its Miller indices, with the satellite order appended where it has
    one; its drawn position; and how far the peak lies from it in that
    reflection's drawn FWHM, negative below it.  Where a declared extra peak is
    nearest, ``phase`` is its tick key, ``"(extra)"``, with no indices and no
    offset.  All four are ``None`` where nothing has a tick, and the offset is
    also ``None`` on a report built without the compiled model, which holds the
    widths.

    ``flank`` is ``None`` where it was not measured: every peak below the
    calculated curve, and a row built outside :func:`.layer0.build_layer0`.
    Its absence never means "not on a flank".
    """

    two_theta: float
    height_over_sigma: float
    phase: str | None = None
    hkl: list[int] | None = None
    reflection_two_theta: float | None = None
    reflection_offset_fwhm: float | None = None
    flank: FlankEvidence | None = None


class TOFRegion(Base):
    """One Layer-0 peak-cluster region of a time-of-flight bank (#1978).

    :class:`Region`'s statistics with its ends in the bank's own abscissa, a
    flight time in µs: ``Region`` names them ``two_theta_*``, and a field
    of that name holds degrees.  The list is ``FitReport.tof_regions``,
    sorted by ``chi2_share`` as ``FitReport.regions`` is.
    """

    tof_lo: float
    tof_hi: float
    local_rwp: float | None
    chi2_share: float
    max_abs_delta_over_sigma: float
    n_reflections: int


class TOFResidualPeak(Base):
    """One peak of a time-of-flight bank's difference curve (#1978).

    :class:`ResidualPeak` with its positions as flight times in µs; the list
    is ``FitReport.tof_residual_peaks``.  ``reflection_tof`` is the top of the
    nearest reflection's drawn profile, which the two exponentials put late or
    early of its flight time, and the offset is counted from there.  A report
    built without the compiled model names the reflection nearest in flight
    time, and both are ``None``.

    ``flank`` is :class:`FlankEvidence` with the drawn peak in
    ``peak_tof``/``peak_fwhm_us``; ``None`` on the same terms as on
    :class:`ResidualPeak`.
    """

    tof: float
    height_over_sigma: float
    phase: str | None = None
    hkl: list[int] | None = None
    reflection_tof: float | None = None
    reflection_offset_fwhm: float | None = None
    flank: FlankEvidence | None = None


class SatelliteCandidate(Base):
    """One candidate propagation vector, scored against the unexplained peaks.

    ``matched`` is how many of the report's unexplained observed peaks fall
    within :data:`VALIDITY_RADIUS_FWHM` of a satellite position generated from
    this k — the *report's own* radius, not a second one, so the arm cannot be
    tuned independently of the layer whose peaks it reads.

    **This is a ranking and never a singleton** (the indexing rule, root
    ``CLAUDE.md``): the whole list is published in order, and a k at the top of
    it is a hypothesis worth testing rather than an answer.  ``matched`` is a
    count of *positions*, which is the only thing this rung measures — no
    intensity is computed anywhere, because computing one would need a moment.

    ``cdml`` is the CDML k-label a user would cross-check against MAGNDATA or
    ISODISTORT, and is ``None`` until those tables are sourced
    (``crystallography.satellites.cdml_label``); ``vector`` — the plain
    spelling — is always there.
    """

    k: list[str]                 # three exact rationals, e.g. ["0", "0", "1/2"]
    name: str                    # positional, deterministic within a generator
    vector: str                  # "(0, 0, 1/2)"
    cdml: str | None = None
    #: how many satellite positions this k puts inside the fitted range
    n_satellites: int = 0
    #: arms of the star of k — how many distinct directions the powder averages
    star_size: int = 1
    #: False when 2k is a reciprocal-lattice vector, i.e. −k ≡ k (the FullProf
    #: manual's ±k rule, which is centring-aware)
    minus_k_distinct: bool = True
    matched: int = 0
    #: ``matched`` over the number of unexplained peaks; 0.0 when there are none
    matched_fraction: float = 0.0
    #: the largest |Δ2θ| among the matched peaks, in degrees; None when none
    #: matched
    worst_offset_deg: float | None = None


class SatelliteEvidence(Base):
    """Does the unexplained intensity index as satellites of a small set of k?

    The arm WP-1326 adds to the unexplained-intensity report, and the whole of
    what this rung can say: **a satellite is a position**.  No moment, no
    magnetic form factor and no magnetic symmetry enters, which is exactly why
    a user can run it before deciding whether the hypothesis is worth the model.

    Two statements it must always be able to make, because both are cases where
    the ranking below means nothing:

    * ``excess_on_nuclear_lines`` — the residual peaks sit *on* calculated
      reflections.  With k = 0 the satellites coincide with the nuclear lines,
      so a Le Bail extraction absorbs the magnetic intensity into the nuclear
      intensities: a k = 0 structure and a nuclear misfit look alike here and
      this route cannot separate them.  What does is a pattern of the same
      specimen above its ordering temperature (WP-1329 makes that a series).
    * ``excess_on_absent_lattice_lines`` — they sit on reciprocal-lattice
      points a glide or screw absence of the *assumed* space group forbids.
      The fitted model cannot put intensity there, but four causes can and
      this arm separates none of them: a true nuclear group lacking the
      operation (the assumed group is too high), λ/2 contamination, an
      impurity line on the point, and — on neutrons only — a k = 0 magnetic
      structure, whose axial structure factor can obey the complementary
      absence rule (Gallego et al. 2012, *J. Appl. Cryst.* **45**, 1236).
      What the count does settle is that these peaks need no k, so they are
      not scored.  Measured on the Cr₂WO₆ 4 K pattern, whose two strongest
      residual peaks are the absent (0 0 1) and (1 0 2).
    * ``radiation`` — on an X-ray pattern a satellite is a **superstructure**
      reflection, not magnetism.  The positions are the same and the inference
      is not.

    ``candidates`` is empty when there was nothing to score, and that is not a
    result about the specimen.  A good pattern can also score nothing because
    the candidate set is *enumerated*: an incommensurate k is outside it by
    construction, and so is every commensurate k the generator does not list.
    """

    phase_index: int
    #: ``"neutron"`` or ``"xray"`` — read off the compiled phase's amplitude
    #: (a bound coherent scattering length means neutrons), never assumed
    radiation: str
    #: positive residual peaks the arm sorted, before any of them was scored
    n_residual_peaks: int = 0
    #: peaks at neither of the two below — the ones the ranking was scored
    #: against, because they are the only ones that need a satellite
    n_unexplained: int = 0
    #: positive residual peaks that sit on a **calculated reflection** — a
    #: nuclear misfit, or a k = 0 structure, and this route cannot tell them
    #: apart
    excess_on_nuclear_lines: int = 0
    #: positive residual peaks that sit on a **reciprocal-lattice point the
    #: assumed space group forbids** — a group set too high, λ/2, an impurity
    #: line, or (neutrons) a k = 0 magnetic structure; the note names the
    #: causes this arm cannot separate, and none of them needs a k
    excess_on_absent_lattice_lines: int = 0
    #: the k this phase already declares, if any; the arm still scores, because
    #: "does another k explain the rest" is a question a declared one does not
    #: answer
    declared_k: list[str] | None = None
    #: which generator produced the candidate set (issue #257 A1)
    generator: str = ""
    candidates: list[SatelliteCandidate] = Field(default_factory=list)
    #: the sentences above, rendered — always non-empty
    note: str = ""


class BackgroundEvidence(Base):
    """What the background is doing to the numbers a consumer reads (WP-1055).

    Model-free Layer-0 evidence, with one number carried from fit time.  The
    section exists because the two background failure modes are both invisible
    in everything else the report says, and they fail in *opposite* directions:

    **Too flexible** — the background imitates the peaks, biasing ADPs up and
    scales (hence QPA fractions) down **while Rwp improves**.  The one failure
    mode that makes every statistic an agent reads look better.
    ``absorption`` is the detecting statistic: per structural parameter, the
    block projection R² of its Jacobian column onto the background column span
    (:class:`~rietx.schemas.results.Identifiability`).  Pairwise ρ cannot see
    it — measured ~0.2 per coefficient while the block absorbed ~46 %.  Every
    screened pair is reported and no threshold reads one (WP-2005).  ``None`` — never an
    empty table, never a zero headline — whenever nothing was screened
    (WP-1465): the result carried no Jacobian-time measurement at all, or the
    answer stage had no target or no block to screen it against.  Le Bail and
    Pawley are always that case, since they force-fix every scale, Biso,
    occupancy and ADP; so is a Rietveld stage freeing none of those, or no
    background term.  ``worst_absorption`` read 0.0 there until 1465, which
    every reader took for "the background absorbs nothing".

    **Too stiff** — smooth between-peak misfit, which Layer 0 is *structurally*
    blind to: its regions are peak clusters cut from ticks ∪ residual peaks, so
    misfit that lands between them lands in no region.  ``off_region_chi2_share``
    makes that remainder explicit and ``off_region_durbin_watson`` says whether
    it is systematic: d ≈ 2 is uncorrelated noise, d ≪ 2 is a run of same-sign
    residuals — the background shape fighting the data (Hill & Flack, 1987,
    J. Appl. Cryst. 20, 356).  Line tails broader than the drawn profile give
    the same numbers, so no action reads them (WP-2004).  It is pooled over the *contiguous* runs of
    off-region channels, never across the peak regions cut out between them: a
    difference taken over a gap is not a serial difference.

    **The pair, which is context and never a finding.**  ``rwp`` against
    ``rwp_background_subtracted`` (Toby, 2006, Powder Diffr. 21, 67 — his
    recommended variant) is how much of the headline number is background
    rather than fit; ``background_share`` is Σy_bkg/Σy_obs.  Measured, the
    honest number is the one that carries the information: a sharp LaB₆ fit
    and one under 0.6° of broadening both report Rwp **0.0137**, while
    background-subtracted they read 0.0490 and 0.0766 (background share 0.89
    in both, 2026-08-12).  The pair is therefore published unconditionally and
    is deliberately **not** a summary trigger — every background-dominated
    pattern crosses any useful threshold on it (ratio 3.6 and 5.6 on those two
    *converged* controls), so a trigger would be a sentence on every lab fit.
    Read it wherever a raw Rwp is about to be quoted; the agent skill §4 says
    where in the order.
    """

    rwp: float
    #: Toby's background-subtracted variant; None when the result carried no
    #: background curve to subtract
    rwp_background_subtracted: float | None = None
    #: Σ y_background / Σ y_obs over the fitted channels
    background_share: float = 0.0
    #: share of total χ² sitting in channels no Layer-0 region covers.
    #: Published because the WP asked for the remainder to be explicit, and
    #: **not** a detector: measured, it tracks the off-region *channel count*
    #: rather than the misfit (0.89 on a converged clean fit, 0.24 on the
    #: worst too-stiff background, where the peaks are misfitted too).  The
    #: magnitude question is ``off_region_chi2_reduced``.
    off_region_chi2_share: float = 0.0
    #: mean (Δ/σ)² over those channels — ≈1 when they are fitted to the noise.
    #: Measured 0.97/1.02 on converged controls against 4.6-12.6 on
    #: under-flexible backgrounds
    off_region_chi2_reduced: float = 0.0
    #: Durbin-Watson d over those channels, pooled within contiguous runs;
    #: None when too few of them are adjacent to difference
    off_region_durbin_watson: float | None = None
    off_region_points: int = 0
    #: path → block-projection R² for every screened structural parameter;
    #: None when nothing was screened (see the class docstring)
    absorption: dict[str, float] | None = None
    #: the largest ``absorption`` entry and whose it is — the headline, so a
    #: consumer need not sort the table to branch on it.  None exactly when
    #: ``absorption`` is: "not measured", which a 0.0 would have read as
    #: "measured, and clean"
    worst_absorption: float | None = None
    worst_absorption_path: str | None = None
    #: explicit :class:`~rietx.schemas.instrument.HumpComponent` terms this fit
    #: declared — a **projection** of
    #: :attr:`~rietx.schemas.results.RefinementResult.n_background_components`,
    #: never a second count, so the section and the result cannot disagree.
    #: That field and not ``n_extra_components``, which counts *every* declared
    #: component: since WP-1103 the seam also admits a
    #: :class:`~rietx.schemas.instrument.PeakComponent`, which is a declared
    #: sharp reflection and grants no background flexibility at all.  Stated
    #: here because it is the other half of "how flexible was the background":
    #: the absorption table says what it could imitate, this says with how many
    #: free peaks (3N parameters, positions unconstrained).  Its ``None`` is the
    #: result's own and means the same thing — nothing counted, as against 0,
    #: which means none was declared.  ``absorption`` above carries the
    #: identical distinction one field over, and for the identical reason.
    n_peaks: int | None = None


class ExchangeFinding(Base):
    """One held parameter's exchange assessment (WP-1056).

    The carrier row (``held``/``r2``/``partners``, measured at fit time —
    :class:`~rietx.schemas.results.ExchangeRow`) plus the report's half of
    the two-condition discriminator: ``partner`` is the most-loaded fitted
    partner with a *defined null* (the aberration corrections, identity at
    zero — :data:`~rietx.optimize.identifiability.NULL_IDENTITY`), and
    ``partner_significance`` is |value − null| / esd from the stored result.
    A row whose loadings name no nulled partner carries ``partner = None``: a
    cell edge or a scale has no null, so its row has no significance half.

    Read the two numbers together.  A high ``r2`` alone is a property of the
    sampled range, the same on a right fit and a wrong one; a partner many esds
    from its null beside it says the data support a correction, and this fit
    does not say which of the two parameters it belongs to.  Fitting each of
    the pair alone answers that (:func:`~rietx.report.layer2.compare_rivals`).
    """

    held: str
    r2: float
    partners: dict[str, float] = Field(default_factory=dict)
    partner: str | None = None
    partner_null: float | None = None
    partner_value: float | None = None
    partner_esd: float | None = None
    partner_significance: float | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_exchangeable(cls, value: Any) -> Any:
        """Open a report stored while the verdict had a field here (before
        WP-2004).  ``r2`` and ``partner_significance``, the two numbers it
        read, stay."""
        if isinstance(value, dict) and "exchangeable" in value:
            value = {k: v for k, v in value.items() if k != "exchangeable"}
        return value


class IdentifiabilityEvidence(Base):
    """Parameter-space evidence beside the esd-qualifying statistics (WP-1056).

    The esd trio is quoted **together and raw** on Schwarzenbach et al.'s
    (1989, Acta Cryst. A45, 63) Recommendation 8 grounds: scaling variances
    by GoF² is "highly questionable", so the package reports the ingredients
    — raw χ²_red, the Bérar-Lelann inflation the quoted esds already carry
    (dividable back out), and Durbin-Watson — and lets the consumer decide
    what the esds mean.  ``delta_r_slope``/``delta_r_intercept`` compress the
    δR normal-probability plot (Abrahams & Keve, 1971, Acta Cryst. A27, 157;
    "a more powerful descriptor than R" per Schwarzenbach) to two numbers:
    sorted Δ/σ against normal quantiles reads slope ≈ 1 and intercept ≈ 0
    when the residuals are Gaussian on the stated σ (measured 1.004/−0.0004
    on the clean control), slope > 1 when σ is underestimated, and a bent
    tail shows up as the fit's |slope − 1|.

    ``top_correlations``/``soft_modes`` are carried from fit time
    (:class:`~rietx.schemas.results.Identifiability`); ``None`` here means
    *not measured* — a replay or a pre-WP-1056 result — never "well
    conditioned".  ``exchanges`` assesses every carried exchange row, and the
    summary says nothing of them.
    """

    chi2_reduced: float
    esd_inflation: float | None = None
    durbin_watson: float | None = None
    delta_r_slope: float | None = None
    delta_r_intercept: float | None = None
    top_correlations: list[CorrelationPair] | None = None
    soft_modes: list[SoftMode] | None = None
    exchanges: list[ExchangeFinding] | None = None


class LeBailGap(Base):
    """Structural-vs-profile triage: the Rietveld Rwp against an evaluate-only
    Le Bail partition of the *same* converged state (WP-1057; the Layer-0
    inventory item of DESIGN.md § Outputs).

    **Convention.**  ``rwp_lebail`` is measured by running
    :meth:`~rietx.model.forward.CompiledModel.lebail_update` until this Rwp
    settles: it predicts a further fall under ``LEBAIL_GAP_TOL`` of itself, and
    ``ratio`` was then at most 0.44 % off its settled value on the 504
    partitions traced (2026-12-23), and at most 0.20 % low on 13 traced again
    after #1552 (2027-01-01).  The cap is a Le Bail
    stage's (``Stage.lebail_cycles``), and θ is frozen at the
    converged values — background, cell, zero, profile all held; only the
    per-hkl intensities move, seeded flat.
    No refinement runs, so this is the cheapest description the *positions
    and profile* alone support, not a Le Bail fit (a fit would also relax
    the background and cell).  Each partition maximises the Poisson likelihood,
    so its Rwp can end a little above a least-squares fit's, and
    ``ratio`` — not ``rwp_lebail`` — is the statistic.  At the true model of clean
    LaB₆ data it is 1.001.  Until #1552 it was 0.79, because the partition dropped
    the counts below the background.

    **Reading it.**  ``ratio`` ≫ 1 means the partition, free to reassign
    every intensity, removes most of the misfit: every line is indexed and
    the profile is right — the *intensity model* (structure, contents,
    occupancies) is what is wrong, and phase ID is safe at any absolute Rwp.
    Measured on the LaB₆ pore-proxy fixture (guest scatterer in the data
    only): 2.86 (2027-01-01), against 1.14 with a 0.05° zero shift, 1.04 with the
    cell 200 ppm off and 1.00 with a 0.05° shift on broad peaks — a wrong cell or zero
    displaces the partition's peaks identically, so free intensities recover
    little of a position error.  ``ratio`` near 1
    says intensities are not where the remaining misfit lives — it never
    says the fit is good (both Rwp may be terrible together).
    """

    rwp_rietveld: float
    rwp_lebail: float
    #: rwp_rietveld / rwp_lebail — the triage number (see class docstring)
    ratio: float
    #: the cycles the partition ran, a Newton iteration counting as one
    n_cycles: int
    #: did the partition meet its stop under its cap?  ``False`` means
    #: ``ratio`` may be far below its settled value.  ``None`` where a fixed count was
    #: asked, and on a report written before the partition had a stop.
    #: Writer: :func:`rietx.report.layer0.lebail_gap`.
    settled: bool | None = None


# ----------------------------------------------------------------------
# Layer 1
# ----------------------------------------------------------------------
#: the shape-derivative basis, in physical units per unit coefficient
BasisKind = Literal["intensity", "position", "width", "mixing", "asymmetry"]


class BasisCoefficient(Base):
    """One fitted shape-derivative amplitude, with its meaning spelled out.

    ``value`` units by kind: ``intensity`` is a *relative* intensity error
    (0.05 = the region's calculated peaks are 5 % too weak), ``position`` is
    Δ2θ in degrees (positive = observed sits at higher 2θ than calculated),
    ``width`` is ΔΓ in degrees, ``mixing`` is Δη (dimensionless), and
    ``asymmetry`` is Δ(S/L).
    """

    kind: BasisKind
    value: float
    stderr: float
    significant: bool          # |value| > MIN_COEF_SIGNIFICANCE · stderr
    #: this term's share of the region's *explained* misfit,
    #: (|aⱼ|·‖colⱼ‖)² normalised over the basis.  Statistical significance
    #: alone is not importance: at high counting statistics the second-order
    #: leakage of a peak shift into the width column (y(x−δ) ≈ y − δy′ + ½δ²y″)
    #: is significant but carries a per-cent-level share.
    share: float = 0.0


#: the per-region gates, closed: significance, explanatory power,
#: resolvability, linearisation validity.  The global maturity gate abstains
#: the whole layer and so has no per-region entry.  Adding a gate is a minor
#: event in ``THRESHOLDS_VERSION`` (the gates/vocabulary contract).
GateCode = Literal["no_significant_misfit", "local_r2",
                   "gram_condition", "outside_validity_radius"]


class GateFailure(Base):
    """One refused per-region gate: a stable code beside the formatted evidence.

    ``code`` is what a consumer branches or groups on; ``message`` carries the
    measured numbers and is display-only.  Until WP-1003 the entries were the
    formatted strings alone, and every consumer that needed the gate's *name*
    — the package's own abstention reader included — recovered it by parsing
    the prefix back out (``Diagnostic.where``'s gap, one layer down).
    """

    code: GateCode
    message: str


class RegionAttribution(Base):
    """What a locally linear model says is wrong in one region.

    Read ``FitReport.abstained_reason`` first.  Where it is set the whole layer
    is refused, and a region can still have ``gates_passed`` True with a wrong
    reading: with the zero one FWHM off, such regions gave 0.38 of the shift
    (WP-2004).  Where Layer 1 speaks, ``gates_passed`` is the field to branch
    on: when it is False the coefficients are reported for transparency but
    must not be read as causes.  ``gate_failures`` names which gate(s) refused.

    Attributes
    ----------
    two_theta_lo, two_theta_hi
        Where the region starts and ends, in degrees 2θ.
    n_reflections
        How many peaks lie in it. Each emission line's peak counts.
    chi2_share
        The region's share of the pattern's χ², from 0 to 1.
    mean_two_theta
        The mean position of its peaks in degrees 2θ, weighted by intensity.
    mean_fwhm
        The mean calculated FWHM of its peaks in degrees 2θ, weighted by intensity.
    coefficients
        How far the peaks are off in intensity, position, width, shape and
        asymmetry. Read them only where ``gates_passed`` is ``True``.
    r2
        How much of the region's misfit those errors explain, from 0 to 1.
    gram_condition
        How alike the effects of those errors are here. A large value means the data
        cannot tell them apart.
    chi2_reduced
        The region's misfit per point. Near 1 it is no more than noise.
    has_significant_misfit
        ``False`` where the region already fits to within the noise, so there is
        nothing to explain.
    gates_passed
        ``True`` where the reading can be used, provided the report's
        ``abstained_reason`` is ``None``.
    gate_failures
        Why the reading cannot be used. Empty where ``gates_passed`` is ``True``.
    """

    two_theta_lo: float
    two_theta_hi: float
    n_reflections: int
    chi2_share: float
    mean_two_theta: float
    mean_fwhm: float
    coefficients: list[BasisCoefficient] = Field(default_factory=list)
    r2: float                            # misfit variance explained
    gram_condition: float
    #: local reduced χ²; ≤ MIN_REGION_CHI2_RED means this region is already
    #: fitted to the noise, so there is nothing to attribute (which is *not*
    #: the same as "the basis failed to explain it")
    chi2_reduced: float = 0.0
    has_significant_misfit: bool = True
    gates_passed: bool
    gate_failures: list[GateFailure] = Field(default_factory=list)


class TrendTemplate(Base):
    """One angular-dependence template fitted across regions.

    ``name`` identifies the physics, and for **position** the physics depends
    on the geometry, so which names can appear does too
    (:data:`~rietx.report.layer1.POSITION_TEMPLATES`): ``constant``→zero shift
    and ``tan_theta``→cell error everywhere; ``cos_theta``→specimen
    displacement and ``sin_2theta``→transparency on a flat plate;
    ``sin_2theta``→along-beam and ``cos_2theta``→across-beam capillary
    displacement (McCusker eq 4) on ``debye_scherrer``.  Width:
    ``inv_cos_theta``→size, ``tan_theta``→strain.  Intensity:
    ``sin2_over_lambda2``→ADP.
    """

    name: str
    coefficient: float
    stderr: float
    r2: float


class TrendAnalysis(Base):
    """hkl-grouped angular trends that per-region views structurally miss.

    ``max_template_collinearity`` is the largest |correlation| between any two
    templates *over the angular range actually sampled*.  Near 1 the templates
    are not separable there (the Williamson-Hall problem for size/strain, and
    zero/displacement/cell over a short 2θ range) — the report says so instead
    of returning a confident singleton.
    """

    observable: Literal["position", "width", "intensity"]
    n_regions_used: int
    templates: list[TrendTemplate] = Field(default_factory=list)
    max_template_collinearity: float = 0.0
    #: residual sum-of-squares of the runner-up template over that of the
    #: best one; > SEPARABILITY_MIN_SS_RATIO ⇒ the best template is genuinely
    #: distinguishable on this data
    separability_ratio: float = 0.0
    separable: bool = True
    #: share of the pattern's total χ² this observable accounts for, summed
    #: over regions.  Orders the derived actions: a term explaining 2 % of the
    #: misfit is not a headline no matter how many σ it stands at.
    misfit_share: float = 0.0


class TextureCandidate(Base):
    """One axis of :attr:`TextureAnalysis.candidates`, at its own best r.

    ``axis`` stands for every axis symmetry makes equivalent to it.
    ``march_coefficient`` is ``None`` where the fit was still improving at an
    end of the range searched, 0.25 to 4, so no r was found.  ``r2`` is the
    share of the misfit in the peak heights a texture on this axis explains.
    ``delta_bic`` is how far it trails the first candidate, 0 for that one;
    Kass & Raftery (1995) call more than 10 very strong evidence.
    """

    axis: tuple[int, int, int]
    march_coefficient: float | None
    r2: float
    delta_bic: float


class TextureAnalysis(Base):
    """Single-axis March-Dollase preferred-orientation diagnostic, per phase.

    ``detected`` says the peak heights are wrong the way a texture makes them,
    with very strong evidence over no texture (:data:`TEXTURE_DELTA_BIC`).
    Which axis is a separate question, since platy crystals along one often
    look like needles along another (WP-2004).  ``candidates`` ranks the axes,
    best first, down to and including the first that trails by
    :data:`TEXTURE_DELTA_BIC`.  ``best_axis`` (integer hkl) and its
    ``march_coefficient`` are filled only where the leader is that far ahead of
    every other axis, and are ``None`` otherwise.  A coefficient below or above
    1 is platy or needle, the sense depending on geometry — see
    :mod:`rietx.model.preferred_orientation`.  ``r2`` is the leader's.
    ``n_reflections_used`` counts reflections at one position once.
    """

    phase_index: int
    best_axis: tuple[int, int, int] | None = None
    march_coefficient: float | None = None
    r2: float = 0.0
    n_reflections_used: int = 0
    detected: bool = False
    candidates: list[TextureCandidate] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _drop_removed_fields(cls, value: Any) -> Any:
        """Open a report stored before WP-2004.  The second axis had two fields
        here, and a row of ``candidates`` needs a ΔBIC, which they did not hold.
        ``caveat`` named the impurity suggestion, which is gone."""
        gone = {"runner_up_axis", "runner_up_r2", "caveat"}
        if isinstance(value, dict) and gone & value.keys():
            value = {k: v for k, v in value.items() if k not in gone}
        return value


class StrainAnalysis(Base):
    """Stephens anisotropic-strain (directional width) diagnostic, per phase.

    Three numbers say whether the phase's widths depend on hkl, and not only on
    2θ as the size/strain trend templates have it.  No field turns them into a
    yes or a no.  ``delta_bic`` is the evidence for the Laue-allowed Stephens
    widths over one isotropic strain, ``r2`` the share of the width variation
    they explain, and ``anisotropy`` how large the effect is: a ratio of 1.1
    can stand on strong evidence on a good pattern.  ``anisotropy`` is the
    fitted broadest/narrowest Λ ratio with
    ``broadest_hkl``/``narrowest_hkl`` naming the directions, so the finding
    reads as "widths along (00l) are 3.4× those along (hk0)".  A direction is
    named only where its width stands 3 of its esds from zero
    (:data:`STRAIN_WIDTH_SIGMA`, the number asked of a phase's scale), and the
    ratio needs both.  ``narrowest_over_esd`` is the narrowest width over its
    esd, the number the 3 is compared with.  The esds are the
    width fit's own, so they leave out what the arm holds, such as the
    instrument's widths.  All are ``None`` when no two reflections carry
    enough leverage to contrast at all.

    ``instrument_y_included`` says which widths were read.  ``False``: the
    phase's own strain width, with the instrument's Lorentzian ``Y`` taken
    as instrumental.  ``True``: the whole tanθ width, ``Y`` added, because
    the phase's own width reached zero along a quotable direction, which is
    what a fit that refined ``Y`` and not ``lor_strain`` leaves.  ``None`` when
    fewer than two quotable directions were read.

    ``instrument_y_refined`` says what that ``Y`` is.  ``True``: a stage
    refined it on this pattern, so it holds the specimen's strain, together
    with any instrumental tanθ width the pattern has.  ``False``: no stage
    refined it, so it is the value the fit was given.  One held from a
    standard is instrument width alone, and the ratio read with it is a lower
    bound on the specimen's.  A stage that refines ``Y`` and a later one that
    fixes it leave ``True``, and writing another value over it leaves
    ``False``.  The record is the refinement object's own, so a ``Y`` refined
    on this specimen elsewhere and carried in reads ``False``.  ``None``: the
    report was built without the record.  It is set on every row, whatever
    ``instrument_y_included`` says.

    ``r2`` and ``gram_condition`` are ``None`` when the phase had too few
    reflections with leverage to read at all.

    Refining a ``microstrain`` block does not take the numbers to zero, it
    makes the two agree (the anisotropy is still there — it is now modelled).
    Another fault can read as direction: ``delta_bic`` passed 10 on 7 of 168
    fits with a wrong zero or cell planted, and on 11 of 356 with some other
    fault (WP-2004).  No suggestion rests on this row.

    ``r2`` is measured against an **isotropic-strain** baseline, so it answers
    "how much of the width variation is directional", not "how much of it is
    strain" — a specimen that is uniformly too broad scores ~0 here and belongs
    to ``lor_strain`` instead.  It is the fall in χ² the Laue-allowed patterns
    buy over one isotropic strain, as a share of the fall a width per
    reflection buys (WP-2004).  ``settled`` is False when one of those fits
    ran out of steps or met a step that is not finite, and the numbers are then
    where it stopped;
    ``None`` where nothing was read.  ``n_patterns`` is the Laue class's number of
    independent S_HKL.  ``gram_condition`` is the scale-normalised condition
    number of those patterns over the sampled reflections: where it is large
    the ratio and the directions still stand but the per-pattern breakdown does
    not, so refine the block and read the fit, do not quote coefficients.
    """

    phase_index: int
    n_reflections_used: int = 0
    r2: float | None = None
    delta_bic: float | None = None
    anisotropy: float | None = None
    broadest_hkl: tuple[int, int, int] | None = None
    narrowest_hkl: tuple[int, int, int] | None = None
    narrowest_over_esd: float | None = None
    n_patterns: int = 0
    gram_condition: float | None = None
    instrument_y_included: bool | None = None
    instrument_y_refined: bool | None = None
    settled: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_verdicts(cls, value: Any) -> Any:
        """Open a report stored while two verdicts had fields here (before
        WP-2004).  The numbers they read stay."""
        if isinstance(value, dict):
            value = {k: v for k, v in value.items()
                     if k not in ("separable", "detected")}
        return value


# ----------------------------------------------------------------------
# Layer 2
# ----------------------------------------------------------------------
#: Closed, versioned action vocabulary.  Adding a member is a minor-version
#: change; changing a member's meaning is a breaking change.
ActionKind = Literal[
    "refine_zero_shift",
    "refine_sample_displacement",
    "refine_sample_transparency",
    "refine_capillary_offset_along_beam",
    "refine_capillary_offset_across_beam",
    "refine_cell",
    "refine_profile_widths",
    "refine_sample_size_broadening",
    "refine_sample_strain_broadening",
    "refine_axial_asymmetry",
    "refine_biso",
    "refine_scale",
    "increase_background_flexibility",
]

#: Kinds a stored report may name and no build emits any more (WP-2004,
#: WP-2005).  Opening the report drops the suggestion: the numbers behind it
#: are fields of the same document.
_REMOVED_KINDS = frozenset({"add_impurity_phase",
                            "collect_better_data",
                            "decrease_background_flexibility",
                            "refine_preferred_orientation",
                            "reindex_or_recheck_cell"})


def _residual_peaks_from_unmatched(value: Any) -> Any:
    """``value`` with the rows a report before thresholds 1.37 stored under
    ``unmatched`` read as residual peaks: the sign goes on the height, where
    ``kind`` carried it, and the rows are ordered as the list is."""
    if not isinstance(value, dict) or "unmatched" not in value:
        return value
    value = dict(value)
    peaks = []
    for row in value.pop("unmatched") or []:
        row = dict(row)
        if row.pop("kind", None) == "unmatched_calc":
            row["height_over_sigma"] = -row["height_over_sigma"]
        peaks.append(row)
    value.setdefault("residual_peaks", sorted(
        peaks, key=lambda p: -abs(p["height_over_sigma"])))
    return value


def _drop_removed_kinds(value: Any, field: str) -> Any:
    """``value`` with the suggestions of a removed kind left out of ``field``,
    and out of the ``alternatives`` of the suggestions that stay.

    An ``abstained_kind`` of ``resolution_limited`` reads ``unreadable``, the
    kind such a layer has had since WP-2004; ``regions`` says which check failed.
    """
    if isinstance(value, dict) and value.get("abstained_kind") == "resolution_limited":
        value = {**value, "abstained_kind": "unreadable"}
    rows = value.get(field) if isinstance(value, dict) else None
    if not isinstance(rows, list):
        return value
    kept = []
    for a in rows:
        if isinstance(a, dict):
            if a.get("kind") in _REMOVED_KINDS:
                continue
            others = a.get("alternatives")
            if isinstance(others, list) and _REMOVED_KINDS.intersection(others):
                a = {**a, "alternatives": [k for k in others
                                           if k not in _REMOVED_KINDS]}
        kept.append(a)
    return {**value, field: kept}


#: How a kind is carried out.  ``stage`` — one ``run_stage`` over the action's
#: globs.  ``advice`` — no verb; the note says what to do instead.  The kind→``How`` mapping lives in ``report/apply.py``
#: (``RECIPES``, the one authority); this module only names the vocabulary so
#: :class:`SuggestedAction` can carry it typed.
How = Literal["stage", "advice"]


class SuggestedAction(Base):
    """An advisory, typed suggestion.  **The strategy engine holds the veto.**

    ``expected_delta_chi2`` is the *predicted* χ² reduction from the linear model,
    and two things about it are load-bearing for anyone rendering it (measured in
    ``tests/test_report_apply.py``, WP-1012).  It is **one number per report, not
    per action**: :func:`~rietx.report.build_report` computes
    :func:`.layer2.estimate_delta_chi2` once and stamps it on every
    Layer-1-derived action, so it cannot rank or distinguish suggestions.
    And it is **not a bound on what applying the action achieves**: it bounds the
    misfit the linear model attributes inside the *gated* regions, while the
    refinement also moves regions that failed a gate and stretches no region entry
    covers (measured: 16.16 predicted against 16.30 observed for ``refine_cell``).
    ``predict_then_verify`` in :mod:`.layer2` measures the real one on a trial
    fit.  ``vetoed_by`` is set when the fit already refined every parameter the
    action could move, or held it because the data do not determine it.  A
    parameter the caller fixed (``vary=False``) leaves the action active, and
    ``rationale`` names it.

    A report lists its actions by the share of χ² behind them
    (:attr:`TrendAnalysis.misfit_share` on ``FitReport.trends``, quoted in the
    rationale), largest first.  Axial asymmetry comes after them, because its
    evidence has no such share.

    ``execution`` is the recipe table's ``how`` (``report/apply.py``), stamped
    by :func:`~rietx.report.build_report` on every action it emits — the fact
    that separates an advice kind's ``parameter_paths: []`` *by design* from a
    bug.  It is a typed field beside the numbers because the same fact stated
    in prose reached agent context in 2 of 12 measured cells (WP-1065: agents
    pipe the response to a file and grep statistics back).  ``None`` marks an
    action that never went through ``build_report``.

    Attributes
    ----------
    kind
        What to do, such as ``refine_zero_shift``.
    rationale
        The evidence for it, in words.
    parameter_paths
        The dot-paths of the parameters to refine, with ``*`` for any phase or atom.
        Empty where ``execution`` is ``advice``.
    expected_delta_chi2
        How far the reduced χ² would fall if every misfit the report explains were
        removed. It is the same on every action of a report, so do not rank by it.
        ``None`` where no region could be read, and on an action the report did not
        make.
    alternatives
        Other actions the same evidence supports. Empty where it supports only this
        one.
    two_theta_range
        Where the evidence is, in degrees 2θ. Only axial asymmetry has one, and it
        is ``None`` for every other action.
    vetoed_by
        Why the action is not worth applying, for example because the fit already
        refined the parameter. ``None`` means it still applies.
    execution
        ``stage`` where refining ``parameter_paths`` carries it out, and ``advice``
        where you change the model yourself. ``None`` on an action the report did
        not make.
    """

    kind: ActionKind
    rationale: str
    parameter_paths: list[str] = Field(default_factory=list)
    expected_delta_chi2: float | None = None
    alternatives: list[ActionKind] = Field(default_factory=list)
    two_theta_range: tuple[float, float] | None = None
    vetoed_by: str | None = None
    execution: How | None = None

    @model_validator(mode="before")
    @classmethod
    def _drop_removed_fields(cls, value: Any) -> Any:
        """Open an action stored by 1.14 or earlier, which carried a score."""
        if isinstance(value, dict):
            value = {k: v for k, v in value.items() if k != "confidence"}
        return value

    @property
    def active(self) -> bool:
        return self.vetoed_by is None


class FreedParameter(Base):
    """One parameter the fuller fit frees and the restricted fit held.

    Attributes
    ----------
    path
        The parameter's name, such as ``phases.0.cell.a``.
    held_at
        The value it was held at in the smaller (restricted) fit. ``None`` where
        that model has no such parameter, as with an added phase.
    value
        The value the larger (full) fit ended at.
    esd
        Its esd in the larger fit. ``None`` where the data could not measure one.
    t_ratio
        How far it moved from ``held_at``, in esds. ``None`` where ``held_at`` or
        ``esd`` is.
    at_bound
        ``True`` where a limit stopped it in the larger fit. ``t_ratio`` is then no
        measure of significance. ``None`` where that was not tested.
    t_reason
        Why ``t_ratio`` is ``None``. ``None`` where there is a ratio.

    Notes
    -----
    ``t_ratio`` is (``value`` − ``held_at``)/``esd``: how far the parameter
    moved from where the restricted fit held it, in its own esd.  The esd is
    the fuller fit's, already Bérar-Lelann inflated.  ``held_at`` is ``None``
    where the restricted model has no such entry (a phase the fuller model
    adds), and for a coordinate DOF no coordinate row follows alone.
    ``t_ratio`` is ``None`` then and wherever the esd is, and ``t_reason``
    says which (WP-2220).

    ``at_bound`` is the fuller fit's own
    :attr:`~rietx.RefinedParameter.at_bound` for the row, copied and never
    re-tested: ``True`` says a limit carried load at the answer.  A t-ratio
    on such a row is still computed, but it is no Wald number, since the
    parameter is not at an interior optimum (issue #1686: a peak centre on
    its upper bound read t = +8.5 beside an area at 1.6).
    """

    path: str
    held_at: float | None = None
    value: float
    esd: float | None = None
    t_ratio: float | None = None
    at_bound: bool | None = None
    #: why ``t_ratio`` is ``None``; ``None`` wherever it is a number
    t_reason: str | None = None


class FreedComparison(Base):
    """The effect of freeing parameters, as ΔBIC with each one's t-ratio beside it.

    Attributes
    ----------
    freed
        The parameters the larger (full) fit refined and the smaller (restricted)
        one held.
    n_added
        How many more parameters the larger fit refined.
    n_charged
        How many parameters ΔBIC charges for. It differs from ``n_added`` where a
        fit held a parameter the data could not move.
    n_points
        The number of measured points, the same in both fits.
    chi2_restricted
        The smaller fit's χ², the plain weighted sum of squares.
    chi2_full
        The larger fit's χ², the plain weighted sum of squares.
    esd_inflation
        The smaller fit's factor for neighbouring residuals that run together, from
        which ``n_effective`` is set.
    n_effective
        How many independent observations the data are worth: ``n_points`` divided
        by ``esd_inflation`` squared.
    delta_bic
        The fall in χ² set against the parameters added (ΔBIC). Above 0 favours the
        larger model. ``None`` where either χ² is not positive.
    delta_bic_raw_n
        ΔBIC with every point counted as independent, which overstates the evidence.
    status_restricted
        How the smaller fit ended. ΔBIC compares two best fits, so both should be
        ``converged``.
    status_full
        How the larger fit ended.
    chi2_ordered
        ``False`` where the larger model fitted worse than the smaller one it
        contains. The larger fit then stopped short, and ``delta_bic`` is not to be
        used.
    n_identified
        How many freed parameters have an esd and lie off their limits. Fewer than
        ``n_charged`` means some added nothing.
    diagnostics
        ``COMPARISON_UNCONVERGED`` where either fit stopped short. Empty otherwise.

    Notes
    -----
    Built by :func:`~rietx.report.compare_freed` from two fits the caller ran
    (WP-1417, issue #270).  ``delta_bic`` is charged at ``n_effective`` =
    N/f², with f the **restricted** fit's ``esd_inflation``, which is the
    count :meth:`~rietx.Refinement.suggest` predicts at, so a prediction and
    its refit compare.  ``delta_bic_raw_n`` is the same at the channel count.
    Positive favours the fuller model.

    The pair is the point.  For one added parameter ΔBIC at N_eff is close to
    t² − ln N_eff, so the two agree when the residual's correlation has not
    moved between the fits.  At raw N a serially correlated residual lets
    ΔBIC bless a parameter its own esd puts within 1σ of zero: the issue's
    four fits gave +36 to +211 at t = 0.76-1.89.  **There is deliberately no
    verdict field**, on :class:`RivalComparison`'s precedent.

    **Which fits it rests on** (WP-2220, issue #1685).  ΔBIC is a difference
    of two optima, so it means something only where both fits reached
    theirs.  ``status_restricted`` and ``status_full`` are the two results'
    own ``status``, and ``chi2_ordered`` says the fuller fit's cost
    (what the solver minimised, twice the last stage's ``StageResult.cost_final``:
    the data χ² plus any restraint and penalty rows) sits at or below
    the restricted one, or above it by at most
    :data:`~rietx.report.layer2.NESTED_COST_MARGIN` (2, an absolute margin in
    χ²: the lower edge of Kass & Raftery 1995's "positive evidence"
    band, so an excess it hides cannot change a ΔBIC verdict).  A nested model
    at its optimum cannot fit worse than the model it contains, so a
    ``False`` there proves the fuller fit short of its minimum, whatever its
    status says.  Either reading short adds ``COMPARISON_UNCONVERGED`` to
    ``diagnostics`` and refuses nothing: a fit stopped on its budget can sit
    on its optimum, and its ΔBIC is then the right one.  Two fits that ended on
    different peak cuts are refused, since each sits at the optimum of its own.

    **Which freed columns carried information** (issue #1686).
    ``n_identified`` counts the freed parameters with an esd that do not sit
    on a bound.  ``delta_bic`` is charged at ``n_charged``, so a comparison
    whose fuller fit could not move a freed column pays ln N_eff for it and
    errs towards the restricted model.

    **Which parameters are charged** (WP-2018, pair C22).  ``n_charged``
    counts the parameters the fuller model states and the restricted one does
    not.  A model states its free parameters and any its last stage held
    because the data could not move them.  ``n_added`` is the solver's count,
    fuller minus restricted, and differs only where a stage held something.  A
    parameter the restricted fit held and the fuller one refined is in
    ``freed`` and is not charged.  A held moment component is not charged and
    not listed: a powder pattern determines no azimuth of a uniaxial moment.
    """

    freed: list[FreedParameter]
    n_added: int
    n_charged: int
    n_points: int
    #: the unreduced Σw·Δ² :func:`~rietx.report.delta_bic` takes, both read on
    #: the peak windows the fuller fit ended on.  ``chi2_full`` is that fit's
    #: ``Statistics.chi2`` times its own N − P; ``chi2_restricted`` can differ
    #: from the restricted fit's by a few units, what its own windows cut.  Two
    #: fits that cannot share windows (``compare_freed``) keep their own
    chi2_restricted: float
    chi2_full: float
    esd_inflation: float | None = None
    n_effective: float
    #: both ``None`` where either χ² is not positive, which leaves no ratio
    delta_bic: float | None
    delta_bic_raw_n: float | None
    status_restricted: Literal["converged", "max_iter", "diverged"]
    status_full: Literal["converged", "max_iter", "diverged"]
    chi2_ordered: bool
    #: the freed parameters with an esd and off their bounds
    n_identified: int
    #: ``COMPARISON_UNCONVERGED`` where a fit stopped short; empty otherwise
    diagnostics: list[Diagnostic] = Field(default_factory=list)


class DistortionBlockTest(Base):
    """One held set of irrep blocks, compared by a refit with it held at 0 (WP-1419).

    Built by :meth:`~rietx.Refinement.distortion_block_tests`.  ``held`` names
    the blocks, each ``(irrep, k, isotropy_group)`` of phase ``phase``, held at
    0 together in one restricted refit that frees everything else the full fit
    freed and starts from the full optimum, so the restricted model is the
    profile at A_B = 0 (Kerman et al. 2012, *Acta Cryst.* A**68**, 222, p. 231).
    ``m`` is the number of free amplitudes held.

    ``delta_bic`` is :func:`~rietx.report.compare_freed`'s form,
    N_eff·ln(χ²_r/χ²_f) − m·ln N_eff at N_eff = N/f², with f the **restricted**
    fit's ``esd_inflation`` (Schwarz 1978; Kass & Raftery 1995); positive
    favours the blocks.  ``m`` is the solver's count, so where a stage held a
    column this differs from ``compare_freed``, which charges it (WP-2018).
    ``lambda_`` is Δχ²/(χ²_red·f²) with χ²_red and f both
    of the **full** fit, Hamilton's (1965) F form on rietx's esd scale, and
    ``lambda_p`` its upper tail against χ²_m.  ``chi2_restricted`` and
    ``chi2_full`` are the unreduced Σw·Δ², as :class:`FreedComparison` carries
    them.  ``a_det`` is the predicted smallest amplitude of the held set at
    which its ``delta_bic`` reaches the caller's ``detectability_bar``, in Å,
    when one was passed (``None`` otherwise, and where no held mode moves the
    pattern).

    **Which fits the row rests on**, in :class:`FreedComparison`'s spelling
    and meaning, copied from the comparison the row is built on:
    ``status_restricted`` and ``status_full`` are the two results' own
    ``status``, and ``chi2_ordered`` says the full fit's minimised cost sits
    at or below the restricted one's, within
    :data:`~rietx.report.layer2.NESTED_COST_MARGIN`.
    ``max_shift_over_esd_restricted`` and ``max_shift_over_esd_full`` are each
    result's own ``Statistics.max_shift_over_esd`` (McCusker et al. 1999 § 7's
    convergence quantity, the last shift), ``None`` where the result has
    none.  Nothing is refused or withheld on any of them: the row reports.

    **How collinear the held set is with the rest of the fit.**
    ``collinearity`` is the largest squared canonical correlation between the
    held amplitudes and every other free parameter of the fit the row stands
    against, the other blocks' amplitudes included (Hotelling 1936,
    *Biometrika* **28**, 321), read from that fit's covariance
    (:func:`~rietx.report.block_collinearity`).
    ``collinearity_partners`` names the three outside free parameters whose
    own R² on the held set's span is largest, as ``(path, r2)`` pairs, largest
    first.  ``collinearity`` is invariant to any reparametrisation within the
    held set and within the rest; each partner's R² is invariant to a rotation
    of the modes within the block and to rescaling any parameter, but the
    partner list is not invariant to a change of basis among the other
    parameters (a partner that is another block's mode amplitude depends on
    that block's mode basis).  They
    describe the model and the data range, and are about as high on a block
    whose true amplitude is zero; no threshold is read on them.  ``None`` and
    an empty list where the fit kept no covariance or the held set's
    covariance is singular or unmeasured.  Not :class:`~rietx.schemas.results.ExchangeRow`'s
    ``r2``/``partners``, which are a held moment's signed loadings with a cut.
    The definition is not yet validated: it is revisited if a sealed family shows
    the named partner wrong on more than 10 % of its seeds against a held
    control.

    **There is deliberately no verdict field**, on :class:`FreedComparison`'s
    precedent: every field is a number, a key or a count.
    """

    phase: int
    held: list[tuple[str, tuple[str, str, str], str]]
    m: int
    n_points: int
    chi2_restricted: float
    chi2_full: float
    esd_inflation_restricted: float | None = None
    esd_inflation_full: float | None = None
    chi2_red_full: float
    #: ``None`` where either χ² is not positive, as :class:`FreedComparison`'s
    delta_bic: float | None
    lambda_: float
    lambda_p: float
    a_det: float | None = None
    #: wall time of this row's restricted refit, s
    wall_s: float
    #: the restricted result's own ``status``, as :class:`FreedComparison` copies it
    status_restricted: Literal["converged", "max_iter", "diverged"]
    #: the full result's own ``status`` (the fit the row stands against)
    status_full: Literal["converged", "max_iter", "diverged"]
    #: the full fit's minimised cost at or below the restricted one's, within
    #: ``NESTED_COST_MARGIN`` (:class:`FreedComparison`'s field)
    chi2_ordered: bool
    #: the restricted result's ``Statistics.max_shift_over_esd``
    max_shift_over_esd_restricted: float | None = None
    #: the full result's ``Statistics.max_shift_over_esd``
    max_shift_over_esd_full: float | None = None
    #: the largest squared canonical correlation of the held set with every
    #: other free parameter; ``None`` where unmeasured
    collinearity: float | None = None
    #: the three outside free parameters with the largest R² on the held
    #: set's span, ``(path, r2)``, largest first
    collinearity_partners: list[tuple[str, float]] = Field(default_factory=list)


class DistortionRestart(Base):
    """One restart of the full fit by :meth:`~rietx.Refinement.distortion_block_tests`.

    A restricted refit landed below the full fit, which proves the full fit
    had not reached its optimum: the full model was refitted from that
    restricted optimum with the held blocks re-seeded.  ``held`` is the set
    whose refit triggered it, ``chi2_restricted`` its χ², and ``lowered`` says
    whether the refit took the full χ² below ``chi2_full_before``.

    ``tests_before`` are the rows of the pass that triggered it, each measured
    against the fit whose χ² is ``chi2_full_before``: ``restarts[0]``'s against
    the caller's own fit, a later restart's against the previous restart's
    fit.  **They are not evidence about any block.**  Each stands against a
    fit this restart proved short of its optimum; they are on the record so a
    reader can see what the restart moved, and a block is read on
    :attr:`DistortionBlockTests.tests` only.

    ``a_tau`` gives every block's A_τ in the fit before the restart and in the
    restarted fit (each fit's own ``distortion_totals``).  ``jump`` is the
    χ² the restart removed in the units a block's ΔBIC is read in,
    (``chi2_full_before`` − ``chi2_full_after``)/(χ²_red·f²) with χ²_red and
    f of the restarted fit, Λ's scale in
    :func:`~rietx.report.distortion.block_comparison`: a number, read against
    no bar.  ``status_after`` and ``max_shift_over_esd_after`` are the
    restarted result's own.
    """

    held: list[tuple[str, tuple[str, str, str], str]]
    chi2_full_before: float
    chi2_restricted: float
    chi2_full_after: float
    lowered: bool
    #: the rows against the fit before this restart; never evidence (above)
    tests_before: list[DistortionBlockTest]
    #: every block's A_τ before and after, from the two fits' ``distortion_totals``
    a_tau: list[DistortionAmplitudeChange] = Field(default_factory=list)
    #: the χ² removed, in ΔBIC units of the restarted fit (above)
    jump: float
    #: the restarted result's own ``status``
    status_after: Literal["converged", "max_iter", "diverged"]
    #: the restarted result's ``Statistics.max_shift_over_esd``
    max_shift_over_esd_after: float | None = None


class DistortionAmplitudeChange(Base):
    """One block's A_τ in the fit before a restart and in the restarted fit.

    Read from each fit's own ``distortion_totals``
    (:class:`~rietx.schemas.results.DistortionTotal`); ``block`` is the
    ``(irrep, k, isotropy_group)`` key of phase ``phase``.
    """

    phase: int
    block: tuple[str, tuple[str, str, str], str]
    a_tau_before: float
    a_tau_after: float


class DistortionUntested(Base):
    """A block, or a lattice strain, of a phase the call touched that got no row.

    Exactly one of ``block`` (an ``(irrep, k, isotropy_group)`` key) and
    ``path`` (a ``phases.<i>.parent_cell.strain.<j>`` path) is set;
    ``reason`` says in words why it was not held.
    """

    phase: int
    block: tuple[str, tuple[str, str, str], str] | None = None
    path: str | None = None
    reason: str


class DistortionReducedRetest(Base):
    """The reduced-child retest of one block, run by default (Kerman et al. 2012 § 3.5).

    ``block`` is the single block of phase ``phase`` whose final row had
    ΔBIC ≤ 0 and Λ p ≥ :data:`~rietx.report.distortion.DISTORTION_REDUCED_RETEST_P`.
    ``members`` are the blocks the reduced child keeps: the blocks whose own
    final row reads ΔBIC above
    :data:`~rietx.strategy.magnetic.SOLVE_TIE_DELTA_BIC`, the blocks the call
    did not test, and ``block``.  ``same_as_stated`` says the members are every
    block the call would hold, so the reduced child is the stated one and
    nothing ran (``tests`` is ``None``).  Otherwise ``tests`` is the result of
    :meth:`~rietx.Refinement.distortion_block_tests` with ``hold=[block]`` and
    ``reduced_to=members``, made from the final full fit.  Without a restart
    that is the caller's own fit, so the call can be repeated by hand.  After
    a restart that lowered χ² it is the restarted refinement, which the caller
    does not hold (only its result, ``DistortionBlockTests.restarted_result``):
    a call from the caller's own refinement reduces from the pre-restart
    optimum and gives different numbers.
    """

    phase: int
    block: tuple[str, tuple[str, str, str], str]
    members: list[tuple[str, tuple[str, str, str], str]]
    same_as_stated: bool
    tests: DistortionBlockTests | None = None


class DistortionBlockTests(Base):
    """The block comparisons of one call to :meth:`~rietx.Refinement.distortion_block_tests`.

    ``tests`` holds one :class:`DistortionBlockTest` per held set, each against
    the final full fit.  ``restarts`` lists every restart of the full fit, in
    order, so its length is the count, and each carries the rows measured
    before it (``tests_before``, never evidence).  ``restarted_result`` is the
    full fit the rows compare against when a restart moved it, the caller's
    own result otherwise being that fit (``None``), or, on a ``reduced_to=``
    call, ``reduced_child``.  ``detectability_bar`` is the bar and
    ``detectability_probe`` the probe amplitude (Å) the ``a_det`` column was
    read at, the caller's arguments.

    ``untested`` lists every block of every phase the call touched that has
    no row, and each lattice strain of such a phase whose cell is stated
    through its parent, with the reason in words.  ``reduced_retests`` holds
    the reduced-child retests the call ran by default, one per triggered
    block (:class:`DistortionReducedRetest`); a reduced row is a number, never
    a ruling on the block.  ``reduced_to`` echoes the caller's argument, and
    ``reduced_child`` is the reduced child as fitted, the fit the rows stand
    against when no restart lowered it.
    """

    tests: list[DistortionBlockTest]
    restarts: list[DistortionRestart] = Field(default_factory=list)
    detectability_bar: float | None = None
    detectability_probe: float | None = None
    restarted_result: RefinementResult | None = None
    untested: list[DistortionUntested] = Field(default_factory=list)
    reduced_retests: list[DistortionReducedRetest] = Field(default_factory=list)
    reduced_to: list[tuple[str, tuple[str, str, str], str]] | None = None
    reduced_child: RefinementResult | None = None


class SplitSiteTest(Base):
    """One site, its description against the moment-matched other (WP-2053).

    Built by :meth:`~rietx.Refinement.split_site_tests`; the physics and the
    two pairings are :mod:`rietx.report.split_site`'s docstring.  ``form``
    says which description the fitted model holds: ``"split"``, a pair (or
    cluster) of images of atom ``atom`` of phase ``phase`` closer than
    ``d_min``; ``"single"``, one anisotropic atom on a special position whose
    major axis its site symmetry reverses.  ``alternative`` is the phase with
    that one site replaced by the other description, at the matched values,
    ready to fit.

    ``separation`` is the distance between the pair's images, Å, the model's
    for a split site and the alternative's for a single atom.  ``bound`` is
    2√(U∥ − U⊥) of the one-atom description, Å, with U⊥ the mean of the two
    smaller principal values: the largest static split its second moment
    allows.  ``d_min`` is the fitted range's resolution, λ_min/(2 sin θ_max).

    ``delta_chi2`` is the Δχ² a refit of the alternative would show, predicted
    by one linearised step over the ``n_free_alternative`` parameters the fit
    freed (unreduced, on the fit's own rows), minus the fit's own χ².
    Positive favours the description the model holds, negative the
    alternative.  ``lambda_`` is ``delta_chi2``/(χ²_red·f²) with the fit's
    ``chi2_red`` and Bérar-Lelann ``esd_inflation`` f (1 where ``None``), on
    :class:`DistortionBlockTest`'s scale.  A value near zero says the pattern
    cannot choose; it never says the site is ordered.

    **There is deliberately no verdict field** (ruled 2026-11-17): every field
    is a number, a key or the alternative itself.
    """

    phase: int
    atom: int
    label: str
    form: Literal["split", "single"]
    separation: float
    bound: float
    d_min: float
    delta_chi2: float
    chi2_red: float
    esd_inflation: float | None = None
    lambda_: float
    n_free_alternative: int
    alternative: Phase


# a retest nests a whole call, and a restart names a record defined after it
DistortionRestart.model_rebuild()
DistortionReducedRetest.model_rebuild()


class DeltaChi2Quantile(Base):
    """One equal-count run of channels in a :class:`DeltaChi2Profile`."""

    two_theta_min: float
    two_theta_max: float
    n_points: int
    #: Σ(δ²_b − δ²_a) over the run; negative where ``b`` fits better
    delta_chi2: float
    #: ``delta_chi2`` over the profile's ``total``; ``None`` when the total is 0
    share: float | None = None


class DeltaChi2Profile(Base):
    """Where one fit gains or loses against another, channel by channel (WP-1339).

    Built by :func:`~rietx.report.cumulative_delta_chi2` from two results on
    one pattern.  ``cumulative`` is Σ_{2θ′ ≤ 2θ}(δ²_b − δ²_a) at every fitted
    channel, the curve ``rietx compare`` draws with ``a`` its reference: a
    falling stretch is ``b`` fitting better there.  ``total`` is its last
    value, the raw χ² difference.  No verdict field, on
    :class:`FreedComparison`'s precedent.
    """

    two_theta: list[float]
    cumulative: list[float]
    total: float
    n_points: int
    quantiles: list[DeltaChi2Quantile]


class SplitFamily(Base):
    """One position of the higher-symmetry fit, and whether the lower one splits it."""

    #: every higher-symmetry reflection at this position (``tick_hkl``): more
    #: than one where they coincide, as 333 and 511 do in a cubic parent
    hkls: list[list[int]]
    #: which emission line's image, 0 the shortest wavelength; children are
    #: assigned within one line
    emission_line: int
    #: its tick in the higher-symmetry fit, deg 2θ
    two_theta: float
    #: how many of the lower fit's ticks were assigned to it
    n_assigned: int
    #: highest minus lowest assigned tick, deg 2θ
    spread: float
    splits: bool
    #: the 2θ interval its Δχ² is summed over
    window: tuple[float, float]
    n_points: int
    #: Σ(δ²_lower − δ²_higher) over the window
    delta_chi2: float
    share: float | None = None


class SplitLocalisation(Base):
    """Share of a symmetry-lowering's Δχ² on the reflections it splits (WP-1339).

    Built by :func:`~rietx.report.split_localisation` from a higher-symmetry
    fit and a lower-symmetry fit of one pattern.  Every Δχ² is
    Σ(δ²_lower − δ²_higher), negative where the lower symmetry fits better,
    and every share is a class's Δχ² over ``total``, so the three shares sum to
    one and a share keeps its meaning whichever way the total points.

    Read ``split_share`` against ``split_point_share``.  A distortion the data
    holds puts its advantage where it splits reflections, so its share there
    runs well above the share of points.  Issue #219's cubic/rhombohedral pair
    won every global statistic while the reflections it splits carried none of
    its gain: the improvement lived elsewhere.

    **Report-only, no threshold**: how far above the
    point share is far enough depends on the profile, the range and the
    counting statistics, so the package reports the share with the
    reflections behind it (``families``) and the reader judges.
    *(Chosen: WP-1339, 2026-09-03 — a reported share over a thresholded
    diagnostic)*
    ``split_share`` is ``None`` when the lower fit splits nothing in range,
    for instance a refined distortion of exactly zero.
    """

    higher_phase: str
    lower_phase: str
    n_points: int
    total: float
    n_split_families: int
    split_delta_chi2: float
    split_share: float | None = None
    split_point_share: float
    unsplit_share: float | None = None
    unsplit_point_share: float
    elsewhere_share: float | None = None
    elsewhere_point_share: float
    #: the lower fit's ticks in range with no higher-fit reflection within two
    #: local widths (superstructure reflections): counted, never windowed
    n_unmatched: int = 0
    families: list[SplitFamily] = Field(default_factory=list)


class VerificationOutcome(Base):
    """What a trial of an action measured (:func:`~rietx.report.predict_then_verify`).

    ``accepted`` is the fractional χ² rule and nothing else.  The refinement
    you passed keeps its own fit either way, and where ``accepted`` is ``True``
    ``reason`` ends in the ``run_stage`` call that makes the change.  ``comparison``
    rides beside it (WP-1417): the trial's ΔBIC at N_eff and each newly freed
    parameter's t-ratio, written by :func:`~rietx.report.predict_then_verify`
    alone.  ``None`` when there was no trial fit (``reason`` says why), or when
    every parameter the action freed was already free or held in the caller's fit.

    **``accepted`` is ``None`` where the trial was not judged** (WP-2220,
    issue #1685).  A trial that stopped on its budget (``status``
    ``"max_iter"``) and gained too little has not shown the action fails,
    since more iterations could only lower its χ².  The same holds the other
    way round: a gain over a caller's fit that was itself short may be that
    fit continuing.  ``reason`` names which.  Read ``None`` as "run it
    again", never as a rejection.
    """

    kind: ActionKind
    predicted_delta_chi2: float | None
    observed_delta_chi2: float
    accepted: bool | None
    reason: str
    comparison: FreedComparison | None = None


class RivalFit(Base):
    """One half of the swap: this parameter freed, its rival held at its null.

    ``held_at`` is the null identity, not the rival's fitted or knocked value,
    and that is the whole design.  The lazy converged state of the WP-1059 R1
    episode — zero free, displacement sitting at the −0.02 mm it was knocked
    to — is **neither** rival (its Rwp 0.09127 differs from the zero-only
    0.09361), so a comparison run against it answers a question nobody asked.

    ``n_free`` is here so the fairness claim can be checked rather than
    believed: the two fits differ by which member of the pair is free, never
    by how many parameters are, which is what lets the raw χ² be compared
    without an information criterion.
    """

    freed_path: str
    held_path: str
    held_at: float
    chi2: float
    rwp: float
    n_points: int
    n_free: int
    freed_value: float | None = None
    freed_esd: float | None = None
    #: the branch node this fit landed on, or None when history is disabled
    node_id: str | None = None


class RivalComparison(Base):
    """The swap that settles an exchange, measured (WP-1063).

    Two fits, each freeing one member of the pair with the other
    held at its null.  **There is deliberately no ``decisive`` field.**  The
    numbers are the answer; whether a χ² ratio of 0.86 on 5332 points settles
    a question is the caller's judgement, and a report that made it for them
    would be the autopilot this package does not ship (the agent skill §1 —
    report and suggest inform, never drive).

    ``rivals`` is ordered: index 0 frees the finding's **held** candidate (the
    one the fit did *not* use), index 1 frees its fitted **partner**.
    ``chi2_ratio`` follows that order — ``rivals[0].chi2 / rivals[1].chi2`` —
    so a value below 1 says the parameter the fit held explains the pattern
    better than the one it refined.  Measured on real SRM 660c: 0.856
    (χ² 3.4890 freeing the displacement against 4.0752 freeing the zero), and
    the zero-only model biases *a* by +100 ppm.
    """

    rivals: list[RivalFit]
    chi2_ratio: float


#: which *kind* of abstention, for a consumer that branches (WP-1057).  One
#: alias, two users — :class:`FitReport` and its :class:`StageReport`
#: projection — because a second copy of a closed vocabulary is how the two
#: drift apart.
AbstentionKind = Literal["immature", "unreadable"]

#: active suggestions carried per trajectory rung.  A cap, not a filter: what
#: it drops is counted in ``n_actions_omitted``, because a silent cap reads as
#: "that was everything".  Five is above every count measured on the WP-1052
#: episode states (max 4 active) and on real 11-BM data (2).
TRAJECTORY_MAX_ACTIONS = 5


class StageReport(Base):
    """The report at one stage boundary, projected for delivery (WP-1058).

    :class:`FitReport` is what a *consumer that reads one state* needs; this is
    what a consumer reading **five** needs, and the difference is not detail —
    it is payload.  Measured at WP-1058 on the WP-1053 episode fixtures and
    real 11-BM data, a full FitReport serialized to 26–40 kB, so a five-stage
    trajectory of them was 130–190 kB against the 26 kB single report it
    accompanies, at 0.9–2.6 kB a rung for this projection (+26 % on that
    report).  Re-measured 2026-08-19 on the 4200-channel synthetic LaB₆
    fixture the gap is wider still: the full report is 111 kB — 89 kB of it
    the WP-1072 geometry table, which no rung carries — against 0.6–0.8 kB a
    rung, 3.5 kB for the whole five-rung trajectory, ~3 % of the report it
    ships beside.  It carries the numbers
    the agent skill §4 judges a fit on, the report's summary, and the active suggestions themselves.

    Three things it deliberately does **not** do.  It does not re-type an
    action: ``actions`` holds :class:`SuggestedAction` verbatim, so there is
    one authority for what a suggestion is and the trajectory cannot describe
    one differently from the final report.  It does not carry curves, regions
    or per-region attribution — those are the *evidence* for statements the
    summary and the actions already make, and a rung is a pointer to a state
    worth asking about, not a substitute for asking.  And it does not drop
    anything silently: the two counts say what the cap and the strategy veto
    removed.

    ``actions`` is **active only**.  A vetoed suggestion at a stage boundary is
    the plan's own next stage answering it — the least informative thing a
    trajectory can repeat five times — while ``n_actions_vetoed`` still says
    how many there were.
    """

    #: the stage whose *end* this describes, by name (``StageResult.name``)
    stage: str
    rwp: float
    gof: float
    #: the FitReport's own summary, verbatim
    summary: str = ""
    abstained_reason: str | None = None
    abstained_kind: AbstentionKind | None = None
    #: active suggestions, ranked as the report ranked them, capped at
    #: :data:`TRAJECTORY_MAX_ACTIONS`
    actions: list[SuggestedAction] = Field(default_factory=list)
    #: active suggestions past the cap (0 whenever nothing was dropped)
    n_actions_omitted: int = 0
    #: suggestions the strategy veto marked inactive — what the plan you are
    #: running already covers
    n_actions_vetoed: int = 0
    #: how many of the report's residual peaks lie above the calculated curve,
    #: and how many below.  Counts, not positions, which
    #: :attr:`FitReport.residual_peaks` lists.  ``None`` on a report stored
    #: before thresholds 1.37, which counted other rows
    n_positive_residual_peaks: int | None = None
    n_negative_residual_peaks: int | None = None
    #: ``lebail_gap.ratio`` — structural-vs-profile triage (None outside
    #: Rietveld mode, absent for cause)
    lebail_gap_ratio: float | None = None
    #: ``lebail_gap.settled`` — ``False`` where that ratio's partition stopped
    #: at its cap.  Writer: :meth:`FitReport.for_stage`.
    lebail_gap_settled: bool | None = None
    #: the two background numbers (WP-1055), and only those two: the
    #: too-stiff detector and the too-flexible one.  The Rwp /
    #: Rwp-background-subtracted pair is deliberately absent — measured, every
    #: background-dominated pattern crosses any useful threshold on it,
    #: converged ones included, so per rung it would be a sentence on every
    #: lab fit.  It is published unconditionally on the final FitReport, where
    #: a consumer reads it beside the raw Rwp it qualifies.
    off_region_chi2_reduced: float | None = None
    worst_absorption: float | None = None
    worst_absorption_path: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _open_without_removed_kinds(cls, value: Any) -> Any:
        if isinstance(value, dict):
            # counts of the peaks away from a tick, and of the troughs at one:
            # neither says how many peaks there were
            value = {k: v for k, v in value.items()
                     if k not in ("n_unmatched_obs", "n_unmatched_calc")}
        return _drop_removed_kinds(value, "actions")


#: How many of its own esds a moment must be before the report calls it
#: supported (WP-1327).  Three, and the choice is measured rather than
#: conventional: on the Cr₂WO₆ tutorial data the shipped acceptance protocol
#: (``tests/test_acceptance_magnetic.py``) gives |m|/σ = 0.07 at 150 K, above
#: the ordering temperature, and 35 at 4 K (an earlier stage list: 0.17 and
#: 44), so anything from about 1 to 10 separates them with room on both
#: sides, and 3 sits inside that range.  rietx's esds
#: are Bérar-Lelann-inflated, which makes this test *conservative* — the
#: factor is reported as ``Statistics.esd_inflation`` for a reader who wants
#: to divide it back out.
MOMENT_SUPPORT_SIGMA = 3.0

#: The rise of the data χ², in units of the fit's own χ²_red·f², above which a
#: mixed-occupancy position's moment is supported (issue #1692, the #1725
#: review's card 3, ruled 2026-12-10): holding the position's moment at zero and
#: refitting everything else must raise χ² by more than this
#: (:func:`rietx.report.magnetic.position_supported`).  ``MOMENT_SUPPORT_SIGMA``
#: squared, the likelihood-ratio statistic at the 3σ the esd ratio stands for.
#: **Not an exact 3σ point**: on the boundary |M| = 0 the null is a χ̄²
#: mixture (Self & Liang, 1987, J. Am. Statist. Assoc. 82, 605, Cases 4-5),
#: whose weights depend on the position's moment DOFs and on what else the
#: fit frees.  Calibrated on synthetic development data only: two co-sited
#: atoms on one position (Fe³⁺/Cr³⁺ on a P 1 cell, and four MAGNDATA k = 0
#: structures read by rietx), truth 0 above 9 on 0 of 1 585 and 1 of 600
#: fits (2026-12-09, a measurement outside rietx), and 3 of 400 fits with
#: truth 0 above 9 on a position whose moment interferes with other moments
#: held non-collinear (the audit row's measurement).  Every one of these
#: figures is for a true moment of zero.  How often a real moment is missed
#: was measured on one family only: 85 of 100 fits supported at 0.5 μ_B over
#: 8-130° 2θ, and none when only satellites below 35° 2θ are in range (the
#: audit row has the detail).  Self & Liang's § 4 reads such a
#: null by its largest component (χ²ₙ, n the position's DOFs), a dissent named
#: here.
COSITED_SUPPORT_DELTA_CHI2 = MOMENT_SUPPORT_SIGMA ** 2

#: |rho| above which two magnetic sites' modulus DOFs (``moment.dof0``) are
#: read as a powder-degenerate pair (Q4/Q5 follow-up to WP-1327) rather than
#: two independently measured moduli.  0.95 is Prince's "worthwhile"
#: correlation bar (*Mathematical Techniques* 3rd ed. ch. 8, already quoted
#: beside :class:`~rietx.schemas.results.SoftMode`) — at or above it the two
#: parameters are, for practical purposes, one direction of the least-squares
#: problem, which is exactly ``isotropy.determinable_amplitudes``'s pre-fit
#: SVD-rank deficiency read off the *actual fitted* covariance instead: a
#: rank of 1 where 2 amplitudes were free is |rho| -> 1 between them, not a
#: separate criterion.
MOMENT_PAIR_RHO_MIN = 0.95


class MomentEvidence(Base):
    """What the fit measured of one site's magnetic moment (WP-1327).

    ``magnitude`` is the refined modulus DOF — the parameter that carries the
    esd, which is read from ``RefinementResult.parameters`` at
    ``phases.i.atoms.j.moment.dof0`` rather than duplicated here (WP-1076: one
    writer per number).  ``magnitude_from_components`` is |m| recomputed from
    the crystal-axis components with the magCIF *cosine* metric; the two agree
    to roundoff when the conversion is right and disagree by up to 41 % on a
    hexagonal cell when someone reaches for the Euclidean norm, which is why
    both are here.  One disagreement is not an error: the frame is frozen per
    stage, so the modulus is |m| in the metric of the cell the last stage
    *started* from, and ``magnitude_from_components`` is |m| at the fitted
    cell.  Where that stage moved a cell angle they differ to first order in
    the move — 3.1768 against 3.1771 μ_B for the 0.01° a cumulative plan's
    last stage moved β on a monoclinic fixture, 2.996 against 3.061 for a 2°
    move made inside the moment stage itself (issue #598).

    ``unmeasured_directions`` names the DOFs the powder average could not
    determine — ``"polar"``, ``"azimuth"`` — and they are *held*, so they carry
    no esd at all.  Where the flat rotation was a combination of the two
    angles (a uniaxial powder on axes whose frame pole is not the unique axis,
    issue #599) the fit turned the moment about that axis before holding the
    azimuth, and ``note`` names the axis and the angle to it.

    ``supported`` is the WP's null test, and it is a **ratio, not a floor**.
    Measured on the Cr₂WO₆ tutorial data (GSAS-II *Magnetic-II*, HB-2A):
    refined against the 150 K pattern, above the ordering temperature, the
    modulus need not go to zero — the shipped acceptance protocol
    (``tests/test_acceptance_magnetic.py``) leaves it at 0.067 μ_B with an esd
    of 1.02, fifteen times larger, while the same stages from the tutorial's
    own starting structure drive it to the floor with an esd three orders of
    magnitude above it.  An absolute floor calls the first supported; the
    honest reading of both is that the moment is not distinguishable from
    none, and the number that says so is |m|/σ.  So ``supported`` is False whenever the modulus is below
    :data:`~rietx.schemas.structure.MOMENT_FLOOR_MU_B` **or** below
    :data:`MOMENT_SUPPORT_SIGMA` times its own esd.  At 4 K the same protocol
    gives 2.12 ± 0.06 — a ratio of 35 — and the answer flips.  With no esd
    there is no ratio to take, and ``supported`` is ``None``.
    """

    phase: str
    atom: str
    #: the magnetic form-factor key, e.g. ``"Cr3+"`` — not ``Atom.species``
    ion: str
    #: The dot-path of the **modulus** DOF this row is about —
    #: ``phases.i.atoms.j.moment.dof0``.  ``phase`` and ``atom`` are *labels*,
    #: chosen for a reader, and two phases may legitimately carry the same
    #: atom label; the path is the key, and it is the one thing a caller needs
    #: to reach the same number in ``RefinementResult.parameters`` or to seed
    #: it on the next pattern of a series (WP-1329's carry rule).  Empty only
    #: on a row built before this field existed.
    path: str = ""
    magnitude: float
    #: the modulus's esd, **copied** from ``RefinementResult.parameters`` and
    #: never recomputed here; ``None`` when the block did not refine.  It is
    #: carried because ``supported`` is a ratio and the reader needs both
    #: halves of it, and it is Bérar-Lelann-inflated like every other esd this
    #: package quotes (``Statistics.esd_inflation`` divides the factor back
    #: out).
    magnitude_esd: float | None = None
    magnitude_from_components: float = 0.0
    crystalaxis: list[float]
    #: the dipole approximation in force for this ion, named
    approximation: str
    #: every direction DOF the site symmetry leaves free, in DOF order
    free_directions: list[str] = Field(default_factory=list)
    #: those of them the powder average does not determine
    unmeasured_directions: list[str] = Field(default_factory=list)
    #: paths of the other ``MomentEvidence`` rows this modulus is powder-
    #: degenerate with (Q5) -- empty for an ordinary, separately determined
    #: row.  ``magnitude``/``magnitude_esd`` above stay this row's own refined
    #: DOF and its esd (still what a magCIF writes per atom); the number the
    #: powder actually measures for the pair is :attr:`paired_magnitude`.
    paired_with: list[str] = Field(default_factory=list)
    #: the powder-determinable combination this row belongs to when
    #: :attr:`paired_with` is non-empty: the quadrature sum sqrt(Sigma m^2)
    #: over the paired rows, with its esd propagated from their *measured*
    #: covariance (``rho x sigma_i x sigma_j``, not the independent
    #: approximation) -- ``MOMENT_PAIR_DEGENERATE`` names this pair.  ``None``
    #: for an ordinary row.
    paired_magnitude: float | None = None
    paired_magnitude_esd: float | None = None
    #: paths of the other ``MomentEvidence`` rows whose atoms share this
    #: atom's position (a mixed-occupancy site, frozen at compile:
    #: ``MagneticSites.cosited``) -- empty for an atom alone on its position.
    #: Each modulus of such a group is not separately determined: the powder
    #: measures the moment per position (issue #1692).  A co-sited row is
    #: never also a :attr:`paired_with` row, the quadrature sum being the
    #: wrong invariant for atoms on one position.
    cosited_with: list[str] = Field(default_factory=list)
    #: the moment per position the powder measures where :attr:`cosited_with`
    #: is non-empty, |Σ occ_j·m_j| over the group, the form factors taken at
    #: Q → 0 (unequal ones leave a weak Q-dependence the combination does not
    #: carry), with its esd propagated through the fit's own covariance of
    #: every modulus, angle and occupancy in the group except the angles
    #: :attr:`cosited_esd_excludes` names.  The esd is ``None``
    #: where that covariance was not in hand, or a modulus of the group has
    #: none; the magnitude is ``None`` for an atom alone on its position.
    cosited_magnitude: float | None = None
    cosited_magnitude_esd: float | None = None
    #: the dot-paths of the group's moment angles that
    #: :attr:`cosited_magnitude_esd` leaves out, read at their fitted values:
    #: those the covariance left out at a symmetry-fixed direction
    #: (``MOMENT_ANGLE_STATIONARY``, issue #1692).  Empty where no angle of the
    #: group was left out, where the esd is ``None``, and for a lone atom.
    cosited_esd_excludes: list[str] = Field(default_factory=list)
    #: the statistic a co-sited row's :attr:`supported` is read on: how far the
    #: data χ² rises when the position's moment is held at zero and everything
    #: else the fit freed is refitted (from a fresh copy of the fitted model,
    #: two starts), in units of the fit's χ²_red·f², measured from the fit's
    #: own χ².  Negative where that refit found a lower χ² than the fit.
    #: ``None`` for an atom alone on its position, and where the refit was not
    #: run (a reopened result, a fit the package runs for itself, a group the
    #: refit cannot pin, which :attr:`note` names).
    cosited_delta_chi2_zero: float | None = None
    #: the null test: ``True`` or ``False`` where the modulus carries an esd
    #: to test against, ``None`` where it does not (stated and held, or left
    #: out of the covariance as unmeasured) — "not tested", which a defaulted
    #: ``True`` used to read as an answer.  On a co-sited row
    #: (:attr:`cosited_with`) it is the **position's** verdict, read on
    #: :attr:`cosited_delta_chi2_zero` and never on an esd (``None`` where no
    #: zero-moment refit gave one), never this atom's own modulus's (issue
    #: #1692, :func:`rietx.report.magnetic.position_supported`)
    supported: bool | None = None
    note: str = ""


# ----------------------------------------------------------------------
class FitReport(Base):
    """All three layers.  Layer 1/2 fields stay empty when not computed.

    Attributes
    ----------
    thresholds_version
        The version of the thresholds behind the report. Two reports compare only
        where it is the same.
    rwp
        The fit's weighted profile R factor, as a fraction.
    gof
        The fit's goodness of fit.
    regions
        The stretches of 2θ that hold the most misfit. Empty on a time-of-flight
        bank.
    n_regions_total
        How many such stretches there were before the list was cut.
    residual_peaks
        The peaks of the difference curve, above and below it, largest first. Empty
        on a time-of-flight bank.
    tof_regions
        The same as ``regions`` for a time-of-flight bank, in µs. Empty on a 2θ
        scan, and on a report made from the result alone.
    tof_residual_peaks
        The same as ``residual_peaks`` for a time-of-flight bank, in µs. Empty on a
        2θ scan.
    satellites
        For each phase, whether the unexplained peaks fit a propagation vector.
        Empty on a time-of-flight bank, and on a report made from the result alone.
    magnetic
        For each magnetic atom, how well its moment is measured. Empty where no
        phase has a moment, on X-ray data, and on a report made from the result
        alone.
    lebail_gap
        How far Rwp falls when the intensities are free, which tells a wrong
        structure from wrong positions or widths. ``None`` on a Le Bail or Pawley
        fit, on a time-of-flight bank, and on a report made from the result alone.
    background
        Whether the background is too flexible or too stiff for the data. ``None``
        where the result has no background curve.
    identifiability
        What decides how far to trust the esds: correlated residuals and correlated
        parameters. ``None`` where the result has no fitted points.
    summary
        The report in sentences, one a line. Read it first.
    attribution
        For each region, the errors in position, width or intensity that would
        explain its misfit. Empty on a time-of-flight bank, and on a report made
        from the result alone.
    trends
        How the errors in position, width and intensity change across the pattern,
        and what could cause each. Empty where ``layer1_available`` is ``False``.
    texture
        For each phase, whether its intensities show preferred orientation. Empty
        outside a Rietveld fit, on a time-of-flight bank, and on a report made from
        the result alone.
    strain
        For each phase, whether its peak widths depend on direction in the crystal.
        Empty where ``texture`` is.
    restraints
        How far each soft restraint ended from its target. ``None`` where the fit
        had none.
    geometry
        Bond lengths and angles with their esds. It passes no judgement on them.
        ``None`` where the result has none.
    microstructure
        For each phase, the domain size and microstrain its widths imply.
    layer1_available
        ``True`` where the fit is good enough for its misfit to be traced to causes.
    abstained_reason
        Why the misfit was not traced to causes. ``None`` where it was, and on a 2θ
        scan's report made from the result alone. A time-of-flight bank always
        gives a reason.
    abstained_kind
        ``immature`` means Rwp is still too high, so correct the model or its
        starting values first. ``unreadable`` means there is real misfit that cannot
        be read reliably. ``None`` in every other case.
    suggested_actions
        What to try next, the one that answers the most misfit first. An
        action whose ``vetoed_by`` is set is not worth applying, and that field says
        why. Empty where ``layer1_available`` is ``False``.
    """

    thresholds_version: str = THRESHOLDS_VERSION

    # -- Layer 0
    rwp: float
    gof: float
    regions: list[Region] = Field(default_factory=list)
    n_regions_total: int = 0
    #: every peak of the difference curve, above and below, largest first
    #: (:class:`ResidualPeak`).  A report stored before thresholds 1.37 opens
    #: with the rows its ``unmatched`` held, which left out the peaks within
    #: 0.08° of a tick and the troughs away from one
    residual_peaks: list[ResidualPeak] = Field(default_factory=list)
    #: Layer 0 on a time-of-flight bank (#1978): the regions and the
    #: residual peaks in µs, since ``regions`` and ``residual_peaks`` name
    #: their positions in degrees and stay empty on a bank.  Both are empty
    #: on every angular report.  The regions are cut around the lines the
    #: compiled model drew (``Refinement.report()`` passes it), so a bank
    #: report built from the result alone has none and says so in
    #: ``abstained_reason``.  It lists the residual peaks (#2584).
    #: ``n_regions_total`` counts the regions of whichever list is filled.
    tof_regions: list[TOFRegion] = Field(default_factory=list)
    tof_residual_peaks: list[TOFResidualPeak] = Field(default_factory=list)
    #: the satellite arm (WP-1326): per phase, whether the unexplained
    #: intensity indexes as satellites of an enumerated candidate set of
    #: propagation vectors.  Empty when no compiled model was supplied — the
    #: arm needs the cell, the symmetry and the radiation — which is absence
    #: for cause and never "no candidate scored".
    satellites: list[SatelliteEvidence] = Field(default_factory=list)
    #: the moment arm (WP-1327): one row per magnetic site, with the magnitude
    #: the fit measured, the dipole approximation in force, the direction the
    #: powder average could not determine, and whether the modulus is above
    #: its floor at all.  Empty when no compiled model was supplied, when no
    #: phase declares a moment, or on an X-ray pattern — absence for cause
    #: in all three, never "no moment was found".
    magnetic: list[MomentEvidence] = Field(default_factory=list)
    #: structural-vs-profile triage (Layer-0 in trustworthiness, though it
    #: needs the compiled model to run).  Absent for cause: None when the fit
    #: is already Le Bail/Pawley (the mode *is* an intensity-free description,
    #: so there is no intensity model to triage) and on model-free reports.
    lebail_gap: LeBailGap | None = None
    #: what the background is doing to the numbers above (WP-1055) — the two
    #: failure modes nothing else in the report can show.  Absent for cause:
    #: None when the result carries no background curve (a pre-v0.2 result,
    #: or an evaluate-only view built without one), never as "the background
    #: is fine".
    background: BackgroundEvidence | None = None
    #: the esd-qualifying statistics quoted beside each other, the δR plot's
    #: two numbers, and the parameter-space evidence carried from fit time
    #: (WP-1056).  Absent for cause: None when the result has no fitted
    #: channels to read residuals from — its carrier-derived fields are
    #: individually None when the fit did not measure them.
    identifiability: IdentifiabilityEvidence | None = None
    summary: str = ""

    # -- Layer 1
    attribution: list[RegionAttribution] = Field(default_factory=list)
    trends: list[TrendAnalysis] = Field(default_factory=list)
    #: per-phase March-Dollase texture diagnostic; populated whenever the
    #: compiled model is supplied, independent of the maturity gate (texture is
    #: a common *cause* of an immature fit, so it must still be reported)
    texture: list[TextureAnalysis] = Field(default_factory=list)
    #: per-phase Stephens anisotropic-strain diagnostic; populated on the same
    #: terms as ``texture`` and for the same reason — a directional width error
    #: no model accounts for is a common cause of an immature fit, so it must
    #: still be reported when Layer 1 abstains
    strain: list[StrainAnalysis] = Field(default_factory=list)
    #: soft-restraint summary (bond/angle/value deviations, pooled restraint χ²),
    #: carried through from the result whenever restraints were declared; a
    #: deviation ≫ σ here is a restraint fighting the data
    restraints: RestraintReport | None = None
    #: bonding geometry with esds through the full covariance (WP-1072),
    #: carried through from the result whenever a Rietveld fit produced one.
    #: Evidence, never a verdict: McCusker §11's "chemical sense of the
    #: structural model" is the reader's judgement, and nothing here scores it
    geometry: GeometryTable | None = None
    #: per-phase coherent domain size and microstrain with esds (WP-1131),
    #: carried through from the result.  Model-free like ``geometry`` — a
    #: width is a width whether or not the fit is mature enough to linearise —
    #: so it speaks on the abstention branch too
    microstructure: list[PhaseMicrostructure] = Field(default_factory=list)
    layer1_available: bool = False
    #: set when the global maturity gate refused Layer 1 (the report abstains)
    abstained_reason: str | None = None
    #: which *kind* of abstention (WP-1057), for a consumer that branches:
    #: ``"immature"`` — the Rwp arm, fix the model/starting values first;
    #: ``"unreadable"`` — real misfit the local gates refuse to read.  Which
    #: gate each region failed is on ``attribution[i].gate_failures`` beside
    #: its ``r2``: many failing the validity radius go with a wrong cell or a
    #: gross zero or displacement, and many failing only the Gram condition at
    #: a high ``r2`` with peaks too broad to tell the corrections apart, which
    #: is not evidence that the model is wrong.  None whenever Layer 1 spoke.
    abstained_kind: AbstentionKind | None = None

    # -- Layer 2
    suggested_actions: list[SuggestedAction] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _open_without_removed_kinds(cls, value: Any) -> Any:
        if isinstance(value, dict):
            # 1.14 and earlier: where one channel held over 5 % of χ²
            value = {k: v for k, v in value.items()
                     if k != "cumulative_chi2_breakpoints"}
        return _residual_peaks_from_unmatched(
            _drop_removed_kinds(value, "suggested_actions"))

    def __str__(self) -> str:
        """The report as a person scans it: the agreement, ``summary`` one
        sentence a line, then each active suggestion (WP-1985).  ``repr``
        keeps every field."""
        lines = [f"FitReport: Rwp {self.rwp:.4f}, GoF {self.gof:.2f}"]
        lines += [f"  {line}" for line in self.summary.splitlines()]
        lines += [f"  suggestion: {a.kind}"
                  for a in self.suggested_actions if a.active]
        return "\n".join(lines)

    def action(self, kind: str) -> SuggestedAction:
        for a in self.suggested_actions:
            if a.kind == kind:
                return a
        raise KeyError(kind)

    def for_stage(self, stage: str, *,
                  max_actions: int = TRAJECTORY_MAX_ACTIONS) -> StageReport:
        """Project this report onto one trajectory rung (WP-1058).

        A projection computed *from* the report, never beside it — the
        :meth:`~rietx.schemas.indexing.IndexingResult.evidence` pattern one
        contract over — so the rung and the report it came from cannot
        disagree about what the fit said at that state.  The two peak counts
        are ``None`` on a report stored before thresholds 1.37, whose rows
        another rule chose.
        """
        active = [a for a in self.suggested_actions if a.active]
        bg = self.background
        heights = [p.height_over_sigma
                   for p in [*self.residual_peaks, *self.tof_residual_peaks]]
        every = tuple(map(int, self.thresholds_version.split("."))) >= (1, 37)
        return StageReport(
            stage=stage,
            rwp=self.rwp,
            gof=self.gof,
            summary=self.summary,
            abstained_reason=self.abstained_reason,
            abstained_kind=self.abstained_kind,
            actions=active[:max_actions],
            n_actions_omitted=max(0, len(active) - max_actions),
            n_actions_vetoed=len(self.suggested_actions) - len(active),
            n_positive_residual_peaks=(
                sum(h > 0 for h in heights) if every else None),
            n_negative_residual_peaks=(
                sum(h < 0 for h in heights) if every else None),
            lebail_gap_ratio=None if self.lebail_gap is None
            else self.lebail_gap.ratio,
            lebail_gap_settled=None if self.lebail_gap is None
            else self.lebail_gap.settled,
            off_region_chi2_reduced=None if bg is None
            else bg.off_region_chi2_reduced,
            worst_absorption=None if bg is None else bg.worst_absorption,
            worst_absorption_path=None if bg is None
            else bg.worst_absorption_path,
        )
