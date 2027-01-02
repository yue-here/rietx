"""Tether and anti-bump: one-sided distance restraints (WP-1809).

A tether row is √w·max(0, d − d_max)/σ and an anti-bump row
√w·min(0, d − d_min)/σ (TOPAS's ``Distance_Restrain_Keep_Within`` /
``_Keep_Out``, Coelho, *TOPAS-Academic V6 Technical Reference*, 2015,
p. 159).  Each is checked where it can fail: zero on its flat side, slope
1/σ on the other, the analytic row Jacobian against a finite difference of the
residual on both sides of the kink, the data statistics untouched by the rows,
both rows kept through a staged fit whichever side they end on, and a pair
list that is complete, excludes a body's own pairs and states no minimum
nobody gave.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import Instrument, PatternData
from rietx.crystallography.bodies import add_body
from rietx.model.forward import compile_model
from rietx.model.restraints import anti_bump_restraints, summarise_restraints
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.structure import (
    AntiBumpRestraint,
    Atom,
    Cell,
    Phase,
    Structure,
    TetherRestraint,
)

LAB = Instrument.debye_scherrer(wavelength=1.5406)


def _pair(dx: float, restraint) -> tuple[Structure, ParameterTable]:
    """Two atoms in a P1 cubic 6 Å cell, ``dx`` (fractional) apart along a."""
    P = Parameter
    s = Structure(phases=[Phase(
        name="p", space_group="P1", cell=Cell.cubic(6.0),
        atoms=[Atom(label="A", species="Li", x=P(value=0.2, vary=True),
                    y=P(value=0.3, vary=True), z=P(value=0.4, vary=True)),
               Atom(label="B", species="O", x=P(value=0.2 + dx, vary=True),
                    y=P(value=0.3, vary=True), z=P(value=0.4, vary=True))],
        scale=P(value=1e-3), restraints=[restraint])])
    return s, ParameterTable(s, LAB)


def _rows(s, table):
    tt = np.arange(20.0, 60.0, 0.1)
    model = compile_model(s, LAB, PatternData(two_theta=tt.tolist(),
                                              intensity=np.ones_like(tt).tolist()),
                          mode="rietveld", moving_paths=set(table.moving_paths))
    return model


@pytest.mark.parametrize("dx, expect", [(0.30, 0.0), (0.40, (2.4 - 2.0) / 0.05)])
def test_tether_is_zero_inside_and_linear_outside(dx, expect):
    s, table = _pair(dx, TetherRestraint(atom_i="A", atom_j="B", max_distance=2.0,
                                         sigma=0.05, symmetry_j="1_555"))
    model = _rows(s, table)
    rep = summarise_restraints(model.restraints, table.decode(table.x0()))
    assert rep.rows[0].kind == "tether"
    assert rep.rows[0].deviation_over_sigma == pytest.approx(expect, abs=1e-9)


@pytest.mark.parametrize("dx, expect", [(0.40, 0.0), (0.30, (1.8 - 2.0) / 0.05)])
def test_anti_bump_is_zero_outside_and_linear_inside(dx, expect):
    s, table = _pair(dx, AntiBumpRestraint(atom_i="A", atom_j="B", min_distance=2.0,
                                           sigma=0.05, symmetry_j="1_555"))
    model = _rows(s, table)
    rep = summarise_restraints(model.restraints, table.decode(table.x0()))
    assert rep.rows[0].kind == "anti_bump"
    assert rep.rows[0].deviation_over_sigma == pytest.approx(expect, abs=1e-9)


@pytest.mark.parametrize("cls, dx", [
    (TetherRestraint, 0.40), (TetherRestraint, 0.30), (TetherRestraint, 1/3 + 1e-4),
    (AntiBumpRestraint, 0.30), (AntiBumpRestraint, 0.40), (AntiBumpRestraint, 1/3 - 1e-4)])
def test_analytic_row_matches_a_central_difference_either_side_of_the_kink(cls, dx):
    key = "max_distance" if cls is TetherRestraint else "min_distance"
    s, table = _pair(dx, cls(atom_i="A", atom_j="B", sigma=0.05, symmetry_j="1_555", **{key: 2.0}))
    model = _rows(s, table)
    n_data = len(model.tt)
    theta = table.x0()
    jac = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    h = 1e-7
    for c in range(len(theta)):
        tp, tm = theta.copy(), theta.copy()
        tp[c] += h
        tm[c] -= h
        fd = (residual(tp)[n_data] - residual(tm)[n_data]) / (2 * h)
        assert jac[n_data, c] == pytest.approx(fd, rel=1e-5, abs=1e-6), (cls, dx, c)


def test_one_sided_rows_leave_the_data_statistics_alone():
    s, table = _pair(0.30, AntiBumpRestraint(atom_i="A", atom_j="B", min_distance=2.0,
                                             sigma=0.05, symmetry_j="1_555"))
    model = _rows(s, table)
    bare = s.model_copy(deep=True)
    bare.phases[0].restraints = []
    model0 = _rows(bare, ParameterTable(bare, LAB))
    values = table.decode(table.x0())
    assert np.array_equal(model.evaluate(values), model0.evaluate(values))
    assert len(_make_residual(model, table)(table.x0())) == len(model.tt) + 1


def _body_phase() -> Phase:
    P = Parameter
    seed = Atom(label="Li", species="Li", x=P(value=0.50), y=P(value=0.50), z=P(value=0.50))
    phase = Phase(name="p", space_group="P-1", cell=Cell.cubic(7.0), atoms=[seed])
    tmpl = np.array([[0.0, 0.0, 0.0], [1.25, 0.0, 0.0], [-0.6, 1.1, 0.0]])
    return add_body(phase, "co2", ["C1", "O1", "O2"], ["C", "O", "O"], tmpl,
                    (0.31, 0.42, 0.27))


def test_the_pair_list_is_complete_and_states_no_unasked_minimum():
    phase = _body_phase()
    rows = anti_bump_restraints(phase, {("Li", "O"): 1.9, ("O", "O"): 2.6},
                                margin=10.0)
    # no row inside the body, none for a pair nobody gave a minimum for
    sp = [a.species for a in phase.atoms]
    of = {a.label: a.species for a in phase.atoms}
    for r in rows:
        assert {of[r.atom_i], of[r.atom_j]} in ({"Li", "O"}, {"O"})
        # never the body's own copy of an intra-body pair
        assert not ({r.atom_i, r.atom_j} <= {"C1", "O1", "O2"}
                    and r.symmetry_j == ".")
    # completeness against a brute-force count of images under the cut
    from rietx.crystallography.structure_factor import compile_phase_sites
    from rietx.model.restraints import _metric_g
    sites = compile_phase_sites(phase)
    g = _metric_g(phase.cell.lengths_angles())
    xyz = [np.array([a.x.value, a.y.value, a.z.value]) for a in phase.atoms]
    expected = 0
    for i in range(4):
        for j in range(i, 4):
            body_pair = {i, j} <= {1, 2, 3}
            key = tuple(sorted((sp[i], sp[j])))
            r0 = {("Li", "O"): 1.9, ("O", "O"): 2.6}.get(key)
            if r0 is None:
                continue
            for k, (R, t) in enumerate(zip(*sites.ops[j], strict=True)):
                for n in np.ndindex(11, 11, 11):     # exhaustive for a 10 Å cut
                    shift = np.array(n) - 5
                    if body_pair and k == 0 and not shift.any():
                        continue          # op 0 of P-1 is the identity
                    dx = np.asarray(R) @ xyz[j] + np.asarray(t) + shift - xyz[i]
                    d = float(np.sqrt(dx @ g @ dx))
                    if 1e-3 < d < r0 + 10.0:
                        expected += 1
    assert len(rows) == expected > 0
    assert anti_bump_restraints(phase, 1.0, exclude_same_body=False, margin=0.4)


def test_the_pair_list_does_not_depend_on_the_stored_cell():
    """Shifting an atom by whole lattice vectors is the same structure, so the
    pair list keeps the same contact: P2₁ toy, Li and the 2₁ image of an O
    2.0 Å apart.  The shell about n = 0 lost it once the stored coordinates
    sat two cells apart (a body placed about any origin, a free atom anywhere)."""
    from rietx.schemas.structure import Atom, Cell, Phase
    cell = Cell(a=Parameter(value=5.0), b=Parameter(value=6.0), c=Parameter(value=7.0),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))
    for shift in ([0, 0, 0], [1, 0, 0], [2, 0, 0], [-3, 2, 1], [0, 0, 4]):
        li = np.array([0.10, 0.10, 0.10]) + shift
        o = np.array([-0.10, -0.40, -0.10 + 2.0 / 7.0])
        ph = Phase(name="t", space_group="P 1 21 1", cell=cell, atoms=[
            Atom(label="Li1", species="Li", x=Parameter(value=li[0]),
                 y=Parameter(value=li[1]), z=Parameter(value=li[2])),
            Atom(label="O1", species="O", x=Parameter(value=o[0]),
                 y=Parameter(value=o[1]), z=Parameter(value=o[2]))])
        rows = anti_bump_restraints(ph, {("Li", "O"): 2.5}, margin=0.0)
        assert len(rows) == 1, shift
        r = rows[0]
        n, klm = r.symmetry_j.split("_")
        assert n == "2"
        img = (np.array([[-1, 0, 0], [0, 1, 0], [0, 0, -1]]) @ o + [0, 0.5, 0]
               + [int(v) - 5 for v in klm])
        d = (img - li) * [5.0, 6.0, 7.0]
        assert float(np.linalg.norm(d)) == pytest.approx(2.0, abs=1e-9), shift


def test_a_contact_too_far_for_a_code_is_refused_and_does_not_stop_the_stale_check():
    """A code reaches four cells each way (WP-2435).  The builder says so; the
    check at the end of a fit writes no code, so it names the contact."""
    from rietx.model.restraints import anti_bump_contact_keys, stale_anti_bump_pairs

    cell = Cell(a=Parameter(value=5.0), b=Parameter(value=6.0), c=Parameter(value=7.0),
                alpha=Parameter(value=90.0), beta=Parameter(value=90.0),
                gamma=Parameter(value=90.0))

    def phase(z_li, rows=()):
        return Phase(name="t", space_group="P 1", cell=cell, restraints=list(rows), atoms=[
            Atom(label="Li1", species="Li", x=Parameter(value=0.1),
                 y=Parameter(value=0.1), z=Parameter(value=z_li)),
            Atom(label="O1", species="O", x=Parameter(value=0.1),
                 y=Parameter(value=0.1), z=Parameter(value=0.1)),
            Atom(label="O2", species="O", x=Parameter(value=0.6),
                 y=Parameter(value=0.6), z=Parameter(value=0.6))])
    with pytest.raises(ValueError, match=r"Li1-O1 is to an image \(0, 0, 5\) cells away"):
        anti_bump_restraints(phase(5.3), {("Li", "O"): 2.5}, margin=0.0)
    row = AntiBumpRestraint(atom_i="Li1", atom_j="O2", min_distance=2.5, sigma=0.05)
    assert anti_bump_contact_keys(phase(5.3, [row])) == {("Li1", "O1", 0, (0, 0, 5))}
    ((a, b, d, r0),) = stale_anti_bump_pairs(phase(5.3, [row]))
    assert (a, b, r0) == ("Li1", "O1", 2.5) and d == pytest.approx(1.4)


# ------------------------------------------------------------ inside a staged fit
def _three_atoms(d_lio: float) -> Structure:
    """Li, O and a heavy Br in a P1 cubic 6 Å cell, Li–O ``d_lio`` Å apart
    along a; an anti-bump at 2.0 Å and a tether at 3.0 Å on that pair."""
    P = Parameter
    return Structure(phases=[Phase(
        name="p", space_group="P1", cell=Cell.cubic(6.0),
        atoms=[Atom(label="Li1", species="Li", x=P(value=0.20), y=P(value=0.30),
                    z=P(value=0.40)),
               Atom(label="O1", species="O", x=P(value=0.20 + d_lio / 6.0),
                    y=P(value=0.30), z=P(value=0.40)),
               Atom(label="Br1", species="Br", x=P(value=0.70), y=P(value=0.75),
                    z=P(value=0.85))],
        scale=P(value=1e-3, min=0.0, transform="softplus"),
        restraints=[AntiBumpRestraint(atom_i="Li1", atom_j="O1", min_distance=2.0,
                                      sigma=0.05, symmetry_j="1_555"),
                    TetherRestraint(atom_i="Li1", atom_j="O1", max_distance=3.0,
                                    sigma=0.05, symmetry_j="1_555")])])


def test_the_rows_stay_in_a_staged_fit_whichever_side_they_end_on():
    """The rows are explicit, so a plan carries both for every stage: here the
    anti-bump starts active (Li–O 1.7 Å) and the fit moves the pair to the
    truth (2.3 Å), where both rows are flat; the report still lists both, at
    zero, and the data statistics are those of the data rows alone."""
    from rietx import Refinement
    from rietx.strategy.staged import RefinementPlan, Stage

    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.profile.w.value = 8e-3
    truth = _three_atoms(2.3)
    tt = np.arange(10.0, 90.0, 0.01)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    model = compile_model(truth, ins, blank, mode="rietveld")
    table = ParameterTable(truth, ins)
    y = model.evaluate(table.decode(table.x0())) + 30.0
    y = np.random.default_rng(3).poisson(np.maximum(y, 1.0)).astype(float)
    pattern = PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())

    start = _three_atoms(1.7)
    t0 = ParameterTable(start, ins)
    rows0 = summarise_restraints(_rows(start, t0).restraints, t0.decode(t0.x0())).rows
    assert rows0[0].deviation < 0            # the anti-bump is active at the start
    ref = Refinement(start, ins, history=False)
    result = ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("scale", ["phases.*.scale", "instrument.background.*"], max_iter=50),
        Stage("xyz", ["phases.*.scale", "instrument.background.*",
                      "phases.*.atoms.O1.dof.0"], max_iter=100)]))
    rep = result.restraints
    assert rep is not None and rep.n_restraints == 2
    assert [r.kind for r in rep.rows] == ["anti_bump", "tether"]
    assert all(r.deviation == 0.0 for r in rep.rows), rep.rows
    assert rep.rows[0].computed == pytest.approx(2.3, abs=0.02)
    _save_fit_png(result, "one_sided_restraints_li_o")


OUT = __import__("pathlib").Path(__file__).parent / "output"


def _save_fit_png(result, name: str) -> None:
    """obs/calc/diff to ``tests/output/`` (tests/CLAUDE.md § Running)."""
    import matplotlib.pyplot as plt

    from rietx.viz.plots import plot_result

    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / f"{name}.png"))
    plt.close("all")
    assert (OUT / f"{name}.png").stat().st_size > 0


# ------------------------------------- a torsion inside a body (WP-2144, #1507)
CHAIN_LABELS = ["N1", "C2", "C3", "C4", "C5", "O6"]
CHAIN_RULE = {("N", "O"): 3.0, ("Li", "O"): 1.0}
#: wide enough to list N1 against O6 in the next cell along −a, a neighbouring
#: molecule, so the phase carries anti-bump rows and none inside one copy
CHAIN_MARGIN = 16.0


def _chain_phase(t1: float, t2: float, *, torsions: bool = True) -> Phase:
    """A planar zigzag N1–C2–C3–C4–C5–O6 (bonds 1.5 Å) as one body in a 20 Å
    P1 cell, with torsions about C2–C3 (moving C4, C5, O6) and C4–C5 (moving
    O6) at twists ``t1`` and ``t2``.  At (0, 0) N1···O6 is 4.50 Å; at
    (−120, −120) it is 1.50 Å, half the stated 3.0 Å minimum (#1507)."""
    from rietx.schemas.structure import BodyTorsion

    c, s = 1.5 * np.cos(np.radians(54.75)), 1.5 * np.sin(np.radians(54.75))
    template = np.array([[k * c, (k % 2) * s, 0.0] for k in range(6)])
    P = Parameter
    seed = Atom(label="Li", species="Li", x=P(value=0.9), y=P(value=0.9), z=P(value=0.9))
    phase = Phase(name="p", space_group="P1", cell=Cell.cubic(20.0), atoms=[seed])
    tors = ([BodyTorsion(name="t1", axis=("C2", "C3"), moves=["C4", "C5", "O6"], angle=t1),
             BodyTorsion(name="t2", axis=("C4", "C5"), moves=["O6"], angle=t2)]
            if torsions else [])
    return add_body(phase, "chain", CHAIN_LABELS, ["N", "C", "C", "C", "C", "O"],
                    template, (0.5, 0.5, 0.5), torsions=tors)


def _chain_run(t1: float, t2: float, **build) -> tuple[Structure, list]:
    """The chain listed at (0, 0) and answered at (t1, t2): the run's answer,
    and the phase as the run started, as ``refine`` hands them over."""
    start = _chain_phase(0.0, 0.0)
    start.restraints = anti_bump_restraints(start, CHAIN_RULE, margin=CHAIN_MARGIN,
                                            **build)
    answer = _chain_phase(t1, t2)
    answer.restraints = list(start.restraints)
    return Structure(phases=[answer]), [start]


def _n1_o6(phase: Phase) -> float:
    x = {a.label: np.array([a.x.value, a.y.value, a.z.value]) * 20.0 for a in phase.atoms}
    return float(np.linalg.norm(x["N1"] - x["O6"]))


def test_a_torsion_that_folds_a_body_warns_that_its_contacts_are_unchecked():
    """The folded pair gets no row and no stale report, as #1507 found; the
    new warning names the body and the torsions that turned."""
    from rietx.model.restraints import stale_anti_bump_pairs
    from rietx.refine import _body_contacts_unchecked_diagnostics

    structure, since = _chain_run(-120.0, -120.0)
    phase = structure.phases[0]
    assert _n1_o6(since[0]) == pytest.approx(4.499, abs=1e-3)
    assert _n1_o6(phase) == pytest.approx(1.498, abs=1e-3)
    assert phase.restraints                         # neighbouring molecules are listed
    assert all(r.symmetry_j != "." and not r.symmetry_j.endswith("_555") for r in phase.restraints
               if {r.atom_i, r.atom_j} == {"N1", "O6"})
    assert stale_anti_bump_pairs(phase) == []
    (d,) = _body_contacts_unchecked_diagnostics(structure, since)
    assert d.code == "RESTRAINT_BODY_CONTACTS_UNCHECKED" and d.level == "warning"
    assert d.where == [f"p {k}" for k in CHAIN_LABELS]
    assert d.value == 2.0
    assert "contacts inside the molecule are not checked" in d.message
    assert "t1 0.0° → -120.0°" in d.message and "'chain'" in d.message


def test_rows_inside_the_body_are_counted_and_do_not_silence_it():
    """A list built with ``exclude_same_body=False`` holds rows inside the
    body, and a hand row covers one pair; neither makes the end-of-run search
    look inside the body, so the warning still fires and counts them."""
    from rietx.model.restraints import body_own_rows
    from rietx.refine import _body_contacts_unchecked_diagnostics

    kept = _chain_run(-120.0, -120.0, exclude_same_body=False)
    rows = body_own_rows(kept[0].phases[0])
    assert list(rows) == ["chain"] and rows["chain"] > 0
    (d,) = _body_contacts_unchecked_diagnostics(*kept)
    assert f"holds {rows['chain']} row(s) inside the body's own molecule" in d.message
    assert "contacts inside the molecule are not checked" in d.message


def test_an_unturned_torsion_or_a_rigid_body_stays_silent():
    """Silent where the torsions did not move, for a body with no torsion,
    and for a phase the run did not search (no anti-bump row at the start)."""
    from rietx.model.restraints import body_own_rows
    from rietx.refine import _body_contacts_unchecked_diagnostics

    assert _body_contacts_unchecked_diagnostics(*_chain_run(0.0, 0.0)) == []
    # declared at −180, written back wrapped to 180 with nothing turned
    unturned, since = _chain_run(0.0, 0.0)
    since[0] = _chain_phase(-180.0, 0.0).model_copy(
        update={"restraints": since[0].restraints})
    unturned = Structure(phases=[_chain_phase(180.0, 0.0).model_copy(
        update={"restraints": since[0].restraints})])
    assert _body_contacts_unchecked_diagnostics(unturned, since) == []
    rigid = _chain_phase(0.0, 0.0, torsions=False)
    rigid.restraints = anti_bump_restraints(rigid, CHAIN_RULE, margin=CHAIN_MARGIN)
    assert body_own_rows(rigid) == {}
    folded = _chain_phase(-120.0, -120.0)
    assert body_own_rows(folded) == {}                         # no anti-bump row
    folded.restraints = anti_bump_restraints(folded, CHAIN_RULE, margin=CHAIN_MARGIN)
    assert body_own_rows(folded) == {"chain": 0}
    assert _body_contacts_unchecked_diagnostics(
        Structure(phases=[folded]), [None]) == []              # nothing searched


# --------------------------- Z-matrix internals fold a body too (WP-1814, R2)
ZCHAIN_RULE = {("N", "O"): 3.0, ("Li", "O"): 1.0}


def _zchain_phase(dihedral: float = 180.0, r5: float = 1.5) -> Phase:
    """The six-atom chain N0–C1–C2–C3–C4–O5 as a Z-matrix body (bonds 1.5 Å,
    angles 110°, every dihedral ``dihedral``) in a 20 Å P1 cell, every
    internal free.  At 180° N0···O5 is 6.204 Å; at 0° the dihedrals fold the
    chain to 0.228 Å, under a 3.0 Å minimum (the rigid-body audit's probe)."""
    from rietx.schemas.structure import ZLine

    P = Parameter
    lines = [ZLine(atom="N0"), ZLine(atom="C1", b=0, r=P(value=1.5, vary=True))]
    lines.append(ZLine(atom="C2", b=1, c=0, r=P(value=1.5, vary=True),
                       angle=P(value=110.0, vary=True)))
    for k, lab in ((3, "C3"), (4, "C4"), (5, "O5")):
        lines.append(ZLine(atom=lab, b=k - 1, c=k - 2, d=k - 3,
                           r=P(value=r5 if k == 5 else 1.5, vary=True),
                           angle=P(value=110.0, vary=True),
                           dihedral=P(value=dihedral, vary=True)))
    seed = Atom(label="Li", species="Li", x=P(value=0.9), y=P(value=0.9), z=P(value=0.9))
    phase = Phase(name="p", space_group="P1", cell=Cell.cubic(20.0), atoms=[seed])
    return add_body(phase, "zchain", [ln.atom for ln in lines],
                    ["N", "C", "C", "C", "C", "O"], None, (0.5, 0.5, 0.5),
                    zmatrix=lines)


def _zchain_run(dihedral: float, r5: float = 1.5) -> tuple[Structure, list]:
    """The Z chain listed extended and answered at ``dihedral`` (and ``r5``)."""
    start = _zchain_phase()
    start.restraints = anti_bump_restraints(start, ZCHAIN_RULE, margin=CHAIN_MARGIN)
    answer = _zchain_phase(dihedral, r5)
    answer.restraints = list(start.restraints)
    return Structure(phases=[answer]), [start]


def _n0_o5(phase: Phase) -> float:
    x = {a.label: np.array([a.x.value, a.y.value, a.z.value]) * 20.0 for a in phase.atoms}
    return float(np.linalg.norm(x["N0"] - x["O5"]))


def test_z_internals_that_fold_a_body_warn_that_its_contacts_are_unchecked():
    """R2 (rigid-body audit, 2026-12-03): the dihedrals of a Z-matrix body fold
    the chain onto itself as a torsion does, and no row or stale report holds
    it, so the body is counted by ``body_own_rows`` and the warning names the
    internals that moved, the way it names a torsion that turned.  The plain
    chain's warning above is the positive arm."""
    from rietx.model.restraints import body_own_rows, stale_anti_bump_pairs
    from rietx.refine import _body_contacts_unchecked_diagnostics

    structure, since = _zchain_run(0.0)
    phase = structure.phases[0]
    assert _n0_o5(since[0]) == pytest.approx(6.204, abs=1e-3)
    assert _n0_o5(phase) == pytest.approx(0.228, abs=1e-3)
    assert phase.restraints                         # neighbouring molecules are listed
    assert stale_anti_bump_pairs(phase) == []
    assert body_own_rows(phase) == {"zchain": 0}
    (d,) = _body_contacts_unchecked_diagnostics(structure, since)
    assert d.code == "RESTRAINT_BODY_CONTACTS_UNCHECKED" and d.level == "warning"
    assert d.where == [f"p {k}" for k in ("N0", "C1", "C2", "C3", "C4", "O5")]
    assert d.value == 3.0
    assert "3 Z-matrix internal(s) moved during the run" in d.message
    assert "line 3 (C3) dihedral 180.0° → 0.0°" in d.message
    assert "torsion(s)" not in d.message
    assert "contacts inside the molecule are not checked" in d.message
    assert "hold the Z-matrix internal" in d.suggestion


def test_a_moved_z_length_counts_and_unmoved_z_internals_stay_silent():
    """A length counts as an internal that moved (it can fold nothing alone,
    but the check reads values, not geometry, as for a torsion); a Z body
    whose internals all kept their values stays silent, and a −180° dihedral
    written back as 180° did not move."""
    from rietx.refine import _body_contacts_unchecked_diagnostics

    (d,) = _body_contacts_unchecked_diagnostics(*_zchain_run(180.0, r5=1.6))
    assert "1 Z-matrix internal(s) moved during the run" in d.message
    assert "line 5 (O5) r 1.500 Å → 1.600 Å" in d.message
    assert _body_contacts_unchecked_diagnostics(*_zchain_run(180.0)) == []
    unturned, since = _zchain_run(180.0)
    since[0] = _zchain_phase(-180.0).model_copy(update={"restraints": since[0].restraints})
    assert _body_contacts_unchecked_diagnostics(unturned, since) == []
    # a write-back that rounds the last digit moved nothing either, and a real
    # move too small for the format still prints two values
    assert _body_contacts_unchecked_diagnostics(
        *_zchain_run(180.0, r5=float(np.nextafter(1.5, 2.0)))) == []
    (d,) = _body_contacts_unchecked_diagnostics(*_zchain_run(180.0, r5=1.50001))
    assert "line 5 (O5) r 1.50000 Å → 1.50001 Å" in d.message


# ------------------------------- a site body is one molecule (WP-1816, #1987)
SITE_RULE = {("C", "C"): 3.0, ("C", "N"): 3.0, ("C", "O"): 3.0,
             ("N", "O"): 3.0, ("N", "N"): 3.0, ("O", "O"): 3.0}


def _site_cell(atoms, *, abc=(9.6, 5.2, 4.9)) -> Phase:
    P = Parameter
    return Phase(name="p", space_group="P -1", cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                                      (*abc, 92.0, 97.0, 101.0), strict=True)}),
        atoms=atoms, scale=P(value=1e-2))


