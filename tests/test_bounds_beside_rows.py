"""A bound that holds the answer beside an inequality row (issue #2507, WP-2018).

The multiplier test reads a bound's load off the gradient on its own column.
An inequality row on its face adds its share to that gradient and can turn the
sign, so a bound that held the answer read ``at_bound=False``.  Checked here:

* ``lm.minimize``'s active set against the exact one, found by trying every
  subset of limits, on random bounded problems with rows;
* a corner where more limits meet than there are columns, where the load has no
  single split: the limits every split loads hold, the others are undetermined;
* a row the limits already imply leaves the limits' own answer alone;
* a site whose three occupancies are tied to fill it, with only one species in
  the data: the free species on its limit is reported whichever is tied, and
  its profile interval has both ends, the ones the same site gives with Ca tied;
* a species that others' limits stop ends its interval there, and a profile's
  refit starts with every occupancy inside its limits;
* a step returned to in the history gives every interval the fit gave, a held
  phase's among them;
* a tied occupancy that rounds past its limit is stored on the limit, from an
  ordinary fit, a fit started again, a joint one, a series and a declaration,
  and one past it by more than rounding is refused as before;
* ``solver="trf"`` holds no limit of a tie with several sources, and its refusal
  names the solver that does;
* a free row whose limits leave it one value is refused by name before the
  solve, whichever way the limits round, and never from ``set_vary``;
* an undetermined limit reads ``at_bound=None`` in a result, a joint one and a
  history step, and raises no finding.
"""

from __future__ import annotations

import itertools
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.optimize import lm
from rietx.params.vector import AffineTie, ParameterTable, landed
from rietx.strategy.pinned_start import pinned_start, tied_reach

OUT = Path(__file__).parent / "output"


def _exact(A, b, G, g, lo, hi):
    """min ‖Ax − b‖² under Gx + g ≥ 0 and the box: the KKT point by
    enumeration, and which limits its positive multipliers sit on."""
    n = A.shape[1]
    R = np.vstack([G, np.eye(n), -np.eye(n)])
    c = np.concatenate([g, -lo, hi])
    H, q = A.T @ A, A.T @ b
    finite = np.flatnonzero(np.isfinite(c))
    for k in range(n + 1):
        for S in map(list, itertools.combinations(finite, k)):
            K = np.block([[H, -R[S].T], [R[S], np.zeros((k, k))]])
            if np.linalg.matrix_rank(K) < n + k:
                continue
            z = np.linalg.solve(K, np.concatenate([q, -c[S]]))
            x, mu = z[:n], z[n:]
            if (R[finite] @ x + c[finite] >= -1e-9).all() and (mu > 1e-9).all():
                side = np.zeros(n, dtype=int)
                for i in S:
                    if i >= len(G):
                        side[(i - len(G)) % n] = -1 if i < len(G) + n else 1
                return x, side
    raise AssertionError("no KKT point")


def test_the_active_set_is_exact_beside_rows():
    """Every limit that holds is in the set, on its side, and no other is.

    Read off the column's gradient alone, 7 of these 400 problems missed one, of
    155 a limit holds.
    """
    rng = np.random.default_rng(0)
    turned = held = 0
    for _ in range(400):
        n, m = int(rng.integers(2, 5)), int(rng.integers(1, 4))
        A, b = rng.normal(size=(n + 8, n)), rng.normal(size=n + 8) * 2
        # columns in units decades apart: the answer must not depend on them
        unit = 10.0 ** rng.integers(-4, 5, size=n)
        A, G = A * unit, rng.normal(size=(m, n)) * unit
        x0 = rng.normal(size=n) * 0.1 / unit
        g = -(G @ x0) + rng.uniform(0.01, 0.5, m)
        lo = np.where(rng.random(n) < 0.4, x0 - rng.uniform(0.01, 0.6, n) / unit, -np.inf)
        hi = np.where(rng.random(n) < 0.2, x0 + rng.uniform(0.01, 0.6, n) / unit, np.inf)
        # solved in units of 1, where the enumeration's tolerances are read
        _, side = _exact(A / unit, b, G / unit, g, lo * unit, hi * unit)
        out = lm.minimize(
            lambda x, A=A, b=b: A @ x - b, lambda x, A=A: A.copy(), x0, lo=lo, hi=hi,
            inequalities=[lm.LinearInequality(T=G[[i]], c=g[[i]], label=f"r{i}")
                          for i in range(m)], ftol=1e-15)
        assert out.active_mask.tolist() == side.tolist()
        assert not out.active_undetermined.any()
        grad = out.jac.T @ out.fun
        alone = np.where((out.x == lo) & (grad > 0), -1,
                         np.where((out.x == hi) & (grad < 0), 1, 0))
        turned += bool(np.any(alone != side))
        held += bool(np.any(side))
    assert held > 100 and turned > 5, (held, turned)


