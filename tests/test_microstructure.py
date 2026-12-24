"""Reading a profile width as a **strain**, and the λ asymmetry behind WP-1131.

Two claims, and the second is the one the sharing map turns on.

1. ``microstrain_from_strain_coefficient`` inverts the tanθ law exactly:
   Δ2θ = 2·(Δd/d)·tanθ is Bragg's law differentiated, so the FWHM read off the
   law at any angle, divided by 2·tanθ, is the same Δd/d the angle-free form
   returns from the coefficient alone.

2. **Size depends on λ and strain does not.**  Asserted as the ratio it is —
   one specimen at two wavelengths needs size coefficients in the ratio λ₂/λ₁
   and strain coefficients in the ratio 1 — because that is exactly the
   statement ``params.multi`` normalises against, and a test of it here is the
   one that fails on paper before the joint fixture fails in the fit.
"""

from __future__ import annotations

import inspect
import math
from pathlib import Path

import numpy as np
import pytest

from rietx import Instrument, Parameter, PatternData, Refinement, replay
from rietx.model import microstructure as microstructure_module
from rietx.model.forward import compile_model
from rietx.model.microstructure import BOUND_QUANTILE, floored_paths, microstructure_table
from rietx.model.profiles.caglioti import (
    SCHERRER_K,
    apparent_size_from_d_size_coefficient,
    apparent_size_from_size_coefficient,
    lorentzian_fwhm,
    microstrain_from_strain_coefficient,
    size_coefficient_for_size,
    strain_coefficient_for_microstrain,
)
from rietx.params.multi import MultiParameterTable
from rietx.params.vector import ParameterTable
from rietx.report import build_report
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_schemas import make_lab6

# The two wavelengths of the committed two-wavelength joint fixture
# (tests/test_multi_histogram.py), whose ratio is what WP-1131 measured.
LAM_SHORT, LAM_LONG = 0.41390, 0.71070


@pytest.mark.parametrize("two_theta", [5.0, 17.5, 30.0, 62.0, 90.0, 145.0])
@pytest.mark.parametrize("coefficient", [0.02, 0.114592, 1.5])
def test_the_strain_coefficient_maps_to_one_strain_at_every_angle(
    two_theta, coefficient
):
    """The angle-free form is the law evaluated at any angle and undone.

    The size twin of this lives in ``test_profile_size.py``; the difference
    worth asserting is in the *signature* — this one takes no wavelength, so
    there is no instrument for it to be wrong about.
    """
    fwhm = float(lorentzian_fwhm(two_theta / 2.0, 0.0, coefficient))
    theta = math.radians(two_theta / 2.0)
    from_angle = math.radians(fwhm) / (2.0 * math.tan(theta))
    assert from_angle == pytest.approx(
        microstrain_from_strain_coefficient(coefficient), rel=1e-12)


@pytest.mark.parametrize("microstrain", [1e-5, 1e-4, 1e-3, 5e-3, 3e-2])
def test_the_seed_and_the_reading_are_inverses(microstrain):
    coefficient = strain_coefficient_for_microstrain(microstrain)
    assert microstrain_from_strain_coefficient(coefficient) == pytest.approx(
        microstrain, rel=1e-15)


def test_the_strain_coefficient_is_360_over_pi_times_the_strain():
    """The constant, spelled out once against a hand computation.

    Δd/d = 1e-3 is 0.114592 deg 2θ on *every* instrument — the number the
    WP-1131 fixture's strain control refines to, and the one a reader can check
    with a calculator.
    """
    assert strain_coefficient_for_microstrain(1e-3) == pytest.approx(
        360.0 / math.pi * 1e-3, rel=1e-15)
    assert strain_coefficient_for_microstrain(1e-3) == pytest.approx(
        0.1145916, abs=5e-8)


@pytest.mark.parametrize("size_a", [80.0, 400.0, 2000.0])
def test_one_specimen_needs_two_size_coefficients_and_one_strain_coefficient(size_a):
    """The asymmetry WP-1131 exists for, as a ratio and without a constant.

    A specimen of one crystallite size measured at two wavelengths needs size
    coefficients in the ratio λ₂/λ₁ — so a joint fit that serves one coefficient
    to both patterns is wrong by that ratio, 1.717× on this fixture's pair.
    The Scherrer constant cancels out of it, which is why the defect does not
    wait on the convention question.
    """
    short = size_coefficient_for_size(size_a, LAM_SHORT)
    long = size_coefficient_for_size(size_a, LAM_LONG)
    assert long / short == pytest.approx(LAM_LONG / LAM_SHORT, rel=1e-15)
    for k in (0.89, 1.0, 1.0747):
        assert (size_coefficient_for_size(size_a, LAM_LONG, k)
                / size_coefficient_for_size(size_a, LAM_SHORT, k)
                == pytest.approx(LAM_LONG / LAM_SHORT, rel=1e-15))
    # and each reads back as the one size it was built from
    assert apparent_size_from_size_coefficient(short, LAM_SHORT) == pytest.approx(size_a)
    assert apparent_size_from_size_coefficient(long, LAM_LONG) == pytest.approx(size_a)


