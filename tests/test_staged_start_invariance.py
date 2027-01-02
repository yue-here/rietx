"""Starts and a floor that stop changing the answer behind the closing stage (WP-2002).

The sixth round's Q2 (ruled 2026-10-21, option 3): every plan ends in a closing
stage at tight windows, and a staged plan's start test passes at 0.1 plain esd
(``stderr_uncorrected``).  The yardstick is the larger of the two arms' esds on
every row that is not a background coefficient (``test_window_domain._shift``).
Before the closing stage, the three starts below moved answers by up to 0.75 esd,
because the last stage computed on a model frozen wherever the earlier stages
stopped.  Each arm here is a whole fit through the shipped closing stage.

Measured on 2026-10-23 (macOS arm64, worktree venv ``[dev]``, compiled tier on,
dispersion declined by every fixture), the largest disagreement in plain esd, with
the 2026-10-21 reading before it where WP-2002's width twin hold and the removal
of the U, V and Y floors moved it:

===============================  ===========  =============  =====  ============
start                            fluorapat.   cpd-1a         NAC    LaB6
===============================  ===========  =============  =====  ============
Biso 0.5 against 1.5 Å²          0.000        0.070 → 15.68  0.000  9.36 → 1.16
``intermediate_ftol`` 1e-6/None  0.000        0.042 → 0.000  0.000  0.000 → 8.82
axial sizing floor 0.02/0.05     0.003        0.138 → 0.010  n/a    0.007
===============================  ===========  =============  =====  ============

On 2026-11-02 WP-2012 made LaB6's protocol free S/L alone, with H/L held at its
declared 0.025, and LaB6's three readings became:

===============================  ===========  =============  =====  ============
start                            fluorapat.   cpd-1a         NAC    LaB6
===============================  ===========  =============  =====  ============
Biso 0.5 against 1.5 Å²                                             ≤ 0.1, passes
``intermediate_ftol`` 1e-6/None                                     ≤ 0.1, passes
axial sizing floor 0.02/0.05                                        0.582 on ``u``
===============================  ===========  =============  =====  ============

cpd-1a with zircon declared, a phase the sample lacks, reads 0.185 → 0.035 for the
intermediate tolerance.  Since WP-2045 the last declared stage converges as the
closing stage does, and the tolerance row reads 0.000, 0.000, 0.000 and 8.82, zircon
0.009 (2026-10-25, same machine and venv).  NAC is a synchrotron pattern and refines no axial ratio.

LaB6's 8.82 in the tolerance row, and the same 8.82 in its axial-floor row on
Linux, is one answer read under two labels.  The Finger-Cox-Jephcoat profile
is symmetric in S/L and H/L, and rounding picks which way round an arm reports
the pair.  Every comparison here orders the pair first (``_axial_pair_ordered``),
after which both rows read 0.0068 plain esd or less at every one of 49 nudged
start pairs (2026-11-02).  Since WP-2012 no protocol here frees H/L, so the
ordering is a no-op, kept because ``docs/wp/2036-batch/lab6_axial_pairs.py``
imports it.

The axial sizing floor (``forward.AXIAL_SIZING_FLOOR``) sizes the windows and
FCJ nodes of a stage that frees S/L or H/L from zero.  At 0.02 a stage reaching
0.05 leaves 0.27 of the peak maximum and drops 19.5 % of a peak's area.  The
closing stage recompiles at the ratios reached, where the floor no longer binds
(the seventh round's Q2), and cut its reach from 0.229, 0.516 and 0.380 plain esd
(LaB6, FAP, cpd-1a, both arms with no closing stage) to 0.007, 0.002 and 0.138.
cpd-1a's 0.138 was its ``lines_axial`` stage freeing S/L from zero on a path one
closing solve did not undo; with the width twin hold it is 0.010.  On 2026-11-19
the round-robin plan moved ``lines_axial`` ahead of ``sample_broadening`` (WP-2017
§ Inherited), and the row reads 0.116 on fluorite's ``lor_strain``.

Three rows fail, and each is an xfail with its reason.  cpd-1a's axial-floor
row is the third, the same hold's cost read through the floor.  cpd-1a's Biso start
is the width twin hold's cost (the maintainer's decision 1(a), 2026-10-23): its
round-robin plan fits X and Y on the three-phase specimen before freeing the
specimen widths, and 1/cosθ and tanθ are nearly collinear over a lab range, so
the instrument-only stage lands on a start-dependent split that the hold then
keeps.  Fluorite's ``lor_strain`` (phases.2) reads 0.0088 from one start and 0.0612 from the
other, at Rwp 0.1631 and 0.1634.  Before the hold the closing stage re-refined
the split, and the Y floor settled it.  No shipped plan frees an instrument width
with its specimen twin, so only a plan written this way meets it.  LaB6's
axial-floor row is the other.  With H/L held, the NIST protocol still has two
minima in u, v and w, 0.24 % apart in χ², and the 0.05 floor's arm reaches the
deeper while the shipped arm stays in the shallower (WP-2084).  The two are one
row of the Γ_G² ≥ 1e-8 cone: the (333)/(511) Kα2 image at 149.71°, which the
closing stage keeps when it starts feasible (the shipped floor, slack +2.0e-8) and
drops when it starts past its face by more than ``lm._ON_FACE`` (the 0.05 floor,
−5.5e-9), walking on to the Kα1 image at 148.68°.  The floor acts only
through where the closing stage starts: floor 0.03 starts it on the Kα2 face and
lands 0.024 plain esd on w from the shipped answer, inside the bar, and floor
0.04 starts it past the face, drops the row and lands 0.524 on u.  Both arms keep their
minimum for nudges of the w start from 1e-14 to 1e-6 relative, on macOS arm64 and
Linux x86_64 alike (2026-11-16), so the row is a strict xfail.  The numbers are
those of 2026-12-05 (0.602 on u for the 0.05 floor): main moved them from the
2026-11-16 ones (0.582 on u, and 0.442 on w for floor 0.03), and the row's reason
and the audit rows carry today's.
LaB6's Biso row, 1.156 plain esd on ``u`` before WP-2012 and read then as the S/L
and H/L mirror, now passes at 0.038, both arms on the Kα2 face.

The lift's start (WP-1955 task 6).  A stage that frees an axial ratio sitting
on zero starts it at ``forward.AXIAL_SL_START`` (0.02) or ``AXIAL_HL_START``
(0.01), since the column at zero is nearly flat.  Each protocol below runs with
its freed S/L on zero, so the lift fires on all four; Si 640c is the APS 11-BM
synchrotron pattern, S/L and H/L tied equal, whose answer is a tenth of the
start.  Largest disagreement with the shipped start, in plain esd over every row
that is not a background coefficient (2026-12-14, macOS arm64, worktree venv
``[dev,jax]``, compiled tier on):

=============================  ==========  ==========  ==========  ==========
route                          LaB6        FAP         cpd-1a      Si 640c
=============================  ==========  ==========  ==========  ==========
S/L the protocol frees         0.03704     0.01720     0.03929     0.002422
lifted to 0.002                0.0000      0.0000      0.0005      0.0000
lifted to 0.005                0.0000      0.0000      0.0006      0.0000
TRF, no lift                   stays on 0  0.067       0.100       0.037
LM, no lift                    59.8        0.0000      0.0002      0.0000
declared start (0.025, 0.02)   0.0023      0.0002      n/a         n/a
=============================  ==========  ==========  ==========  ==========

The shipped arm starts FAP's S/L at 0.01, since its declared H/L is 0.02.  The
LM-without-lift row is how the comparison was shown able to fail: on LaB6, S/L
on zero beside H/L at 0.025 stays there under either driver, χ² 69 % above the
lifted answer and the displacement 60 esd away.  TRF stops early, χ² 3.8e-6 above
LM's on cpd-1a, whose 0.100 is corundum's Biso.  On Si 640c the 0.02 start, a tied
pair's until 2026-12-26 (WP-2012; 0.01 since), cost 130 solver iterations over the
plan against 69 and 71 from 0.002 and 0.005, and moved nothing.

The harmonic weight seed is measured on a synthetic constant-wavelength neutron
corundum with a known λ/2 line, the one family a harmonic has (the held-out
Nd₂Ru₂O₇ pair stays unused).  Seeds 0.001 and 0.3 against the shipped 0.01
agreed to 0.003 esd at a true weight of 0.003 and to 0.001 at 0.05 (0.1 was
measured too, at 0.001), and at a true weight of 0, the case a caller who
declares a harmonic to look for one meets.  Re-read on 2026-11-16 (WP-2017
group M, Linux x86_64; the first two repeated on macOS arm64): 0.015 at 0.003,
0.004 at 0.05 and 0.014 at 0, each on the 0.3 seed and still inside the bar; without the closing
stage the same seeds move 0.26-1.44 esd.  A bisect of the 0.003 case (PR #1577's Q21) puts the
move at 879fb1bcc, WP-2002's removal of the U, V and Y width floors: 0.0009 before it, 0.0148
after, the worst row moving from an atom to the second line's weight.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.model import compiled
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import HARMONIC_WEIGHT_SEED, BackgroundChebyshev
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from tests import test_window_domain as w
from tests.test_acceptance_qpa_roundrobin import (
    DATA,
    corundum_phase,
    fluorite_phase,
    qarr_instrument,
    qpa_plan,
    seed_scales,
    zincite_phase,
    zircon_phase,
)

pytestmark = [pytest.mark.slow, pytest.mark.xdist_group("staged-start-invariance")]

OUT = Path(__file__).parent / "output"

#: the ruled bar for a staged plan's start test, in plain esd
ESD_BAR = 0.1

_WIDTH_MINIMA = ("LaB6's NIST protocol has two minima in u, v and w, 0.24 % apart in "
                 "chi2: the 0.05 floor's closing stage starts past the (333)/(511) "
                 "K-alpha-2 row of the Gamma_G^2 cone, drops it and reaches the deeper: "
                 "0.602 plain esd on u.  Floor 0.03 starts it on the K-alpha-2 face and "
                 "lands 0.024 plain esd on w from the shipped answer; floor 0.04 starts "
                 "it past the face, drops the row and lands 0.524 on u (WP-2084; macOS "
                 "arm64, 2026-12-05; macOS arm64 and Linux x86_64 agreed on 2026-11-16)")


def _plotted(result, tag: str) -> dict:
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / f"staged_start_{tag}.png"))
    import matplotlib.pyplot as plt

    plt.close("all")
    return w._rows(result)


@pytest.fixture(scope="module", autouse=True)
def _compiled_tier_on():
    was = compiled.set_enabled(True)
    yield
    compiled.set_enabled(was)


def _fit(family: str, *, biso: float | None = None, ftol="shipped", tag: str = "") -> dict:
    data, st, ins, plan, kw = w._protocol(family)
    assert plan.closing_window_tol == 1e-3, "the acceptance protocols ride the shipped stage"
    if ftol != "shipped":
        plan.intermediate_ftol = ftol
    if biso is not None:
        for phase in st.phases:
            for atom in phase.atoms:
                atom.biso.value = biso
    result = rx.Refinement(st, ins, history=False).fit(data, plan=plan, **kw)
    assert result.stages[-1].name == "closing"
    return _plotted(result, f"{family}_biso{biso}_ftol{ftol}{tag}")


SL = "instrument.geometry.axial_sl"
HL = "instrument.geometry.axial_hl"


def _axial_pair_ordered(rows: dict) -> dict:
    """The rows with the axial pair reported smaller first, each with its esd.

    The Finger-Cox-Jephcoat profile is symmetric in S/L and H/L, so one answer
    can come back with the two values either way round, and rounding picks
    which (``test_seed_invariance._answer`` orders them for the same reason).
    Measured on LaB6 at 1e-14 nudges of the w start (2026-11-02, macOS arm64,
    ``[dev]``): each arm landed in either labelling, 3 or 4 starts of 7, at one
    Rwp to seven digits.  Unordered, a crossed pair read 8.82 plain esd on
    ``axial_sl``, which turned the axial-floor row red on five of the seven
    Linux nightlies that ran it from 2026-10-24 to 11-01.  Ordered, it reads
    0.0068, the same as an uncrossed pair.
    """
    if SL in rows and HL in rows and rows[SL][0] > rows[HL][0]:
        rows = dict(rows)
        rows[SL], rows[HL] = rows[HL], rows[SL]
    return rows


def _assert_within_bar(a: dict, b: dict, what: str):
    worst, path = w._shift(_axial_pair_ordered(a), _axial_pair_ordered(b),
                           background=False)
    assert worst <= ESD_BAR, f"{what}: {worst:.3f} plain esd on {path} (bar {ESD_BAR})"


@pytest.mark.parametrize("family", [
    "fap", "nac",
    pytest.param("cpd1a", marks=pytest.mark.xfail(strict=True, reason=(
        "the width twin hold keeps the X/Y split cpd-1a's instrument-only stage "
        "lands on, which depends on the start: 15.68 esd on fluorite's lor_strain "
        "(WP-2002, decision 1(a), 2026-10-23)"))),
    "lab6"])
def test_the_biso_start_does_not_change_the_answer(family):
    """``Atom.biso``'s start of 0.5 Å² against 1.5 on every atom."""
    _assert_within_bar(_fit(family, biso=0.5), _fit(family, biso=1.5),
                       f"{family}, Biso 0.5 against 1.5")