def _corner(target):
    """½‖x − t‖² under x₀ ≥ 0, x₁ ≤ 1 and x₀ + x₁ ≤ 1, solved at (0, 1),
    where three limits meet over two columns."""
    row = lm.LinearInequality(T=np.array([[-1.0, -1.0]]), c=np.array([1.0]),
                              label="sum")
    out = lm.minimize(lambda x: x - np.asarray(target), lambda x: np.eye(2),
                      np.array([0.0, 1.0]), lo=np.array([0.0, -np.inf]),
                      hi=np.array([np.inf, 1.0]), inequalities=[row])
    assert out.x.tolist() == [0.0, 1.0]
    return out


def test_a_limit_every_split_loads_holds_and_the_others_are_undetermined():
    # pulled down in x₀: only its own limit can hold that, whatever the row
    # takes of x₁'s pull, which is the row's or x₁'s limit's
    out = _corner([-1.0, 2.0])
    assert out.active_mask.tolist() == [-1, 0]
    assert out.active_undetermined.tolist() == [False, True]
    # pulled up a little in x₀: the row has to hold that, and between it and
    # the two limits no load has one value
    out = _corner([0.5, 2.0])
    assert out.active_mask.tolist() == [0, 0]
    assert out.active_undetermined.tolist() == [True, True]


def test_a_row_the_limits_imply_leaves_them_their_load():
    """Γ_L's rows on the X = Y = 0 floor: each reaches only columns on their
    floors, and points the way the floors do, so it holds nothing they do not."""
    rows = lm.LinearInequality(T=np.array([[1.0, 0.1], [1.2, 0.8]]),
                               c=np.zeros(2), label="lorentzian")
    out = lm.minimize(lambda x: x - np.array([-1.0, -2.0]), lambda x: np.eye(2),
                      np.zeros(2), lo=np.zeros(2), hi=np.full(2, np.inf),
                      inequalities=[rows])
    assert out.active_mask.tolist() == [-1, -1]
    assert not out.active_undetermined.any() and out.row_gradient is None
    assert out.active_rows == {}


def test_a_multiplier_solve_that_does_not_finish_is_undetermined(monkeypatch):
    import scipy.optimize

    def capped(*args, **kwargs):
        raise RuntimeError("Maximum number of iterations reached.")

    monkeypatch.setattr(scipy.optimize, "nnls", capped)
    out = _corner([-1.0, 2.0])
    assert out.active_mask.tolist() == [0, 0]
    assert out.active_undetermined.tolist() == [True, True]
    assert out.active_rows is None


# -- the site: three species, occupancies tied to sum to one, Ca alone in the data

SPECIES = ("Zr", "Zn", "Ca")
OCC = "phases.0.atoms.{}.occ"
#: the free species that is not in the data stops here.  Above 0, so it is a
#: ``BOUND_HIT``, whose side a reader has only from the finding's sign
FLOOR = 0.1


def _site(occ):
    def p(v):
        return rx.Parameter(value=v)

    def atom(label, xyz, occupancy, biso):
        return rx.Atom(label=label, species=label, x=p(xyz[0]), y=p(xyz[1]),
                       z=p(xyz[2]), occ=p(occupancy),
                       biso=rx.Parameter(value=biso, unit="A^2"))

    atoms = [atom(e, (0, 0, 0), o, 0.4) for e, o in zip(SPECIES, occ, strict=True)]
    atoms.append(atom("O", (0.5, 0.5, 0.5), 1.0, 0.5))
    return rx.Structure(phases=[rx.Phase(name="s", space_group="F m -3 m",
                                         cell=rx.Cell.cubic(4.2), atoms=atoms)])


def _xray():
    # f(Q) differs in shape between the three, so each occupancy has an esd
    return rx.Instrument.debye_scherrer(wavelength=0.7)


