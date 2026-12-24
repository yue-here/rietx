"""v0.3 QPA acceptance: IUCr CPD Quantitative Phase Analysis Round Robin.

Samples 1a-1h (corundum/zincite/fluorite, trace→major for each phase),
sample 2 (+ platy brucite → preferred orientation) and sample 4
(corundum/magnetite/zircon → microabsorption), measured on the CPD's Philips
3020 Bragg-Brentano goniometer with the Cu Kα doublet and a diffracted-beam
graphite monochromator (full instrument record and the weighed "truth" table:
``tests/data/README.md``).  References: Madsen, Scarlett, Cranswick & Lwin
(2001) J. Appl. Cryst. 34, 409 (samples 1a-1h); Scarlett et al. (2002)
J. Appl. Cryst. 35, 383 (samples 2-4).

Unlike the FAP acceptance there is no other code's protocol to mirror — the
comparison target is the *weighed composition*, not another Rietveld result —
so the protocol is this package's own lab QPA plan, stated here and identical
for every mixture: scale+background → zero+displacement → cells → instrument
profile → Kα2 ratio + axial → per-phase size/strain broadening → Biso, with
atomic coordinates held at single-crystal literature values, no internal
standard, and (sample 2) a March-Dollase r on brucite's (001) as the only
texture parameter.  Fractions are Hill-Howard ZMV over the modelled
crystalline phases (``RefinementResult.qpa``).

Tolerances are referenced to the **published participant spread**, per the
validation policy (docs/DESIGN.md) and the WP-0310 brief: even for the
deliberately well-behaved sample 1, participant-returned fractions scatter
over several wt % around the weighed values (Madsen 2001, Fig. 2 ternary —
"note the spread of results"); matching the weighed composition much better
than that spread would be suspicious, not a triumph.  Hence: **6 wt % absolute
per major phase, 2 wt % for trace phases (< 5 wt % weighed)** for sample 1,
the same majors band for sample 2, and *no accuracy band at all* for sample 4
— which the round robin designed to defeat the Brindley model ("really beyond
the limits of the Brindley model in this case", Scarlett 2002) and which this
suite treats as a characterisation: the test asserts the bias *shape*, that
the µR fence fires, and that the correction moves the extreme phases toward
the weighed values, not that the numbers land.

**Measured results** (2026-07-24, recorded in docs/milestones/v0.3.md):
sample-1 worst |ΔW| = 5.1 wt % (1f zincite), traces ≤ 1.3 wt %; the signed
errors have a stable shape — zincite low (mean −2.7), corundum high (+1.7),
fluorite mildly high (+1.0) — asserted as a shape below rather than absorbed
into a wider band.  **WP-0504 re-derived that shape**: it is mostly the
*anomalous scattering these fits omit* (this suite runs dispersion-off on
purpose, so its numbers stay comparable to v0.3), not microabsorption as v0.3
supposed — see the shape test's docstring and
``test_acceptance_dispersion.py``, where enabling it takes the overall RMS
error from 2.26 to 0.69 wt % (0.62 on 1.9.0).  Sample 2:
worst 3.0 wt % with brucite March-Dollase r ≈ 0.67 (< 1 = platy in
Bragg-Brentano reflection geometry, the expected habit).  Sample 4
uncorrected: corundum +24, magnetite −15, zircon −9 wt %; Brindley with
order-of-magnitude radii improves corundum and magnetite but not zircon, and
the BRINDLEY_OUTSIDE_REGIME fence fires on magnetite/zircon — the WP-0305
machinery correctly refusing confidence outside its regime.

The statistical σ(W) propagated from the correlated scale covariance is
0.12-0.74 wt % (median 0.42 over cpd-1a to 1h), several times below the
measured errors.
That is not a defect of the propagation: QPA accuracy on real mixtures is
dominated by intensity-level systematics (microabsorption, residual texture,
fixed-structure approximations) that no scale covariance can see.  The tests
assert σ(W) is present and positive, and the tolerances above never lean on it.
"""

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.structure import PreferredOrientation, SphericalHarmonicTexture

DATA = Path(__file__).parent / "data" / "qarr"
OUT = Path(__file__).parent / "output"