# lab6 was a non-strict xfail here (WP-2036): its two arms took opposite
# labellings of one S/L <-> H/L answer in 23 of 49 nudged pairs.  The pair is
# compared ordered since 2026-11-02 (``_axial_pair_ordered``), and since WP-2012
# holds H/L there is no pair to order.
@pytest.mark.parametrize("family", ["fap", "cpd1a", "nac", "lab6"])
def test_the_intermediate_tolerance_does_not_change_the_answer(family):
    """``intermediate_ftol`` 1e-6 against every stage at the solver's 1e-9."""
    _assert_within_bar(_fit(family), _fit(family, ftol=None),
                       f"{family}, intermediate_ftol 1e-6 against None")


@pytest.mark.parametrize("family", [
    pytest.param("lab6", marks=pytest.mark.xfail(strict=True, reason=_WIDTH_MINIMA)),
    "fap",
    pytest.param("cpd1a", marks=pytest.mark.xfail(strict=False, reason=(
        "the width twin hold keeps the X/Y split cpd-1a's instrument-only stage "
        "lands on, and the floor moves the path to it: 0.116 plain esd on "
        "fluorite's lor_strain once lines_axial runs before sample_broadening "
        "(WP-2017 § Inherited, 2026-11-19, macOS arm64; non-strict, one "
        "platform measured)")))])
