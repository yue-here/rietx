"""A soft restraint on a formula, the field's "penalty" (WP-1995 task 6, #1492).

`ExpressionRestraint` lives on `Structure.restraints` beside `LinearRestraint`
and compiles to one row √w·(f(p) − target)/σ in the soft-restraint block.

The answers here are known in closed form.  Named variables the pattern does
not read are placed by the rows alone, so two formulas have one root and two
measurements of one variable have a weighted mean with its esd.  A cell edge
the data do read lands where its own quadratic and the row's balance.  The
hinge runs on a synthetic ramp whose cell follows an equation, the case the
row exists for: a formula equation does not hold its target's bounds.
"""

from __future__ import annotations

import warnings

import numpy as np
import pytest

import rietx as rx
from rietx import ExpressionRestraint, LinearRestraint, PatternData, Refinement, Stage
from rietx.model.forward import compile_model
from rietx.model.restraints import (
    restraint_partials,
    restraint_residual,
    summarise_restraints,
)
from rietx.params.vector import ParameterTable
from rietx.schemas.structure import Structure, ValueRestraint
from tests.test_linear_restraint import (
    SEPARATE,
    TT,
    _fcc,
    _instrument,
    _pair,
    _pattern,
)

A0 = "phases.0.cell.a"
SCALES = Stage("scales", ["phases.*.scale", "instrument.background.*"])
CELLS = Stage("cells", ["phases.*.scale", "instrument.background.*", "phases.*.cell.a"])
#: Tight, since these rows weigh little against 5000 counts: the default ftol is
#: read on the whole cost and would stop them 0.04 esd short.
VARS = Stage("vars", ["vars.*", "instrument.background.*"], ftol=1e-13)


@pytest.fixture(scope="module")
def pattern():
    return _pattern(SEPARATE)


def _ref(rows=(), variables=None, cells=SEPARATE) -> Refinement:
    ref = Refinement(_pair(cells, restraints=rows), _instrument(), history=False)
    for name, value in (variables or {}).items():
        ref.add_variable(name, value)
    return ref


def _values(result) -> dict:
    return {p.path: p.value for p in result.parameters}


def _row(expression, sigma=1.0, **kw) -> ExpressionRestraint:
    return ExpressionRestraint(expression=expression, sigma=sigma, **kw)


# ----------------------------------------------------------------------
# the schema
# ----------------------------------------------------------------------
def test_the_row_round_trips_beside_a_linear_one():
    """The two kinds are told apart by their fields, whatever their order."""
    rows = [_row("max(0, a - 3.7) + q", 0.01, paths={"a": A0}, target=0.1,
                 weight=2.0, label="edge"),
            LinearRestraint(terms=[("phases.0.scale", 1.0)], sigma=1.0)]
    s = _pair(SEPARATE, restraints=rows)
    back = Structure.model_validate_json(s.model_dump_json())
    assert back == s and [type(r) for r in back.restraints] == [
        ExpressionRestraint, LinearRestraint]


@pytest.mark.parametrize("kw, match", [
    ({"expression": "a -"}, "a -"),
    ({"expression": "2 + 2"}, "reads no parameter"),
    ({"expression": "a", "paths": {"b": A0}}, "does not use"),
    ({"expression": "a", "paths": {"a": "phases.*.cell.a"}}, "not a glob"),
    ({"expression": "a", "target": float("nan")}, "finite"),
    ({"expression": "a", "sigma": 0.0}, "greater than 0"),
    ({"expression": "a", "weight": -1.0}, "greater than or equal to 0"),
])
def test_a_malformed_row_is_refused(kw, match):
    with pytest.raises(ValueError, match=match):
        ExpressionRestraint(**{"sigma": 1.0, **kw})


@pytest.mark.parametrize("text, fix", [
    ("max(0, phases.0.cell.a - 9.4)", "paths={'a': 'phases.0.cell.a'}"),
    ("phases.0.atoms.B.biso", "paths={'biso': 'phases.0.atoms.B.biso'}"),
    ("vars.mu - 1", "write mu: "),
    ("phases.*.cell.a", "paths={'a': 'phases.0.cell.a'} (one entry, not a glob)"),
    ("pattern.3.phases.0.cell.a", "paths={'a': 'phases.0.cell.a'}. A joint fit reads"),
])
def test_a_path_typed_in_the_formula_is_answered_with_the_paths_map(text, fix):
    """The likeliest slip, since every sibling restraint takes a dot-path."""
    with pytest.raises(ValueError, match="a name in a formula has no dots") as err:
        _row(text)
    assert fix in str(err.value)


