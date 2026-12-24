"""Starting values that do not change the answer (WP-2002, batch items B3 and B9).

Four tests.  The first, below, is B3's roughness seed.  The second is B9's peak-width
start, and its record is in its own docstring.  The third is the same roughness
seed under Pitschke's c (WP-2018 C20), recorded in its own docstring too.  The
fourth is a pattern where the start of Pitschke's τ does change the answer.

The roughness stage's seed does not change the answer.
``strategy.staged._ROUGHNESS_STAGE`` starts Suortti's b at 0.3.  On its floor
of 0 the correction is the identity, and GSAS-II starts there.  b is bimodal
(``RoughnessSuortti``'s docstring): one low-angle depression is reached by two
values of b, one on each side of a sensitivity peak.  So the start could pick
the branch, and through roughness's trade with Biso it could pick the Biso.

Measured on 2026-10-20 (macOS arm64, worktree venv ``[dev]``) on five lab
Bragg-Brentano patterns from three laboratories (NIST, the GSAS-II lab data,
the CPD round robin's CSIRO instrument), so three families.  Each ran its own acceptance protocol with a Suortti
block declared and the roughness stage appended last, once from b = 0.3 and
once from b = 0.  Every Biso, every scale and b agreed between the two starts
to within 2.7e-3 of the smaller of their two esds.  χ² agreed to 1.4e-4
relative or better.

=========================  ====================  ====================  ==========
family                     b from 0.3            b from 0              max Δ/esd
=========================  ====================  ====================  ==========
FAP (this file)            0.8126(3185), high    0.8127(3185), high    9.4e-5
SRM 660c LaB6              0, off                0, off                2.7e-3
CPD corundum               0, off                0, off                3.8e-5
CPD fluorite               0.024(5.6), low       0.012(5.6), low       2.1e-3
CPD zincite                0.33 with a = 1, off  0, off                7.2e-6
=========================  ====================  ====================  ==========

"high" and "low" are the side of the sensitivity peak, computed at the fitted
a for each pattern's lowest angle (0.369 for FAP from 15°).  "off" means
R ≡ 1, either from b = 0 or from a = 1.  Biso sat the same distance from each
reference under both starts: NIST's CIF Uiso for LaB6 (+2.7 and +3.8 esd),
GSAS's converged FAP.EXP for FAP (+1.8 to +2.3 esd).  So neither start is
closer to a reference, and the ruled switch to GSAS-II's 0 does not apply.

FAP is the family this test fits, because only there does the data support a
roughness off its floor in both starts.  From b = 0 the fit must cross the
sensitivity peak to reach the high branch, which is the hazard the brief named.
The start costs iterations, never the answer: 20 from 0.3 against 91 from 0.

The margin is the width of the basin both starts sit in.  A stored start of
b = 1.5 reaches the same answer.  Starts of 2.5, 3.5 and 4.9 stall on the dead
branch, with the depression at 15° under 0.1, and the branch assertion below
fails on them.  That failure is how this test was shown to be able to fail.
So the basin's upper edge lies between 1.5 and 2.5, five to eight times the
seed.

Two things the table does not claim.  The *esds* of Biso and the scale differ
between starts on corundum (×1.3 to ×2.3) and zincite (×1.1 to ×4.4).  Both
are fits where roughness ends switched off, and the two starts stop at
different points of the off state (b = 0 with a free, or a = 1).  At a = 1 the
b column is identically zero, so b leaves the covariance and the neighbours'
esds are conditional; at b = 0 with a < 1 the floored b row stays in it and
theirs are marginal (WP-1929).  Pitschke's ``c`` shares the 0.3 literal, and
WP-2018 (C20) measured it on the same five patterns.  It is start-invariant on
all five since WP-2412, which
``test_the_pitschke_seed_does_not_change_the_answer`` asserts.

Dispersion is **declined**, inherited from ``build_fap_inputs`` and restated
below, because the FAP protocol is the cross-code row against GSAS.
"""

