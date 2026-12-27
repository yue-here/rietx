"""The expression grammar a parametric equation is written in (WP-1964).

The conformance table lives on the manual page that specifies the grammar
(``docs/docs/reference/expressions.md``) and is read from there, so the page
and the implementation cannot disagree without a red row.  Every row runs on
numpy, jax and torch; the two traced backends skip in a ``[dev]`` venv.

The derivative rules are checked against complex-step differentiation (Squire
& Trapp 1998), which is exact to rounding for an analytic expression, where a
forward difference would carry its own truncation error (root CLAUDE.md, "A
branch's oracle must be exact").  Random trees cover the analytic operators;
the kinks (``abs``, ``min``, ``max``, ``if``) are checked at points away from
their switches and against the traced backends' autodiff.
"""

from __future__ import annotations

import math
import pathlib
import random
import re

import numpy as np
import pytest

from rietx.backend.api import BACKEND_REQUIRES, resolve_backend
from rietx.backend.traced import active
from rietx.params.expression import (
    ERROR_CODES,
    FUNCTIONS,
    GRAMMAR_VERSION,
    MAX_DEPTH,
    MAX_LENGTH,
    BinOp,
    Call,
    Expression,
    ExpressionError,
    Name,
    Neg,
    Num,
    debye,
    debye_derivative,
    parse,
    to_text,
)

PAGE = (pathlib.Path(__file__).resolve().parents[1]
        / "docs" / "docs" / "reference" / "expressions.md")

#: the fp64 evaluators the table binds; torch-mps is fp32 by construction
EVALUATORS = ("numpy", "jax", "torch")


def _tables(bindings: dict) -> dict:
    """The table bindings of a row, ``G=[0 1 2 : 0 10 40]`` (WP-2155)."""
    return {k: v for k, v in bindings.items() if isinstance(v, tuple)}


def _expr(text: str, bindings: dict) -> Expression:
    return Expression(text, tables=_tables(bindings) or None)


def _rows() -> list[tuple[str, dict[str, float], str]]:
    text = PAGE.read_text(encoding="utf-8")
    table = text.split("## Conformance table", 1)[1]
    rows = []
    for line in table.splitlines():
        m = re.match(r"^\| `(.*)` \| (.*) \| (.*) \|$", line)
        if not m:
            continue
        expr, binds, expected = m.groups()
        bindings: dict[str, float] = {}
        if binds != "none":
            for part in binds.split(","):
                k, v = part.split("=")
                v = v.strip()
                if v.startswith("["):
                    nodes, values = v.strip("[]").split(":")
                    bindings[k.strip()] = (tuple(map(float, nodes.split())),
                                           tuple(map(float, values.split())))
                else:
                    bindings[k.strip()] = float(v)
        rows.append((expr, bindings, expected.strip()))
    return rows


ROWS = _rows()


def _xp(name: str):
    package = BACKEND_REQUIRES.get(name)
    if package is not None:
        pytest.importorskip(package)
    return resolve_backend(name)


def _host(v) -> float:
    if hasattr(v, "detach"):
        v = v.detach().cpu().numpy()
    return float(np.asarray(v))


def test_the_table_is_read_and_spans_every_error_code():
    """A table the regex silently stopped reading would pass every row."""
    assert len(ROWS) >= 70
    codes = {e.split("`")[1] for _, _, e in ROWS if e.startswith("error:")}
    # too_long and too_deep cannot sit in a table cell; tested below
    assert codes == ERROR_CODES - {"too_long", "too_deep"}
    assert f"describes version {GRAMMAR_VERSION}." in PAGE.read_text(encoding="utf-8")


def test_every_function_has_a_row_and_a_line_on_the_page():
    text = PAGE.read_text(encoding="utf-8")
    exprs = " ".join(e for e, _, _ in ROWS)
    for f in FUNCTIONS:
        assert f"`{f}(" in text, f
        assert f"{f}(" in exprs, f


