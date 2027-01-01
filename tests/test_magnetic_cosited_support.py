"""Issue #1692: a mixed-occupancy position is judged by its moment per position.

Ruled by Mike on #1692: where magnetic atoms share one position the powder
measures only Σ occ_j·f_j·m_j there, so the null test (the same floor, then the
rise of χ² with that combination held at zero) reads that combination, with its
esd from the fit's own covariance beside it, and each atom's modulus is reported
as not separately determined.  Form factors are taken at Q → 0, so the combination is the linear
sum Σ occ·m — never the quadrature sum a powder-degenerate pair of *distinct*
sites is read by.

Synthetic, typed here: two atoms on one general position of a cubic P 1 cell,
moments stated along one crystal axis, only the moduli freed.  Two fixtures
answer two questions.  Fe³⁺/Cr³⁺ (unequal form factors) is the real-data
shape: each modulus rides a near-flat valley and fails the ratio on its own
while the position's moment is tens of esds clear.  Mn³⁺/Mn³⁺ (equal form
factors) is exactly degenerate, so the pseudo-inverse drops the valley and the
per-site esd comes out *small*: at a true moment of zero each modulus then
passes the ratio on its own, the negative arm the per-site test fails.

Each fit arm pins a decision on one seeded pattern, and each assertion is
chosen so that it goes red under one of the two mistakes the ruling rejects:
the per-site test returning, or the quadrature sum replacing the linear one.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.magnetic.moments import _coefficients
from rietx.crystallography.magnetic.scattering import cosited_groups
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report.magnetic import (
    PositionNull,
    _coefficient_jacobian,
    analyse_moments,
    cosited_moments,
    moment_unsupported_diagnostics,
    position_supported,
    stationary_angle_paths,
)
from rietx.report.schemas import COSITED_SUPPORT_DELTA_CHI2, MOMENT_SUPPORT_SIGMA
from rietx.schemas.common import Parameter
from rietx.schemas.results import CorrelationPair
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Moment, Phase
from rietx.strategy.magnetic import MagneticTrial, _moment_rows, _rank

LAMBDA_CW = 2.4
GRID = np.arange(8.0, 130.0, 0.05)
SEED = 20261120
PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
    # only the moduli: the stated direction is held on both atoms
    rx.Stage("moment", ["phases.*.atoms.*.moment.dof0"])])
PAIR = ("phases.0.atoms.Fe1.moment.dof0", "phases.0.atoms.Cr2.moment.dof0")
MN_PAIR = ("phases.0.atoms.Mn1.moment.dof0", "phases.0.atoms.Mn2.moment.dof0")


def _cell():
    return Cell(a=Parameter(value=5.0), b=Parameter(value=5.0), c=Parameter(value=5.0),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))


def _atom(label, species, xyz, *, ion=None, moment=(0.0, 0.0, 0.0), occ=1.0):
    x, y, z = xyz
    return Atom(label=label, species=species, x=Parameter(value=x),
                y=Parameter(value=y), z=Parameter(value=z),
                biso=Parameter(value=0.4), occ=Parameter(value=occ),
                moment=None if ion is None else Moment.from_values(moment, ion))


def mixed(m1, m2, ions=("Fe3+", "Cr3+"), *, occ=(0.5, 0.5),
          second=(0.0, 0.0, 0.5), directions=((1, 0, 0), (1, 0, 0))) -> Phase:
    """Two magnetic ions on one position (or at ``second``), and an oxygen."""
    sp = [i.rstrip("0123456789+-") for i in ions]
    return Phase(
        name="mixed", space_group="P 1", cell=_cell(),
        atoms=[_atom(f"{sp[0]}1", sp[0], (0.0, 0.0, 0.5), ion=ions[0], occ=occ[0],
                     moment=tuple(m1 * np.asarray(directions[0], float))),
               _atom(f"{sp[1]}2", sp[1], second, ion=ions[1], occ=occ[1],
                     moment=tuple(m2 * np.asarray(directions[1], float))),
               _atom("O1", "O", (0.5, 0.5, 0.5))],
        magnetic_symmetry=MagneticSymmetry(operations=["x,y,z,+1"]))


def neutron():
    return rx.Instrument.constant_wavelength_neutron(LAMBDA_CW, fwhm_deg=0.35)


def simulate(phase):
    ref = rx.Refinement(rx.Structure(phases=[phase]), neutron())
    y = np.asarray(ref.predict(GRID)) + 40.0
    y = y + np.random.default_rng(SEED).normal(scale=np.sqrt(np.maximum(y, 1.0)))
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())


def fit(truth: Phase, start: Phase):
    ref = rx.Refinement(rx.Structure(phases=[start]), neutron())
    ref.fit(simulate(truth), plan=PLAN)
    assert ref.result_.status == "converged"
    return ref


class _Paths:
    """Every path is a row, in the order asked."""

    def __init__(self, paths=None):
        self.paths = paths

    def __contains__(self, q):
        return self.paths is None or q in self.paths

    def __getitem__(self, q):
        return q


class _Table:
    """The three members of ``ParameterTable`` the moment arm reads, over an
    arbitrary covariance ``block(paths)`` (the answer tuple's shape, WP-2230)."""

    free_paths = ()

    def __init__(self, block, paths=None):
        self._block = block
        self._paths = _Paths(paths)

    def unmeasured_functions(self, *args, **kw):
        return [False]

    def physical_covariance(self, theta, stderr, correlation, paths, **kw):
        return self._block(paths)


def answer_tuple(block, paths=None):
    """``Refinement._answer_covariance``'s tuple around an arbitrary block."""
    return (None, _Table(block, paths), None, np.ones(1), None)


def compiled(phase: Phase):
    structure = rx.Structure(phases=[phase])
    grid = rx.PatternData(two_theta=GRID.tolist(), intensity=[0.0] * len(GRID))
    model = compile_model(structure, neutron(), grid)
    table = ParameterTable(structure, neutron())
    return model, table.decode(table.x0())


def per_site_ratio(row) -> float:
    return abs(row.magnitude) / row.magnitude_esd


# ===================================================== recognition, at compile

def test_two_moments_on_one_position_are_one_group():
    model, _ = compiled(mixed(2.0, 1.0))
    assert model.phases[0].magnetic.cosited == ((0, 1),)


def test_a_lattice_translation_is_the_same_position():
    model, _ = compiled(mixed(2.0, 1.0, second=(1.0, 0.0, -0.5 + 1.0)))
    assert model.phases[0].magnetic.cosited == ((0, 1),)


def test_distinct_positions_are_never_grouped():
    model, _ = compiled(mixed(2.0, 1.0, second=(0.0, 0.0, 0.25)))
    assert model.phases[0].magnetic.cosited == ()


def test_a_nonmagnetic_atom_on_the_position_joins_no_group():
    """The oxygen is moved onto the shared position: it carries no moment, so
    the group is still the two magnetic atoms and nothing else."""
    phase = mixed(2.0, 1.0)
    phase.atoms[2].x.value, phase.atoms[2].y.value, phase.atoms[2].z.value = 0.0, 0.0, 0.5
    model, _ = compiled(phase)
    assert model.phases[0].magnetic.cosited == ((0, 1),)


def test_grouping_refuses_images_that_do_not_coincide():
    """Same coordinates, different axial matrices: no combination is formed."""
    pos = [np.zeros(3), np.zeros(3)]
    rot = np.eye(3)[None]
    ops = [(rot, np.zeros((1, 3))), (rot, np.zeros((1, 3)))]
    frames = [np.eye(3), np.eye(3)]
    assert cosited_groups(pos, [rot, rot], frames, ops) == ((0, 1),)
    assert cosited_groups(pos, [rot, -rot], frames, ops) == ()


# ================================================= the combination, by hand

@pytest.mark.parametrize("n", [1, 2, 3])
def test_the_coefficient_jacobian_is_the_derivative(n):
    rng = np.random.default_rng(n)
    d = np.concatenate([[2.3], rng.uniform(0.2, 2.8, n - 1)])
    h = 1e-6
    fd = np.column_stack([(_coefficients(d + h * e) - _coefficients(d - h * e)) / (2 * h)
                          for e in np.eye(n)])
    assert np.allclose(_coefficient_jacobian(d), fd, atol=1e-8)


@pytest.mark.parametrize("m1, m2", [(3.0, 2.0), (2.0, -1.0), (1.0, 1.0)])
def test_the_moment_per_position_is_the_linear_sum_with_its_propagated_esd(m1, m2):
    """|Σ occ·m| against the stated crystal-axis moments in a cubic cell, and
    gᵀCg against a gradient taken by finite differences over every modulus,
    angle and occupancy of the group, for an arbitrary covariance."""
    occ = (0.6, 0.4)
    model, values = compiled(mixed(m1, m2, occ=occ,
                                   directions=((1, 0, 0), (0.6, 0.8, 0))))
    truth = np.linalg.norm(occ[0] * m1 * np.array([1, 0, 0])
                           + occ[1] * m2 * np.array([0.6, 0.8, 0]))
    paths = [f"phases.0.atoms.{j}.{q}" for j in ("Fe1", "Cr2")
             for q in ("moment.dof0", "moment.dof1", "moment.dof2", "occ")]
    rng = np.random.default_rng(7)
    a = rng.normal(size=(len(paths), len(paths)))
    cov = a @ a.T * 1e-3

    def magnitude(vals):
        (c,) = cosited_moments(model, vals, {})
        return c.magnitude

    h = 1e-6
    g = []
    for p in paths:
        up, dn = dict(values), dict(values)
        up[p] += h
        dn[p] -= h
        g.append((magnitude(up) - magnitude(dn)) / (2 * h))
    g = np.asarray(g)

    def block(asked):
        idx = [paths.index(p) for p in asked]
        return cov[np.ix_(idx, idx)]

    (c,) = cosited_moments(model, values, {p: 1.0 for p in PAIR},
                           answer_tuple(block, paths))
    assert c.paths == PAIR
    assert c.magnitude == pytest.approx(truth, rel=1e-12)
    assert c.esd == pytest.approx(math.sqrt(g @ cov @ g), rel=1e-6)


def test_no_covariance_means_no_esd_and_no_verdict():
    model, values = compiled(mixed(3.0, 2.0))
    (c,) = cosited_moments(model, values, {p: 0.1 for p in PAIR}, None)
    assert c.magnitude == pytest.approx(2.5)
    assert c.esd is None and c.supported is None


def test_a_modulus_without_an_esd_leaves_the_position_untested():
    """A held modulus has no esd of its own: the combination over it is not
    tested, never certified."""
    model, values = compiled(mixed(3.0, 2.0))
    (c,) = cosited_moments(model, values, {PAIR[0]: 0.1},
                           answer_tuple(lambda paths: np.eye(len(paths)) * 1e-4))
    assert c.esd is None and c.supported is None


def test_a_supported_position_on_a_rotation_left_free_keeps_the_note_that_says_so():
    """The position's note replaces the atom's, and a flat rotation the caller
    left free (``MOMENT_ANGLE_FLAT_ROTATION``) makes the position's interval
    conditional as much as the atom's, so that sentence stays, on an atom whose
    own modulus fails the ratio too.  A position with no moment has no
    direction, and its note says nothing of one."""
    from rietx.schemas.results import FlatRotationCheck

    site = PAIR[0].rsplit(".moment.", 1)[0]
    check = FlatRotationCheck(site=site, axis=[0.0, 0.0, 1.0], sin_psi=0.5,
                              overlap=1.0, fired=True)
    model, values = compiled(mixed(3.0, 2.0))

    def notes(delta, esd=0.1):
        rows = {r.path: r for r in analyse_moments(
            model, values, esd=dict.fromkeys(PAIR, esd), conditional={site: check},
            nulls={PAIR: _null(delta)})}
        return rows[PAIR[0]].note, rows[PAIR[1]].note

    for esd in (0.1, 5.0):
        first, second = notes(50.0, esd)
        assert "shares its position" in first
        assert "30.00° from the axis" in first and "MOMENT_ANGLE_FLAT_ROTATION" in first
        assert "MOMENT_ANGLE_FLAT_ROTATION" not in second
    for delta in (2.0, -25.0, None):
        assert "MOMENT_ANGLE_FLAT_ROTATION" not in notes(delta)[0]


# ============================================== the fit arms (seeded, pinned)

@pytest.fixture(scope="module")
def weak_fe_cr():
    """Fe³⁺ 1.2 and Cr³⁺ 0.8 μ_B at half occupancy each, collinear: 1.0 μ_B a position."""
    return fit(mixed(1.2, 0.8), mixed(2.0, 1.0))


@pytest.fixture(scope="module")
def cancelling_fe_cr():
    """Fe³⁺ +2 and Cr³⁺ −1 μ_B: 0.5 μ_B a position, √(1² + 0.5²) = 1.118 in quadrature."""
    return fit(mixed(2.0, -1.0), mixed(2.0, 1.0))


@pytest.fixture(scope="module")
def null_mn_mn():
    """Two Mn³⁺ on one position, no moment on either: the negative arm."""
    ions = ("Mn3+", "Mn3+")
    return fit(mixed(0.0, 0.0, ions), mixed(2.0, 1.0, ions))


@pytest.fixture(scope="module")
def null_fe_cr():
    return fit(mixed(0.0, 0.0), mixed(2.0, 1.0))


def _rows(ref):
    return {r.path: r for r in ref.report().magnetic}


def _trial(ref):
    rows, n_moment, _ = _moment_rows(ref, ref.result_, ref.structure)
    return MagneticTrial(
        class_index=0, representative="S0(a)", members=("1.1 S0(a)",),
        site="Fe1", irrep="S0", direction="(a)", bns_number="1.1",
        uni_number=None, msg_type=1, free_amplitudes=n_moment,
        determinable_amplitudes=1, status="refined", rwp=0.1, gof=1.0,
        delta_bic=500.0, r_magnetic=0.1, n_moment_parameters=n_moment,
        n_free_parameters=n_moment + 5, moments=rows)


def test_a_position_whose_atoms_each_fail_is_supported_by_its_moment(weak_fe_cr):
    """The real-data shape (the six MAGNDATA labels of #1692): each modulus
    under ``MOMENT_SUPPORT_SIGMA`` of its own esd, the position's moment many
    esds clear.  Red if the per-site test returns."""
    rows = _rows(weak_fe_cr)
    for p in PAIR:
        assert per_site_ratio(rows[p]) < MOMENT_SUPPORT_SIGMA, rows[p]
        assert rows[p].supported is True
        # the verdict rests on the zero-moment refit, and its number travels
        assert rows[p].cosited_delta_chi2_zero > COSITED_SUPPORT_DELTA_CHI2
        assert rows[p].cosited_with == [q for q in PAIR if q != p]
        assert "not separately determined" in rows[p].note
        assert rows[p].cosited_magnitude / rows[p].cosited_magnitude_esd > 10
    trial = _trial(weak_fe_cr)
    assert trial.supported
    _o, _t, verdict, _r = _rank([trial], 6.0)
    assert verdict != "nothing to solve"
    assert not [d for d in weak_fe_cr.result_.diagnostics
                if d.code == "MOMENT_UNSUPPORTED"]


def test_the_position_is_read_by_the_linear_sum_never_the_quadrature_sum(
        weak_fe_cr, cancelling_fe_cr):
    """Σ occ·m against the truth, with the two quadrature readings far outside
    its esd — red if either replaced the linear sum."""
    for ref, linear, moduli in ((weak_fe_cr, 1.0, (1.2, 0.8)),
                                (cancelling_fe_cr, 0.5, (2.0, -1.0))):
        row = _rows(ref)[PAIR[0]]
        m, esd = row.cosited_magnitude, row.cosited_magnitude_esd
        assert m == pytest.approx(linear, abs=4 * esd), (m, esd)
        weighted = math.hypot(0.5 * moduli[0], 0.5 * moduli[1])
        bare = math.hypot(*moduli)
        assert abs(m - weighted) > 4 * esd and abs(m - bare) > 4 * esd
        # and its moduli correlate, but no quadrature pair is formed with them
        assert row.paired_with == [] and row.paired_magnitude is None


def test_a_position_with_no_moment_fails_and_no_atom_carries_an_esd(null_mn_mn):
    """The negative arm.  Equal form factors make the pair exactly degenerate
    and the pseudo-inverse drops the flat direction.  Main no longer reports
    an esd on a direction the fit discards, so neither atom's modulus carries
    one (it is not separately determined); only the position's combined moment
    does, and that is what fails on a pattern with no magnetic intensity."""
    rows = _rows(null_mn_mn)
    assert all(rows[p].magnitude_esd is None for p in MN_PAIR)
    assert all(rows[p].supported is False for p in MN_PAIR)
    assert all(rows[p].cosited_delta_chi2_zero < COSITED_SUPPORT_DELTA_CHI2
               for p in MN_PAIR)
    assert not _trial(null_mn_mn).supported
    _o, _t, verdict, reason = _rank([_trial(null_mn_mn)], 6.0)
    assert verdict == "nothing to solve"
    assert "mixed-occupancy position's moment" in reason
    (d,) = [d for d in null_mn_mn.result_.diagnostics if d.code == "MOMENT_UNSUPPORTED"]
    assert set(d.where) == set(MN_PAIR)
    assert "share one position" in d.message


def test_a_position_with_no_moment_fails_with_unequal_form_factors(null_fe_cr):
    rows = _rows(null_fe_cr)
    assert all(rows[p].supported is False for p in PAIR)
    assert not _trial(null_fe_cr).supported


def test_the_series_reads_the_position_verdict(null_mn_mn, weak_fe_cr):
    """The sequential hold (and every trajectory) reads ``supported`` off the
    same arm, so a series floors an unsupported position and keeps a
    supported one whose atoms each fail."""
    from rietx.sequential import _moment_evidence

    for ref, pair, verdict in ((null_mn_mn, MN_PAIR, False), (weak_fe_cr, PAIR, True)):
        rows = {r.path: r for r in _moment_evidence(ref, ref.result_)}
        assert all(rows[p].supported is verdict for p in pair)


# ============================================== the arithmetic of the verdict

def _null(delta, paths=PAIR, **kw):
    """A zero-moment refit record whose Δχ²(0) is ``delta`` (scale 2)."""
    return PositionNull(paths=paths, chi2_fit=1000.0, scale=2.0, cut=3.841,
                        chi2_zero=None if delta is None else 1000.0 + 2.0 * delta,
                        **kw)


def test_the_diagnostic_names_the_group_and_its_numbers():
    from rietx.report.magnetic import CositedMoment

    bad = CositedMoment(PAIR, 0.09, 0.13, _null(2.5))
    good = CositedMoment(("a.dof0", "b.dof0"), 2.5, 0.01,
                         _null(400.0, ("a.dof0", "b.dof0")))
    untested = CositedMoment(("c.dof0", "d.dof0"), 2.5, 0.01)
    (d,) = moment_unsupported_diagnostics([], [bad, good, untested])
    assert d.where == list(PAIR)
    assert d.value == pytest.approx(0.09 / 0.13)
    assert "0.09 ± 0.13" in d.message and "this moment" in d.message
    assert "raises chi2 by only 2.5" in d.message
    assert moment_unsupported_diagnostics([], [good, untested]) == []


def test_the_suggestion_points_a_shared_position_to_the_interval_on_its_row():
    """Round 6, item 1 of #1725.  A shared position's moduli are not determined
    one by one, so a profile of one of them is no limit on the moment: with a
    co-sited group in the finding the suggestion sends the reader to the
    interval on |Σ occ·m| that each of the group's rows carries
    (``RefinedParameter.interval``).  A lone modulus in the same finding keeps
    ``Refinement.profile_interval``.  Red while the group is sent to
    ``profile_interval``."""
    from rietx.report.magnetic import CositedMoment
    from rietx.schemas.results import RefinedParameter

    bad = CositedMoment(PAIR, 0.09, 0.13, _null(2.5))
    (group,) = moment_unsupported_diagnostics([], [bad])
    assert "RefinedParameter.interval" in group.suggestion
    assert "profile_interval" not in group.suggestion
    alone = RefinedParameter(path="phases.0.atoms.O1.moment.dof0", value=0.5,
                             stderr=0.2, vary=True)
    (single,) = moment_unsupported_diagnostics([alone], [])
    assert "Refinement.profile_interval(data, path)" in single.suggestion
    assert "RefinedParameter.interval" not in single.suggestion
    (both,) = moment_unsupported_diagnostics([alone], [bad])
    assert "RefinedParameter.interval" in both.suggestion
    # the single-fit call is named for the lone modulus only, never for the group
    assert both.suggestion.count("profile_interval") == 1
    assert "lone modulus" in both.suggestion.split("profile_interval")[0]

def test_the_row_the_suggestion_names_carries_that_interval(null_mn_mn):
    """The place the suggestion points to holds what it says: each of the
    group's rows has an interval on |Σ occ·m| whose lower end is the bound at
    zero and whose upper end is the limit to quote."""
    (d,) = [d for d in null_mn_mn.result_.diagnostics if d.code == "MOMENT_UNSUPPORTED"]
    assert "profile_interval" not in d.suggestion
    rows = {p.path: p for p in null_mn_mn.result_.parameters}
    for p in MN_PAIR:
        iv = rows[p].interval
        assert iv is not None and iv.lower == 0.0 and iv.upper > 0.0


# ============================= the verdict on the zero-moment refit (#1692)

@pytest.mark.parametrize("magnitude, delta, verdict", [
    (0.5, 9.5, True),            # past the cut
    (0.5, 9.0, False),           # on it: "more than", as the esd ratio reads
    (0.5, 2.0, False),
    (0.5, -3.0, False),          # a refit a little below the fit: still read
    (0.5, -3.85, None),          # a full cut below: the fit missed its minimum
    (0.5, None, None),           # nothing measured
    (1e-4, 400.0, False),        # at the floor, whatever the refit says
])
def test_the_position_verdict_is_read_on_the_zero_moment_refit(magnitude, delta,
                                                               verdict):
    """Card 1 of the #1725 review: Δχ²(0) > 9 in the fit's own scale,
    withheld only where the zero-moment refit beats the fit by a full cut
    (card 5), and the esd plays no part."""
    null = _null(delta)
    assert position_supported(magnitude, null) is verdict
    assert position_supported(magnitude, None) is (False if magnitude < 1e-3 else None)


def test_a_withheld_verdict_is_not_tested_and_says_where_to_refit():
    """Read by the solve: not eligible, and named as untested, never as
    unsupported (Rule 4: an unmeasured value is ``None``)."""
    from rietx.report.magnetic import CositedMoment, _position_note
    from rietx.strategy.magnetic import MomentRow

    null = _null(-25.0, start={"phases.0.atoms.Fe1.moment.dof0": 0.41})
    c = CositedMoment(PAIR, 0.8, 0.01, null)
    assert c.supported is None and null.withheld
    note = _position_note(c)
    assert "did not reach its minimum" in note and "dof0 = 0.41" in note
    row = MomentRow(label="Fe1", ion="Fe3+", magnitude=1.2, esd=None,
                    crystalaxis=(1.0, 0.0, 0.0), supported=c.supported,
                    cosited_with=(PAIR[1],), cosited_magnitude=0.8,
                    cosited_magnitude_esd=0.01, cosited_delta_chi2_zero=-25.0)
    trial = MagneticTrial(
        class_index=0, representative="S0(a)", members=("1.1 S0(a)",),
        site="Fe1", irrep="S0", direction="(a)", bns_number="1.1",
        uni_number=None, msg_type=1, free_amplitudes=2,
        determinable_amplitudes=1, status="refined", rwp=0.1, gof=1.0,
        delta_bic=500.0, r_magnetic=0.1, n_moment_parameters=2,
        n_free_parameters=7, moments=(row,))
    assert not trial.supported
    _o, _t, verdict, reason = _rank([trial], 6.0)
    assert verdict == "abstained"
    assert "not tested" in reason and "above its minimum" in reason


def test_a_withheld_interval_leaves_the_verdict():
    """Card 2: D2 condition 2 withholds the position's interval, never its
    verdict (a strong position whose profile found a lower point)."""
    from rietx.report.magnetic import CositedMoment, _position_note
    from rietx.schemas.interval import ParameterInterval, ParameterIntervalPoint

    held_back = ParameterInterval(
        path=PAIR[0], value=0.25, stderr=0.01, at_bound=None, level=0.95,
        one_sided=False, quantile=3.841, delta_chi2_cut=7.68, lower=0.2,
        upper=0.3, lower_stop="threshold", upper_stop="threshold",
        chi2_fit=1000.0, chi2_lowest=990.0, fit_is_minimum=False,
        points=[ParameterIntervalPoint(value=0.27, runs=2, chi2=990.0,
                                       delta_chi2=-10.0)], n_refits=2)
    c = CositedMoment(PAIR, 0.25, 0.01, _null(150.0, interval_withheld=held_back))
    assert c.supported is True
    note = _position_note(c)
    assert "no interval is quoted" in note and "0.27" in note


def test_a_cosited_pair_is_not_quadrature_paired_even_at_rho_one():
    model, values = compiled(mixed(3.0, 2.0))
    corr = [CorrelationPair(path_a=PAIR[0], path_b=PAIR[1], rho=-0.999)]
    rows = analyse_moments(model, values, esd={p: 0.4 for p in PAIR},
                           correlations=corr,
                           covariance=answer_tuple(lambda paths: np.eye(len(paths)) * 1e-4))
    assert all(r.paired_with == [] for r in rows)
    assert all(r.cosited_magnitude == pytest.approx(2.5) for r in rows)


# ============================ moment angles free, moments along a crystal axis

def _ortho_mixed(m1, m2) -> Phase:
    """``mixed`` on an orthorhombic cell (5, 6, 7 Å), so a direction is seen."""
    phase = mixed(m1, m2)
    cell = Cell(a=Parameter(value=5.0), b=Parameter(value=6.0),
                c=Parameter(value=7.0), alpha=Parameter(value=90.0),
                beta=Parameter(value=90.0), gamma=Parameter(value=90.0))
    return phase.model_copy(update={"cell": cell})


@pytest.fixture(scope="module")
def axis_fe_cr():
    """Fe³⁺ 1.2 and Cr³⁺ 0.8 μ_B along a at half occupancy each, from 2.0 and
    1.0 μ_B, moduli *and* angles free (round 2 of #1725): every angle of the
    group sits at a symmetry-fixed direction, so WP-1929 zeroes its column in
    the covariance."""
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("moment", ["phases.*.atoms.*.moment.*"])])
    ref = rx.Refinement(rx.Structure(phases=[_ortho_mixed(2.0, 1.0)]), neutron())
    ref.fit(simulate(_ortho_mixed(1.2, 0.8)), plan=plan)
    assert ref.result_.status == "converged"
    return ref


