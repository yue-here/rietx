"""The fits behind `docs/docs/guides/limit.md`: a cell edge kept under a limit, alone, in a series and in a joint fit.

The page shows the lines between each pair of `guide:` markers and quotes what
they print; every quoted number is asserted at the end, so a change that moves
one fails `tests/test_examples.py`.

Data: the synthetic LaB6 heating ramp of `_lab6_ramp.py` beside this script,
whose true edge is 4.1566 Å at 300 K and grows by 0.05 % per 100 K.
"""

# guide: start

from _lab6_ramp import TEMPERATURES, ramp, starting_model

import rietx as rx

patterns = ramp()[:4]   # 300 K to 600 K


def limited(highest):
    structure, instrument = starting_model()
    structure.phases[0].cell = rx.Cell.cubic(4.1550)   # a start inside the limit
    structure.phases[0].cell.a.max = highest
    return structure, instrument


structure, instrument = limited(4.1580)
result = rx.refine(patterns[0], structure, instrument, plan="mccusker_default")
for edge in "abc":
    print(result.parameter(f"phases.0.cell.{edge}"))
# guide: end

# guide: tight start
tight = rx.refine(patterns[0], *limited(4.1560), plan="mccusker_default")
a = tight.parameter("phases.0.cell.a")
print(a.value, a.at_bound)
for d in tight.diagnostics:
    if d.code == "BOUND_HIT":
        print(d.where, d.message)
# guide: tight end

# guide: compare start
free = rx.refine(patterns[0], *limited(float("inf")), plan="mccusker_default")
for name, fit in (("no limit", free), ("4.1580 Å", result), ("4.1560 Å", tight)):
    edge, zero = (fit.parameter(p) for p in ("phases.0.cell.a", "instrument.zero_shift"))
    print(f"{name}: a = {edge.value:.5f} Å, zero shift = {zero.value:.4f}°, "
          f"Rwp = {100 * fit.statistics.rwp:.1f} %")
# guide: compare end

# guide: series start
series = rx.refine_sequential(patterns, *limited(4.1615), plan="mccusker_default")
for t, entry in zip(TEMPERATURES, series):
    hits = [d.where for d in entry.diagnostics if d.code == "BOUND_HIT"]
    print(t, f"{entry.value('phases.0.cell.a'):.5f}", hits)
# guide: series end

# guide: formula start
coordinates = rx.CoordinateTable(columns={"T": [300.0, 400.0, 500.0, 600.0]},
                                 units={"T": "K"})
edge = rx.ParametricEquation(name="a", target="phases.0.cell.a", basis="expression",
                             expression="a_600*exp(alpha*(T - 600))")
variables = {"a_600": rx.Parameter(value=4.1600, max=4.1615, vary=True, unit="Å"),
             "alpha": rx.Parameter(value=5e-6, min=0.0, vary=True, unit="1/K")}
structure, _ = limited(float("inf"))
joint = rx.refine_joint(patterns, structure, [starting_model()[1] for _ in patterns],
                        plan="mccusker_default", coordinates=coordinates,
                        variables=variables, declare=rx.Declaration(parametric=[edge]))
hottest = joint.parameter("vars.a_600")
print(hottest.value, hottest.at_bound)
print(max(joint.parameter(f"pattern.{h}.phases.0.cell.a").value for h in range(4)))
# guide: formula end

assert result.status == tight.status == free.status == "converged"
assert [str(result.parameter(f"phases.0.cell.{k}")) for k in "abc"] == [
    "phases.0.cell.a  4.1565938(44)  vary",
    "phases.0.cell.b  4.1565938(44)  tied",
    "phases.0.cell.c  4.1565938(44)  tied"]
assert result.parameter("phases.0.cell.a").at_bound is False
assert (a.value, a.at_bound) == (4.1560, True)
assert [f"{100 * f.statistics.rwp:.1f}" for f in (free, result, tight)] == ["4.1", "4.1", "10.7"]
assert [f"{f.parameter('instrument.zero_shift').value:.4f}" for f in (free, result, tight)] == [
    "0.0080", "0.0080", "0.0062"]
assert [f"{e.value('phases.0.cell.a'):.5f}" for e in series] == [
    "4.15659", "4.15867", "4.16076", "4.16150"]
assert [any(d.code == "BOUND_HIT" for d in e.diagnostics) for e in series] == [
    False, False, False, True]
assert (hottest.value, hottest.at_bound) == (4.1615, True)
assert max(joint.parameter(f"pattern.{h}.phases.0.cell.a").value for h in range(4)) == 4.1615

# The page's claim about the same limit written on the formula's target: the
# fit passes it and says so.
passed = rx.refine_joint(
    patterns, limited(4.1615)[0], [starting_model()[1] for _ in patterns],
    plan="mccusker_default", coordinates=coordinates,
    variables={"a_600": rx.Parameter(value=4.1600, vary=True), "alpha": variables["alpha"]},
    declare=rx.Declaration(parametric=[edge]))
last = passed.parameter("pattern.3.phases.0.cell.a")
assert last.value > 4.1625
assert "PARAMETRIC_OUT_OF_RANGE" in {d.code for d in passed.diagnostics}

# And a linear equation's target is held in every pattern, however it is written.
line = rx.ParametricEquation(name="a", target="phases.0.cell.a", basis="polynomial",
                             terms=[[], ["T"]])
text = rx.ParametricEquation(name="a", target="phases.0.cell.a", basis="expression",
                             expression="a_450 + slope*(T - 450)")
written = {"a_450": rx.Parameter(value=4.1580, vary=True),
           "slope": rx.Parameter(value=0.0, vary=True)}
for equation, names in ((line, None), (text, written)):
    held = rx.refine_joint(
        patterns, limited(4.1615)[0], [starting_model()[1] for _ in patterns],
        plan="mccusker_default", coordinates=coordinates, variables=names,
        declare=rx.Declaration(parametric=[equation]))
    rows = [held.parameter(f"pattern.{h}.phases.0.cell.a") for h in range(4)]
    assert all(p.value <= 4.1615 + 1e-9 for p in rows) and rows[3].at_bound is True

# Unless the line starts past the limit, as the one through these starting
# edges does at 600 K: 4.1619 Å, though each edge is inside.
starts = [limited(4.1615)[0] for _ in patterns]
for start, value in zip(starts, (4.1566, 4.1587, 4.1608, 4.1615)):
    start.phases[0].cell = rx.Cell.cubic(value)
    start.phases[0].cell.a.max = 4.1615
crossed = rx.refine_joint(
    patterns, starts, [starting_model()[1] for _ in patterns],
    plan="mccusker_default", coordinates=coordinates, declare=rx.Declaration(parametric=[line]))
assert crossed.parameter("pattern.3.phases.0.cell.a").value > 4.1625
assert "PARAMETRIC_OUT_OF_RANGE" in {d.code for d in crossed.diagnostics}