def test_the_axial_sizing_floor_does_not_change_the_answer(family, monkeypatch):
    """``AXIAL_SIZING_FLOOR`` 0.02 against 0.05, the value its domain test
    passes at (``tests/test_lab_instrument.py``), on the three lab protocols
    that refine the axial ratios.  Made to fail on 2026-10-21 by running both
    arms with ``closing_window_tol=None`` (a scratch probe of this comparison):
    0.229 esd on LaB6's ``x`` and 0.516 on the fluorapatite ``lor_size``.

    It moves only ``forward``'s binding of the name, which is the sizing of
    windows and nodes.  Where a lifted aperture *starts* is
    ``AXIAL_SL_START`` / ``AXIAL_HL_START``, constants of their own since
    the review of #1372, so this arm no longer moves the start."""
    import rietx.model.forward as fwd

    shipped = _fit(family)
    monkeypatch.setattr(fwd, "AXIAL_SIZING_FLOOR", 0.05)
    _assert_within_bar(shipped, _fit(family, tag="_axialfloor0.05"),
                       f"{family}, AXIAL_SIZING_FLOOR 0.02 against 0.05")


def test_the_intermediate_tolerance_with_an_absent_phase_declared():
    def fit(tol):
        data = rx.read_pattern(DATA / "cpd-1a.prn")
        st = rx.Structure(phases=[corundum_phase(), zincite_phase(), fluorite_phase(),
                                  zircon_phase()])
        ins = qarr_instrument()
        seed_scales(st, ins, data)
        plan = qpa_plan()
        plan.intermediate_ftol = tol
        result = rx.Refinement(st, ins, history=False).fit(data, plan=plan)
        held = [p for p in result.stages[-1].held if p.startswith("phases.3.")]
        assert len(held) == 9, "the closing stage holds the unseen zircon either way"
        return _plotted(result, f"cpd1a_zircon_ftol{tol}")

    _assert_within_bar(fit(1e-6), fit(None), "cpd-1a with zircon, 1e-6 against None")


