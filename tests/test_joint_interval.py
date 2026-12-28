"""``JointRefinement.profile_interval`` (WP-2103, #1649).

The single fit's search on a joint solve.  **The fixture** is a rutile pair,
Cu Kα1 X-rays and 1.594 Å neutrons, with counting noise and one structure.  Its
Lorentzian size width is 0 in truth, on its floor, and seed 104 is one of the
noise draws whose fit ends there.  A fit costs 0.4 s and a profile about 1 s
(Windows x86-64, ``[dev]``).

How often the interval holds the truth is a study of hundreds of fits,
``docs/wp/2103-measure/interval_coverage.py``.  Its table is in the manual's
interval guide.
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy.stats import chi2

import rietx as rx
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.schemas.instrument import BackgroundChebyshev

pytestmark = pytest.mark.xdist_group("joint-interval")

GRIDS = (np.arange(20.0, 120.0, 0.04), np.arange(20.0, 140.0, 0.08))
SCALES = (0.01227, 0.04388)
SHARED = "phases.0.cell.a"
OWN = "pattern.1.instrument.zero_shift"
FLOOR = "phases.0.lor_size"
FREE = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
        "instrument.zero_shift", "phases.*.atoms.*.biso", "phases.*.atoms.*.dof.*",
        FLOOR]
PLAN = rx.RefinementPlan(stages=[rx.Stage("cell", FREE[:4]), rx.Stage("all", FREE)])


def _p(value: float) -> rx.Parameter:
    return rx.Parameter(value=value)


def _structure(off: float = 0.0) -> rx.Structure:
    """The truth, or a start ``off`` it."""
    a, x = 4.594 * (1 + off), 0.3053 + 4 * off
    rutile = rx.Phase(
        name="rutile", space_group="P 42/m n m",
        cell=rx.Cell(a=_p(a), b=_p(a), c=_p(2.959 * (1 + off)),
                     alpha=_p(90.0), beta=_p(90.0), gamma=_p(90.0)),
        atoms=[rx.Atom(label="Ti", species="Ti", x=_p(0.0), y=_p(0.0), z=_p(0.0),
                       biso=_p(0.45)),
               rx.Atom(label="O", species="O", x=_p(x), y=_p(x), z=_p(0.0), biso=_p(0.65))])
    rutile.lor_size.value = 40 * off
    return rx.Structure(phases=[rutile])


def _instruments(zeros=(0.0, 0.0)) -> list[rx.Instrument]:
    xray = rx.Instrument.debye_scherrer(wavelength=1.5406)
    for name, value in (("u", 0.0), ("v", 0.0), ("w", 0.015), ("x", 0.03)):
        getattr(xray.profile, name).value = value
    both = [xray, rx.Instrument.constant_wavelength_neutron(1.594, fwhm_deg=0.35)]
    for instrument, zero, level in zip(both, zeros, (200.0, 100.0), strict=True):
        instrument.zero_shift.value = zero
        instrument.background = BackgroundChebyshev(coefficients=[_p(level), _p(0.0)])
    return both


def _patterns(seed: int, understated: float = 1.0) -> list[rx.PatternData]:
    """The pair, with pattern 0's σ stated ``understated`` times too small."""
    rng, out = np.random.default_rng(seed), []
    for h, instrument in enumerate(_instruments((0.01, -0.02))):
        structure = _structure()
        structure.phases[0].scale.value = SCALES[h]
        y = np.asarray(rx.Refinement(structure, instrument, history=False).predict(GRIDS[h]))
        noise = np.sqrt(y) * rng.normal(size=len(y)) * (understated if h == 0 else 1.0)
        out.append(rx.PatternData(two_theta=GRIDS[h].tolist(), intensity=(y + noise).tolist(),
                                  sigma=np.sqrt(y).tolist()))
    return out


def _fit(patterns, **kw):
    structures = [_structure(5e-4) for _ in patterns]
    for structure, scale in zip(structures, SCALES, strict=True):
        structure.phases[0].scale.value = scale
    joint = rx.JointRefinement(structures, _instruments())
    joint.fit(patterns, plan=PLAN, telemetry=False, **kw)
    # on windows cut at the answer, where χ² is a parabola to a hundredth
    return joint, joint.refit(patterns, telemetry=False)