import dataclasses
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.model.corrections import surface_roughness_suortti
from rietx.schemas import RoughnessSuortti
from rietx.schemas.instrument import TCHZ_DEFAULTS
from rietx.strategy.staged import _ROUGHNESS_STAGE
from tests.test_acceptance_fap import _gsas_protocol_plan, build_fap_inputs
from tests.test_acceptance_srm660c import _nist_calibrated_plan, build_srm_inputs

OUT = Path(__file__).parent / "output"
B = "instrument.geometry.surface_roughness.b"
A = "instrument.geometry.surface_roughness.a"
#: agreement bar between the two starts, as a fraction of the larger esd.
#: Measured 9.4e-5 at most on this protocol, so the bar has ~100× margin.
ESD_FRACTION = 0.01
#: χ² agreement, relative.  Measured 1.1e-10.
CHI2_RELATIVE = 1e-6

pytestmark = pytest.mark.slow


def _fit(stage: rx.Stage, tag: str):
    data, structure, instrument = build_fap_inputs()
    instrument.source.dispersion = None
    instrument.geometry.surface_roughness = RoughnessSuortti()
    plan = _gsas_protocol_plan()
    plan.stages.append(stage)
    # the roughness stage's own seed, as last; the closing stage is
    # tests/test_closing_stage.py's
    plan.closing_window_tol = None
    ref = rx.Refinement(structure, instrument, history=False)
    result = ref.fit(data, plan=plan)
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / f"seed_invariance_fap_{tag}.png"))
    result.plot(path=str(OUT / f"seed_invariance_fap_{tag}_lowangle.png"),
                two_theta_limits=(15.0, 55.0))
    import matplotlib.pyplot as plt

    plt.close("all")
    return ref, result


def _sensitivity_peak(a: float, two_theta_min: float) -> float:
    """The b at which the depression at the lowest fitted angle is largest."""
    grid = np.linspace(0.005, 3.0, 3000)
    depth = 1.0 - surface_roughness_suortti(np.full(grid.size, two_theta_min),
                                            a, grid)
    return float(grid[int(np.argmax(depth))])


def test_the_roughness_seed_does_not_change_the_answer():
    shipped = _ROUGHNESS_STAGE[0]
    assert shipped.seed > 0.0, (
        "the shipped roughness stage no longer seeds b, so this comparison of "
        "its seed against a start at 0 compares 0 with 0; rethink the test")
    runs = {"seeded": _fit(shipped, "seeded"),
            "zero": _fit(dataclasses.replace(shipped, seed=0.0), "zero")}

    # the two arms really started apart, and both finished
    assert runs["seeded"][1].stages[-1].seeded == {B: shipped.seed}
    assert runs["zero"][1].stages[-1].seeded == {}
    for _, result in runs.values():
        assert result.stages[-1].name == "roughness"
        assert result.stages[-1].status == "converged"

    # the data support a roughness off its floor (depression 0.27 at 15°),
    # and both starts reach the branch above the sensitivity peak
    two_theta_min = 15.0
    for _, result in runs.values():
        values = {p.path: p.value for p in result.parameters}
        a, b = values[A], values[B]
        depression = 1.0 - float(surface_roughness_suortti(
            np.array([two_theta_min]), a, b)[0])
        assert depression > 0.1
        assert b > _sensitivity_peak(a, two_theta_min)

    # every Biso, the scale, a and b agree to a hundredth of their esds
    seeded = {p.path: p for p in runs["seeded"][1].parameters}
    zero = {p.path: p for p in runs["zero"][1].parameters}
    compared = [p for p in seeded
                if p.endswith(".biso") or p.endswith(".scale") or p in (A, B)]
    assert len(compared) == 7 + 1 + 2
    for path in compared:
        p, q = seeded[path], zero[path]
        assert p.stderr and q.stderr, f"{path} carries no esd"
        assert abs(p.value - q.value) <= ESD_FRACTION * max(p.stderr, q.stderr), path

    chi2 = [result.statistics.chi2 for _, result in runs.values()]
    assert abs(chi2[0] - chi2[1]) <= CHI2_RELATIVE * chi2[0]