def test_a_position_on_a_crystal_axis_with_free_angles_keeps_its_esd(axis_fe_cr):
    """The position's moment does not depend on a stationary angle (every
    atom's ∂|M|/∂angle is zero when the group is collinear), so the zeroed
    angle columns add nothing to its esd and the position is tested, not
    dropped.  Red where ``_cosited_sigma`` returned ``None`` on the unmeasured
    reach of a column the gradient does not touch."""
    row = _rows(axis_fe_cr)[PAIR[0]]
    assert row.cosited_magnitude_esd is not None
    assert row.cosited_magnitude == pytest.approx(1.0, abs=4 * row.cosited_magnitude_esd)
    assert row.supported is True
    assert not [d for d in axis_fe_cr.result_.diagnostics
                if d.code == "MOMENT_UNSUPPORTED"]
    trial = _trial(axis_fe_cr)
    assert trial.supported
    assert _rank([trial], 6.0)[2] != "nothing to solve"


def test_the_position_names_the_angles_its_esd_leaves_out(axis_fe_cr, weak_fe_cr):
    """The position's esd is read with the stationary angles at their fitted
    values, and each co-sited row names exactly those angles (the paths the
    stage's stationary-angle test zeroed), on ``MomentEvidence`` and on the
    solver's ``MomentRow``.  A fit with no free angle names none, and nor does a
    position with no esd.  Red where the row carries no such field."""
    flat = sorted(stationary_angle_paths(axis_fe_cr.result_.stages[-1]))
    assert len(flat) == 4  # every angle of the group is stationary here
    rows = _rows(axis_fe_cr)
    for p in PAIR:
        assert rows[p].cosited_magnitude_esd is not None
        assert sorted(rows[p].cosited_esd_excludes) == flat
    trial_rows = _moment_rows(axis_fe_cr, axis_fe_cr.result_, axis_fe_cr.structure)[0]
    assert [sorted(r.cosited_esd_excludes) for r in trial_rows] == [flat, flat]
    assert all(_rows(weak_fe_cr)[p].cosited_esd_excludes == [] for p in PAIR)
    values = axis_fe_cr._answer["values"]
    (no_cov,) = cosited_moments(axis_fe_cr._model, values, {}, None,
                                stationary=flat)
    assert no_cov.esd is None and no_cov.excludes == ()