# --- the harmonic weight seed, on a synthetic neutron corundum ----------------------
_LAM = 1.5
_LIMITS = (5.0, 155.0)


def _neutron(weight: float) -> rx.Instrument:
    ins = rx.Instrument.constant_wavelength_neutron(_LAM, fwhm_deg=0.30, harmonics=[2])
    ins.source.harmonics[0].weight.value = weight
    return ins


def _synthetic(true_weight: float):
    """Corundum with a λ/2 line at ``true_weight``, its strongest peak 20 000
    counts over a flat 600, Poisson noise at a fixed seed."""
    st = rx.Structure(phases=[corundum_phase()])
    ins = _neutron(true_weight)
    ins.background = BackgroundChebyshev(
        coefficients=[rx.Parameter(value=v) for v in (600.0, -40.0, 12.0)])
    tt = np.arange(_LIMITS[0], _LIMITS[1] + 1e-9, 0.05)
    blank = rx.PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    st.phases[0].scale.value = 1.0
    unit = compile_model(st, ins, blank, mode="rietveld")
    table = ParameterTable(st, ins)
    y = unit.evaluate(table.decode(table.x0()))
    scale = 20000.0 / max(float(np.max(y) - 600.0), 1e-9)
    st.phases[0].scale.value = scale
    model = compile_model(st, ins, blank, mode="rietveld")
    table = ParameterTable(st, ins)
    y = model.evaluate(table.decode(table.x0()))
    counts = np.random.default_rng(11).poisson(np.maximum(y, 1.0)).astype(float)
    return rx.PatternData(two_theta=model.tt.tolist(), intensity=counts.tolist()), scale