def _half_chain(*, torsion: bool = False) -> Phase:
    """A zigzag C3′–C2′–C1′–C1–C2–C3 (bonds 1.50 Å, angles 112°) centred on
    the P-1 origin.  ``add_body`` keeps one atom per image, so the body lists
    C3x, C2x, C1x and the inversion places the rest: C1x–C1x′ is the 1.50 Å
    bond through the centre and C2x–C1x′ its 2.49 Å 1-3 pair (#1987's case)."""
    from rietx.schemas.structure import BodyTorsion

    th = np.radians(112.0)
    rot = np.array([[np.cos(th), -np.sin(th), 0.0], [np.sin(th), np.cos(th), 0.0],
                    [0.0, 0.0, 1.0]])
    c1 = np.array([0.72, 0.21, 0.0])
    c2 = c1 + 1.50 * (rot @ (-c1 / np.linalg.norm(c1)))
    c3 = c2 + 1.50 * (rot.T @ ((c1 - c2) / 1.50))
    template = np.array([c3, c2, c1, -c1, -c2, -c3])
    seed = Atom(label="Li", species="Li", x=Parameter(value=0.5),
                y=Parameter(value=0.5), z=Parameter(value=0.5))
    tors = ([BodyTorsion(name="t", axis=("C1x", "C2x"), moves=["C3x"], angle=0.0)]
            if torsion else [])
    with pytest.warns(UserWarning, match="its origin is on a special position"):
        return add_body(_site_cell([seed]), "chain",
                        ["C3x", "C2x", "C1x", "C1", "C2", "C3"], ["C"] * 6,
                        template, (0.0, 0.0, 0.0), torsions=tors)