def test_a_position_never_tested_is_said_untested_not_below_the_floor():
    """The ruling's "a combination over a modulus nothing measured is not
    tested": the reason names a position with no esd as untested."""
    from rietx.strategy.magnetic import MomentRow

    row = MomentRow(label="Fe1", ion="Fe3+", magnitude=1.2, esd=0.1,
                    crystalaxis=(1.0, 0.0, 0.0), supported=None,
                    unmeasured_directions=(), cosited_with=("b.dof0",),
                    cosited_magnitude=0.99, cosited_magnitude_esd=None)
    trial = MagneticTrial(
        class_index=0, representative="S0(a)", members=("1.1 S0(a)",),
        site="Fe1", irrep="S0", direction="(a)", bns_number="1.1",
        uni_number=None, msg_type=1, free_amplitudes=2,
        determinable_amplitudes=1, status="refined", rwp=0.1, gof=1.0,
        delta_bic=500.0, r_magnetic=0.1, n_moment_parameters=2,
        n_free_parameters=7, moments=(row,))
    _o, _t, verdict, reason = _rank([trial], 6.0)
    assert verdict == "abstained"
    assert "not tested" in reason
    # nothing was tested, so nothing is said to look unmagnetised or to fail
    assert "unmagnetised" not in reason and "MOMENT_SUPPORT_SIGMA" not in reason