@pytest.mark.parametrize("backend", EVALUATORS)
@pytest.mark.parametrize("row", ROWS, ids=[f"{i}" for i in range(len(ROWS))])
def test_conformance_row(backend, row):
    expr, bindings, expected = row
    xp = _xp(backend)
    if expected.startswith("error:"):
        code = expected.split("`")[1]
        with pytest.raises(ExpressionError) as info:
            with active(xp):
                _expr(expr, bindings).evaluate(
                    {k: v for k, v in bindings.items() if k not in _tables(bindings)}, xp)
        assert info.value.code == code, (expr, info.value)
        return
    with active(xp):
        got = _host(_expr(expr, bindings).evaluate(
            {k: v for k, v in bindings.items() if k not in _tables(bindings)}, xp))
    want = float(expected)
    if math.isnan(want):
        assert math.isnan(got), (expr, got)
    elif math.isinf(want):
        assert got == want, (expr, got)
    else:
        assert got == pytest.approx(want, rel=1e-13, abs=1e-300), (expr, got)


def test_print_round_trips_every_table_row():
    for expr, bindings, expected in ROWS:
        if expected.startswith("error:"):
            continue
        tables = frozenset(_tables(bindings)) or None
        tree = parse(expr, tables=tables)
        assert parse(to_text(tree), tables=tables) == tree, expr