SL = "instrument.geometry.axial_sl"
HL = "instrument.geometry.axial_hl"
#: today's start, and one a decade either side in the two widths every lab
#: Bragg-Brentano line moves furthest from it (w is a Gaussian FWHM², x a
#: Lorentzian FWHM, both in degrees 2θ)
WIDTH_STARTS = {"narrow": dict(TCHZ_DEFAULTS, w=1e-4, x=1e-4),
                "default": dict(TCHZ_DEFAULTS),
                "wide": dict(TCHZ_DEFAULTS, w=1e-2, x=1e-2)}


def _lab6_fit(widths: dict[str, float], tag: str) -> rx.RefinementResult:
    data, structure, instrument = build_srm_inputs()
    instrument.source.dispersion = None
    for name, value in widths.items():
        getattr(instrument.profile, name).value = value
    ref = rx.Refinement(structure, instrument, history=False)
    result = ref.fit(data, plan=_nist_calibrated_plan())
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / f"seed_invariance_lab6_{tag}.png"))
    result.plot(path=str(OUT / f"seed_invariance_lab6_{tag}_lowangle.png"),
                two_theta_limits=(20.0, 50.0))
    import matplotlib.pyplot as plt

    plt.close("all")
    return result


def _answer(result: rx.RefinementResult) -> dict:
    """Every refined parameter by path.

    The Finger-Cox-Jephcoat profile is symmetric in S/L and H/L, so the
    protocol frees S/L alone and holds H/L (WP-2012), and no pair is ordered.
    """
    return {p.path: p for p in result.parameters if p.vary}