def test_the_paths_map_the_refusal_gives_is_accepted():
    with pytest.raises(ValueError) as err:
        _row("max(0, phases.0.cell.a - 9.4)")
    assert f"paths={{'a': '{A0}'}}" in str(err.value)
    assert _row("max(0, a - 9.4)", paths={"a": A0})._named_paths() == [A0]


def test_a_row_naming_a_phase_the_structure_lacks_is_refused():
    with pytest.raises(ValueError, match="expression restraint 0 names phases.2.cell.a"):
        _pair(SEPARATE, restraints=[_row("a", paths={"a": "phases.2.cell.a"})])


def test_a_row_naming_an_atom_the_structure_lacks_is_refused(pattern):
    row = _row("b", paths={"b": "phases.0.atoms.O4.biso"})
    with pytest.raises(ValueError, match="phases.0.atoms.O4.biso"):
        _ref([row]).run_stage(pattern, SCALES)


# ----------------------------------------------------------------------
# the row and its derivative
# ----------------------------------------------------------------------
@pytest.mark.parametrize("text", [
    "x*y - y^2/3", "exp(-x)*sin(y) + sqrt(x^2 + y^2)", "max(x - 3, 9 - y) + log(x)",
    "x + x*x"])
def test_the_partials_are_the_formulas_own(text):
    """Against a central difference of the row, in each entry's own units.

    ``x`` and ``y`` are cell edges near 3.6, where every formula is smooth, so
    the difference's error is O(h²) with h = 1e-5 and rounding near 1e-10."""
    row = _row(text, 0.02, paths={k: v for k, v in
                                  {"x": A0, "y": "phases.1.cell.a"}.items() if k in text},
               target=0.3, weight=2.5)
    s = _pair(SEPARATE, restraints=[row])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="rietveld")
    table = ParameterTable(s, _instrument())
    values = table.decode(table.x0())
    got = restraint_partials(model.restraints, values, table)
    h = 1e-5
    for path in row.paths.values():
        up, dn = ({**values, path: values[path] + d} for d in (h, -h))
        fd = (restraint_residual(model.restraints, up)[0]
              - restraint_residual(model.restraints, dn)[0]) / (2 * h)
        assert got[0, table._paths[path]] == pytest.approx(fd, rel=1e-8)
    assert np.count_nonzero(got) == len(row.paths)


def test_two_names_on_one_entry_add_their_partials():
    s = _pair(SEPARATE, restraints=[_row("p*q", paths={"p": A0, "q": A0})])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="rietveld")
    table = ParameterTable(s, _instrument())
    got = restraint_partials(model.restraints, table.decode(table.x0()), table)
    assert got[0, table._paths[A0]] == pytest.approx(2 * SEPARATE[0], rel=1e-15)


def test_a_linear_formula_is_the_linear_restraint(pattern):
    """The same statement in both kinds is the same row and the same fit."""
    lin = LinearRestraint(terms=[("phases.0.cell.a", 2.0), ("phases.1.cell.a", -1.0)],
                          target=3.70, sigma=1e-4)
    exp = _row("2*a - b", 1e-4, paths={"a": A0, "b": "phases.1.cell.a"}, target=3.70)
    one, two = (_ref([r]).run_stage(pattern, CELLS) for r in (lin, exp))
    for path, value in _values(one).items():
        assert _values(two)[path] == pytest.approx(value, rel=1e-9), path
    assert two.restraints.rows[0].kind == "expression"
    assert two.restraints.rows[0].computed == pytest.approx(
        one.restraints.rows[0].computed, rel=1e-9)


