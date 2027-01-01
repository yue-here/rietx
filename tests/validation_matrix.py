"""The validation matrix: what every acceptance assertion is referenced to.

Data plus the renderer that turns it into ``docs/VALIDATION.md``; the
assertions live next door in ``tests/test_validation_matrix.py``, which keeps
this file honest and asserts the committed doc matches its regeneration — so
the doc cannot drift the way a hand-maintained table does.  Regenerate with

    .venv/bin/python -m tests.validation_matrix

(the same convention the backend goldens use).

The reason this exists is that a tolerance is meaningless without its
reference value.  ``abs(a - 4.156780) < 2e-4`` and ``abs(Δa) < 1e-9`` look
like the same kind of statement and are not: the first is a certified value
with a stated uncertainty the fit does not reach and does not claim to, the
second is two of our own fits that must agree to floating-point.  Sorting
every bar in the tree by its reference value is what turns a pile of numbers
into a claim about what this package has been shown to do.

**Judge a correction by what it changed, never by Δ Rwp.**  That is the v0.5
milestone's method result, and it is why the vocabulary below has
``characterisation`` and ``prediction`` in it.  Of that milestone's eight
corrections, two provably cannot move Rwp, one moves it the *wrong way* when
it is right, and the two largest accuracy wins are invisible in it.  A matrix
whose columns were agreement indices would score the milestone as having
delivered nothing.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: The closed tier vocabulary: what a bar can be referenced to.  Adding a tier
#: is a deliberate act — the guard rejects any row naming something not here,
#: which is what stops the next suite from inventing an eighth kind of
#: reference in a docstring nobody re-reads.
TIERS: dict[str, str] = {
    "identity": (
        "Referenced to floating-point arithmetic, not to any physical "
        "quantity.  Two runs that must agree because the difference between "
        "them is provably an exact reparameterisation, a value that must be "
        "exactly what it was held at, or a sum that must close.  Bars are "
        "1e-12 to 1e-6 and the measured margin is expected to sit orders "
        "inside — an identity row whose margin creeps toward its bar is a "
        "bug report, not a passing test."
    ),
    "certificate": (
        "Referenced to a certified value **with its stated uncertainty**, "
        "certified for the specimen the pattern measured.  Another "
        "specimen's certified value is a reference value for drift and "
        "claims no accuracy (WP-2308, 2026-12-08).  A row in this tier must "
        "say whether it asserts at certificate grade or is "
        "systematics-limited, because on lab data most are the latter: SRM "
        "660c's cell lands +24 ppm from NIST's value for its own "
        "certification measurement, outside the k=2 band of 19 ppm, a "
        "characterised aberration that no widened band should be allowed to "
        "hide."
    ),
    "cross_code": (
        "Referenced to another code's converged result, **with its protocol "
        "adopted** — the same refined set, the same held parameters, the "
        "same excluded regions, and a channel count checked to match before "
        "any number is compared.  A cross-code figure computed over "
        "different channels with a different free set is not a comparison "
        "(v0.2 learned this the expensive way on fluorapatite: a plausible "
        "guessed protocol gave Rwp 16 % and +390 ppm; the mirrored one gave "
        "9.73 % and +116 ppm in that version)."
    ),
    "spread": (
        "Referenced to a published inter-laboratory spread — what "
        "practitioners actually achieve on this specimen — and never to "
        "sigma.  The QPA weight-fraction esds are 0.1-0.7 wt %, several times "
        "below the measured errors, so a sigma-referenced bar "
        "would fail every participant in the round robin including the ones "
        "who got the right answer."
    ),
    "own_result": (
        "Referenced to this package's own other result under a fixed "
        "protocol — the chained fit against the independent one, the "
        "Rietveld cell against the Le Bail cell.  Not truth, but far tighter "
        "than any external tolerance: two runs differing only in starting "
        "values should agree well inside the physics."
    ),
    "characterisation": (
        "Asserts no accuracy at all.  Either the *shape* of a known "
        "systematic (that a cell offset is uniform across axes, hence a "
        "d-scale convention and not a structural error), or that a model is "
        "**inadmissible** — an Rwp improvement both statistical tests bless "
        "and a physics guard rejects.  This tier is how a measured failure "
        "gets recorded as a result instead of being tuned away."
    ),
    "prediction": (
        "A parameter-free prediction written down **before** the "
        "measurement, then checked.  What it is checked against decides what "
        "it shows, and each row names that kind (`reference_kind`, WP-2010): "
        "against an independent measurement it validates, as the dispersion "
        "prediction does against the round robin's weighed compositions "
        "(predicted RMS 0.83 wt %, measured 0.69, 0.62 on 1.9.0); against the "
        "package's own arithmetic, its own earlier result or another code it "
        "verifies, however exact the agreement.  The capillary correction's "
        "ΔB = c(µR)·λ²/2 predicted 0.016875 Å² and the refits moved every "
        "Biso by 0.01687, which shows the code computes the reparameterisation "
        "it claims and says nothing about the specimen."
    ),
    "ceiling": (
        "**Not a tier.**  A regression bar — `status == 'converged'`, "
        "`rwp < 0.20`, `gof < 2.0` — that carries no accuracy claim and is "
        "loose on purpose.  Labelled explicitly so it can never be read as "
        "validation.  Every acceptance test has these; only the rows whose "
        "*only* tier is `ceiling` are claiming nothing else."
    ),
}

#: Tiers that make a claim about accuracy or physics; ``ceiling`` alone does
#: not, and a row that carries only it must say so rather than look like an
#: anchor.
CLAIM_TIERS = tuple(t for t in TIERS if t != "ceiling")

#: What a ``prediction`` row is checked against (WP-2010; DESIGN.md § Rules,
#: 2).  Only the first validates; the other three verify.
REFERENCE_KINDS: dict[str, str] = {
    "independent_measurement": (
        "a measurement that did not come from a refinement: a certified "
        "value, a weighed composition, a composition from another probe"),
    "own_arithmetic": (
        "the package's own equation or statistic, such as an exact "
        "reparameterisation or a collinearity it computes"),
    "own_result": (
        "another result of this package: a solo fit, or a table a "
        "milestone of it measured"),
    "another_code": "another program's converged result on the same data",
}

#: The tiers whose reference value is an independent measurement whatever
#: the row (a ``prediction`` row validates only by :data:`REFERENCE_KINDS`).
VALIDATING_TIERS = ("certificate", "spread")

#: DESIGN.md § Rules, 2: a dataset is unused, sealed or development data.
DATASET_STATES = ("unused", "sealed", "development")


def validates(claim: Claim) -> bool:
    """Whether a row compares a result with an independent measurement.

    The rule of 2026-10-27 (DESIGN.md § Rules, 2), applied to the tiers
    rather than by hand: ``certificate`` and ``spread`` validate, and
    ``prediction`` validates only where its ``reference_kind`` is
    ``independent_measurement``.  Everything else verifies or, for
    ``characterisation``, does neither.
    """
    if any(t in VALIDATING_TIERS for t in claim.tiers):
        return True
    return ("prediction" in claim.tiers
            and claim.reference_kind == "independent_measurement")


def verifies(claim: Claim) -> bool:
    """Whether a row checks the code against a reference value of its own kind."""
    if any(t in ("identity", "own_result", "cross_code") for t in claim.tiers):
        return True
    return "prediction" in claim.tiers and not validates(claim)


@dataclass(frozen=True)
class Dataset:
    """A measured pattern and what it is allowed to anchor.

    ``role`` is load-bearing rather than descriptive.  ``consistency`` marks a
    dataset whose agreement with its own standard is **circular**: 11-BM
    calibrated its wavelength against SRM 660a LaB₆, so a refined LaB₆ cell
    from that file reproduces the certificate by construction.  The guard
    refuses to let a ``consistency`` dataset carry a ``certificate`` row.
    """

    path: str
    description: str
    role: str  # "absolute" | "cross_code" | "consistency" | "characterisation"
    #: DESIGN.md § Rules, 2's three states, one of :data:`DATASET_STATES`.
    #: Every dataset in the tree has been run by the people who change the
    #: package, so each is development data: an independent measurement it
    #: carries calibrates as much as it validates, and the record says so.
    #: The sealed families are outside the tree (yue-here/rietx#1052).  No
    #: default: a new dataset states its state, or it would read as
    #: development data because nothing said otherwise
    state: str
    #: ``path`` is a key of ``tests/local_data.DATASETS``: data with no stated
    #: licence, fetched to the local data root and never committed
    local: bool = False


DATASETS: dict[str, Dataset] = {
    "srm660c": Dataset(
        "nist_srm660c_100a.cif",
        "NIST SRM 660c LaB6, lab Cu Ka doublet + graphite analyzer; the "
        "certification measurement itself",
        "absolute",
        state="development"),
    "srm676a": Dataset(
        "qarr/corundum.prn",
        "The IUCr CPD round robin's pure corundum pattern, lab Cu Ka.  It is "
        "not SRM 676a (tests/data/README.md), and NIST publishes no 676a "
        "pattern, so a comparison with the 676a certified cell measures drift "
        "against another specimen and claims no accuracy (WP-2308)",
        "characterisation",
        state="development"),
    "lab6_cbn": Dataset(
        "11BM_LaB6_cBN_mg2044.xye",
        "APS 11-BM synchrotron NIST SRM 660b LaB6 + cubic BN two-phase "
        "mixture, lambda = 0.413680 A from the .prm; propagated esds from "
        "twelve analyser crystals. No weighed composition exists, so every "
        "row referenced to it is cross-code",
        "cross_code",
        state="development"),
    "si640c": Dataset(
        "11BM_Si640c.xy",
        "APS 11-BM synchrotron NIST SRM 640c silicon, run 4918 (Feb 2010), the "
        "beamline's provided standard scan; lambda seeded at the header's "
        "stated 0.412359 A and refined against the held certificate cell.  "
        "Real propagated esds (twelve analysers).  The refined wavelength is "
        "cross-code against XND 1.42; the held cell is the NIST certificate",
        "cross_code",
        state="development"),
    "nac": Dataset(
        "11BM_NAC.fxye",
        "APS 11-BM synchrotron Na2Ca3Al2F14 with a CaF2 impurity, "
        "lambda = 0.4139090 A from the .prm",
        "characterisation",
        state="development"),
    "fap": Dataset(
        "FAP.XRA",
        "GSAS-II LabData tutorial fluorapatite; FAP.EXP is GSAS's converged "
        "fit and supplies both the reference values and the protocol",
        "cross_code",
        state="development"),
    "powderline_lab6": Dataset(
        "powderline/example_LaB6/input.json",
        "NSLS-II 28-ID-1 SRM 660c LaB6, lambda = 0.1665 A, as a PowderLine "
        "recipe with the SRM cell HELD -- an instrument-profile calibration, "
        "so there is no cell to compare and the reference is the profile "
        "GSAS-II and TOPAS each drew",
        "cross_code",
        state="development"),
    "powderline_drx33": Dataset(
        "powderline/example_DRX_33/input.json",
        "NSLS-II 28-ID-1 disordered-rocksalt cathode + Li4MgWO6, two phases, "
        "as a PowderLine recipe.  The only dataset here with TWO committed "
        "reference engines, and they disagree by 2668 ppm on the cubic cell",
        "cross_code",
        state="development"),
    "hl2": Dataset(
        "hl2_peaks.txt",
        "74 peaks from a genuinely UNIDENTIFIED laboratory pattern -- our own "
        "derived product from datalab-org/guillemot's MIT examples, carried "
        "with attribution; the compound is unknown and stays unknown",
        "characterisation",
        state="development"),
    "qarr": Dataset(
        "qarr",
        "IUCr CPD QPA round-robin patterns (samples 1a-1h, 2, 4 and six pure "
        "phases), Cu Ka doublet, graphite diffracted-beam monochromator",
        "absolute",
        state="development"),
    "srm660a_capillary": Dataset(
        "11BM_LaB6_660a.fxye",
        "APS 11-BM SRM 660a LaB6 in the beamline's documented 0.81 mm Kapton "
        "bore; lambda was calibrated against this very standard",
        "consistency",
        state="development"),
    "ndruo_joint": Dataset(
        "mg090.fxye",
        "Nd2Ru2O7 pyrochlore, one specimen, two patterns: APS 11-BM "
        "synchrotron X-ray (lambda 0.4132950 A, 49 493 points) and NCNR BT-1 "
        "neutron through a Cu(311) monochromator (lambda 1.54040 A, 3 296 "
        "points).  The two patterns of the combined refinement in Gaultois "
        "et al., J. Phys.: Condens. Matter 25 (2013) 186004 "
        "(doi:10.1088/0953-8984/25/18/186004), whose stated method is to hold "
        "the X-ray wavelength and refine the neutron one -- the only "
        "one-specimen two-wavelength pair in the suite, hence the only "
        "dataset that can exercise a refinable wavelength at all",
        "cross_code",
        state="development"),
    "bethanechol": Dataset(
        "bethanechol_indexing.json",
        "Bergmann et al. (2004) Tables 5 and 6: ten sets of twenty 2theta "
        "positions for bethanechol chloride, the known P21/n cell, and every "
        "program's published score -- the only externally graded benchmark any "
        "feature in this package has",
        "cross_code",
        state="development"),
    "cr2wo6_hb2a": Dataset(
        "gsas2_hb2a_cr2wo6_4K.dat",
        "HFIR HB-2A constant-wavelength neutron (lambda 2.4067 A) Cr2WO6 at "
        "4 K, below its ordering temperature, and its 150 K partner "
        "gsas2_hb2a_cr2wo6_150K.dat, above it -- the GSAS-II Magnetic-II "
        "tutorial pair, vendored verbatim.  No certified moment exists, so "
        "every row referenced to it is characterisation: a moment the report "
        "supports below T_N and refuses above it",
        "characterisation",
        state="development"),
    "lamno3_bt1": Dataset(
        "gsas2_bt1_lamno3_50K.gsas",
        "NIST BT-1 constant-wavelength neutron (lambda 1.5403 A, Cu(311)) "
        "LaMnO3 at 50 K, below its ordering temperature, with the tutorial's "
        "own structure file -- the GSAS-II Magnetic-I tutorial, vendored "
        "verbatim.  k = 0, and two magnetic groups index every line.  The "
        "tutorial quotes no moment, so every row referenced to it is "
        "characterisation: which group the data prefers, and the shape of the "
        "moment it carries",
        "characterisation",
        state="development"),
    "srm1976a_plate": Dataset(
        "srm1976a_corundum_xpert.xy",
        "NIST SRM 1976a sintered corundum plate, lab Cu Ka on a "
        "Philips/PANalytical X'Pert with X'Celerator, 2013; a genuinely "
        "textured flat specimen, committed with its solved TOPAS refinement "
        "(PO_Spherical_Harmonics at order 4).  The certificate certifies "
        "relative intensities on another instrument, not this texture, so "
        "every row referenced to it is cross-code",
        "cross_code",
        state="development"),
    "pbso4_rr": Dataset(
        "gsas2_pbso4.gpx",
        "The IUCr CPD Rietveld round robin on PbSO4, Hill (1992) J. Appl. "
        "Cryst. 25, 589-610 (doi:10.1107/S0021889892003649): one ILL D1A "
        "neutron pattern (lambda 1.909 A as given to the participants) and one "
        "Cu Ka Bragg-Brentano pattern of one specimen, the two histograms of "
        "the vendored GSAS-II tutorial project, read through the gsas2_gpx "
        "pattern reader.  The only published inter-laboratory spread of "
        "Rietveld parameters: 23 participants' 18 X-ray and 20 neutron "
        "refinements with 11 programs, each parameter's range, weighted mean "
        "(over 16 and 17 of them) and sigma_ext "
        "(Tables 7-9, hill1992_pbso4_round_robin.json).  Every reference is "
        "other programs' answers to the same data, so it is cross-code",
        "cross_code",
        state="development"),
    "acridine_ix": Dataset(
        "cod_2242872.cif",
        "Acridine form IX, C13H9N, P2_1/n, Stephens, Schur, Lapidus & "
        "Bernstein (2019) Acta Cryst. E75, 489: synchrotron capillary data "
        "at lambda 0.699789 A deposited with the structure in one CC0 COD "
        "file.  A molecular crystal refined as one rigid body and as free "
        "atoms; no row asserts against the deposited coordinates, cell or "
        "esds, which are another model's answer under another protocol "
        "(docs/DESIGN.md Rule 2), so every row referenced to it is about the "
        "body machinery, not the structure's accuracy",
        "characterisation",
        state="development"),
    "ceria_rr": Dataset(
        "balzar/ceria-round-robin",
        "The IUCr CPD size-strain round robin on ceria, Balzar et al. (2004) J. "
        "Appl. Cryst. 37, 911-924 (doi:10.1107/S0021889804022551): one "
        "nanocrystalline specimen and one sharp standard, measured at Le Mans "
        "and Birmingham (Cu Ka), the ESRF and the NSLS (synchrotron), the ILL "
        "and NIST (constant-wavelength neutrons).  The paper certifies "
        "nothing: every size in it is an analysis of these same patterns, so "
        "no row validates.  Unused before WP-2306's first fits, which ran on "
        "an unmodified package and are the numbers recorded",
        "characterisation",
        state="development",
        local=True),
}


@dataclass(frozen=True)
class Claim:
    """One acceptance test and what it is entitled to claim."""

    module: str
    test: str
    dataset: str
    tiers: tuple[str, ...]
    claim: str
    #: what the bar is referenced to, in words.  Required unless the row's
    #: only tier is ``ceiling``.
    reference: str = ""
    #: frozen measured margin, so a row that quietly drifts toward its bar is
    #: visible in a diff even when the test still passes
    measured: str = ""
    #: how many independent starting points the quoted numbers survive.  1 is
    #: the honest default and is not a criticism; see START_DEPENDENCE below.
    starts: int = 1
    #: diagnostic codes the row asserts are present (or absent, "!" prefixed)
    diagnostics: tuple[str, ...] = field(default_factory=tuple)
    #: the features of :data:`rietx.features.FEATURES` the bar is *about*
    #: (WP-2010): the feature its tolerance was set to test, never every
    #: feature its fit happened to use, or every QPA row would validate the
    #: profile.  Empty for a protocol, reader, export or render row
    features: tuple[str, ...] = field(default_factory=tuple)
    #: what kind of value a ``prediction`` row is checked against, one of
    #: :data:`REFERENCE_KINDS`; required on every ``prediction`` row and
    #: empty on every other, since it is what decides whether the row
    #: verifies or validates (:func:`validates`)
    reference_kind: str = ""
    #: what the validation covers, in words: the phases, the instruments and
    #: the range the bar was met over (Oberkampf & Roy: a validation result is
    #: stated over a domain).  Required on every row that validates
    #: (:func:`validates`), empty on the rest
    domain: str = ""


CLAIMS: tuple[Claim, ...] = (
    # ---- SRM 660c + an injected holder doublet: WP-1103's design case ----
    Claim(
        "test_acceptance_extra_peaks", "test_declaring_the_intruder_recovers_the_clean_cell",
        "srm660c", ("own_result",),
        "declaring a sharp intruder that overlaps sample peaks recovers the "
        "cell the same data gives when the intruder is not there; ignoring it "
        "inflates the cell's reported esd about tenfold, and since WP-2002 "
        "moves the cell under a ppm, which no assertion orders",
        reference="the *clean* arm of this same fixture, refined by the same "
                  "protocol — not the NIST certificate, because what is being "
                  "measured is what an unmodelled overlapping line does to the "
                  "cell and its esd, and the protocol's own +24 ppm offset from "
                  "the certificate is common to every arm and cancels",
        measured="declare -0.1 ppm against the clean arm, ignore -0.4 ppm "
                 "(bar 20 ppm on declare); the ignore arm inflates the cell "
                 "esd 9.9x (2.14e-05 -> 2.11e-04 A) against a bar of 5x, and "
                 "Rwp 4.4x (0.0874 -> 0.3837).  An esd scales with the "
                 "misfit, so the inflation measures no bias (WP-2036). "
                 "The lines go in at the clean fit's ticks, which follow the "
                 "displacement since WP-1908, 0.039 deg higher than before; "
                 "1.9.0 read -0.2 and +6.3 ppm and 10.1x, before WP-2002's "
                 "width twin hold (#1113) moved the ignore arm's cell",
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_extra_peaks", "test_the_excluded_regions_alternative_is_quoted_and_never_gated",
        "srm660c", ("own_result", "ceiling"),
        "the excluded-regions alternative is reported beside the declared one, "
        "with its cell and the channels it costs, and neither arm is refused",
        reference="the same clean arm; the ceiling is that nothing anywhere "
                  "gates either choice, which is a property of the code rather "
                  "than of a number",
        measured="exclude +0.3 ppm for 256 of 5332 channels (4.8 %; 1.9.0 "
                 "read +0.2) — i.e. on "
                 "THIS fixture exclusion is as accurate as declaring, and the "
                 "case for declaring is the retained channels and the measured "
                 "intruder, not cell accuracy. A pattern with few reflections "
                 "is where that changes, and LaB6 is not one",
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_extra_peaks", "test_the_declared_holder_lines_come_back_where_they_were_put",
        "srm660c", ("own_result",),
        "the declared components recover the injected intruder's position, "
        "area and width, with esds",
        reference="the injected truth, which is known exactly because the "
                  "injection uses the package's own evaluator — so this row is "
                  "a self-consistency check on real data and never a claim "
                  "about a real holder",
        measured="centres within 0.005 deg of 37.4814 and 43.6593 (bar 0.05); "
                 "areas 125.7(37) and 123.5(19) against 120, 1.5 and 1.8 sigma "
                 "high, which is the on-reflection degeneracy being real.  "
                 "1.9.0 read areas 125.6(37) and 123.4(19)",
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_extra_peaks", "test_the_declared_peaks_are_ticks_and_not_background",
        "srm660c", ("identity", "ceiling"),
        "a declared peak's positions join result.ticks and its curve stays out "
        "of result.y_background",
        reference="the member contract's clause 2 (schemas/instrument.py): a "
                  "member's aggregate is declared data, and for a peak it is "
                  "the tick list, not the background",
        measured="4 ticks under the reserved key (two peaks x two emission "
                 "lines); across 3xFWHM of each centre the reported background "
                 "swings < 2 % of the peak standing on it",
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_extra_peaks", "test_the_arms_are_plotted_for_inspection",
        "srm660c", ("ceiling",),
        "every arm writes obs/calc/diff and per-intruder zooms for visual "
        "inspection",
        measured="12 PNGs to tests/output/; the ignore arm's residual carries "
                 "the whole injected doublet and the declare arm's is flat",
        features=("extra_components",),
    ),
    # ---- 11-BM LaB6 + cBN: identifiability decides, not Rwp -------------
    Claim(
        "test_acceptance_lab6_cbn", "test_the_protocol_matches_before_any_number_is_compared",
        "lab6_cbn", ("identity", "ceiling"),
        "Rexp reproduces TOPAS's, which is what shows both codes fitted the "
        "same channels under the same weights before any model is compared",
        reference="Rexp depends only on the data, its esds and the free "
                  "parameter count, so agreement is a protocol check and not "
                  "a model one; TOPAS records 0.0529264 over start_X 5.1",
        measured="Rexp 0.0529335 against TOPAS's 0.0529264, 1.3e-4 relative "
                 "(P = 26 free here, the Gaussian triple held since WP-1930; "
                 "Rexp moves with the parameter count and nothing else); "
                 "44895 of the file's 49496 channels fitted",
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_file_esds_are_used_rather_than_poisson",
        "lab6_cbn", ("identity", "ceiling"),
        "read_pattern uses the file's propagated esd column rather than "
        "falling back to sqrt(I)",
        reference="11-BM sums twelve analyser crystals, so column 3 is a "
                  "propagated esd; the package's weighting invariant says the "
                  "file's column wins wherever there is one",
        measured="data.sig() equals column 3 exactly; the ratio to sqrt(I) is "
                 "0.94 over the fitted range and 1.45 below 2.5 deg (0.98 is "
                 "the whole-file median), i.e. angle-dependent in a way "
                 "Poisson cannot be",
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_cbn_cell_agrees_with_topas_to_better_than_50_ppm",
        "lab6_cbn", ("cross_code", "ceiling"),
        "the second phase's cell, measured against the standard's held "
        "certificate value and the beamline wavelength",
        reference="TOPAS's two models give 3.616463 and 3.616466 A, 0.8 ppm "
                  "apart; the 50 ppm band is cross-code consistency with "
                  "headroom, the same status as the FAP suite's 300 ppm, and "
                  "is NOT a truth claim about cBN's lattice parameter",
        measured="a = 3.616521(17) A, +17 ppm from TOPAS (16.8 on 1.9.0 and "
                 "on 1.10.0; this row read +16 before)",
        features=("lattice_metric",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_one_free_coordinate_agrees",
        "lab6_cbn", ("cross_code", "ceiling"),
        "LaB6's boron x, the only free positional parameter in either phase "
        "and therefore the whole structural content of the fit",
        reference="TOPAS refines it to 0.19890; the 2e-3 band is tighter than "
                  "this fit's own esd of 2.3e-3",
        measured="x = 0.19836 (shared-broadening plan), 5.4e-4 from TOPAS; "
                 "1.9.0 read 0.19839 and 5.1e-4, before WP-2002's closing "
                 "stage (#1085)",
        features=("atomic_coordinates",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_rwp_is_worse_than_topas_and_the_reason_is_the_peak_shape",
        "lab6_cbn", ("characterisation", "ceiling"),
        "rietx has no PVII, and on this instrument that costs about a factor "
        "two in Rwp -- recorded as a characterised deficit rather than "
        "asserted away",
        reference="TOPAS fits PVII_Peak_Type with six free shape parameters; "
                  "rietx offers TCHZ and a true Voigt. The band is one-sided "
                  "and loose on purpose: it catches a regression, it does not "
                  "certify the profile",
        measured="Rwp 0.1686 against TOPAS's 0.0810 (0.1687 on 1.9.0); 88 % "
                 "of chi2 sits in "
                 "the 11 % of channels where the calculated Bragg part is "
                 "more than half the total, mean delta/sigma +1.10 -- a shape "
                 "deficit at the peak tops, not a background or scale one",
        features=("instrument_profile",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_qpa_agrees_with_topas_within_its_own_esd",
        "lab6_cbn", ("cross_code", "ceiling"),
        "two-phase QPA on a synchrotron pattern with the standard's cell "
        "held, referenced to TOPAS's own two-model interval",
        reference="TOPAS's two shipped models of this pattern give LaB6 "
                  "17.907 and 17.950 wt %, so the reference is an interval "
                  "0.043 wt % wide, not a number; no weighed composition "
                  "exists and none is claimed",
        measured="LaB6 17.787 +- 0.319 wt %, 0.120 outside the interval, "
                 "i.e. 0.38 of its own esd; 1.9.0 read 17.791, 0.116 and 0.36",
        features=("qpa",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_lowest_rwp_is_the_worst_answer",
        "lab6_cbn", ("characterisation", "ceiling"),
        "freeing per-phase Lorentzian broadening alongside the instrument's "
        "lowers Rwp and moves the QPA several sigma away from TOPAS",
        reference="Lorentzian FWHMs add, so instrument X,Y and per-phase "
                  "lor_size/lor_strain are one quantity split three ways; the "
                  "expected signature is |rho| -> 1 and an Rwp that improves "
                  "while the partition degrades",
        measured="before WP-2002's width twin hold, rho = -1.000 "
                 "(phases.0.lor_strain ~ instrument.profile.y); with X and Y "
                 "held, Rwp 0.1377 against 0.1686 identifiable and LaB6 "
                 "16.779(194) against 17.787(319) wt % -- the better Rwp is "
                 "5.8 sigma outside TOPAS's interval; 1.9.0 read Rwp 0.1289 "
                 "and 16.850(192) wt %, 5.5 sigma",
        features=("qpa", "size_strain"),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_correlation_diagnostic_separates_the_two",
        "lab6_cbn", ("characterisation", "ceiling"),
        "neither HIGH_CORRELATION nor COVARIANCE_DIRECTION_DISCARDED fires on "
        "the identifiable fit, and on the plan that frees the phases' "
        "Lorentzian widths too the width twin hold takes X and Y and leaves "
        "no flat width (WP-2002)",
        reference="a flat direction is held where it is exact, and the "
                  "diagnostic channel stays silent on what the data determine",
        measured="0 findings on either plan, macOS arm64; X and Y held against "
                 "both phases' twins from size_strain on; before WP-2002 "
                 "COVARIANCE_DIRECTION_DISCARDED named all six widths on Linux "
                 "x86-64 (WP-1930)",
        features=("esds",),
    ),
    Claim(
        "test_acceptance_lab6_cbn",
        "test_the_twin_hold_leaves_no_flat_width_whatever_rounding_does",
        "lab6_cbn", ("characterisation", "ceiling"),
        "at the 1e-14 nudges to w's start where rounding once decided whether "
        "the two flat broadening directions were flagged, the width twin hold "
        "takes X and Y, no specimen width is flat, and each has a finite "
        "nonzero esd (WP-2002; WP-1930 before it)",
        reference="the Linux nightly from 0f30d584 on: no HIGH_CORRELATION on "
                  "this fit, reproduced on macOS arm64 by 1e-14 nudges to w's "
                  "start (six widths at an esd of 0)",
        measured="macOS arm64, k = 0, 1, 7 since WP-2002: the hold at every "
                 "nudge, cBN lor_strain 0.0354(35) (0.0008 is its esd before "
                 "the Berar-Lelann factor of 4.4), LaB6's widths and cBN's "
                 "lor_size on their 0 floor; before it, over k in {0, +-1, +-3, +-7, +-20, 50}, "
                 "HIGH_CORRELATION in all ten and esds of 8.9 to 3420",
        starts=10,
        diagnostics=("HIGH_CORRELATION", "COVARIANCE_DIRECTION_DISCARDED"),
        features=("esds",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_shared_fit_reaches_one_minimum_on_every_platform",
        "lab6_cbn", ("characterisation", "ceiling"),
        "the shared-broadening fit reaches one minimum whatever the "
        "platform's rounding, and its profile stage seeds nothing: refined "
        "in deg, profile.y leaves its floor on its own (WP-1938)",
        reference="issue #832: the same tree reached Rwp 0.18696 on Linux and "
                  "0.16478 on macOS. The 2 % band about the two-platform "
                  "measurement is the reporter's, and it fails at either old "
                  "minimum",
        measured="Rwp 0.168625, chi2_red 10.14803 on macOS arm64 since "
                 "WP-2002's closing stage (#1085); 1.9.0 read 0.168656 and "
                 "10.15182 on macOS arm64 and Linux x86-64, agreeing to 1e-12 "
                 "relative, and eight rounding-level changes to w's start on "
                 "one machine gave the same digits",
        features=("instrument_profile",),
    ),
    Claim(
        "test_acceptance_lab6_cbn", "test_the_fits_render",
        "lab6_cbn", ("ceiling",),
        "both fits draw obs/calc/diff panels for looking at",
        reference="existence, not a number -- a ceiling row",
        measured="four PNGs written to tests/output/, lab6_cbn_shared.png, "
                 "lab6_cbn_degenerate.png and a 5.1-12 deg zoom of each",
    ),
    # ---- SRM 660c: the absolute lab anchor -----------------------------
    Claim(
        "test_acceptance_srm660c", "test_srm660c_lab6_rietveld", "srm660c",
        ("certificate", "identity", "ceiling"),
        "the absolute lab cell anchor: a, the Berar-Lelann esd inflation, the "
        "held zero shift, the sample displacement and the Ka2 ratio",
        reference="NIST's cell recomputed for this dataset's 20.85 C block, "
                  "4.156780 A, under an explicitly interim +-2e-4 A band; the "
                  "certificate's own +-8e-5 A (k = 2, 19 ppm) at 22.5 C is NOT "
                  "claimed and the "
                  "residual is a characterised cotTheta/sin2Theta aberration "
                  "(divergence, tube tails, monochromator passband) fenced to "
                  "the v2 FPA work",
        measured="a = 4.156882(21) A, +24 ppm; Rwp 8.74 %, GoF 1.89; "
                 "zero_shift held at exactly 0.0; displacement -0.0790 mm vs "
                 "the CIF's -0.07877. The Gaussian width is real at all 60 "
                 "reflections. 1.9.0 read +25 ppm (24.6 against 24.5), Rwp "
                 "8.75 % and -0.0791 mm, before WP-2002's closing stage "
                 "(#1085). Before WP-1938 the width sat on its clamp at 12 "
                 "reflections, and the fit read 4.156895 A, +28 ppm, Rwp 8.67 %",
        features=("lattice_metric", "wavelength", "position_aberrations"),
        domain="one phase (LaB6), one laboratory instrument (Cu Ka doublet, graphite analyser), the cell at the certification measurement's 20.85 C; not the certificate's own 22.5 C band",
    ),
    Claim(
        "test_acceptance_srm660c",
        "test_srm660c_zero_apertures_report_names_axial_asymmetry",
        "srm660c", ("characterisation",),
        "with both axial apertures at 0 the report names the one-sided "
        "low-angle residual as axial asymmetry, and no impurity phase leads",
        reference="the shape of a known systematic: the certification data "
                  "carry axial divergence (the apertures refine to about "
                  "0.025 and 0.037 when declared), so the action must fire "
                  "and its rationale name the zero apertures; no accuracy "
                  "is asserted",
        measured="three gated regions below 40 deg read asymmetry +0.020 to "
                 "+0.025 at 7-9 esd; refine_axial_asymmetry 0.50 first "
                 "(WP-2054)",
    ),
    Claim(
        "test_acceptance_srm660c", "test_srm660c_extinction_does_no_harm",
        "srm660c", ("characterisation", "ceiling"),
        "primary extinction freed on a specimen that has none refines to "
        "zero and does not move the anchor",
        reference="the cell must return to its own unextinguished value "
                  "within the same 2e-4 A band; the extinction parameter "
                  "itself is one-sided (< 1e-2 from a 1e-3 seed)",
        measured="extinction exactly 0.0 from a 1e-3 seed; Rwp 0.0873248, "
                 "a 4.1568830; the warm-extend path agrees with the whole plan "
                 "to 1.6e-7 in Rwp and 1.7e-7 A in a, since the whole plan "
                 "now runs its closing stage after the extinction stage and "
                 "the warm-extended stage runs none (WP-2002, #1085); 1.9.0 "
                 "read Rwp 0.0875138, a 4.1568823, and agreement to 9e-11 "
                 "and 6e-10 A",
        features=("primary_extinction",),
    ),
    # ---- the Le Bail and Pawley cells on the same counts (WP-2072) ----
    # The NIST protocol less its Biso stage.  NIST certified the cell from
    # these counts with an FPA fit, so the rows compare this package's
    # extraction with that analysis of one dataset, not with an independent
    # specimen; the wavelengths are held on the Holzer scale and the zero at
    # 0, so lambda is not calibrated on this pattern.
    Claim(
        "test_acceptance_srm660c",
        "test_srm660c_lebail_pawley_cell_against_the_certificate",
        "srm660c", ("certificate", "own_result", "ceiling"),
        "the Le Bail and Pawley cells land in the same interim band as the "
        "Rietveld anchor, and agree with each other inside either fit's esd",
        reference="NIST's cell recomputed for this dataset's 20.85 C block, "
                  "4.156780 A, under the interim +-2e-4 A band (48 ppm).  "
                  "Systematics-limited, not certificate grade: the "
                  "certificate's +-8e-5 A (k = 2, 19 ppm) at 22.5 C is not "
                  "claimed, the remaining offset being the non-FPA profile's, "
                  "as on the Rietveld row; the 22.5 -> 20.85 C correction is "
                  "NIST's own and is not yet checked against Sirota et al. "
                  "(1998).  NIST certified the cell from these same counts, "
                  "so this compares the extraction with NIST's FPA analysis "
                  "of one dataset, not with another specimen; lambda is held "
                  "on the Holzer scale and the zero at 0, so lambda is not "
                  "calibrated on this pattern.  The two modes are held to "
                  "each other by the smaller of their two esds",
        measured="Pawley a = 4.156882(11) A, +1.02e-4 A = +24.6 ppm, Rwp "
                 "7.90 %; Le Bail 4.156890(11) A, +1.09e-4 A = +26.3 ppm, "
                 "Rwp 7.85 %; both outside the certificate's 19 ppm by 6 to "
                 "7 ppm, and 7.2e-6 A apart, 0.67 of the smaller esd.  Zero held "
                 "at 0.0, displacement -0.0793/-0.0799 mm against the CIF's "
                 "-0.07877.  [dev] venv, win32 x86-64",
        features=("lebail_pawley",),
        domain="one phase (LaB6), one laboratory instrument (Cu Ka doublet, "
               "graphite analyser), the Le Bail and Pawley cells at the "
               "certification measurement's 20.85 C, the counts NIST "
               "certified from; not the certificate's own 22.5 C band",
    ),
    Claim(
        "test_acceptance_srm660c", "test_srm660c_wavelength_arms_leave_the_band",
        "srm660c", ("identity",),
        "the band can fail: every emission line scaled by 1 +- 1e-4 moves "
        "the extracted cell by the same factor, Rwp unchanged, and both arms "
        "leave the band the true-lambda arm sits in",
        reference="d = lambda/(2 sin theta) with the zero held: lambda and "
                  "the cell are one product, so the scaled fit is an exact "
                  "reparameterisation of the unscaled one.  Pawley's bar on "
                  "the ratio is 1e-9 and on Rwp 1e-5 relative.  Le Bail's are "
                  "0.2 esd of the cell and 3e-4, since its iterated "
                  "intensities are path dependent",
        measured="Pawley +124.6 and -75.4 ppm, the ratio off the scale "
                 "factor by 2e-13 and Rwp by 1e-13; Le Bail +126.3 and "
                 "-73.7 ppm, ratio 6e-8 (0.02 esd), Rwp 4e-5.  [dev] venv, "
                 "win32 x86-64",
    ),
    # ---- SRM 676a's cell on another corundum: drift, no accuracy --------
    Claim(
        "test_acceptance_srm676a", "test_srm676a_corundum_cell_anchor",
        "srm676a", ("characterisation", "identity", "ceiling"),
        "a corundum cell's drift from SRM 676a's certified cell, c/a within "
        "100 ppm and the axes within 600 ppm, and the difference between them "
        "asserted to be a uniform d-scale systematic rather than a structural "
        "error",
        reference="NIST SRM 676a certificate a = 4.759355(80), "
                  "c = 12.99231(15) A (k = 2, 22.5 C), certified for another "
                  "specimen: this pattern is not 676a, so both bars are "
                  "regression bars and claim no accuracy (WP-2308; until "
                  "2026-12-08 the row was tiered `certificate`).  The "
                  "characterisation is the uniformity check |da - dc| < "
                  "1.5e-4, which stops an esd laundering a many-sigma "
                  "systematic",
        measured="c/a +29 ppm; absolute axes -314 / -284 ppm with |da - dc| "
                 "within 2.9e-5; Rwp 14.4 %, GoF 1.60 against a GoF floor of "
                 "1.5-1.9 for analytical-PSF lab fits (Cline 2015); 1.9.0 read "
                 "+30, -312 / -282 ppm, Rwp 14.6 % and GoF 1.63",
        features=("lattice_metric",),
    ),
    Claim(
        "test_acceptance_srm676a",
        "test_the_two_descriptions_of_the_r_lattice_refine_to_the_same_cell",
        "srm676a", ("identity", "own_result", "characterisation", "ceiling"),
        "that the two axis descriptions of corundum's R lattice are one "
        "lattice: the cell ties hold bitwise through a fit on rhombohedral "
        "axes, and the hexagonal image of that answer equals the "
        "independently-fitted hexagonal answer",
        reference="ITA's rhombohedral/hexagonal relations for an R lattice "
                  "(a_H = 2 a_R sin(alpha/2), c_H = a_R sqrt(3 + 6 cos alpha), "
                  "V_H = 3 V_R) as the identity bar, and this package's own "
                  "hexagonal-axes Le Bail fit of the same pattern from the "
                  "same physical starting lattice as the own_result bar.  "
                  "**No certificate claim**: the +-1e-3 band against SRM 676a "
                  "is a sanity check that the fit found the right lattice, "
                  "not a graded comparison — this is Le Bail with only w/u/v/"
                  "x/y and lor_size free, deliberately looser than the "
                  "Rietveld row above, which owns this specimen's comparison "
                  "with the certified cell.  Registered because WP-1036 made the RHOMBOHEDRAL "
                  "description representable at all; before it, c refined free "
                  "of a and all three angles were locked, so this row could "
                  "not have been written",
        measured="a = b = c and alpha = beta = gamma bitwise after the fit; "
                 "alpha walks 54.987 -> 55.287 from a 0.3 deg displacement "
                 "(certificate 55.287); the two descriptions agree to 1.9e-9 "
                 "(a) and 9.1e-9 (c) relative with Rwp equal to five decimals; "
                 "V_H = 3 V_R to 1e-9; against the certificate a -326 / "
                 "c -332 ppm, the same uniform d-scale systematic the Rietveld "
                 "row measures at -314 / -284; Rwp 0.144, GoF 1.61.  1.9.0 "
                 "read alpha 55.288, agreement 4.8e-10 and 4.9e-9, -328 / "
                 "-336 ppm, Rwp 0.147 and GoF 1.64",
        starts=2,
        features=("lattice_metric",),
    ),
    # ---- PowderLine: the only fixtures with TWO reference engines --------
    Claim(
        "test_acceptance_powderline", "test_drx_cells_land_inside_the_two_engines_envelope",
        "powderline_drx33", ("cross_code", "ceiling"),
        "both phases' cells land inside the interval the two reference "
        "engines bracket, widened by the FAP band at each end",
        reference="GSAS-II and TOPAS, both committed by upstream for this "
                  "specimen, and the bar is the SPAN they leave rather than "
                  "either of them: they differ by 2668 ppm on the cubic a "
                  "and 386-1770 ppm on the monoclinic phase's four free "
                  "parameters, so the WP's original +/-300 ppm against both "
                  "is arithmetically impossible.  +/-300 ppm of slack at "
                  "each end of the span is the FAP cross-code band applied "
                  "where it can mean something",
        measured="every free parameter inside the span with margin; the two "
                 "engines' own gap is 386-2668 ppm",
        features=("lattice_metric",),
    ),
    Claim(
        "test_acceptance_powderline",
        "test_drx_agrees_with_topas_far_more_closely_than_the_engines_agree",
        "powderline_drx33", ("cross_code", "characterisation"),
        "this package sits on TOPAS's side of the two engines' disagreement "
        "by an order of magnitude, which is the finding the envelope gate "
        "cannot state",
        reference="the two engines' own spread on the same five free cell "
                  "parameters.  A one-sided claim on purpose: it asserts "
                  "WHERE in the argument this answer falls, not that either "
                  "engine is right.  GSAS-II reports two SVD singularities "
                  "and 100 % Mustrain;mx/;i correlation on this recipe and "
                  "returns a negative crystallite size for phase 1, so "
                  "neither reference is truth here",
        measured="worst deviation from TOPAS 73 ppm (bar 200) against an "
                 "engine-to-engine gap of 2668 ppm (bar 1000); the ratio "
                 "asserted under a tenth; 96 ppm before WP-1925 put "
                 "dispersion on at 74.5 keV, 98 ppm on 1.9.0",
        features=("lattice_metric",),
    ),
    Claim(
        "test_acceptance_powderline",
        "test_drx_rwp_is_reported_beside_both_engines_and_gated_at_neither",
        "powderline_drx33", ("ceiling",),
        "Rwp is a regression ceiling and is reported beside both engines' "
        "own figures, which are READ from their committed files",
        reference="deliberately nothing: an Rwp comparison is never this "
                  "package's evidence, and the two references disagree by "
                  "3.5 percentage points on this specimen anyway.  The "
                  "assertion is a 0.15 ceiling plus a 0.01 band on TOPAS, "
                  "which is a sanity check and not an accuracy claim",
        measured="Rwp 7.291 % against TOPAS's 7.326 % and GSAS-II's 10.83 % "
                 "(7.328 % on 1.9.0)",
    ),
    Claim(
        "test_acceptance_powderline", "test_drx_phase_scales_are_the_same_answer_as_topas",
        "powderline_drx33", ("cross_code",),
        "the phase-scale RATIO agrees with TOPAS's, which is the quantity "
        "the recipe exists to produce and the only transferable one",
        reference="TOPAS's own refined scales for the same two phases.  The "
                  "absolute values are not comparable and are not compared: "
                  "each code normalises the scale its own way (GSAS-II "
                  "converges four orders from TOPAS on the LaB6 fixture), "
                  "which is why read_recipe re-seeds a recipe's scale rather "
                  "than carrying it.  20 % relative, sized to the ratio's "
                  "own dependence on the size/strain valley both engines "
                  "reported singular",
        measured="within the 20 % band; the two engines' size/strain answers "
                 "for the same specimen differ by six orders of magnitude",
        features=("qpa",),
    ),
    Claim(
        "test_acceptance_powderline", "test_lab6_cell_is_held_exactly_where_the_recipe_put_it",
        "powderline_lab6", ("identity",),
        "a cell the recipe holds comes back at exactly the value the recipe "
        "stated, matching both engines bit for bit",
        reference="the recipe's own 4.15682 A, which both reference engines "
                  "also report unchanged with esd 0.  1e-9 A, an identity "
                  "bar: a held parameter that moved would be a translation "
                  "bug, not a refinement result",
        measured="exact against both engines' unit_cell_report.csv",
    ),
    Claim(
        "test_acceptance_powderline", "test_lab6_drawn_peak_widths_match_the_reference_profile",
        "powderline_lab6", ("cross_code", "characterisation"),
        "the fitted profile's peak widths reproduce GSAS-II's own calculated "
        "profile, reflection by reflection, despite three stated model "
        "differences that make the width COEFFICIENTS incomparable",
        reference="the FWHM of GSAS-II's committed y_calc minus its y_bkg, "
                  "measured on the first ten reflections.  Widths rather "
                  "than U V W X Y Z because the reference model carries a "
                  "constant Lorentzian Z this package has not got, a "
                  "NEGATIVE Y whose gamma is clamped at a 0.001 centideg "
                  "floor on 26 of its 49 reflections, and GSAS-II's own "
                  "1 um / 1000 microstrain fill for the recipe's null "
                  "size/strain.  The bar is 5 %, sized above those three "
                  "rather than to the profile's own precision",
        measured="median 0.5 %, worst 1.0 % over ten reflections; 1.9.0 read "
                 "1.2 % and 2.3 %, before WP-2002's width twin hold and floor "
                 "removal (#1113)",
        features=("instrument_profile",),
    ),
    Claim(
        "test_acceptance_powderline", "test_lab6_rwp_is_reported_beside_both_engines",
        "powderline_lab6", ("ceiling",),
        "Rwp is a regression ceiling, reported beside both engines' figures "
        "read from their own committed files",
        reference="nothing, for the reason the DRX row gives; a 0.12 ceiling "
                  "and a 0.01 band on TOPAS, which shares neither Z nor the "
                  "negative-Y clamp with GSAS-II",
        measured="Rwp 8.439 % against TOPAS's 8.519 % and GSAS-II's 6.53 %; "
                 "1.9.0 read 8.801 %, before WP-2002's width twin hold and "
                 "floor removal (#1113)",
    ),
    Claim(
        "test_acceptance_powderline", "test_lab6_declares_the_three_model_differences_it_has",
        "powderline_lab6", ("characterisation",),
        "every place this fit differs from the reference engine's model is "
        "SAID at read time rather than absorbed silently",
        reference="no numeric bar: the assertion is that three diagnostic "
                  "codes fire.  This is the row that keeps the Rwp gap above "
                  "from being a mystery — a difference nobody declared is "
                  "indistinguishable from a bug",
        measured="RECIPE_FLAG_DROPPED, RECIPE_ENGINE_DEFAULT_DECLINED and "
                 "RECIPE_BACKGROUND_PEAK_DEGENERATE all present",
        diagnostics=("RECIPE_FLAG_DROPPED", "RECIPE_ENGINE_DEFAULT_DECLINED",
                     "RECIPE_BACKGROUND_PEAK_DEGENERATE"),
    ),
    Claim(
        "test_acceptance_powderline",
        "test_lab6_hump_is_the_degenerate_direction_both_engines_found",
        "powderline_lab6", ("characterisation",),
        "a background peak the recipe declares wider than its own fitted "
        "range is a degenerate direction, and this package reaches the same "
        "verdict both reference engines did",
        reference="the two engines' own answers for the same peak, from "
                  "opposite ends: GSAS-II let it run to 8.77e10 deg 2theta "
                  "at esd 0 (off the pattern, unmeasured) and TOPAS kept it "
                  "at 1.63 deg with an esd 188x its own value.  Here it "
                  "correlates with the low-order background at |rho| = 1 and "
                  "its stage spends its budget.  A measured failure recorded "
                  "as a result: the recipe is over-parameterised and no fit "
                  "of it can say otherwise",
        measured="HIGH_CORRELATION on the peak against the background, and "
                 "the last stage freeing it, the closing stage since WP-2002, "
                 "never meeting the solver's own convergence test: since "
                 "WP-1334 the slow-descent rule stops it at 123 evaluations "
                 "(STAGE_SLOW_DESCENT), the declared extra_components stage "
                 "spending its 400 (its StageResult.status); GSAS-II's own "
                 "committed position 8.77e10 with esd exactly 0",
        diagnostics=("HIGH_CORRELATION", "STAGE_SLOW_DESCENT"),
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_powderline", "test_the_written_tables_reproduce_the_answer_they_came_from",
        "powderline_drx33", ("identity",),
        "the four tables written back out carry the same answer the fit "
        "produced -- an Rwp recomputed from the written profile reproduces "
        "the result's own",
        reference="this fit's own numbers, so the bar is floating point: "
                  "1e-8 on a cell parameter and 1e-6 on an Rwp recomputed "
                  "from the file's y_obs, y_calc and y_weights columns.  A "
                  "writer that dropped or reordered a channel would fail it",
        measured="orders inside both bars",
    ),
    # ---- FAP: the one cross-code row ------------------------------------
    Claim(
        "test_acceptance_fap", "test_fap_lab_rietveld_matches_gsas", "fap",
        ("cross_code", "characterisation", "identity", "ceiling"),
        "agreement with GSAS-II's converged fit on the same channels under "
        "the same protocol, with the residual cell offset asserted to be a "
        "uniform d-scale convention difference",
        reference="GSAS's own FAP.EXP: Rwp 0.1005, Rp 0.0766, "
                  "a = 9.371724(36), c = 6.885867(37) A on 5750 channels "
                  "after its EXC 2 record.  Bars are rel=0.10 on the "
                  "R-factors and 300 ppm on the cell — a convention-aware "
                  "band, not 1e-4 A ground truth.  The esd window is "
                  "one-sided on purpose: ours carry Berar-Lelann inflation "
                  "and GSAS's do not",
        measured="Rwp 0.0928 vs 0.1005, Rp 0.0714 vs 0.0766, cell +84/+84 "
                 "ppm with the two agreeing inside 1e-4, at 6.3e-7 (the "
                 "uniformity claim); 1.9.0 read Rwp 0.0925, Rp 0.0712, "
                 "+83/+82 ppm and 2.8e-7, before WP-2002's closing stage "
                 "(#1085); channel count 5750 exactly (GU GV GW "
                 "read as a Gaussian variance, #735; before: Rwp 0.0970, "
                 "Rp 0.0774, cell +114/+112 ppm)",
        features=("lattice_metric", "atomic_coordinates"),
    ),
    Claim(
        "test_acceptance_fap",
        "test_fap_lorentzian_matches_gsas_lx_on_gsas_own_model",
        "fap", ("cross_code", "characterisation"),
        "the sample Lorentzian rietx refines against GSAS's own LX, with the "
        "two things GSAS's function 2 lacks (axial divergence, the preset's "
        "instrument X) removed, and with the held Gaussian read both as the "
        "variance the manual states and as the FWHM-squared it was once read as",
        reference="FAP.EXP's LX = 3.35183 centideg = 0.0335 deg, a fitted "
                  "output under held GU GV GW.  Bar rel=0.05 on the variance "
                  "reading; the old reading must miss by more than 25 %, and "
                  "the corrected one must have the lower Rwp",
        measured="lor_size 0.0323 (-3.6 %, Rwp 0.0958) with the variance "
                 "reading; 0.0495 (+48 %, Rwp 0.1096) with the old one; 1.9.0 "
                 "read 0.0326 (-2.7 %, Rwp 0.0953) and 0.0497 (Rwp 0.1090)",
        features=("instrument_profile",),
    ),
    Claim(
        "test_acceptance_fap", "test_tying_the_similar_atoms_bisos_buys_precision",
        "fap", ("own_result", "identity", "characterisation", "ceiling"),
        "a user constraint on three chemically equivalent sites reduces the "
        "parameter count and tightens the esd, without moving the values the "
        "free refinement measured",
        reference="the same protocol's own free fit on the same 5750 "
                  "channels, the only difference being the tie.  The esd bar "
                  "is referenced twice: to the best of the three free esds "
                  "(0.1078 A^2) and to their inverse-variance combination "
                  "(0.0769), which is what the constraint has to beat to have "
                  "recovered the information rather than merely divided by "
                  "root-N.  The identity half is that the three tied rows "
                  "carry the *same* value and esd to 1e-12, since they are "
                  "one parameter.  Rwp is deliberately not a reference value: it "
                  "moves by 0.05 % of itself, so no bar on it could "
                  "distinguish a good constraint from a bad one",
        measured="20 -> 18 free parameters, 287.5 -> 319.4 points per "
                 "parameter; B(O) 0.3469(1526) / 0.6005(1610) / 0.5137(1086) "
                 "free against 0.4985(763) tied, the three free values 0.99 / "
                 "0.63 / 0.14 of their own esds from the tied value (esds "
                 "with Berar-Lelann eqs (10)-(12), #674); the four untied "
                 "Biso sites move by < 0.5 sigma.  1.9.0 read 0.3647(1513) / "
                 "0.6016(1590) / 0.5377(1078) against 0.5150(754), 0.99 / "
                 "0.54 / 0.21",
        features=("displacement_parameters",),
    ),
    Claim(
        "test_acceptance_fap",
        "test_a_pawley_fit_past_the_bvls_cut_converges_every_stage",
        "fap", ("own_result", "ceiling"),
        "the default Pawley plan, whose block crosses lm.BVLS_MAX_COLUMNS, "
        "converges every stage under the default driver, and lands no "
        "higher than TRF does from the same start",
        reference="this package's own TRF fit on the same channels and plan: "
                  "Rwp 0.07826556-0.07992336 over five starts 1e-14 apart.  "
                  "The bar, Rwp < 0.0790, sits under BCCG's capped 0.0804 "
                  "and above LM's answer; convergence of every stage is the "
                  "ceiling half (WP-1953)",
        measured="Rwp 0.0786244 at the shipped start, every stage "
                 "converged, the closing stage included, 329 columns in the "
                 "final model (one start, macOS arm64).  1.9.0 read "
                 "0.0782443 at that start and 329 columns; on 2026-10-12 it "
                 "read 0.07824432 on all five starts, 343 columns at the "
                 "profile stage and 0.8 s idle (macOS arm64)",
        starts=5,
        features=("lebail_pawley",),
    ),
    Claim(
        "test_acceptance_fap", "test_the_readers_scale_start_is_answer_invariant",
        "fap", ("own_result",),
        "the phase-scale start the GSAS and GSAS-II readers seed (1e-3, the "
        "file's own scale being on another code's normalisation) does not "
        "move the answer: three orders of magnitude off either way, the "
        "protocol lands on the same parameters",
        reference="this package's own fit from the readers' 1e-3 start, on the "
                  "same channels and plan.  Bar: every parameter within 1e-3 "
                  "of its own esd, an answer-invariance bar rather than an "
                  "accuracy one (WP-2006 Ruling 20)",
        measured="4e-8 esd at worst from 1e-6 and from 1.0, and Rwp equal to "
                 "six figures; the default plan and seed_phase_scales' 1.5e-3 "
                 "start agree as closely (2026-12-12, macOS arm64)",
    ),
    Claim(
        "test_acceptance_fap",
        "test_the_file_states_a_wider_free_set_than_this_plan",
        "fap", ("cross_code", "identity"),
        "the free set this plan refines against the free set GSAS's own file "
        "states, with the difference named rather than implied",
        reference="FAP.EXP's own refine flags, read by rx.read_gsas_exp and "
                  "converted to rietx dot-paths through to_structure.  The "
                  "file states 28 variables in its REFN GDNFT record, and the "
                  "flags reconstruct that exactly: 2 cell + 12 coordinate DOFs "
                  "+ 7 Biso structural, plus 1 pattern scale, 3 background "
                  "terms and 3 profile terms.  This is an identity check "
                  "against a number the file states somewhere else, not a "
                  "tolerance",
        measured="this plan frees 20 parameters and GSAS freed 28.  It leaves "
                 "out the 12 coordinate DOFs, which no stage here turns on, "
                 "and frees four more: axial_sl, which GSAS held, and a "
                 "six-term Chebyshev where GSAS refined three terms of its "
                 "function 5.  Every other structural parameter the file "
                 "frees, this plan frees too.  Freeing the DOFs measured "
                 "2026-10-08: Rwp 0.092498 -> "
                 "0.092314, cell +82.5/+82.3 -> +82.3/+81.9 ppm, no "
                 "wall-clock change, still converged — so closing the gap is "
                 "nearly free and is a deliberate change with its own numbers "
                 "rather than a silent one",
    ),
    # ---- NAC: the synchrotron vertical slice ----------------------------
    Claim(
        "test_acceptance_nac", "test_nac_lebail_then_rietveld", "nac",
        ("own_result", "characterisation", "ceiling"),
        "Le Bail then two-phase Rietveld; the cell is checked much more "
        "tightly against our own Le Bail pass than against the literature, "
        "and the CaF2 impurity is found by the report rather than declared",
        reference="literature a = 10.2496-10.2506 A (high-accuracy powder) "
                  "and 10.257(1) (Courbion & Ferey 1988) under a 2e-3 A band "
                  "that allows for the beamline wavelength calibration; the "
                  "Rietveld-vs-Le Bail agreement is held to 5e-4 A",
        measured="a = 10.251216(39) A, Rwp 9.3 %; CaF2 lands at 5.4646 A; "
                 "1.9.0 read the esd as 40",
        features=("lattice_metric", "lebail_pawley"),
    ),
    Claim(
        "test_acceptance_nac",
        "test_nac_extinction_on_the_main_phase_is_bounded_and_unbiasing",
        "nac", ("identity", "characterisation", "ceiling"),
        "extinction freed only on the well-determined phase stays bounded "
        "and does not bias the cell; the impurity's stays exactly zero",
        reference="the correction's own size (min E > 0.8, i.e. at most ~12 % "
                  "on the strongest line) and the unextinguished cell.  The "
                  "impurity extinction is exact-zero because it is never "
                  "freed — freeing it was measured to run away to E ~ 0.31",
        measured="min E > 0.8 on the main phase; phases[1].extinction == 0.0 "
                 "exactly",
        features=("primary_extinction",),
    ),
    Claim(
        "test_acceptance_nac", "test_nac_termination_view_golden_shape", "nac",
        ("ceiling",),
        "Refinement.summary()'s shape (WP-1302: sections, labels, ordering) "
        "survives untouched when only a number moves — no accuracy claim, a "
        "text-shape regression bar only, referenced to a masked golden file",
        measured="37 lines (summary(deliverable='qpa') on the two-phase "
                 "Rietveld fit), against a golden file of 39 that this tree "
                 "fails: the diagnostics header now counts levels and an info "
                 "finding prints on one line (WP-2037 owns it); str(result) "
                 "alone is 14.  1.9.0 read 29 and 12, matching its golden",
    ),
    # ---- IUCr QPA round robin: the participant-spread rows ---------------
    Claim(
        "test_acceptance_qpa_roundrobin", "test_read_prn_two_column_ascii",
        "qarr", ("identity",),
        "the two-column .prn reader contract: grid, step, no esd column",
        reference="the files themselves — 7251 points from 5 to 150 deg at "
                  "0.02 deg, to 1 microdeg because cpd-1e truncates its "
                  "ordinates to seven characters; sigma is None so the "
                  "Poisson fallback is what weights these fits",
        measured="exact",
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_sample1_fractions_within_participant_spread", "qarr",
        ("spread", "identity", "ceiling"),
        "weight fractions on the eight sample-1 mixtures, and the closure of "
        "the fraction sum",
        reference="the weighed composition is truth; the tolerance is the "
                  "published participant spread (Madsen 2001 Fig. 2), 6.0 "
                  "wt % for majors and 2.0 for traces below 5 wt %.  Never "
                  "sigma(W): those esds are 0.1-0.7 wt %, several times "
                  "below the measured errors",
        measured="worst 5.10 wt % (1f zincite), traces <= 1.3, RMS 2.30; "
                 "closure exact to 1e-6.  1.9.0 read 4.92, 1.1 and 2.19; "
                 "WP-2002's closing stage (#1085) took them to 5.08 and 2.26 "
                 "and its width twin hold (#1113) to 5.10 and 2.30",
        features=("qpa",),
        domain="the eight sample-1 mixtures (corundum, zincite and fluorite, 1a-1h), one laboratory instrument (Cu Ka doublet, graphite monochromator); phase weight fractions only, to the published participant spread, not to the weighing uncertainty",
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_the_gaussian_widths_that_trade_with_w_have_no_esd", "qarr",
        ("identity",),
        "W and the six Gaussian specimen widths print no esd where all seven "
        "are refined, and the Lorentzian sizes beside them keep theirs (#2715)",
        reference="1/cos^2 = 1 + tan^2, so W - d, every gauss_size + d and "
                  "every gauss_strain - d leave Gamma_G^2 the same at every "
                  "angle, and a parameter that is not estimable has no "
                  "standard error (Searle 1971, p. 169).  Arithmetic of the "
                  "width formula: no width is compared with a measurement",
        measured="exact, all seven absent on all eight mixtures; before, one "
                 "shared esd of 634 (1a), 106, 77, 0.034, 0.052, 0.034, 0.073 "
                 "and 1360 deg^2 (1h), Windows x64",
        diagnostics=("COVARIANCE_DIRECTION_DISCARDED",),
        features=("esds",),
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_sample1_ponkcs_calibrated_on_1e_measures_every_mixture", "qarr",
        ("spread", "identity"),
        "weight fractions on the eight sample-1 mixtures with corundum as a "
        "phase of no known structure (PONKCS): extracted by Pawley on 1e, "
        "its cell mass calibrated there against zincite, dispersion on",
        reference="the weighed composition is truth; the tolerance is the "
                  "published participant spread (Madsen 2001 Fig. 2), 6.0 "
                  "wt % for majors and 2.0 for traces, the all-Rietveld row's "
                  "bands.  Scarlett & Madsen (2006) Fig. 4 puts TOPAS's hkl "
                  "phase within about 0.35 wt %; reported, not asserted.  "
                  "Fluorite against zincite is printed beside TOPAS, "
                  "KoalaRiet and SR5 (Madsen 2001 Table 1), with no bar",
        measured="ZM 781.6 +- 14.2 (table scale, 62 reflections); bias RMS "
                 "0.37 wt %, worst 0.78 (1h fluorite); corundum -0.27 to "
                 "+0.66, inside 0.35 on four of eight.  The same protocol "
                 "all-Rietveld: RMS 0.69, worst 1.37.  Fluorite/zincite over "
                 "the weighed ratio 1.014-1.047 on 1d-1h (2026-12-22, "
                 "Windows x64, numpy), beside TOPAS 0.999 (1e), KoalaRiet "
                 "1.004-1.011 and SR5 0.978-0.998",
        features=("qpa",),
        domain="the eight sample-1 mixtures (corundum, zincite and fluorite, 1a-1h), one laboratory instrument (Cu Ka doublet, graphite monochromator), one calibration mixture (1e) and one standard (zincite); weight fractions to the participant spread",
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_sample1_bias_has_the_dispersion_shape", "qarr",
        ("characterisation",),
        "the sample-1 residual bias is not noise: its sign is fixed per "
        "phase and its shape is the one neglected anomalous scattering "
        "predicts",
        reference="the per-phase Bragg-power ratios from f' at Cu Ka "
                  "(1.0542 corundum / 0.8441 zincite / 1.0728 fluorite), "
                  "which set the signs; WP-0502 separately excluded surface "
                  "roughness as the competing explanation, which is what "
                  "makes the attribution single-valued",
        measured="zincite mean < -1.0, corundum mean > +0.5, fluorite "
                 "|mean| < 2.0 wt %",
        features=("anomalous_dispersion", "qpa"),
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_a_supported_trace_phase_is_never_held", "qarr",
        ("identity",),
        "a phase the data *can* see is refined exactly as before the "
        "unsupported-phase hold existed (WP-1301)",
        reference="cpd-1c is 1.36 wt % fluorite by weighing — a trace phase "
                  "that is genuinely there: "
                  "windowing every phase rather than only the invisible ones "
                  "cost that fit its iteration budget and 2.7 wt % of its "
                  "corundum. A hold is stronger than a window, so the same "
                  "restriction has to hold, and it is asserted on the record "
                  "rather than on the outcome",
        measured="no phase path held and none released across all nine "
                 "stages, the closing stage included, and no "
                 "PHASE_UNCONSTRAINED; from sample_broadening on the width "
                 "twin hold holds U, X and Y, which the test excludes "
                 "(WP-2002; 1.9.0 ran eight stages and held nothing); the "
                 "fractions are the row above's",
        diagnostics=("!PHASE_UNCONSTRAINED",),
        features=("qpa",),
    ),
    Claim(
        "test_acceptance_qpa_roundrobin", "test_sample2_brucite_march_dollase",
        "qarr", ("spread", "characterisation", "identity", "ceiling"),
        "platy brucite is detected as preferred orientation rather than "
        "absorbed into the fractions",
        reference="participant spread again on the fractions; the March "
                  "coefficient is judged as physics (r < 1 means platy, and "
                  "0.4 < r < 0.9 is far enough from the r = 1 identity to be "
                  "a detection rather than a fitted nothing)",
        measured="r ~ 0.67; worst fraction 3.0 wt % (zincite); H Biso held "
                 "at exactly 2.5; 1.9.0 read 2.8 wt %",
        features=("march_dollase", "qpa"),
        domain="the sample-2 mixture (corundum, zincite, fluorite and brucite), one laboratory instrument; phase weight fractions to the participant spread, with brucite's March-Dollase axis refined",
    ),
    Claim(
        "test_acceptance_qpa_roundrobin", "test_sample2_brucite_spherical_harmonics",
        "qarr", ("spread", "characterisation", "identity"),
        "the spherical-harmonics texture carries brucite's platy habit as well "
        "as March-Dollase does, at orders 4 and 6 (WP-1960)",
        reference="participant spread on the fractions, the bar March-Dollase "
                  "meets on the same protocol; C2,0 is judged as physics "
                  "(positive is platy with psi = 0 on a reflection plate, and "
                  "five esd from the C = 0 identity is a detection)",
        measured="worst fraction 3.71 wt % at order 4, 2.91 at order 6, "
                 "against March-Dollase's 3.01; C2,0 1.40(4) and 1.39(5); "
                 "J 1.45 and 1.46; min P 0.47 and 0.39.  Measured by WP-1960 "
                 "before WP-2002: 3.41, 2.71 and 2.80; the closing stage "
                 "(#1085) and the width twin hold (#1113) each moved them",
        features=("spherical_harmonics_texture", "qpa"),
        domain="the sample-2 mixture (corundum, zincite, fluorite and brucite), one laboratory instrument; phase weight fractions at spherical-harmonics orders 4 and 6, to the participant spread",
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_sample4_microabsorption_characterised_not_hidden", "qarr",
        ("characterisation", "ceiling"),
        "the round robin's designed Brindley-defeating sample fails in the "
        "documented direction, the muR fence fires, and the correction moves "
        "two of three phases the right way",
        reference="**no accuracy band is claimed** — this specimen is meant "
                  "to defeat the correction.  What is asserted is the sign "
                  "and rough size of each error, that BRINDLEY_OUTSIDE_REGIME "
                  "names magnetite, and that tau < 1 < tau holds across the "
                  "absorption contrast.  Zircon is deliberately NOT asserted "
                  "to improve (measured -9.1 to -9.3)",
        measured="corundum +24, magnetite -15, zircon -9 wt %",
        diagnostics=("BRINDLEY_OUTSIDE_REGIME",),
        features=("qpa",),
    ),
    Claim(
        "test_acceptance_qpa_roundrobin",
        "test_flank_lobes_name_their_peak",
        "qarr", ("characterisation",),
        "on each of the eight weighed three-phase mixtures, every residual "
        "peak above the curve, over 0.08° from any tick and within 0.5° of a "
        "strong reflection, says it sits "
        "unresolved on a drawn peak (ResidualPeak.flank)",
        reference="**no accuracy band is claimed**.  The reference is the "
                  "weighing: each mixture holds exactly the three modelled "
                  "phases, so no such peak is a foreign line.  0.5° and a "
                  "strong line's tenth of the tallest are the test's own "
                  "scope, set by the lobes WP-1977 measured at 0.15-0.38°",
        measured="2-6 rows a mixture on a drawn flank, 0.7-1.2 FWHM below "
                 "the line, none near a strong line off one",
    ),
    # ---- dispersion: the pre-registered prediction -----------------------
    Claim(
        "test_acceptance_dispersion",
        "test_sample1_fractions_beat_the_dispersion_free_fit", "qarr",
        ("prediction", "spread", "identity", "ceiling"),
        "with f' and f'' applied, every sample-1 mixture meets a tolerance "
        "the dispersion-free fit could not",
        reference="the weighed composition at 2.5 wt %, tightened from the "
                  "participant spread's 6.0/2.0 — the tightening IS the "
                  "claim, and it was written down before the refits",
        measured="worst 1.37 wt % (was 5.13); 1.20 on 1.9.0, before "
                 "WP-2002's closing stage (#1085, 1.34) and width twin hold "
                 "(#1113)",
        features=("anomalous_dispersion", "qpa"),
        reference_kind="independent_measurement",
        domain="the eight sample-1 mixtures (corundum, zincite and fluorite, 1a-1h), one laboratory instrument (Cu Ka doublet, graphite monochromator); phase weight fractions only, to 2.5 wt %, with anomalous dispersion on",
    ),
    Claim(
        "test_acceptance_dispersion",
        "test_the_microabsorption_shape_was_mostly_dispersion", "qarr",
        ("prediction", "own_result"),
        "the signed bias v0.3 attributed to microabsorption collapses when "
        "dispersion is applied — a v0.3 conclusion re-derived, not merely a "
        "number improved",
        reference="the frozen V03_ERRORS table (the eight measured signed "
                  "wt % errors from milestones/v0.3.md), phase by phase.  The "
                  "prediction was parameter-free and beat itself: predicted "
                  "RMS 0.83, measured 0.69 (0.62 on 1.9.0)",
        measured="RMS 2.26 -> 0.69 wt % (0.62 on 1.9.0, before WP-2002's "
                 "closing stage and width twin hold); zincite's -1 wt % mean "
                 "bias goes to |mean| < 1.0 (-0.63)",
        features=("anomalous_dispersion",),
        reference_kind="own_result",
    ),
    Claim(
        "test_acceptance_dispersion", "test_zincite_cell_does_not_move",
        "qarr", ("own_result",),
        "dispersion is an intensity correction and must not move a "
        "non-centrosymmetric structure's cell",
        reference="the same fit with the block off; 0.1 of the cell's esd on "
                  "a and c, the suite's start-invariance bar, since WP-2002's "
                  "width twin hold (1e-5 A before, an identity bar): the hold "
                  "keeps the X/Y split the QPA plan's instrument stage lands "
                  "on, and dispersion moves that split",
        measured="a 9.3e-6 and c 1.5e-5 A apart (0.04 of c's esd of "
                 "3.7e-4 A); 1.9.0 read 2.7e-7 and 8.5e-7 A",
        features=("anomalous_dispersion",),
    ),
    Claim(
        "test_acceptance_dispersion",
        "test_zincite_oxygen_adp_becomes_physical", "qarr",
        ("characterisation",),
        "the sharpest single dispersion result: B(O) comes off its floor "
        "once Zn's missing f' stops being absorbed by a displacement "
        "parameter, while Rwp barely moves",
        reference="physical plausibility, not a measured value — B(O) below "
                  "0.1 A^2 is a parameter pinned on a bound, and 0.2-1.2 is "
                  "the range an oxide oxygen actually occupies.  Rwp is "
                  "asserted only one-sided, because this is exactly a case "
                  "where the fit statistic does not see the fix",
        measured="B(O) 0.018 -> 0.432 A^2; 0.047 -> 0.456 on 1.9.0, before "
                 "WP-2002's closing stage (#1085) and width twin hold (#1113)",
        features=("anomalous_dispersion",),
    ),
    Claim(
        "test_acceptance_dispersion",
        "test_srm660c_lattice_parameter_is_untouched", "srm660c",
        ("identity",),
        "the absolute anchor survives the flip: a does not move when "
        "dispersion is applied",
        reference="the dispersion-off baseline, at 2e-6 A — well inside the "
                  "21e-6 A esd, so the anchor is safe either way",
        measured="a = 4.156882 A both ways",
        features=("anomalous_dispersion",),
    ),
    Claim(
        "test_acceptance_dispersion",
        "test_srm660c_displacement_parameters_absorb_the_change", "srm660c",
        ("characterisation",),
        "where the change lands instead: the displacement parameters, by "
        "12 % and 22 %",
        reference="the dispersion-off baseline; floors on the size of the "
                  "move (>0.02 and >0.05 A^2) plus a physical band on the "
                  "result, which is a characterisation and not an accuracy "
                  "claim — no certified Biso exists for this specimen",
        measured="B(La) and B(B) move ~12 % / ~22 %; Rwp 8.743 -> 8.721 % "
                 "(8.751 -> 8.730 % on 1.9.0)",
        features=("anomalous_dispersion",),
    ),
    Claim(
        "test_acceptance_dispersion",
        "test_the_neglect_diagnostic_clears_when_the_block_is_on", "srm660c",
        ("identity",),
        "'off' is loud: the neglect diagnostic is present dispersion-off and "
        "absent dispersion-on",
        reference="the diagnostic set itself — set membership, both "
                  "directions",
        measured="exact",
        diagnostics=("DISPERSION_NEGLECTED", "!DISPERSION_NEGLECTED"),
        features=("anomalous_dispersion",),
    ),
    # ---- capillary absorption: the identity tier -------------------------
    Claim(
        "test_acceptance_capillary",
        "test_estimated_mu_r_matches_the_documented_capillary",
        "srm660a_capillary", ("characterisation", "identity"),
        "muR from composition and the documented bore lands in the physically "
        "plausible band, and the public estimator agrees with what the "
        "refinement resolved internally",
        reference="the beamline's documented 0.81 mm Kapton bore and a "
                  "packing fraction of 0.35-0.6, which spans muR 0.47-0.81; "
                  "the estimator/resolver agreement is floating-point "
                  "(rel=1e-9)",
        measured="muR 0.679, method rouse_cylinder, not out of range",
        features=("attenuation_estimate",),
    ),
    Claim(
        "test_acceptance_capillary",
        "test_capillary_absorption_is_an_exact_reparameterisation",
        "srm660a_capillary", ("prediction", "identity"),
        "the headline: applying the correction provably cannot change the "
        "fit, and the whole of its content is a predicted shift in every "
        "Biso",
        reference="the analytic prediction DeltaB = c(muR)*lambda^2/2, "
                  "computed before the refits.  Rwp and the cell are held to "
                  "1e-6 and 1e-9 A **between two of our own fits** — "
                  "referenced to floating point, not to any external value, "
                  "because Rouse's expression factors exactly into a "
                  "Debye-Waller shape",
        measured="Delta Rwp -3.4e-14, Delta a +2.0e-14 A, every Biso "
                 "+0.016875 against a predicted 0.016875 (to 3e-9); 1.9.0 "
                 "read 4.0e-9, -1.8e-11 A and +0.01687, before WP-2002's "
                 "closing stage (#1085)",
        features=("capillary_absorption",),
        reference_kind="own_arithmetic",
    ),
    Claim(
        "test_acceptance_capillary",
        "test_the_result_records_both_cuts_and_the_lines_above_60_degrees",
        "srm660a_capillary", ("identity", "characterisation"),
        "the result's fit_range restates the suite's own limits against the "
        "file's range, and the stretch above the upper limit is reported with "
        "its share of the counts and its largest excess (WP-2075)",
        reference="the file's own first and last channels and the suite's "
                  "limits (identity); the fitted count against "
                  "len(result.two_theta); the largest excess above 60 deg "
                  "against the same statistic below 2 deg and against the "
                  "refined cell's LaB6 lines (characterisation)",
        measured="116001 of 132992 points; above 60 deg: share 0.030, an "
                 "11.6 sigma excess at 62.82 deg",
    ),
    Claim(
        "test_acceptance_capillary", "test_fit_quality_and_the_circular_cell",
        "srm660a_capillary", ("characterisation", "ceiling"),
        "the fit is sound and its cell agrees with SRM 660a — recorded as "
        "consistency, explicitly NOT as an anchor",
        reference="**circular by construction**: 11-BM calibrated lambda "
                  "against LaB6 itself (the file's own calibration header), "
                  "so this cell reproduces the standard whatever the code "
                  "does.  The 1e-4 relative band is a divergence guard, "
                  "deliberately generous",
        measured="16 ppm from the SRM 660a certificate; Rwp 8.81 % (8.88 % "
                 "on 1.9.0)",
        features=("capillary_absorption",),
    ),
    Claim(
        "test_acceptance_capillary",
        "test_the_absorption_shift_is_independent_of_dispersion",
        "srm660a_capillary", ("prediction", "identity", "characterisation"),
        "the absorption identity still holds on a dispersion-on model, and "
        "the two corrections are separable in size and sign",
        reference="the same analytic DeltaB prediction, re-measured on top of "
                  "dispersion; plus a sign/magnitude cross-check that "
                  "dispersion moves B(La) the other way and 2.6x further",
        measured="Delta B still 0.016875 to 1e-5 (4.2e-9; 3.5e-6 on 1.9.0); "
                 "dispersion moves B(La) by about -0.044 A^2",
        features=("capillary_absorption",),
        reference_kind="own_arithmetic",
    ),
    # ---- sequential: own-result comparisons ------------------------------
    Claim(
        "test_acceptance_sequential", "test_chained_qpa_within_participant_spread",
        "qarr", ("spread", "identity"),
        "a warm-started chain meets the unchained suite's criterion, "
        "unchanged",
        reference="the QPA suite's own MAJOR_TOL/TRACE_TOL, imported rather "
                  "than restated, so what differs between the two suites is "
                  "only the chaining",
        measured="identical to the independent fits' record",
        features=("qpa",),
        domain="the eight sample-1 mixtures (corundum, zincite and fluorite, 1a-1h), one laboratory instrument (Cu Ka doublet, graphite monochromator); phase weight fractions only, fitted as a chained series, to the participant spread",
    ),
    Claim(
        "test_acceptance_sequential", "test_chained_agrees_with_independent_fits",
        "qarr", ("own_result",),
        "chaining changes the starting point, not the answer",
        reference="this package's own independent fits under the same "
                  "protocol, at 1 wt % and 0.005 in Rwp — generous rather "
                  "than tight, and framed in participant-spread units "
                  "because that is what the quantity means",
        measured="mean Rwp 0.1282 chained against 0.1258 independent: since "
                 "WP-2002's width twin hold (#1113) every warm-started pattern "
                 "lands 0.0020-0.0043 above its independent fit (bar 0.005); "
                 "chained and independent weight fractions within 0.07 wt %.  "
                 "1.9.0 read 0.1278 either way, within 0.07 wt %",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential", "test_cells_are_stable_across_the_series",
        "qarr", ("characterisation",),
        "a trajectory that should be flat is flat: no trend imprinted by the "
        "chaining order",
        reference="the trajectory's own spread — a slope is only a finding "
                  "if it exceeds the scatter it is drawn from.  This is the "
                  "shape check that separates a measured trajectory from an "
                  "ordering artefact",
        measured="per-phase spread < 20e-4 A with no monotone drift",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential", "test_warm_start_iteration_cost_is_reported",
        "qarr", ("characterisation", "ceiling"),
        "the headline iteration saving is printed and only divergence is "
        "gated — the number is a finding, not a bar",
        reference="**deliberately not asserted.** Before WP-1123's "
                  "intermediate_ftol: 2863 iterations unchained, 1623 "
                  "re-walking the staged plan warm, 904 with the plan "
                  "collapsed; the carry-glob hypothesis was refuted at 838. "
                  "Gating a speed number would turn machine noise into a "
                  "test failure",
        measured="408 restricted and 655 carrying everything vs 1255 "
                 "iterations, at mean Rwp 0.1282 for both chains against "
                 "0.1258 (2026-10-25, macOS arm64, after WP-2045 converged the "
                 "last declared stage); 1.9.0 read 403 vs 1214 at identical "
                 "mean Rwp (365 carrying everything).  1.10.0's hostile series "
                 "did not finish (next row)",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential",
        "test_the_hostile_series_exercises_the_reseed_fence", "qarr",
        ("identity", "characterisation"),
        "the reseed ladder's accounting is exact, the escalation ladder is "
        "only ever climbed as a prefix, and a reseed never leaves the fit "
        "worse than the warm start it rejected",
        reference="internal consistency: the SEQUENTIAL_RESEED diagnostic "
                  "count must equal the number of entries flagged reseeded, "
                  "exactly; every entry's rungs_tried must be a prefix of the "
                  "ladder and contain the rung it kept.  The ladder never climbed "
                  "on the hostile series — the collapsed refit recovers a bad "
                  "warm start within the fit — so it is insurance, pinned by "
                  "unit tests rather than by this suite",
        measured="exact accounting; zero reseeds on the hostile series, "
                 "every pattern after the first kept on its warm rung, and no "
                 "kept rung above the 1.25× Rwp fence the default then carried "
                 "(2026-10-25, macOS arm64, after WP-2045; 1.9.0 the same; the "
                 "fence left the default in WP-2003).  1.10.0's hostile series did "
                 "not finish, spending over 50 CPU minutes in the closing "
                 "stage that follows cpd-1b's warm rung (Rwp 0.760)",
        diagnostics=("SEQUENTIAL_RESEED", "SEQUENTIAL_UNRECOVERED"),
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential",
        "test_the_first_rung_bound_moves_no_accepted_value", "qarr",
        ("identity",),
        "A first-rung bound at 3.0 (WP-1127's factor, the default until "
        "WP-2003 C3 made it the caller's) is answer-invariant on the hostile "
        "series: the chain with it and the default chain without it report "
        "the same values, esds, rungs, fences and codes, and no kept first "
        "rung reaches the budget the bound sets",
        reference="the default chain, first_rung_factor=None, to the bit; "
                  "the margin against the factor itself (WP-2003). "
                  "It verifies the bound and validates nothing, the "
                  "reference being rietx's own unbounded chain",
        measured="bit-identical; kept first rungs past the armed point "
                 "0.045-0.062x the running maximum of a converged rung's "
                 "dearest stage, the quantity capped since C3, against a "
                 "factor of 3.0 (2026-11-02, macOS arm64; 0.064-0.080x of the "
                 "rung's summed stages on 2026-10-25)",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential",
        "test_the_hostile_pairs_warm_stage_stops_short_of_the_runaway", "qarr",
        ("ceiling",),
        "a regression bar, no accuracy claim: cpd-1b's warm stage, carried "
        "from cpd-1a's answer, ends with axial_sl under 1 and is kept on its "
        "warm rung, and no closing compile sees a ratio above 1",
        reference="real instruments sit near 0.01-0.05; the runaway it guards "
                  "against reached 557.8 on 1.10.0 (WP-2045), so the bar of 1 "
                  "is loose on purpose",
        measured="axial_sl 0.0082 at Rwp 0.1398, against 0.1373 for the "
                 "independent fit (2026-10-25, macOS arm64); the parent tree "
                 "fails it at 557.8",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential",
        "test_the_hostile_pairs_runaway_reports_its_stale_windows", "qarr",
        ("ceiling",),
        "a regression bar, no accuracy claim: under the tolerance schedule "
        "before WP-2045, cpd-1b's warm stage ends with its frozen windows "
        "dropping over half the Bragg intensity, and every cpd-1a stage under "
        "the 2 % each window may drop",
        reference="the stage's own window_area_tol, 2 %, is the reporting "
                  "threshold; the bar of 0.5 on the runaway is loose on purpose",
        measured="73.4 % on cpd-1b's warm stage at axial_sl 557.8, and at most "
                 "1.32 % on cpd-1a (2026-10-25, macOS arm64, WP-2047)",
        features=("sequential_series",),
    ),
    Claim(
        "test_acceptance_sequential", "test_series_exports", "qarr",
        ("identity",),
        "the series CSV and trajectory plot exist with the declared columns "
        "and one row per pattern",
        reference="the export contract itself",
        measured="exact",
        features=("sequential_series",),
    ),
    # ---- Stephens: inadmissibility, and the start-dependence axis --------
    Claim(
        "test_acceptance_stephens",
        "test_brucite_improvement_is_justified_but_leaves_the_physical_cone",
        "qarr", ("characterisation",),
        "an Rwp improvement that both statistical tests bless is rejected by "
        "a physics guard, on real data — the matrix's canonical "
        "inadmissibility row",
        reference="**no accuracy claim.** Hamilton at alpha = 0.05 and "
                  "Delta BIC both pass at N/f^2 (WP-1417), while at most one "
                  "of the four S_HKL coefficients lies 2 sigma from zero; the "
                  "strain-variance cone "
                  "sigma^2(M) >= 0 fails on 7 of 43 reflections, so "
                  "STEPHENS_STRAIN_NOT_POSITIVE fires and no S_HKL is "
                  "quotable.  The r ~ 0.65 March coefficient is checked "
                  "against WP-0310's own measurement on the same material",
        measured="Rwp 18.64 -> 18.04 %, Delta BIC +12.5 at N/f^2 (N_eff "
                 "473, f 3.914; +448.0 at raw N), 3 parameters added, "
                 "anisotropy at its 1e6 cap (narrowest direction at zero "
                 "strain; bar 3.0); every stage of the TRF fit converges.  "
                 "1.9.0 read 18.64 -> 17.88 % and +21.0 (+578.4), before "
                 "WP-2002's width twin hold and floor removal (#1113); this "
                 "module declines the closing stage",
        starts=4,
        diagnostics=("STEPHENS_STRAIN_NOT_POSITIVE",),
        features=("stephens_strain",),
    ),
    Claim(
        "test_acceptance_stephens",
        "test_the_refined_surface_is_the_module_sum_and_shows_the_cone",
        "qarr", ("identity",),
        "the strain surface drawn over every direction is the module's own "
        "strain variance, and the figure of the out-of-cone brucite block "
        "draws its negative region (WP-1318)",
        reference="sigma2_m itself: along every fitted reflection the surface "
                  "equals sigma^2(M) d^4, with d from the lattice rather than "
                  "the reciprocal frame, so a wrong frame cannot cancel",
        measured="agrees to rtol 1e-10 on every fitted reflection; the "
                 "figure states the negative region, which "
                 "STEPHENS_STRAIN_NOT_POSITIVE also reports.  The block is "
                 "the brucite_aniso_trf fixture the unconstrained control "
                 "row swept, out of the cone at all four seeds (19/19/19/17)",
        starts=4,
        diagnostics=("STEPHENS_STRAIN_NOT_POSITIVE",),
    ),
    Claim(
        "test_acceptance_stephens", "test_corundum_is_reported_isotropic",
        "qarr", ("characterisation", "ceiling"),
        "the control: an isotropic specimen must show no evidence of widths "
        "that depend on direction, and must never leave the cone",
        reference="the Layer-1 strain diagnostic's own numbers (delta-BIC under "
                  "0, R^2 < 0.5) plus the derived pattern count for "
                  "R-3c; the anisotropy ratio of an insignificant fit carries "
                  "no bar since WP-2002, having been a runaway guard at 6",
        measured="R^2 = 0.079, anisotropy at its 1e6 cap, 4 patterns, 64 "
                 "reflections, at chi2_red 2.65119: the width twin hold "
                 "(#1113) keeps the instrument's Y, a reflection's specimen "
                 "width clips to zero, and the ratio is infinite (lor_size "
                 "0.015).  1.9.0 read R^2 0.11 and 1.49x at 2.65202 (lor_size "
                 "0.043), and the closing stage (#1085) alone gave 4.52x, so "
                 "the ratio rides the Lorentzian split's flat direction; "
                 "never leaves the cone at any seed",
        features=("stephens_strain",),
    ),
    Claim(
        "test_acceptance_stephens",
        "test_corundum_block_is_inert_and_hamilton_blesses_it_only_at_raw_n",
        "qarr", ("characterisation", "identity"),
        "freeing the block on an isotropic specimen is inert, and both "
        "statistics say so at N/f^2 while Hamilton at the raw channel count "
        "blesses it",
        reference="Hamilton's R-ratio test at alpha = 0.05 and raw N "
                  "**passes** a 0.25 % chi^2 improvement from three inert "
                  "parameters, exactly as it passes brucite's 8.0 % one, on "
                  "7251 channels.  At N/f^2 (issue #270, WP-1417) both tests "
                  "refuse it: Delta BIC -18.0 against brucite's +21.0.  The "
                  "corundum c/a is asserted not to move (rel=1e-4)",
        measured="Delta BIC -18.1 at N/f^2 (-18.0 on 1.9.0) and Hamilton "
                 "refuses; Hamilton at raw N says justified; c/a unmoved",
        features=("stephens_strain",),
    ),
    Claim(
        "test_acceptance_stephens",
        "test_constrained_solver_keeps_brucite_inside_the_cone", "qarr",
        ("characterisation",),
        "under solver='lm' the cone is carried as a linear inequality and "
        "brucite comes back inside it",
        reference="the physics constraint itself: sigma^2(M) > 0 on all 43 "
                  "reflections, with the optimum sitting on the cone face.  "
                  "Rwp is bounded loosely.  Before WP-1938 it was WORSE than "
                  "the unconstrained TRF fit's.  On 1.8.0 that TRF fit "
                  "stopped at max_iter above it, and since WP-1953 it "
                  "converges below it again",
        measured="0 of 43 violations; Rwp 0.18147 against TRF's 0.18042 "
                 "(0.17995 against 0.17877 on 1.9.0; 0.17946 against 0.17844 "
                 "before WP-1938)",
        starts=4,
        features=("stephens_strain",),
    ),
    Claim(
        "test_acceptance_stephens",
        "test_unconstrained_solver_leaves_the_cone_on_the_same_data", "qarr",
        ("characterisation",),
        "the control for the row above: the TRF driver its fixture names, same data, "
        "leaves the cone",
        reference="the same cone test, opposite direction — at least 5 of "
                  "43 reflections violating, plus the guard diagnostic",
        measured="19 of 43 violations at the pinned seed; 19/19/19/17 across "
                 "the four-seed sweep (400, 800, 1600, 3000), every fit "
                 "converged (7 and 15/7/19/24 on 1.9.0; the pinned seed's "
                 "count moved with #1085, though this module declines the "
                 "closing stage), which is why that row carries starts=4",
        starts=4,
        diagnostics=("STEPHENS_STRAIN_NOT_POSITIVE",),
        features=("stephens_strain",),
    ),
    Claim(
        "test_acceptance_stephens",
        "test_an_outside_start_under_lm_moves_onto_the_ray_and_stays_in_the_cone",
        "qarr", ("characterisation",),
        "under solver='lm' a caller's start outside the cone is moved onto "
        "the isotropic ray in the stage that frees the block, recorded, and "
        "the fit ends inside the cone (WP-2018 C12, Q7b)",
        reference="the physics constraint itself, as in the rows above: "
                  "sigma^2(M) > 0 on all 43 reflections.  The start is the "
                  "800 ppm ray with s004 negated, 12 of 43 outside; before the "
                  "move the LM driver dropped the cone rows at such a start "
                  "and the fit ended with 19 of 43 outside, the guard "
                  "diagnostic its only sign",
        measured="0 of 43 violations and no STEPHENS_STRAIN_NOT_POSITIVE; "
                 "the four strain dof recorded as moved, in sample_broadening "
                 "only",
        diagnostics=("!STEPHENS_STRAIN_NOT_POSITIVE",),
        features=("stephens_strain",),
    ),
    # ---- WP-1026: indexing, the first externally graded feature ----------
    # Four rows verify the transcription itself.  Two hundred numbers were typed
    # from a printed table, and each of these checks a statement the paper makes
    # in PROSE and never tabulates, so a typo breaks at least one of them.
    Claim(
        "test_acceptance_indexing", "test_every_set_is_twenty_ascending_lines",
        "bethanechol", ("identity",),
        "the fixture has the shape the paper's Table 6 has: ten sets, twenty "
        "strictly ascending positions each",
        reference="Table 6's ten columns -- A/B/C/D are treatments and each was "
                  "applied to BOTH ICDD entries, which is why the global score "
                  "runs over twenty numbers and not ten",
        measured="10 sets x 20 lines, all ascending",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_table_5_reconstruction_sums_to_the_published_globals",
        "bethanechol", ("identity", "cross_code"),
        "the transcribed per-program scores sum to the Global column the paper "
        "prints beside them, which is what makes the bar itself trustworthy",
        reference="Table 5 is a 20-column grid of +-1 with subscripted zeros and "
                  "does not survive conversion intact -- the copy this was read "
                  "from had a row of 21 values where there are 20.  Each graded "
                  "row's twenty independently-read cells must reproduce its "
                  "printed total",
        measured="First 4 sums to +9 and Best of all to +12, both exact; the "
                 "four programs the +9 is the best of scored -14, -8, -4 and +5 "
                 "individually",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_zeroshift_correction_is_exactly_the_paper_s",
        "bethanechol", ("identity", "cross_code"),
        "the zero-corrected columns are exactly the raw ones less the paper's "
        "stated zeropoint",
        reference="the text says only that the entries carry 'a surprisingly "
                  "large zeropoint error that is close to 0.10 (2theta) deg' "
                  "and prints both columns; the arithmetic linking them is "
                  "never stated, and eighty values have to agree",
        measured="C = A - 0.100 and D = B - 0.100 to 5e-13 on all four pairs",
        features=("indexing", "peak_shift_screen"),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_intensity_cut_is_a_subset_of_the_same_measurement",
        "bethanechol", ("identity", "cross_code"),
        "the I >= 5 % sets are subsets of the raw sets of the same specimen, "
        "and reach further in 2theta for the stated reason",
        reference="B is 'the first 20 lines with I >= 5 % I_max' of the same "
                  "pattern as A, so every B line inside A's range must be one "
                  "of A's bit-for-bit -- and dropping the weak lines is what "
                  "lets twenty survivors extend past A's last line",
        measured="13 of 13 and 15 of 15 common lines identical to 1e-12; both "
                 "B sets reach beyond their A set's maximum",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_published_cell_reproduces_the_paper_s_impurity_counts",
        "bethanechol", ("cross_code", "characterisation"),
        "the published cell accounts for exactly as many of each entry's first "
        "twenty lines as the paper's own impurity statement implies",
        reference="'8 impurity lines among the first 26 lines' in PDF 43-1748 "
                  "and '3 impurity lines among the first 35' in 46-1964.  "
                  "Nothing is fitted: the cell is the paper's and the offset is "
                  "a one-parameter scan, so this uses the ANSWER to check the "
                  "data and no typo in either survives it",
        measured="3 unexplained of 20 in every 46-1964 set, 7 in 43-1748, 0 in "
                 "both new measurements",
        features=("indexing",),
    ),
    # Three rows verify the benchmark **runner** rather than a search: the score
    # is generated by tests/bethanechol_benchmark.py, which is a module you run,
    # so what an acceptance suite can hold is everything the score depends on
    # that is not the search itself.  All three are milliseconds.
    Claim(
        "test_acceptance_indexing",
        "test_the_runner_adopts_the_paper_s_domain_from_the_fixture",
        "bethanechol", ("identity", "cross_code"),
        "the graded runner searches the paper's own domain, field by field, in "
        "both modes -- read from the transcribed fixture rather than retyped",
        reference="adopting a protocol means adopting it whole: a score over a "
                  "narrower domain is not comparable with Table 5, and the "
                  "failure would be silent because a narrowed run still "
                  "produces a number.  Default is 'the programs' default values "
                  "... in all crystal symmetries' with V <= 2000 A^3 and axes "
                  "<= 20 A; manual is the paper's 'special conditions' block",
        measured="default: max_d_axis 20, max_volume 2000, all 7 systems, "
                 "n_unindexed at the package default; manual: monoclinic only, "
                 "800-1200 A^3, 5-20 A, n_unindexed 8",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_scoring_rule_is_the_paper_s_and_reads_it_from_the_fixture",
        "bethanechol", ("identity", "cross_code"),
        "the +-1 arithmetic is the paper's, including the bucket our engines "
        "can reach and the paper has no name for",
        reference="'+1 correct cell ranked first, 0 in the top ten, -1 not "
                  "found', from the text preceding Table 5.  The three values "
                  "are read from the fixture's scoring block, so the rule this "
                  "package grades itself by is the transcribed one",
        measured="rank 1 -> +1; ranks 2..10 -> 0; rank 11 and absent -> -1 "
                 "(consensus returns twelve, and the rule has no 11th bucket)",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_published_cell_is_recognised_in_the_setting_the_search_returns",
        "bethanechol", ("identity", "characterisation"),
        "a correct answer in another setting is scored correct, and a supercell "
        "or a foreign metric or a wrong centring is not",
        reference="a candidate cell is a lattice, not a tuple.  The search "
                  "returns the published cell as its c + a setting -- "
                  "(7.1346, 16.4091, 11.7530, beta 131.107) for a published "
                  "(8.875, 16.408, 7.137, beta 93.84), same lattice, same "
                  "volume to 0.1 A^3, not one axis in common -- and comparing "
                  "conventional axes scored that rank-1 answer -1 until this "
                  "benchmark caught it (WP-1026 reopen).  The match reduces "
                  "both sides first, then applies the centring and the band",
        measured="the returned setting matches at rank 2 of a planted list; a "
                 "doubled axis, a foreign metric and a C-centred description of "
                 "the same metric all fail",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_a_bare_position_list_says_its_sigma_was_assumed",
        "bethanechol", ("characterisation",),
        "the benchmark's input form is carried honestly: every line says its "
        "sigma was assumed, and the quality gate lets it through anyway",
        reference="the sets are positions only, so sigma is "
                  "PEAK_ASSUMED_ESD_DEG -- chosen by this package.  A precision "
                  "nobody measured may not be grounds for refusing to index, "
                  "which is the inverse of the mistake indexing/quality.py "
                  "exists to prevent.  All ten sets failed the sigma(Q)/Q "
                  "abstention before WP-1026, including the one whose published "
                  "M(20) is 197",
        measured="source == 'positions' and sigma_assumed on every line of all "
                 "ten sets; supports_indexing True on all ten; shift.source "
                 "'unavailable'",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_published_figures_of_merit_are_reproduced_unfloored",
        "bethanechol", ("cross_code", "characterisation"),
        "the published M(20) and F(20) are reproduced from the transcription "
        "with the de Wolff / Smith-Snyder definitions, and are shown NOT to be "
        "reproducible from this package's own floored versions",
        reference="M(20) = 197 and F(20) = 1080 (0.0006, 32) on the "
                  "synchrotron set.  m20/f_n floor <delta> at the median sigma, "
                  "which on a from_positions list is the ASSUMED 0.02 deg -- "
                  "thirty times the paper's <|d2theta|> -- so the floored "
                  "figures are not comparable with a published value computed "
                  "without the floor, and the row says so rather than quietly "
                  "comparing them",
        measured="unfloored M = 116, F = 654 with <|d2theta|> = 0.00099 deg "
                 "and N_poss = 31 against the published 0.0006 and 32; the "
                 "residual gap is the printed cell's own rounding (3 dp on the "
                 "axes, 2 on beta).  Floored, the same data give 5.8 and 32.3",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_2004_zeroshift_hypothesis_cannot_be_tested_on_these_data",
        "bethanechol", ("characterisation", "prediction"),
        "the paper's own hypothesis about the cause of the zeroshift is tested "
        "for the first time and comes back UNANSWERABLE, with the reason "
        "quantified -- and the magnitude it does determine disagrees with the "
        "paper's round number",
        reference="Bergmann et al. wrote the shift 'would be consistent with a "
                  "systematic specimen-displacement error' and had no way to "
                  "check, every program of the day fitting one constant "
                  "zeropoint.  fit_shift_model fits three physical causes as "
                  "nested single fits.  The prediction written down before the "
                  "measurement is quality.py's: over a short low-angle range "
                  "the templates are collinear and no cause is attributable",
        measured="max_collinearity 1.0000 and separable=False on all ten sets "
                 "over their 6-31 deg span.  Magnitude: PDF 43-1748 carries "
                 "+0.080 deg and 46-1964 +0.058, not the quoted 0.10 -- so "
                 "subtracting 0.100 overshoots to -0.020 and -0.043, which is "
                 "why Table 5 does not show C as uniformly easier than A",
        features=("peak_shift_screen",),
        reference_kind="own_arithmetic",
    ),
    Claim(
        "test_acceptance_indexing",
        "test_a_lab_corundum_pattern_indexes_and_is_graded_honestly",
        "srm676a", ("characterisation", "ceiling"),
        "a raw lab corundum pattern is picked and indexed end to end, the "
        "corundum lattice is ranked first with the right centring, and the "
        "gate still refuses to promote it to high, and names why",
        reference="NIST SRM 676a a = 4.759355(80), c = 12.99231(15) A (k = 2), "
                  "certified for another specimen: this pattern is not 676a, "
                  "so the 150 ppm bar on both axes is a regression bar on the "
                  "drift and claims no accuracy (WP-2308; tiered "
                  "`certificate` until 2026-12-08).  An earlier version of "
                  "this row asserted c as a RANGE of 1000-5000 ppm and called "
                  "it 'what an uncalibrated lab pattern costs'; it was not, it "
                  "was dichotomy's duplicate-leaf hash skipping the leaf that "
                  "held the certificate's c (WP-1026, _box_key)",
        measured="ranked first, trigonal R, a +89 ppm and c +60 ppm, 44 of 46 "
                  "lines, chi2_red 0.55.  Confidence medium since #1059 "
                  "(low before), capped by engines_disagree and "
                  "fom_panel_disagrees; the 11 absences are the R-3c c-glide's, "
                  "counted and not a caveat.  "
                  "best_or_none() returns None.  WP-1038 cleared two of the "
                  "former four: the shift is now MEASURED before the search "
                  "from harmonic reflection pairs (-0.0641 deg, against an "
                  "independently known -0.065), so shift_allowance_assumed no "
                  "longer fires, and the measured window crosses the 0.9 bar "
                  "unaided (indexed fraction 0.957).  WP-1110 and WP-1510 "
                  "took two no_intensity components and five duplicate copies "
                  "out of the usable list, so the row reads 45 of 47 where it "
                  "read 51 of 55 (the 49-line and +101 ppm figures of the "
                  "assumed 0.05 deg window are WP-1038's, not re-run).  The "
                  "wider window is not free: a window that cannot rule out a "
                  "constant must stay at |c| everywhere, where the true "
                  "cos(theta) deviation has fallen to 0.26|c| by 150 deg.  "
                  "1.9.0 read a +110 and c +57 ppm, 45 of 47 lines and "
                  "chi2_red 0.67; the peak picker's changes before #1050 (#947 to #951, not bisected among them) took one line from the usable list",
        diagnostics=("INDEX_SHIFT_FROM_PAIRS",),
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_declaring_the_shift_template_is_what_recovers_the_certificate",
        "srm676a", ("characterisation", "ceiling"),
        "declaring a shift template recovers a specimen displacement the "
        "package was never told about, and moves c/a towards SRM 676a's "
        "certified ratio while it does so",
        reference="The displacement was measured against SRM 676a's "
                  "certified cell as a -0.065 deg cos(theta) term (WP-1023).  "
                  "That cell is certified for another specimen (this pattern "
                  "is not 676a), so the cell bars are regression bars on the "
                  "drift and claim no accuracy (WP-2308; tiered "
                  "`certificate` until 2026-12-08).  "
                  "This row never supplies it: the search fits the template "
                  "after each candidate survives, from the pattern alone.  The "
                  "cell and the figures of merit are asserted TOGETHER, "
                  "because f_n's stated blind spot is that a refined shift can "
                  "manufacture a large figure of merit on its own",
        measured="fitted shift -0.0699 +/- 0.0192 deg; a +89 -> -111 ppm, "
                  "c +60 -> -96 ppm, c/a -29 -> +15 ppm; M20 23.3 -> 187.1, "
                  "F_N 15.3 -> 145.0, Le Bail Rwp 0.256 -> 0.176.  Since "
                  "WP-1038 the two mechanisms are cleanly separated: the "
                  "pair-MEASURED magnitude widens the window and finds lines "
                  "(both calls index 44 of 46, so indexed_fraction_low has "
                  "already cleared before the template is declared), and the "
                  "DECLARED shape is what moves the cell.  Three routes to one "
                  "systematic, none told the answer: -0.0641 from pairs "
                  "pre-search, -0.0749 from the post-candidate fit, -0.065 "
                  "measured against the certificate.  Still not high, on caveats "
                  "that have nothing to do with the shift.  1.9.0 read -0.0749 "
                  "+/- 0.0187 deg, a +110 -> -114 and c +57 -> -109 ppm, c/a "
                  "-54 -> +5, M20 23.7 -> 160.0, F_N 16.6 -> 114.9 and Le Bail "
                  "Rwp 0.285 -> 0.224: the peak picker's changes before #1050 (#947 to #951, not bisected among them) took one line from the usable list, and WP-2002's closing stage and width twin hold (#1085, #1113) moved the Le Bail checks",
        diagnostics=("INDEX_SHIFT_FROM_PAIRS",),
        features=("indexing", "peak_shift_screen"),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_a_certified_shift_is_recovered_from_the_peak_list_alone",
        "srm660c", ("certificate",),
        "a systematic 2theta shift is measured from the peak list alone -- no "
        "cell, no indices, no reference positions",
        reference="NIST's own recorded specimen displacement, -0.07877 mm at "
                  "R = 217.5 mm, PREDICTS +0.0415 deg cos(theta) "
                  "parameter-free through model.corrections; the "
                  "reference-based screen fits +0.0367 +/- 0.0015 against it.  "
                  "The reflection-pair method (Dong, Wu & Chen 1999) sees "
                  "neither: only harmonic pairs among the list's own lines, "
                  "m sin(theta) = sin(theta'), which hold for any lattice",
        measured="+0.0345 deg from 10 agreeing pairs of 19 admitted, z = 16.9 "
                  "against 200 structureless replicates -- within 0.4 sigma of "
                  "the reference-based fit it never saw, and 0.83 of the "
                  "geometric prediction (the same 0.75-1.0 band the "
                  "reference-based screen sits in, for the same reason).  "
                  "separable is False: constant and cos_theta concentrate "
                  "within one pair of each other, so a MAGNITUDE is measured "
                  "and a CAUSE is not",
        diagnostics=("INDEX_SHIFT_FROM_PAIRS",),
        features=("peak_shift_screen",),
        domain="one phase (LaB6), one laboratory pattern (Cu Ka); the displacement term from the peak list alone",
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_svd_zero_error_is_a_third_road_to_the_anchors_shift",
        "srm660c", ("certificate", "characterisation"),
        "a systematic 2theta shift measured a THIRD way -- as one design "
        "column solved with the metric inside the search -- agrees with both "
        "of the package's existing roads to it",
        reference="Coelho (2003) sec. 2.3 eq. (7): a zero error enters Q "
                  "through Ze (pi/360)(4/lambda^2) sin(2theta), appended to "
                  "the SVD design matrix.  It sees neither certified positions "
                  "(the reference-based screen, +0.0367 deg) nor harmonic "
                  "pairs (WP-1038, +0.0359 deg on the constant template) -- "
                  "only a candidate lattice -- so the three share no input",
        measured="+0.0329 deg, within 0.003 of both.  Started AT the certified "
                  "cell, so this measures the COLUMN and not the search; the "
                  "search's own use of it is asserted against an exactly known "
                  "injected shift in test_indexing_engines.py.  It also "
                  "reaches where the pair screen declines -- a bare 20-line "
                  "list supplies too few pairs to concentrate, the published "
                  "bethanechol failure, and this needs none",
        features=("peak_shift_screen",),
        domain="one phase (LaB6), one laboratory pattern (Cu Ka); the shift read by the SVD zero-error column from a cell started at the certified one",
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_svd_zero_error_is_a_third_road_to_corundums_shift",
        "srm676a", ("own_result", "characterisation"),
        "the same three-way agreement on the lab specimen with the larger "
        "shift, and the line the column is NOT allowed to rescue",
        reference="this package's own two other readings of the shift: "
                  "-0.0673 deg from harmonic pairs, and -0.0650 deg from a "
                  "fit holding SRM 676a's certified cell, which belongs to "
                  "another specimen (this pattern is not 676a), so neither is "
                  "an independent measurement (WP-2308; tiered `certificate` "
                  "until 2026-12-08)",
        measured="-0.0674 deg, within 0.003 of both.  Needs trim=1: the list "
                  "opens on a 5.17 deg edge artifact 3.9x beyond the longest d "
                  "the lattice allows, which breaks eq. (4)'s weighting "
                  "outright.  A line no lattice can index is not a shifted "
                  "line, and the column does not pretend otherwise",
        features=("peak_shift_screen",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_one_shift_is_measured_from_a_multi_phase_pattern",
        "qarr", ("characterisation",),
        "harmonic pairs constrain the instrument rather than the lattice, so "
        "one shift is measurable from a multi-phase pattern with no cell for "
        "any of its phases",
        reference="Dong, Wu & Chen (1999) sec. 3's second example: two of its "
                  "eleven pairs come from an NiO impurity and agree with the "
                  "other nine.  Reproduced here on bundled data -- the IUCr "
                  "round-robin's three-phase mixture (corundum + zincite + "
                  "fluorite) against the single-phase corundum specimen run on "
                  "the same diffractometer",
        measured="corundum -0.0641 deg (against -0.065 measured independently "
                  "vs the certificate); cpd-1a -0.0091 deg (a separate fit of "
                  "its 16 fluorite lines gives -0.0095 +/- 0.0023), z 8.4 and "
                  "4.6.  The two do not agree, and need not: a cos(theta) "
                  "shift is specimen displacement, set per mount (cpd-1a read "
                  "-0.0382 until WP-1510, when two of its five pairs turned "
                  "out to be one line fitted twice)",
        diagnostics=("INDEX_SHIFT_FROM_PAIRS",),
        features=("peak_shift_screen",),
    ),
    Claim(
        "test_acceptance_indexing", "test_the_phantom_lines_are_what_had_blocked_it",
        "srm676a", ("characterisation",),
        "the peak list this package produces from a real lab pattern contains "
        "components that are profile-shape repair rather than lines, and they "
        "are flagged rather than reported",
        reference="detect_peaks proposes 41 groups with ONE seed each; the "
                  "fitter returns 62 components.  The row asserts the flagged "
                  "ones are weak satellites of much stronger lines -- the "
                  "geometry no dBIC can refuse, because dBIC judges two models "
                  "that both fail (chi2_red 17.4 at n=1, 4.6 at n=2)",
        measured="8 of 62 flagged not_separable, 47 usable (50 before WP-1510 "
                  "took out five duplicate copies); before the fix "
                  "neither engine could index this certified pattern at all",
        features=("peak_picking_and_fitting",),
    ),
    Claim(
        "test_acceptance_indexing", "test_a_three_phase_mixture_abstains",
        "qarr", ("characterisation",),
        "a three-phase mixture returns no cell rather than the best of a bad "
        "list, and reports which systems were searched instead of concluding "
        "about the specimen",
        reference="qarr/cpd-1a.prn is corundum + zincite + fluorite.  The "
                  "failure this guards against is the one the prior art at the "
                  "guillemot-study tag retracted a claim over: a coverage "
                  "score cannot tell a multiphase pattern from a single-phase "
                  "one of lower symmetry",
        measured="best_or_none() is None; no candidate reaches high",
        features=("indexing",),
    ),
    # ---- SRM 660c indexed: the absolute anchor, and the phase with no
    # extinctions that turns the corundum caveat into a control ------------
    Claim(
        "test_acceptance_indexing",
        "test_a_certified_cubic_cell_is_recovered_with_no_extinction_caveat",
        "srm660c", ("certificate", "characterisation"),
        "the absolute lab anchor is indexed from the pattern alone, and the "
        "refuting caveat that fires on correct cells is silent on the one "
        "bundled phase whose space group has no absences",
        reference="P m -3 m extinguishes nothing, so if predicted_but_absent "
                  "means what WP-1026 read it to mean -- space-group "
                  "extinctions counted against the LATTICE group, the only "
                  "model that exists before determine_extinction_symbol runs "
                  "-- it must be silent here and is 11-12 on R-3c corundum.  "
                  "The cell bar is 200 ppm and is set by a defect this same "
                  "file measures, not by the data: a tighter one would assert "
                  "the tail components below do not exist",
        measured="cubic P ranked first, a -127 ppm against the CIF's "
                 "4.156780 A; predicted_but_absent 0 of 30 and "
                 "predicted_seen_fraction 1.000 against corundum's 0.58.  "
                 "Medium since #1059 (low before), and the caveat list has been "
                 "shrinking by evidence and is now ONE: fom_panel_disagrees.  WP-1038 "
                 "cleared shift_allowance_assumed (this pattern's +0.0345 deg "
                 "is measured from harmonic pairs before the search), and "
                 "WP-1039 cleared engines_disagree -- trial_error was not "
                 "failing to find the certified cell, it was solving from the "
                 "wrong base lines, because its pool took the lowest-Q lines "
                 "of the whole list and five of this pattern's low-angle "
                 "components are not lines of the phase.  Drawn from the "
                 "strongest-N selection instead, BOTH engines find it.  "
                 "Agreement was necessary and not sufficient: a cubic-only "
                 "search now promotes to high, this four-system one does not.  "
                 "best_or_none() returns None",
        diagnostics=("INDEX_SHIFT_ALLOWANCE",),
        features=("indexing",),
        domain="one phase (LaB6), one laboratory pattern (Cu Ka); the cubic cell at 200 ppm",
    ),
    Claim(
        "test_acceptance_indexing",
        "test_weak_impurity_lines_cost_the_certificate_its_rank_never_and_its_grade_only_a_notch",
        "srm660c", ("characterisation",),
        "the contamination curve: k weak injected impurity lines cost the "
        "certified cell its RANK never and, since WP-1969, its GRADE only a notch "
        "(medium by the line-count cap); six at the stronger half's "
        "intensities still cost it the grade (low)",
        reference="Le Bail (2004) Powder Diffr. 19, 249 SS V states the "
                  "fractions -- under 35 % impurity lines by number the "
                  "correct cell is generally first, at 35-50 % it may be found "
                  "but usually not first, provided impurity intensity stays "
                  "under 15 %.  Coelho (2003) Table 6 is deliberately NOT the "
                  "reference: its rates are over an ensemble of different "
                  "structures in systems with three to six free metric "
                  "parameters, this is one cubic lattice with one, and cubic "
                  "does not appear in that table",
        measured="the truth indexes EXACTLY its own 25 lines at every k and "
                 "never an injected one, so indexed_fraction is 25/(25+k), "
                 "which crossed the 0.9 bar between k = 2 (0.926) and k = 3 "
                 "(0.893) and refuted the truth while the caveat read the "
                 "count.  Read on intensity (WP-1969) it is 0.93-1.00 through "
                 "k = 6 and the truth is high at every k; six lines at the "
                 "stronger half's intensities (26-27 % of the total) take it "
                 "to 0.73-0.74, low on indexed_fraction_low at rank 1.  Rank is far more "
                 "robust than grade, and how robust depends on a budget the "
                 "user does not have -- first at k = 6/9/12/15/18 is "
                 "8/8, 8/8, 8/8, 2/8, 1/8 with n_unindexed = k and "
                 "8/8, 5/8, 2/8, 1/8, 0/8 with n_unindexed = 3 (eight seeds "
                 "each).  The second column is the honest one and is the "
                 "absolute budget showing as a contamination limit: when it "
                 "misses it returns the truth NOWHERE, not second.  The first "
                 "column is NOT monotone past k = 12 -- k = 21 returns 8/8 -- "
                 "because M20 of the truth runs ~160, ~300, then 3-5 once more "
                 "than twenty injected lines mean the first twenty of the list "
                 "are mostly impurity, at which point the member is noise for "
                 "every candidate alike",
        starts=2,
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_supercells_that_used_to_outrank_brucite_now_sit_below_it",
        "qarr", ("characterisation",),
        "the c-multiple supercells that WP-1026 measured ABOVE brucite's truth "
        "now sit below it, separated by the reversed coverage member alone",
        reference="A literature cell for the mineral (Zigan & Rothbauer, "
                  "P -3 m 1, a = 3.142, c = 4.766 A), never a certificate for "
                  "this specimen -- whose a sits +1750 ppm from it, 30x the "
                  "goniometer-radius floor.  So the bar is 3e-3 and asserts "
                  "lattice type and centring, never a ppm figure.  WP-1026's "
                  "measurement was taken before WP-1030's prunes, WP-1039's "
                  "search-line ordering, WP-1040's third engine and WP-1041's "
                  "dedup key, and was never a row, so it was never re-run",
        measured="truth ranked FIRST (was: every one of twelve candidates a "
                 "supercell, c x 3.002 first, the truth in none of them).  "
                 "a = 3.1476, c = 4.7697.  Forward coverage cannot separate "
                 "them -- 25 of 28 lines for the truth and the c x 2 cell "
                 "alike (it read 31, 31 and 32 of 37, the supercells indexing "
                 "MORE, before the peak list lost its duplicate copies) -- "
                 "while predicted_seen_fraction reads 0.86 against 0.43, the "
                 "exact 1/2 an exact supercell must give (no c x 3 cell is "
                 "in the list any more; it read 0.32).  It was low on "
                 "predicted_but_absent (1 of 28, the 6_3 screw); "
                 "indexed_fraction_low, 0.89 of the lines, cleared with "
                 "WP-1969, which reads the 0.98 of the intensity, and the "
                 "line count under the bar is now the capping "
                 "indexed_lines_low, so the grade is medium since #1059; "
                 "best_or_none() returns None.  RANK RE-MEASURED 2026-09-22 "
                 "(WP-1442): an a x 2 supercell had taken the rank on one extra "
                 "panel line, 34 against 33, and WP-1446 measured that the peak "
                 "list alone cannot order the pair.  RANK RESTORED 2026-09-27 "
                 "(WP-1449) by the supercell check: of the 25 added lines no "
                 "extinction could remove, 2 sit on an observed line where "
                 "chance puts 2.6 (p = 0.76), so the a x 2 cell sits below "
                 "the truth with supercell_refuted.  Measured on a finished "
                 "search (900 s a unit, [dev], Linux x86-64): truth first and "
                 "second (hexagonal, trigonal), a x 2 third and fourth; on a "
                 "finished 1.7.0 search (52 s, [dev], darwin/arm64) the c x 2 "
                 "cells are third and fourth and the a x 2 ones fifth and "
                 "sixth.  The rank reads the order, so it waits for a "
                 "finished search.  1.9.0 read 25 of 29 lines: the peak "
                 "picker's changes before #1050 (#947 to #951, not bisected among them) took "
                 "one line from the usable list",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_magnetites_correct_cell_is_ranked_and_graded_above_its_rival",
        "qarr", ("characterisation",),
        "the panel ranks the cubic F truth first and the gate grades it above "
        "its own primitive rival, whose own fit reports no absent line",
        reference="A literature cell (F d -3 m, a = 8.3941 A), so 1e-3 and no "
                  "ppm claim.  The detector's inversion is referenced to nothing external: "
                  "it is asserted structurally, as the presence of "
                  "predicted_but_absent on the correct cell and its ABSENCE on "
                  "the wrong one -- and since WP-1043 the mechanism is "
                  "regenerated, not quoted",
        measured="cubic F first at -334 ppm, its P description of identical "
                 "axes second; predicted_seen_fraction 0.46 against 0.19 and "
                 "n_indexed identical at 17 of 17, so the reversed member is "
                 "the whole separation.  The detector then fires on the truth "
                 "and not on the rival: F d -3 m's d-glide refutes the CORRECT "
                 "cell (3 of 52) while P's Le Bail fit predicts 163 reflections "
                 "on a 17-line pattern and reports ZERO absent.  The grade no "
                 "longer inverts: the truth is medium since #1059, and P is low "
                 "by supercell_refuted (it was medium, over a truth graded low, "
                 "before WP-1449 and WP-1510 refuted the P description as an "
                 "index-2 superlattice, and the list lost six lines).  "
                 "WP-1043 measured "
                 "why: the detector's inputs are the candidate's to buy -- "
                 "the rival's own fit drives the co-refined background "
                 "NEGATIVE (mean -7.3 counts, -5.8 on 1.9.0; no physical floor in the "
                 "validation plan), so net clears 3 sigma at 99.6 % of "
                 "channels and nothing can read absent; with the truth's "
                 "background under the same positions 8-14 absences return, "
                 "while swapping widths alone (inflated 2-3x in both fits) "
                 "restores none.  Rwp 0.21 against 0.65 (0.72 on 1.9.0) is the same corrupted "
                 "fit seen by a different instrument, so it stays surfaced "
                 "and never ranked on.  best_or_none() returns None either "
                 "way.  The 99.6 % was measured on 1.9.0 and not re-run",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_tail_components_escape_not_separable_and_are_flagged_by_cause",
        "srm660c", ("characterisation",),
        "the not_separable screen misses six components on this pattern -- "
        "and since WP-1043 the cause-specific flags reach all six blind, "
        "one MORE than the certificate probe itself reaches",
        reference="The screen asks three questions (re-seeded, inside the "
                  "neighbour's profile at <=25 % of its area, group still "
                  "refuted).  Thirteen components face them here; the six "
                  "survivors fail three DIFFERENT conditions, so widening "
                  "PEAK_SATELLITE_NEAR_FWHM would reach four of six and be a "
                  "knob rather than a measurement.  WP-1043's screens are "
                  "not that knob: axial_tail is ONE-SIDED (the offset's sign "
                  "must match the aberration's 90-degree flip) and "
                  "kalpha2_residual sits at the mate's PREDICTED doublet "
                  "position -- physics signatures, informational flags, "
                  "components kept usable",
        measured="4 too far (1.73-2.99 FWHM), 1 not re-seeded (the detection "
                 "seed slid into the tail and the new component took the real "
                 "line), 1 on a group whose fit is not refuted (chi2_red "
                 "1.38).  WP-1043: all six flagged by cause (5 axial_tail, "
                 "1 kalpha2_residual), all six still usable.  The flag trim "
                 "reaches ONE MORE component than the certificate probe: the "
                 "43.5 deg tail sits at dev -0.003 because the axial shift "
                 "cancels the specimen displacement there, so an answer-based "
                 "probe reads it as on-lattice while the side test does not "
                 "-- dropping it takes the calibrated screen's leftover "
                 "scatter from 0.0078 to 0.0025 deg.  Across the six other "
                 "real lab patterns the screens reach 11 further usable "
                 "components nobody has verified, which is why the flags "
                 "report instead of refusing",
        diagnostics=("PEAK_AXIAL_TAIL", "PEAK_KALPHA2_RESIDUAL"),
        features=("peak_picking_and_fitting",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_surviving_components_sit_on_the_axial_divergence_side",
        "srm660c", ("characterisation",),
        "the surviving components are aberration shape rather than lines, and "
        "the side they sit on names which aberration",
        reference="Axial divergence puts a tail on the low-2theta side below "
                  "90 deg and the high side above it; nothing else in a "
                  "Bragg-Brentano pattern changes sign there.  The single "
                  "exception is asserted to be exactly one and to sit on its "
                  "group-mate's Kalpha2 maximum -- an alias the detection "
                  "screen drops (PEAK_KALPHA2_ALIAS, 23 dropped) and the group "
                  "fit re-creates at 3 % of the parent's area",
        measured="5 axial-divergence tails, 1 Kalpha2 residual, 0 lines of "
                 "LaB6; the sign flips at 90 deg on every one of them",
        diagnostics=("PEAK_KALPHA2_ALIAS",),
        features=("peak_picking_and_fitting",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_shift_screen_survives_the_tail_components_but_the_search_cannot",
        "srm660c", ("certificate", "characterisation"),
        "an assumed matching allowance costs the relative weighting the peak "
        "fitter measured, which is why declaring a shift template brings "
        "corundum's c/a to SRM 676a's certified ratio and does not bring "
        "this one's cell to its certificate",
        reference="The displacement is PREDICTED, parameter-free, from NIST's "
                  "own recorded -0.07877 mm at R = 217.5 mm through "
                  "model.corrections.displacement_shift_deg: +0.0415 deg cos "
                  "theta.  fit_shift_model weights by each line's own sigma; "
                  "the search adds DEFAULT_UNKNOWN_SHIFT_DEG = 0.05 deg in "
                  "quadrature to every sigma, which is flat",
        measured="tail components carry sigma ~0.005 deg against the real "
                 "lines' ~0.0005; after the quadrature allowance that 100x "
                 "contrast is 1.005.  Screen: +0.0367 +- 0.0015 (0.88 of the "
                 "predicted 0.0415, the rest being the aberrations SRM 660c's "
                 "own docstring names).  Search: +0.009 +- 0.016, consistent "
                 "with none",
        features=("indexing", "peak_shift_screen"),
        domain="one phase (LaB6), one laboratory pattern (Cu Ka) with its tail components in the peak list; the shift screen",
    ),
    Claim(
        "test_acceptance_indexing",
        "test_positions_alone_cannot_separate_lab6_from_a_half_volume_rival",
        "srm660c", ("identity", "characterisation"),
        "a geometrical ambiguity that is exact rather than approximate, and "
        "that the derivative-lattice enumeration cannot reach from one side",
        reference="Tetragonal P at (a/sqrt2, a) gives Q = (2h2+2k2+l2)/a2, and "
                  "2(h2+k2)+l2 represents exactly the integers h2+k2+l2 does "
                  "-- both miss precisely 4^n(8m+7).  So the two lattices are "
                  "isospectral everywhere, not within a tolerance.  "
                  "ambiguity_partners enumerates SUBlattices of index 2-4, "
                  "i.e. supercells, and this rival has half the volume",
        measured="represented sets identical to N=400; predicted Q identical "
                 "to 3e-16 relative (the round-off of sqrt2, not a "
                 "difference).  0 partners from the cubic side; from the "
                 "tetragonal side the cubic is found at index 2 with ZERO "
                 "discriminating reflections",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_isospectral_rival_is_ranked_beside_the_truth",
        "srm660c", ("characterisation",),
        "both engines find the isospectral rival on the measured pattern, and "
        "neither it nor the truth carries the caveat that should hold the pair",
        reference="The WP's 'a geometrical-ambiguity case where NEITHER "
                  "partner reaches high' row, answered on certified data "
                  "rather than synthetically -- and a stronger case, because "
                  "this partner is exactly isospectral rather than isospectral "
                  "within a tolerance.  Nothing is promoted here for an "
                  "unrelated reason (the allowance was assumed), so what is "
                  "pinned is the missing geometric_ambiguity caveat",
        measured="the half-volume tetragonal cell is ranked in the same list, "
                 "found_by both engines; neither partner reaches high and "
                 "neither carries geometric_ambiguity",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_what_the_unflagged_tail_components_cost_the_certified_cell",
        "srm660c", ("certificate", "characterisation"),
        "with every piece of evidence supplied the gate reaches high for the "
        "first time on real data and the cell lands 5 ppm from a certified "
        "value -- and best_or_none() still declines, because the a*sqrt2 "
        "supercell reaches high too",
        reference="An attribution probe, not a protocol: the off-lattice "
                  "components are identified USING the certificate, which no "
                  "user of an unknown phase can do.  What it establishes is "
                  "that the pipeline's arithmetic is sound to the ppm and that "
                  "what stands between it and a blind certified answer is a "
                  "peak list.  Three things are supplied -- the five "
                  "off-lattice components removed, the systematic measured "
                  "rather than assumed, the cos_theta template declared",
        measured="a = 4.156801 A, +5 ppm, M20 3266, ZERO caveats, confidence "
                 "high -- a first on real data, against -127 ppm with none of "
                 "the three.  But best_or_none() is None: the a*sqrt2 cell "
                 "(5.878605) reached high in BOTH its I and P descriptions, all "
                 "three engines finding all three cells; since WP-1449 the P "
                 "one is refuted as an index-2 superlattice of the I one "
                 "(supercell_refuted, low) and the I one still reaches high.  "
                 "The 'best_or_none() "
                 "non-None' claim recorded here before WP-1041 held only while "
                 "trial_error's scale-invariant dedup key could return one cubic "
                 "candidate per search, denying the supercells its vote -- the "
                 "flagship result was protected by a bug rather than by the "
                 "gate.  Everything that refutes the supercell is measured and "
                 "ungated: Rwp 0.100 vs 0.860/0.654, predicted_seen_fraction "
                 "1.00 vs 0.88/0.49, m_rev 2245 vs 6.8/1.9, unmatched_observed 21 "
                 "vs 168/129 (169/127 and Rwp 0.861/0.660 on 1.9.0, before "
                 "WP-2002's width twin hold moved the Le Bail checks), while the one gated detector "
                 "(predicted_but_absent) "
                 "reads 0 for all three.  Also measured: declaring the "
                 "probe-trimmed screen's own sigma_sys (0.0078, the residual the "
                 "template LEAVES) gives a window 4.9x too tight for the shift's "
                 "amplitude (0.038): the search matches uncorrected positions, "
                 "and only svd, which fits a zero error inside the search "
                 "(ze +0.033), still finds the certified cell (+5 ppm), which "
                 "one engine cannot promote past low",
        diagnostics=("!INDEX_SHIFT_ALLOWANCE",),
        features=("indexing",),
        domain="one phase (LaB6), one laboratory pattern (Cu Ka); the cell with the off-lattice components removed (an attribution probe, not a protocol)",
    ),
    # ---- the round-robin pure phases, NAC, FAP and the unknown ----------
    Claim(
        "test_acceptance_indexing",
        "test_a_short_clean_list_is_searched_ranked_and_reported_unscored",
        "qarr", ("characterisation",),
        "a pattern with too few lines to score is searched anyway, over the "
        "systems its line count supports, and reported unscored with the "
        "certified cell ranked first",
        reference="CaF2 is Fm-3m with a = 5.4631 A, and over 5-150 deg Cu Ka "
                  "that lattice yields fewer than twenty usable lines.  "
                  "Twenty is where M20 is DEFINED and where this package "
                  "scores F_N -- a scoring bar, "
                  "not a searching one (WP-1043): seventeen lines are "
                  "seventeen-fold over-determined for a cubic metric, and the "
                  "pre-1043 gate's abstention here refused a question the "
                  "engines answer at -5 ppm each when asked directly.  High "
                  "symmetry makes a pattern easy to index right up until it "
                  "makes it too sparse to SCORE -- no longer too sparse to "
                  "search",
        measured="17 usable; supports_indexing True with m20/f_n absent for "
                 "cause; four systems searched to completion; 12 candidates, "
                 "certified cell first at -18 ppm, caveats exactly "
                 "[fom_panel_reduced] so the grade holds at medium and "
                 "best_or_none() still refuses -- the capping caveat is what "
                 "keeps a 17-line high unreachable",
        diagnostics=("PEAK_LIST_TOO_SHORT",
                     "!INDEX_DATA_INSUFFICIENT"),
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_a_hexagonal_lab_pattern_recovers_its_lattice",
        "qarr", ("characterisation",),
        "a hexagonal lab pattern recovers its lattice, both engines agreeing, "
        "and supplies the third point of the extinction-caveat table",
        reference="Kihara & Donnay (1985) for ZnO wurtzite.  A LITERATURE cell "
                  "for the mineral, never a certificate for this specimen -- "
                  "brucite in the same series sits +1750 ppm from its own "
                  "literature cell, 30x the goniometer-radius floor, which is "
                  "why these rows assert lattice type and centring at a lab "
                  "d-scale level and not a ppm number",
        measured="a -217 ppm, c -185 ppm; ALL 27 usable lines indexed; M20 910; "
                 "both engines.  predicted_but_absent = 4 (the 6_3 screw and "
                 "c-glide of P 6_3 m c, invisible to the lattice hexagonal P), "
                 "which no longer costs a grade; medium since #1059 (low before) on "
                 "fom_panel_disagrees alone, so best_or_none() is None",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_a_centred_tetragonal_lattice_is_recovered_with_its_centring",
        "qarr", ("characterisation",),
        "the only row that recovers a CENTRING, and it shows which figure of "
        "merit does the choosing",
        reference="Hazen & Finger (1979) for ZrSiO4.  Two centrings of one "
                  "metric are deliberately NOT merged (engines.dedup_groups) "
                  "because they predict different numbers of lines; the panel "
                  "chooses.  The primitive twin indexes exactly as many "
                  "OBSERVED lines, so forward coverage cannot separate them -- "
                  "only coverage scored in the other direction can",
        measured="tetragonal I ranked first, a +140 ppm and c +2011 ppm, 45 of 55 "
                 "lines; the P twin indexes 45 too and loses on "
                 "predicted_seen_fraction 0.53 against 0.27.  "
                 "predicted_but_absent = 7 (4_1 screw and glides on top of the "
                 "centring); medium since #1059 (low before), best_or_none() None.  "
                 "1.9.0 read 45 of 56, "
                 "the P twin 44, and 6 absent: the peak picker's changes "
                 "before #1050 took one line from the usable list, and "
                 "WP-2002's width twin hold moved the Le Bail check",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_short_wavelength_data_is_indexed_by_the_engines_that_"
        "enumerate_nothing",
        "nac", ("characterisation",),
        "a short-wavelength pattern defeats an exhaustive box search and is "
        "still indexed, by the two engines that enumerate no box -- and the "
        "third one finding nothing is still a disagreement, so the gate "
        "declines it",
        reference="lambda = 0.4139 A to 57.4 deg gives d_min = 0.43 A, at which "
                  "a 10.25 A cubic cell exceeds engines.reflection_ceiling_ok "
                  "-- the crash guard in front of every generate_reflections "
                  "call -- so the dichotomy rejects its first box.  search_svd "
                  "sizes its prediction set from the CURRENT trial metric under "
                  "Coelho's N_c/N_o gate, and search_trial_error solves the "
                  "metric from a few base lines; neither meets that resolution",
        measured="zero boxes explored by the dichotomy, premise unchanged; svd "
                 "AND trial_error both return a = 10.2512 A, +21 ppm (+19 on 1.9.0) from the "
                 "certified 10.2510, in both the P and the I description of "
                 "identical axes.  Le Bail chooses: I predicts 0 of 837 absent "
                 "at Rwp 0.155, P predicts 80 of 1668 at Rwp 0.193.  The panel "
                 "does NOT -- borda leads with P 4-3 on margins of 0.5 % and "
                 "0.01 % against m_rev separating them 961x (1425.5 vs 1.48; "
                 "693x on 1.9.0) and m_sym 1926x (399x); pinned until 2026-09-27, when the supercell "
                 "check inverted it (WP-1449): the P description is an index-2 "
                 "superlattice of the I cell, and 1 of its 187 added lines no "
                 "extinction could remove sits on an observed line at "
                 "p0 = 0.030 (p = 1.0), so P now sits below I with "
                 "supercell_refuted.  No aggregate of the panel was needed.  I is medium "
                 "since #1059 (low before) and P low; best_or_none() None.  This row has now turned over "
                 "TWICE -- 'cannot be indexed' died in WP-1040, 'only svd can' "
                 "in WP-1041, where trial_error turned out to have reached the "
                 "cell all along and discarded it: its dedup key was scale-"
                 "invariant (every cubic candidate hashing to one entry) and "
                 "carried no centring across the centring loop, so P claimed "
                 "the metric and I was dropped unscored.  Three recorded "
                 "no-goes have died on this one dataset.  A recorded no-go "
                 "inherits the defects of the run that produced it",
        diagnostics=("INDEX_SEARCH_INCOMPLETE",),
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_the_formula_window_ranks_the_fluorapatite_cell_where_the_search_does",
        "fap", ("own_result",),
        "SearchSpec.from_formula('Ca5P3O12F', z=2), a ceiling only since "
        "WP-2030 part 2, keeps the fluorapatite cell and ranks it where the "
        "same search under the row's hand-set 600 A^3 ceiling does; 1.10.0's "
        "window (738-1153 A^3) excluded it",
        reference="the same pattern, systems and budgets searched under "
                  "fap_index's declared 600 A^3 ceiling, the in-band cell "
                  "read at that row's 500 ppm band on GSAS's FAP.EXP cell",
        measured="ranked first in both (pearl, 2026-10-30, WP-2030 part 2)"),
    Claim(
        "test_acceptance_indexing",
        "test_the_cross_code_cell_leads_because_the_engines_agree_on_it",
        "fap", ("cross_code", "characterisation"),
        "the cross-code cell is reachable, every engine agrees on it, it leads "
        "the ranking because of that agreement and not because the panel "
        "prefers it, and the gate declines it anyway",
        reference="GSAS's own converged FAP.EXP cell for this exact pattern.  "
                  "The band is 500 ppm, NOT the refinement suite's +-300: an "
                  "indexed cell has no displacement parameter and absorbs the "
                  "displacement instead, worth a measured 127 ppm on SRM 660c "
                  "and ~180 on the round-robin corundum.  The row asserts MEMBERSHIP and "
                  "REFUSAL rather than rank, because writing it as 'rank 0 is "
                  "the answer' would mean tuning the panel on a dataset whose "
                  "reference is another code's fit",
        measured="a +131 ppm, c +410 ppm, found by EVERY engine, 130 of 135 "
                 "lines (1.9.0: +123 and +414 ppm, 131 of 136, before the peak "
                 "picker's changes ahead of #1050 took one line from the "
                 "usable list).  Ranked FOURTH until WP-1046, below three cells "
                 "966-1396 ppm out that index 152 and score a higher M20 "
                 "(today's single-engine cells scoring a higher M20 are "
                 "607-1028 ppm out and index 110-119); it "
                 "leads since, because those three are one engine's and "
                 "corroboration is the ranking's first key.  The panel was NOT "
                 "touched and still prefers a wrong cell -- the row now pins "
                 "that directly.  best_or_none() None and nothing reaches high, "
                 "which is the half that did not move",
        features=("indexing",),
    ),
    Claim(
        "test_acceptance_indexing",
        "test_an_unidentified_pattern_stays_unidentified",
        "hl2", ("characterisation",),
        "the only fixture whose compound is genuinely unknown stays unknown, "
        "and is refused on merit rather than on coverage",
        reference="Every other real-data row has a known answer and measures "
                  "whether it is found; this measures the opposite half, which "
                  "no benchmark can.  The trap it guards is that forward "
                  "coverage READS like a solution -- the leaders index 73 of 74 "
                  "lines.  What refuses them is M20 an order below anything "
                  "publishable (de Wolff's own guidance is M20 > 10; the "
                  "bethanechol synchrotron set reaches 197 in this same file)",
        measured="12 candidates, none high: 10 medium and 2 low since #1059 (all low "
                 "before), M20 of the first three 4.6-4.8, none validated, "
                 "best_or_none() None; systems_searched reported and "
                 "search_complete False on two of the four, so the null is not "
                 "dressed up as an exhausted domain",
        diagnostics=("INDEX_SEARCH_INCOMPLETE",),
        features=("indexing",),
    ),
    # ---- Nd2Ru2O7: the refinable wavelength ----------------------------
    Claim(
        "test_acceptance_wavelength",
        "test_holding_both_wavelengths_costs_the_neutron_histogram",
        "ndruo_joint", ("characterisation",),
        "the problem statement, asserted: one cell for two uncalibrated "
        "wavelengths lands the whole calibration mismatch on the pattern "
        "with less leverage on the cell",
        reference="each pattern against **its own solo fit** on the same "
                  "protocol -- our own results either side of one change, so "
                  "the bar is the 10 % degradation being an order larger on "
                  "one pattern than the other, not any external value",
        measured="neutron Rwp 0.05234 alone -> 0.06216 jointly (+19 %); X-ray "
                 "0.09176 -> 0.09186 (+0.1 %), a ratio of ~170; 1.9.0 read "
                 "0.05259 -> 0.06226 (+18 %), 0.09365 -> 0.09373 and ~200",
        features=("wavelength", "joint_refinement"),
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_freeing_the_neutron_wavelength_recovers_its_fit",
        "ndruo_joint", ("characterisation",),
        "the degradation above goes away when the neutron wavelength is "
        "freed, and the X-ray pattern does not pay for it -- the SYMPTOM, "
        "recorded because a correction does not ship on an Rwp comparison",
        reference="the same three fits as the row above.  Deliberately a loose "
                  "band: two independently converged fits differ by more than "
                  "their own ftol, so the bars are 'more than half the way "
                  "back' and 'not past the solo floor', never a figure",
        measured="0.06216 held -> 0.05490 freed, against a 0.05234 solo floor: "
                 "74 % of the gap recovered; X-ray unchanged to 0.03 %; 1.9.0 "
                 "read 0.06226 -> 0.05502 against 0.05259, 75 %",
        features=("wavelength", "joint_refinement"),
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_the_refined_wavelength_is_the_solo_cell_disagreement",
        "ndruo_joint", ("prediction",),
        "the headline: the refined wavelength reproduces the cell "
        "disagreement the two patterns already showed when refined "
        "separately -- one number arrived at two independent ways",
        reference="the ratio of the two SOLO cells, computed without freeing "
                  "anything, is a prediction for how far the neutron lambda "
                  "must move.  The 20 % band is the scatter two separately "
                  "converged single-pattern fits carry, not a tolerance",
        measured="solo cells 10.342905 vs 10.340285 A = +253 ppm; refined "
                 "lambda 1.540400 -> 1.5407972(795) A = +257.9 ppm, agreeing "
                 "to 2 %; the move is 5.0x its own esd; 1.9.0 read "
                 "1.5407968(843), +257.6 ppm and 4.7x",
        features=("wavelength", "joint_refinement"),
        reference_kind="own_result",
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_the_diagnostic_reports_the_ppm_and_nothing_claims_rwp",
        "ndruo_joint", ("identity",),
        "the record field this correction ships with: WAVELENGTH_CALIBRATION "
        "fires exactly where a wavelength was refined, carries the ppm as "
        "Diagnostic.value, and is silent on the held pattern and on a fit "
        "that held both",
        reference="floating point (rel=1e-9) between the diagnostic's value "
                  "and the ppm recomputed from the row -- one measurement, two "
                  "surfaces, pinned rather than re-derived",
        measured="one diagnostic, level info, value +257.9 ppm (+257.6 on "
                 "1.9.0), where "
                 "pattern.1.instrument.source.lines.0.wavelength; zero on "
                 "pattern 0 and zero on the both-held fit",
        diagnostics=("WAVELENGTH_CALIBRATION",),
        features=("wavelength", "joint_refinement"),
    ),
    Claim(
        "test_acceptance_wavelength", "test_the_cell_belongs_to_the_synchrotron",
        "ndruo_joint", ("cross_code", "characterisation"),
        "holding the X-ray wavelength hands the cell to the X-ray pattern "
        "-- the accuracy hierarchy in action -- and the result agrees with the "
        "published combined refinement",
        reference="the X-ray SOLO cell to 5e-6 relative (our own result, the "
                  "claim being that the joint cell lands ON it rather than "
                  "between the two), and the published a = 10.342312(8) A "
                  "under a 2e-4 relative band.  The published band is NOT "
                  "claimed: this is a single-phase fit against a refinement "
                  "carrying 0.5(1) mol % RuO2 and a modelled lambda/2 "
                  "second-order contribution, neither of which rietx does",
        measured="joint a = 10.342904(48) A, on the solo 10.342905 and +57 ppm "
                 "above the published value; x(O 48f) 0.33001(41) against a "
                 "published 0.33012(7), inside its own esd; 1.9.0 read "
                 "10.342904(51) and 0.32994(43)",
        features=("lattice_metric", "joint_refinement"),
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_swapping_which_wavelength_is_held_measures_the_same_ratio",
        "ndruo_joint", ("prediction", "identity"),
        "the sharpest statement of the physics: a joint fit determines the "
        "RATIO of the two wavelengths, so which one is called 'the "
        "calibration error' is a choice of what to hold and not a result",
        reference="eq. pos-lambda-cell, which says the two runs are one fit in "
                  "two parameterisations.  Bars: the two ppm figures agree to "
                  "2 % of the effect, every per-pattern Rwp to 2e-3 relative "
                  "and the shared x(O) to 1e-5 absolute",
        measured="+257.9 ppm holding the X-ray against -256.9 ppm holding the "
                 "neutron -- 0.9 ppm apart on an effect of 258 (0.35 %); both "
                 "patterns' Rwp agree to 6e-5 relative, x(O) to 1.5e-6.  "
                 "1.9.0 read +257.6 and -256.7 ppm (0.34 %), Rwp identical to "
                 "5 decimals and x(O) to 1.2e-6",
        features=("wavelength", "joint_refinement"),
        reference_kind="own_arithmetic",
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_the_neutron_widths_leave_one_esd_at_every_start",
        "ndruo_joint", ("prediction", "identity"),
        "issue #831's platform split, reproduced on one machine: x's esd is "
        "one number however the start is nudged at the size of two "
        "platforms' arithmetic, with y on its old floor of 0 and since "
        "WP-2002 with y free",
        reference="the esd the width column gives when taken in physical "
                  "units and chained by dp/du, computed by WP-1929 at three "
                  "softplus stopping points before WP-1938 refined in those "
                  "units (0.0098437, 1e-4 relative), and the spread across "
                  "four nudged starts under 1e-6 relative",
        measured="0.0098437 at nudges 0, +-1e-14, 2e-14 (eight nudges spread "
                 "4e-8 relative, macOS arm64); y = 0 +- 0.018101, at_bound. "
                 "The pre-1938 tree gives 0.00322, Linux's figure. Since "
                 "WP-2002: 0.0102922 at four starts, spread 2.2e-9 (1.5e-9 "
                 "when WP-2002 measured it), y = -0.0210949(191) off any bound. "
                 "Since WP-1944 (extinction opt-in, none declared here): "
                 "0.0103546 at four starts, spread 2.8e-9 on macOS arm64 and "
                 "1.5e-9 on Linux, y = -0.0216150(193) off any bound; declaring "
                 "extinction returns 0.0102922 to every digit",
        features=("esds", "joint_refinement"),
        reference_kind="own_arithmetic",
    ),
    Claim(
        "test_acceptance_wavelength",
        "test_a_width_on_its_floor_has_a_one_sided_profile_interval",
        "ndruo_joint", ("characterisation",),
        "the neutron fit's Lorentzian y on a floor of 0 (the caller's since "
        "WP-2002) gets a one-sided "
        "profile interval: the bound is one end, and the other lies where "
        "the data's chi2 has risen by chi2_1(0.90) x chi2_red x f^2, inside "
        "the sqrt(2.706) esd a stationary floor would give, because the "
        "data press y against the floor",
        reference="the threshold itself for where the end lies (1 % of it), "
                  "and the stationary-floor end sqrt(2.706) x 0.018101 = "
                  "0.0298 (x 0.018997 = 0.0312 since WP-2002) as a ceiling "
                  "that LM's active set (the gradient "
                  "at 0 points out of the range) says the end must sit "
                  "under; the value is pinned at ten times its own solve "
                  "tolerance, 1e-3 esd",
        measured="upper end 0.0166098 (0.558 of 0.0298), Delta chi2 there "
                 "0.0044 under a cut of 21.343, 19 refits, 3 s; the same to "
                 "5e-10 relative at six starts nudged by 1e-14 (macOS "
                 "arm64), on 1.9.0.  Since WP-2002 left U and V unfloored "
                 "and Y's floor to the caller: 0.0164535 (0.527 of 0.0312, "
                 "the esd now 0.018997), Delta chi2 there 0.0069 over a cut "
                 "of 21.048, 10 refits",
        features=("esds", "joint_refinement"),
    ),
    Claim(
        "test_acceptance_wavelength", "test_the_fits_render",
        "ndruo_joint", ("ceiling",),
        "the per-pattern obs/calc/diff renderings exist, so the fit can be "
        "looked at rather than only summarised",
        reference="existence, not a number -- a ceiling row",
        measured="two PNGs written to tests/output/, mg090_joint_hist0.png and "
                 "mg090_joint_hist1.png",
    ),
    # ---- instrument_calibrate on two synchrotron standards (WP-2358) ----
    Claim(
        "test_acceptance_calibrate", "test_the_wavelength_from_silicon",
        "si640c", ("cross_code", "characterisation"),
        "instrument_calibrate with SRM 640c from the standards library refines "
        "the wavelength, and the row reports its mismatch from the one the "
        "beamline states, with no pass bar",
        reference="the scan header's 0.412359 A, whose uncertainty is not "
                  "stated, and XND 1.42's +41.4 +- 0.9 ppm from it on the same scan "
                  "under its own asymmetry function.  The mismatch is reported "
                  "and not judged; the pin is on rietx's own value, for drift",
        measured="+30.3 ppm from the header, esd 7.3 ppm, FCJ asymmetry with "
                 "S/L = H/L refined, 1.997-49.996 deg; Rwp 0.0905, GoF 1.49.  "
                 "With H/L held at 0: +18.5, esd 9.1, Rwp 0.0896",
        features=("wavelength",),
    ),
    Claim(
        "test_acceptance_calibrate",
        "test_the_wavelength_from_lanthanum_hexaboride",
        "srm660a_capillary", ("cross_code", "characterisation"),
        "instrument_calibrate with SRM 660a from the standards library refines "
        "the wavelength, and the row reports its mismatch from the one the "
        "beamline states, with no pass bar",
        reference="the .prm's 0.4131280 A, which the beamline calibrated on "
                  "SRM 660a, so the row compares two programs' answers on one "
                  "standard.  The mismatch is reported and not judged; the pin "
                  "is on rietx's own value, for drift",
        measured="-7.1 ppm from the .prm, esd 1.1 ppm, FCJ asymmetry with "
                 "S/L = H/L refined, 3-60 deg; Rwp 0.0810, GoF 1.33.  "
                 "With H/L held at 0: -10.0, esd 1.3, Rwp 0.0808",
        features=("wavelength",),
    ),
    # ---- Si SRM 640c: the single-pattern refinable wavelength ----------
    Claim(
        "test_acceptance_si640c",
        "test_the_protocol_is_sane_and_states_what_differs_from_xnd",
        "si640c", ("identity", "ceiling"),
        "Rexp lands in the right neighbourhood of XND's on the same channels, "
        "and the grid is XND's exactly -- the protocol check before any refined "
        "number is compared",
        reference="the file's own 47999-point grid (XND's SIZE) as the identity "
                  "bar; Rexp is only asked to sit in the counting-statistics "
                  "band both codes see (~0.06-0.07), not matched to XND's "
                  "0.065, because rietx's free set and effective-N differ.  The "
                  "two modelled differences from XND -- a P-spline background "
                  "vs eleven interpolated points, FCJ asymmetry vs A_T2 -- are "
                  "declared in the docstring, which is the cross-code tier's "
                  "requirement",
        measured="Rexp 0.0609 against XND's 0.065; 47999 channels exactly; "
                 "converged, GoF 1.35 (1.36 on 1.9.0)",
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_refined_wavelength_recovers_xnds_calibration_error",
        "si640c", ("cross_code", "characterisation"),
        "on XND's own 2-50 deg range the refined lambda moves +30 ppm off the "
        "beamline's stated value and agrees with XND within the one modelled "
        "difference -- the FCJ-vs-A_T2 asymmetry convention",
        reference="XND 1.42's converged lambda 0.412376076 +- 0.000000379 A "
                  "(+41.4 ppm off the header's 0.412359), cell held.  The band "
                  "to XND is 18 ppm -- the MEASURED FCJ-vs-A_T2 convention "
                  "difference with headroom, NOT a truth claim: lambda sits on "
                  "a rho = -0.9 ridge with zero, and which point is picked is "
                  "set by the low-angle asymmetry model the two codes spell "
                  "differently.  The move off nominal is the calibration error, "
                  "asserted resolved (>4 sigma) and in XND's sign and order",
        measured="lambda = 0.412371546 A, esd 4.7 ppm; +30.4 ppm off nominal "
                 "(6.5 sigma), -11.0 ppm from XND; Rwp 0.0823, GoF 1.35 "
                 "(1.9.0 read 0.412371535, 4.6 ppm, 6.6 sigma, 0.0826 and "
                 "1.36).  "
                 "Background choice moves it <0.1 ppm and dispersion is inert "
                 "(Si far above its edge), so the residual is the asymmetry "
                 "convention alone -- the next row proves it",
        features=("wavelength", "axial_divergence"),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_symmetric_window_recovers_xnd_to_sub_ppm",
        "si640c", ("prediction", "characterisation"),
        "restricting to the symmetric peaks -- where neither code applies a "
        "consequential asymmetry correction -- collapses the disagreement with "
        "XND to sub-ppm, proving the full-range gap is the convention and "
        "nothing else",
        reference="the prediction written before the fit: if the 11 ppm "
                  "full-range gap is FCJ-vs-A_T2 and not a real lambda "
                  "difference, dropping everything below the (111) at 7.54 deg "
                  "must recover XND.  The band is 3 ppm against XND's "
                  "0.412376076; this is the asymmetry-model-free determination, "
                  "recorded as such rather than as XND's exact protocol (it is "
                  "not -- the low-angle channels XND kept are excluded here)",
        measured="lambda +41.0 ppm off nominal, -0.4 ppm from XND, now resolved "
                 "at 43 sigma because the low-angle region was the whole "
                 "source of the lambda~zero indeterminacy; Rwp 0.0724; 1.9.0 "
                 "read 35 sigma and Rwp 0.0736, before WP-2002's closing "
                 "stage (#1085)",
        features=("wavelength", "axial_divergence"),
        reference_kind="another_code",
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_wavelength_calibration_diagnostic_fires_once_and_reports_"
        "the_ppm",
        "si640c", ("identity",),
        "WAVELENGTH_CALIBRATION fires exactly once where lambda was refined, "
        "names the scoped path, carries the ppm as Diagnostic.value, and is "
        "silent on the fit that held lambda",
        reference="floating point (rel=1e-9) between the diagnostic's value and "
                  "the ppm recomputed from the refined lambda -- one "
                  "measurement, two surfaces, pinned rather than re-derived; "
                  "and set membership for the silence on the held fit",
        measured="one diagnostic, level info, value +30.4 ppm, where "
                 "instrument.source.lines.0.wavelength; zero on the lambda-held "
                 "fit",
        diagnostics=("WAVELENGTH_CALIBRATION",),
        features=("wavelength",),
    ),
    Claim(
        "test_acceptance_si640c", "test_biso_is_positive_and_agrees_with_xnd",
        "si640c", ("cross_code",),
        "the one structural parameter comes back positive and within a fraction "
        "of a combined sigma of XND's",
        reference="XND's Biso(Si) 0.438984 +- 0.001711 A^2.  Both codes carry "
                  "Berar-Lelann inflated esds -- XND's Berar is the same one "
                  "rietx implements -- so this is a genuine sigma-distance, "
                  "bounded at 2 combined sigma.  Positivity is its own claim: "
                  "the prior bad-intensity-model attempt drove Biso negative",
        measured="Biso 0.42188(1897) against 0.438984(1711), 0.90 combined "
                 "sigma; positive (0.42198(1880) on 1.9.0)",
        features=("displacement_parameters",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_lambda_zero_correlation_is_high_but_below_the_guard",
        "si640c", ("characterisation",),
        "lambda~zero is reported high-but-below-guard as XND found it, the fit "
        "raises no HIGH_CORRELATION, and nothing sits at |rho| -> 1",
        reference="XND printed lambda~zero = -0.897; d = lambda/(2 sin theta) "
                  "makes the ridge real and correct, not a defect.  The checks "
                  "are that it appears in top_correlations near XND's value, "
                  "that no pair reaches the 0.98 guard (so HIGH_CORRELATION is "
                  "silent), and that the tied FCJ pair leaves nothing at "
                  "|rho| -> 1 -- freeing S/L and H/L both would sit at -1.000",
        measured="lambda~zero -0.920 (XND -0.897); zero~axial +0.914 (XND "
                 "zero~asym +0.941); no HIGH_CORRELATION; max |rho| < 0.98",
        diagnostics=("!HIGH_CORRELATION",),
        features=("wavelength",),
    ),
    Claim(
        "test_acceptance_si640c", "test_the_held_cell_is_the_certificate",
        "si640c", ("certificate", "identity"),
        "the held cell IS the certificate value -- the anchor of the whole "
        "protocol, asserted as the identity it is rather than measured",
        reference="NIST SRM 640c certificate a = 5.4311946 +- 0.0000092 A at "
                  "22.5 C.  Held, not refined: holding a certified cell is what "
                  "turns a free lambda into a calibration measurement.  The "
                  "answer lists no cell row, since a result carries only what "
                  "the fit could move (WP-1999); no stage's free set holds a "
                  "cell path, and the parameter table ties b and c to a, so "
                  "this is an identity bar (exact).  XND held 5.4311948, 0.4 "
                  "ppm above, negligible against every band here and stated "
                  "in the docstring",
        measured="no cell row in the answer and none in any stage's free "
                 "set; cell.a, cell.b and cell.c in the parameter table all "
                 "exactly 5.4311946 A, b and c tied to a",
        domain="one phase (Si), the NIST SRM 640c cell held at its certified value, so the bar is an identity",
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_sample_broadening_is_positive_and_finite",
        "si640c", ("characterisation",),
        "the Lorentzian sample broadening refines to positive, finite terms, "
        "and is explicitly NOT compared to NIST's certificate coefficients",
        reference="SRM 640c's Information Values give a Lorentzian FWHM "
                  "0.0065(5)/cos theta + 0.0086(6) tan theta, which map "
                  "unit-for-unit onto lor_size and lor_strain -- but by "
                  "CONVENTION only.  NIST's split is a fundamental-parameters "
                  "analysis at its own Cu Ka instrument, so the "
                  "instrument/sample division differs from this "
                  "Caglioti-plus-Lorentzian model at 11-BM; the claim is "
                  "positivity and finiteness, with the NIST numbers a NOTE and "
                  "never a bar (no equality is asserted)",
        measured="lor_size 0.0023(2), lor_strain 0.0150(12) deg2theta (0.0149 "
                 "on 1.9.0) -- the "
                 "same order as NIST's 0.0065/0.0086, the split apportioned "
                 "differently; both positive and finite",
        features=("size_strain",),
    ),
    # ---- the manual's background-peak worked example, on this same scan ----
    # docs/docs/concepts/parameters.md rests its "Humps" comparison on
    # these two rows.  The specimen sits in a Kapton capillary and the container
    # has an amorphous halo near 5 deg 2theta; the protocol is the `full` fit
    # above with the P-spline swapped for a low-order Chebyshev.
    Claim(
        "test_acceptance_si640c",
        "test_one_hump_beats_three_more_polynomial_terms",
        "si640c", ("own_result", "ceiling"),
        "one background peak buys more Rwp than three extra Chebyshev terms "
        "buy, at the same parameter cost -- which is the only form in which "
        "an Rwp improvement from a free position/height/width is evidence",
        reference="this package's own arms under one fixed protocol: three "
                  "fits differing only in how three parameters are spent "
                  "(Chebyshev-3, Chebyshev-3+peak, Chebyshev-6).  Not "
                  "referenced to any external number -- the identification of "
                  "the feature is separate evidence (11-BM's published empty-"
                  "Kapton blank and air-scatter scans, provenance in "
                  "tests/data/README.md, neither committed nor read here)",
        measured="Rwp 0.120051 -> 0.082134 with the peak (-31.6 % relative) "
                 "against 0.088232 with three more polynomial terms "
                 "(-26.5 %); the bar is a 1.15x margin on the ordering and "
                 "the measured ratio is 1.19x.  Biso(Si) 0.413(64) -> "
                 "0.421(10), GoF 1.9708 -> 1.3484, zero HIGH_CORRELATION.  "
                 "1.9.0 read 0.119977 -> 0.082503 against 0.088596, Biso "
                 "0.414(65) and GoF 1.9695 -> 1.3544",
        diagnostics=("!HIGH_CORRELATION",),
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_peak_is_diffuse_by_three_orders_and_frees_the_structural_esd",
        "si640c", ("characterisation", "own_result"),
        "the fitted term is a *background* term -- its width comes from "
        "disorder and not from the goniometer -- and describing it returns "
        "precision to the structural parameters rather than moving them",
        reference="the instrumental FWHM at the peak's own position from "
                  "CompiledModel.instrument_fwhm_deg -- the same function "
                  "RefinementResult.hump_width_ratios "
                  "divides by, called rather than re-derived, so the two "
                  "stay equal if a later revision frees the Lorentzian X/Y this "
                  "protocol holds at zero -- and the peak-free arm's own esds.  "
                  "The refined *position* is deliberately NOT referenced to the "
                  "halo: a symmetric Gaussian over 2-50 deg also absorbs the "
                  "residual direct-beam rise, so it lands at 4.16(9) deg where "
                  "the envelope reads 4.98 deg, and the band here is wide "
                  "enough to say so",
        measured="FWHM 5.607(223) deg against an instrumental 0.00347 deg at "
                 "4.162 deg -- 1618x, against a bar here of 1000x; Biso(Si) "
                 "esd falls 6.4x and lambda's 6.3x while "
                 "neither value moves by 0.12 of the wider esd.  1.9.0 read "
                 "5.567(220) at 4.178 deg, 1608x, 6.5x and 6.4x, and 0.11",
        features=("extra_components",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_chebyshev6_arm_relaxes_the_peak_onto_the_envelope",
        "si640c", ("characterisation", "own_result"),
        "the fitted peak and the polynomial describe overlapping freedom, so a "
        "higher-order background changes what the peak's parameters mean -- "
        "which is why the manual's rule is to declare a peak *instead of* extra "
        "polynomial terms, not on top of them",
        reference="this package's own two peak arms under the one protocol: the "
                  "Chebyshev-3 arm, whose short polynomial cannot take the "
                  "residual direct-beam rise, against the Chebyshev-6 arm, whose "
                  "can.  Not referenced to any external number -- the halo's "
                  "position is separate evidence (the blank and the envelope)",
        measured="the peak moves from 4.16(9) deg / 5.61(22) deg with three "
                 "Chebyshev terms onto the envelope at 5.238(31) deg and "
                 "narrows to 1.92(8) deg with six, while Rwp moves only "
                 "0.082134 -> 0.076711; zero HIGH_CORRELATION in either "
                 "arm.  1.9.0 read 4.18(9) / "
                 "5.57(22), 5.245(32) and 1.94(8), Rwp 0.082503 -> 0.077152",
        diagnostics=("!HIGH_CORRELATION",),
        features=("background_curve", "extra_components"),
    ),
    # ---- the measured blank: the same container, scanned empty (WP-1309) ----
    # The rows above fit the container's halo with three free parameters; these
    # measure it.  11BM_Kapton.xy is run 4736 from the same beamtime with the
    # specimen taken out, committed 2026-09-17 and provenanced in
    # tests/data/README.md.  The protocol is the Chebyshev-3 arm above with the
    # polynomial replaced by the blank plus the same polynomial.
    Claim(
        "test_acceptance_si640c",
        "test_a_measured_blank_beats_the_polynomial_and_the_fitted_hump",
        "si640c", ("own_result", "ceiling"),
        "a background shape somebody measured with the sample out, declared "
        "and not fitted, beats both the polynomial that cannot describe it and "
        "the three-parameter hump that can -- which is the case for scanning a "
        "blank at all",
        reference="this package's own three arms under the one protocol "
                  "(Chebyshev-3, Chebyshev-3 + one hump, Chebyshev-3 + the "
                  "declared blank), scored on ONE weight -- the specimen's own "
                  "sigma -- because a measured background's esds move the "
                  "weight and an Rwp column across arms that declare different "
                  "curves is not otherwise a ranking",
        measured="Rwp 0.120051 (bare polynomial) -> 0.082134 (fitted hump, "
                 "three free parameters) -> 0.078843 (declared blank, none), "
                 "all under the specimen's sigma; zero HIGH_CORRELATION; "
                 "1.9.0 read 0.119977 -> 0.082503 -> 0.079310",
        diagnostics=("!HIGH_CORRELATION",),
        features=("measured_background",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_refined_scale_rejects_the_only_value_the_code_could_express",
        "si640c", ("own_result",),
        "the fraction of the blank that reached the specimen scan is a "
        "measurement, and it is not 1.0 -- the value this package could "
        "express before the scale field existed",
        reference="issue #171's hand-set scan of the same two files, rerun as "
                  "this module's `blank_scan` fixture: the refined scale is "
                  "checked against the minimum a caller had to find by hand.  "
                  "Not an external number -- the monitor normalisation and the "
                  "specimen's attenuation of the container are not separately "
                  "known here, and the WP records the angle-dependence a "
                  "constant scale cannot carry",
        measured="scale 0.8413(107): the hand-set minimum 0.85 is 0.8 esd "
                 "away and unity 14.8 esd; Rwp falls 0.073609 -> 0.073393 "
                 "under its own sigma and 0.078843 -> 0.076946 under the "
                 "specimen's.  Biased low as the synthetic fixture predicted "
                 "(regression dilution, this blank's sigma/I is 8-17 %).  "
                 "1.9.0 read 0.8374(113), 1.1 and 14.3 esd, 0.074011 -> "
                 "0.073748 and 0.079310 -> 0.077327",
        features=("measured_background",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_hand_set_scan_puts_the_minimum_where_the_scale_landed",
        "si640c", ("own_result",),
        "the minimum in the scale is *interior*, so an additive polynomial "
        "cannot reach it however many terms it is given -- the whole reason a "
        "measured curve needs a multiplier",
        reference="issue #171's own experiment, rerun in the issue's own "
                  "weighting (the blank's esd column dropped, since it "
                  "measured this before `fixed_sigma` existed) at three "
                  "hand-set scales",
        measured="Rwp 0.077626 / 0.076929 / 0.078755 at s = 0.75 / 0.85 / "
                 "1.00; unity costs 2.4 % of Rwp where the issue measured "
                 "2.2 %, and the refined scale lands inside the bracket; "
                 "1.9.0 read 0.077949 / 0.077315 / 0.079219 and 2.5 %",
        features=("measured_background",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_a_longer_polynomial_eats_the_measured_scale",
        "si640c", ("characterisation", "own_result"),
        "an additive polynomial and a multiplicative scale share the "
        "background's level, so a longer polynomial walks the measured scale "
        "away while Rwp improves -- a lower Rwp does not make a scale more "
        "nearly measured",
        reference="this module's two free-scale arms, three Chebyshev terms "
                  "against six, scored on one common weight.  The same walk "
                  "was measured on a synthetic blank in "
                  "test_background_measured.py (0.8315 on two terms to 0.6479 "
                  "on six); this row is that mechanism on data nobody built",
        measured="scale 0.8413(107) on three terms, 0.6935(192) on six -- 6.7 "
                 "combined esds apart and away from the hand-set minimum -- "
                 "while Rwp under one weight *prefers* the six-term arm "
                 "(0.075953 against 0.076946); 1.9.0 read 0.8374(113), "
                 "0.6935(196), 6.3 and 0.076381 against 0.077327",
        features=("background_curve", "measured_background"),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_the_blank_widens_the_weight_it_is_judged_by",
        "si640c", ("characterisation",),
        "a measured background carries counting statistics, they enter the "
        "weight as sigma^2 + s^2 sigma_f^2, and Rwp is therefore a function of "
        "the declared scale -- so a column of Rwp down a scan of scales is not "
        "a ranking and every comparison needs one common sigma",
        reference="one arm's own residual under two weights -- its own sigma "
                  "and the specimen's alone -- so nothing about the fit "
                  "changes between the two numbers",
        measured="the held arm reads 0.073609 against its own sigma and "
                 "0.078843 against the specimen's, 7.1 % of the number being "
                 "weighting rather than fit (0.074011, 0.079310 and 7.2 % on "
                 "1.9.0); down the scan the sigma-weighted "
                 "minimum sits at s = 0.90 where the common-weight minimum is "
                 "at 0.85, which is where the refined scale is",
        features=("measured_background",),
    ),
    Claim(
        "test_acceptance_si640c", "test_the_blank_arms_render",
        "si640c", ("ceiling",),
        "both blank arms render, including a window framed below the (111) so "
        "the halo is the only thing in the picture -- a correction that acts "
        "on 5 % of the range can be looked at rather than only summarised",
        reference="existence, not a number -- a ceiling row",
        measured="four PNGs to tests/output/si640c_blank_{held,free}[_halo].png",
    ),
    # ---- the manual background on the same scan (WP-2382) ----
    # Points clicked on troughs, a natural cubic spline through them.  The
    # reference curve is the measured-blank arm above (run 4736 at its refined
    # scale plus three Chebyshev terms), whose level is itself fitted: these
    # rows verify the manual background and validate nothing (GAPS).
    Claim(
        "test_acceptance_si640c",
        "test_refined_points_across_the_halo_follow_the_measured_blank",
        "si640c", ("own_result",),
        "seventeen refined points, six of them across the container halo, "
        "draw the curve the measured blank draws, and the structural answer "
        "and its esds are the blank arm's",
        reference="this package's measured-blank arm on the same channels "
                  "(run 4736 at its refined scale 0.84 plus three Chebyshev "
                  "terms), read in 1 deg bins since the blank's own sigma/I is "
                  "8-17 % a channel.  That curve's level is fitted, so it is "
                  "another result of this package and not a measurement",
        measured="1 deg bins: rms 4.41 % over 2-50 deg, every halo bin "
                 "(2-7 deg) within 8.64 % (bar 10 %), the largest bin 14.8 % "
                 "at 7-8 deg; Biso 0.42428(442) against 0.42165(426), 0.6 of "
                 "its esd; lambda +30.67(110) ppm against +30.55(105); "
                 "Berar-Lelann 3.13 against 2.98.  [dev] venv, win32 x86-64",
        features=("manual_background",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_evenly_spaced_points_miss_the_halo_and_inflate_the_esds",
        "si640c", ("characterisation", "own_result"),
        "the curve follows only what the points sample: twelve even points "
        "pass under the halo, which leaves Biso where it was and widens its "
        "esd through the serial correlation of the residual",
        reference="the seventeen-point arm and the measured-blank arm on the "
                  "same channels; the mechanism is the Berar-Lelann factor "
                  "each fit reports (Statistics.esd_inflation)",
        measured="the click aimed at 6.36 deg lands at 7.81 deg, past the "
                 "(111), so no point lies in the halo; "
                 "halo bins 23.3 % under at 5 deg, rms 17.3 % against 4.4 %; "
                 "Biso 0.42267(1935), within its esd of the blank arm; esd "
                 "4.4x the seventeen-point arm's, Berar-Lelann 11.61 against "
                 "3.13.  [dev] venv, win32 x86-64",
        features=("manual_background",),
    ),
    Claim(
        "test_acceptance_si640c",
        "test_held_clicked_points_are_read_and_none_is_named",
        "si640c", ("characterisation", "own_result"),
        "on a sharp synchrotron pattern, held clicked points are named as "
        "held, each reading sits near zero, and none is named above the data",
        reference="the held-point reading's own definition (the mean of "
                  "(obs - calc)/sigma over 21 channels, in standard errors) "
                  "recomputed from the result's arrays, against the warning's "
                  "cut of -15; Biso against the measured-blank arm",
        measured="17 of 17 heights held; the lowest reading -0.8; no "
                 "BACKGROUND_POINT_ABOVE_DATA; Biso 0.41633(1321) against "
                 "0.42165(426), 0.4 of its esd; the held curve passes under "
                 "the halo's crest, which the difference curve shows and no "
                 "point reading does.  [dev] venv, win32 x86-64",
        diagnostics=("BACKGROUND_POINTS_HELD", "!BACKGROUND_POINT_ABOVE_DATA"),
        features=("manual_background",),
    ),
    Claim(
        "test_acceptance_si640c", "test_the_manual_arms_render",
        "si640c", ("ceiling",),
        "the three manual arms render, each with the halo window below the "
        "(111)",
        reference="existence, not a number -- a ceiling row",
        measured="six PNGs to tests/output/si640c_manual_{halo,even,held}"
                 "[_halo].png",
    ),
    Claim(
        "test_acceptance_si640c", "test_the_fit_renders",
        "si640c", ("ceiling",),
        "the obs/calc/diff rendering exists, so the fit can be looked at rather "
        "than only summarised",
        reference="existence, not a number -- a ceiling row",
        measured="one PNG written to tests/output/si640c_full.png",
    ),
    # ---- Cr2WO6 on HB-2A: WP-1327's magnetic moment and its null ----
    Claim(
        "test_acceptance_magnetic", "test_the_4k_moment_is_supported_and_lies_along_a",
        "cr2wo6_hb2a", ("characterisation", "ceiling"),
        "below T_N a moment under BNS 58.395 is reported supported, along a, "
        "and removes about half of the nuclear-only misfit",
        reference="no certified moment exists; the band 1.9-2.3 mu_B is an "
                  "envelope around GSAS-II's own 2.121 +/- 0.019 on the "
                  "tutorial's steps (a black-box run, protocol NOT adopted) "
                  "and the 2026-09-23 re-run's 2.078 +/- 0.066 from the "
                  "tutorial's ICSD start -- never a cross-code bar",
        measured="|m| 2.125 +/- 0.045 mu_B (47 sigma, bar 10), a-component "
                 "0.9994 of |m|; Rwp 0.1047 against 0.2035 nuclear-only "
                 "(bar 0.65x); 1.9.0 read 2.124 +/- 0.043 (50 sigma), 0.9998 "
                 "and Rwp 0.1042, before WP-2002's closing stage (#1085)",
        features=("magnetic_structure",),
    ),
    Claim(
        "test_acceptance_magnetic", "test_the_4k_moment_does_not_depend_on_its_in_plane_seed",
        "cr2wo6_hb2a", ("own_result",),
        "seeded along a or along b, the 4 K fit lands on the same moment",
        reference="the same protocol from the other in-plane seed",
        measured="|m| agrees to 1.2e-8 mu_B (2.6e-7 esd; bar 0.1 esd); Rwp to "
                 "1.6e-12 relative; 8.4e-6 and 2.8e-9 on 1.9.0, before "
                 "WP-2002's closing stage (#1085)",
        starts=2,
        features=("magnetic_structure",),
    ),
    Claim(
        "test_acceptance_magnetic", "test_the_150k_null_finds_no_moment",
        "cr2wo6_hb2a", ("characterisation",),
        "above T_N the same moment model is reported unsupported and does not "
        "move Rwp -- WP-1327's null, the one check separating no moment from "
        "a small invented one",
        reference="the nuclear-only fit to the same 150 K pattern; the claim "
                  "is inadmissibility (supported is False), not a value",
        measured="|m| 0.067 +/- 0.330 mu_B (0.20 sigma, bar 3); Rwp 0.099241 "
                 "against 0.099242 nuclear-only, 1.1e-5 relative (bar 1e-3 "
                 "relative), both fitted with no closing stage; with one on "
                 "the null alone, 1e-14 start nudges read 1.2e-3 at some "
                 "starts, which was the closing stage (WP-2036, 2026-10-25, "
                 "macOS arm64; Linux deff4c301). The esd grows as the modulus shrinks, since the "
                 "moment's column vanishes at zero.  1.9.0's LM read the same "
                 "0.067 +/- 0.330 at 1.1e-5, the protocol having had no "
                 "closing stage then either; TRF stopped at 0.067 +/- 0.83; "
                 "the esd read 3.24 before WP-1929 left the stationary polar "
                 "angle out of the covariance",
        features=("magnetic_structure",),
    ),
    # ---- LaMnO3 on BT-1: WP-1327's second dataset, k = 0 ----
    Claim(
        "test_acceptance_magnetic_lamno3", "test_the_50k_moment_is_supported_and_lies_along_a",
        "lamno3_bt1", ("characterisation", "ceiling"),
        "under Pn'ma' (BNS 62.448) a Mn3+ moment is reported supported, along "
        "a with My held at zero as the tutorial holds it, below the spin-only "
        "ceiling, and removes about half of the nuclear-only misfit",
        reference="no reference magnitude: the tutorial quotes none.  The "
                  "band's ceiling is Mn3+'s spin-only gS = 4 mu_B; its floor "
                  "of 3.3 mu_B sits under every protocol variant measured "
                  "(3.54-3.56 mu_B with the axial or Lorentzian widths freed "
                  "or held) -- never a literature value",
        measured="|m| 3.560 +/- 0.043 mu_B (82 sigma, bar 10; 10.2 esd under "
                 "4 mu_B, bar 3), m = (3.546, 0, 0.317) mu_B: a-component "
                 "0.996 of |m| (bar 0.98); the polar angle ends 0.089 rad "
                 "from 90 deg, where the symmetry fixes it, and has no esd "
                 "(MOMENT_ANGLE_STATIONARY; it read 1.5 esd from 90 deg "
                 "before WP-1929); Rwp 0.0629 against 0.1379 nuclear-only "
                 "(bar 0.6x).  1.9.0 read 3.558 +/- 0.044, (3.543, 0, "
                 "0.325), 0.091 rad and Rwp 0.0631 against 0.1381",
        features=("magnetic_structure",),
    ),
    Claim(
        "test_acceptance_magnetic_lamno3", "test_pn_ma_beats_pnma_at_the_tutorials_pair",
        "lamno3_bt1", ("characterisation",),
        "the tutorial's discrimination: both candidate groups carry a "
        "supported moment, along a under Pn'ma' and along c under Pnma, and "
        "Pn'ma' fits better, overall and at the pair of lines at 33.3 and "
        "34.4 deg 2theta the tutorial names",
        reference="the Pnma fit on the same protocol.  The tutorial reads the "
                  "same pair and reports Rwp ~8.7 % against ~10 % at its "
                  "Step 7, a protocol not adopted here",
        measured="Rwp 0.0629 against 0.0842 (ratio 0.75, bar 0.85); chi2 over "
                 "32.8-35.0 deg 66 against 2709 (ratio 0.024, bar 0.1); Pnma "
                 "|m| 3.337 +/- 0.069 mu_B, c-component 0.997 of |m| "
                 "(bar 0.98); 1.9.0 read 0.0631 against 0.0844, 67 against "
                 "2711 (0.025) and 3.335",
        features=("magnetic_structure",),
    ),
    # ---- SRM 1976a plate: the spherical-harmonics texture against TOPAS --
    Claim(
        "test_acceptance_srm1976a_texture",
        "test_the_result_records_the_range_cut_below_20_degrees",
        "srm1976a_plate", ("identity", "characterisation"),
        "the result's fit_range restates the suite's limits (the upper one "
        "clipped to the scan's end) and reports the stretch below 20 deg with "
        "its share of the counts and its level at the cut (WP-2075)",
        reference="the file's own first and last channels and the suite's "
                  "limits (identity); statistics.n_points; the level at the "
                  "cut against the fitted channels' median, and no corundum "
                  "reflection listed below the cut (characterisation)",
        measured="11793 of 13528 points; below 20 deg: share 0.225, level "
                 "at the cut 2.80x the fitted median",
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_the_protocol_matches_before_any_number_is_compared",
        "srm1976a_plate", ("cross_code", "ceiling"),
        "Rexp reproduces TOPAS's, so both codes fitted the same channels under "
        "the same weights before any coefficient is compared",
        reference="Rexp depends on the data, the weights and the free-parameter "
                  "count only; TOPAS records r_exp 5.24587644 % over start_X 20 "
                  "with 33 refined parameters",
        measured="Rexp 0.0524721 against 0.0524588, 2.5e-4 relative; 11793 "
                 "channels, 27 free parameters.  The gap is the parameter "
                 "count and nothing else: Rexp goes as sqrt(N - P), and "
                 "(11793 - 27)/(11793 - 33) puts the ratio at 1 + 2.55e-4",
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_c20_and_c40_agree_with_topas_with_no_conversion",
        "srm1976a_plate", ("cross_code", "ceiling"),
        "Phase.texture's C2,0 and C4,0 equal TOPAS's y20 and y40 with no "
        "conversion factor, under TOPAS's protocol (cell held, ψ = 0)",
        reference="the committed .inp's own y20 2.08901 and y40 0.87393; the "
                  "bar is two of rietx's esds (which carry the Berar-Lelann "
                  "factor, 4.35 here)",
        measured="C2,0 2.0791(231), -0.43 esd; C4,0 0.8650(286), -0.31 esd; "
                 "ratios 0.995 and 0.990; measured when the suite landed, "
                 "before WP-2002's closing stage (#1085): 2.0794(233), -0.41 "
                 "and 0.8652(288), -0.30",
        starts=4,
        features=("spherical_harmonics_texture",),
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_the_measured_ratio_excludes_the_other_normalisations",
        "srm1976a_plate", ("cross_code",),
        "the n = 0 conversion is measured: of three readings of TOPAS's "
        "harmonics, only ratio 1 (Von Dreele 1997, or Jarvinen's max-normalised "
        "harmonics, which agree for every n = 0 term) closes both orders",
        reference="ratios 1, sqrt((2l+1)/4pi) and sqrt(2l+1), each stated from "
                  "its source in the suite's docstring; one convention must "
                  "close every term",
        measured="ratio 1 misses by 0.43 and 0.31 esd; sqrt((2l+1)/4pi) by 33.0 "
                 "and 4.4; sqrt(2l+1) by 112 and 61 (0.41, 0.30, 32.8 and 111 "
                 "before the closing stage)",
        starts=4,
        features=("spherical_harmonics_texture",),
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_c43_is_zero_within_error_in_both_codes",
        "srm1976a_plate", ("characterisation",),
        "the one n != 0 term is zero within error in both codes, so its "
        "conversion factor (0.679 between the two surviving readings), sign "
        "and azimuth are not measured by this plate",
        reference="TOPAS's y43m 0.00178 against rietx's own esd; the factor "
                  "waits for a forward TOPAS run (WP-1973)",
        measured="C4,3 -0.0021(225); TOPAS's 0.00178 is 0.08 of that esd",
        starts=4,
        features=("spherical_harmonics_texture",),
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_the_fit_reaches_topas_rwp_with_physical_displacements",
        "srm1976a_plate", ("ceiling",),
        "converged below TOPAS's Rwp with positive Biso and no texture "
        "positivity finding",
        measured="Rwp 0.1142 against TOPAS's 0.1248 (TCHZ against PVII, two "
                 "lines against CuKa5); Biso Al 0.992, O 0.963 A^2 against "
                 "TOPAS's beq 1.210, 1.065 (0.1146, 0.995 and 0.962 before "
                 "the closing stage)",
        diagnostics=("!BISO_NEGATIVE", "!TEXTURE_NOT_POSITIVE"),
    ),
    Claim(
        "test_acceptance_srm1976a_texture", "test_without_texture_the_plate_fits_measurably_worse",
        "srm1976a_plate", ("own_result", "ceiling"),
        "the positive arm: the same plate and protocol with no texture term "
        "fits far worse, so the comparison above can fail",
        reference="the texture-free fit on the identical protocol",
        measured="Rwp 0.3563 against 0.1142; chi2_red 46.09 against 4.74 "
                 "(ratio 9.7, bar 5); 0.3562, 0.1146, 46.07 and 4.77 before "
                 "the closing stage",
        features=("spherical_harmonics_texture",),
    ),
    # ---- acridine form IX: the rigid body's own checks (WP-1806 part 1) ----
    Claim(
        "test_acceptance_acridine_ix", "test_the_deposited_body_reproduces_the_deposited_atoms",
        "acridine_ix", ("identity",),
        "a body built from the 14 deposited heavy atoms and placed by its own "
        "map puts every atom back where the CIF has it",
        reference="the deposited fractional coordinates; the template is "
                  "built from them, so the floor is zero by construction",
        measured="worst fractional difference 5.6e-17 (bar 1e-9)",
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_a_perturbed_start_reaches_the_same_minimum",
        "acridine_ix", ("own_result", "ceiling"),
        "the deposited pose and one turned 10 deg and shifted 0.3 A (atoms "
        "up to 0.89 A off) reach one minimum on the real pattern",
        reference="the deposited-start fit of the same pattern under the same "
                  "protocol",
        measured="worst heavy-atom Cartesian gap 1.6e-6 A (bar 1e-3 A); "
                 "Rwp 0.058424 from both, differing by 1.7e-9 (bar 1e-5)",
        starts=2,
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_the_body_agrees_with_the_free_atom_control",
        "acridine_ix", ("own_result", "ceiling"),
        "the same model with the 14 heavy atoms free and unrestrained (H "
        "riding on their carriers), refined under the same data, profile, "
        "background and plan, lands where the rigid body does: every heavy-atom "
        "coordinate and the molecule's mean position along each axis within "
        "four esds of the body-control difference",
        reference="the free-atom control fit of the same pattern (Yue's bar, "
                  "2026-11-05); the esd of each difference is "
                  "sqrt(sigma_control^2 - sigma_body^2) for nested fits on one "
                  "sigma scale (Hausman 1978), and four of them over 45 "
                  "statistics is a 0.3 % union false-alarm rate under Gaussian "
                  "errors.  The bar can fail: a regular-hexagon body on the "
                  "same pattern breaks it at 8.7, 7 of 42 components over 4",
        measured="worst |delta|/esd 2.29 (C8 along b; bar 4), median 0.62 over "
                 "42 components; mean along c 0.97: the body 0.0019 A below the "
                 "control, the control 0.0027(31) A below the deposit; "
                 "Rwp 0.05842 body, 0.05780 control",
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_an_intra_body_distance_has_no_esd_and_an_inter_body_one_has_a_full_esd",
        "acridine_ix", ("identity", "ceiling"),
        "a distance inside the rigid body is held exactly, so it reports no "
        "esd rather than a small one; a contact to another molecule reports a "
        "full one",
        reference="the body's construction: an intra-body distance is constant "
                  "under every free parameter, so its propagated variance "
                  "cancels below VARIANCE_CANCELLATION_FLOOR and the honest "
                  "answer is absent (WP-1072)",
        measured="212 intra-body rows, all None; 112 inter-body rows, all with "
                 "an esd; the full esd differs from the diagonal-only one by more than "
                 "1 % on 100 of the 112 (ratio 0.81 to 1.13); shortest "
                 "heavy-atom contact N1...C7 3.4824(36) A, diagonal-only 0.0038",
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_a_simulated_known_answer_is_recovered_from_the_perturbed_start",
        "acridine_ix", ("own_result", "ceiling"),
        "a pattern simulated from the deposited coordinates at the real fit's "
        "profile, with Gaussian noise at the deposit's own sigma, is refitted "
        "from the perturbed start and returns the planted coordinates within "
        "four of rietx's own esds, every component",
        reference="the planted (deposited) coordinates; four esds over 42 "
                  "components is a 0.3 % union false-alarm rate under "
                  "Gaussian errors",
        measured="worst |delta|/esd 0.64 over 42 components at seed 1806 "
                 "(bar 4); 0.64 to 2.27 over seeds 1806 and 1 to 7, median "
                 "1.5, so the margin is about 1.8x; Rwp 0.0282, GoF 0.995 at "
                 "seed 1806",
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_a_regular_hexagon_template_fails_the_known_answer_bound",
        "acridine_ix", ("characterisation", "ceiling"),
        "the positive arm: the same simulated pattern refitted with a regular "
        "hexagon template (C-C 1.39, C-N 1.34 A, floor 0.064 A RMS) breaks the "
        "bound above, so that bound can fail",
        reference="the known-answer row's own bound on the identical pattern "
                  "and start",
        measured="worst |delta|/esd 38.7, 29 of 42 components over 4; "
                 "Rwp 0.0389 against 0.0282, GoF 1.37",
    ),
    # ---- acridine form IX: the misfit check's numbers (WP-1989 part 2, #1008) ----
    Claim(
        "test_acceptance_acridine_ix", "test_issue_1008s_stretched_body_is_rejected_on_the_deposited_pattern",
        "acridine_ix", ("characterisation", "ceiling"),
        "the body with C2-C3 stretched 0.3 A (H3 moved with C3), refined under "
        "the same plan, is rejected by the misfit check: Hamilton and Delta-BIC "
        "both pass the test's bars with each riding H tied to its parent, and "
        "C2-C3 ranks first; the same fits with every member freed (63 "
        "parameters, the arm 1.11.0 fitted) stay under the Delta-BIC bar, so "
        "the rejection is the riding arm's",
        reference="the test's own bars, p 1e-3 and Delta-BIC 10 (Kass & Raftery "
                  "1995, 'very strong'); the stretch is #1008's planted template "
                  "error",
        measured="Hamilton p 9.3e-43, Delta-BIC +52.0 at N_eff 1191.5 (bar 10); "
                 "C2-C3 1.705 -> 1.463 A, -12.1 sigma; all-freed Delta-BIC "
                 "-111.3; the perturbed start reaches the same chi2 to 1e-9",
        starts=2,
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_the_deposited_body_is_not_rejected_on_the_deposited_pattern",
        "acridine_ix", ("characterisation",),
        "the deposited body, under the same plan and check, is not rejected",
        reference="p 1e-3 and Delta-BIC 0: neither test may favour the "
                  "released atoms",
        measured="Hamilton p 0.40 (bar 1e-3), Delta-BIC -233.1 (bar 0)",
    ),
    # ---- acridine form IX: a refined Z-matrix bond length (WP-1814) ----
    Claim(
        "test_acceptance_acridine_ix", "test_a_freed_bond_length_lands_where_the_free_atom_control_puts_it",
        "acridine_ix", ("own_result", "ceiling"),
        "the molecule as a Z-matrix body over a declared bond tree, with the "
        "one length C2-C3 free beside the pose, reports that bond where the "
        "free-atom control puts it, within four esds of the difference; the "
        "bond's geometry row is the internal and its esd; the ring closure "
        "C3-C4 moves with it and a bond out of its reach has no esd",
        reference="the free-atom control fit of the same pattern (Yue's bar "
                  "for this dataset, 2026-11-05) with the Hausman (1978) esd "
                  "of a nested difference; the deposit's 1.41(2) A, a "
                  "restrained TOPAS answer, is a record that asserts nothing",
        measured="C2-C3 1.4154(113) A in the body, 1.4206(162) A in the "
                 "control, |delta|/esd 0.44 (bar 4); the deposit 1.41(2) A",
    ),
    Claim(
        "test_acceptance_acridine_ix", "test_a_freed_bond_length_returns_from_a_start_0p3_angstrom_long",
        "acridine_ix", ("own_result", "ceiling"),
        "the free C2-C3 length started 0.3 A long (1.7045 A, #1008's "
        "stretch) returns to where the deposited start puts it",
        reference="the deposited-start fit of the same pattern under the same "
                  "protocol",
        measured="1.4153 A against 1.4154 A, 7e-5 A apart (bar 1e-3 A)",
        starts=2,
    ),
    # ---- IUCr CPD round robin on PbSO4 (Hill 1992): WP-1943 ---------------
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_every_table7_value_lies_inside_the_participants_envelope",
        "pbso4_rr", ("characterisation", "ceiling"),
        "a single-radiation refinement from the published single-crystal "
        "model, neutron and X-ray each, puts every cell edge, coordinate and B "
        "of Hill's Table 7 inside the participants' range and within 3 spreads "
        "of their weighted mean",
        reference="Hill (1992) Table 7 p. 601: the range and the weighted mean "
                  "of 16 X-ray and 17 neutron refinements; a spread is "
                  "sigma_ext*sqrt(n) (Table 8), the participants' own standard "
                  "deviation, so 3 spreads passes a participant-like fit on all "
                  "19 values with probability ~95 %.  The participants' "
                  "protocols varied, so the bar is their spread and the "
                  "comparison is a characterisation, not a validation",
        measured="neutron 19/19 inside, worst 1.52 spreads (O3 x); X-ray 19/19 "
                 "inside, worst 1.26 spreads (B O1); bar 3 spreads",
    ),
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_the_agreement_indices_are_a_participants",
        "pbso4_rr", ("ceiling",),
        "Rwp and GoF of each single-radiation fit inside Table 5's participant "
        "ranges",
        measured="neutron Rwp 4.27 % in 2.4-12.3, GoF 2.20 in 1.0-3.1; X-ray "
                 "Rwp 9.36 % in 8.2-20.0, GoF 1.94 in 1.3-7.4",
    ),
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_an_axial_model_raises_the_neutron_cell_towards_the_xray_cell",
        "pbso4_rr", ("characterisation",),
        "freeing the FCJ axial model (one SH/L) on the neutron pattern raises "
        "every cell edge toward, and not past, the X-ray mean cell, while the "
        "values stay inside the neutron range: Hill's Simpson's-rule finding",
        reference="Hill (1992) p. 605: the participants who modelled the "
                  "detector-height asymmetry physically reported larger "
                  "neutron cells, nearer the X-ray ones; the X-ray mean cell "
                  "of Table 7 is the ceiling.  The participants' protocols "
                  "varied, so the bar is their spread and the comparison is a "
                  "characterisation, not a validation",
        measured="each edge +0.08 %; b and c then 5.5 spreads above the "
                 "neutron mean, still inside its range",
    ),
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_the_anisotropic_betas_against_table9",
        "pbso4_rr", ("characterisation",),
        "the neutron fit with every atom anisotropic puts 18 of Hill's 22 "
        "beta_ij inside the range six participants reported, the four others "
        "named in the test; with the physical axial model all 22 are inside",
        reference="Hill (1992) Table 9 p. 604: the range over six anisotropic "
                  "neutron refinements, each beta_ij = 2 pi^2 a*_i a*_j U_ij "
                  "(the exponent of Miyake et al. 1978, whose values are the "
                  "table's single-crystal column).  The participants' protocols "
                  "varied, so the comparison is a characterisation.  Five "
                  "ranges span both signs and test little beyond the size.  "
                  "The single-crystal values were measured on another crystal, "
                  "so under Rule 2 they validate nothing about this specimen: "
                  "printed beside each row, never asserted",
        measured="no axial term: Rwp 3.23 %, GoF 1.67, Pb b11, S b11, S b22 and "
                 "O3 b13 above the range by 0.00015, 0.00004, 0.00036 and "
                 "0.00009 (0.04-0.4 esd); axial: Rwp 2.24 %, GoF 1.16, nearest "
                 "end Pb b13 at 0.00004 (0.2 esd)",
        diagnostics=("!ADP_NOT_POSITIVE_DEFINITE",),
    ),
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_the_joint_fit_finds_the_wavelength_hill_back_calculated",
        "pbso4_rr", ("characterisation",),
        "a joint neutron + X-ray fit with the X-ray wavelength held and the "
        "neutron one free measures lambda_N inside the band Hill's own cells "
        "imply, and above the nominal 1.909 A by more than 10 esd",
        reference="Hill (1992) p. 605 ('closer to 1.912 A'); the band is "
                  "1.909 * (X-ray mean edge) / (neutron edge) over every "
                  "neutron edge in Table 7's range, 1.91083-1.91290 A.  The "
                  "participants' protocols varied, so the bar is their spread "
                  "and the comparison is a characterisation, not a validation",
        measured="lambda_N 1.91252(5) A",
    ),
    Claim(
        "test_acceptance_pbso4_round_robin",
        "test_the_blocked_joint_solve_lands_on_the_dense_answer",
        "pbso4_rr", ("own_result",),
        "the same joint neutron + X-ray fit with its Jacobian forced dense and "
        "forced blocked lands every free parameter within 0.01 esd of the other "
        "arm, the esds within 1e-3 relative and the same diagnostics, with its "
        "smallest equilibrated eigenvalue over 1e6 times the pseudo-inverse cut",
        reference="the dense arm of the same fit (WP-2017 group D): two "
                  "arithmetic routes of one model, so the bar is a "
                  "verification of the blocked layout, not of PbSO4",
        measured="worst 5.0e-8 esd (neutron zero), esds 7e-9 relative, Rwp "
                 "2.4e-13 relative, 97 evaluations each; eigenvalue margin 5.0e11",
    ),
    # ------------------------------------------------------ ceria round robin
    Claim(
        "test_acceptance_ceria_round_robin",
        "test_the_ceria_size_lies_in_the_participants_spread",
        "ceria_rr", ("characterisation",),
        "the volume-weighted size of the ceria specimen, from both size terms "
        "with the strain at zero and the instrument profile held from the "
        "sharp standard, lies inside the round robin's spread on each of six "
        "instruments; strain is not assessed",
        reference="Balzar et al. (2004) eq. 20 p. 923: 226(9) A over the "
                  "participants' results without significant strain, by every "
                  "method.  The bar was written down before the first fit.  "
                  "They are answers to the same patterns, so the comparison is "
                  "a characterisation, not a validation",
        measured="A, with esd: Birmingham 228.1(12), Le Mans 225.8(8), ESRF "
                 "220.5(8), NSLS 224.7(14), ILL 222.0(10), NIST 223.7(97); "
                 "worst 5.5 from the mean, bar 9",
    ),
    Claim(
        "test_acceptance_ceria_round_robin",
        "test_the_ceria_size_against_the_papers_own_refinement",
        "ceria_rr", ("characterisation",),
        "the same size against the paper's own GSAS refinement of the same "
        "pattern, instrument by instrument, with the strain at zero and refined",
        reference="Balzar et al. (2004) Table 4; each bar is the column's own "
                  "span over the instruments, 11 and 15 A.  The paper's "
                  "protocol is followed where it states one, and it states no "
                  "channel counts, so the row is a characterisation and not "
                  "cross-code",
        measured="A, rietx less GSAS: strain at zero +1.1, +1.8, +1.5, +0.7, "
                 "+2.0, +7.7; strain refined +1.1, +1.7, +2.0, +3.2, +5.6, "
                 "-0.5 (Birmingham, Le Mans, ESRF, NSLS, ILL, NIST)",
    ),
    Claim(
        "test_acceptance_ceria_round_robin",
        "test_a_lorentzian_only_size_reads_the_ceria_too_large",
        "ceria_rr", ("characterisation",),
        "with the Gaussian size term left out the size comes out above the "
        "spread on every instrument and the Gaussian strain takes up the "
        "width: the negative control of the row above it",
        reference="Balzar et al. (2004): a Lorentzian-only size reads 390 A "
                  "for 226 A.  Only the direction is asserted",
        measured="256 to 299 A against 225 to 239 A with both size terms",
    ),
)


#: **How many starts a quoted number has to survive.**  WP-0601 measured the
#: reason this is a verification axis and not a solver detail: sweeping
#: ``Stage.strain_seed`` over 400/800/1600/3000 on round-robin brucite leaves
#: the Stephens coefficients spanning ~100 % relative spread under *both*
#: drivers, and moves the unconstrained fit in and out of the physical cone
#: (15, 12, 0, 0 reflections violating).  A single-start acceptance number
#: would have called that specimen either fine or broken depending on which
#: seed the suite happened to pin.
#:
#: The rule, in three parts:
#:
#: 1. A **cell parameter, weight fraction or scale** may be quoted from one
#:    start.  These are well-conditioned and the staged plan reaches the same
#:    basin from any sane starting model; every ``certificate``,
#:    ``cross_code`` and ``spread`` row in this matrix is single-start and
#:    that is not a weakness.
#: 2. A **width or shape parameter that enters through a square root, a cone,
#:    or a softplus floor** must survive a documented sweep before any number
#:    is quoted from it — that is the class where the objective is flat or
#:    non-convex near the start.  The Stephens rows carry ``starts=4``.
#: 3. When a sweep is run and the parameters move but the **conclusion** does
#:    not, the conclusion is what gets recorded, and the sweep goes in the
#:    docstring rather than into an assertion.  Pinning a per-seed number
#:    would convert a known instability into a flaky test.
START_DEPENDENCE_RULE = 3


#: **What verifies a feature no claim above verifies** (WP-2010).  A feature
#: ships verified or does not ship (DESIGN.md § Rules, 2), and the matrix holds
#: only the acceptance suites, so a feature verified by a unit test names it
#: here: against a formula, a published table, another code or a known
#: synthetic answer.  ``tests/test_validation_matrix.py`` requires an entry for
#: every feature with no verifying claim and checks each named test exists.
#: The TOF pair read a file and are never evaluated; the fit's refusal of a
#: flight-time pattern is their fence and is named with them.
FEATURE_TESTS: dict[str, tuple[str, ...]] = {
    "fourier_maps": (
        "test_fourier_map.py::test_a_model_partitioning_its_own_pattern_leaves_no_difference_density",
        "test_fourier_map.py::test_the_atom_a_model_lacks_is_the_top_difference_peak",
        "test_fourier_map.py::test_a_dispersive_source_states_its_phase_convention",
    ),
    "manual_background": (
        "test_background_manual.py::test_the_cubic_rows_are_the_natural_spline_of_the_derivation",
        "test_background_manual.py::test_a_hundred_percent_step_reproduces_each_height_column",
        "test_background_manual.py::test_refined_points_recover_the_structure_on_broad_peaks",
    ),
    "capillary_offsets": (
        "test_capillary_displacement.py::test_eq4_is_the_ray_trace_to_first_order",
        "test_capillary_displacement.py::test_an_injected_displacement_is_recovered_on_both_axes",
    ),
    "tof_calibration": (
        "test_tof_axis.py::test_a_synthetic_bank_converts_back_to_the_d_spacings_it_was_built_from",
        "test_tof_refine.py::test_the_engine_recovers_the_generating_bank",
    ),
    "tof_profile": (
        "test_instrument_tof.py::test_the_default_type_three_block_is_read_in_the_manuals_order",
        "test_profile_tof.py::test_a_zero_gaussian_width_is_the_pure_exponential_pair",
        "test_tof_intensity_basis.py::test_leaving_out_the_channel_width_biases_biso_and_costs_rwp",
    ),
    "monochromator_box": (
        "test_monochromator_box.py::test_closed_form_is_the_box_mean_of_the_pseudo_voigt",
        "test_monochromator_box.py::test_a_planted_box_is_recovered_in_one_stage",
    ),
    "exponential_tail": (
        "test_exponential_tail.py::test_the_kernel_is_the_convolution",
        "test_exponential_tail.py::test_tail_columns_alone_are_live_and_match_fd",
    ),
    "bragg_intensities": (
        "test_crystallography.py::test_structure_factor_against_reference",
        "test_lorentz_polarization.py::test_the_factor_matches_the_published_form_at_both_polarisations",
    ),
    "neutron_scattering": (
        "test_neutron_scattering.py::test_natural_element_scattering_lengths_match_gemmi_sears_1992",
    ),
    "rigid_bodies": (
        "test_rigid_body.py::test_body_esds_equal_the_central_fd_chain",
        "test_rigid_body.py::test_orientation_recovered_from_a_synthetic_pattern",
    ),
    "restraints": (
        "test_restraints.py::test_restraint_jacobian_matches_fd_per_kind",
        "test_restraints.py::test_bond_restraint_recovers_perturbed_coordinate",
        "test_expression_restraint.py::test_a_cell_lands_where_the_data_and_the_row_balance",
    ),
    "flat_plate_absorption": (
        "test_flat_plate.py::test_reflection_matches_the_defining_integral",
        "test_flat_plate.py::test_transmission_matches_the_defining_integral",
    ),
    "automatic_divergence_slit": (
        "test_divergence_slit.py::test_the_factor_is_the_beam_an_automatic_slit_lets_through",
        "test_divergence_slit.py::test_the_declared_slit_recovers_biso_and_the_fractions",
    ),
    "surface_roughness": (
        "test_surface_roughness.py::test_suortti_matches_an_independent_transcription_of_the_published_form",
        "test_surface_roughness.py::test_injected_roughness_is_recovered_and_is_resolved_not_merely_fitted",
    ),
    "size_strain": (
        "test_profile_size.py::test_the_size_coefficient_maps_to_one_size_at_every_angle",
        "test_profile_size.py::test_delta_q_is_scherrer_in_q_whatever_the_instrument",
    ),
    "microstructure_readings": (
        "test_microstructure.py::test_the_strain_coefficient_is_360_over_pi_times_the_strain",
        "test_microstructure.py::test_a_size_reads_back_the_crystallite_it_was_built_from",
    ),
    "magnetic_determination": (
        "test_magnetic_irreps.py::test_character_tables_agree_with_the_spgrep_oracle_for_all_230_groups",
        "test_magnetic_isotropy.py::test_pnma_at_gamma_has_exactly_four_maximal_magnetic_subgroups",
    ),
    "satellites": (
        "test_satellites.py::test_the_manuals_two_worked_examples_on_a_c_lattice",
        "test_satellites.py::test_a_satellite_orbit_is_a_multiplicity",
    ),
    "propagation_vector_search": (
        "test_indexing_kvector.py::test_the_poisson_binomial_tail_is_exact",
        "test_indexing_kvector.py::test_the_bound_is_booles_arithmetic_over_the_k_scored",
        "test_indexing_kvector.py::test_a_planted_line_k_scores_above_its_null",
        "test_indexing_ksearch.py::test_the_crowding_p_is_the_exact_form_of_the_sampled_one",
    ),
    "background_estimation": (
        "test_profiles_background.py::test_the_whittaker_baseline_solves_its_defining_system",
        "test_profiles_background.py::test_arpls_recovers_baseline_under_peaks",
    ),
    "peak_picking_and_fitting": (
        "test_peak_picking.py::test_group_jacobian_matches_finite_differences",
        "test_peak_picking.py::test_recovered_positions_and_esds_on_a_clean_group",
    ),
    "extinction_symbols": (
        "test_extinction_symbol.py::test_the_condition_derivation_is_measured_over_the_whole_table",
        "test_extinction_symbol.py::test_corundum_returns_the_class_listing_its_published_group",
    ),
    "derived_geometry": (
        "test_geometry_table.py::test_corundum_matches_the_published_geometry",
        "test_geometry_table.py::test_esd_matches_a_monte_carlo_through_decode",
    ),
    "parametric_refinement": (
        "test_parametric_series.py::test_a_constant_declaration_is_refine_multi_bit_for_bit",
        "test_parametric_series.py::test_a_parametric_slope_recovers_a_known_expansion_within_its_esd",
    ),
    "peak_equations": (
        "test_peak_equations.py::test_a_tan_theta_lorentzian_term_is_lor_strain",
        "test_peak_equations.py::test_a_variance_term_in_tan_squared_is_caglioti_u",
        "test_peak_equations.py::test_a_cos_theta_shift_is_sample_displacement",
        "test_peak_equations.py::test_an_exponential_in_s_squared_is_biso",
        "test_peak_equations.py::test_twelve_seeds_recover_every_coefficient_without_bias",
    ),
    "distortion_modes": (
        "test_distortion_modes.py::test_lamno3_reproduces_table_13",
        "test_distortion_complex_irrep.py::"
        "test_knicl3_reproduces_the_printed_amplimodes_decomposition",
    ),
    "subgroup_enumeration": (
        "test_subgroups.py::test_each_published_subgroup_is_present_with_its_transformation",
        "test_subgroups.py::test_pmmm_has_eight_fmmm_subgroups",
    ),
}


#: **The convergence schedule every acceptance number above was produced at**
#: (WP-1123, flipping what WP-1113 measured and left opt-in).
#:
#: A staged plan stops each stage but the last at this relative cost decrease,
#: and the last at the solver's own 1e-9.  It is a default that moves answers,
#: so it is recorded here beside them rather than left to be inferred:
#:
#: * *What it buys.*  1.50x fewer whole-plan evaluations on cpd-1a, 1.71x on
#:   cpd-2, 1.61x on the trigger-shaped case (WP-1113's table, re-measured on
#:   the shipped tree in WP-1123's handover).
#: * *What it costs.*  Every non-degenerate parameter within 0.02 esd of the
#:   fully-converged plan, QPA fractions within 0.003 wt %.  The bound rests on
#:   the plan being cumulative: an intermediate stage's parameters keep
#:   refining in every later stage, and the last stage polishes all of them at
#:   1e-9.
#: * *Why the suites here ride it rather than decline it.*  These rows compare
#:   against certificates and other codes, and what a reader needs to know is
#:   whether the *shipped* package reproduces them.  A suite pinned to a
#:   schedule nobody runs would verify a configuration that does not ship.
#:   Each names the setting explicitly all the same, for the reason
#:   ``dispersion`` is named: an inherited default re-baselines silently.
#: * *Where it is declined.*  ``RefinementPlan.intermediate_ftol = None``
#:   restores the pre-1.1 schedule bit for bit, and that is what a bit-identity
#:   golden wants.
INTERMEDIATE_FTOL_DEFAULT = 1e-6


#: **The closing stage's default, and the acceptance suites' declared 1e-3** (WP-2002, the
#: sixth round's Q1 and Q2, ruled 2026-10-21).
#:
#: After the declared stages, a plan recompiles at the answer with peak windows
#: dropping this fraction of each peak's area, and solves once more with every
#: glob it freed.  It is a default that moves answers, recorded here for
#: ``INTERMEDIATE_FTOL_DEFAULT``'s reason:
#:
#: * *What it buys.*  The 2 % windows of the declared stages moved lab answers
#:   by up to 0.97 esd against converged tails; the closing answer lies within
#:   0.008-0.019 plain esd of them on the fluorapatite, cpd-1a and NAC.  Two
#:   Biso starts agree to 0.000, 0.064 and 0.000 esd there, against 0.119,
#:   0.751 and 0.008 without it.
#: * *What it costs.*  1.05-2.05x the fit time on those three and SRM 660c,
#:   the fluorapatite the dearest (two runs each, interleaved, 2026-10-21).
#: * *Where it fails.*  SRM 660c LaB6 stays 0.9 esd from the converged answer
#:   in U, its Gaussian variance on the clamp floor at high angle (WP-1955),
#:   and its two Biso starts land in mirrored axial minima (WP-2012).
#: * *Why the suites here ride it.*  As for the schedule above: they say what
#:   the shipped package reproduces, and each names the setting.
#: * *Where it is declined.*  ``closing_window_tol = None`` reproduces every
#:   fit before it, bit for bit.
#: * *Off by default since WP-2222* (ruled 2026-11-19: users found the fit time
#:   too high, and TOPAS's 2 % windows give accuracy its users find sufficient).
#:   ``"auto"`` is the live default recorded here (#1850, #1854): the fit's
#:   table settles it, to ``None`` on every fit that frees no magnetic width,
#:   which is every suite here, and to ``1e-3`` on one that frees one.  The
#:   suites that pin numbers at the closing stage name ``1e-3`` on their plans,
#:   so their numbers did not move with the default.
CLOSING_WINDOW_TOL_DEFAULT = "auto"


#: **The one default WP-1001 was chartered to decide, and how it went.**
#: WP-0504 shipped anomalous scattering opt-in so that landing it did not
#: invalidate the record, and left a note that turning it on was "the right
#: default for v1.0".  Measured before flipping, not assumed:
#:
#: * *For.* It is the only correction in the package that needs **no
#:   information the caller does not already have** — capillary absorption
#:   wants µR, roughness a surface, Stephens a strain model, March-Dollase a
#:   habit; dispersion wants the species and the wavelength, both already in
#:   the model.  Neglecting it costs RMS 2.26 → 0.69 wt % on round-robin QPA
#:   (0.62 on 1.9.0).
#: * *Anchors survive.*  SRM 660c's cell does not move (4.156882 Å either
#:   way since WP-1938, 4.156895 Å before).  Corundum's c/a against SRM 676a's certified ratio moves +30.2 → +30.6 ppm against a
#:   100 ppm bar — measured for this WP, since WP-0504 never checked it.
#: * *And Rwp gets **worse*** on corundum, 14.574 → 14.725 %, while the
#:   physics gets better.  The v0.5 method result once more, now at the level
#:   of a package default.
#: * *Against, measured.*  A wavelength inside an absorption-edge interval
#:   **raises** instead of degrading: 12 of 1176 (element × shipped anode)
#:   combinations, including Eu and Ho at Cu Kα, and 0.0-1.2 % of arbitrary
#:   synchrotron wavelengths depending on the specimen.  Raising is kept
#:   deliberately — a selective fallback would leave some species corrected
#:   and others not, manufacturing exactly the unequal cross-phase bias the
#:   correction exists to remove, which is *worse* than uniformly declining.
#:   ``dispersion = None`` is the one-line escape and the message names it.
#:
#: Decision: **flipped**.  The cost of absorbing it was 21 tests, and the
#: shape of that cost is the lasting lesson — nine of them were bit-identity
#: goldens that had no opinion about dispersion at all, they simply inherited
#: it.  Every one is now explicit (and every golden is bit-identical again,
#: which is the evidence the flip touched physics and not plumbing).  Two
#: knock-on effects are recorded rather than tuned away: light-atom ADPs come
#: back less *precise* even as they come back less *biased* (rutile U11/U33
#: separate at 5.1σ with the block on, 5.5σ without, because f″ raises the
#: heavy atom's share of every reflection), and the calibrate→freeze→refine
#: size/strain split degrades from 27 % low to 39 % low — a bar that was
#: already marginal on a degenerate direction.
DISPERSION_DEFAULT_ON = True

#: Gaps this matrix records rather than hides.  A validation matrix that only
#: lists what passed is marketing; these are the holes a reader should know
#: about before trusting a number, each with what would close it.
GAPS: tuple[tuple[str, str], ...] = (
    ("Every acceptance number in the repo is a Cu Ka measurement.",
     "Six anodes ship (Cr/Fe/Co/Cu/Mo/Ag plus Ka1-only variants) and what is "
     "verified for the other five is the wavelength table and its checks, "
     "not a refinement.  The cheapest close is one Co Ka pattern from an "
     "Fe-bearing specimen — the routine real case, since Cu Ka fluoresces Fe "
     "(mu/rho 297.7 vs 56.2) — which would exercise dispersion, absorption "
     "and the per-anode K-beta contamination check at once."),
    ("No dataset here can constrain a low-angle intensity correction.",
     "The qarr phases first reflect at 25.6/28.3/31.8 deg and SRM 660c at "
     "21.4, so surface roughness (WP-0502) has a negative acceptance result "
     "only: two of three phases collapse to the identity and raise "
     "ROUGHNESS_UNCONSTRAINED.  Closing it needs a pattern starting below "
     "~15 deg with real low-angle reflections."),
    ("The SRM 660c certificate band is not reached and is not claimed.",
     "Measured +24 +- 5 ppm at 20.85 C, against NIST's recompute "
     "4.156780 A, and a certificate uncertainty of +-8e-5 A (k = 2, "
     "19 ppm): outside the band by about one esd.  The residual is a characterised cotTheta/sin2Theta aberration — equatorial "
     "divergence, tube tails, monochromator passband — which is the "
     "fundamental-parameters territory fenced to v2, not a tuning gap."),
    ("No corundum pattern here is a certified specimen.",
     "qarr/corundum.prn is the IUCr CPD round robin's corundum, not SRM 676a, "
     "and NIST publishes no 676a pattern.  The four rows that compared it "
     "with the 676a certified cell were tiered `certificate` until "
     "2026-12-08; they now record drift against another specimen and claim "
     "no accuracy (WP-2308).  SRM 660c is the absolute lab cell anchor.  "
     "What would close it: a measured pattern of SRM 676a itself."),
    ("The extinction screen is not yet validated.",
     "Each real pattern its screen runs on has a space group published from "
     "a single-crystal study of another specimen.  Corundum, R -3 c (Lewis, "
     "Schwarzenbach & Flack 1982): the answer `R - c -` lists it beside "
     "R 3 c.  NAC, I 21 3 (Courbion & Ferey 1988): one of the six groups of "
     "`I - - -`.  Fluorapatite, P 63/m (Hughes, Cameron & Crowley 1989): the "
     "screen abstains, and its leading class `P 63 - -` lists it.  PbSO4, "
     "Pnma (Miyake et al. 1978): the screen abstains, its leading class "
     "`P c - a` excludes the group and the runner-up `P c - n` lists it.  A "
     "group from another specimen is not an independent measurement under "
     "Rule 2 (ruled 2026-12-08, WP-2308), and all four patterns are "
     "development data.  What would close it: a pattern whose own specimen's "
     "space group was determined by another probe, such as a single crystal "
     "from the same batch."),
    ("GoF does not reach 1 on lab data and should not be expected to.",
     "Cline et al. (2015) put the floor for analytical-PSF fits on this "
     "instrument class at 1.5-1.9; FPA reaches 1.08.  Measured 1.63 on "
     "corundum with Rexp ~ 8.9 %, so Rwp 14.6 % is mostly counting "
     "statistics.  A policy demanding GoF -> 1 would be demanding FPA."),
    ("The Apple-GPU (MPS) evidence is maintainer-machine-only.",
     "Every torch-mps assertion is gated on torch.backends.mps.is_available(), "
     "which is False on hosted macOS runners.  The all-fp32 refinement landing "
     "3.5e-8 A from numpy fp64 is real-hardware evidence for the fp64-host "
     "boundary, and no CI job reproduces it.  A green macOS job must not be "
     "read as 'MPS verified'."),
    ("Multi-phase CIF round-tripping is not verified.",
     "write_refinement_cif's round trip is checked single-phase only; a "
     "multi-phase re-read was never a v0.3 commitment.  Whatever the frozen "
     "API says about CIF round-tripping has to narrow to that."),
    ("The bit-identity goldens hold on one platform, by measurement.",
     "tests/test_backend_shim.py's array_equal gate — the check that says no "
     "refactor changed a single computed number — is pinned to darwin/arm64 "
     "(GOLDEN_PLATFORM) and skips elsewhere.  WP-1002's CI matrix measured "
     "why: a numpy change does not move the goldens (2.4.6 and 2.5.1 agree "
     "bit for bit) but Linux x86-64 diverges on every state, by 1 ulp on "
     "quantities that are a single arithmetic chain and up to ~1100 ulp "
     "(1.7e-13 relative) on y_calc, which accumulates ~130 windows of "
     "transcendentals.  That gradient with chain length identifies a libm and "
     "summation-order difference, not a code difference, and even the worst "
     "of it is ten orders below the tightest physical bar here.  A hosted "
     "macOS/arm64 runner then reproduced 7 of 8 states at identical "
     "numpy/scipy/Accelerate and missed toy_rich by exactly one ulp, so the "
     "pin is really to a machine image and **no CI environment asserts these "
     "bits at all** — maintainer-machine evidence, the same shape as the MPS "
     "gap.  A tolerance wide enough to absorb a libm difference would absorb "
     "a real one too, so the gate stays exact and CI reports it instead."),
    ("Windows passes, once, and nothing keeps it that way.",
     "Probed on a throwaway branch 2026-07-29: the fast suite is 982 passed / "
     "115 skipped / 0 failed on windows-latest with Python 3.13.  Getting "
     "there fixed one real bug — write_qpa_table handed csv.writer output, "
     "which already ends \\r\\n, to write_text, so text mode translated each "
     "\\n again and every row ended \\r\\r\\n, i.e. corrupt CSV for Windows "
     "users and invisible on POSIX — plus every text read/write in the tree "
     "now names encoding=utf-8, since the default is cp1252 there and UTF-8 "
     "here.  tests/test_portability.py guards both by AST.  But **no "
     "scheduled job runs Windows**, so this is a point measurement, not a "
     "supported platform, and pyproject claims no OS classifier."),
    ("CI reports; it does not gate.",
     "Branch protection needs a paid plan or a public repository, so nothing "
     "stops a red push landing on main today.  Every number in this document "
     "was produced by a green tree, but the enforcement that would keep it "
     "that way arrives with the v1.0 release (WP-1003)."),
    ("An emission line's own |F|^2 is not yet validated.",
     "A line whose f' or f'' differs from line 0's by more than 0.5 % of Z "
     "gets a structure factor of its own (WP-2416).  It is verified against "
     "the one-line path, central differences and simulated patterns "
     "(tests/test_line_dispersion.py), and no measured pattern in tests/data "
     "declares a Kb line.  What would close it: an unfiltered Cu pattern of a "
     "weighed mixture holding Ni, Co or Fe, whose fractions the composition "
     "checks."),
    ("Anomalous scattering above 70 keV is not yet validated.",
     "f' and f'' from 70 to 200 keV are computed from EPDL2025 cross sections "
     "(WP-1925).  They are verified against Kissel's S-matrix factors, "
     "GSAS-II's printed values at 74.5 keV and McMaster's cross sections "
     "(tests/test_dispersion_high_energy.py): each is a calculation or a "
     "compilation, and no measured f' or f'' is compared.  What would close "
     "it: a pattern of a weighed mixture holding a Z > 56 phase, taken above "
     "80 keV, whose fractions the composition checks."),
    ("The manual background is not yet validated.",
     "Its real-data rows compare it with the measured-blank arm on SRM 640c "
     "(WP-2382), and that arm's level is fitted: the blank's scale (0.84) "
     "and three Chebyshev terms.  So they verify the curve against another "
     "of this package's backgrounds.  What would close it: a background "
     "known without a refinement, such as an empty-container scan at the "
     "specimen scan's own monitor count with the specimen's transmission "
     "measured, so that its scale is computed rather than fitted."),
    ("The refined modulation vector is not yet validated.",
     "A Pawley fit refines the components of an incommensurate q with the "
     "cell (WP-2420).  It is verified on synthetic patterns, where a planted q "
     "comes back from starts either side, and against central differences and "
     "the positions of a rational k (tests/test_modulation.py, "
     "tests/test_cross_backend.py).  A published q is another program's fit "
     "under another protocol, so it validates nothing.  What would close it: "
     "a pattern whose own specimen's q was measured by another probe, such as "
     "single-crystal or electron diffraction from the same batch at the same "
     "temperature."),
)


# ---------------------------------------------------------------------------
# Renderer.  ``docs/VALIDATION.md`` is this function's output, byte for byte;
# the guard in ``test_validation_matrix.py`` fails if the committed file has
# drifted, which is the whole anti-drift design (WP-0604's, applied here).
# ---------------------------------------------------------------------------

#: Suite-level narrative, keyed by module.  The per-row prose is in the
#: ``Claim`` objects; this is the sentence that says what the *dataset* is for.
SUITE_INTROS: dict[str, str] = {
    "test_acceptance_acridine_ix": (
        "WP-1806: the rigid body on acridine form IX (COD 2242872, CC0), whose "
        "synchrotron pattern is deposited with the structure.  The body is the "
        "14 deposited heavy atoms plus 9 riding H, and only its pose refines, "
        "under the authors' profile as read from the paper.  Its bar is a "
        "free-atom control in rietx: the same model with the heavy atoms free "
        "lands where the body does.  Four more checks: the template round "
        "trip; start-independence on the real data; the esd rules (an "
        "intra-body distance is absent, an inter-body one is full); and a "
        "simulated known answer whose positive arm, a regular-hexagon "
        "template, must fail.  The per-atom and cell table against the deposit "
        "is written to tests/output/ as a record and asserts nothing."
    ),
    "test_acceptance_extra_peaks": (
        "WP-1103's design case on real data: the SRM 660c protocol, "
        "contaminated by injecting a two-line holder doublet **onto** two LaB6 "
        "reflections, then refined four ways — clean, ignore, declare, "
        "exclude.  The intruder is synthetic because no committed standard "
        "carries a holder line; the pattern it is injected into is real, which "
        "is what the cell bias has to be measured against, and every arm is "
        "referenced to the clean arm rather than to the certificate so the "
        "protocol's own offset cancels.  The result is more nuanced than the "
        "WP assumed and the rows say so: declaring recovers the clean cell "
        "(-1.0 ppm) and ignoring does not (+7.6 ppm, esd 8.7x, Rwp 3.7x), but "
        "**excluding also recovers it** (+0.6 ppm) for 4.8 % of the channels.  "
        "On this fixture the case for declaring is the retained channels and "
        "the measured intruder, not cell accuracy; a pattern with few "
        "reflections is where that changes, and LaB6 is not one."
    ),
    "test_acceptance_lab6_cbn": (
        "Two-phase QPA on an APS 11-BM pattern of NIST SRM 660b LaB6 mixed "
        "with cubic BN, with the standard's certified cell held so the second "
        "phase's is measurable against it.  There is no weighed composition, "
        "so every row here is cross-code against TOPAS, bounded by the "
        "0.043 wt % spread between TOPAS's own two models of this pattern.  "
        "The suite's real subject is identifiability: Lorentzian FWHMs add, "
        "so freeing the instrument's X,Y alongside each phase's "
        "lor_size/lor_strain is one quantity split three ways, and the "
        "degenerate fit reaches a LOWER Rwp while its phase fractions move "
        "several sigma away from the reference.  An Rwp comparison would have "
        "chosen the wrong model."
    ),
    "test_acceptance_srm1976a_texture": (
        "The spherical-harmonics texture (WP-1960) on a sintered NIST SRM 1976a "
        "corundum plate, against the solved TOPAS refinement committed beside "
        "the pattern, coefficient by coefficient (#131).  TOPAS states no "
        "normalisation, so the conversion is measured: the n = 0 terms close "
        "at ratio 1 and two other readings are excluded.  The one n != 0 term "
        "is zero in both codes, so its factor, sign and azimuth wait for a "
        "forward TOPAS run (WP-1973)."
    ),
    "test_acceptance_indexing":
        "The only externally *graded* feature in the package. Bergmann et al. "
        "(2004) published both the data and every program's score, so the bar "
        "here is what ITO13, DICVOL91, TREOR90 and McMaille actually achieved "
        "rather than a tolerance chosen in this repo. The fixture is checked "
        "against three statements that paper makes in prose and never "
        "tabulates before anything is graded against it. One qualifier "
        "belongs on every summary drawn from these rows (WP-1043): the "
        "real-data corpus sits at <= 2 free metric parameters in nine of ten "
        "datasets (0 orthorhombic, 1 monoclinic, 0 triclinic), so any "
        "'never wrong' claim is a claim about **high-symmetry lattices** "
        "until the corpus moves — which is post-v1 by the user's scope call.",
    "test_acceptance_srm660c":
        "The absolute lab anchor. NIST's own SRM 660c certification "
        "measurement, refined against the cell recomputed for this dataset's "
        "temperature block.",
    "test_acceptance_srm676a":
        "A lab corundum cell set beside SRM 676a's certified cell, which was "
        "certified for another specimen: the drift is recorded and no "
        "accuracy is claimed (WP-2308).  What the suite characterises is the "
        "offset's shape, the same on both axes, so a lab d-scale systematic "
        "rather than a structural error.",
    "test_acceptance_fap":
        "The one cross-code comparison. GSAS-II's converged fluorapatite "
        "tutorial, with its protocol mirrored parameter for parameter.",
    "test_acceptance_powderline":
        "The only fixtures carrying **two** reference engines, and they "
        "disagree: 2668 ppm on a cell where the FAP band is 300, because "
        "GSAS-II reports its own fit singular. So the bar is the envelope "
        "the two engines bracket, and where this package falls inside it is "
        "the finding rather than the gate.",
    "test_acceptance_nac":
        "The synchrotron vertical slice, and the FitReport's impurity claim: "
        "CaF2 is found from unmatched peaks rather than declared.",
    "test_acceptance_ceria_round_robin": (
        "WP-2306: the IUCr CPD size-strain round robin on ceria (Balzar et al. "
        "2004).  Six instruments measured one nanocrystalline specimen and one "
        "sharp standard; the standard gives each instrument's profile, and the "
        "specimen's size is refined with that profile held.  The size compared "
        "is the paper's: volume-weighted, from the integral breadth of the "
        "Voigt that both size terms make, with K = 1.  rietx prints each term "
        "alone and not this number.  The comparison and its bar were written "
        "down before the first fit.  Every reference is an analysis of the same "
        "patterns, so nothing here validates; the electron-microscopy size "
        "distribution the paper cites for the specimen (Armstrong et al. 2004) "
        "is the independent measurement that could.  Strain is not assessed.  "
        "The data states no licence, so it is fetched and never committed, and "
        "the suite skips without it."
    ),
    "test_acceptance_pbso4_round_robin": (
        "WP-1943: the IUCr CPD Rietveld round robin on PbSO4 (Hill 1992), the "
        "**inter-laboratory reference** for refined parameters.  Both "
        "round-robin patterns, read from the vendored GSAS-II project through "
        "the gsas2_gpx pattern reader, are refined from the published "
        "single-crystal model under a protocol frozen in the module docstring, "
        "and every cell edge, coordinate and B is asserted against the "
        "envelope the 16 X-ray and 17 neutron refinements bracket: inside "
        "their range and within 3 of their own standard deviations of their "
        "mean.  Two of Hill's qualitative findings ride on top: a physical "
        "axial model raises the neutron cell toward the X-ray cell, and a "
        "joint fit measures the neutron wavelength above the nominal 1.909 A, "
        "where Hill's cells put it.  The neutron arm is repeated with every "
        "atom anisotropic, its 22 beta_ij read against the range of the six "
        "participants who did the same (Table 9, WP-2325).  No esd is compared with the spread: "
        "Hill's spread is one dataset refined many ways, not replicate "
        "measurements."
    ),
    "test_acceptance_qpa_roundrobin":
        "Quantitative phase analysis against weighed truth, at tolerances "
        "referenced to what the round robin's participants achieved.",
    "test_acceptance_dispersion":
        "The same round robin with anomalous scattering applied — a "
        "pre-registered, parameter-free prediction about numbers already "
        "recorded in the v0.3 milestone.",
    "test_acceptance_capillary":
        "A correction that provably cannot improve the fit, on real data. "
        "The whole of its content is a predicted shift in every displacement "
        "parameter.",
    "test_acceptance_sequential":
        "A warm-started chain over the round robin: what changes when only "
        "the starting point changes.",
    "test_acceptance_stephens":
        "Anisotropic strain, and the matrix's canonical inadmissibility "
        "result — an improvement both statistical tests bless and the "
        "physics rejects.",
    "test_acceptance_calibrate":
        "The instrument_calibrate preset as a user runs it, on two APS 11-BM "
        "standards with the calibrant from Structure.from_standard.  Each row "
        "reports how far the refined wavelength lands from the one the "
        "beamline states, in ppm with the fit's esd, and neither has a pass "
        "bar: the stated values carry no uncertainty, and the asymmetry "
        "model and the angular range each move the answer by several esd.  "
        "The asserted numbers are drift pins on rietx's own value.  Neither "
        "stated wavelength is an independent measurement, so these rows do not "
        "validate the wavelength calibration.",
    "test_acceptance_si640c":
        "The single-pattern refinable wavelength, on NIST SRM 640c silicon "
        "at APS 11-BM, against an independent XND 1.42 refinement of the same "
        "scan.  Holding the certified cell is what makes a free lambda a "
        "measurement of the monochromator's calibration error, and the fit "
        "finds it +30 to +41 ppm off the beamline's stated value at many "
        "sigma.  The row worth reading is the pair: on XND's own 2-50 deg "
        "range the codes agree to 11 ppm, and that gap is entirely the "
        "asymmetry convention (rietx's FCJ axial divergence against XND's "
        "A_T2) -- restrict to the symmetric peaks where neither applies one "
        "and the agreement collapses to 0.4 ppm.  The sub-ppm number lives "
        "where the two codes model the same physics, and the residual is "
        "named rather than tuned away.",
    "test_acceptance_wavelength":
        "A parameter that is exactly degenerate in one pattern and "
        "measurable in several, on the two patterns of a published combined "
        "refinement whose stated method is precisely that. The bar worth "
        "reading is the third row: the refined wavelength reproduces, to 2 %, "
        "the cell disagreement the two patterns already showed when refined "
        "separately — a prediction made without freeing anything. The fourth "
        "adds the check that keeps it honest, which is that holding the other "
        "end measures the same ratio with the opposite sign.",
    "test_acceptance_magnetic":
        "A magnetic moment on real neutron data, and the refusal of one. "
        "The pair is one specimen either side of its ordering temperature, so "
        "the same moment model is asked twice: below T_N the report calls "
        "the moment supported, along a from either in-plane seed; above it "
        "the report calls it unsupported and Rwp does not move. No moment "
        "here is certified, so the rows are characterisation -- the second "
        "is the one that separates no moment from a small invented one.",
    "test_acceptance_magnetic_lamno3":
        "The second moment dataset, and the k = 0 case: LaMnO3 at 50 K on "
        "BT-1, from the GSAS-II Magnetic-I tutorial.  Two magnetic groups "
        "index every line, so the suite asks the tutorial's own question of "
        "both: Pn'ma' puts a supported moment along a and fits the pair of "
        "lines at 33.3 and 34.4 deg that Pnma, with its moment along c, does "
        "not.  The tutorial quotes no moment, so the rows are "
        "characterisation.",
}


def _suite_order() -> list[str]:
    seen: list[str] = []
    for c in CLAIMS:
        if c.module not in seen:
            seen.append(c.module)
    return seen


def render_markdown() -> str:
    """The full ``docs/VALIDATION.md``, generated from the registry above."""
    out: list[str] = []
    w = out.append

    w("# rietx — validation matrix\n")
    w("<!-- GENERATED FILE — do not edit by hand.\n"
      "     Source: tests/validation_matrix.py\n"
      "     Regenerate: .venv/bin/python -m tests.validation_matrix\n"
      "     Guarded by: tests/test_validation_matrix.py (fast suite) -->\n")
    w("Every real-data assertion in this repository, and what its tolerance "
      "is\nreferenced to. A bar without its reference value is not a claim: "
      "`abs(a - 4.156780) <\n2e-4` and `abs(delta_a) < 1e-9` look alike and "
      "are not remotely the same\nstatement — the first is a certified value "
      "the fit does not reach and does not\nclaim to, the second is two of "
      "our own fits that must agree to floating point.\n")
    w("The policy this table implements is in "
      "[DESIGN.md](DESIGN.md#testing--validation-policy);\nthe measured "
      "milestone records are in [milestones/](milestones/).\n")

    w("## The one rule that shapes everything below\n")
    w("**Judge a correction by what it changed, never by delta Rwp.** Of the "
      "eight\ncorrections in v0.5, two provably cannot move Rwp, one moves it "
      "the *wrong way*\nwhen it is right, and the two largest accuracy wins "
      "are invisible in it. A\nvalidation matrix whose columns were agreement "
      "indices would score that\nmilestone as having delivered nothing — "
      "which is why two of the tiers below\nare kinds of evidence rather than "
      "kinds of tolerance.\n")

    w("## Tiers\n")
    for name, rule in TIERS.items():
        w(f"### `{name}`\n")
        w(rule + "\n")

    w("## Start dependence\n")
    w("How many independent starting points a quoted number has to survive. "
      "This is\na verification axis because it was measured to change a "
      "conclusion: sweeping the\nStephens strain seed over 400/800/1600/3000 "
      "on round-robin brucite leaves the\ncoefficients spanning ~100 % "
      "relative spread under *both* solvers, and moves the\nunconstrained fit "
      "in and out of the physical cone (15, 12, 0, 0 reflections\nviolating). "
      "A single-start acceptance number would have called that specimen\n"
      "either fine or broken depending on which seed the suite happened to "
      "pin.\n")
    w("1. A **cell parameter, weight fraction or scale** may be quoted from "
      "one start.\n   These are well-conditioned and the staged plan reaches "
      "the same basin from any\n   sane starting model. Every `certificate`, "
      "`cross_code` and `spread` row below\n   is single-start, and that is "
      "not a weakness.\n"
      "2. A **width or shape parameter entering through a square root, a "
      "cone, or a\n   softplus floor** must survive a documented sweep before "
      "any number is quoted\n   from it — that is the class where the "
      "objective is flat or non-convex near\n   the start.\n"
      "3. When a sweep is run and the parameters move but the **conclusion** "
      "does not,\n   the conclusion is what gets recorded and the sweep goes "
      "in the docstring. Pinning\n   a per-seed number would convert a known "
      "instability into a flaky test.\n")

    w("## Datasets\n")
    w("| Key | File | Role | What it is |")
    w("|---|---|---|---|")
    roles = {
        "absolute": "**absolute anchor**",
        "cross_code": "cross-code",
        "consistency": "consistency only — *never* an anchor",
        "characterisation": "characterisation",
    }
    for key, ds in DATASETS.items():
        where = (f"`{ds.path}` (fetched by `tests/local_data.py`, not committed)"
                 if ds.local else f"`tests/data/{ds.path}`")
        w(f"| `{key}` | {where} | {roles[ds.role]} | "
          f"{ds.description} |")
    w("")
    w("`consistency` is a fence, not a label: 11-BM calibrated its wavelength "
      "against\nSRM 660a LaB6 itself, so a refined LaB6 cell from that file "
      "reproduces the\ncertificate by construction. A guard refuses to let "
      "any such dataset carry a\n`certificate` row.\n")

    w("## Features\n")
    w("Each feature of `rietx.features.FEATURES` (WP-2010), with what verifies "
      "it and what\nvalidates it. A claim names the feature its bar is about "
      "(`Claim.features`). A\nclaim validates only against an independent "
      "measurement: `certificate` and\n`spread` rows do, and a `prediction` "
      "row does only where its `reference_kind` is\n`independent_measurement`. "
      "Every dataset in the tree is development data, so a\nvalidation here is "
      "a validation on development data (DESIGN.md § Rules, 2). A\nfeature with "
      "no independent measurement is *not yet validated*, which says\nnothing "
      "against it and is not *provisional*.\n")
    w("The `prediction` rows that verify rather than validate, by that rule: "
      + ", ".join(f"`{c.test}` ({c.reference_kind})"
                  for c in CLAIMS
                  if "prediction" in c.tiers and not validates(c)) + ".\n")
    from rietx.features import FEATURES
    for name, feature in FEATURES.items():
        rows = [c for c in CLAIMS if name in c.features]
        verifying = [c for c in rows if verifies(c)]
        validating = [c for c in rows if validates(c)]
        w(f"### `{name}`\n")
        w(f"{feature.title}.\n")
        parts = []
        if verifying:
            parts.append(", ".join(f"`{c.test}`" for c in verifying))
        if name in FEATURE_TESTS:
            parts.append("unit tests " + ", ".join(
                f"`tests/{t}`" for t in FEATURE_TESTS[name]))
        w("**Verified by:** " + "; ".join(parts) + "\n")
        if validating:
            for c in validating:
                ds = DATASETS[c.dataset]
                w(f"**Validated by:** `{c.test}`, dataset `{c.dataset}` "
                  f"({ds.state} data).\n")
                w(f"- *Reference value:* {c.reference}")
                w(f"- *Domain:* {c.domain}")
                w(f"- *Mismatch:* {c.measured}\n")
            w("**State:** validated on development data.\n")
        else:
            w("**State:** not yet validated.\n")

    w("## The matrix\n")
    for module in _suite_order():
        rows = [c for c in CLAIMS if c.module == module]
        w(f"### `tests/{module}.py`\n")
        w(SUITE_INTROS[module] + "\n")
        for c in rows:
            tiers = " ".join(f"`{t}`" for t in c.tiers)
            w(f"#### `{c.test}`\n")
            w(f"{tiers} · dataset `{c.dataset}`"
              + (f" · survives {c.starts} starts" if c.starts > 1 else "")
              + "\n")
            w(f"**Claims:** {c.claim}\n")
            if c.reference:
                w(f"**Referenced to:** {c.reference}\n")
            if c.measured:
                w(f"**Measured:** {c.measured}\n")
            if c.diagnostics:
                shown = ", ".join(
                    (f"`{d[1:]}` asserted *absent*" if d.startswith("!")
                     else f"`{d}`") for d in c.diagnostics)
                w(f"**Diagnostics:** {shown}\n")

    w("## The one default this matrix decided\n")
    w("`Source.dispersion` shipped opt-in through v0.6 so that landing it did "
      "not\ninvalidate the record. WP-1001 was chartered to decide whether it "
      "should be the\ndefault, and measured the question rather than "
      "inheriting the recommendation.\n")
    w("**For it.** Dispersion is the only correction in the package that "
      "needs *no\ninformation the caller does not already have*. Capillary "
      "absorption wants muR,\nroughness a surface, Stephens a strain model, "
      "March-Dollase a habit — dispersion\nwants the species and the "
      "wavelength, both already in the model. Neglecting it\ncosts RMS 2.26 "
      "-> 0.69 wt % on round-robin QPA (0.62 on 1.9.0).\n")
    w("**The anchors survive.** SRM 660c's cell does not move (4.156882 A "
      "either way since WP-1938, 4.156895 A before).\nCorundum's c/a against SRM 676a's certified ratio moves +30.2 -> +30.6 "
      "ppm against a 100 ppm bar —\nmeasured for this WP, since WP-0504 never "
      "checked it. And Rwp on corundum gets\n*worse*, 14.574 -> 14.725 %, "
      "while the physics gets better: the rule at the top of\nthis document, "
      "now at the level of a package default.\n")
    w("**Against it, measured.** A wavelength inside an absorption-edge "
      "interval\n**raises** rather than degrading — 12 of 1176 (element x "
      "shipped anode)\ncombinations including Eu and Ho at Cu Ka, and "
      "0.0-1.2 % of arbitrary synchrotron\nwavelengths depending on the "
      "specimen. Raising is kept deliberately: a selective\nfallback would "
      "leave some species corrected and others not, manufacturing exactly\n"
      "the unequal cross-phase bias the correction exists to remove, which is "
      "*worse*\nthan uniformly declining. `dispersion = None` is the one-line "
      "escape and the\ndiagnostic names it.\n")
    w("**Decided: flipped.** Absorbing it moved 21 tests, and the shape of "
      "that cost is\nthe lasting lesson — nine were bit-identity goldens with "
      "no opinion about\ndispersion at all; they simply inherited it. Every "
      "test that pins a number now\ndeclares this setting explicitly, and "
      "every golden is bit-identical again, which\nis the evidence the flip "
      "touched physics and not plumbing. Two knock-on effects\nare recorded "
      "rather than tuned away:\n")
    w("- Light-atom ADPs come back **less precise even as they come back less "
      "biased**:\n  rutile U11/U33 separate at 5.1 sigma with the block on "
      "against 5.5 sigma without,\n  because f\" raises the heavy atom's "
      "share of every reflection.\n"
      "- The calibrate -> freeze -> refine size/strain split degrades from "
      "27 % low to\n  39 % low — a bar that was already marginal on a "
      "degenerate direction\n  (lor_size, gauss_strain and the frozen "
      "instrument X are one correlated triple).\n")

    w("## Known gaps\n")
    w("A matrix that lists only what passed is marketing. These are the holes "
      "a reader\nshould know about before trusting a number, each with what "
      "would close it.\n")
    for title, body in GAPS:
        w(f"- **{title}** {body}\n")

    return "\n".join(out).rstrip() + "\n"


if __name__ == "__main__":  # pragma: no cover - regeneration entry point
    import pathlib

    target = pathlib.Path(__file__).resolve().parents[1] / "docs" / "VALIDATION.md"
    target.write_text(render_markdown(), encoding="utf-8", newline="\n")
    print(f"wrote {target} ({len(CLAIMS)} claims, {len(TIERS)} tiers)")