def _counted():
    """The pattern of Ca alone, with counting noise."""
    tt = np.arange(8, 90, 0.03)
    y0 = np.asarray(rx.Refinement(_site((0, 0, 1)), _xray(),
                                  history=False).predict(tt))
    k = 2e4 / y0.max()
    y = np.random.default_rng(0).poisson(y0 * k + 100) / k
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=(np.sqrt(np.maximum(y * k, 1)) / k).tolist())


def _tied_to_fill(tied, *, floored=None, beside=(), history=False):
    """The refinement with species ``tied`` making up the site, its plan, and
    the free species' occupancies, the one not in the data first.  ``floored``
    is the species kept above ``FLOOR``, that one by default."""
    tied = SPECIES.index(tied)
    free = [j for j in range(3) if j != tied]
    structure = _site((0.34, 0.33, 0.33))
    structure.phases.extend(beside)
    ref = rx.Refinement(structure, _xray(), history=history)
    for j in range(3):
        ref.structure.phases[0].atoms[j].occ.min = 0.0
    floor = free[0] if floored is None else SPECIES.index(floored)
    ref.structure.phases[0].atoms[floor].occ.min = FLOOR
    ref.tie(OCC.format(SPECIES[tied]), {OCC.format(SPECIES[j]): -1.0 for j in free}, offset=1.0)
    base = ["phases.*.scale", "instrument.background.c*",
            *(f"phases.{i}.cell.*" for i in range(1, 1 + len(beside)))]
    plan = rx.RefinementPlan(stages=[
        rx.Stage("s", base), rx.Stage("o", base + [OCC.format(SPECIES[j]) for j in free])])
    return ref, plan, [OCC.format(SPECIES[j]) for j in free]


@pytest.fixture(scope="module", params=["Zn", "Zr"], ids=lambda s: f"{s} tied")
def site(request):
    data = _counted()
    ref, plan, free = _tied_to_fill(request.param)
    result = ref.fit(data, plan=plan, telemetry=False)
    OUT.mkdir(exist_ok=True)
    result.plot(OUT / f"bounds_beside_rows_{request.param}_tied.png")
    return ref, result, data, free[0]


def test_the_free_species_on_its_limit_is_reported_whichever_is_tied(site):
    _, result, _, path = site
    row = result.parameter(path)
    assert row.value == FLOOR and row.at_bound is True
    (hit,) = [d for d in result.diagnostics if d.code == "BOUND_HIT"]
    # the sign is the limit's side, positive on a lower one, though the row's
    # share turns the column's own gradient where Zr is the tied species
    assert hit.where == [path] and hit.value > 0.0


def test_its_profile_interval_has_the_end_the_site_gives_with_ca_tied(site):
    """Which species is tied is bookkeeping: the three sum to one either way.
    With Ca tied, raising the limited species lowers Ca and meets no limit.
    With another tied, that one is on its floor and Ca is a free row beside it,
    so a refit from the fit's own values started below the floor and was
    refused: the side ended on ``"error"``."""
    ref, result, data, path = site
    interval = ref.profile_interval(data, path)
    assert interval.one_sided and all(p.error is None for p in interval.points)
    assert interval.lower == FLOOR and interval.lower_stop == "bound"
    assert interval.upper_stop == "threshold" and interval.fit_is_minimum

    label = next(e for e in SPECIES if OCC.format(e) == path)
    twin, plan, _ = _tied_to_fill("Ca", floored=label)
    twin.fit(data, plan=plan, telemetry=False)
    same = twin.profile_interval(data, path)
    assert same.upper_stop == "threshold"
    # over 12 noise draws the two differ by at most 8e-4 of the interval
    assert interval.upper - FLOOR == pytest.approx(same.upper - FLOOR, rel=1e-2)


def test_a_side_the_ties_stop_ends_on_their_limit(site):
    """Ca is at 0.9 with the other two on their limits, so it can go no higher.
    Its own ``max`` says nothing of that, and the pin above it was refused."""
    ref, result, data, _ = site
    interval = ref.profile_interval(data, OCC.format("Ca"))
    assert interval.lower_stop == "threshold" and interval.upper_stop == "bound"
    assert interval.upper == pytest.approx(1.0 - FLOOR, abs=1e-8)
    assert interval.upper >= interval.value
    assert all(p.error is None for p in interval.points)