#: CPD "Weighed and Measured Values" (8 Nov 1999), mass %.  XRF cross-checks
#: on the same page agree with these to < 1 wt %.
WEIGHED = {
    "cpd-1a": {"corundum": 1.15, "zincite": 4.04, "fluorite": 94.81},
    "cpd-1b": {"corundum": 94.31, "zincite": 1.36, "fluorite": 4.33},
    "cpd-1c": {"corundum": 5.04, "zincite": 93.59, "fluorite": 1.36},
    "cpd-1d": {"corundum": 13.53, "zincite": 32.89, "fluorite": 53.58},
    "cpd-1e": {"corundum": 55.12, "zincite": 15.25, "fluorite": 29.62},
    "cpd-1f": {"corundum": 27.06, "zincite": 55.22, "fluorite": 17.72},
    "cpd-1g": {"corundum": 31.37, "zincite": 34.21, "fluorite": 34.42},
    "cpd-1h": {"corundum": 35.12, "zincite": 30.19, "fluorite": 34.69},
    "cpd-2": {"corundum": 21.27, "zincite": 19.94, "fluorite": 22.53,
              "brucite": 36.26},
    "cpd-4": {"corundum": 50.46, "magnetite": 19.64, "zircon": 29.90},
}

SAMPLE1 = tuple(f"cpd-1{c}" for c in "abcdefgh")
MAJOR_TOL = 6.0   # wt %, referenced to the sample-1 participant spread
TRACE_TOL = 2.0   # wt %, phases weighed below 5 wt %


def _p(v, **kw):
    return rx.Parameter(value=v, **kw)


def _phase(name, sg, cell, atoms, **kw):
    a, b, c, al, be, ga = cell
    return rx.Phase(
        name=name, space_group=sg,
        # cell bounds left open on purpose: the default per-stage window
        # (params.vector.cell_window) is anchored on the value each stage
        # starts from, and a finite bound here would suppress it
        cell=rx.Cell(a=_p(a), b=_p(b), c=_p(c),
                     alpha=_p(al), beta=_p(be), gamma=_p(ga)),
        atoms=[rx.Atom(label=lab, species=sp, x=_p(x), y=_p(y), z=_p(z),
                       biso=_p(biso, min=0.0, max=25.0))
               for lab, sp, x, y, z, biso in atoms],
        scale=_p(1e-3, min=0.0, transform="softplus"),
        lor_size=_p(0.02, min=0.0, transform="softplus"),
        lor_strain=_p(0.0, min=0.0, transform="softplus"),
        **kw)


def corundum_phase() -> rx.Phase:
    """α-Al₂O₃, R-3c (hexagonal axes); Lewis, Schwarzenbach & Flack (1982)
    Acta Cryst. A38, 733."""
    return _phase("corundum", "R -3 c", (4.7593, 4.7593, 12.9917, 90, 90, 120),
                  [("Al", "Al", 0.0, 0.0, 0.35216, 0.30),
                   ("O", "O", 0.30624, 0.0, 0.25, 0.30)])


def zincite_phase() -> rx.Phase:
    """ZnO wurtzite, P6₃mc; Kihara & Donnay (1985) Can. Mineral. 23, 647."""
    return _phase("zincite", "P 63 m c", (3.2499, 3.2499, 5.2066, 90, 90, 120),
                  [("Zn", "Zn", 1 / 3, 2 / 3, 0.0, 0.55),
                   ("O", "O", 1 / 3, 2 / 3, 0.3826, 0.55)])


def fluorite_phase() -> rx.Phase:
    """CaF₂, Fm-3m, a = 5.4631 Å; both sites fully fixed by symmetry."""
    return _phase("fluorite", "F m -3 m", (5.4631, 5.4631, 5.4631, 90, 90, 90),
                  [("Ca", "Ca", 0.0, 0.0, 0.0, 0.55),
                   ("F", "F", 0.25, 0.25, 0.25, 0.75)])


def brucite_phase(*, textured: bool = False, texture_order: int | None = None
                  ) -> rx.Phase:
    """Mg(OH)₂, P-3m1; Zigan & Rothbauer (1967) Z. Kristallogr. 125, 425
    (neutron, D → H).  H is invisible to X-rays but carries 3.5 % of the
    molar mass — omitting it would bias the ZMV fraction by that much, so it
    stays in the model with its Biso *held* (the biso stage below frees only
    Mg and O).  ``textured`` attaches the March-Dollase block on (001), the
    plate normal of this strongly platy mineral.  ``texture_order`` attaches
    the spherical-harmonics block to that order instead (WP-1960)."""
    kw = {}
    if textured:
        kw["preferred_orientation"] = PreferredOrientation(axis=(0, 0, 1))
    if texture_order is not None:
        kw["texture"] = SphericalHarmonicTexture(order=texture_order)
    return _phase("brucite", "P -3 m 1", (3.142, 3.142, 4.766, 90, 90, 120),
                  [("Mg", "Mg", 0.0, 0.0, 0.0, 0.70),
                   ("O", "O", 1 / 3, 2 / 3, 0.2216, 0.90),
                   ("H", "H", 1 / 3, 2 / 3, 0.4303, 2.5)], **kw)