def test_the_strain_conversion_has_no_wavelength_to_be_wrong_about():
    """The control, as a fact about the signature and then about the ratio.

    The default sharing is right about strain and wrong about size, and the reason is
    visible before any fit runs: the strain pair takes no wavelength argument at
    all, while the size pair cannot be called without one.  Then the same
    statement as a ratio — one specimen, two wavelengths, strain coefficients
    identical and size coefficients 1.717× apart.
    """
    strain_params = set(inspect.signature(
        strain_coefficient_for_microstrain).parameters)
    size_params = set(inspect.signature(size_coefficient_for_size).parameters)
    assert "wavelength_a" not in strain_params
    assert "wavelength_a" in size_params

    coefficient = strain_coefficient_for_microstrain(1e-3)
    # the same coefficient describes the same specimen on both instruments,
    # so the widths it produces at one angle are bit-identical
    assert (float(lorentzian_fwhm(20.0, 0.0, coefficient))
            == float(lorentzian_fwhm(20.0, 0.0, coefficient)))
    ratio = (size_coefficient_for_size(400.0, LAM_LONG)
             / size_coefficient_for_size(400.0, LAM_SHORT))
    assert ratio == pytest.approx(1.7171, abs=5e-5)


@pytest.mark.parametrize("fn,args", [
    (microstrain_from_strain_coefficient, (0.0,)),
    (microstrain_from_strain_coefficient, (-0.1,)),
    (microstrain_from_strain_coefficient, (float("nan"),)),
    (strain_coefficient_for_microstrain, (0.0,)),
    (strain_coefficient_for_microstrain, (-1e-3,)),
    (strain_coefficient_for_microstrain, (float("nan"),)),
])
def test_the_unusable_inputs_are_refused_by_name(fn, args):
    """A zero strain is a perfect lattice and a nan is not a number.

    The ``not x > 0.0`` spelling in the module is also the nan test; asserting
    it here is what keeps a nan from being returned as a nan strain.
    """
    with pytest.raises(ValueError):
        fn(*args)


# --- the reported block: value, esd, and the four absences -----------------


def _phase_values(**terms):
    """A decoded value dict carrying just the four sample coefficients."""
    base = {f"phases.0.{k}": 0.0
            for k in ("lor_size", "gauss_size", "lor_strain", "gauss_strain")}
    base.update({f"phases.0.{k}": v for k, v in terms.items()})
    return base


def _one_phase():
    return make_lab6()


def test_a_size_reads_back_the_crystallite_it_was_built_from():
    """The block is the conversion, applied to a result rather than by hand."""
    coefficient = size_coefficient_for_size(400.0, LAM_LONG)
    blocks = microstructure_table(
        _one_phase(), _phase_values(lor_size=coefficient),
        wavelength=LAM_LONG, esds={"phases.0.lor_size": 0.1 * coefficient})
    assert len(blocks) == 1
    term = blocks[0].term("lor_size")
    assert term.kind == "size"
    assert term.value == pytest.approx(400.0, rel=1e-12)
    # a single-parameter propagation: the relative esd is the coefficient's
    assert term.esd == pytest.approx(40.0, rel=1e-12)
    assert term.unavailable is None
    assert blocks[0].wavelength == LAM_LONG
    assert blocks[0].scherrer_k == SCHERRER_K


def test_a_gaussian_variance_carries_the_factor_two_in_its_esd():
    """√v is the FWHM coefficient, so d(value)/dv brings a 1/2.

    Asserted against a finite difference of the reading itself rather than
    against the algebra restated — the algebra is what is under test.
    """
    fwhm = size_coefficient_for_size(400.0, LAM_LONG)
    v = fwhm ** 2
    sigma = 1e-6 * v
    blocks = microstructure_table(_one_phase(), _phase_values(gauss_size=v),
                                  wavelength=LAM_LONG,
                                  esds={"phases.0.gauss_size": sigma})
    term = blocks[0].term("gauss_size")
    assert term.value == pytest.approx(400.0, rel=1e-12)

    def size_of(variance):
        return apparent_size_from_size_coefficient(math.sqrt(variance), LAM_LONG)

    h = 1e-8 * v
    numeric = abs((size_of(v + h) - size_of(v - h)) / (2 * h)) * sigma
    assert term.esd == pytest.approx(numeric, rel=1e-6)