@pytest.fixture(scope="module")
def fitted():
    patterns = _patterns(1)
    return (*_fit(patterns), patterns)


@pytest.mark.parametrize("path", [SHARED, OWN])
def test_an_interior_row_ends_at_196_esd_and_the_fit_stands(fitted, path):
    """A shared row and one pattern's own, named as the result names them."""
    joint, result, patterns = fitted
    before = [(r.path, r.value, r.esd, r.vary) for r in joint.parameters()]
    interval = joint.profile_interval(patterns, path)
    row = result.parameter(path)
    assert (interval.path, interval.value, interval.stderr) == (path, row.value, row.stderr)
    assert interval.lower_stop == interval.upper_stop == "threshold"
    assert interval.fit_is_minimum and not interval.one_sided
    for end in (interval.lower, interval.upper):
        assert abs(end - row.value) / row.stderr == pytest.approx(1.96, abs=0.03)
    assert {p.node_id for p in interval.points} == {None}
    assert joint.result_ is result
    assert [(r.path, r.value, r.esd, r.vary) for r in joint.parameters()] == before


def test_an_end_is_where_a_joint_fit_by_hand_finds_the_threshold(fitted):
    """The oracle is the guide's hand scan: a new object, the row kept fixed at
    the end, the rest refitted from the answer.  That refit cuts its own peak
    windows, worth 1.6 % of the threshold here."""
    _, result, patterns = fitted
    interval = fitted[0].profile_interval(patterns, SHARED)
    by_hand, _ = _fit(patterns)
    by_hand.set_vary(SHARED, False)
    by_hand.set_values({SHARED: interval.upper})
    pinned = by_hand.refit(patterns, telemetry=False)

    def whole(fit):
        s = fit.statistics
        return s.chi2 * (s.n_points - s.n_free_parameters)

    assert whole(pinned) - whole(result) == pytest.approx(interval.delta_chi2_cut, rel=0.03)


def test_a_true_value_on_its_floor_gets_a_one_sided_interval_that_holds_it():
    patterns = _patterns(104)
    joint, result = _fit(patterns)
    row = result.parameter(FLOOR)
    assert row.at_bound is True and row.value == 0.0
    interval = joint.profile_interval(patterns, FLOOR)
    assert interval.one_sided and interval.lower_stop == "bound"
    assert interval.quantile == pytest.approx(chi2.ppf(0.90, 1))
    assert interval.lower == 0.0 < interval.upper < 1.645 * row.stderr * 1.05


def test_the_threshold_is_scaled_as_the_esd_of_a_weighted_fit_is():
    """Pattern 0's σ is stated at half its size, so its own χ²_red is 4, and
    ``weights`` of (1/4, 1) put the solve's back to 1.  The pooled statistics
    a joint result prints are unweighted: a threshold read off them put each
    end at 3 esd."""
    patterns = _patterns(1, understated=2.0)
    joint, result = _fit(patterns, weights=[0.25, 1.0])
    assert result.patterns[0].statistics.chi2 == pytest.approx(4.0, abs=0.4)
    interval = joint.profile_interval(patterns, SHARED)
    inflation = joint._profiled_statistics().esd_inflation
    assert interval.delta_chi2_cut == pytest.approx(
        interval.quantile * inflation ** 2, rel=0.05)
    for end in (interval.lower, interval.upper):
        assert abs(end - interval.value) / interval.stderr == pytest.approx(1.96, abs=0.03)


def test_a_shared_size_is_profiled_in_one_set_of_units():
    """Pattern 1 holds the size width at λ₁/λ₀ times pattern 0's.  A limit set
    on the shared row is met at the row's own value, in pattern 0's units."""
    patterns = _patterns(1)
    structures = [_structure(5e-4) for _ in patterns]
    for structure, scale in zip(structures, SCALES, strict=True):
        structure.phases[0].scale.value = scale
        structure.phases[0].lor_size.value = 0.001
        structure.phases[0].lor_size.max = 0.00115
    joint = rx.JointRefinement(structures, _instruments())
    joint.fit(patterns, plan=PLAN, telemetry=False)
    interval = joint.profile_interval(patterns, FLOOR)
    assert interval.upper_stop == "bound"
    assert interval.upper == pytest.approx(0.00115, rel=1e-9)