def test_the_peak_width_start_does_not_change_the_answer():
    """The TCHZ width starts do not change the answer (WP-2002, batch item B9).

    ``TCHZ_DEFAULTS`` starts every width at u = v = y = 0, w = 1e-3 deg² and
    x = 1e-3 deg.  That is a synchrotron line of 0.032° FWHM.  Every X-ray
    preset (``bragg_brentano``, ``debye_scherrer``, ``flat_plate_transmission``)
    builds it, and so does a bare ``Instrument()``.  The ``.instprm`` and recipe
    readers start from it and overwrite each width the file states.

    Measured on 2026-10-20 (macOS arm64, worktree venv ``[dev]``) on three
    families: NIST (SRM 660c LaB6), the CPD round robin's CSIRO instrument
    (corundum, fluorite, zincite) and 11-BM (NAC, synchrotron).  Each ran its
    own acceptance protocol from today's start and from others.  The number is
    the largest |Δ|/esd over every reported parameter, against today's start.

    =====================  ======================  ==========  ==========
    family                 other start             max Δ/esd   χ² rel
    =====================  ======================  ==========  ==========
    SRM 660c LaB6          w, x = 1e-4             2.3e-6      6.5e-11
    SRM 660c LaB6          w, x = 1e-2             3.6e-6      1.2e-10
    SRM 660c LaB6          its file's 2e-3, 5e-3   4.7e-6      1.7e-10
    CPD corundum           w, x = 1e-4 / 1e-2      3.1e-5      7.6e-11
    CPD fluorite           w, x = 1e-4 / 1e-2      9.3e-5      2.6e-10
    CPD zincite            w, x = 1e-4             1.3e-4      2.0e-9
    11-BM NAC              its file's 2e-5, 2e-3   1.7e-8      7.7e-13
    =====================  ======================  ==========  ==========

    The CPD rows prove less than they seem to.  That protocol frees the
    phase's size and strain terms beside the instrument's widths, and they
    pair exactly: x with ``lor_size`` (both 1/cos θ), y with ``lor_strain``.
    Only each pair's sum is measured, so the start chooses the split.  On
    corundum the default start puts the whole 0.0432° of 1/cos θ width in
    ``lor_size`` and the wide start puts it in x.  The esds along those
    directions run from 0.27 to 7600, so the bar passes them trivially.  The
    shipped presets free the instrument widths alone, as the LaB6 protocol does,
    which is why this test fits LaB6.

    The margin is wide on lab data and one-sided on synchrotron data.  On LaB6,
    w and x from 1e-6 to the box maximum of 1.0 reach this answer, to 4.5e-4 of
    an esd, except starts with x at 0.02 or 0.03.  Those land 0.38 esd away in
    u, at χ² 0.25 % lower, for each w tried (1e-3, 2e-2, 3e-2).  Starts with x
    at 0.01 or 0.05 land here again.  The two are distinct minima, 46.7 apart
    in absolute χ² (N = 5332), the one from x = 0.03 the deeper.  They were
    nearly mirror images under the S/L ↔ H/L swap while both ratios were free,
    but the swap does not make them: with H/L held at 0.025 (WP-2012,
    2026-11-02) the protocol still has two minima 0.24 % apart in χ², differing
    in u by 0.6 esd, and the shipped start still reaches the shallower.  Their
    (100) reflections carry 39 and 40 FCJ nodes, but forcing either count at
    fixed parameters moves χ² by 1.4, and a refit at the other count moves u
    by 0.005 esd, so the count follows the widths and does not cause the split
    (measured by the B10 lane, 2026-10-21).  With the wide
    start's x set to 3e-2, the value assertion below fails, first on the cell
    (0.044 of its esd).  That failure is how this test was shown to be able to
    fail.  On NAC, starts of w from 1e-6
    to 3e-3 agree to 2.4e-5 of an esd, but w = x = 1e-2 (a 0.1° line against
    the beamline's 0.005°) loses the phase in the Le Bail pass, at Rwp 0.83
    against 0.093.  A start too narrow is safe on every family, and a start
    too wide is not, so the default sits on the safe side.

    One reading of ``TCHZ_DEFAULTS`` is not a start.  A protocol that holds an
    instrument width without a calibration holds it at this default.  FAP's GSAS
    protocol holds x at 1e-3, and x = 0 instead moves ``lor_size`` by exactly
    that 1e-3 (0.69 of its esd), at the same χ² to 3e-12.  This test does not
    cover it.

    Dispersion is **declined**, inherited from ``build_srm_inputs`` and
    restated in ``_lab6_fit``.
    """
    built = rx.Instrument.bragg_brentano().profile
    assert {name: getattr(built, name).value for name in TCHZ_DEFAULTS} == \
        WIDTH_STARTS["default"], (
            "the X-ray preset no longer builds TCHZ_DEFAULTS, so the default arm "
            "no longer tests the start a user gets; rethink the test")
    results = {tag: _lab6_fit(widths, tag) for tag, widths in WIDTH_STARTS.items()}
    for result in results.values():
        assert result.stages[-1].status == "converged"

    answers = {tag: _answer(result) for tag, result in results.items()}
    reference = answers["default"]
    # the two other starts sit a decade either side of the fitted w
    fitted_w = reference["instrument.profile.w"].value
    assert WIDTH_STARTS["narrow"]["w"] < fitted_w < WIDTH_STARTS["wide"]["w"]

    widths = {f"instrument.profile.{name}" for name in TCHZ_DEFAULTS}
    assert widths | {"phases.0.atoms.0.biso", "phases.0.atoms.1.biso",
                     "phases.0.scale", "phases.0.cell.a", SL} <= set(reference)
    assert HL not in reference, "the protocol holds H/L (WP-2012)"
    for tag in ("narrow", "wide"):
        other = answers[tag]
        assert set(other) == set(reference), tag
        for path, p in reference.items():
            q = other[path]
            assert p.stderr and q.stderr, f"{path} carries no esd"
            assert abs(p.value - q.value) <= ESD_FRACTION * max(p.stderr, q.stderr), \
                f"{tag}: {path}"
        chi2 = (results["default"].statistics.chi2, results[tag].statistics.chi2)
        assert abs(chi2[0] - chi2[1]) <= CHI2_RELATIVE * chi2[0], tag