def _failed_row(**kw):
    """A position 5.7 of its own esd whose zero-moment refit raises χ² by 2.7:
    ``test_a_position_with_no_moment_the_esd_ratio_supports_is_not_supported``'s
    numbers, so no text may say it failed the esd ratio."""
    from rietx.strategy.magnetic import MomentRow

    return MomentRow(**{**dict(
        label="Fe1", ion="Fe3+", magnitude=1.2, esd=0.1,
        crystalaxis=(1.0, 0.0, 0.0), supported=False,
        unmeasured_directions=(), cosited_with=("b.dof0",),
        cosited_magnitude=0.57, cosited_magnitude_esd=0.10,
        cosited_delta_chi2_zero=2.7), **kw})


def test_the_ranking_names_the_test_a_position_failed():
    """``_rank``'s reason says a position failed its zero-moment refit, not the
    esd ratio it passes; a trial with an atom alone on its position names both
    tests, each for its own rows."""
    def reason(*rows):
        trial = MagneticTrial(
            class_index=0, representative="S0(a)", members=("1.1 S0(a)",),
            site="Fe1", irrep="S0", direction="(a)", bns_number="1.1",
            uni_number=None, msg_type=1, free_amplitudes=2,
            determinable_amplitudes=1, status="refined", rwp=0.1, gof=1.0,
            delta_bic=500.0, r_magnetic=0.1, n_moment_parameters=2,
            n_free_parameters=7, moments=rows)
        return _rank([trial], 6.0)[3]

    alone = reason(_failed_row())
    assert "MOMENT_SUPPORT_SIGMA" not in alone
    assert "no more than 9 × chi2_red × f^2" in alone and "held at zero" in alone
    single = _failed_row(label="Mn1", cosited_with=(), cosited_magnitude=None,
                         cosited_magnitude_esd=None, cosited_delta_chi2_zero=None,
                         esd=1.1)
    both = reason(_failed_row(), single)
    assert "alone on its position" in both and "MOMENT_SUPPORT_SIGMA" in both
    assert "no more than 9 × chi2_red × f^2" in both
    # no mixed position: the sentence every other solve prints
    assert ("every modulus (and every degenerate pair's quadrature sum) is at its "
            "floor or below MOMENT_SUPPORT_SIGMA of its own esd") in reason(single)