def test_a_side_stops_where_a_tie_leaves_the_row_in_every_pattern():
    """Ti and Zr fill one site in both patterns, Zr = 1 - Ti, and the truth has
    no Zr.  Zr's floor is then where Ti's upper side ends."""
    patterns = _patterns(1)
    structures = [_structure(5e-4) for _ in patterns]
    for structure, scale in zip(structures, SCALES, strict=True):
        phase = structure.phases[0]
        phase.scale.value = scale
        phase.atoms.insert(1, phase.atoms[0].model_copy(
            deep=True, update={"label": "Zr", "species": "Zr"}))
        phase.atoms[0].occ = rx.Parameter(value=0.99, min=0.0)
        phase.atoms[1].occ = rx.Parameter(value=0.01, min=0.0)
    joint = rx.JointRefinement(structures, _instruments())
    ti, zr = "phases.0.atoms.Ti.occ", "phases.0.atoms.Zr.occ"
    joint.tie(zr, {ti: -1.0}, offset=1.0)
    joint.fit(patterns, telemetry=False, plan=rx.RefinementPlan(stages=[
        rx.Stage("cell", FREE[:4]), rx.Stage("all", [*FREE[:4], ti])]))
    interval = joint.profile_interval(patterns, ti)
    assert interval.upper_stop == "bound" and interval.lower_stop == "threshold"
    assert interval.upper == pytest.approx(1.0, abs=1e-6)


class _CancelAfter(CancelToken):
    """Cancelled from its ``n``-th reading on."""

    def __init__(self, n: int) -> None:
        super().__init__()
        self._left = n

    def is_set(self) -> bool:
        self._left -= 1
        return self._left < 0


@pytest.mark.parametrize("reads", [0, 40])
def test_cancel_stops_the_search_and_leaves_the_fit(fitted, reads):
    joint, result, patterns = fitted
    before = {r.path: r.value for r in joint.parameters()}
    with pytest.raises(RefinementCancelled):
        joint.profile_interval(patterns, SHARED, cancel=_CancelAfter(reads))
    assert joint.result_ is result
    assert {r.path: r.value for r in joint.parameters()} == before


def test_the_single_fit_takes_cancel_too(fitted):
    patterns = fitted[2]
    structure = _structure(5e-4)
    structure.phases[0].scale.value = SCALES[0]
    ref = rx.Refinement(structure, _instruments()[0])
    result = ref.fit(patterns[0], plan=PLAN, telemetry=False)
    head = ref.history.head
    token = CancelToken()
    token.cancel()
    with pytest.raises(RefinementCancelled):
        ref.profile_interval(patterns[0], SHARED, cancel=token)
    assert ref.result_ is result and ref.history.head == head


def test_the_refusals_are_the_single_fits_and_name_the_row(fitted):
    joint, _, patterns = fitted
    with pytest.raises(RuntimeError, match="run a fit before profiling"):
        rx.JointRefinement(_structure(), _instruments()).profile_interval(patterns, SHARED)
    with pytest.raises(ValueError, match="1 patterns for 2 instruments"):
        joint.profile_interval(patterns[:1], SHARED)
    # a bare name every pattern has a row of, and a scope on a shared one
    with pytest.raises(ValueError, match="is a row per pattern"):
        joint.profile_interval(patterns, "instrument.zero_shift")
    with pytest.raises(ValueError, match="phases.0.cell.a"):
        joint.profile_interval(patterns, "pattern.1.phases.0.cell.a")
    with pytest.raises(ValueError, match="on its own .tied: = 1·phases.0.cell.a"):
        joint.profile_interval(patterns, "phases.0.cell.b")
    with pytest.raises(ValueError, match="was not free in the last fit"):
        joint.profile_interval(patterns, "pattern.0.instrument.profile.w")
    with pytest.raises(ValueError, match="phases.0.cel.a"):
        joint.profile_interval(patterns, "phases.0.cel.a")
    with pytest.raises(ValueError, match="level"):
        joint.profile_interval(patterns, SHARED, level=95)