def magnetite_phase() -> rx.Phase:
    """Fe₃O₄ inverse spinel, Fd-3m origin choice 2 (gemmi's bare symbol
    resolves to origin 1, so the ``:2`` is load-bearing); Fleet (1981)
    Acta Cryst. B37, 917."""
    return _phase("magnetite", "F d -3 m:2", (8.3941, 8.3941, 8.3941, 90, 90, 90),
                  [("FeT", "Fe", 0.125, 0.125, 0.125, 0.40),
                   ("FeO", "Fe", 0.5, 0.5, 0.5, 0.50),
                   ("O", "O", 0.2549, 0.2549, 0.2549, 0.60)])


def zircon_phase() -> rx.Phase:
    """ZrSiO₄, I4₁/amd origin choice 2; Hazen & Finger (1979) Am. Mineral.
    64, 196."""
    return _phase("zircon", "I 41/a m d:2", (6.6042, 6.6042, 5.9796, 90, 90, 90),
                  [("Zr", "Zr", 0.0, 0.75, 0.125, 0.35),
                   ("Si", "Si", 0.0, 0.25, 0.375, 0.35),
                   ("O", "O", 0.0, 0.0660, 0.1951, 0.55)])


def qarr_instrument() -> rx.Instrument:
    """The CPD standard-data-set instrument: Philips Bragg-Brentano, 17.3 cm
    radius, Cu Kα doublet on the NIST/Hölzer wavelength scale (what the
    ``CuKa`` preset ships and what the SRM 676a certificate uses — the
    Sietronics header's 1.54056 Å is the same line quoted at its older
    nominal value), diffracted-beam graphite monochromator (2θ_m ≈ 26.6° →
    polarization K ≈ 0.556)."""
    ins = rx.Instrument.bragg_brentano(radiation="CuKa",
                                       goniometer_radius_mm=173.0,
                                       monochromator_two_theta=26.6)
    ins.background = BackgroundChebyshev.with_terms(6)
    # Dispersion is DECLINED explicitly, not inherited.  It became the package
    # default in v1.0 (WP-1001); this suite and everything that imports its
    # instrument — sequential, srm676a, stephens — exist to stay comparable to
    # the v0.3 record, which was measured without it.  Stating it here rather
    # than riding the default is the point: a suite whose numbers move when a
    # default moves is not pinning a protocol.  The dispersion-ON arm of this
    # same protocol is test_acceptance_dispersion.py.
    ins.source.dispersion = None
    return ins