def test_a_side_walks_to_the_limit_its_ties_set():
    """Ca may not go under 0.8995, so the limited species stops at 0.1005, short
    of the 0.10078 where the data would stop it."""
    data = _counted()
    ref, plan, (path, ca) = _tied_to_fill("Zn")
    ref.structure.phases[0].atoms[2].occ = rx.Parameter(value=0.9, min=0.8995)
    for atom, occ in zip(ref.structure.phases[0].atoms, (FLOOR, 0.0), strict=False):
        atom.occ.value = occ
    ref.fit(data, plan=plan, telemetry=False)
    interval = ref.profile_interval(data, path)
    assert interval.upper_stop == "bound"
    assert interval.upper == pytest.approx(0.1005, abs=1e-8)
    (probe,) = interval.points
    assert probe.value == interval.upper
    assert 0.0 < probe.delta_chi2 < interval.delta_chi2_cut


def _unfitted():
    """Zr at 0.34 and Ca at 0.33, both free, with Zn = 1 - Zr - Ca."""
    ref, _, (path, ca) = _tied_to_fill("Zn")
    ref.set_vary([path, ca], True)
    return ref, path, ca


def test_the_reach_of_a_pin_is_what_the_others_leave_it():
    ref, path, ca = _unfitted()
    tables = ref._scan_tables()
    # up to a full site, with Zn and Ca both at 0.  Down there is no tied limit
    # but Zn's own max, which nobody set
    assert tied_reach(tables, path, 1, unit=0.01) == pytest.approx(0.66, abs=1e-8)
    assert tied_reach(tables, path, -1, unit=0.01) == -np.inf
    # with Ca kept fixed, Zn alone gives way
    assert tied_reach(tables, path, 1, unit=0.01, held=[ca]) == pytest.approx(0.33, abs=1e-8)
    # a row in no tie has none
    assert tied_reach(tables, "phases.0.scale", 1, unit=1.0) == np.inf


def test_a_pins_neighbours_move_only_where_a_limit_needs_them_to():
    ref, path, ca = _unfitted()
    trial = ref._trial()
    trial._pin([path])
    assert pinned_start(trial, path, 0.6, {}) == {path: 0.6}     # Zn takes it
    start = pinned_start(trial, path, 0.9, {})
    assert start == {path: 0.9, ca: pytest.approx(0.1, abs=1e-8)}
    trial.set_values(start)                 # every occupancy inside its limits
    zn = trial.structure.phases[0].atoms[1].occ.value
    assert 0.0 <= zn < 1e-8
    # with Ca pinned too, no free row is left to move
    trial = ref._trial()
    trial._pin([path, ca])
    assert pinned_start(trial, path, 0.9, {}) == {path: 0.9}
    # nothing leaves room for 1.2, and the refusal is the model's as before
    trial = ref._trial()
    trial._pin([path])
    assert pinned_start(trial, path, 1.2, {}) == {path: 1.2}
    with pytest.raises(ValueError, match="its own bounds"):
        trial.set_values({path: 1.2})


def test_a_step_returned_to_gives_the_intervals_the_fit_gave():
    """A limit held beside a row, an absent phase's held cell and a return in
    the history, together.  The step's own record says which side each limit is
    on and what the fit held, so every end comes back to the bit."""
    absent = rx.Phase(
        name="absent", space_group="F m -3 m", cell=rx.Cell.cubic(5.0),
        scale=rx.Parameter(value=1e-6),
        atoms=[rx.Atom(label="Ni", species="Ni", x=rx.Parameter(value=0.0),
                       y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0),
                       occ=rx.Parameter(value=1.0), biso=rx.Parameter(value=0.4))])
    data = _counted()
    ref, plan, (limited, present) = _tied_to_fill("Zr", beside=[absent], history=True)
    fit = ref.fit(data, plan=plan, telemetry=False)
    assert fit.stages[-1].held == ["phases.1.cell.a"]
    paths = [limited, present, "phases.1.scale"]

    def intervals():
        found = [ref.profile_interval(data, p) for p in paths]
        return [(i.lower, i.lower_stop, i.upper, i.upper_stop, i.one_sided,
                 [(p.value, p.chi2) for p in i.points]) for i in found]

    live = intervals()
    assert live[0][:2] == (FLOOR, "bound") and live[0][4]
    assert live[1][1] == "threshold"
    assert live[2][1] == "bound" and live[2][3] == "threshold"
    ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("later", ["phases.0.scale"])]), telemetry=False)
    ref.checkout(fit.node_id)
    ref.report()
    assert intervals() == live


# -- the third state