# ----------------------------------------------------------------------
# closed-form answers
# ----------------------------------------------------------------------
def test_two_formulas_meet_at_their_common_root(pattern):
    """p·q = 6 and p − q = 1 have one positive root, p = 3 and q = 2."""
    r = _ref([_row("p*q", 0.01, target=6.0), _row("p - q", 0.01, target=1.0)],
             {"p": 4.0, "q": 1.0}).run_stage(pattern, VARS)
    got = _values(r)
    assert got["vars.p"] == pytest.approx(3.0, abs=1e-7)
    assert got["vars.q"] == pytest.approx(2.0, abs=1e-7)


def test_two_rows_on_one_variable_give_the_weighted_mean(pattern):
    """1.0 ± 0.1 and 2.0 ± 0.2 combine to Σx/σ²/Σ1/σ² = 1.2, and ``weight``
    multiplies 1/σ²: weight 4 on the second row makes the two equal, 1.5."""
    for weight, mean in ((1.0, 1.2), (4.0, 1.5)):
        r = _ref([_row("p", 0.1, target=1.0), _row("p", 0.2, target=2.0, weight=weight)],
                 {"p": 5.0}).run_stage(pattern, VARS)
        assert _values(r)["vars.p"] == pytest.approx(mean, abs=1e-9)
        assert r.restraints.restraint_chi2 == pytest.approx(
            ((mean - 1) / 0.1) ** 2 + weight * ((mean - 2) / 0.2) ** 2, rel=1e-6)


def test_a_cell_lands_where_the_data_and_the_row_balance(pattern):
    """The data alone give a₀ ± s, so a row on the volume a³ moves the edge to
    the minimum of ((a − a₀)/s)² + ((a³ − V)/σ)², a root found here by hand.

    s is the esd before the χ²_red (``Statistics.chi2``) and Bérar-Lelann scaling, which the row's
    fixed 1/σ never sees."""
    free = _ref().run_stage(pattern, CELLS)
    p = next(p for p in free.parameters if p.path == A0)
    st = free.statistics
    s = p.stderr / (np.sqrt(st.chi2) * st.esd_inflation)
    volume = (p.value + 4 * s) ** 3
    sigma = 3 * p.value ** 2 * s          # one esd of the edge, as a volume
    r = _ref([_row("a^3", sigma, paths={"a": A0}, target=volume)]).run_stage(pattern, CELLS)

    def slope(a):
        return (a - p.value) / s ** 2 + 3 * a * a * (a ** 3 - volume) / sigma ** 2

    lo, hi = p.value, p.value + 4 * s
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        lo, hi = (mid, hi) if slope(mid) < 0 else (lo, mid)
    assert (lo - p.value) / s == pytest.approx(2.0, abs=0.01)     # halfway, by design
    assert (_values(r)[A0] - lo) / s == pytest.approx(0.0, abs=0.03)
    # the row is no observation: out of the count, and Rwp is the data's alone
    assert r.statistics.n_points == st.n_points
    assert r.statistics.rwp > st.rwp


def test_a_sigma_over_the_esds_own_scaling_combines_two_measurements(pattern):
    """What the guide's § Choose sigma says to give, where it matters.

    The file's σ is half the scatter, so χ² is near 4 and every esd carries
    F = √χ²·inflation.  The rows are weighed unscaled, and the whole covariance
    is multiplied by F after.  So σ = u/F gives the inverse-variance mean of the
    pattern's a₀ ± s and the outside a₀ + 3s ± s, with that mean's esd, and σ = u
    leaves the outside value too light: 1/(1 + F²) of the way, not a half."""
    y = np.asarray(pattern.intensity)
    tight = PatternData(two_theta=pattern.two_theta, intensity=pattern.intensity,
                        sigma=(0.5 * np.sqrt(np.maximum(y, 1.0))).tolist())

    def edge(rows):
        ref = _ref(rows)
        ref.run_stage(tight, SCALES)
        ref.run_stage(tight, CELLS)
        r = ref.run_stage(tight, CELLS)
        return next(p for p in r.parameters if p.path == A0), r.statistics

    free, st = edge([])
    F = np.sqrt(st.chi2) * st.esd_inflation
    assert F > 1.8
    s = free.stderr
    known = {"paths": {"a": A0}, "target": free.value + 3 * s}
    scaled, _ = edge([_row("a", s / F, **known)])
    assert (scaled.value - free.value) / s == pytest.approx(1.5, abs=0.03)
    assert scaled.stderr / s == pytest.approx(np.sqrt(0.5), rel=0.02)
    plain, _ = edge([_row("a", s, **known)])
    assert (plain.value - free.value) / s == pytest.approx(3 / (1 + F * F), abs=0.03)