def _distances(phase: Phase, rows) -> list[float]:
    """Each row's image distance (Å, to 1e-3), sorted."""
    from rietx.model.geometry import _symop_table, place_code
    from rietx.params.derived import cartesian_frame

    symops = _symop_table(phase.space_group)
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()))

    place = {a.label: j for j, a in enumerate(phase.atoms)}

    def xyz(label):
        a = phase.atoms[place[label]]
        return np.array([a.x.value, a.y.value, a.z.value])
    out = []
    for r in rows:
        rot, t, n = place_code(r.symmetry_j, symops, r.atom_j)
        y = rot @ xyz(r.atom_j) + t + n
        out.append(round(float(np.linalg.norm(m @ (y - xyz(r.atom_i)))), 3))
    return sorted(out)


def _stored_only(monkeypatch):
    """The skip before #1987: a body's molecule is its stored atoms alone."""
    from rietx.model import restraints

    whole = restraints.body_molecules
    monkeypatch.setattr(restraints, "body_molecules",
                        lambda phase: {k: v[:1] for k, v in whole(phase).items()})


def test_a_site_body_gets_no_row_on_its_own_bonds(monkeypatch):
    """#1987: the half chain's own 1.50 Å bond and 2.49 Å 1-3 pair are inside
    its molecule, so neither gets a row under a 3.0 Å minimum; the contacts
    to the neighbouring molecules keep theirs, and the end-of-run search
    names none.  The positive control reads the molecule as the stored atoms
    alone, the skip before the fix, and gets the rows back."""
    from rietx.model.restraints import stale_anti_bump_pairs

    phase = _half_chain()
    assert [a.label for a in phase.atoms] == ["Li", "C3x", "C2x", "C1x"]
    rows = anti_bump_restraints(phase, SITE_RULE, margin=1.0)
    found = _distances(phase, rows)
    assert found == [3.593, 3.919, 3.927]           # neighbouring molecules only
    phase.restraints = rows
    assert stale_anti_bump_pairs(phase) == []
    _stored_only(monkeypatch)
    before = _distances(phase, anti_bump_restraints(phase, SITE_RULE, margin=1.0))
    # the bond through the centre, its 1-3 pair and the two 1-4 pairs
    assert sorted(set(before) - set(found)) == [1.5, 2.487, 3.824]
    assert [round(p[2], 3) for p in stale_anti_bump_pairs(phase)] == [1.5, 2.487]