def _limited_cell():
    """The Ca site alone, its cell edge kept 0.002 Å under the truth."""
    structure = _site((0, 0, 1))
    structure.phases[0].cell = rx.Cell.cubic(4.198)
    structure.phases[0].cell.a.max = 4.198
    return structure


def _cell_fits():
    """A single and a joint fit that both stop on the cell's limit."""
    tt = np.arange(12, 50, 0.02)
    y = np.asarray(rx.Refinement(_site((0, 0, 1)), _xray(),
                                 history=False).predict(tt)) + 1.0
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.full(len(tt), 0.01 * y.max()).tolist())
    plan = rx.RefinementPlan(stages=[
        rx.Stage("cell", ["phases.*.scale", "phases.*.cell.*",
                          "instrument.background.c*"])])
    single = rx.Refinement(_limited_cell(), _xray(), history=False).fit(
        data, plan=plan, telemetry=False)
    joint = rx.refine_joint([data, data], _limited_cell(),
                            [_xray(), _xray()], plan=plan)
    return single, joint


def test_an_undetermined_limit_reads_none_and_raises_no_finding(monkeypatch):
    """What the driver cannot split reaches the row as ``None``, on a single
    fit and a joint one.  Marked by hand: the limit here is an ordinary one."""
    path = "phases.0.cell.a"
    for result in _cell_fits():
        assert result.parameter(path).at_bound is True
        assert "BOUND_HIT" in {d.code for d in result.diagnostics}

    solve = lm._limits_holding

    def unsplit(*args):
        active, _, rows = solve(*args)
        return np.zeros_like(active), active != 0, rows

    monkeypatch.setattr(lm, "_limits_holding", unsplit)
    for result in _cell_fits():
        assert result.parameter(path).at_bound is None
        others = [p.at_bound for p in result.parameters
                  if ".cell." not in p.path and p.vary]
        assert others and not any(others) and None not in others
        assert "BOUND_HIT" not in {d.code for d in result.diagnostics}


def test_a_step_does_not_call_a_limit_beside_a_row_clear(monkeypatch):
    """A history step stores its findings and not its gradient.  A column on
    its limit that a row reaches, and that no finding names, has no answer."""
    import importlib

    refine = importlib.import_module("rietx.refine")
    row = lm.LinearInequality(T=np.array([[1.0, 1.0, 0.0, 1.0]]), c=np.zeros(1),
                              label="row")
    monkeypatch.setattr(refine, "model_inequalities", lambda *a: [row])
    names = ["on_limit", "inside", "elsewhere", "held"]
    table = SimpleNamespace(
        free_paths=names, x0=lambda: np.array([0.0, 0.5, 0.0, 0.7]),
        bounds=lambda: (np.zeros(4), np.full(4, np.inf)))
    node = SimpleNamespace(
        action=SimpleNamespace(kind="stage"),
        diagnostics=[SimpleNamespace(code="CONSTRAINT_ACTIVE", where=["held"])])
    result = SimpleNamespace(qpa=None, parameters=[
        SimpleNamespace(path=p, at_bound=None) for p in names])
    refine._bounds_from_step(result, None, table, node)
    assert [r.at_bound for r in result.parameters] == [None, False, False, True]


# -- a tied value that rounds past its limit

#: Zn = 1 - 0.5·Zr - 1.5·Ca, on a site that starts full, so the solve ends
#: with Zn on its floor of 0 give or take a rounding.  Which side of it, for
#: which start, is the platform's
COEFFS = (0.5, 1.5)
STARTS = (0.2, 0.3, 0.6)


def _full_site(zr):
    structure = _site((zr, 0.0, (1.0 - COEFFS[0] * zr) / COEFFS[1]))
    for atom in structure.phases[0].atoms[:3]:
        atom.occ.min = 0.0
    return structure


def _fill(ref, offset=1.0):
    ref.tie(OCC.format("Zn"), {OCC.format("Zr"): -COEFFS[0], OCC.format("Ca"): -COEFFS[1]},
            offset=offset)


BASE = ["phases.*.scale", "instrument.background.c*"]
FULL_PLAN = rx.RefinementPlan(stages=[
    rx.Stage("s", BASE), rx.Stage("o", BASE + [OCC.format("Zr"), OCC.format("Ca")])])