def test_a_trial_step_outside_the_domain_is_only_a_rejected_step(pattern):
    """log(p) pulled from p = 5 to −2: a full first step lands at p < 0."""
    r = _ref([_row("log(p)", 0.01, target=-2.0)], {"p": 5.0}).run_stage(pattern, VARS)
    assert _values(r)["vars.p"] == pytest.approx(np.exp(-2.0), rel=1e-6)


# ----------------------------------------------------------------------
# off means off
# ----------------------------------------------------------------------
@pytest.mark.parametrize("rows, stage", [
    ([_row("a", 1e-6, paths={"a": A0}, target=9.0, weight=0.0)], CELLS),
    ([_row("a", 1e-6, paths={"a": A0}, target=9.0)],
     Stage("cells", list(CELLS.turn_on), restraint_weight_scale=0.0)),
    ([_row("max(0, a - 3.9)", 1e-6, paths={"a": A0})], CELLS),
])
def test_a_row_that_pulls_nothing_moves_nothing(pattern, rows, stage):
    """Weight 0, c_w = 0 and a hinge on its flat side leave the fit where it was,
    to the rounding a row of zeros adds to a sum.  Without a row there is no
    block at all, which the goldens hold bit for bit."""
    bare = _ref().run_stage(pattern, CELLS)
    held = _ref(rows).run_stage(pattern, stage)
    assert _values(held) == pytest.approx(_values(bare), rel=1e-9)
    assert held.statistics.rwp == pytest.approx(bare.statistics.rwp, rel=1e-12)


def test_the_row_is_rietveld_only():
    s = _pair(SEPARATE, restraints=[_row("a", paths={"a": A0})])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="lebail")
    assert model.restraints is None


# ----------------------------------------------------------------------
# refused before any work
# ----------------------------------------------------------------------
def _nonesuch():
    return ValueRestraint(path="phases.0.cel.a", target=1.0, sigma=1.0)


@pytest.mark.parametrize("row, match", [
    (_row("wdth"), "no declared variable.*did you mean 'width'"),
    (_row("a", paths={"a": "phases.0.cel.a"}), "phases.0.cel.a.*did you mean"),
    (_row("log(a - 9)", paths={"a": A0}), "the value nan.*a = 3.615"),
    (_row("sqrt(max(0, a - 9))", paths={"a": A0}), "no finite slope in a"),
])
def test_an_unusable_row_is_refused_before_the_fit(pattern, row, match):
    """By ``fit``, by ``run_stage`` and by a joint fit, with no event emitted."""
    events: list = []
    for run in ("fit", "run_stage"):
        ref = _ref([row], {"width": 1.0})
        with pytest.raises(ValueError, match=match):
            if run == "fit":
                ref.fit(pattern, plan="mccusker_default", events=events.append)
            else:
                ref.run_stage(pattern, CELLS, events=events.append)
    joint = rx.JointRefinement(_pair(SEPARATE, restraints=[row]),
                               [_instrument(), _instrument()])
    joint.add_variable("width", 1.0)
    with pytest.raises(ValueError, match=match):
        joint.fit([pattern, pattern], plan="mccusker_default", events=events.append)
    # run_stage opens its record before it builds the table; it runs no stage
    assert not [e for e in events if e.kind in ("stage_start", "iteration")]


def test_the_sibling_kinds_refuse_an_unknown_path_there_too(pattern):
    """A ``ValueRestraint`` on a name the table lacks raised a bare KeyError
    from inside the first stage; it and the linear row now name themselves."""
    s = _pair(SEPARATE)
    s.phases[1].restraints = [_nonesuch()]
    ref = Refinement(s, _instrument(), history=False)
    with pytest.raises(ValueError, match="value restraint 0 of phase 'Ni' names "
                                         "phases.0.cel.a.*did you mean"):
        ref.fit(pattern, plan="mccusker_default")


ALPHA = "phases.0.cell.alpha"


