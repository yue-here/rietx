"""WP-1535 — a direction the covariance discards must not read as measured.

``pinv`` drops an eigenvalue under ``PINV_RCOND × λmax`` and the direction comes
back at zero variance, so a combination of columns the data cannot move reports
the variance of what it *could* move.  A pair of such columns is already a
``FLAT_DIRECTION``; a combination of three has no pairwise ρ to show for it.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import Refinement
from rietx.joint import JointRefinement
from rietx.optimize.statistics import discarded_directions
from rietx.refine import _REVISABLE_CODES, _guard_diagnostics
from rietx.strategy.staged import (
    GuardFinding,
    GuardReport,
    RefinementPlan,
    Stage,
    _correlation_findings,
    check_discarded_directions,
)
from tests.test_refine_synthetic import perturbed_models, synthesize

pytestmark = pytest.mark.xdist_group("discarded-direction")


def _jac(n=400, seed=0):
    rng = np.random.default_rng(seed)
    return rng.standard_normal((n, 5))


def test_independent_columns_discard_nothing():
    n, touched = discarded_directions(_jac())
    assert n == 0 and len(touched) == 0


def test_a_sum_of_two_columns_is_a_combination_no_pair_shows():
    """c = a + b exactly: pairwise |ρ| is 0.71, the direction is not measured."""
    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1]
    jj = j.T @ j
    rho = jj / np.sqrt(np.outer(np.diag(jj), np.diag(jj)))
    assert np.abs(rho[np.triu_indices(5, 1)]).max() < 0.9  # no FLAT_DIRECTION
    n, touched = discarded_directions(j)
    assert n == 1
    assert list(touched) == [0, 1, 4]


def test_a_column_the_direction_barely_loads_on_is_not_touched():
    """The bar is the reported variance: a 1e-9 loading adds ~1e-18/cut, far
    under what the kept directions say, so column 3 is not named."""
    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1] + 1e-9 * j[:, 3]
    n, touched = discarded_directions(j)
    assert n == 1
    assert list(touched) == [0, 1, 4]


def test_the_touched_set_does_not_depend_on_a_columns_units():
    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1]
    k = j * np.array([1.0, 1e6, 1.0, 1e-4, 1.0])
    assert list(discarded_directions(k)[1]) == [0, 1, 4]


def test_a_dead_column_is_not_this_findings_business():
    j = _jac()
    j[:, 2] = 0.0
    assert discarded_directions(j)[0] == 0


def test_a_pair_flat_direction_already_reported_adds_no_row():
    j = _jac()
    j[:, 4] = j[:, 0]
    free = [f"p{i}" for i in range(5)]
    flat = [GuardFinding.flat_direction("p0", "p4", 1.0)]
    assert check_discarded_directions(j, free, flat) == []
    (row,) = check_discarded_directions(j, free, [])
    assert row.code == "COVARIANCE_DIRECTION_DISCARDED"
    assert set(row.paths) == {"p0", "p4"}


def test_three_that_share_a_direction_are_reported_beside_a_flat_group():
    """Only this code says that none of the three has an esd (WP-1460)."""
    j = _jac()
    j[:, 3] = j[:, 0]
    j[:, 4] = j[:, 0]
    free = [f"p{i}" for i in range(5)]
    corr = np.eye(5)
    corr[np.ix_([0, 3, 4], [0, 3, 4])] = 1.0
    _, flat = _correlation_findings(corr, free, 0.98)
    assert [f.paths for f in flat] == [("p0", "p3", "p4")]
    (row,) = check_discarded_directions(j, free, flat)
    assert set(row.paths) == {"p0", "p3", "p4"}


def test_the_row_names_its_paths_and_the_diagnostic_carries_them():
    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1]
    free = [f"phases.0.q{i}" for i in range(5)]
    findings = check_discarded_directions(j, free, [])
    assert [f.paths for f in findings] == [("phases.0.q0", "phases.0.q1",
                                            "phases.0.q4")]
    diags = _guard_diagnostics(GuardReport(discarded_directions=findings))
    (d,) = [d for d in diags if d.code == "COVARIANCE_DIRECTION_DISCARDED"]
    assert d.where == ["phases.0.q0", "phases.0.q1", "phases.0.q4"]
    assert d.level == "warning"


def test_the_code_is_retaken_on_the_answer_stage_not_accumulated():
    """An earlier stage's cut is not the matrix the result's esds came from, and
    an unkeyed code is appended once per stage."""
    assert "COVARIANCE_DIRECTION_DISCARDED" in _REVISABLE_CODES


# ------------------------------------------------------------ WP-2219 -----
# A parameter a discarded direction touches reports no esd, in every runner.

def _three_way_zero(mode: str, *, split: bool = True):
    """``zero_shift = za + zb + zc``, all three free: two exact directions, and
    pairwise |ρ| = 0.5, so no ``FLAT_DIRECTION`` covers them.  ``split=False``
    frees the zero shift itself instead, the fit on the combination alone."""
    structure, ins = perturbed_models()
    ref = Refinement(structure, ins)
    if split:
        for name in ("za", "zb", "zc"):
            ref.add_variable(name, 0.0, vary=True)
        ref.tie("instrument.zero_shift",
                {"vars.za": 1.0, "vars.zb": 1.0, "vars.zc": 1.0})
    plan = RefinementPlan(stages=[
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*",
                                         "vars.*" if split else "instrument.zero_shift"]),
        Stage(name="cell", turn_on=["phases.*.cell.*", "instrument.profile.w"]),
    ])
    return ref.fit(synthesize(), plan=plan, mode=mode)


@pytest.mark.parametrize("mode", ["rietveld", "pawley"])
def test_a_combination_the_data_cannot_see_has_no_esd(mode):
    """The three variables report no esd; the cell beside them keeps its own.
    A Pawley solve's intensity block is in the matrix the guard reads, so its
    finding is named too."""
    result = _three_way_zero(mode)
    rows = {p.path: p for p in result.parameters}
    for path in ("vars.za", "vars.zb", "vars.zc"):
        assert rows[path].stderr is None, path
    assert rows["phases.0.cell.a"].stderr > 0.0
    (d,) = [d for d in result.diagnostics if d.code == "COVARIANCE_DIRECTION_DISCARDED"]
    assert set(d.where) == {"vars.za", "vars.zb", "vars.zc"}
    assert "no esd" in d.message
    # no ρ between them either (WP-1990), and the flat direction is still named
    corr = result.identifiability.correlation
    assert corr.rho("vars.za", "vars.zb") is None is corr.rho("vars.zb", "vars.zc")
    assert corr.rho("vars.za", "phases.0.cell.a") is None
    assert corr.rho("phases.0.cell.a", "instrument.profile.w") is not None
    assert "FLAT_DIRECTION" in {d.code for d in result.diagnostics}


@pytest.mark.parametrize("mode", ["rietveld", "pawley"])
def test_the_sum_the_data_determine_keeps_its_esd(mode):
    """WP-2230: ``zero_shift = za + zb + zc`` is estimable although no term
    is (Searle 1971, p. 169), so the tie reports the sum's esd, and it is the
    esd a fit freeing the zero shift alone gives (measured 1.0002×, both modes,
    macOS arm64; the acceptance bar is 10 %)."""
    split = {p.path: p for p in _three_way_zero(mode).parameters}
    alone = {p.path: p for p in _three_way_zero(mode, split=False).parameters}
    esd = split["instrument.zero_shift"].stderr
    assert esd is not None
    assert esd == pytest.approx(alone["instrument.zero_shift"].stderr, rel=0.1)
    assert split["instrument.zero_shift"].value == pytest.approx(
        alone["instrument.zero_shift"].value, abs=esd)


def test_the_estimability_test_is_the_touched_test_on_a_unit_vector():
    """For c = eᵢ the function test and the column test are one test, so no
    column the solve marked comes back, and a sum of the degenerate columns
    is estimable where one of them is not."""
    from rietx.optimize.least_squares import _guarded_covariance
    from rietx.optimize.statistics import estimable

    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1]
    r = np.random.default_rng(1).standard_normal(400)
    stderr, corr, _, _, (_, touched), sub = _guarded_covariance(j, r, 5, 400)
    assert list(touched) == [0, 1, 4]
    assert np.isinf(stderr[touched]).all() and np.isfinite(sub.stderr).all()
    cov = corr * np.outer(sub.stderr, sub.stderr)
    assert list(np.flatnonzero(~estimable(np.eye(5), cov, sub.lost))) == [0, 1, 4]
    # J·(1, 1, 0, 0, −1) = 0: that direction is not estimable, and a
    # function orthogonal to it is, a touched column among its terms or not
    combos = np.array([[1.0, 1.0, 0.0, 0.0, -1.0],
                       [1.0, 0.0, 0.0, 0.0, 1.0],
                       [1.0, -1.0, 0.0, 2.0, 0.0],
                       [1.0, 1.0, 0.0, 0.0, 1.0]])
    assert list(estimable(combos, cov, sub.lost)) == [False, True, True, False]


def test_the_basis_does_not_depend_on_a_columns_units():
    """‖Bᵀc‖² is a variance, so a column rescaled by k scales its row of B by
    1/k and leaves every function's lost variance where it was."""
    j = _jac()
    j[:, 4] = j[:, 0] + j[:, 1]
    k = np.array([1.0, 1e6, 1.0, 1e-4, 1.0])
    c = np.array([1.0, 1.0, 0.3, 0.0, -1.0])
    _, _, b = discarded_directions(j, basis=True)
    _, _, bk = discarded_directions(j * k, basis=True)
    # θ' = θ/k, so the same function has the gradient c·k in the new units
    assert np.linalg.norm(c @ b) == pytest.approx(np.linalg.norm((c * k) @ bk),
                                                  rel=1e-6)