def test_a_site_body_counts_rows_inside_its_molecule():
    """``body_own_rows`` reads the same molecule: a list built with
    ``exclude_same_body=False`` holds the rows across the centre, and they
    count as the body's own."""
    from rietx.model.restraints import body_own_rows

    phase = _half_chain(torsion=True)
    assert body_own_rows(phase) == {}                          # no anti-bump row
    phase.restraints = anti_bump_restraints(phase, SITE_RULE, margin=1.0)
    assert body_own_rows(phase) == {"chain": 0}
    phase.restraints = anti_bump_restraints(phase, SITE_RULE, margin=1.0,
                                            exclude_same_body=False)
    # the three neighbour rows of the default list, and seven inside the molecule
    assert _distances(phase, phase.restraints) == [
        1.5, 1.5, 1.5, 2.487, 2.487, 3.593, 3.824, 3.824, 3.919, 3.927]
    assert body_own_rows(phase) == {"chain": 7}


def _disordered(group: str | None = "-1") -> Phase:
    """A bent N–C–O unit with its centroid on the P-1 centre, at occupancy 1/2
    in disorder group −1 (CIF core ``_atom_site_disorder_group``): the inverted
    copy is the other orientation, never present beside it."""
    from rietx.crystallography.bodies import body_from_atoms
    from rietx.params.derived import fractional_frame

    cart = np.array([[-1.10, -0.35, 0.10], [0.05, 0.45, -0.05], [1.20, -0.30, 0.05]])
    cart -= cart.mean(axis=0)
    cell = _site_cell([Atom(label="Li", species="Li", x=Parameter(value=0.5),
                            y=Parameter(value=0.5), z=Parameter(value=0.5))])
    frac = cart @ np.asarray(fractional_frame(cell.cell.lengths_angles())).T
    P = Parameter
    atoms = [Atom(label=lab, species=sp, x=P(value=float(f[0])), y=P(value=float(f[1])),
                  z=P(value=float(f[2])), occ=P(value=0.5), disorder_group=group)
             for lab, sp, f in zip(("N1", "C1", "O1"), "NCO", frac, strict=True)]
    phase = _site_cell(atoms)
    body = body_from_atoms(phase, ["N1", "C1", "O1"], "nco", origin=(0.0, 0.0, 0.0))
    return phase.model_copy(update={"rigid_bodies": [body]})