@pytest.mark.parametrize("row, what", [
    (_row("al", paths={"al": ALPHA}, target=90.0), "expression restraint 0"),
    (LinearRestraint(terms=[(ALPHA, 1.0)], target=90.0, sigma=1.0), "linear restraint 0"),
    (ValueRestraint(path=ALPHA, target=90.0, sigma=1.0), "value restraint 0 of phase 'Cu'"),
])
def test_a_row_the_model_fixes_is_kept_with_a_warning(pattern, row, what):
    """Warned about and not refused: one script may carry the row through a
    cubic parent and a rhombohedral child (the blind check, WP-1995)."""
    ref = _ref([] if isinstance(row, ValueRestraint) else [row])
    if isinstance(row, ValueRestraint):
        ref.structure.phases[0].restraints = [row]
    with pytest.warns(UserWarning, match=f"{what}.*only values the model fixes"):
        r = ref.run_stage(pattern, SCALES)
    assert r.restraints.rows[0].computed == 90.0


def test_a_formula_that_reads_one_movable_name_says_nothing(pattern):
    row = _row("a*cos(al)", 1e-3, target=3.0, paths={"a": A0, "al": ALPHA})
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        r = _ref([row]).run_stage(pattern, SCALES)
    assert r.restraints.n_restraints == 1


# ----------------------------------------------------------------------
# carried, stored and restated
# ----------------------------------------------------------------------
def test_the_row_follows_its_phase_through_an_edit():
    rows = [_row("a + q", paths={"a": A0}), _row("b", paths={"b": "phases.1.cell.a"})]
    ref = _ref(rows, {"q": 1.0})
    edited = ref.structure.model_copy(update={"phases": [ref.structure.phases[1]]})
    with pytest.warns(UserWarning, match="expression restraint 0"):
        ref.edit(structure=edited)
    assert [r.paths for r in ref.structure.restraints] == [{"b": A0}]


def test_a_project_and_its_history_keep_the_row(pattern, tmp_path):
    data = tmp_path / "p.xye"
    data.write_text("".join(f"{x:.4f} {y:.1f} {max(y, 1.0) ** 0.5:.4f}\n" for x, y in
                            zip(pattern.two_theta, pattern.intensity, strict=True)),
                    encoding="utf-8")
    row = _row("max(0, a - 3.6)", 1e-3, paths={"a": A0})
    project = rx.Project.create(tmp_path / "s.rex", pattern=data,
                                structure=_pair(SEPARATE, restraints=[row]),
                                instrument=_instrument())
    project.run_stage(CELLS)
    project.save()
    again = rx.Project.open(tmp_path / "s.rex")
    assert again.refinement.structure.restraints == [row]


def test_a_p1_restatement_refuses_a_row_on_an_atom_and_keeps_one_on_a_cell():
    from rietx.crystallography.magnetic.p1 import restate_in_p1

    keep = _row("a", paths={"a": A0})
    assert restate_in_p1(_pair(SEPARATE, restraints=[keep])).restraints == [keep]
    atom = _row("b", paths={"b": "phases.0.atoms.Ni.biso"})
    with pytest.raises(ValueError, match=r"restraint\(s\) 0"):
        restate_in_p1(_pair(SEPARATE, restraints=[atom]))


# ----------------------------------------------------------------------
# a joint fit
# ----------------------------------------------------------------------
T = [300.0, 400.0, 500.0, 600.0]
A_REF, SLOPE = 3.610, 5.0e-5          # Å at 300 K, Å/K
CAP = 3.6215                          # reached at 530 K


def _ramp_pattern(k: int) -> PatternData:
    truth = Structure(phases=[_fcc("Cu", "Cu", A_REF + SLOPE * (T[k] - 300.0), 1e-3)])
    blank = PatternData(two_theta=TT.tolist(), intensity=np.zeros_like(TT).tolist())
    model = compile_model(truth, _instrument(), blank, mode="rietveld")
    table = ParameterTable(truth, _instrument())
    y = np.random.default_rng(10 + k).poisson(
        model.evaluate(table.decode(table.x0())) + 50.0).astype(float)
    return PatternData(two_theta=TT.tolist(), intensity=y.tolist())