@pytest.fixture
def rounded_past(monkeypatch):
    """Every write-back reads Zn one rounding of 1 under its floor, wherever
    the solve left it on that floor.  Returns the table of each one."""
    tables, commit = [], ParameterTable.commit

    def past(table, theta):
        def decode(at):
            values = ParameterTable.decode(table, at)
            if abs(values.get(OCC.format("Zn"), 1.0)) < 1e-8:
                values[OCC.format("Zn")] = -(2.0 ** -54)
                tables.append(table)
            return values

        table.decode = decode
        try:
            return commit(table, theta)
        finally:
            del table.decode

    monkeypatch.setattr(ParameterTable, "commit", past)
    return tables


def _ends_on_its_floor(data):
    """Each start's fit, and one from its own answer, with Zn on its limit."""
    for zr in STARTS:
        ref = rx.Refinement(_full_site(zr), _xray(), history=False)
        _fill(ref)
        for _ in range(2):
            result = ref.fit(data, plan=FULL_PLAN, telemetry=False)
            zn = result.parameter(OCC.format("Zn"))
            assert ref.structure.phases[0].atoms[1].occ.value == zn.value
            assert 0.0 <= zn.value < 1e-8
            # the limit is reported the same whichever side the rounding fell
            assert zn.at_bound is True
            assert "FLOOR_HIT" in {d.code for d in result.diagnostics
                                   if OCC.format("Zn") in d.where}
            yield zn.value


def test_a_fit_ends_on_a_tied_limit_whichever_way_it_rounds():
    assert len(list(_ends_on_its_floor(_counted()))) == 2 * len(STARTS)


def test_a_fit_that_rounds_past_a_tied_limit_ends_on_it(rounded_past):
    """The fit was lost: the write-back refused -5.6e-17 on a floor of 0."""
    for value in _ends_on_its_floor(_counted()):
        assert rounded_past and value == 0.0
        rounded_past.clear()


def test_a_source_on_the_end_of_its_window_puts_the_tied_value_on_its_limit():
    """With one source the box holds the tied value, and the default driver
    stops on its end exactly.  c·(d/c) is not d, so Zr = d - c·Ca is under 0
    there for one tie in 17, and each such fit was refused."""
    past = 0
    for c in np.arange(301, 401) / 1000:
        structure = _site((0.1, 0.0, 0.1))
        structure.phases[0].atoms[0].occ.min = 0.0
        table = ParameterTable(structure, _xray())
        table.set_vary([OCC.format("Ca")], True)
        table.set_tie(OCC.format("Zr"), AffineTie(terms=((OCC.format("Ca"), -c),), const=0.2))
        theta = table.bounds()[1]
        past += table.decode(theta)[OCC.format("Zr")] < 0.0
        table.commit(theta)
        table.apply_to_models(structure, _xray())
        assert 0.0 <= structure.phases[0].atoms[0].occ.value < 1e-15
    assert past > 0


def _joint_and_series(data):
    """Zn of a joint fit, then of each pattern of a series."""
    joint = rx.joint.JointRefinement(_full_site(STARTS[0]), [_xray(), _xray()])
    _fill(joint)
    yield joint.fit([data, data], plan=FULL_PLAN).parameter(OCC.format("Zn")).value

    series = rx.SequentialRefinement(_full_site(STARTS[0]), _xray()).fit(
        [data] * 3, plan=FULL_PLAN, constrain=lambda i, ref: _fill(ref))
    assert [e.status for e in series.entries] == ["converged"] * 3
    yield from series.trajectory(OCC.format("Zn")).value


def test_a_joint_fit_and_a_series_end_on_a_tied_limit_too():
    values = list(_joint_and_series(_counted()))
    assert len(values) == 4 and all(0.0 <= v < 1e-8 for v in values)


def test_a_joint_fit_and_a_series_that_round_past_it_end_on_it_too(rounded_past):
    values = _joint_and_series(_counted())
    assert next(values) == 0.0
    assert len({id(t) for t in rounded_past}) == 2      # one table a pattern
    rounded_past.clear()
    assert list(values) == [0.0] * 3
    assert len({id(t) for t in rounded_past}) >= 3