def test_the_series_hold_names_the_test_a_position_failed():
    """``SEQUENTIAL_MOMENT_HOLD`` on a mixed position names the zero-moment
    refit, for the held patterns and for one whose verdict was withheld, whose
    modulus does have an esd."""
    from types import SimpleNamespace

    from rietx.report.schemas import MomentEvidence
    from rietx.schemas.sequential import MagneticTrajectory
    from rietx.sequential import _moment_diagnostics

    def message(cosited):
        row = MomentEvidence(
            path=PAIR[0], phase="mixed", atom="Fe1", ion="Fe3+",
            approximation="dipole", magnitude=1.2, magnitude_esd=0.1,
            crystalaxis=(1.0, 0.0, 0.0), supported=False,
            cosited_with=[PAIR[1]] if cosited else [])
        entries = [SimpleNamespace(label=f"p{i}", floored=[], diagnostics=[],
                                   pattern_paths=None, moment=lambda s: row)
                   for i in range(2)]
        traj = MagneticTrajectory(
            path=PAIR[0], x_label="T", x=[1.0, 2.0], value=[1.2, 1.2],
            stderr=[None, None], supported=[False, False],
            measured=[True, False], status=["converged"] * 2,
            labels=["p0", "p1"], positions=[0, 1])
        series = SimpleNamespace(
            entries=entries, magnetic_sites=lambda: [PAIR[0]],
            magnetic_trajectory=lambda site: traj)
        (hold,) = [d for d in _moment_diagnostics(series)
                   if d.code == "SEQUENTIAL_MOMENT_HOLD"]
        return hold.message

    mixed_site = message(True)
    assert "its own esd" not in mixed_site and "has no esd" not in mixed_site
    assert "held at zero" in mixed_site
    assert "zero-moment refit gave no verdict" in mixed_site
    assert "its own esd" in message(False) and "has no esd" in message(False)