@pytest.fixture(scope="module")
def ramp():
    return [_ramp_pattern(k) for k in range(len(T))]


def _joint(rows, ramp, weights=None):
    """The ramp with a(T) = a0 + k·(T − 300) written as an equation."""
    joint = rx.JointRefinement(
        Structure(phases=[_fcc("Cu", "Cu", 3.612, 1e-3)], restraints=list(rows)),
        [_instrument() for _ in T], coordinates=rx.CoordinateTable(columns={"T": T}),
        variables={"a0": rx.Parameter(value=3.6101, vary=True),
                   "k": rx.Parameter(value=4e-5, vary=True)},
        declare=rx.Declaration(parametric=[rx.ParametricEquation(
            name="edge", target=A0, basis="expression",
            expression="a0 + k*(T - 300)")]))
    plan = rx.PlanSpec(stages=[rx.StageSpec(
        name="all", turn_on=["phases.*.scale", "instrument.background.*", "vars.*"])])
    return joint, joint.fit(ramp, plan=plan, weights=weights)


def _edges(result) -> list[float]:
    got = _values(result)
    a0, k = got["vars.a0"], got["vars.k"]
    return [a0 + k * (t - 300.0) for t in T]


def test_a_hinge_holds_an_equations_target_near_its_bound(ramp):
    """Every pattern holds its own row, since each has its own edge.  Only the
    last is over the cap, and it stops there; the free ramp passes it by 0.0035 Å."""
    _, free = _joint([], ramp)
    assert _edges(free)[-1] == pytest.approx(A_REF + SLOPE * 300.0, abs=2e-4)
    hinge = _row("max(0, a - 3.6215)", 1e-7, paths={"a": A0})
    joint, held = _joint([hinge], ramp)
    over = _edges(held)[-1] - CAP
    assert 0.0 <= over < 2e-5
    computed = [p.restraints.rows[0].computed for p in held.patterns]
    assert computed[:3] == [0.0, 0.0, 0.0]
    assert computed[3] == pytest.approx(over, abs=1e-9)
    from rietx.optimize.least_squares import _joint_restraint_rows

    assert [len(r) for r in _joint_restraint_rows(joint._models, joint.mtable)] == [1] * 4


def test_a_loose_hinge_leaves_the_excess_and_its_row_says_how_much(ramp):
    """σ against the edge's own unscaled esd s decides: σ²/(σ² + s²) of the
    excess is left, so a σ of several s holds nothing and still converges."""
    _, free = _joint([], ramp)
    joint, loose = _joint([_row("max(0, a - 3.6215)", 5e-5, paths={"a": A0})], ramp)
    excess, left = (_edges(r)[-1] - CAP for r in (free, loose))
    assert left > 0.8 * excess
    assert loose.patterns[3].restraints.rows[0].computed == pytest.approx(left, abs=1e-9)
    assert loose.restraints.rows[0].computed == 0.0        # pattern 0's own row


def test_a_hinge_with_room_to_spare_leaves_the_joint_fit_alone(ramp):
    _, free = _joint([], ramp)
    _, slack = _joint([_row("max(0, a - 3.7)", 1e-7, paths={"a": A0})], ramp)
    assert _values(slack) == pytest.approx(_values(free), rel=1e-9)


def test_a_row_on_shared_variables_counts_once_whatever_the_weights(ramp):
    """The slope's own closed form: one row, so a pull n times over would show.

    ``k`` is a shared column.  Its row adds 1/σ² to a data curvature 1/s², so
    a target 4 s away at σ = s moves it 2 s.  Held once per pattern it would
    move 4·4/5 = 3.2 s."""
    joint, free = _joint([], ramp)
    p = next(p for p in free.parameters if p.path == "vars.k")
    st = free.statistics
    s = p.stderr / (np.sqrt(st.chi2) * st.esd_inflation)
    joint, pulled = _joint([_row("k", s, target=p.value + 4 * s)], ramp)
    assert (_values(pulled)["vars.k"] - p.value) / s == pytest.approx(2.0, abs=0.05)
    from rietx.optimize.least_squares import _joint_restraint_rows

    assert [len(r) for r in _joint_restraint_rows(joint._models, joint.mtable)] == [
        1, 0, 0, 0]