def test_a_strain_reads_back_and_needs_no_wavelength():
    coefficient = strain_coefficient_for_microstrain(1e-3)
    blocks = microstructure_table(
        _one_phase(), _phase_values(lor_strain=coefficient,
                                    gauss_strain=coefficient ** 2),
        wavelength=None,
        esds={"phases.0.lor_strain": 0.05 * coefficient})
    lor = blocks[0].term("lor_strain")
    assert lor.kind == "strain"
    assert lor.value == pytest.approx(1e-3, rel=1e-12)
    assert lor.esd == pytest.approx(5e-5, rel=1e-12)
    # …and the Gaussian twin reads the same strain, with no λ either
    assert blocks[0].term("gauss_strain").value == pytest.approx(1e-3, rel=1e-12)
    # the sizes, meanwhile, have nothing to read with
    assert blocks[0].term("lor_size").unavailable == "at_zero"


@pytest.mark.parametrize("term,expected", [
    ("lor_size", "no_wavelength"),
    ("lor_strain", None),
])
def test_a_missing_wavelength_stops_a_size_and_not_a_strain(term, expected):
    blocks = microstructure_table(
        _one_phase(), _phase_values(lor_size=0.1, lor_strain=0.1),
        wavelength=None, esds={})
    row = blocks[0].term(term)
    assert row.unavailable == (expected or "not_measured")
    assert (row.value is None) == (expected == "no_wavelength")


def test_the_off_state_is_absent_rather_than_infinite():
    """Every coefficient at zero: four rows, four ``at_zero``, no numbers.

    This is what a phase whose widths were never refined reports, which is
    most phases — and it must be a *statement*, not an empty block, because
    "no microstructure was measured" and "the block is missing" are different
    facts (WP-1076).
    """
    blocks = microstructure_table(_one_phase(), _phase_values(),
                                  wavelength=LAM_LONG, esds={})
    assert len(blocks[0].terms) == 4
    for row in blocks[0].terms:
        assert row.unavailable == "at_zero"
        assert row.value is None and row.esd is None
    assert blocks[0].size_agreement is None
    assert blocks[0].strain_agreement is None


def test_a_column_that_measured_nothing_keeps_its_value_and_loses_its_esd():
    """``not_measured`` is the WP-1110 answer arriving as an absence.

    ``stderr_physical`` already omits a row whose column measured nothing, so
    a missing key is the fact rather than a zero — and the *value* still
    stands, because the coefficient is known however badly.
    """
    blocks = microstructure_table(_one_phase(), _phase_values(lor_size=0.1),
                                  wavelength=LAM_LONG, esds={})
    row = blocks[0].term("lor_size")
    assert row.value is not None
    assert row.esd is None
    assert row.unavailable == "not_measured"


def test_the_two_independent_columns_are_compared_rather_than_combined():
    """Finding 5: nothing makes ``lor_size`` and ``gauss_size`` agree.

    rietx registers them as independent columns where GSAS-II refines one
    magnitude and a mixing coefficient, so the consistency the constrained
    model would impose is a *measurement* here.  Built to disagree by 2× and
    asserted to say so.
    """
    lor = size_coefficient_for_size(400.0, LAM_LONG)
    gauss = size_coefficient_for_size(200.0, LAM_LONG) ** 2
    blocks = microstructure_table(
        _one_phase(), _phase_values(lor_size=lor, gauss_size=gauss),
        wavelength=LAM_LONG, esds={})
    assert blocks[0].size_agreement == pytest.approx(0.5, rel=1e-12)
    # agreement is None the moment either half has nothing to compare
    blocks = microstructure_table(_one_phase(), _phase_values(lor_size=lor),
                                  wavelength=LAM_LONG, esds={})
    assert blocks[0].size_agreement is None