def test_a_disordered_site_body_keeps_its_other_orientation_out_of_its_contacts(
        monkeypatch):
    """The inverted copy of a body disordered across the centre is its other
    orientation, overlapping the stored one, and none of it gets a row.  The
    table builds (the disorder group declares the overlap).  The stored-only
    reading lists the overlap as contacts."""
    phase = _disordered()
    ParameterTable(Structure(phases=[phase]), LAB)
    assert anti_bump_restraints(phase, SITE_RULE, margin=1.0) == []
    _stored_only(monkeypatch)
    before = _distances(phase, anti_bump_restraints(phase, SITE_RULE, margin=1.0))
    assert before == [0.523, 1.047, 1.174, 1.186, 2.347, 2.373]


def test_an_origin_off_its_element_within_the_site_tolerance_is_one_molecule():
    """The table accepts a body origin up to ``SITE_TOL`` (1e-4) off its
    element, and the space group then places the images about the element
    itself.  Measured about the stored origin they would miss by 1.2e-3 Å,
    past the coincidence radius, and the bond through the centre would come
    back; measured about the snapped origin, as ``body_molecules`` does, the
    list is the exact origin's, and the released arm builds."""
    from rietx.crystallography.bodies import place_body_atoms
    from rietx.report.body_misfit import released_arm
    from rietx.schemas.structure import BondRestraint

    exact = _half_chain()
    d = exact.model_dump()
    for c in "xyz":
        d["rigid_bodies"][0]["origin"][c]["value"] = 5e-5
    off = place_body_atoms(Phase.model_validate(d))
    ParameterTable(Structure(phases=[off]), LAB)
    found = _distances(off, anti_bump_restraints(off, SITE_RULE, margin=1.0))
    assert len(found) == 3 and min(found) > 3.5     # neighbouring molecules only
    arm = released_arm(Structure(phases=[off]), "chain")
    assert [(r.atom_i, r.atom_j, round(r.target, 2))
            for r in arm.restraints if isinstance(r, BondRestraint)
            and r.symmetry_j != "."] == [("C1x", "C1x", 1.5)]