def seed_scales(structure: rx.Structure, ins: rx.Instrument,
                data: rx.PatternData) -> None:
    """Scale the phases so the summed calculated intensity matches the data
    (equal split between phases; stage 1 apportions).  Deterministic, and
    keeps TRF's first stage within the softplus transform's live range."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    model = compile_model(structure, ins, data, mode="rietveld")
    table = ParameterTable(structure, ins)
    y = model.evaluate(table.decode(table.x0()))
    obs = np.asarray(data.intensity)
    ratio = float((obs.sum() - obs.min() * len(obs)) / max(float(y.sum()), 1e-9))
    for ph in structure.phases:
        ph.scale.value *= ratio / len(structure.phases)


def qpa_plan(*, biso_globs: tuple[str, ...] = ("phases.*.atoms.*.biso",),
             texture: bool = False) -> rx.RefinementPlan:
    """The QPA protocol of this module's docstring.  The sample-broadening
    stage seeds its softplus terms off the exact-zero floor (lor_strain and
    the gauss terms start at 0, where the softplus gradient is dead)."""
    stages = [
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("zero_disp", ["instrument.zero_shift",
                               "instrument.geometry.sample_displacement"]),
        rx.Stage("cell", ["phases.*.cell.*"]),
        rx.Stage("profile_w", ["instrument.profile.w"]),
        rx.Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                             "instrument.profile.x", "instrument.profile.y"]),
        # Axial and Kα2 before the specimen widths (WP-2017 § Inherited,
        # 2026-11-19): from sample_broadening on, the width twin hold freezes
        # U, X and Y, so they must have seen the asymmetry terms first.
        rx.Stage("lines_axial", ["instrument.source.lines.*.weight",
                                 "instrument.geometry.axial_sl"]),
        rx.Stage("sample_broadening",
                 ["phases.*.lor_size", "phases.*.lor_strain",
                  "phases.*.gauss_size", "phases.*.gauss_strain"], seed=1e-4),
        rx.Stage("biso", list(biso_globs)),
    ]
    if texture:
        # either orientation model's block; each glob matches only a declared one
        stages.append(rx.Stage("po", ["phases.*.preferred_orientation.r",
                                      "phases.*.texture.*"]))
    plan = rx.RefinementPlan(stages=stages)
    # WP-1123: the shipped convergence schedule, named rather than inherited.
    # Every stage but the last stops at 1e-6 and the last at the solver's own
    # 1e-9, which is what a user's own run does — so these numbers are the
    # ones the package actually produces.  None here would converge every
    # stage; measured cost of the schedule on this protocol is <= 0.02 esd.
    plan.intermediate_ftol = 1e-6
    plan.closing_window_tol = 1e-3   # WP-2002: the shipped closing stage, named rather than inherited
    return plan


def _require_data():
    if not DATA.exists():
        pytest.skip("IUCr QPA round-robin dataset not present")


def _fit(sample: str, phases: list[rx.Phase], *, plan: rx.RefinementPlan,
         label: str | None = None):
    data = rx.read_pattern(DATA / f"{sample}.prn")
    structure = rx.Structure(phases=phases)
    ins = qarr_instrument()
    seed_scales(structure, ins, data)
    ref = rx.Refinement(structure, ins)
    result = ref.fit(data, plan=plan)
    OUT.mkdir(exist_ok=True)
    name = label or sample
    result.plot(path=str(OUT / f"qarr_{name}.png"))
    result.plot(path=str(OUT / f"qarr_{name}_lowangle.png"),
                two_theta_limits=(15.0, 60.0))
    import matplotlib.pyplot as plt
    plt.close("all")   # plot() hands back live figures; 24 of them add up
    return ref, result


def _fractions_pct(result) -> dict[str, float]:
    return {r.name: 100.0 * r.weight_fraction for r in result.qpa.phases}


# -- reader ----------------------------------------------------------------

def test_read_prn_two_column_ascii():
    """The CPD ``col``-format ``.prn`` files (2θ°, counts) are plain two-column
    ASCII and must land in the generic xy reader: 7251 points, 5-150° at
    0.02°, no σ column → ``sigma`` unset so Poisson √max(y,1) applies
    downstream (the weighting invariant)."""
    _require_data()
    for name in ("cpd-1g", "cpd-1e", "corundum"):   # 1e carries a trailing blank line
        d = rx.read_pattern(DATA / f"{name}.prn")
        tt = np.asarray(d.two_theta)
        assert len(tt) == 7251
        assert tt[0] == pytest.approx(5.0) and tt[-1] == pytest.approx(150.0)
        # cpd-1e writes some ordinates truncated to 7 chars ("8.059999"), so
        # the grid is uniform only to ~1 µdeg
        assert np.allclose(np.diff(tt), 0.02, atol=1e-5)
        assert d.sigma is None
        assert np.all(np.asarray(d.intensity) >= 0)


# -- sample 1: eight corundum/zincite/fluorite mixtures --------------------

#: ``sample1_results`` — all eight mixtures fitted once, under the identical
#: protocol — lives in ``tests/conftest.py`` at session scope, because
#: ``test_acceptance_sequential``'s unchained baseline was an exact
#: re-derivation of it.  Consumers carry the matching ``xdist_group``.


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-sample1")
@pytest.mark.parametrize("sample", SAMPLE1)
def test_sample1_fractions_within_participant_spread(sample1_results, sample):
    result = sample1_results[sample]
    assert result.status == "converged"
    assert result.statistics.n_points == 7251
    assert result.statistics.rwp < 0.20
    assert result.statistics.gof < 2.0

    got = _fractions_pct(result)
    assert sum(got.values()) == pytest.approx(100.0, abs=1e-6)
    for name, w_true in WEIGHED[sample].items():
        tol = TRACE_TOL if w_true < 5.05 else MAJOR_TOL
        assert abs(got[name] - w_true) < tol, \
            f"{sample} {name}: {got[name]:.2f} vs weighed {w_true:.2f}"
    # σ(W) from the correlated scale block: present, positive, and honest
    # about being statistical-only (docstring) — never used as the tolerance
    for row in result.qpa.phases:
        assert row.weight_fraction_stderr is not None
        assert 0.0 < row.weight_fraction_stderr < 0.02


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-sample1")
@pytest.mark.parametrize("sample", SAMPLE1)
def test_flank_lobes_name_their_peak_and_buy_no_impurity(sample1_results, sample):
    """WP-1977's acceptance.  Each strong line leaves a misfit lobe on its
    flank, 0.15-0.29° below it on cpd-1c and cpd-1f, and with the ticks on the
    peaks (WP-1908) the 0.08° window lists them.  Each such row within 0.5°
    of a strong line (drawn height above a tenth of the pattern's tallest)
    now says it sits unresolved on a drawn peak (``UnmatchedPeak.flank``),
    and Layer 2 suggests no impurity phase: the mixtures were weighed from
    three known phases.  On the tree before, cpd-1b got ``add_impurity_phase``
    at 0.50 from such rows."""
    result = sample1_results[sample]
    tt = np.asarray(result.two_theta)
    bragg = np.asarray(result.y_calc) - np.asarray(result.y_background)
    ticks = np.concatenate([np.asarray(v) for v in result.ticks.values()])
    height = bragg[np.clip(np.searchsorted(tt, ticks), 0, len(tt) - 1)]
    strong = ticks[height > 0.1 * bragg.max()]
    report = rx.build_report(result)
    near = [u for u in report.unmatched if u.kind == "unmatched_obs"
            and np.min(np.abs(strong - u.two_theta)) < 0.5]
    loose = [(round(u.two_theta, 2), round(u.height_over_sigma, 1))
             for u in near if not u.flank.on_flank]
    assert loose == [], f"{sample}: {loose}"
    impurity = [a.confidence for a in report.suggested_actions
                if a.kind == "add_impurity_phase" and a.active]
    assert impurity == [], f"{sample}: add_impurity_phase {impurity}"


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-sample1")
def test_a_supported_trace_phase_is_never_held(sample1_results):
    """``cell_window``'s own counter-example, one tier up (WP-1301).

    Lives here rather than beside the rest of the hold's tests
    (``tests/test_held_phase.py``) because it reads this suite's shared
    fixture, and xdist unions every ``xdist_group`` mark on an item: a second
    group on the file would have put it in ``held-phase_qpa-sample1`` and
    refitted all eight mixtures on another worker.

    ``cpd-1c`` is 1.36 wt % fluorite by weighing — a trace phase that is
    genuinely there.  Windowing every phase rather than only the invisible ones
    cost that fit its iteration budget and 2.7 wt % of its corundum (WP-1110);
    a hold is stronger than a window, so the same restriction has to hold here,
    and it is asserted on the record rather than on the outcome: no stage held
    any phase's parameter.  The plan frees the instrument widths and then the
    specimen ones, so the instrument twins are held from ``sample_broadening``
    on (WP-2002), and those are the only paths ``held`` may carry.
    """
    result = sample1_results["cpd-1c"]
    for stage in result.stages:
        phase_held = [p for p in stage.held if p not in stage.width_twins_held]
        assert phase_held == [] and stage.released == [], stage.name
    assert not [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]


#: χ² of the two fits below, halfway between where they stopped while the
#: Gaussian width columns were secants (1.671232 and 2.392669) and where they
#: end on the tangent (1.671217 and 2.392520; darwin/arm64, 2026-12-23).
#: The gaps are 0.06 and 0.45 in Δχ² over χ²_red.
WIDTH_FLOOR_CHI2 = {"cpd-1d": 1.671225, "cpd-2": 2.392600}


def _reached_its_minimum(sample: str, result) -> None:
    """The last stage stopped because its step was small and not because no
    step was accepted, below the χ² the stalled fit was left at (WP-2317)."""
    assert result.stages[-1].termination == "shift_over_esd"
    assert result.statistics.chi2 < WIDTH_FLOOR_CHI2[sample]


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-sample1")
def test_a_fit_with_reflections_on_the_width_floor_reaches_its_minimum(
        sample1_results):
    """WP-2317: cpd-1d ends with three reflections on the Gaussian width's
    floor.  Until its width columns were read on the tangent the last stage
    held every step off that floor and stopped as ``slow_descent`` after 106
    evaluations, 0.25 esd of the axial S/L from this answer."""
    _reached_its_minimum("cpd-1d", sample1_results["cpd-1d"])


@pytest.mark.slow
@pytest.mark.xdist_group("qpa-sample1")
def test_sample1_bias_has_the_dispersion_shape(sample1_results):
    """The residual inaccuracy is a *characterised systematic*, not noise:
    zincite comes back low and corundum high across the whole suite, and
    fluorite high as well.

    **Re-derived by WP-0504** (this docstring is the re-derivation WP-0310
    asked for; the assertions are unchanged, because this suite still runs
    dispersion-off).  v0.3 attributed the shape to untreated microabsorption
    (µ ≈ 282 vs 128 cm⁻¹ for the zincite/corundum pair) while flagging that
    fluorite's *positive* sign did not fit that story.  It does not: the
    leading term is the **neglected anomalous scattering** these fits run
    without.  At Cu Kα, Zn sits just below its K edge (f′ = −1.55) while Al
    and Ca sit above theirs, so each phase's Bragg power is mis-scaled by a
    different factor — 1.0542 corundum, 0.8441 zincite, 1.0728 fluorite — and
    QPA divides one phase's scale by another's.  That predicts all three signs
    with no free parameters.  Enabling the correction and refitting under this
    identical protocol takes the overall RMS error from 2.26 to 0.69 wt % and
    the worst |ΔW| from 5.13 to 1.37 (``test_acceptance_dispersion.py``; 0.62
    and 1.20 on 1.9.0).

    Microabsorption is real and still present in the ~0.6 wt % that remains;
    it is no longer the leading term.  Asserting the shape pins the
    explanation; a change that breaks it should fail here and prompt another
    re-derivation."""
    err = {name: [_fractions_pct(sample1_results[s])[name] - WEIGHED[s][name]
                  for s in SAMPLE1]
           for name in ("corundum", "zincite", "fluorite")}
    assert np.mean(err["zincite"]) < -1.0
    assert np.mean(err["corundum"]) > 0.5
    assert abs(np.mean(err["fluorite"])) < 2.0
    assert max(abs(e) for es in err.values() for e in es) < MAJOR_TOL


# -- sample 2: + platy brucite (preferred orientation) ---------------------

@pytest.mark.slow
def test_sample2_brucite_march_dollase():
    """Brucite is strongly platy (pure-pattern fit without texture: Rwp 55 %,
    GoF 8.5 — with March-Dollase: 19 %).  H's Biso is held (see
    ``brucite_phase``); brucite index 3 in the phase list below."""
    _require_data()
    biso = ("phases.0.atoms.*.biso", "phases.1.atoms.*.biso",
            "phases.2.atoms.*.biso", "phases.3.atoms.0.biso",
            "phases.3.atoms.1.biso")
    ref, result = _fit(
        "cpd-2",
        [corundum_phase(), zincite_phase(), fluorite_phase(),
         brucite_phase(textured=True)],
        plan=qpa_plan(biso_globs=biso, texture=True))

    assert result.status == "converged"
    # it stopped as ``exhausted_fp64``, one esd of the axial S/L away
    _reached_its_minimum("cpd-2", result)
    assert result.statistics.rwp < 0.18
    got = _fractions_pct(result)
    for name, w_true in WEIGHED["cpd-2"].items():
        assert abs(got[name] - w_true) < MAJOR_TOL, \
            f"cpd-2 {name}: {got[name]:.2f} vs weighed {w_true:.2f}"

    # r < 1 on the (001) plate normal = platy habit in reflection geometry
    # (model/preferred_orientation.py convention) — the physically expected
    # sense, and far enough from the r = 1 identity to be a real detection
    r = ref.fitted_structure.phases[3].preferred_orientation.r.value
    assert 0.4 < r < 0.9
    # H Biso was held at its starting value, not driven to a bound
    assert ref.fitted_structure.phases[3].atoms[2].biso.value == pytest.approx(2.5)


@pytest.mark.slow
@pytest.mark.parametrize("order", [4, 6])
def test_sample2_brucite_spherical_harmonics(order):
    """The March-Dollase protocol above with brucite's block swapped for the
    spherical-harmonics texture (WP-1960).  The weighed composition is the
    evidence, never Rwp.  Measured 2026-10-14, darwin/arm64: the largest
    error is 3.41 wt % at order 4 and 2.71 at order 6, against
    March-Dollase's 2.80 on the same protocol.  On the 1.10.0 tree, after
    WP-2002's closing stage and width twin hold, they read 3.71, 2.91 and
    3.01.  C2,0 must read platy, which
    in the frame of WP-1960 D2 (ψ = 0 on a reflection plate) is positive."""
    _require_data()
    biso = ("phases.0.atoms.*.biso", "phases.1.atoms.*.biso",
            "phases.2.atoms.*.biso", "phases.3.atoms.0.biso",
            "phases.3.atoms.1.biso")
    _ref, result = _fit(
        "cpd-2",
        [corundum_phase(), zincite_phase(), fluorite_phase(),
         brucite_phase(texture_order=order)],
        plan=qpa_plan(biso_globs=biso, texture=True), label=f"cpd-2_sh{order}")

    assert result.status == "converged"
    got = _fractions_pct(result)
    for name, w_true in WEIGHED["cpd-2"].items():
        assert abs(got[name] - w_true) < MAJOR_TOL, \
            f"cpd-2 order {order} {name}: {got[name]:.2f} vs weighed {w_true:.2f}"
    (c20,) = [r for r in result.parameters if r.path == "phases.3.texture.c2_0"]
    assert c20.value > 5.0 * c20.stderr > 0.0
    (row,) = result.texture
    assert row.name == "brucite" and row.texture_index > 1.2
    assert row.min_p_sphere > 0.0
    assert not [d for d in result.diagnostics if d.code == "TEXTURE_NOT_POSITIVE"]


# -- sample 4: microabsorption (designed to defeat Brindley) ---------------

@pytest.mark.slow
def test_sample4_microabsorption_characterised_not_hidden():
    """Coarse magnetite (µ ≈ 1165 cm⁻¹ at Cu Kα — Fe sits just above its K
    edge) against fine corundum (µ ≈ 128): the round robin built this sample
    to put microabsorption beyond the Brindley model, and participants'
    Rietveld fractions scattered accordingly (Scarlett 2002).  No accuracy
    band is claimed.  What *is* asserted: the bias has the microabsorption
    shape (absorbing phases suppressed, corundum inflated), the µR fence
    fires rather than the correction being trusted outside its regime, and
    the correction moves the two extreme phases toward the weighed values.
    Particle radii are order-of-magnitude estimates for the coarse fractions
    (no d50s are published with the dataset); the fence fires for any
    plausible choice — µR(magnetite) ≈ 0.06 already at R = 0.5 µm."""
    from rietx.optimize.qpa import BRINDLEY_MU_R_FENCE

    _require_data()
    phases = [corundum_phase(), magnetite_phase(), zircon_phase()]
    radii = {"corundum": 0.5, "magnetite": 5.0, "zircon": 1.5}
    for ph in phases:
        ph.particle_radius_um = radii[ph.name]
    _, result = _fit("cpd-4", phases, plan=qpa_plan())

    assert result.status == "converged"
    rows = {r.name: r for r in result.qpa.phases}
    err = {n: 100.0 * rows[n].weight_fraction - WEIGHED["cpd-4"][n] for n in rows}
    err_corr = {n: 100.0 * rows[n].weight_fraction_corrected - WEIGHED["cpd-4"][n]
                for n in rows}

    # the designed failure, in the microabsorption direction and far outside
    # the sample-1 band — this is what "characterise, don't tune away" means
    assert err["magnetite"] < -5.0
    assert err["zircon"] < -3.0
    assert err["corundum"] > 10.0
    assert abs(err["corundum"]) < 30.0            # regression ceiling only

    # the fence fires on the strongly absorbing coarse phases…
    fence = [d for d in result.diagnostics if d.code == "BRINDLEY_OUTSIDE_REGIME"]
    assert fence and "magnetite" in fence[0].where
    assert rows["magnetite"].mu_r > BRINDLEY_MU_R_FENCE
    # …and the correction still improves the two extreme phases (zircon it
    # does not — measured −9.2 → −9.4 wt %; that residual is the "beyond
    # Brindley" statement and is recorded, not asserted away)
    assert abs(err_corr["magnetite"]) < abs(err["magnetite"])
    assert abs(err_corr["corundum"]) < abs(err["corundum"])
    assert rows["magnetite"].brindley_tau < 1.0 < rows["corundum"].brindley_tau


# -- PONKCS: corundum as a phase of no known structure -----------------------

#: Fluorite's weight fraction over zincite's, divided by the weighed ratio, as
#: three programs published it on sample 1.  It needs no corundum, so it reads
#: the same in a PONKCS fit and an all-Rietveld one.  Reported beside rietx's,
#: never a bar: no paper states the displacement parameters' protocol (ruled
#: 2026-12-22, WP-2321).  TOPAS from the refined scales and ZMV of Scarlett &
#: Madsen (2006), Table I; KoalaRiet and SR5 from Madsen et al. (2001), Table 1,
#: the organisers' fits to their own data.  SR5's is the range over 1d-1h.
PUBLISHED_FL_ZN = {
    "TOPAS": {"cpd-1e": 0.9986},
    "KoalaRiet": {"cpd-1d": 1.004, "cpd-1e": 1.010, "cpd-1f": 1.004,
                  "cpd-1g": 1.005, "cpd-1h": 1.011},
    "SR5": (0.978, 0.998),
}


def _fl_zn_report(ratios: dict[str, float]) -> str:
    """rietx's fluorite-to-zincite ratios beside the published ones, on the
    mixtures where every phase is 13 wt % or more."""
    majors = [s for s in ratios if min(WEIGHED[s].values()) > 13.0]
    lines = ["fluorite/zincite over the weighed ratio (a report, no pass bar)",
             "  " + "program".ljust(10) + "".join(s[4:].rjust(8) for s in majors)]
    for name, row in {"rietx": ratios, **PUBLISHED_FL_ZN}.items():
        if isinstance(row, tuple):
            cells = f"   {row[0]:.3f} to {row[1]:.3f} over the five"
        else:
            cells = "".join((f"{row[s]:.3f}" if s in row else "-").rjust(8) for s in majors)
        lines.append("  " + name.ljust(10) + cells)
    return "\n".join(lines)


@pytest.mark.slow
def test_sample1_ponkcs_calibrated_on_1e_measures_every_mixture():
    """Scarlett & Madsen (2006) Example 1, on the round robin it was built on.

    Corundum is extracted by Pawley on 1e beside Rietveld zincite and
    fluorite, held as an |F|² table, and its cell mass is calibrated against
    zincite from 1e's weighed amounts (eq. 9).  The calibrated phase then
    measures all eight mixtures by an ordinary Rietveld fit, under the
    suite's plan with **dispersion declared on** (the paper's TOPAS fits
    include f′, f″; off, zincite's Rietveld fraction reads low and the
    calibration inherits that bias through the standard).

    Measured (2026-12-02, numpy, macOS arm64): ZM = 781.6 ± 14.2 on the
    table's scale, from 62 reflections.  Bias (weighed − measured) RMS
    0.37 wt %, worst 0.78 (fluorite, 1h); corundum −0.27 to +0.66.  The
    all-Rietveld arm under the same protocol: RMS 0.69, worst 1.37.  The
    paper's TOPAS hkl-phase corundum lies within about ±0.35 wt % of the
    weighed value (its Fig. 4); rietx's is inside that on four of eight
    mixtures, so the bands below are the suite's participant-spread bands,
    and the TOPAS figure is reported here, not asserted.

    Fluorite against zincite is printed beside three programs' published
    ratios (``pytest -s``, :data:`PUBLISHED_FL_ZN`), and nothing about it is
    asserted.
    """
    _require_data()
    from rietx.schemas.instrument import Dispersion

    def fit(sample, phases):
        data = rx.read_pattern(DATA / f"{sample}.prn")
        structure = rx.Structure(phases=phases)
        ins = qarr_instrument()
        ins.source.dispersion = Dispersion()   # declared, never inherited
        seed_scales(structure, ins, data)
        ref = rx.Refinement(structure, ins)
        return ref, ref.fit(data, plan=qpa_plan())

    pawley = corundum_phase().model_copy(update={"intensities": "pawley"})
    ref, res = fit("cpd-1e", [pawley, zincite_phase(), fluorite_phase()])
    assert res.status == "converged"
    assert res.qpa.structure_free_phases == ["corundum"]
    held = ref.extracted_phase("corundum")
    assert held.extracted_intensities.cell_mass is None

    ref, res = fit("cpd-1e", [held, zincite_phase(), fluorite_phase()])
    assert res.status == "converged"
    assert res.qpa.structure_free_phases == ["corundum"]
    cal = ref.calibrate_cell_mass("corundum", standard="zincite",
                                  weighed=WEIGHED["cpd-1e"])
    assert cal.stderr is not None and 0.0 < cal.stderr < 0.05 * cal.cell_mass

    fl_zn = {}
    for sample in SAMPLE1:
        _r, result = fit(sample, [cal.calibrated_phase.model_copy(deep=True),
                                  zincite_phase(), fluorite_phase()])
        assert result.status == "converged"
        assert result.qpa.structure_free_phases == []
        got = _fractions_pct(result)
        assert sum(got.values()) == pytest.approx(100.0, abs=1e-6)
        for name, w_true in WEIGHED[sample].items():
            tol = TRACE_TOL if w_true < 5.05 else MAJOR_TOL
            assert abs(got[name] - w_true) < tol, \
                f"{sample} {name}: {got[name]:.2f} vs weighed {w_true:.2f}"
        row = next(r for r in result.qpa.phases if r.name == "corundum")
        assert row.cell_mass_calibration is not None
        assert row.weight_fraction_stderr is not None
        weighed = WEIGHED[sample]
        fl_zn[sample] = (got["fluorite"] / got["zincite"]
                         * weighed["zincite"] / weighed["fluorite"])
    print("\n" + _fl_zn_report(fl_zn))