def test_a_full_site_takes_its_tie_whatever_the_split_rounds_to():
    """``1 - 0.7 - 0.3`` is 5.6e-17 and ``1 - 0.9 - 0.1`` is -2.8e-17, so 40 of
    these 199 declarations were refused, and formulas on the same split."""
    under = 0
    for zr in np.arange(1, 200) / 200:
        ca = round(1.0 - zr, 3)
        under += 1.0 - zr - ca < 0.0
        ref = rx.Refinement(_site((float(zr), 0.0, ca)), _xray(), history=False)
        for atom in ref.structure.phases[0].atoms[:3]:
            atom.occ.min = 0.0
        ref.tie(OCC.format("Zn"), {OCC.format("Zr"): -1.0, OCC.format("Ca"): -1.0}, offset=1.0)
        assert 0.0 <= ref.structure.phases[0].atoms[1].occ.value < 1e-15
    assert under > 20

    ref = rx.Refinement(_site((0.3, 0.3, 0.4)), _xray(), history=False)
    ref.structure.phases[0].atoms[1].occ.min = 0.0
    ref.add_variable("a", 0.3)
    ref.add_variable("b", 0.3)
    ref.tie(OCC.format("Zn"), expression="1 - a - b")
    for a in np.arange(1, 100) / 100:
        ref.set_values({"vars.a": float(a), "vars.b": round(1.0 - a, 2)})
        assert 0.0 <= ref.structure.phases[0].atoms[1].occ.value < 1e-15


def test_a_value_past_its_limit_by_more_than_rounding_is_refused():
    assert landed(-5.6e-17, 0.0, 1.0, 2.0) == 0.0
    assert landed(1.0 + 2.3e-16, 0.0, 1.0, 2.0) == 1.0
    assert landed(-1e-11, 0.0, 1.0, 2.0) == -1e-11
    assert landed(0.3, 0.0, 1.0, 2.0) == 0.3
    # a formula with an infinite slope has no size to measure rounding by
    assert landed(-0.1, 0.0, 1.0, np.inf) == -0.1
    # rounding is measured by the terms: these are small, and so is it
    assert landed(-1e-17, 0.0, 1.0, 1e-9) == -1e-17

    ref = rx.Refinement(_full_site(0.5), _xray(), history=False)
    with pytest.raises(ValueError, match="outside its bounds"):
        _fill(ref, offset=1.0 - 1e-11)
    _fill(ref)
    with pytest.raises(ValueError, match="its own bounds"):
        ref.set_values({OCC.format("Zr"): 0.5 + 1e-10})


def _half_and_half():
    """Zr and Ca half each, with noise that puts Zn 5 % under 0."""
    tt = np.arange(8, 90, 0.03)
    y0 = np.asarray(rx.Refinement(_site((0.5, 0, 0.5)), _xray(),
                                  history=False).predict(tt))
    k = 2e4 / y0.max()
    y = np.random.default_rng(0).poisson(y0 * k + 100) / k
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=(np.sqrt(np.maximum(y * k, 1)) / k).tolist())


def _sum_to_one(occ, solver, free, fit=rx.Refinement, instrument=None):
    """Zn = 1 - Zr - Ca, each species' floor 0, and a plan whose second stage
    frees the species ``free``."""
    structure = _site(occ)
    for atom in structure.phases[0].atoms[:3]:
        atom.occ.min = 0.0
    ref = fit(structure, instrument or _xray(), solver=solver)
    ref.tie(OCC.format("Zn"), {OCC.format("Zr"): -1.0, OCC.format("Ca"): -1.0}, offset=1.0)
    return ref, rx.RefinementPlan(stages=[
        rx.Stage("s", BASE), rx.Stage("o", BASE + [OCC.format(SPECIES[j]) for j in free])])


def _joint(occ, solver, free):
    return _sum_to_one(occ, solver, free, rx.joint.JointRefinement,
                       [_xray(), _xray()])


def _stages(ref):
    return [n.action.name for n in ref.history.nodes.values()
            if n.action.kind == "stage"]


def test_trf_finishes_past_a_shared_limit_and_says_which_solver_holds_it():
    data, start = _half_and_half(), (0.34, 0.33, 0.33)
    ref, plan = _sum_to_one(start, "trf", (0, 2))
    single = ref.fit(data, plan=plan, telemetry=False)
    assert _stages(ref) == ["s", "o"]
    # the model holds the floor and the result the value (WP-2156)
    assert ref.structure.phases[0].atoms[1].occ.value == 0.0

    joint, plan = _joint(start, "trf", (0, 2))
    for result in (single, joint.fit([data, data], plan=plan)):
        zn = result.parameter(OCC.format("Zn"))
        assert zn.value < -0.01 and zn.stderr > 0
        (said,) = [d for d in result.diagnostics if d.code == "PARAMETRIC_OUT_OF_RANGE"]
        assert said.where == [OCC.format("Zn")] and "solver='lm'" in said.suggestion
        assert "variable of its own" not in said.suggestion

    ref, plan = _sum_to_one(start, "lm", (0, 2))        # what it says to do
    zn = ref.fit(data, plan=plan, telemetry=False).parameter(OCC.format("Zn"))
    assert 0.0 <= zn.value < 1e-8 and zn.at_bound is True