def test_a_body_disordered_by_occupancy_alone_restrains_nothing_to_its_image():
    """The overlap check admits a body disordered across its site with no
    disorder group, its occupancies summing to 1 or less.  Its inverted copy
    overlaps it (0.52-1.19 Å), so the released arm brings no image, as for a
    group with a minus prefix; its contacts skip the images either way."""
    from rietx.report.body_misfit import released_arm
    from rietx.schemas.structure import restraint_images

    for group in ("-1", None):
        phase = _disordered(group)
        ParameterTable(Structure(phases=[phase]), LAB)
        assert anti_bump_restraints(phase, SITE_RULE, margin=1.0) == []
        arm = released_arm(Structure(phases=[phase]), "nco")
        assert len(arm.restraints) == 3
        # restraint_images leaves a None out, so count the images too: one a bond, two the angle
        assert [code for r in arm.restraints for *_, code in restraint_images(r)] == ["."] * 4


def _by_the_axis(dx: float, y: float) -> Phase:
    """Mn, and an O ``dx`` off the twofold axis (0, y, 1/4) of C2/c, whose list of
    images is 8 long off the axis and 4 on it, each number from 1 up naming
    another image in the two."""
    P = Parameter
    return Phase(
        name="p", space_group="C 1 2/c 1",
        cell=Cell(a=P(value=9.0), b=P(value=6.0), c=P(value=7.0),
                  alpha=P(value=90.0), beta=P(value=105.0), gamma=P(value=90.0)),
        atoms=[Atom(label="M", species="Mn", x=P(value=0.21), y=P(value=0.12), z=P(value=0.31)),
               Atom(label="O1", species="O", x=P(value=dx), y=P(value=y), z=P(value=0.25),
                    occ=P(value=0.5))])