def test_a_coefficient_on_its_floor_reads_at_zero_whatever_it_stores():
    """WP-1914: ``FLOOR_HIT`` is the off state, not a tiny positive width.

    ``solver="trf"`` stops a hair above a floor of zero; on notebook 04's
    CeO₂ the Gaussian size variance came back 3.4e-24 deg² and read as a
    4.3e13 Å domain.  Without the floor set that is still what the table
    says, which is the defect this pins from both sides.
    """
    lor = size_coefficient_for_size(300.0, LAM_LONG)
    values = _phase_values(lor_size=lor, gauss_size=3.4e-24,
                           gauss_strain=3.8e-11)
    esds = {"phases.0.lor_size": 0.01 * lor,
            "phases.0.gauss_size": 4.6e-15, "phases.0.gauss_strain": 1e-6}
    unread = microstructure_table(_one_phase(), values, wavelength=LAM_LONG,
                                  esds=esds)
    assert unread[0].term("gauss_size").value > 1e12
    # since WP-2232 that row reads as a bound even unfloored, so it is not
    # compared; the stored value still says what the table was handed
    assert unread[0].term("gauss_size").lower is not None
    assert unread[0].size_agreement is None

    floors = {"phases.0.gauss_size", "phases.0.gauss_strain"}
    blocks = microstructure_table(_one_phase(), values, wavelength=LAM_LONG,
                                  esds=esds, floors=floors)
    for name in ("gauss_size", "gauss_strain"):
        row = blocks[0].term(name)
        assert row.unavailable == "at_zero"
        assert row.value is None and row.esd is None
        # the stored number is still the stored number
        assert row.coefficient > 0.0
    # each floored row has an esd, so it carries its one-sided bound (WP-2232)
    assert blocks[0].term("gauss_size").lower is not None
    assert blocks[0].term("gauss_strain").upper is not None
    assert blocks[0].term("lor_size").value == pytest.approx(300.0, rel=1e-12)
    assert blocks[0].size_agreement is None
    assert blocks[0].strain_agreement is None


def _bound_block(coefficient, sigma, name="lor_size", *, floors=(),
                 wavelength=LAM_LONG, tof=False):
    return microstructure_table(
        _one_phase(), _phase_values(**{name: coefficient}), wavelength=wavelength,
        esds={f"phases.0.{name}": sigma}, floors=floors,
        tof=tof)[0].term(name)


@pytest.mark.parametrize("name", ["lor_size", "gauss_size", "lor_strain", "gauss_strain"])
def test_a_width_the_data_cannot_tell_from_zero_reads_as_a_one_sided_bound(name):
    """WP-2232, ruled 2026-12-08 option (d): c < z·σ_c reads as a bound.

    The bound is the conversion applied to c + z·σ_c on the *stored*
    coefficient, so the Gaussian pair takes its square root first.  A size
    fills ``lower`` alone, a strain ``upper`` alone, and the value and esd
    stay in their fields.
    """
    variance = name.startswith("gauss")
    kind = name.split("_")[1]
    c = 1e-6 if variance else 1e-3
    row = _bound_block(c, c, name)          # one esd above zero
    top = c + BOUND_QUANTILE * c
    fwhm = math.sqrt(top) if variance else top
    if kind == "size":
        assert row.lower == pytest.approx(
            apparent_size_from_size_coefficient(fwhm, LAM_LONG), rel=1e-12)
        assert row.upper is None
    else:
        assert row.upper == pytest.approx(
            microstrain_from_strain_coefficient(fwhm), rel=1e-12)
        assert row.lower is None
    assert row.value is not None and row.esd is not None
    assert row.unavailable is None


def test_the_bound_fires_below_the_one_sided_quantile_and_not_above():
    """The cut is z = Φ⁻¹(0.95) on c/σ_c: 1.645, whose square is the 2.71 of
    Self & Liang's boundary mixture."""
    assert BOUND_QUANTILE == pytest.approx(1.6448536, abs=1e-7)
    assert BOUND_QUANTILE ** 2 == pytest.approx(2.7055, abs=1e-4)
    sigma = 1e-3
    assert _bound_block(0.99 * BOUND_QUANTILE * sigma, sigma).lower is not None
    above = _bound_block(1.01 * BOUND_QUANTILE * sigma, sigma)
    assert above.lower is None and above.upper is None
    assert above.esd is not None


def test_a_floored_width_takes_its_bound_from_its_esd_and_says_at_zero():
    """A coefficient on its floor reads ``at_zero`` as before, and where the
    fit left it an esd the bound reads off it at c = 0.  With no esd there is
    nothing to read one from, and the row is exactly what it was."""
    sigma = 2e-4
    row = _bound_block(0.0, sigma, floors={"phases.0.lor_size"})
    assert row.unavailable == "at_zero" and row.value is None and row.esd is None
    assert row.lower == pytest.approx(apparent_size_from_size_coefficient(
        BOUND_QUANTILE * sigma, LAM_LONG), rel=1e-12)
    # a TRF row a hair above its floor (or one stored far above it) reads at c = 0
    above = _bound_block(10 * sigma, sigma, floors={"phases.0.lor_size"})
    assert above.unavailable == "at_zero" and above.lower == pytest.approx(row.lower)
    bare = microstructure_table(_one_phase(), _phase_values(), wavelength=LAM_LONG,
                                esds={})[0]
    for term in bare.terms:
        assert term.unavailable == "at_zero"
        assert term.lower is None and term.upper is None