# =================== the zero-moment refit and the position's interval (#1692)

def _axis_null_fit(seed: int, *, max_iter: int | None = None):
    """axis_fe_cr's geometry at a true moment of zero (Fe +0.2, Cr −0.2 μ_B
    along a), ×1 counts, from 2.0 and 1.0 μ_B, moduli and angles free: the
    the synthetic cell B0.  The D2 intervals are off, so only the refit runs."""
    truth, start = _ortho_mixed(0.2, -0.2), _ortho_mixed(2.0, 1.0)
    ref = rx.Refinement(rx.Structure(phases=[truth]), neutron())
    y = np.asarray(ref.predict(GRID)) + 40.0
    y = y + np.random.default_rng(seed).normal(scale=np.sqrt(np.maximum(y, 1.0)))
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())
    moment = rx.Stage("moment", ["phases.*.atoms.*.moment.*"])
    if max_iter is not None:
        moment = rx.Stage("moment", ["phases.*.atoms.*.moment.dof0"],
                          max_iter=max_iter)
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]), moment])
    fitted = rx.Refinement(rx.Structure(phases=[start]), neutron())
    fitted._auto_intervals = False
    fitted.fit(data, plan=plan)
    return fitted, data


def test_a_position_with_no_moment_the_esd_ratio_supports_is_not_supported():
    """The positive arm of card 1: a seed of the synthetic B0 cell on which the
    as-built test read a moment of zero as supported (|M|/esd 5.7 on the
    workstation) and the zero-moment refit raises χ² by under 9 (2.7).  Red if
    the verdict goes back to the esd ratio."""
    ref, _ = _axis_null_fit(35091)
    row = _rows(ref)[PAIR[0]]
    assert row.cosited_magnitude / row.cosited_magnitude_esd > MOMENT_SUPPORT_SIGMA
    assert row.cosited_delta_chi2_zero < COSITED_SUPPORT_DELTA_CHI2
    assert row.supported is False
    assert not _trial(ref).supported
    (d,) = [d for d in ref.result_.diagnostics if d.code == "MOMENT_UNSUPPORTED"]
    assert set(d.where) == set(PAIR)


def test_a_fit_stopped_above_its_minimum_withholds_the_verdict():
    """Card 5: a fit cut short (one iteration) at 1.4 μ_B on a pattern with
    no moment.  The zero-moment refit lands far below it, so the verdict is
    ``None`` with a pointer, and the fit's own numbers are untouched: nothing
    here re-minimises."""
    ref, _ = _axis_null_fit(35000, max_iter=1)
    before = {p.path: p.value for p in ref.result_.parameters}
    row = _rows(ref)[PAIR[0]]
    assert row.cosited_delta_chi2_zero < -3.84, row.cosited_delta_chi2_zero
    assert row.supported is None
    assert "did not reach its minimum" in row.note and "Refit" in row.note
    assert {p.path: p.value for p in ref.result_.parameters} == before
    assert not [d for d in ref.result_.diagnostics if d.code == "MOMENT_UNSUPPORTED"]