def test_an_edit_past_a_shared_limit_is_refused():
    ref, _ = _sum_to_one((0.5, 0.0, 0.5), "trf", (0, 2))
    ref.set_vary([OCC.format("Zr"), OCC.format("Ca")], True)
    with pytest.raises(ValueError, match="its own bounds") as said:
        ref.set_values({OCC.format("Zr"): 0.6})
    assert OCC.format("Zn") in str(said.value)
    assert ref.structure.phases[0].atoms[0].occ.value == 0.5


@pytest.mark.parametrize(("solver", "exact"), [("lm", None), ("lm", 1), ("trf", None)])
def test_a_free_row_with_no_room_is_refused_by_name(solver, exact, monkeypatch):
    """At every size: past ``BVLS_MAX_COLUMNS`` columns, here lowered to 1, the
    step takes equal limits, and the row came back as a refined one."""
    if exact is not None:
        monkeypatch.setattr("rietx.optimize.lm.BVLS_MAX_COLUMNS", exact)
    data = _counted()
    # a full site of Zr, and the stage frees Ca without it
    ref, plan = _sum_to_one((1.0, 0.0, 0.0), solver, (2,))
    with pytest.raises(ValueError) as said:
        ref.fit(data, plan=plan, telemetry=False)
    text = str(said.value)
    assert text.startswith(f"stage 'o' frees {OCC.format('Ca')}, whose limits leave it")
    assert f"{OCC.format('Zr')} is fixed in this stage. Free {OCC.format('Zr')} too" in text
    assert _stages(ref) == ["s"]

    joint, plan = _joint((1.0, 0.0, 0.0), solver, (2,))
    with pytest.raises(ValueError, match=f"frees {OCC.format('Ca')}.*in pattern 0"):
        joint.fit([data, data], plan=plan)

    # no tie, and equal limits
    ref = rx.Refinement(_site((0.5, 0, 0.5)), _xray(), history=False, solver=solver)
    ref.structure.phases[0].cell.a = rx.Parameter(value=4.2, min=4.2, max=4.2)
    with pytest.raises(ValueError, match=r"cell\.a, .*\[4\.2, 4\.2\]\. Widen"):
        ref.fit(data, plan=rx.RefinementPlan(stages=[
            rx.Stage("c", BASE + ["phases.*.cell.*"])]), telemetry=False)


def test_freeing_the_partner_gives_the_row_its_room():
    ref, plan = _sum_to_one((1.0, 0.0, 0.0), "lm", (0, 2))
    result = ref.fit(_counted(), plan=plan, telemetry=False)
    assert result.parameter(OCC.format("Ca")).value > 0.99


def _meeting(z, *, zn_floor=0.0):
    """Zr at ``z`` on a floor of ``z``, Ca at 1 - z, and Zn what they leave."""
    table = ParameterTable(_site((z, 0.0, 1.0 - z)), _xray())
    for j, floor in enumerate((z, zn_floor, 0.0)):
        table.entries[table._paths[OCC.format(SPECIES[j])]].lo = floor
    table.set_tie(OCC.format("Zn"), AffineTie(
        terms=((OCC.format("Zr"), -1.0), (OCC.format("Ca"), -1.0)), const=1.0))
    return table


def test_limits_that_meet_contradict_nothing_whichever_way_they_round():
    """A rounding made the two limits cross for some of these, and ``set_vary``
    then called them irreconcilable, before Ca could be freed too."""
    crossed = 0
    for z in np.arange(1, 100) / 100:
        crossed += z > 1.0 - (1.0 - z)
        table = _meeting(float(z))
        table.set_vary([OCC.format("Zr")], True)
        (lo,), (hi,) = table.bounds()
        assert lo <= z <= hi and hi - lo < 1e-15
        table.set_vary([OCC.format("Ca")], True)
        assert table.bounds()[1][0] == pytest.approx(1.0)
    assert crossed

    with pytest.raises(ValueError, match="cannot be reconciled"):
        _meeting(0.4, zn_floor=0.1).set_vary([OCC.format("Zr")], True)