def test_a_joint_fits_basis_is_the_dense_one():
    """The blocked Schur form discards the dense subspace, so the same
    function loses the same variance."""
    from rietx.optimize.blocked import BlockJacobian

    rng = np.random.default_rng(3)
    a, b = rng.standard_normal((300, 3)), rng.standard_normal((300, 3))
    a[:, 2] = a[:, 0] + a[:, 1]
    bj = BlockJacobian([a, b], [np.array([0, 1, 2]), np.array([0, 3, 4])],
                       [300, 300], [0, 0], 5)
    n_b, t_b, basis_b = discarded_directions(bj, basis=True)
    n_d, t_d, basis_d = discarded_directions(bj.toarray(), basis=True)
    assert (n_b, list(t_b)) == (n_d, list(t_d))
    assert np.allclose(basis_b @ basis_b.T, basis_d @ basis_d.T, atol=1e-6 * np.abs(
        basis_d @ basis_d.T).max())


def test_a_cell_tied_to_a_sum_keeps_its_volume_and_bonds():
    """WP-2230 in geometry: ``a = ca + cb + cc`` on cubic LaB6 leaves every
    term without an esd and the cell, its volume and the B–B bond with one,
    the propagated esds a fit on ``a`` alone gives; the diagonal-only
    reading, which would sum the terms' unmeasured variances, is absent."""
    def fit(split):
        structure, ins = perturbed_models()
        ref = Refinement(structure, ins)
        a0 = structure.phases[0].cell.a.value
        if split:
            for name in ("ca", "cb", "cc"):
                ref.add_variable(name, a0 / 3, vary=True)
            ref.tie("phases.0.cell.a", {"vars.ca": 1.0, "vars.cb": 1.0, "vars.cc": 1.0})
        return ref.fit(synthesize(), plan=RefinementPlan(stages=[
            Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
            Stage(name="cell", turn_on=["vars.*" if split else "phases.*.cell.*",
                                        "phases.*.atoms.*.dof.*"])]))

    split, alone = fit(True), fit(False)
    rows = {p.path: p for p in split.parameters}
    for path in ("vars.ca", "vars.cb", "vars.cc"):
        assert rows[path].stderr is None, path
    assert rows["phases.0.cell.a"].stderr == pytest.approx(
        alone.parameter("phases.0.cell.a").stderr, rel=0.1)
    (v_split,), (v_alone,) = split.cell_volumes, alone.cell_volumes
    assert v_split.stderr == pytest.approx(v_alone.stderr, rel=0.1)
    assert v_split.stderr_diagonal is None and v_alone.stderr_diagonal is not None
    bonds_split = [b for b in split.geometry.bonds if b.stderr is not None]
    bonds_alone = [b for b in alone.geometry.bonds if b.stderr is not None]
    assert bonds_split and len(bonds_split) == len(bonds_alone)
    for bs, ba in zip(bonds_split, bonds_alone, strict=True):
        assert bs.stderr == pytest.approx(ba.stderr, rel=0.1)
        assert bs.stderr_diagonal is None
    # a cubic angle's partials over the cell sum to 0 or to a rounding, and it
    # had an esd only in the second case: 102, 70 or 76 of the 312 had none at
    # starts 1e-13 apart, where the fit on ``a`` alone gives all but 22
    for kind in ("angles", "torsions"):
        got, want = getattr(split.geometry, kind), getattr(alone.geometry, kind)
        assert [r.stderr is None for r in got] == [r.stderr is None for r in want]


