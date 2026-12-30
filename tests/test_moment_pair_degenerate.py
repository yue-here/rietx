"""Q5: a powder-degenerate moment pair folds into one quadrature number.

Synthetic construction (not from ``isotropy.analyse``, whose own
``determinable_amplitudes`` is measured *per site* in this codebase, see the
report's note on this test's scope): two Mn atoms **coincident** in position
(same phase for every reflection) with their moments fixed along orthogonal
crystal axes and only the modulus DOF freed on each.  The powder-averaged
magnetic intensity of a fixed vector moment depends on |M|^2 alone regardless
of its direction, so M = m1*x + m2*y gives |M|^2 = m1^2 + m2^2 exactly (an
orthogonal sum, Pythagorean) with no cross term -- the quadrature invariant
Q5's formula assumes, engineered rather than found, because a real two-site
isotropy candidate with this exact shape was not located in the time
available (flagged in the report).

Since issue #1692 two atoms on one position are a *co-sited* group, read by
the moment per position |Σ occ·m| and never quadrature-paired: the fit test
below now reads that number, which for these orthogonal moments at full
occupancy is the same √(m1² + m2²).  The quadrature fold itself, for distinct
sites, is held by the arithmetic tests after it.  The orthogonal moments make
the degenerate valley a circle, on which the quadrature fold is right from any
start, so that test cannot fail on the fold; the collinear pair, whose valley is
a straight line, is the negative arm.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.report.magnetic import _pair_degenerate_moments, moment_pair_diagnostics
from rietx.report.schemas import MomentEvidence
from rietx.schemas.common import Parameter
from rietx.schemas.results import CorrelationPair
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Moment, Phase

LAMBDA_CW = 2.4
GRID = np.arange(8.0, 130.0, 0.05)
TRUE_M1, TRUE_M2 = 2.0, 1.5
TRUE_QUADRATURE = math.sqrt(TRUE_M1 ** 2 + TRUE_M2 ** 2)


def _cell(a, b, c):
    return Cell(a=Parameter(value=a), b=Parameter(value=b), c=Parameter(value=c),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))


def degenerate_pair_phase(m1: float, m2: float) -> Phase:
    """Two coincident Mn atoms, moments along orthogonal axes."""
    return Phase(
        name="pair", space_group="P 1", cell=_cell(5.0, 5.0, 5.0),
        atoms=[Atom(label="Mn1", species="Mn", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.5),
                    biso=Parameter(value=0.4),
                    moment=Moment.from_values((m1, 0.0, 0.0), "Mn3+")),
               Atom(label="Mn2", species="Mn", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.5),
                    biso=Parameter(value=0.4),
                    moment=Moment.from_values((0.0, m2, 0.0), "Mn3+")),
               Atom(label="O1", species="O", x=Parameter(value=0.5),
                    y=Parameter(value=0.5), z=Parameter(value=0.5),
                    biso=Parameter(value=0.6))],
        magnetic_symmetry=MagneticSymmetry(operations=["x,y,z,+1"]))


def neutron():
    return rx.Instrument.constant_wavelength_neutron(LAMBDA_CW, fwhm_deg=0.35)


def simulate(phase, instrument, *, background=40.0, seed=20260909):
    ref = rx.Refinement(rx.Structure(phases=[phase]), instrument)
    y = np.asarray(ref.predict(GRID)) + background
    rng = np.random.default_rng(seed)
    y = y + rng.normal(scale=np.sqrt(np.maximum(y, 1.0)))
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())


PLAN = rx.RefinementPlan(stages=[
    rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
    # only the modulus DOFs -- the two fixed, orthogonal directions stay held
    rx.Stage("moment", ["phases.*.atoms.*.moment.dof0"])])


@pytest.fixture(scope="module")
def degenerate_pattern():
    truth = degenerate_pair_phase(TRUE_M1, TRUE_M2)
    return simulate(truth, neutron())


def _fit_from(m1_start, m2_start, data):
    structure = rx.Structure(phases=[degenerate_pair_phase(m1_start, m2_start)])
    ref = rx.Refinement(structure, neutron())
    ref.fit(data, plan=PLAN)
    return ref, ref.result_


def single_moment_phase(m: float) -> Phase:
    """The pair's two sites as one at occupancy 2: the nuclear part is the
    pair's, and the magnetic amplitude is 2m, so the powder sees exactly the
    pair's pattern at m = √(m1² + m2²)/2 and 2·σ(m) is the sum's own esd."""
    phase = degenerate_pair_phase(m, 0.0)
    phase.atoms[0].occ.value = 2.0
    del phase.atoms[1]
    return phase


@pytest.mark.slow
def test_two_starting_splits_report_the_same_moment_per_position(degenerate_pattern):
    """A 50/50-ish split and a lopsided split of the same total: both must
    converge to (near enough) the true total modulus and both must report
    the *same* moment per position within 1 sigma, even though m1 and m2
    themselves may differ between the two runs (the flat direction).  The
    atoms share one position, so the number is the co-sited group's
    |Σ occ·m| (issue #1692) and no quadrature pair is formed.

    Since WP-2219 neither modulus has an esd (they lie on a discarded
    direction), and since WP-2230 the position keeps one through the fit's
    live covariance, within 10 % of the esd a fit of one site carrying the
    sum gives."""
    ref_a, result_a = _fit_from(1.75, 1.75, degenerate_pattern)
    ref_b, result_b = _fit_from(2.4, 0.3, degenerate_pattern)

    for ref, result, tag in ((ref_a, result_a, "a"), (ref_b, result_b, "b")):
        assert result.status == "converged", (tag, result.status)
        assert result.identifiability is not None, tag
        pair_key = frozenset(["phases.0.atoms.Mn1.moment.dof0",
                              "phases.0.atoms.Mn2.moment.dof0"])
        # neither modulus has an esd, so the result quotes no ρ for the pair (#1075)
        assert result.identifiability.correlation.rho(*sorted(pair_key)) is None, tag

    from rietx.params.vector import ParameterTable
    from rietx.report.magnetic import analyse_moments

    def quadrature_of(ref, result):
        table = ParameterTable(ref.structure, ref.instrument)
        values = table.decode(table.x0())
        rows = analyse_moments(
            ref._model, values, ref.structure,
            esd={p.path: p.stderr for p in result.parameters
                if p.stderr is not None},
            correlations=result.identifiability.top_correlations,
            covariance=ref._answer_covariance)
        assert not any(r.paired_with for r in rows), rows
        grouped = [r for r in rows if r.cosited_with]
        assert len(grouped) == 2, rows
        return grouped[0]

    row_a = quadrature_of(ref_a, result_a)
    row_b = quadrature_of(ref_b, result_b)

    assert row_a.cosited_magnitude is not None and row_a.cosited_magnitude_esd
    assert row_b.cosited_magnitude is not None and row_b.cosited_magnitude_esd
    assert row_a.cosited_magnitude == pytest.approx(TRUE_QUADRATURE, abs=0.3)
    combined_sigma = math.sqrt(row_a.cosited_magnitude_esd ** 2
                               + row_b.cosited_magnitude_esd ** 2)
    assert abs(row_a.cosited_magnitude - row_b.cosited_magnitude) <= combined_sigma, (
        row_a.cosited_magnitude, row_a.cosited_magnitude_esd,
        row_b.cosited_magnitude, row_b.cosited_magnitude_esd)

    # each modulus on its own has none, as WP-2219 rules for a column
    for result in (result_a, result_b):
        rows = {p.path: p for p in result.parameters}
        for path in pair_key:
            assert rows[path].stderr is None, path
    # the report folds the pair through the same live covariance
    grouped = [r for r in ref_a.report().magnetic if r.cosited_with]
    assert len(grouped) == 2
    assert grouped[0].cosited_magnitude_esd == pytest.approx(row_a.cosited_magnitude_esd)

    one = rx.Refinement(rx.Structure(phases=[single_moment_phase(2.0)]), neutron())
    one.fit(degenerate_pattern, plan=PLAN)
    alone = one.result_.parameter("phases.0.atoms.Mn1.moment.dof0")
    assert 2 * abs(alone.value) == pytest.approx(row_a.cosited_magnitude,
                                                 abs=2 * alone.stderr)
    for row in (row_a, row_b):
        assert row.cosited_magnitude_esd == pytest.approx(2 * alone.stderr, rel=0.1)


def collinear_pair_phase(m1: float, m2: float) -> Phase:
    """The pair above with both moments along x: a straight valley, not a circle."""
    phase = degenerate_pair_phase(m1, 0.0)
    phase.atoms[1].moment = Moment.from_values((m2, 0.0, 0.0), "Mn3+")
    return phase


COLLINEAR_M1, COLLINEAR_M2 = 2.5, 1.0


@pytest.fixture(scope="module")
def collinear_pattern():
    return simulate(collinear_pair_phase(COLLINEAR_M1, COLLINEAR_M2), neutron(), seed=1)


def test_a_collinear_cosited_pair_from_equal_starts_is_never_quadrature_paired(
        collinear_pattern):
    """The negative arm the orthogonal test above cannot give (found in the
    review of WP-2230, #1736).  With both moments along x the powder
    determines m1 + m2, so the degenerate valley is the straight line
    m1 + m2 = const.  Started at equal moduli (``solve_magnetic``'s seed,
    ``SOLVE_SEED_MU_B``) the fit stops at m1 = m2, the one point where
    √(m1² + m2²) has the gradient (1, 1)/√2 the data determine, so the pair
    fold's first-order estimable test passes and, without the per-position
    reading (#1692), the pair was reported as a "quadrature sum" of
    (m1 + m2)/√2: 2.479 ± 0.006 here, while the same data started at 2.6/1.0
    formed no pair.  Read per position, both starts give |Σ occ·m| with its
    esd, and the truth, 3.5, lies inside it (3.505 ± 0.009 from both starts,
    macOS arm64)."""
    from rietx.strategy.magnetic import SOLVE_SEED_MU_B

    found = []
    for start in ((SOLVE_SEED_MU_B, SOLVE_SEED_MU_B), (2.6, 1.0)):
        structure = rx.Structure(phases=[collinear_pair_phase(*start)])
        ref = rx.Refinement(structure, neutron())
        ref.fit(collinear_pattern, plan=PLAN)
        assert ref.result_.status == "converged", (start, ref.result_.status)
        rows = ref.report().magnetic
        paired = [(r.atom, r.paired_magnitude, r.paired_magnitude_esd)
                  for r in rows if r.paired_with]
        assert not paired, (start, paired)
        grouped = [r for r in rows if r.cosited_with]
        assert len(grouped) == 2, (start, rows)
        row = grouped[0]
        assert row.cosited_magnitude is not None and row.cosited_magnitude_esd
        assert abs(row.cosited_magnitude - (COLLINEAR_M1 + COLLINEAR_M2)) <= (
            row.cosited_magnitude_esd), (start, row.cosited_magnitude,
                                         row.cosited_magnitude_esd)
        found.append(row)

    equal, lopsided = found
    combined_sigma = math.hypot(equal.cosited_magnitude_esd,
                                lopsided.cosited_magnitude_esd)
    assert abs(equal.cosited_magnitude - lopsided.cosited_magnitude) <= combined_sigma


def cube_pair_phase(m1: float, m2: float, name="pair") -> Phase:
    """Two *distinct* Mn sites on a cube, moments along x and y.  (h, k, l) and
    (−h, k, l) share a line, so the cross term cancels and the powder measures
    m1² + m2² alone: the exact pair of the quadrature fold, not co-sited."""
    phase = degenerate_pair_phase(m1, m2)
    phase.atoms[0].z.value, phase.atoms[1].z.value = 0.0, 0.5
    phase.name = name
    return phase


def test_a_distinct_pair_with_no_esd_is_found_from_the_covariance():
    """#1075: the result quotes no ρ for two moduli the solve could not separate,
    and the report still folds them, through the live covariance.  Without it
    (a result read back from its file) nothing is folded, as before."""
    from rietx.params.vector import ParameterTable
    from rietx.report.magnetic import analyse_moments

    data = simulate(cube_pair_phase(TRUE_M1, TRUE_M2), neutron())
    ref = rx.Refinement(rx.Structure(phases=[cube_pair_phase(1.75, 1.75)]), neutron())
    result = ref.fit(data, plan=PLAN)
    a, b = (f"phases.0.atoms.{x}.moment.dof0" for x in ("Mn1", "Mn2"))
    assert result.parameter(a).stderr is None is result.parameter(b).stderr
    assert result.identifiability.correlation.rho(a, b) is None
    assert not any({c.path_a, c.path_b} & {a, b}
                   for c in result.identifiability.top_correlations)

    rows = [r for r in ref.report().magnetic if r.paired_with]
    assert [r.path for r in rows] == [a, b]
    assert rows[0].paired_magnitude == pytest.approx(
        TRUE_QUADRATURE, abs=3 * rows[0].paired_magnitude_esd)
    # the note quotes no ρ the result withholds
    assert "have no esd of their own" in rows[0].note and "rho=" not in rows[0].note

    table = ParameterTable(ref.structure, ref.instrument)
    bare = analyse_moments(ref._model, table.decode(table.x0()), ref.structure,
                           correlations=result.identifiability.top_correlations)
    assert len(bare) == 2 and not any(r.paired_with for r in bare)


def test_a_carried_phases_moment_is_no_evidence_for_the_class_under_test():
    """Two phases of one compound with tied scales: the powder measures only
    the two moduli's quadrature sum.  The report says so; ``solve_magnetic``'s
    rows for one phase must not, since that pair would support its class
    (``MomentRow.pair_supported``) on the other phase's moment."""
    from rietx.strategy.magnetic import _moment_rows

    def one(m, name):
        phase = cube_pair_phase(m, m, name)
        return phase.model_copy(update={"atoms": phase.atoms[:1]})

    data = simulate(one(3.0, "a"), neutron())
    ref = rx.Refinement(rx.Structure(phases=[one(2.0, "a"), one(2.0, "b")]), neutron())
    ref.tie("phases.1.scale", "phases.0.scale")
    result = ref.fit(data, plan=PLAN)
    paths = [f"phases.{i}.atoms.Mn1.moment.dof0" for i in (0, 1)]
    assert all(result.parameter(p).stderr is None for p in paths)
    assert [r.paired_with for r in ref.report().magnetic] == [[paths[1]], [paths[0]]]
    rows, _n, pairs = _moment_rows(ref, result, ref.fitted_structure, 0)
    assert [r.paired_with for r in rows] == [()] and pairs == ()
    assert not rows[0].pair_supported


def test_a_pair_with_one_esd_says_which_modulus_has_none(monkeypatch):
    """The note never says that a modulus with an esd has none."""
    from rietx.report import magnetic

    monkeypatch.setattr(magnetic, "_estimable_pair_esd", lambda *a: 0.1)
    rows = [MomentEvidence(atom=x, phase="p", ion="Mn3+", magnitude=2.0,
                           magnitude_esd=s, crystalaxis=[2.0, 0.0, 0.0],
                           free_directions=["m"], supported=None,
                           approximation="dipole", path=p)
            for x, p, s in (("Mn1", "a", 0.5), ("Mn2", "b", None))]
    out = _pair_degenerate_moments(
        rows, [CorrelationPair(path_a="a", path_b="b", rho=-0.99)],
        {"a": 2.0, "b": 2.0}, covariance=())
    for row in out:
        assert "b has no esd of its own" in row.note
        assert "have no esd of their own" not in row.note and "rho=" not in row.note


def test_pair_degenerate_moments_quadrature_and_esd_are_correct():
    """Direct check of the arithmetic against hand computation: with a known
    rho, sqrt(m_a^2+m_b^2) and its covariance-propagated esd match a
    from-scratch formula."""
    a = MomentEvidence(phase="p", atom="Mn1", ion="Mn3+",
                       path="phases.0.atoms.Mn1.moment.dof0",
                       magnitude=3.0, magnitude_esd=0.2,
                       crystalaxis=[3.0, 0.0, 0.0], approximation="MHO3")
    b = MomentEvidence(phase="p", atom="Mn2", ion="Mn3+",
                       path="phases.0.atoms.Mn2.moment.dof0",
                       magnitude=4.0, magnitude_esd=0.3,
                       crystalaxis=[0.0, 4.0, 0.0], approximation="MHO3")
    rho = 0.97
    corr = [CorrelationPair(path_a=a.path, path_b=b.path, rho=rho)]

    out = _pair_degenerate_moments([a, b], corr, {a.path: 3.0, b.path: 4.0})
    ra, rb = out
    m = math.sqrt(3.0 ** 2 + 4.0 ** 2)
    cov_ab = rho * 0.2 * 0.3
    var = ((3.0 / m) ** 2 * 0.2 ** 2 + (4.0 / m) ** 2 * 0.3 ** 2
          + 2.0 * (3.0 / m) * (4.0 / m) * cov_ab)
    esd = math.sqrt(var)

    assert ra.paired_with == [b.path]
    assert rb.paired_with == [a.path]
    assert ra.paired_magnitude == pytest.approx(m)
    assert rb.paired_magnitude == pytest.approx(m)
    assert ra.paired_magnitude_esd == pytest.approx(esd)
    assert rb.paired_magnitude_esd == pytest.approx(esd)
    assert "not separately determined" in ra.note
    assert "MOMENT_PAIR_DEGENERATE" in ra.note

    diags = moment_pair_diagnostics(out)
    assert len(diags) == 1
    assert diags[0].code == "MOMENT_PAIR_DEGENERATE"
    assert diags[0].value == pytest.approx(m)
    assert set(diags[0].where) == {a.path, b.path}
    # the per-site figure is stated as a condition, in the notes and the message
    if_equal = (f"If the two were equal each would be {m / math.sqrt(2.0):.3f} "
                f"+/- {esd / math.sqrt(2.0):.3f}, the number to compare with a "
                f"refinement that ties them; the data do not say that they are "
                f"equal.")
    for text in (ra.note, rb.note, diags[0].message):
        assert text.endswith(if_equal), text


@pytest.mark.parametrize("d_b, rho", [(2.0, -0.999), (-2.0, 0.999)])
def test_the_paired_esd_uses_the_signed_moduli(d_b, rho):
    """gᵀCg at g = d/m, signs included — the antiparallel case is the one that bites.

    Review of #433, finding 4.  Two sites stated **antiparallel**
    (d_a = +2, d_b = −2) have their powder-degenerate direction along (1, 1),
    so ρ of the signed columns → +1 and the cross term −σ² cancels the
    diagonal: the quadrature sum is well determined.  Built from |dof0| the
    cross term flipped sign and the esd came out √2·σ = 0.1414 against a
    linearised truth of 0.0032.  The parallel case (ρ → −1) agreed either
    way, which is why the arithmetic test above never saw it.
    """
    sigma = 0.1
    a = MomentEvidence(phase="p", atom="Mn1", ion="Mn3+", path="a.dof0",
                       magnitude=2.0, magnitude_esd=sigma,
                       crystalaxis=[2.0, 0.0, 0.0], approximation="MHO3")
    b = MomentEvidence(phase="p", atom="Mn2", ion="Mn3+", path="b.dof0",
                       magnitude=abs(d_b), magnitude_esd=sigma,
                       crystalaxis=[0.0, abs(d_b), 0.0], approximation="MHO3")
    corr = [CorrelationPair(path_a="a.dof0", path_b="b.dof0", rho=rho)]
    out = _pair_degenerate_moments([a, b], corr, {"a.dof0": 2.0, "b.dof0": d_b})

    d = np.array([2.0, d_b])
    m = float(np.hypot(*d))
    g = d / m
    cov = sigma ** 2 * np.array([[1.0, rho], [rho, 1.0]])
    truth = math.sqrt(float(g @ cov @ g))
    assert out[0].paired_magnitude == pytest.approx(m)
    assert out[0].paired_magnitude_esd == pytest.approx(truth, rel=1e-12)
    assert out[0].paired_magnitude_esd < 0.01


def test_below_the_rho_bar_nothing_is_paired():
    a = MomentEvidence(phase="p", atom="Mn1", ion="Mn3+", path="a.dof0",
                       magnitude=3.0, magnitude_esd=0.2,
                       crystalaxis=[3.0, 0.0, 0.0], approximation="MHO3")
    b = MomentEvidence(phase="p", atom="Mn2", ion="Mn3+", path="b.dof0",
                       magnitude=4.0, magnitude_esd=0.3,
                       crystalaxis=[0.0, 4.0, 0.0], approximation="MHO3")
    corr = [CorrelationPair(path_a="a.dof0", path_b="b.dof0", rho=0.5)]
    out = _pair_degenerate_moments([a, b], corr, {"a.dof0": 3.0, "b.dof0": 4.0})
    assert out[0].paired_with == [] and out[1].paired_with == []
    assert not moment_pair_diagnostics(out)


def test_no_correlations_leaves_rows_unpaired():
    from rietx.report.magnetic import analyse_moments
    # analyse_moments itself, with correlations=None (the default) and no
    # compiled model, must not call the pairing step at all -- the honest
    # empty-for-cause state, unaffected by Q5
    assert analyse_moments(None, {}) == []