#: WP-2017's bar between two arms, in plain esd (``stderr_uncorrected``).
PLAIN_ESD_BAR = 0.1
C_PITSCHKE = "instrument.geometry.surface_roughness.c"
TAU_PITSCHKE = "instrument.geometry.surface_roughness.tau"


def _pitschke_fit(family: str, seed: float | None, tau: float | None = None):
    """One family under its acceptance protocol, a ``RoughnessPitschke`` block
    declared and the shipped roughness stage appended last, c seeded as shipped
    (``seed=None``) or started at ``seed`` (WP-2018 C20's protocol).  τ starts at
    its shipped 0.05 unless ``tau`` gives another start."""
    from rietx.schemas.instrument import RoughnessPitschke

    if family == "fap":
        data, structure, instrument = build_fap_inputs()
        instrument.source.dispersion = None
        plan = _gsas_protocol_plan()
    elif family == "lab6":
        data, structure, instrument = build_srm_inputs()
        plan = _nist_calibrated_plan()
    else:
        from tests import test_acceptance_qpa_roundrobin as rr

        phase = {"corundum": rr.corundum_phase, "fluorite": rr.fluorite_phase,
                 "zincite": rr.zincite_phase}[family]()
        data = rx.read_pattern(rr.DATA / f"{family}.prn")
        structure = rx.Structure(phases=[phase])
        instrument = rr.qarr_instrument()
        rr.seed_scales(structure, instrument, data)
        plan = rr.qpa_plan()
    instrument.geometry.surface_roughness = RoughnessPitschke()
    if tau is not None:
        instrument.geometry.surface_roughness.tau.value = tau
    stage = _ROUGHNESS_STAGE[0]
    if seed is not None:
        stage = dataclasses.replace(stage, seed=seed)
    plan.stages.append(stage)
    plan.closing_window_tol = None
    return rx.Refinement(structure, instrument, history=False).fit(data, plan=plan)


def _moves(one: rx.RefinementResult, other: rx.RefinementResult) -> dict[str, float]:
    """How far each compared parameter moved between two fits, in the smaller of
    their two plain esds: every Biso and scale, and c and τ where both carry an
    esd (they carry none where roughness ends off)."""
    a = {p.path: p for p in one.parameters}
    b = {p.path: p for p in other.parameters}
    compared = [p for p in a if p.endswith((".biso", ".scale"))]
    assert compared
    for path in compared:
        p, q = a[path], b[path]
        assert p.stderr_uncorrected and q.stderr_uncorrected, f"{path} carries no esd"
    compared += [path for path in (C_PITSCHKE, TAU_PITSCHKE)
                 if path in a and path in b
                 and a[path].stderr_uncorrected and b[path].stderr_uncorrected]
    return {path: abs(a[path].value - b[path].value)
            / min(a[path].stderr_uncorrected, b[path].stderr_uncorrected)
            for path in compared}