@pytest.mark.parametrize("op", range(8))
@pytest.mark.parametrize("r0", [3.5, 5.3])
def test_the_closing_search_names_what_entered_when_an_atom_landed(op, r0):
    """Against every image counted by hand.  Read in the axis's list, the row was out
    of range or another contact: at 3.5 Å a contact that was inside from the start
    was reported, at 5.3 Å the two that had entered were not."""
    from itertools import product

    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.model.restraints import (
        _metric_g,
        anti_bump_contact_keys,
        stale_anti_bump_pairs,
    )

    start, answer = _by_the_axis(0.012, 0.285), _by_the_axis(0.0, 0.30)
    rot, tran = phase_orbit_split(start)[1]
    assert (len(rot), len(phase_orbit_split(answer)[1][0])) == (8, 4)
    g = _metric_g(start.cell.lengths_angles())

    def lengths(phase):
        m, o = (np.array([a.x.value, a.y.value, a.z.value]) for a in phase.atoms)
        return {(k, n): float(np.sqrt(d @ g @ d))
                for k in range(8) for n in product(range(-3, 4), repeat=3)
                for d in [rot[k] @ o + tran[k] + n - m]}

    was, now = lengths(start), lengths(answer)
    held = min((d, n) for (k, n), d in now.items() if k == op)
    entered = {round(d, 4) for q, d in now.items()
               if d < r0 <= was[q] and abs(d - held[0]) > 1e-6}
    assert bool(entered) == (r0 == 5.3)
    for phase in (start, answer):
        phase.restraints = [AntiBumpRestraint(
            atom_i="M", atom_j="O1", min_distance=r0, sigma=0.05,
            symmetry_j=f"{op + 1}_{''.join(str(5 + v) for v in held[1])}")]
    found = stale_anti_bump_pairs(
        answer, since=anti_bump_contact_keys(start))
    assert {round(d, 4) for _, _, d, _ in found} == entered