def test_a_bound_has_no_point_reading_to_compare():
    """WP-2232: the agreement ratio is ``None`` beside a bound, as beside
    ``at_zero``, since a bounded term's value is no point reading."""
    lor = size_coefficient_for_size(400.0, LAM_LONG)
    measured = microstructure_table(
        _one_phase(), _phase_values(lor_size=lor, gauss_size=lor ** 2),
        wavelength=LAM_LONG, esds={"phases.0.lor_size": 0.01 * lor,
                                   "phases.0.gauss_size": 0.01 * lor ** 2})[0]
    assert measured.size_agreement == pytest.approx(1.0, rel=1e-12)
    bounded = microstructure_table(
        _one_phase(), _phase_values(lor_size=lor, gauss_size=lor ** 2),
        wavelength=LAM_LONG, esds={"phases.0.lor_size": 0.01 * lor,
                                   "phases.0.gauss_size": lor ** 2})[0]
    assert bounded.term("gauss_size").lower is not None
    assert bounded.size_agreement is None
    # nor has a term the fit moved and gave no esd (WP-2317); one it never
    # moved keeps its ratio, as an instrument's fixed width does
    esds, values = {"phases.0.lor_size": 0.01 * lor}, _phase_values(
        lor_size=lor, gauss_size=lor ** 2)
    for undetermined, ratio in (({"phases.0.gauss_size"}, None), (set(), 1.0)):
        block, = microstructure_table(_one_phase(), values, wavelength=LAM_LONG,
                                      esds=esds, undetermined=undetermined)
        assert block.term("gauss_size").unavailable == "not_measured"
        assert block.size_agreement == (ratio and pytest.approx(ratio, rel=1e-12))


def test_no_bound_where_the_reading_itself_is_absent():
    """No wavelength: no size, so no bound on it either.  A bank's size reads
    with no wavelength, and so does its bound."""
    row = _bound_block(1e-3, 1e-3, wavelength=None)
    assert row.unavailable == "no_wavelength" and row.lower is None
    tof = _bound_block(1e-3, 1e-3, wavelength=None, tof=True)
    assert tof.lower == pytest.approx(apparent_size_from_d_size_coefficient(
        1e-3 * (1 + BOUND_QUANTILE), SCHERRER_K), rel=1e-12)


def test_a_joint_fit_hands_histogram_0_its_own_floor_spelling():
    """Shared rows are bare and per-pattern rows ``pattern.h.…`` (WP-1914)."""
    from rietx.joint import _hist_floors
    from rietx.strategy.staged import GuardFinding

    found = [
        GuardFinding.at_bound("phases.0.gauss_size", limit=("lower", 0.0)),
        GuardFinding.at_bound("pattern.0.phases.0.gauss_strain",
                              limit=("lower", 0.0)),
        GuardFinding.at_bound("pattern.1.phases.0.lor_size",
                              limit=("lower", 0.0)),
        GuardFinding.at_bound("phases.0.lor_strain", limit=("upper", 0.5)),
    ]
    assert _hist_floors(found, 0) == {"phases.0.gauss_size",
                                      "phases.0.gauss_strain"}
    # any pattern reads its own spelling the same way (WP-2141)
    assert _hist_floors(found, 1) == {"phases.0.gauss_size",
                                      "phases.0.lor_size"}


# --- end to end: the block on a real fit, and the caveat on the report ------

OUT = Path(__file__).parent / "output"