@pytest.mark.parametrize("family", ["fap", "lab6", "fluorite", "zincite", "corundum"])
def test_the_pitschke_seed_does_not_change_the_answer(family):
    """Pitschke's c, seeded as shipped or started at 0, reaches one answer on all
    five lab patterns (WP-2018 C20, settled under Q11; corundum since WP-2412).

    The bar is WP-2017's 0.1 plain esd (``stderr_uncorrected``, the smaller of
    the two arms'), the one WP-2018 reads its pairs against.  Re-measured
    2026-12-22 on this test's protocol (Windows x86-64, ``[dev]``), the worst move
    over every Biso, scale, c and τ is 0.019 plain esd on FAP, 0.013 on LaB6,
    0.039 on fluorite (F Biso), 0.006 on zincite and 0.012 on corundum.
    WP-2018's own run (2026-11-16, ``docs/wp/2018-measure/roughness_seed.py``) read at most 0.013
    on the first four.

    **Corundum was decided by rounding until WP-2412.**  At c = 0 the model does
    not depend on τ, so τ's Jacobian column is exactly zero.  c's own gradient at
    τ = 0.05 points into its floor, so c stays at 0, and nothing in the data
    moves τ.  The step solve moved it all the same.  Another direction of this
    fit has an eigenvalue at the solver's cut, about 2e-12 of the largest, whose
    eigenvector carried a trace of τ when rounding kept it.  The step then put τ
    on 0 or 0.3, and from 0.3 the fit goes to the second answer below.  Over 73
    rounding-level changes of the starting w (1 + k·1e-14, |k| ≤ 400; macOS
    arm64, 2026-12-21) it went there 37 times and to the first answer 36 times.
    A column of exact zeros now takes no step (``optimize.lm._solve_step``).
    Over k = −7 to 7 on Windows x86-64 the start at 0 reached the first answer
    15 times of 15, where the solver before the change did so 7 times.

    If the zincite row fails with c = 2.10, τ = 0.177 and a scale 2.1 times
    larger, it has reached zincite's second answer, 4.7 % lower in χ² and outside
    the model's regime.  A start at τ = 0.3 still reaches it.  WP-2002 recorded
    it from c = 0, and no run since has.
    """
    seeded, zero = _pitschke_fit(family, None), _pitschke_fit(family, 0.0)
    assert seeded.stages[-1].seeded and not zero.stages[-1].seeded
    for path, move in _moves(seeded, zero).items():
        assert move <= PLAIN_ESD_BAR, path


def test_the_pitschke_seed_holds_with_reflections_past_the_data(monkeypatch):
    """Corundum's row of the test above with the reflection list carried 20°
    past the last channel (WP-2317).  The extra reflections put more lines on
    the Gaussian width's floor, and until that width's columns were read on
    its tangent the seeded fit stopped there as ``slow_descent`` after 106
    evaluations, its scale 0.58 plain esd from the other start's.  Both now
    stop on the step, 0.013 apart."""
    from rietx.model import forward

    monkeypatch.setattr(forward, "REFLECTION_MARGIN_DEG", 20.0)
    seeded, zero = _pitschke_fit("corundum", None), _pitschke_fit("corundum", 0.0)
    OUT.mkdir(exist_ok=True)
    seeded.plot(path=str(OUT / "seed_invariance_corundum_margin20.png"))
    seeded.plot(path=str(OUT / "seed_invariance_corundum_margin20_zoom.png"),
                two_theta_limits=(34.0, 46.0))
    assert seeded.stages[-1].termination == "shift_over_esd"
    for path, move in _moves(seeded, zero).items():
        assert move <= PLAIN_ESD_BAR, path


def test_the_pitschke_tau_start_picks_between_two_answers_on_corundum():
    """CPD corundum has two Pitschke answers, and the start of τ picks one
    (WP-2018 C20).

    *Off*: R ≡ 1, reached from the shipped start (c seeded at 0.3, τ at 0.05).
    *Ceiling*: τ on its 0.3 bound with c = 0.022, reached from τ = 0.3, past the
    model's regime and 4e-4 lower in χ² (relative).  Al Biso differs between them
    by 0.8 plain esd, eight times the bar the test above meets.  The gap stayed
    within 0.806 to 0.816 over 15 rounding-level changes of the start on each of
    the compiled and numpy paths (macOS arm64, 2026-12-21).
    """
    off = _pitschke_fit("corundum", None)
    ceiling = _pitschke_fit("corundum", None, tau=0.3)
    a = {p.path: p for p in off.parameters}
    b = {p.path: p for p in ceiling.parameters}
    assert a[C_PITSCHKE].value * a[TAU_PITSCHKE].value < 1e-9      # R ≡ 1
    assert b[TAU_PITSCHKE].at_bound and b[C_PITSCHKE].value > 0.01
    codes = [{d.code for d in result.diagnostics} for result in (off, ceiling)]
    assert "ROUGHNESS_OUTSIDE_REGIME" not in codes[0]
    assert "ROUGHNESS_OUTSIDE_REGIME" in codes[1]
    # two answers, by the bar the test above meets
    assert max(_moves(off, ceiling).values()) > PLAIN_ESD_BAR