def _harmonic_fit(pattern, scale: float, seed: float) -> dict:
    st = rx.Structure(phases=[corundum_phase()])
    st.phases[0].scale.value = scale * 0.8
    st.phases[0].cell.a.value *= 1.0005
    st.phases[0].cell.b.value = st.phases[0].cell.a.value  # R -3 c:H ties b to a
    st.phases[0].cell.c.value *= 1.0005
    for atom in st.phases[0].atoms:
        atom.biso.value = 0.5
    ins = _neutron(seed)
    ins.background = BackgroundChebyshev.with_terms(6)
    ins.background.coefficients[0].value = 500.0
    base = rx.RefinementPlan.mccusker_structural()
    plan = rx.RefinementPlan(stages=[
        *base.stages, rx.Stage("harmonic", ["instrument.source.lines.*.weight"])],
        closing_window_tol=CLOSING_WINDOW_TOL)
    result = rx.Refinement(st, ins, history=False).fit(pattern, plan=plan,
                                                        two_theta_limits=_LIMITS)
    assert result.stages[-1].name == "closing"
    return _plotted(result, f"harmonic_seed{seed}")


@pytest.mark.parametrize("true_weight", [0.0, 0.003, 0.05])
def test_the_harmonic_seed_does_not_change_the_answer(true_weight):
    assert HARMONIC_WEIGHT_SEED == 0.01
    pattern, scale = _synthetic(true_weight)
    shipped = _harmonic_fit(pattern, scale, HARMONIC_WEIGHT_SEED)
    for seed in (0.001, 0.3):
        _assert_within_bar(shipped, _harmonic_fit(pattern, scale, seed),
                           f"true weight {true_weight}, seed 0.01 against {seed}")