def test_a_formula_reading_one_per_pattern_value_is_held_by_each(ramp):
    """A mixed formula is one quantity per pattern, and its rows take √w_h."""
    row = _row("a - a0", 1e-3, paths={"a": A0})
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        joint, _ = _joint([row], ramp, weights=[1.0, 2.0, 3.0, 4.0])
    from rietx.optimize.least_squares import _joint_restraint_rows

    assert [len(r) for r in _joint_restraint_rows(joint._models, joint.mtable)] == [1] * 4


def test_a_soft_equality_pulls_each_pattern_to_a_refined_mean(ramp):
    """``a - mu`` with ``mu`` refined and read by the rows alone.

    Each pattern keeps its own edge, held softly to one mean.  The row's own
    stationarity gives ``mu`` as the mean of the refined edges, exactly."""
    joint = rx.JointRefinement(
        Structure(phases=[_fcc("Cu", "Cu", 3.615, 1e-3)],
                  restraints=[_row("a - mu", 1e-5, paths={"a": A0})]),
        [_instrument() for _ in T], coordinates=rx.CoordinateTable(columns={"T": T}),
        variables={"mu": rx.Parameter(value=3.615, vary=True)},
        declare=rx.Declaration(per_pattern=[A0]))
    r = joint.fit(ramp, plan=rx.PlanSpec(stages=[rx.StageSpec(name="all", turn_on=[
        "phases.*.scale", "instrument.background.*", "phases.*.cell.a", "vars.*"])]))
    got = _values(r)
    edges = [got[f"pattern.{h}.{A0}"] for h in range(len(T))]
    assert max(edges) - min(edges) > 1e-4
    assert got["vars.mu"] == pytest.approx(np.mean(edges), abs=1e-7)


def test_a_value_restraint_on_a_variable_counts_as_a_use(ramp):
    """``d`` is one column per pattern, and the equation covers patterns 0 and 1.

    A phase's ``ValueRestraint`` reads it in all four, so each has the column,
    and where the row alone reads it ``d`` ends on the row's target."""
    s = Structure(phases=[_fcc("Cu", "Cu", 3.612, 1e-3)])
    s.phases[0].restraints = [ValueRestraint(path="vars.d", target=0.0, sigma=1e-3)]
    only = rx.JointRefinement(s, [_instrument() for _ in T],
                              variables={"d": rx.Parameter(value=1e-4)})
    assert "vars.d" in {p.path for p in only.parameters()}
    joint = rx.JointRefinement(
        s, [_instrument() for _ in T], coordinates=rx.CoordinateTable(columns={"T": T}),
        variables={"a0": rx.Parameter(value=3.6101), "d": rx.Parameter(value=1e-4)},
        declare=rx.Declaration(per_pattern=["vars.d"], parametric=[
            rx.ParametricEquation(name="edge", target=A0, basis="expression",
                                  expression="a0 + d", patterns=[0, 1])]))
    got = _values(joint.fit(ramp, plan=rx.PlanSpec(stages=[rx.StageSpec(
        name="all", turn_on=["phases.*.scale", "instrument.background.*", "vars.*"])])))
    assert [got[f"pattern.{h}.vars.d"] for h in (2, 3)] == pytest.approx([0, 0], abs=1e-6)


def test_each_row_is_reported_at_the_values_the_solve_held_it_at():
    """One size read by a row held once and by a row each pattern holds.

    A shared size coefficient is λ_h/λ_0 times pattern 0's in pattern h, so the
    row held once is reported at pattern 0's size and the other at its own."""
    s = _pair(SEPARATE, restraints=[
        _row("x", paths={"x": "phases.0.lor_size"}),
        _row("x + 0*z", paths={"x": "phases.0.lor_size", "z": "instrument.zero_shift"})])
    model = compile_model(s, _instrument(), _pattern(SEPARATE), mode="rietveld")
    table = ParameterTable(s, _instrument())
    at0 = {**table.decode(table.x0()), "phases.0.lor_size": 0.10}
    at1 = {**at0, "phases.0.lor_size": 0.17}
    rep = summarise_restraints(model.restraints, at1, held_once=([True, False], at0))
    assert [r.computed for r in rep.rows] == [0.10, 0.17]