def test_limits_on_length_and_depth():
    with pytest.raises(ExpressionError) as info:
        parse("x" + " + x" * (MAX_LENGTH // 4))
    assert info.value.code == "too_long"
    with pytest.raises(ExpressionError) as info:
        parse("(" * (MAX_DEPTH + 1) + "x" + ")" * (MAX_DEPTH + 1))
    assert info.value.code == "too_deep"
    parse("(" * (MAX_DEPTH // 2 - 1) + "x" + ")" * (MAX_DEPTH // 2 - 1))
    # a flat chain is parsed in a loop but builds a tree as deep as it is long,
    # and every walk of the tree recurses: 600 terms under MAX_LENGTH once
    # raised RecursionError
    flat = " + ".join(["x"] * 600)
    assert len(flat) < MAX_LENGTH
    with pytest.raises(ExpressionError) as info:
        parse(flat)
    assert info.value.code == "too_deep"
    parse(" + ".join(["x"] * MAX_DEPTH))
    with pytest.raises(ExpressionError) as info:
        parse(" + ".join(["x"] * (MAX_DEPTH + 1)))
    assert info.value.code == "too_deep"
    # an exponent's signs recurse in the parser too: x^----…y
    with pytest.raises(ExpressionError) as info:
        parse("x^" + "-" * 2000 + "y")
    assert info.value.code == "too_deep"


def test_an_error_quotes_the_text_with_a_caret_and_suggests_a_name():
    with pytest.raises(ExpressionError) as info:
        parse("a + Exp(theta / T)")
    message = str(info.value)
    assert "did you mean 'exp'?" in message
    lines = message.splitlines()
    assert lines[1].strip() == "a + Exp(theta / T)"
    assert lines[2].index("^") - lines[1].index("a") == 4
    with pytest.raises(ExpressionError) as info:
        Expression("zero_b + 1").evaluate({"zero_a": 1.0})
    assert "did you mean 'zero_a'?" in str(info.value)


def test_names_are_free_names_in_first_use_order():
    e = Expression("zero_a + grad / (exp(theta / T) - 1) + pi * grad")
    assert e.names == ("zero_a", "grad", "theta", "T")


def test_the_rewrites_keep_the_text_and_buy_the_digits():
    e = Expression("grad / (exp(theta / T) - 1)")
    assert e.to_text() == "grad / (exp(theta / T) - 1)"
    b = {"grad": 1.0, "theta": 1e-10, "T": 1.0}
    assert float(e.evaluate(b)) == pytest.approx(1.0 / math.expm1(1e-10), rel=1e-15)
    naive = 1.0 / (math.exp(1e-10) - 1.0)
    assert abs(naive * math.expm1(1e-10) - 1.0) > 1e-8      # what was bought


# -- random trees against complex step ---------------------------------------

_ANALYTIC = ("exp", "expm1", "log", "log1p", "sqrt", "sin", "cos", "tan",
             "asin", "acos", "atan", "debye")
_NAMES = ("a", "b", "c")


def _tree(rng: random.Random, depth: int):
    if depth == 0 or rng.random() < 0.25:
        if rng.random() < 0.3:
            return Num(round(rng.uniform(0.1, 3.0), 3))
        return Name(rng.choice(_NAMES))
    kind = rng.random()
    if kind < 0.45:
        op = rng.choice("+-*/^")
        right = Num(rng.choice([2.0, 3.0, 0.5])) if op == "^" and rng.random() < 0.5 \
            else _tree(rng, depth - 1)
        return BinOp(op, _tree(rng, depth - 1), right)
    if kind < 0.55:
        return Neg(_tree(rng, depth - 1))
    return Call(rng.choice(_ANALYTIC), (_tree(rng, depth - 1),))


def _complex_step(text: str, point: dict[str, float], name: str) -> float:
    h = 1e-30
    shifted = {k: complex(v, h) if k == name else complex(v) for k, v in point.items()}
    v = Expression(text).evaluate(shifted)
    return float(np.imag(v)) / h


def test_random_trees_round_trip_and_match_complex_step():
    rng = random.Random(1964)
    checked = 0
    for _ in range(600):
        tree = _tree(rng, 4)
        text = to_text(tree)
        assert parse(text) == tree, text
        e = Expression(text)
        point = {k: rng.uniform(0.2, 0.9) for k in _NAMES}
        v, grads = e.gradient(point, list(_NAMES))
        if not np.isfinite(v) or not all(np.isfinite(g) for g in grads):
            continue
        if abs(float(v)) > 1e8:
            continue
        for name, g in zip(_NAMES, grads, strict=True):
            want = _complex_step(text, point, name)
            assert float(g) == pytest.approx(want, rel=1e-9, abs=1e-12), (text, name)
        checked += 1
    assert checked > 300


@pytest.mark.parametrize("text, path", [
    ("2*phases.0.cell.a", "phases.0.cell.a"), ("phases.*.scale + 1", "phases.*.scale"),
    ("vars.q", "vars.q"), ("a.5", None), ("a.5*b.c", "b.c"), ("a*b.c", "b.c")])
def test_a_dotted_path_is_named_and_a_missing_operator_is_not_one(text, path):
    with pytest.raises(ExpressionError) as err:
        parse(text)
    assert err.value.dot_path == path
    assert err.value.code == ("syntax" if path else "implied_multiplication")


@pytest.mark.parametrize("x", [0.0, 1e-8, -1e-8, 0.05, 0.0999, 0.1, 0.5, 3.0, 9.99,
                               10.0, 25.0, -12.0])
def test_debye_derivative_matches_complex_step(x):
    h = 1e-30
    want = float(np.imag(debye(np.complex128(complex(x, h))))) / h
    assert float(debye_derivative(x)) == pytest.approx(want, rel=1e-12, abs=1e-15)


def test_the_debye_quadrature_is_exact_to_rounding(monkeypatch):
    """``_DEBYE_NODES``: twice the nodes give the same D₁ and slope, up to the
    switch to the exponential tail.  Eight nodes miss by 1e-8, so the
    comparison can fail."""
    from rietx.params import expression

    x = np.linspace(-expression._DEBYE_TAIL, expression._DEBYE_TAIL, 401)[:-1]
    shipped = debye(x), debye_derivative(x)

    def off(nodes: int) -> float:
        u, w = np.polynomial.legendre.leggauss(nodes)
        monkeypatch.setattr(expression, "_GL_U", (u + 1.0) / 2.0)
        monkeypatch.setattr(expression, "_GL_W", w / 2.0)
        return max(np.abs(debye(x) - shipped[0]).max(),
                   np.abs(debye_derivative(x) - shipped[1]).max())

    assert off(2 * expression._DEBYE_NODES) < 1e-14
    assert off(8) > 1e-9


@pytest.mark.parametrize("text, point, wrt, want", [
    # the order parameter's derivative in Tc on each side of T = Tc
    ("if(T < Tc, (1 - T/Tc)^beta, 0)", {"T": 300.0, "Tc": 300.0, "beta": 0.3}, "Tc", 0.0),
    ("if(T < Tc, (1 - T/Tc)^beta, 0)", {"T": 400.0, "Tc": 300.0, "beta": 0.3}, "beta", 0.0),
    ("abs(x)", {"x": 0.0}, "x", 0.0),
    ("min(x, y)", {"x": 1.0, "y": 1.0}, "x", 1.0),
    ("max(x, y)", {"x": 1.0, "y": 1.0}, "y", 0.0),
    ("x^2", {"x": -3.0}, "x", -6.0),
    ("if(x >= 0, sqrt(x), -1)", {"x": -4.0}, "x", 0.0),
    ("if(x > 0, log(x), 0)", {"x": -4.0}, "x", 0.0),
    ("if(x > 1, x/(x - 1), 0)", {"x": 1.0}, "x", 0.0),
])
def test_adversarial_points_have_the_stated_derivative(text, point, wrt, want):
    _, (g,) = Expression(text).gradient(point, [wrt])
    assert float(g) == want


@pytest.mark.parametrize("backend", ["jax", "torch"])
@pytest.mark.parametrize("text, point", [
    ("zero_a + grad/(exp(theta/T) - 1)",
     {"zero_a": 7.29, "grad": 1e-5, "theta": 150.0, "T": 300.0}),
    ("if(T < Tc, a*(1 - T/Tc)^beta, 0)", {"T": 100.0, "Tc": 300.0, "a": 2.0, "beta": 0.3}),
    ("if(T < Tc, a*(1 - T/Tc)^beta, 0)", {"T": 400.0, "Tc": 300.0, "a": 2.0, "beta": 0.3}),
    ("b0 + b1*debye(theta_d/T)", {"b0": 0.1, "b1": 0.4, "theta_d": 500.0, "T": 290.0}),
    ("b0 + b1*debye(theta_d/T)", {"b0": 0.1, "b1": 0.4, "theta_d": 5.0, "T": 290.0}),
    ("min(a, b) * max(a, b)^2 + abs(a - 2*b)", {"a": 0.7, "b": 1.3}),
    ("if(x >= 0, sqrt(x), -1) + log(1 + x^2)", {"x": -4.0}),
])
def test_autodiff_matches_the_numpy_rules(backend, text, point):
    """The traced backends differentiate :meth:`Expression.evaluate`; the
    numpy path uses the rules.  One derivation each, one answer."""
    xp = _xp(backend)
    names = list(point)
    e = Expression(text)
    _, want = e.gradient(point, names)
    theta = np.array([point[k] for k in names], dtype=np.float64)
    if backend == "jax":
        import jax

        with active(xp):
            def f(t):
                return e.evaluate({k: t[i] for i, k in enumerate(names)}, xp)

            got = np.asarray(jax.jacfwd(f)(xp.asarray(theta)))
    else:
        import torch

        with active(xp):
            t = torch.tensor(theta, dtype=torch.float64)

            def f(t):
                return e.evaluate({k: t[i] for i, k in enumerate(names)}, xp)

            got = torch.func.jacfwd(f)(t).detach().numpy()
    for k, g, w in zip(names, got, want, strict=True):
        assert np.isfinite(g), (k, g)
        assert float(g) == pytest.approx(float(w), rel=1e-11, abs=1e-14), (text, k)


def test_evaluation_is_element_wise_over_arrays():
    e = Expression("zero_a + grad/(exp(theta/T) - 1)")
    temps = np.array([90.0, 150.0, 300.0])
    v, (d_theta,) = e.gradient({"zero_a": 7.29, "grad": 1e-5, "theta": 150.0,
                                "T": temps}, ["theta"])
    assert v.shape == d_theta.shape == (3,)
    for k, t in enumerate(temps):
        one = float(e.evaluate({"zero_a": 7.29, "grad": 1e-5, "theta": 150.0, "T": t}))
        assert v[k] == one


def test_one_expression_feeds_another_by_inlining():
    calib = Expression("T + c1*T + c2*T^2")
    cell = Expression("a0 + k*T_true").inline({"T_true": calib})
    assert set(cell.names) == {"a0", "k", "T", "c1", "c2"}
    b = {"a0": 5.43, "k": 1e-5, "T": 300.0, "c1": 0.01, "c2": -2e-5}
    t_true = 300.0 + 0.01 * 300.0 - 2e-5 * 300.0 ** 2
    assert float(cell.evaluate(b)) == pytest.approx(5.43 + 1e-5 * t_true, rel=1e-15)
    _, (d_c1,) = cell.gradient(b, ["c1"])
    assert float(d_c1) == pytest.approx(1e-5 * 300.0, rel=1e-13)
    # a power base or a sign keeps its meaning once the definition is a sum
    sq = Expression("-u^2").inline({"u": Expression("x + 1")})
    assert float(sq.evaluate({"x": 1.0})) == -4.0


# --- tables (WP-2155) ----------------------------------------------------------

#: a smooth line-shift factor on 1000 nodes from 15° to 115° 2θ, synthetic
_NODES = np.linspace(15.0, 115.0, 1000)
_G = {"G": (_NODES, 1.0 + 0.3 * np.cos(np.radians(_NODES)) ** 2)}
_ONE_PASS = "k*h*sin(2*theta)*G(two_theta + k*h*sin(2*theta)*G(two_theta))"


def test_a_table_is_np_interp_with_its_ends_held():
    x = np.concatenate([[0.0, 15.0, 115.0, 200.0], np.linspace(10.0, 120.0, 997)])
    got = Expression("G(x)", tables=_G).evaluate({"x": x})
    assert np.array_equal(got, np.interp(x, *_G["G"]))
    assert got[0] == _G["G"][1][0] and got[3] == _G["G"][1][-1]


def test_a_table_derivative_is_its_segment_slope():
    """Linear on a segment, so a difference quotient inside one segment is
    exact up to rounding (root CLAUDE.md, "A branch's oracle must be
    exact"); the step moves the inner argument by under 1e-5°, so no point
    crosses a node."""
    e = Expression(_ONE_PASS, tables=_G)
    two_theta = np.array([20.03, 47.71, 88.88, 113.2])
    point = {"k": 5.4, "h": 0.2, "theta": np.radians(two_theta / 2),
             "two_theta": two_theta}
    _, (d_h,) = e.gradient(point, ["h"])
    step = 1e-6
    up = e.evaluate({**point, "h": 0.2 + step})
    down = e.evaluate({**point, "h": 0.2 - step})
    assert np.allclose(d_h, (up - down) / (2 * step), rtol=1e-8, atol=0.0)
    inner = Expression("G(x)", tables=_G)
    _, (slope,) = inner.gradient({"x": np.array([10.0, 120.0])}, ["x"])
    assert np.array_equal(slope, [0.0, 0.0])


@pytest.mark.parametrize("backend", ["jax", "torch"])
@pytest.mark.parametrize("x", [37.25, 15.0, 115.0, float(_NODES[500])])
def test_autodiff_through_a_table_takes_the_numpy_segment(backend, x):
    """At a node, the first node and the last, every backend takes the same
    segment (``table_slope``'s docstring), so a table's column is one number
    on every backend."""
    xp = _xp(backend)
    e = Expression(_ONE_PASS, tables=_G)
    names = ["h", "two_theta"]
    base = {"k": 5.4, "theta": math.radians(x / 2)}
    point = {"h": 0.01, "two_theta": x}
    _, want = e.gradient({**base, **point}, names)
    theta = np.array([point[k] for k in names], dtype=np.float64)

    def f(t):
        return e.evaluate({**base, **{k: t[i] for i, k in enumerate(names)}}, xp)

    if backend == "jax":
        import jax

        with active(xp):
            got = np.asarray(jax.jacfwd(f)(xp.asarray(theta)))
    else:
        import torch

        with active(xp):
            got = torch.func.jacfwd(f)(torch.tensor(theta, dtype=torch.float64)
                                       ).detach().numpy()
    for k, g, w in zip(names, got, want, strict=True):
        assert float(g) == pytest.approx(float(w), rel=1e-12, abs=1e-15), (k, x)


def test_a_table_call_outside_a_peak_equation_names_where_tables_live():
    with pytest.raises(ExpressionError, match="only inside a peak equation") as info:
        Expression("a*G(T)")
    assert info.value.code == "unknown_function"