def test_a_landed_atom_leaves_the_rows_inside_its_body_countable():
    """``body_own_rows`` reads each row's code in the group's list: the chain's N1
    sits on the mirror, and a row names one of the 4 images it has off it."""
    from rietx.crystallography.structure_factor import phase_orbit_split
    from rietx.model.restraints import body_own_rows

    def placed(y):
        chain = _chain_phase(0.0, 0.0)
        body = chain.rigid_bodies[0]
        lift = y - next(a for a in chain.atoms if a.label == "N1").y.value
        body.origin.y.value += lift
        for atom in chain.atoms:
            if atom.label in body.atoms:
                atom.y.value += lift
        chain.space_group = "P 1 2/m 1"
        return chain

    on, off = placed(0.0), placed(0.01)
    ops = phase_orbit_split(off)
    n1 = [a.label for a in on.atoms].index("N1")
    assert (len(ops[n1][0]), len(phase_orbit_split(on)[n1][0])) == (4, 2)
    on.restraints = [AntiBumpRestraint(atom_i="O6", atom_j="N1", min_distance=3.0,
                                       sigma=0.05, symmetry_j=f"{k + 1}_555") for k in (0, 3)]
    assert body_own_rows(on) == {"chain": 2}


@pytest.mark.parametrize("off", [0.0, 7.4e-8, 2e-6])
def test_the_twin_of_a_held_contact_is_not_named_when_the_two_meet(off):
    """A solver stops a little off the axis, so the two images that met there differ
    by more than the search's 1e-6 Å.  One was listed, the other came inside in the
    fit, and the report said that the contact the row holds has no row."""
    from rietx.model.restraints import anti_bump_contact_keys, stale_anti_bump_pairs

    start, answer = _by_the_axis(0.012, 0.285), _by_the_axis(off, 0.30)
    rule = {("Mn", "O"): 3.407}
    rows = anti_bump_restraints(start, rule, margin=0.0)
    assert len(rows) < len(anti_bump_restraints(start, rule, margin=0.1))   # a twin is outside
    start.restraints = answer.restraints = rows
    assert stale_anti_bump_pairs(
        answer, since=anti_bump_contact_keys(start)) == []
    assert answer.atoms[1].x.value == off                       # measured on a copy


def test_a_position_written_to_four_decimals_does_not_enter_by_standing_still():
    """0.3333 stands on the threefold axis at 1/3.  The answer is measured on the axis,
    so the start is too, or a contact between the two lengths would seem to come in."""
    from rietx.model.restraints import (
        _metric_g,
        anti_bump_contact_keys,
        stale_anti_bump_pairs,
    )

    P = Parameter
    phase = Phase(
        name="p", space_group="P -3",
        cell=Cell(a=P(value=6.0), b=P(value=6.0), c=P(value=7.0),
                  alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=120.0)),
        atoms=[Atom(label="M", species="Mn", x=P(value=0.3333), y=P(value=0.6667), z=P(value=0.2)),
               Atom(label="O1", species="O", x=P(value=0.35), y=P(value=0.35), z=P(value=0.25))])
    g = _metric_g(phase.cell.lengths_angles())

    def length(x, y):
        d = np.array([0.35 - x, 0.35 - y, 0.05])
        return float(np.sqrt(d @ g @ d))
    on, stored = length(1 / 3, 2 / 3), length(0.3333, 0.6667)
    assert on < stored
    phase.restraints = [AntiBumpRestraint(atom_i="M", atom_j="O1", min_distance=(on + stored) / 2,
                                          sigma=0.05, symmetry_j="1_556")]
    assert len(stale_anti_bump_pairs(phase)) == 1                # it is inside, and has no row
    assert stale_anti_bump_pairs(phase, since=anti_bump_contact_keys(phase)) == []