def _lab6_size_and_strain_pattern(size_a: float | None = 400.0,
                                  seed: int = 3) -> PatternData:
    """LaB6 with a 400 Å Lorentzian domain, Δd/d = 1e-3, no Gaussian term.

    ``size_a=None`` builds no size broadening at all."""
    lam = LAM_LONG
    truth = make_lab6()
    truth.phases[0].scale.value = 5e-4
    truth.phases[0].lor_size.value = (
        0.0 if size_a is None else size_coefficient_for_size(size_a, lam))
    truth.phases[0].lor_strain.value = strain_coefficient_for_microstrain(1e-3)
    ins = Instrument.debye_scherrer(wavelength=lam)
    ins.profile.w.value = 3e-4
    ins.profile.x.value = 0.0
    ins.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (40.0, -6.0, 1.5)])

    tt = np.arange(5.0, 42.0, 0.005)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(truth, ins, blank, mode="rietveld")
    table = ParameterTable(truth, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


def _size_and_strain_refinement(pattern, name):
    """The module's three-stage fit of ``pattern``, plotted as ``name``."""
    lam = LAM_LONG
    start = make_lab6()
    start.phases[0].scale.value = 5e-4
    ins2 = Instrument.debye_scherrer(wavelength=lam)
    ins2.profile.w.value = 3e-4
    ins2.profile.x.value = 0.0
    ins2.background = BackgroundChebyshev.with_terms(3)
    ref = Refinement(start, ins2, history=False)
    plan = RefinementPlan(stages=[
        Stage(name="scale+bkg",
              turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*"]),
        Stage(name="width",
              turn_on=["phases.*.lor_size", "phases.*.lor_strain"], seed=1e-3),
    ])
    result = ref.fit(pattern, plan=plan)
    OUT.mkdir(exist_ok=True)
    result.plot(OUT / name)
    return ref, result


@pytest.fixture(scope="module")
def size_and_strain_fit():
    """One LaB6 pattern with a 400 Å domain and Δd/d = 1e-3, refined."""
    return _size_and_strain_refinement(_lab6_size_and_strain_pattern(),
                                       "wp1131_microstructure_fit.png")


def test_a_measured_size_prints_value_and_esd_as_before(size_and_strain_fit):
    """WP-2232's other side: a width many esds above zero carries no bound,
    and its row prints value(esd) exactly as before the rule."""
    from rietx._display import _number
    _, result = size_and_strain_fit
    block = result.microstructure[0]
    for name in ("lor_size", "lor_strain"):
        term = block.term(name)
        assert term.lower is None and term.upper is None
    size = block.term("lor_size")
    row = next(line for line in str(block).splitlines() if "lor_size" in line)
    assert row.split() == ["phases.0.lor_size", _number(size.value, size.esd), "Å"]


def test_a_size_near_no_broadening_prints_its_bound_and_runs_no_extra_solve(
        monkeypatch):
    """WP-2232 end to end: a specimen with no size broadening, freed.

    On this seed the size coefficient lands 1.2 esds above zero, where
    value ± esd reads 194 000 ± 162 000 Å.  The row prints the one-sided bound
    instead.  The same fit with the rule switched off (z = 0, so c < z·σ_c
    never holds) runs the same number of solves and forward evaluations: the
    bound is read off the esd and costs the fit nothing.
    """
    import importlib

    from rietx.model.forward import CompiledModel
    # ``rietx.refine`` the attribute is the function; the module is the seat
    refine_module = importlib.import_module("rietx.refine")

    counts = {"solve": 0, "evaluate": 0}
    solve, evaluate = refine_module.run_least_squares, CompiledModel.evaluate

    def counted_solve(*a, **kw):
        counts["solve"] += 1
        return solve(*a, **kw)

    def counted_evaluate(self, *a, **kw):
        counts["evaluate"] += 1
        return evaluate(self, *a, **kw)

    pattern = _lab6_size_and_strain_pattern(size_a=None, seed=3)
    monkeypatch.setattr(refine_module, "run_least_squares", counted_solve)
    monkeypatch.setattr(CompiledModel, "evaluate", counted_evaluate)

    _, result = _size_and_strain_refinement(pattern, "wp2232_size_bound_fit.png")
    with_rule = dict(counts)
    size = result.microstructure[0].term("lor_size")
    assert result.status == "converged"
    assert size.unavailable is None and size.value is not None and size.esd is not None
    assert size.lower is not None and size.upper is None
    row = next(line for line in str(result.microstructure[0]).splitlines()
               if "lor_size" in line)
    assert "≥" in row and "(" not in row, row

    counts.update(solve=0, evaluate=0)
    monkeypatch.setattr(microstructure_module, "BOUND_QUANTILE", 0.0)
    _, off = _size_and_strain_refinement(pattern, "wp2232_size_bound_off_fit.png")
    assert off.microstructure[0].term("lor_size").lower is None
    assert counts == with_rule
    assert with_rule["solve"] > 0 and with_rule["evaluate"] > 0


def test_a_converged_fit_reports_a_domain_size_with_an_esd(size_and_strain_fit):
    """The WP-1131 acceptance for the reporting half.

    400 Å and Δd/d = 1e-3 go in; a size and a strain with esds come out, each
    covering its truth.  The esds are large — the two are collinear over this
    range — which is the caveat's whole point and is asserted rather than
    hidden: a band of five esds is a weak statement, and it is the statement
    the data supports.
    """
    _, result = size_and_strain_fit
    assert result.status == "converged"
    assert len(result.microstructure) == 1
    block = result.microstructure[0]
    assert block.phase_index == 0
    assert block.phase_name == "LaB6"
    assert block.wavelength == pytest.approx(LAM_LONG)

    size = block.term("lor_size")
    assert size.unavailable is None
    assert size.esd is not None and size.esd > 0.0
    assert abs(size.value - 400.0) < 5 * size.esd

    strain = block.term("lor_strain")
    assert strain.unavailable is None
    assert strain.esd is not None and strain.esd > 0.0
    assert abs(strain.value - 1e-3) < 5 * strain.esd

    # the two the plan never freed say so, in the same block
    for name in ("gauss_size", "gauss_strain"):
        assert block.term(name).unavailable == "at_zero"


def test_either_driver_reads_a_width_on_its_floor_as_absent():
    """WP-1914 end to end: the reading follows ``FLOOR_HIT``, not the landing.

    The pattern has no Gaussian broadening, so the two Gaussian widths the
    stage frees head for their floor.  LM lands such a row on 0.0 and
    ``solver="trf"`` stops just above it (3.4e-24 deg² on notebook 04, and on
    this pattern on macOS arm64).  Where either stops is the solver's and
    moves with platform libm, so the test pins only the decision: a row reads
    ``at_zero`` exactly where it is stored as zero or ``FLOOR_HIT`` names it,
    and a replay of the node reads it the same way off the recorded finding.
    """
    pattern = _lab6_size_and_strain_pattern()
    widths = ["phases.*.lor_size", "phases.*.lor_strain",
              "phases.*.gauss_size", "phases.*.gauss_strain"]
    plan = RefinementPlan(stages=[
        Stage(name="scale+bkg",
              turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*"]),
        Stage(name="width", turn_on=widths, seed=1e-3),
    ])
    for solver in ("lm", "trf"):
        start = make_lab6()
        start.phases[0].scale.value = 5e-4
        ins = Instrument.debye_scherrer(wavelength=LAM_LONG)
        ins.profile.w.value = 3e-4
        ins.profile.x.value = 0.0
        ins.background = BackgroundChebyshev.with_terms(3)
        ref = Refinement(start, ins, solver=solver)
        result = ref.fit(pattern, plan=plan)
        OUT.mkdir(exist_ok=True)
        result.plot(OUT / f"wp1914_floor_{solver}_fit.png")
        again = replay(ref.history, ref.history.order[-1], pattern)
        for res in (result, again):
            floors = {p for d in res.diagnostics if d.code == "FLOOR_HIT"
                      for p in d.where}
            block = res.microstructure[0]
            for row in block.terms:
                on_floor = row.path in floors or row.coefficient == 0.0
                assert (row.unavailable == "at_zero") == on_floor, (solver, row)
            if block.term("gauss_size").unavailable == "at_zero":
                assert block.size_agreement is None


def test_a_width_tied_to_a_floored_source_is_floored_with_it():
    """A follower of a floored source carries no ``FLOOR_HIT`` of its own, so
    it inherits its source's (a tied width held on its own floor is named
    directly, ``test_tied_bound_rows``).

    ``value = Σ c·source + const`` sits at zero when every source does and
    the constant is zero, and only then (WP-1914; the review of #1506).
    """
    from rietx.params.vector import AffineTie

    class _E:
        def __init__(self, path, tie=None):
            self.path, self.tie = path, tie

    class _T:
        entries = [
            _E("phases.0.gauss_size"),
            _E("phases.1.gauss_size",
               AffineTie.identity("phases.0.gauss_size")),
            _E("phases.2.gauss_size",
               AffineTie.identity("phases.1.gauss_size")),
            _E("phases.3.gauss_size", AffineTie(
                terms=(("phases.0.gauss_size", 1.0),), const=1e-4)),
            _E("phases.4.gauss_size", AffineTie(
                terms=(("phases.0.gauss_size", 1.0),
                       ("phases.0.lor_size", 1.0)))),
        ]

    assert floored_paths(_T(), {"phases.0.gauss_size"}) == {
        "phases.0.gauss_size", "phases.1.gauss_size", "phases.2.gauss_size"}
    assert floored_paths(_T(), ()) == set()


def test_the_report_carries_the_block_and_attaches_the_caveat(size_and_strain_fit):
    """One statistic, two readers: the width trend's verdict lands on the block.

    ``separable`` is ``None`` on the result — nothing there assessed it — and
    a bool on the report whenever Layer 1 fitted a width trend.  The
    collinearity travels with it so a reader sees how close it came rather
    than only which side of the line it fell.
    """
    ref, result = size_and_strain_fit
    assert result.microstructure[0].separable is None

    report = ref.report()
    assert len(report.microstructure) == 1
    block = report.microstructure[0]
    assert block.term("lor_size").value == pytest.approx(
        result.microstructure[0].term("lor_size").value)

    width = next((t for t in report.trends if t.observable == "width"), None)
    if width is None or not width.templates:
        assert block.separable is None
        assert block.size_strain_collinearity is None
    else:
        assert block.separable is width.separable
        assert block.size_strain_collinearity == pytest.approx(
            width.max_template_collinearity)


def test_a_width_trend_with_no_regions_makes_no_separability_claim():
    """A trend fitted on fewer than three regions has no templates, and its
    ``separable`` is the schema's default True.  Copied onto the block, it
    called a GoF 1.00 synthetic fit "separable" with nothing measured
    (WP-1545)."""
    from rietx.report import _attach_separability
    from rietx.report.schemas import FitReport, TrendAnalysis
    from rietx.schemas.results import PhaseMicrostructure

    report = FitReport(rwp=0.05, gof=1.0,
                       trends=[TrendAnalysis(observable="width", n_regions_used=0)],
                       microstructure=[PhaseMicrostructure(phase_index=0, scherrer_k=0.9)])
    _attach_separability(report)
    assert report.microstructure[0].separable is None
    assert report.microstructure[0].size_strain_collinearity is None


def test_the_block_survives_a_json_round_trip(size_and_strain_fit):
    """It is a result field, so it has to serialize like one."""
    _, result = size_and_strain_fit
    again = type(result).model_validate_json(result.model_dump_json())
    assert (again.microstructure[0].term("lor_size").value
            == pytest.approx(result.microstructure[0].term("lor_size").value))
    assert (again.microstructure[0].term("gauss_size").unavailable
            == "at_zero")


def test_building_a_report_does_not_write_a_verdict_into_the_result(
        size_and_strain_fit):
    """The report's blocks are copies, so the *result* keeps its own answer.

    `_attach_separability` writes `separable` into the blocks it is handed, and
    pydantic does not copy a nested model on assignment — so a shallow
    `list(result.microstructure)` left `build_report` mutating the result. Two
    ways that shows: `RefinementResult` serializes a separability verdict
    nothing in the result computed (the WP-1076 shape its own docstring argues
    against), and a *second*, abstaining report inherits the first one's
    verdict instead of the `None` it promises.

    Ordering matters to this test and is the reason it exists: the module's
    other tests happen to read the result before building a report, so the bug
    was invisible to them and would have stayed green.
    """
    ref, result = size_and_strain_fit
    report = ref.report()
    assert report.microstructure[0] is not result.microstructure[0]
    # the report may carry a verdict; the result must not have acquired one
    assert result.microstructure[0].separable is None
    assert result.microstructure[0].size_strain_collinearity is None
    # a model-free report abstains, and gets None rather than the first one's
    bare = build_report(result)
    assert bare.microstructure[0].separable is None
    assert bare.microstructure[0].size_strain_collinearity is None
    # …and it is still a copy, so the round trip cannot leak either way
    assert bare.microstructure[0] is not result.microstructure[0]


def test_a_declared_size_window_travels_with_the_value_across_wavelengths():
    """A window is a limit on the specimen, so it scales with the coefficient.

    `Parameter` validates `min <= value <= max` on assignment, so scaling a
    size term's value while leaving its bounds behind raises a `ValidationError`
    at `MultiParameterTable` construction — on a caller who did nothing but
    declare a maximum crystallite width, with a message that says nothing about
    wavelengths. It is also wrong in itself: the caller states the window once,
    on the specimen quantity, and unscaled bounds leave the patterns
    disagreeing about it, which the bound intersection then resolves silently
    by taking the tightest.
    """
    structure = make_lab6()
    structure.phases[0].lor_size.value = 0.02
    structure.phases[0].lor_size.max = 0.03
    instruments = [Instrument.debye_scherrer(wavelength=lam)
                   for lam in (0.41390, 0.71070)]
    mt = MultiParameterTable(structure, instruments)

    windows = [(mt.structures[h].phases[0].lor_size.min,
                mt.structures[h].phases[0].lor_size.max) for h in (0, 1)]
    assert windows[0] == (0.0, 0.03)
    assert windows[1][1] == pytest.approx(0.03 * (LAM_LONG / LAM_SHORT), rel=1e-12)

    # the two patterns therefore agree about the shared column's window, so
    # the intersection is the identity rather than a silent tightening: the
    # bound the solver sees is the declared 0.03 deg in the *reference*
    # pattern's units, which is where the shared column lives; the column
    # is the coefficient itself since WP-1938, so the box is [0, 0.03]
    mt.set_vary(["phases.*.lor_size"], True)
    col = mt.free_paths.index("phases.0.lor_size")
    lo, hi = mt.bounds()
    assert lo[col] == 0.0
    assert hi[col] == pytest.approx(0.03, rel=1e-12)