def test_the_zero_moment_refit_pins_the_position_at_zero(weak_fe_cr):
    """The constraint is exact (Σ occ·c = 0 in the refit's own values), and
    the refit runs on a copy: the caller's history gains no node."""
    from rietx.strategy.cosited_support import _groups

    (g,) = _groups(weak_fe_cr._model)
    head = weak_fe_cr._head_id
    trial = weak_fe_cr._trial(record=False)
    trial.tie("phases.0.atoms.Cr2.moment.dof0", "phases.0.atoms.Fe1.moment.dof0",
              scale=-1.0)
    for k in (1, 2):
        trial.tie(f"phases.0.atoms.Cr2.moment.dof{k}", f"phases.0.atoms.Fe1.moment.dof{k}")
    rows = {r.path: r.value for r in trial.parameters()}
    c = [_coefficients(np.array([rows[f"phases.0.atoms.{j}.moment.dof{k}"]
                                 for k in range(3)])) for j in ("Fe1", "Cr2")]
    assert np.abs(0.5 * c[0] + 0.5 * c[1]).max() <= 1e-15
    null = weak_fe_cr._position_nulls[1][g.dof0]
    assert null.n_refits >= 2 and null.reason is None
    assert weak_fe_cr._head_id == head


def test_the_profile_base_returns_to_the_fit_at_its_own_moment(axis_fe_cr):
    """T6: at the fit's own values, the position profile's reparametrised
    model is the model that was fitted (the same χ², evaluated without a
    refit), so the interval is measured about the fit and not about another
    model.

    A refit from there may only go down, and by less than one cut.  It does go
    down here: the moment stage stops above its minimum in a flat valley of
    the free angles (0.29 in χ² on Linux x86-64), which the interval's
    ``fit_is_minimum`` and the row's note report.  Before #2511 gave a
    formula-set moment its Jacobian column the refit could not move."""
    from rietx.crystallography.magnetic.moments import _coefficients
    from rietx.strategy.cosited_support import _groups, _profile_base, _settle
    from rietx.strategy.fraction_profile import data_chi2

    ref = axis_fe_cr
    (g,) = _groups(ref._model)
    values = ref._answer["values"]
    d0 = np.array([values[f"phases.0.atoms.Fe1.moment.dof{k}"] for k in range(3)])
    d1 = np.array([values[f"phases.0.atoms.Cr2.moment.dof{k}"] for k in range(3)])
    total = 0.5 * _coefficients(d0) + 0.5 * _coefficients(d1)
    free = {r.path for r in ref.result_.parameters if r.vary}
    base, starts = _profile_base(ref, g, 0.5, 0.5, d0, total, free)
    trial = base._trial(record=False)
    trial.set_vary(["vars.rxPosM"], False)
    trial.set_values(starts[0])
    null = ref._position_nulls[1][g.dof0]
    data = simulate(_ortho_mixed(1.2, 0.8))
    fit = data_chi2(ref.result_.statistics)
    start = data_chi2(trial._evaluated(data, None, None).result_.statistics)
    assert start == pytest.approx(fit, rel=1e-9)
    chi2, _r, _n, error = _settle(trial, data, "t6", None, 0.0)
    assert error is None
    assert fit - null.cut * null.scale < chi2 <= start + 1e-6 * fit


def test_an_unsupported_position_carries_its_interval_not_its_moduli(null_fe_cr):
    """Card 2 (D2 condition 1): the position the data do not support gets a
    profile interval on |Σ occ·m| on each co-sited modulus row, from 0 (a
    bound) to where χ² has risen by the cut, in place of a profile of either
    modulus, which is not separately determined."""
    rows = {p.path: p for p in null_fe_cr.result_.parameters}
    report = _rows(null_fe_cr)
    for p in PAIR:
        iv = rows[p].interval
        assert iv is not None
        assert iv.value == pytest.approx(report[p].cosited_magnitude)
        assert iv.lower == 0.0 and iv.lower_stop == "bound"
        assert iv.upper > iv.value and iv.upper_stop == "threshold"
        assert "profile interval on |sum occ*m|" in report[p].note


@pytest.mark.slow
@pytest.mark.parametrize("tol", [0.003, 0.03])
def test_the_settle_tolerance_moves_no_position_interval(null_fe_cr, weak_fe_cr,
                                                         tol, monkeypatch):
    """``PARAMETER_INTERVAL_CHI2_TOL`` here: when a refit counts as settled.
    Three times either way moves neither the χ² the verdict is read on nor the
    interval's end by a hundredth."""
    from rietx.strategy import cosited_support

    monkeypatch.setattr(cosited_support, "PARAMETER_INTERVAL_CHI2_TOL", tol)
    for shipped, moments in ((null_fe_cr, mixed(0.0, 0.0)),
                             (weak_fe_cr, mixed(1.2, 0.8))):
        again = fit(moments, mixed(2.0, 1.0))
        (was,), (now,) = (r._position_nulls[1].values() for r in (shipped, again))
        assert now.delta == pytest.approx(was.delta, abs=0.01 * was.cut)
        assert (now.interval is None) == (was.interval is None)
        if was.interval is not None:
            assert now.interval.lower == was.interval.lower
            assert now.interval.upper == pytest.approx(was.interval.upper, rel=0.01)
    assert null_fe_cr._position_nulls[1][PAIR].interval is not None


def test_an_occupancy_tied_to_a_variable_leaves_the_position_untested():
    """Round 5, finding 1 of #1725: occ0 = x, occ1 = 1 - x with ``vars.x``
    free is the usual mixed-site constraint.  The tied occupancies are rows of
    the result with ``vary=False``, so a test on the freed rows alone let the
    group through, and the refit then traded occupancy for moment (Σ occ·c
    0.88 μ_B at the refit's end, not 0).  The group reads "not tested", with
    the occupancy named.  Red on a ``vary``-only test of the occupancy."""
    ref = rx.Refinement(rx.Structure(phases=[mixed(2.0, 1.0)]), neutron())
    ref.add_variable("x", 0.5, vary=True)
    ref.tie("phases.0.atoms.Fe1.occ", "vars.x")
    ref.tie("phases.0.atoms.Cr2.occ", expression="1 - x")
    plan = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
        rx.Stage("moment", ["phases.*.atoms.*.moment.dof0", "vars.x"])])
    ref.fit(simulate(mixed(1.2, 0.8)), plan=plan)
    (null,) = ref._position_nulls[1].values()
    assert null.chi2_zero is None and null.delta is None
    assert "occ moves in the fit" in null.reason
    assert not [d for d in ref.result_.diagnostics if d.code == "MOMENT_UNSUPPORTED"]