# --- the start of a lifted axial-divergence ratio (WP-1955 task 6) ------------------
#: a route that never lifts against one that does: a different minimum reads tens
#: of esd (LaB6's unlifted stop sits 60 off), while TRF's own stopping point reads
#: 0.037 to 0.10 plain esd from LM's on the three families it escapes zero on
#: *(Chosen: WP-1955, 2026-12-14 — 1.0 over the start tests' ESD_BAR of 0.1,
#: which TRF's early stop on cpd-1a reaches)*
ROUTE_BAR = 1.0


def _lift_fit(family: str, *, solver: str = "lm", declared: bool = False,
              axial_sl: float = 0.0, tag: str = "") -> dict:
    """``family``'s protocol through the closing stage, with every ``axial_sl``
    the protocol frees starting on zero, so the stage that frees it lifts it
    (``forward.apertures_to_lift``).  ``declared`` keeps the protocol's own
    nonzero S/L instead, which no lift touches, and ``axial_sl`` starts the
    laboratory families at that value.  Si 640c (APS 11-BM) is the
    synchrotron family: its protocol frees S/L and H/L tied equal, from zero."""
    if family == "si640c":
        from tests import test_acceptance_si640c as si

        if not si.PATTERN.exists():
            pytest.skip("11-BM Si SRM 640c dataset not present")
        data, plan = rx.read_pattern(si.PATTERN), si._plan(asymmetric=True)
        ref = rx.Refinement(si._structure(), si._instrument(si.FULL_LIMITS),
                            history=False, solver=solver)
        ref.tie_equal([SL, HL])
        kw = {"two_theta_limits": si.FULL_LIMITS}
    else:
        data, st, ins, plan, kw = w._protocol(family)
        if not declared:
            ins.geometry.axial_sl.value = axial_sl
        ref = rx.Refinement(st, ins, history=False, solver=solver)
    result = ref.fit(data, plan=plan, **kw)
    assert result.stages[-1].name == "closing"
    lifted = {p: v for s in result.stages for p, v in (s.seeded or {}).items()
              if p in (SL, HL)}
    rows = _plotted(result, f"{family}_lift{tag}")
    rows["_lifted"] = lifted
    return rows


_SHIPPED_LIFT: dict[str, dict] = {}


def _shipped_lift(family: str) -> dict:
    if family not in _SHIPPED_LIFT:
        _SHIPPED_LIFT[family] = _lift_fit(family, tag="_shipped")
    return _SHIPPED_LIFT[family]


def _answer(rows: dict) -> dict:
    return {p: v for p, v in rows.items() if not p.startswith("_")}


_LIFT_FAMILIES = ["lab6", "fap", "cpd1a", "si640c"]


def _lift_params(families: list[str]) -> list:
    """One xdist group per dataset (``tests/CLAUDE.md``, one dataset, one
    group): a family's shipped fit is shared by its own tests only."""
    return [pytest.param(f, marks=pytest.mark.xdist_group(f"staged-start-lift-{f}"))
            for f in families]