def test_a_refined_value_with_no_esd_writes_an_unknown_su(tmp_path):
    """The CIF states the value with ``?`` in its su item, never a bare value
    a reader would take as fixed, and the file reads back to the same value."""
    import gemmi

    import rietx as rx

    structure, ins = perturbed_models()
    # a site at zero occupancy: its B moves nothing, so the three terms tied
    # onto it are gradient-free columns.  A tie onto a site the data see is a
    # sum they determine (WP-2230), no longer a value without an esd.
    ghost = structure.phases[0].atoms[0].model_copy(deep=True)
    ghost.label = "Gh"
    ghost.occ.value = 0.0
    structure.phases[0].atoms.append(ghost)
    ref = Refinement(structure, ins)
    for name in ("ba", "bb", "bc"):
        ref.add_variable(name, 0.15, vary=True)
    ref.tie("phases.0.atoms.Gh.biso", {"vars.ba": 1.0, "vars.bb": 1.0, "vars.bc": 1.0})
    result = ref.fit(synthesize(), plan=RefinementPlan(stages=[
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*", "vars.*"])]))
    rows = {p.path: p for p in result.parameters}
    assert rows["phases.0.atoms.Gh.biso"].stderr is None
    assert rows["phases.0.cell.a"].stderr > 0.0
    ref.write_cif(tmp_path / "r.cif")
    block = gemmi.cif.read(str(tmp_path / "r.cif"))[0]
    labels = list(block.find_values("_atom_site_label"))
    su = dict(zip(labels, block.find_values("_atom_site_U_iso_or_equiv_su"), strict=True))
    assert su["Gh"] == "?"
    # the other sites' B was not refined: inapplicable, not unknown
    assert su[structure.phases[0].atoms[1].label] == "."
    # nothing else in the file lost its su
    assert block.find_value("_cell_length_a_su") is None
    back = rx.Structure.from_cif(str(tmp_path / "r.cif")).phases[0].atoms[2]
    assert back.biso.value == pytest.approx(ref.structure.phases[0].atoms[2].biso.value,
                                            rel=1e-12)


def test_a_joint_fit_gives_an_exact_pair_no_esd():
    """Two identical phases: each pattern's two scales are one quantity."""
    structure, ins = perturbed_models()
    twin = structure.phases[0].model_copy(deep=True)
    twin.name = "LaB6 twin"
    structure.phases.append(twin)
    data = synthesize()
    mr = JointRefinement(structure, [ins, ins.model_copy(deep=True)])
    result = mr.fit([data, data], plan=RefinementPlan(stages=[
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"])]))
    rows = {p.path: p for p in result.parameters}
    for h in (0, 1):
        for ip in (0, 1):
            assert rows[f"pattern.{h}.phases.{ip}.scale"].stderr is None
        assert result.identifiability.correlation.rho(
            f"pattern.{h}.phases.0.scale", f"pattern.{h}.phases.1.scale") is None
        assert rows[f"pattern.{h}.instrument.background.c0"].stderr > 0.0


_TRIPLE = ["instrument.profile.w", "phases.*.gauss_size", "phases.*.gauss_strain"]
_TRIPLE_PATHS = ("instrument.profile.w", "phases.0.gauss_size", "phases.0.gauss_strain")


def _triple_plan() -> RefinementPlan:
    return RefinementPlan(stages=[
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*", "instrument.zero_shift"]),
        Stage(name="widths", turn_on=_TRIPLE, seed=1e-4),
    ])


@pytest.mark.parametrize("w_start", [5e-4, 1.5e-4])
def test_the_lab6_width_triple_has_no_esd_from_either_start(w_start):
    """WP-2028's case: synthetic LaB6 with W, ``gauss_size`` and
    ``gauss_strain`` free.  (δW, δsize, δstrain) = (1, −1, 1) changes no width
    at any angle; two starts landed 140 esd apart in W, each quoting ± 6.3e-7.
    None of the three has an esd.  Until #2715 rounding decided: the direction's
    eigenvalue and the cut both sit at rounding level, and under 1e-14 nudges to
    the start W an arm64 Mac gave no esd from 16 of 20 starts and 3.5-4.1 on a
    W of 2.5e-4 from four (WP-2241)."""
    structure, ins = perturbed_models()
    ins.profile.w.value = w_start
    result = Refinement(structure, ins).fit(synthesize(), plan=_triple_plan())
    rows = {p.path: p for p in result.parameters}
    assert [rows[path].stderr for path in _TRIPLE_PATHS] == [None] * 3
    (d,) = [d for d in result.diagnostics if d.code == "COVARIANCE_DIRECTION_DISCARDED"]
    assert set(d.where) == set(_TRIPLE_PATHS)
    assert rows["phases.0.cell.a"].stderr > 0.0
    assert not result.stages[2].width_twins_held


@pytest.mark.parametrize("layout", ["dense", "blocked"])
def test_the_lab6_width_triple_has_no_esd_in_a_joint_fit(layout, monkeypatch):
    """Three patterns at one wavelength, W shared and each pattern's own
    Gaussian widths: every pattern's triple is the same flat direction, on
    either layout of the joint Jacobian (before #2715 W read 2.5e-4 ± 1.56)."""
    from rietx import Declaration
    from rietx.optimize import blocked

    monkeypatch.setattr(blocked, "_FORCED", layout)
    structure, ins = perturbed_models()
    data = [synthesize(noise_seed=s) for s in (7, 8, 9)]
    mr = JointRefinement(
        structure, [ins.model_copy(deep=True) for _ in data],
        declare=Declaration(shared=["instrument.profile.w"],
                            per_pattern=["phases.*.gauss_*"]))
    result = mr.fit(data, plan=_triple_plan())
    rows = {p.path: p for p in result.parameters}
    paths = ["instrument.profile.w",
             *(f"pattern.{h}.phases.0.gauss_{t}" for h in range(3) for t in ("size", "strain"))]
    assert {path: rows[path].stderr for path in paths} == dict.fromkeys(paths)
    assert rows["phases.0.cell.a"].stderr > 0.0


@pytest.mark.parametrize("joint", [False, True])
def test_a_fit_of_the_triple_alone_gives_no_width_agreement(joint):
    """No free parameter has an esd here, so the esd table is empty.  That is a
    covariance that measured nothing, never one that was not formed, and the
    ratio of an undetermined width stays absent (#2715).  A replay forms no
    covariance and still reads it."""
    from rietx import replay

    structure, ins = perturbed_models()
    ref = Refinement(structure, ins)
    ref.fit(synthesize(), plan=_triple_plan())
    structure, ins = ref.structure.model_copy(deep=True), ref.instrument.model_copy(deep=True)
    phase = structure.phases[0]
    phase.lor_size.value = phase.lor_strain.value = 1e-3
    # a U under the data's leaves the strain a positive value to land on
    ins.profile.u.value -= 3e-3
    ins.profile.w.value = 5e-5
    phase.gauss_size.value, phase.gauss_strain.value = 1e-4, 2e-3
    plan = RefinementPlan(stages=[Stage(name="widths", turn_on=_TRIPLE)])
    if joint:
        fitted = JointRefinement(structure, [ins, ins.model_copy(deep=True)])
        result = fitted.fit([synthesize(), synthesize(noise_seed=8)], plan=plan)
    else:
        fitted = Refinement(structure, ins)
        result = fitted.fit(synthesize(), plan=plan)
    assert {p.stderr for p in result.parameters} == {None}
    (block,) = result.microstructure
    assert block.term("gauss_size").value > 0.0 and block.term("gauss_strain").value > 0.0
    assert block.size_agreement is None and block.strain_agreement is None
    if not joint:
        again = replay(fitted.history, fitted.history.order[-1], synthesize())
        assert again.microstructure[0].size_agreement > 0.0


# --------------------------------------------------------------- #2715 -----
# A direction known to be flat is discarded by name, so the difference error
# of its columns never decides whether its parameters print an esd.

def _noisy_triple(noise: float, seed: int = 5):
    """Six columns, 0 + 1 − 2 flat but for ``noise`` of column 0's length, and
    the direction."""
    rng = np.random.default_rng(seed)
    j = rng.standard_normal((400, 6))
    j[:, 2] = j[:, 0] + j[:, 1]
    err = rng.standard_normal(400)
    j[:, 0] += noise * np.linalg.norm(j[:, 0]) * err / np.linalg.norm(err)
    return j, np.array([[1.0], [1.0], [-1.0], [0.0], [0.0], [0.0]]) / np.sqrt(3.0)


@pytest.mark.parametrize("noise", [0.0, 1e-9, 1e-7, 1e-5, 1e-3])
def test_a_known_flat_direction_is_discarded_whatever_its_columns_error(noise):
    """The members have no esd at any noise, every other column keeps the esd
    the inversion gives it to the bit, and the sum the data determine is still
    estimable."""
    from rietx.optimize.least_squares import _guarded_covariance, covariance_estimates
    from rietx.optimize.statistics import estimable

    j, flat = _noisy_triple(noise)
    r = np.random.default_rng(1).standard_normal(400)
    sd, corr, _, err, (n, touched), sub = _guarded_covariance(j, r, 6, 400, flat=flat)
    assert err is None and n == 1 and list(touched) == [0, 1, 2]
    assert np.isinf(sd[:3]).all()
    raw, raw_corr = covariance_estimates(j, r, 6, n_data=400)
    np.testing.assert_array_equal(sd[3:], raw[3:])
    np.testing.assert_array_equal(corr, raw_corr)
    c = np.array([1.0, 0.0, 1.0, 0.0, 0.0, 0.0])     # 0 + 2 is orthogonal to it
    cov = corr * np.outer(sub.stderr, sub.stderr)
    assert estimable(np.array([c, np.eye(6)[0]]), cov, sub.lost).tolist() == [True, False]


def test_a_known_flat_direction_leaves_a_dead_column_and_another_discard_alone():
    j, flat = _noisy_triple(1e-6)
    j = np.column_stack([j, np.zeros(400), j[:, 3] + j[:, 4]])
    flat = np.vstack([flat, np.zeros((2, 1))])
    assert discarded_directions(j)[0] == 1
    n, touched = discarded_directions(j, flat=flat)
    assert n == 2 and list(touched) == [0, 1, 2, 3, 4, 7]


@pytest.mark.parametrize("noise", [0.0, 1e-6, 1e-2])
def test_a_joint_fit_in_blocks_discards_a_known_direction_as_the_dense_one_does(noise):
    """Shared column 0 and two own columns of each block on one direction, with
    a block's error in it: the count, the columns and the basis of the dense
    matrix."""
    from rietx.optimize.blocked import BlockJacobian

    rng = np.random.default_rng(8)
    blocks, maps = [], [np.array([0, 1, 2, 3]), np.array([0, 4, 5, 6])]
    for _ in maps:
        b = rng.standard_normal((300, 4))
        b[:, 0] = b[:, 1] - 2.0 * b[:, 2] + noise * rng.standard_normal(300)
        blocks.append(b)
    bj = BlockJacobian(blocks, maps, [300, 300], [0, 0], 7)
    flat = np.array([[1.0, -1.0, 2.0, 0.0, -1.0, 2.0, 0.0]]).T / np.sqrt(11.0)
    n_b, t_b, basis_b = discarded_directions(bj, basis=True, flat=flat)
    n_d, t_d, basis_d = discarded_directions(bj.toarray(), basis=True, flat=flat)
    assert (n_b, list(t_b)) == (n_d, list(t_d)) == (1, [0, 1, 2, 4, 5])
    np.testing.assert_allclose(basis_b @ basis_b.T, basis_d @ basis_d.T,
                               atol=1e-6 * np.abs(basis_d @ basis_d.T).max())


@pytest.mark.parametrize("mode", ["rietveld", "pawley"])
def test_the_width_triples_missing_esd_does_not_follow_the_difference_step(
        mode, monkeypatch, tmp_path):
    """No esd appears at ten times the step or at a thousandth, where W read
    2.5e-4 ± 0.006 deg² before; the other esds stand still.  A tie onto W
    has none, and the CIF gives W with no su."""
    from rietx.params import vector

    shipped = dict(vector.FLOOR_SEEDS)
    esds = []
    for step in (1.0, 10.0, 1e-3):
        for unit, size in shipped.items():
            monkeypatch.setitem(vector.FLOOR_SEEDS, unit, size * step)
        structure, ins = perturbed_models()
        ref = Refinement(structure, ins)
        ref.add_variable("w", 5e-4, vary=True)
        ref.tie("instrument.profile.w", {"vars.w": 1.0})
        plan = _triple_plan()
        plan.stages[2].turn_on.append("vars.w")
        result = ref.fit(synthesize(), plan=plan, mode=mode)
        rows = {p.path: p for p in result.parameters}
        for path in ("vars.w", *_TRIPLE_PATHS):
            assert rows[path].stderr is None, (step, path)
        esds.append([rows[p].stderr for p in ("phases.0.cell.a", "instrument.zero_shift")])
    np.testing.assert_allclose(esds[1:], [esds[0]] * 2, rtol=1e-3)
    if mode == "rietveld":
        ref.write_cif(tmp_path / "w.cif")
        text = (tmp_path / "w.cif").read_text(encoding="utf-8")
        w = text[text.index(" W=") + 3:].split()[0]
        assert "(" not in w and float(w.rstrip(".,")) == pytest.approx(
            rows["instrument.profile.w"].value, rel=1e-3)


# ----------------------------------------------------------------------
# One eigensolve for the covariance and the discard test (WP-2315)
# ----------------------------------------------------------------------
# ``_guarded_covariance`` hands ``normal_factors`` and ``discarded_directions``
# one ``equilibrated_eigen`` of their shared matrix, where each used to build
# and eigensolve it.  The input to ``eigh`` is the same array either way, so
# the bar is equality to the bit within one process, never a tolerance.
# Across BLAS builds nothing here is claimed.


def _guarded_both_ways(monkeypatch, jac, resid, n_data):
    from rietx.optimize import least_squares

    out = {}
    for share in (True, False):
        monkeypatch.setattr(least_squares, "_SHARE_EIGEN", share)
        out[share] = least_squares._guarded_covariance(jac, resid, jac.shape[1],
                                                       n_data)
    return out[True], out[False]


def _assert_same_answer(shared, separate):
    stderr, corr, factor, error, discards, subspace = shared
    assert error is None and separate[3] is None
    assert np.array_equal(stderr, separate[0])
    assert np.array_equal(corr, separate[1])
    assert factor == separate[2]
    assert discards[0] == separate[4][0]
    assert np.array_equal(discards[1], separate[4][1])
    if subspace is None:
        assert separate[5] is None
    else:
        assert np.array_equal(subspace.lost, separate[5].lost)
        assert np.array_equal(subspace.stderr, separate[5].stderr)


@pytest.mark.parametrize("case", ["plain", "combination", "dead", "far"])
def test_one_eigensolve_gives_both_readers_their_own_answer(monkeypatch, case):
    """Every esd, correlation, discard count, touched set and basis is the
    two-solve path's to the bit, on each branch the readers take: nothing
    discarded, a three-column combination (touched, with a basis), a dead
    column, and a column of 1e-170 that ``column_rescale`` lifts."""
    j = _jac(n=400, seed=1)
    j = np.hstack([j, _jac(n=400, seed=2)])
    if case == "combination":
        j[:, 4] = j[:, 0] + j[:, 1]
    elif case == "dead":
        j[:, 2] = 0.0
        j[:, 4] = j[:, 0] + j[:, 1]
    elif case == "far":
        j[:, 7] *= 1e-170
        j[:, 4] = j[:, 0] + j[:, 1]
    resid = np.random.default_rng(4).standard_normal(400)
    shared, separate = _guarded_both_ways(monkeypatch, j, resid, 400)
    _assert_same_answer(shared, separate)
    assert (shared[4][0] > 0) == (case != "plain")


def test_a_pawley_fit_is_the_two_solve_fit_to_the_bit(monkeypatch):
    """The whole fit, since a stage's esds reach the next stage (the bound
    test, the support test): every table value and esd (an unmeasured row's
    is ``None``), every Pawley intensity esd and every diagnostic agree
    exactly.  The numpy path is declared, as every bit-identity row's is
    (``tests/CLAUDE.md`` § Quoting numbers)."""
    from rietx.model import compiled
    from rietx.optimize import least_squares
    from tests.test_pawley import _overlapped_lab6, _synth_overlapped

    pattern, _, _ = _synth_overlapped()
    runs = {}
    was = compiled.set_enabled(False)
    try:
        for share in (True, False):
            monkeypatch.setattr(least_squares, "_SHARE_EIGEN", share)
            s, ins = _overlapped_lab6(a=4.160, w=1e-2)
            ref = Refinement(s, ins, history=False)
            result = ref.fit(pattern, mode="pawley", plan="mccusker_default")
            runs[share] = (
                [(p.path, p.value, p.stderr) for p in result.parameters],
                np.array(ref._model.pawley.stderr, dtype=float),
                [d.code for d in result.diagnostics],
            )
    finally:
        compiled.set_enabled(was)
    shared, separate = runs[True], runs[False]
    assert shared[0] == separate[0]
    assert np.array_equal(shared[1], separate[1], equal_nan=True)
    assert shared[2] == separate[2]


def test_an_eigendecomposition_refuses_a_jacobian_it_was_not_built_from():
    """The likeliest misuse: the decomposition of the solve's Jacobian handed
    a copy with a column zeroed (``least_squares._without_columns``), which
    has the same shape and a different answer."""
    from rietx.optimize.statistics import equilibrated_eigen, normal_factors

    j = _jac(n=400, seed=1)
    eigen = equilibrated_eigen(j)
    zeroed = j.copy()
    zeroed[:, 2] = 0.0
    resid = np.random.default_rng(4).standard_normal(400)
    with pytest.raises(ValueError, match="not built from"):
        normal_factors(zeroed, resid, 5, eigen=eigen)
    with pytest.raises(ValueError, match="not built from"):
        discarded_directions(zeroed, eigen=eigen)