def test_a_modulus_tied_to_the_other_is_said_tied_not_unrefined(weak_fe_cr):
    """Round 5, finding 1, second half: a second modulus tied to the first is
    a row with ``vary=False``; the reason says it is tied, not "was not
    refined", which is untrue."""
    from rietx.strategy.cosited_support import _groups, _not_pinnable

    (g,) = _groups(weak_fe_cr._model)
    paths = [f"phases.0.atoms.{k}.moment.dof0" for k in ("Fe1", "Cr2")]
    values = {"phases.0.atoms.Fe1.occ": 0.5, "phases.0.atoms.Cr2.occ": 0.5, **{p: 1.0 for p in paths}}
    assert "tied" in _not_pinnable(g, {paths[0]}, set(paths), values)
    assert "was not refined" in _not_pinnable(g, {paths[0]}, {paths[0]}, values)


def test_the_profile_holds_the_directions_the_fit_held(weak_fe_cr, axis_fe_cr):
    """Round 5, finding 2 of #1725: the |M| profile's model is the fitted one.
    A fit that freed only the moduli (``PLAN``) leaves the direction angles
    and the first atom's angle DOFs held in the profile; a fit that freed the
    angles frees them there.  Red on a profile that frees every DOF."""
    from rietx.strategy.cosited_support import _P, _T, _U, _groups, _profile_base

    def refinable(ref):
        (g,) = _groups(ref._model)
        values = ref._answer["values"]
        d0 = np.array([values[f"phases.0.atoms.Fe1.moment.dof{k}"] for k in range(g.n)])
        d1 = np.array([values[f"phases.0.atoms.Cr2.moment.dof{k}"] for k in range(g.n)])
        total = 0.5 * _coefficients(d0) + 0.5 * _coefficients(d1)
        free = {r.path for r in ref.result_.parameters if r.vary}
        base, starts = _profile_base(ref, g, 0.5, 0.5, d0, total, free)
        vary = {r.path: r.vary for r in base.parameters()}
        return g, vary, starts

    g, vary, starts = refinable(weak_fe_cr)
    for name in (_T, _P, f"{_U}1", f"{_U}2"):
        assert vary[f"vars.{name}"] is False, name
    assert vary[f"vars.{_U}0"] is True
    assert all(start[f"vars.{_P}"] == starts[0][f"vars.{_P}"] for start in starts)
    g, vary, _ = refinable(axis_fe_cr)
    for name in (_T, _P, f"{_U}0", f"{_U}1", f"{_U}2"):
        assert vary[f"vars.{name}"] is True, name


# ================== a series that declines its intervals (#1075)

def _series_kw():
    """Three patterns on one Fe³⁺/Cr³⁺ position, the last with no moment."""
    def pattern(m1, m2, seed):
        ref = rx.Refinement(rx.Structure(phases=[_ortho_mixed(m1, m2)]), neutron())
        y = np.asarray(ref.predict(GRID)) + 40.0
        y = y + np.random.default_rng(seed).normal(scale=np.sqrt(np.maximum(y, 1.0)))
        return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())

    return dict(
        patterns=[pattern(1.2, 0.8, SEED), pattern(0.8, 0.5, SEED + 1),
                  pattern(0.2, -0.2, 35091)],
        structure=rx.Structure(phases=[_ortho_mixed(2.0, 1.0)]), instrument=neutron(),
        plan=rx.RefinementPlan(stages=[
            rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
            rx.Stage("moment", ["phases.*.atoms.*.moment.*"])]))


def assert_only_intervals_differ(on, off):
    """Two runs of one series, equal but for each interval and the text about it."""
    def stripped(node, key=""):
        if isinstance(node, dict):
            own = {k: stripped(v, k) for k, v in node.items() if k != "created_utc"}
            if "interval" in own:
                own["interval"] = None
            if own.get("code") in ("MOMENT_ANGLE_STATIONARY", "MOMENT_ANGLE_FLAT_ROTATION"):
                own["message"] = own["suggestion"] = None
            if "cosited_delta_chi2_zero" in own:
                own["note"] = None
            return own
        return [stripped(v) for v in node] if isinstance(node, list) else node

    assert stripped(on.model_dump(mode="json")) == stripped(off.model_dump(mode="json"))
    chains = [c for c in (off, off.backward) if c is not None]
    assert len(chains) == (2 if on.backward is not None else 1)
    entries = [e for c in chains for e in c.entries]
    assert all(p.interval is None for e in entries for p in e.parameters)
    for e in entries:
        (d,) = [d for d in e.diagnostics if d.code == "MOMENT_ANGLE_STATIONARY"]
        assert "moment_intervals=False skipped the profile interval" in d.message
        assert "assumes the angles sit on the direction" in d.message
    # and the other run did compute them, on every pattern
    assert all(any(p.interval is not None for p in e.parameters)
               for c in (on, on.backward) if c is not None for e in c.entries)


def test_a_declined_series_quotes_the_positions_moment_and_runs_no_profile(monkeypatch):
    """``moment_intervals=False`` on a shared position (#1075, points 2, 3 and
    5).  No profile runs, the zero-moment refits and their verdicts stay, and
    each finding still quotes the position's moment, says that it has no
    interval and names no modulus to profile."""
    from rietx.strategy import cosited_support, parameter_interval

    def refused(*args, **kw):
        raise AssertionError("a profile ran")

    monkeypatch.setattr(cosited_support, "_position_profile", refused)
    monkeypatch.setattr(parameter_interval, "profile_interval", refused)
    series = rx.refine_sequential(**_series_kw(), moment_intervals=False)
    assert [e.moment(PAIR[0]).supported for e in series.entries] == [True, True, False]
    for e in series.entries:
        assert all(p.interval is None for p in e.parameters)
        assert e.moment(PAIR[0]).cosited_delta_chi2_zero is not None
        (d,) = [d for d in e.diagnostics if d.code == "MOMENT_ANGLE_STATIONARY"]
        assert f"{PAIR[0]} and {PAIR[1]} share one position, whose moment" in d.message
        assert "neither modulus is separately determined" in d.message
        assert "This moment has no profile interval." in d.message
        assert (f"skipped the profile interval of the moment that {PAIR[0]} and "
                f"{PAIR[1]} share." in d.message)
        # the pointer to the verb names the angles alone
        pointed = d.message.split("No profile interval was computed for ")[1].split(". On")[0]
        assert not set(PAIR) & set(pointed.split(", "))


@pytest.mark.slow
@pytest.mark.parametrize("direction", ["forward", "both"])
def test_a_shared_position_series_without_its_intervals_moves_no_number(direction):
    """The second simulated series of #1075, against the run with the intervals."""
    on, off = (rx.refine_sequential(**_series_kw(), direction=direction,
                                    moment_intervals=flag) for flag in (True, False))
    assert_only_intervals_differ(on, off)