@pytest.mark.parametrize("start", [0.002, 0.005])
@pytest.mark.parametrize("family", _lift_params(_LIFT_FAMILIES))
def test_the_lift_start_does_not_change_the_answer(family, start, monkeypatch):
    """``AXIAL_SL_START`` 0.02 against ``start`` on four families from three
    laboratories and one synchrotron (WP-1955 task 6).  Only S/L is lifted on
    these protocols, so only its start moves.  The shipped arm starts it at
    ``AXIAL_HL_START``'s 0.01 on fluorapatite, since the declared H/L is 0.02,
    and sizes Si 640c's tied pair from its narrow lines, under that 0.01
    (WP-2012).  The moved arm switches the sizing off, so its start is the one
    asked for.  A tied pair starts at the mean of the two numbers, so that arm
    moves both."""
    import rietx.model.forward as fwd

    shipped = _shipped_lift(family)
    expected = fwd.AXIAL_HL_START if family in ("fap", "si640c") else fwd.AXIAL_SL_START
    lifted = shipped["_lifted"][SL]
    assert 0 < lifted < expected if family == "si640c" else lifted == expected
    monkeypatch.setattr(fwd, "AXIAL_SL_START", start)
    if family == "si640c":
        monkeypatch.setattr(fwd, "AXIAL_HL_START", start)
    monkeypatch.setattr(fwd, "AXIAL_START_TAIL_FWHM", np.inf)
    moved = _lift_fit(family, tag=f"_start{start}")
    assert moved["_lifted"] == {SL: start}, moved["_lifted"]
    _assert_within_bar(_answer(shipped), _answer(moved),
                       f"{family}, lifted S/L from {lifted} against {start}")


#: where TRF starts S/L on a family whose escape from zero is rounding's choice.
#: At zero the profile does not move with S/L, and under about 1e-10 its
#: gradient is rounding noise.  On cpd-1a TRF then leaves zero or stays by the
#: last bits of the start.  A fit that stays ends 0.66 % higher in χ², 4.5
#: plain esd away on v.  Over 21 starts of w moved by k·1e-12, |k| ≤ 10, it
#: stayed twice (k = 1 and 9).  From S/L of 1e-6, 1e-4 or 1e-3 all 21 land
#: 0.10 plain esd from the lifted answer.  1e-4 is 200 times under the lift's own start
#: (WP-1955, 2026-12-22, macOS arm64, ``[dev,jax,torch]``)
_TRF_START = {"cpd1a": 1e-4}


@pytest.mark.parametrize("family", _lift_params(["fap", "cpd1a", "si640c"]))
def test_the_lift_lands_where_trf_from_zero_does(family, monkeypatch):
    """The other driver, with the lift switched off, leaves zero on these
    families (cpd-1a starts just off it, :data:`_TRF_START`) and lands within
    ``ROUTE_BAR`` of the lifted LM answer on every
    row that is not a background coefficient.  LaB6 is left out: from S/L on
    zero beside H/L at 0.025, TRF stays on zero as LM does, at χ² 69 % above
    the lifted answer, so its reference is the declared start
    (``test_the_lift_lands_where_the_declared_start_does``)."""
    shipped = _shipped_lift(family)
    monkeypatch.setattr(sys.modules["rietx.refine"], "apertures_to_lift",
                        lambda freed: [])
    trf = _lift_fit(family, solver="trf", axial_sl=_TRF_START.get(family, 0.0),
                    tag="_trf_unlifted")
    assert trf["_lifted"] == {}
    worst, path = w._shift(_axial_pair_ordered(_answer(trf)),
                           _axial_pair_ordered(_answer(shipped)), background=False)
    assert worst <= ROUTE_BAR, f"{family}: {worst:.3f} plain esd on {path}"


@pytest.mark.parametrize("family", _lift_params(["lab6", "fap"]))
def test_the_lift_lands_where_the_declared_start_does(family):
    """The two protocols that declare a nonzero S/L (0.025 on LaB6, 0.02 on
    fluorapatite) reach the same answer from it as from zero and the lift."""
    _assert_within_bar(_answer(_shipped_lift(family)),
                       _answer(_lift_fit(family, declared=True, tag="_declared")),
                       f"{family}, S/L lifted from zero against the declared start")
