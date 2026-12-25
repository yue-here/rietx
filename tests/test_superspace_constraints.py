"""The Fourier waves a (magnetic) superspace group allows (``superspace.constraints``).

Verification against published symmetry tables, an exact identity (DESIGN-RULES
rule 2): every group below is built from the operations a paper prints, and
the patterns it prints are compared coefficient by coefficient.  No measurement
is involved, so the topic is *not yet validated*.

Each published row is a function returning its mismatches (empty = pass), so
the planted faults at the end run the same rows and show which of them can
see each fault.  Two rules about which rows see what (the F6 sign-camp
lesson): an error in the sign of the internal shift is invisible wherever every
internal translation is 0 or ½ (−½ ≡ ½), and Rᵀ for R is invisible wherever R
is symmetric.  Only the Cr row (a ¼ shift on a fourfold axis) and the section
identity (¼, ⅓ and ⅙ shifts on orbit mates) see both.

Sources, each read from the page image (transcriptions with crops are kept
beside the parsed papers, outside this repository):

* Stokes & Campbell (2022), *Acta Cryst.* A78, 364, Fig. 4 (p. 369).
* Colin et al. (2025), *Acta Cryst.* B81, 37, Table 1 (p. 41).
* Perez-Mato, Ribeiro, Petříček & Aroyo (2012), *J. Phys.: Condens. Matter*
  24, 163201: Table 3, eq. (22) and Table 4 (CaFe₄As₃); Table 6 and
  eqs (32)-(35) (Cr, I4221′(00γ)q00s).
* Gallego et al. (2016), *J. Appl. Cryst.* 49, 1941, § 4 (NaFeSi₂O₆).
"""

from __future__ import annotations

import itertools
import re
import warnings
from fractions import Fraction

import numpy as np
import pytest

from rietx.crystallography.representation.order_parameter import ORDER_PARAMETER_KINDS
from rietx.crystallography.representation.wave_candidates import candidate_groups
from rietx.crystallography.superspace import (
    SuperspaceGroup,
    SuperspaceTransform,
    equivalent,
)
from rietx.crystallography.superspace import constraints as cs
from rietx.crystallography.superspace.constraints import (
    BASIS_ZERO_TOL,
    PROJECTOR_RANK_CUT,
    WAVE_KINDS,
    allowed_waves,
)

# -- the published groups, from their printed operations ---------------------

#: Stokes & Campbell 2022 Fig. 4, 20.1.15.3.m34.2 A2₁′2′2(0,0,γ)000.  The
#: figure writes the internal coordinate as t and does not define it.  The
#: three generators have M = 0 and q·v = 0, so t and x₄ agree on them; the
#: centring's fourth entry 0 is read as the lattice-basis δ, as a lattice
#: translation's is (Perez-Mato et al. 2012 p. 6).
FIG4 = ["x1+1/2,-x2,-x3,-x4,-1", "-x1,x2,-x3,-x4,-1", "-x1+1/2,-x2,x3,x4",
        "x1,x2+1/2,x3+1/2,x4"]

#: Colin et al. 2025 Table 1, Cmcm.1′(0,β,0)s0ss: eight operations, three centrings.
COLIN = ["x1,x2,x3,x4", "x1,-x2,-x3,-x4+1/2", "-x1,x2,-x3+1/2,x4",
         "-x1,-x2,x3+1/2,-x4+1/2", "-x1,-x2,-x3,-x4", "-x1,x2,x3,x4+1/2",
         "x1,-x2,x3+1/2,-x4", "x1,x2,-x3+1/2,x4+1/2", "x1,x2,x3,x4+1/2,-1",
         "x1+1/2,x2+1/2,x3,x4", "x1+1/2,x2+1/2,x3,x4+1/2,-1"]
COLIN_HO = (0.0, 0.34060, 0.38370)

#: Perez-Mato 2012 Table 3, Pnma1′(0β0)000s (the generators of its eight rows,
#: and {1′|000½}).
PNMA_000S = ["x1+1/2,-x2+1/2,-x3+1/2,-x4", "-x1,x2+1/2,-x3,x4", "-x1,-x2,-x3,-x4",
             "x1,x2,x3,x4+1/2,-1"]
#: The ε = +1 half of it (G_k with {1′|000½}): a model built on the little group alone.
PNMA_GK_ONLY = ["-x1,x2+1/2,-x3,x4", "-x1+1/2,x2+1/2,x3+1/2,x4",
                "x1+1/2,x2,-x3+1/2,x4", "x1,x2,x3,x4+1/2,-1"]
#: Four Fe 4c sites (x, ¼, z); the paper's coordinates are not needed: with
#: q = (0, β, 0) and no rational part, M = 0 and the answer does not depend on them.
FE_4C = [(0.11, 0.25, 0.32), (0.27, 0.25, 0.61), (0.43, 0.25, 0.08), (0.79, 0.25, 0.86)]

#: Gallego 2016 § 4: C2/c1′(0β0)00s (mLD1) and C2/c1′(0β0)s0s (mLD2), which
#: differ in the internal translation of {2_010|0,0,½,·}.
def nafe(delta: str) -> list[str]:
    return [f"-x1,x2,-x3+1/2,x4+{delta}", "-x1,-x2,-x3,-x4", "x1,x2,x3,x4+1/2,-1",
            "x1+1/2,x2+1/2,x3,x4"]
FE_4E = (0.0, 0.9053, 0.25)

#: Perez-Mato 2012 Table 6: I4221′(00γ)q00s and I4221′(00γ)q̄00s, generators
#: {4z|000¼} or {4z|000¾}, {2y|0000}, besides {1′|000½}; the I-centring carries
#: no internal part (q has no rational part).
def cr(quarter: str) -> list[str]:
    return [f"-x2,x1,x3,x4+{quarter}", "-x1,x2,-x3,-x4", "x1,x2,x3,x4+1/2,-1",
            "x1+1/2,x2+1/2,x3+1/2,x4"]


def group(q, ops) -> SuperspaceGroup:
    return SuperspaceGroup.from_operations(q, ops)


def _key(o):
    return (o.rotation, o.translation, o.epsilon, o.m, o.delta, o.theta)


def same_in_setting(a: SuperspaceGroup, b: SuperspaceGroup) -> bool:
    """The same operations in the same setting (stricter than ``equivalent``,
    which identifies groups of one type)."""
    return {_key(o) for o in a.all_operations()} == {_key(o) for o in b.all_operations()}


def unit_coordinates(w) -> set[tuple[int, int]]:
    """The (part, component) a single-coefficient basis row carries; part 0 is cos."""
    out = set()
    for row in w.basis:
        nz = np.argwhere(np.abs(row) > 1e-12)
        assert len(nz) == 1 and abs(row[tuple(nz[0])] - 1.0) < 1e-12, row
        out.add(tuple(int(i) for i in nz[0]))
    return out


# -- row 1: Stokes & Campbell 2022 Fig. 4 -------------------------------------

#: As printed: per member, D and then M, each {cos, sin} per component x, y, z.
FIG4_PRINTED = {
    "8c": [((0.13, 0.21, 0.37),
            "{Dxc1,Dxs1},{Dyc1,Dys1},{Dzc1,Dzs1}", "{Mxc1,Mxs1},{Myc1,Mys1},{Mzc1,Mzs1}"),
           ((-0.13, 0.21, -0.37),
            "{-Dxc1,Dxs1},{Dyc1,-Dys1},{-Dzc1,Dzs1}", "{Mxc1,-Mxs1},{-Myc1,Mys1},{Mzc1,-Mzs1}"),
           ((0.37, -0.21, 0.37),
            "{-Dxc1,-Dxs1},{-Dyc1,-Dys1},{Dzc1,Dzs1}", "{-Mxc1,-Mxs1},{-Myc1,-Mys1},{Mzc1,Mzs1}"),
           ((0.63, -0.21, -0.37),
            "{Dxc1,-Dxs1},{-Dyc1,Dys1},{-Dzc1,Dzs1}", "{-Mxc1,Mxs1},{Myc1,-Mys1},{Mzc1,-Mzs1}")],
    "4b": [((0, 0.21, 0), "{0,Dxs1},{Dyc1,0},{0,Dzs1}", "{Mxc1,0},{0,Mys1},{Mzc1,0}"),
           ((0.5, -0.21, 0), "{0,-Dxs1},{-Dyc1,0},{0,Dzs1}", "{-Mxc1,0},{0,-Mys1},{Mzc1,0}")],
    "4a": [((0.25, 0, 0.37), "{0,0},{0,0},{Dzc1,Dzs1}", "{0,0},{0,0},{Mzc1,Mzs1}"),
           ((0.75, 0, -0.37), "{0,0},{0,0},{-Dzc1,Dzs1}", "{0,0},{0,0},{Mzc1,-Mzs1}")],
}
_PAIR = re.compile(r"\{([^,}]+),([^}]+)\}")


def _parse(text: str) -> list[list[str]]:
    """'{a,b},{c,d},{e,f}' as [[cos_x, cos_y, cos_z], [sin_x, sin_y, sin_z]] symbols."""
    pairs = _PAIR.findall(text)
    assert len(pairs) == 3, text
    return [[p[0].strip() for p in pairs], [p[1].strip() for p in pairs]]


def _evaluate(symbols: list[list[str]], values: dict[str, float]) -> np.ndarray:
    out = np.zeros((2, 3))
    for part in range(2):
        for comp in range(3):
            s = symbols[part][comp]
            if s == "0":
                continue
            sign = -1.0 if s.startswith("-") else 1.0
            out[part, comp] = sign * values[s.lstrip("-")]
    return out


def row_fig4() -> list[str]:
    g = group("(0,0,γ)", FIG4)
    bad = []
    rng = np.random.default_rng(1)
    for name, members in FIG4_PRINTED.items():
        for col, kind, letter in ((1, "displacive", "D"), (2, "magnetic", "M")):
            w = allowed_waves(g, members[0][0], space_group="A 21 2 2", harmonic=1,
                              kind=kind, orbit=[m[0] for m in members])
            rep = _parse(members[0][col])
            want = {(p, c) for p in range(2) for c in range(3) if rep[p][c] != "0"}
            got = {tuple(int(i) for i in ij) for row in w.basis
                   for ij in np.argwhere(np.abs(row) > 1e-12)}
            if got != want or w.n_free != len(want):
                bad.append(f"{name} {letter}: allowed {sorted(got)}, printed {sorted(want)}")
                continue
            params = rng.normal(size=w.n_free)
            coeff = w.coefficients(params)
            values = {rep[p][c]: coeff[0][p, c] for (p, c) in want}
            for m, member in enumerate(members):
                expect = _evaluate(_parse(member[col]), values)
                if not np.allclose(coeff[m], expect, atol=1e-12):
                    bad.append(f"{name} {letter} member {member[0]}: "
                               f"{coeff[m].round(3).tolist()} != {expect.round(3).tolist()}")
    return bad


# -- row 2: Colin et al. 2025 Table 1 -----------------------------------------

def row_colin() -> list[str]:
    w = allowed_waves(group("(0,β,0)", COLIN), COLIN_HO, space_group="C m c m",
                      harmonic=1, kind="magnetic")
    got = unit_coordinates(w)
    want = {(0, 1), (1, 1), (0, 2), (1, 2)}      # My, Mz cos and sin; Mx zero
    return [] if got == want else [f"Ho 8f allows {sorted(got)}, Table 1 {sorted(want)}"]


# -- row 3: CaFe₄As₃, Perez-Mato 2012 Table 3, eq. (22), Table 4 --------------

#: Table 4's orbit of one 4c atom (x, ¼, z) and the sign of its M_y cos term.
TABLE4 = [(lambda x, z: (x, 0.25, z), +1), (lambda x, z: (-x, 0.75, -z), +1),
          (lambda x, z: (x + 0.5, 0.25, -z + 0.5), -1),
          (lambda x, z: (-x + 0.5, 0.75, z + 0.5), -1)]


def _my_count(g, kind="magnetic") -> int:
    """Free parameters on the M_y component over the four Fe sites."""
    total = 0
    for site in FE_4C:
        w = allowed_waves(g, site, space_group="P n m a", harmonic=1, kind=kind)
        total += int(np.linalg.matrix_rank(w.basis[:, :, 1].reshape(w.n_free, 2))) \
            if w.n_free else 0
    return total


def row_cafe() -> list[str]:
    g = group("(0,β,0)", PNMA_000S)
    bad = []
    for x, _, z in FE_4C:
        w = allowed_waves(g, (x, 0.25, z), space_group="P n m a", harmonic=1,
                          kind="magnetic", orbit=[f(x, z) for f, _ in TABLE4])
        got = unit_coordinates(w)
        if got != {(1, 0), (0, 1), (1, 2)}:          # eq. (22): Mx sin, My cos, Mz sin
            bad.append(f"4c ({x}, ¼, {z}) allows {sorted(got)}")
            continue
        my = [r for r in range(w.n_free) if w.basis[r, 0, 1] == 1.0][0]
        signs = [int(np.sign(m.basis[my, 0, 1])) for m in w.orbit]
        if signs != [s for _, s in TABLE4]:
            bad.append(f"M_y cos signs over Table 4's orbit {signs}")
    n_full, n_gk = _my_count(g), _my_count(group("(0,β,0)", PNMA_GK_ONLY))
    # moments along y (pp. 21-22): "only four parameters", against the seven
    # of a little-group model, four amplitudes and three phases (4 + 4 here,
    # less the one global phase)
    if (n_full, n_gk - 1) != (4, 7):
        bad.append(f"M_y parameters over the four sites {n_full}, G_k-only {n_gk} - 1")
    return bad


# -- row 4: NaFeSi₂O₆, Gallego 2016 § 4 ---------------------------------------

def row_nafe() -> list[str]:
    bad = []
    for delta, want in (("0", {(0, 1), (1, 1)}),                    # mLD1: My c, s
                        ("1/2", {(0, 0), (1, 0), (0, 2), (1, 2)})):  # mLD2: Mx, Mz c, s
        w = allowed_waves(group("(0,β,0)", nafe(delta)), FE_4E, space_group="C 1 2/c 1",
                          harmonic=1, kind="magnetic")
        got = unit_coordinates(w)
        if got != want:
            bad.append(f"δ = {delta}: Fe 4e allows {sorted(got)}, printed {sorted(want)}")
    return bad


# -- the ¼-shift row: Cr, Perez-Mato 2012 Table 6 and eqs (32)-(35) ------------

def row_cr() -> list[str]:
    bad = []
    # eq. (34) (M1 sin, -M1 cos) and eq. (35) (M3 sin, M3 cos) under q00s; the
    # enantiomorphic q̄00s has the other hand at every odd harmonic (Table 7, p. 31)
    for quarter, hand in (("1/4", -1.0), ("3/4", +1.0)):
        g = group("(0,0,γ)", cr(quarter))
        for n, sign in ((1, hand), (3, -hand)):
            w = allowed_waves(g, (0, 0, 0), space_group="I m -3 m", harmonic=n,
                              kind="magnetic")
            if w.n_free != 1:
                bad.append(f"{quarter} n={n}: {w.n_free} free, printed 1")
                continue
            b = w.basis[0]
            ratio = b[0, 1] / b[1, 0]                  # My cos / Mx sin
            if not (np.isclose(ratio, sign) and np.allclose(b[:, 2], 0)
                    and np.allclose([b[0, 0], b[1, 1]], 0)):
                bad.append(f"{quarter} n={n}: My_cos/Mx_sin = {ratio:+.3f}, printed {sign:+.0f}")
        if allowed_waves(g, (0, 0, 0), space_group="I m -3 m", harmonic=2,
                         kind="magnetic").n_free:
            bad.append(f"{quarter} n=2 not empty")
    return bad


# -- row 5: odd and even harmonics under {1′|000½} ----------------------------

PARITY_CASES = [("(0,β,0)", COLIN, COLIN_HO, "C m c m"),
                ("(0,β,0)", PNMA_000S, FE_4C[0], "P n m a"),
                ("(0,β,0)", nafe("1/2"), FE_4E, "C 1 2/c 1"),
                ("(0,0,γ)", cr("1/4"), (0.13, 0.29, 0.41), "I m -3 m")]


def row_parity() -> list[str]:
    bad = []
    for q, ops, site, sg in PARITY_CASES:
        g = group(q, ops)
        for n, kind in itertools.product((1, 2, 3, 4), WAVE_KINDS):
            nf = allowed_waves(g, site, space_group=sg, harmonic=n, kind=kind).n_free
            empty = (n % 2 == 0) if kind == "magnetic" else (n % 2 == 1)
            if empty != (nf == 0):
                bad.append(f"{sg} {kind} n={n}: {nf} free")
    return bad


# -- an independent route: the 3D structure at two sections -------------------

def _field(op, kind) -> np.ndarray:
    """T(R, θ), written again here (Petříček et al. 2010 eq. (2))."""
    r = np.asarray(op.rotation, dtype=float)
    if kind == "occupational":
        return np.ones((1, 1))
    return op.theta * round(np.linalg.det(r)) * r if kind == "magnetic" else r


def section_mismatch(g, site, sg, n, kind, lam=Fraction(2917, 10000), seed=0) -> float:
    """The largest violation of the structure's invariance in 3D.

    Builds the modulated 3D structure at a section t from the returned
    coefficients (A_μ at x₄ = q·(L + r_μ) + t) and maps it by every operation
    of the group, moving the section by de Wolff, Janssen & Janner (1981)
    eq. (3.2), t′ = εt + δ − q·v; the image must be the structure at t′.  It
    shares no algebra with the builder's (cos, sin) map, and sees the sign of
    every internal shift on every orbit mate.
    """
    w = allowed_waves(g, site, space_group=sg, harmonic=n, kind=kind)
    if w.n_free == 0:
        return 0.0
    rng = np.random.default_rng(seed)
    coeff = w.coefficients(rng.normal(size=w.n_free))
    pos = np.array([m.position for m in w.orbit])
    q = np.array([float(x) for x in g.q.value(*([lam] * len(g.q.free)))])
    t = 0.137

    def value(mu, cell, tt):
        x4 = q @ (np.asarray(cell) + pos[mu]) + tt
        return coeff[mu][0] * np.cos(2 * np.pi * n * x4) + coeff[mu][1] * np.sin(2 * np.pi * n * x4)

    worst = 0.0
    for op in g.all_operations():
        r = np.asarray(op.rotation, dtype=float)
        v = np.array([float(x) for x in op.translation])
        t2 = op.epsilon * t + float(op.delta) - q @ v
        for nu, cell in itertools.product(range(len(pos)), itertools.product((0, 1), repeat=3)):
            p = np.asarray(cell) + pos[nu]
            p2 = r @ p + v
            d = p2 - pos
            mu = int(np.flatnonzero(np.all(np.abs(d - np.round(d)) < 1e-9, axis=1))[0])
            img = _field(op, kind) @ value(nu, cell, t)
            worst = max(worst, float(np.max(np.abs(value(mu, np.round(d[mu]), t2) - img))))
    return worst


#: Lines whose groups carry internal shifts of ¼, ⅓ and ⅙ (with their sign) on
#: polar axes, and one with a rational part (M ≠ 0).
SECTION_LINES = [("P 4", "(0,0,γ)", [(0.17, 0.31, 0.23), (0, 0.5, 0.11)]),
                 ("P 6", "(0,0,γ)", [(0.17, 0.31, 0.23), (1 / 3, 2 / 3, 0.11)]),
                 ("P 31", "(0,0,γ)", [(0.17, 0.31, 0.23)]),
                 ("P 4/m m m", "(1/2,0,γ)", [(0.17, 0.31, 0.23), (0.5, 0, 0.29)])]


def row_section() -> list[str]:
    bad = []
    groups = [("I m -3 m", group("(0,0,γ)", cr(qq)), [(0, 0, 0), (0.13, 0.29, 0.41)])
              for qq in ("1/4", "3/4")]
    for sg, q, sites in SECTION_LINES:
        for c in candidate_groups(sg, q, lambdas=[Fraction(2917, 10000)], kind="magnetic",
                                  sites=[]):
            groups.append((sg, c.group, sites))
    for sg, g, sites in groups:
        for site, n, kind in itertools.product(sites, (1, 2, 3), WAVE_KINDS):
            miss = section_mismatch(g, site, sg, n, kind)
            if miss > 1e-9:
                bad.append(f"{sg} {g.q.label()} site {site} n={n} {kind}: {miss:.2e}")
    return bad


ROWS = {"fig4": row_fig4, "colin": row_colin, "cafe": row_cafe, "nafe": row_nafe,
        "cr": row_cr, "parity": row_parity, "section": row_section}


@pytest.mark.parametrize("name", list(ROWS))
def test_a_published_row_comes_out_as_printed(name):
    assert ROWS[name]() == []


# -- row 6: the candidate list ------------------------------------------------

def test_the_cmcm_candidates_hold_colins_group_once_and_pick_none():
    c = candidate_groups("C m c m", "(0,β,0)", lambdas=[Fraction(696, 1000)],
                         kind="magnetic", sites={"Ho": COLIN_HO}, harmonics=(1, 2))
    assert len(c) == 4
    colin = group("(0,β,0)", COLIN)
    hits = [i for i, x in enumerate(c) if equivalent(x.group, colin)]
    assert len(hits) == 1
    assert c[hits[0]].counts[("Ho", 1)] == 4 and c[hits[0]].counts[("Ho", 2)] == 0
    assert isinstance(c, tuple) and not hasattr(c, "best")
    for x in c:
        assert x.irrep_dimension == 1 and x.order_parameter_dimension is None
        assert x.characters.shape == (len(x.little.rotations),)


def test_the_candidates_on_a_line_hold_each_printed_group_in_its_setting():
    pnma = candidate_groups("P n m a", "(0,β,0)", lambdas=[Fraction(375, 1000)],
                            kind="magnetic", sites=FE_4C[:1])
    assert sum(same_in_setting(x.group, group("(0,β,0)", PNMA_000S)) for x in pnma) == 1
    c2c = candidate_groups("C 1 2/c 1", "(0,β,0)", lambdas=[Fraction(78, 100)],
                           kind="magnetic", sites={"Fe": FE_4E})
    for delta, count in (("0", 2), ("1/2", 4)):
        hit = [x for x in c2c if same_in_setting(x.group, group("(0,β,0)", nafe(delta)))]
        assert len(hit) == 1 and hit[0].counts[("Fe", 1)] == count


def test_a_multidimensional_irrep_gives_one_candidate_per_direction_class():
    c = candidate_groups("P 4/m m m", "(0,0,γ)", lambdas=[Fraction(1, 7)],
                         kind="magnetic", sites=[(0, 0, 0)])
    multi = [x for x in c if x.irrep_dimension > 1]
    assert multi and all(x.order_parameter_dimension >= 1 for x in multi)


# -- planted faults ------------------------------------------------------------

def _theta_dropped(op, kind):
    r = np.asarray(op.rotation, dtype=float)
    return np.ones((1, 1)) if kind == "occupational" else (
        op.determinant * r if kind == "magnetic" else r)


def _transposed(op, kind):
    return _ORIGINAL_FIELD(op, kind).T


def _axial_as_polar(op, kind):
    return _ORIGINAL_FIELD(op, "displacive" if kind == "magnetic" else kind)


def _sign_flipped(op, n, r_nu):
    c, s = _ORIGINAL_COS_SIN(op, n, r_nu)
    return c, -s


_ORIGINAL_FIELD = cs._field_matrix
_ORIGINAL_COS_SIN = cs._cos_sin

#: fault → (the seam it is planted in, its stand-in, the rows that must catch it)
FAULTS = {
    "theta dropped from the axial rule": ("_field_matrix", _theta_dropped,
                                          {"fig4", "colin", "cafe", "nafe", "cr", "parity",
                                           "section"}),
    "R transposed on the vector field": ("_field_matrix", _transposed, {"cr", "section"}),
    "internal-shift sign flipped": ("_cos_sin", _sign_flipped, {"cr", "section"}),
    "axial treated as polar": ("_field_matrix", _axial_as_polar,
                               {"fig4", "colin", "cafe", "nafe", "cr", "parity", "section"}),
}


@pytest.mark.parametrize("fault", list(FAULTS))
def test_a_planted_fault_is_caught_by_exactly_the_rows_that_can_see_it(fault, monkeypatch):
    seam, stand_in, catchers = FAULTS[fault]
    monkeypatch.setattr(cs, seam, stand_in)
    failing = {name for name, row in ROWS.items() if row()}
    # the centric rows (shifts 0 or ½, symmetric R) pass under a sign flip or
    # an Rᵀ: only the ¼-shift row and the section identity see those
    assert failing == catchers


def test_a_theta_dropped_from_one_generator_changes_a_count():
    ops = [o if o != "x1,x2,x3,x4+1/2,-1" else "x1,x2,x3,x4+1/2" for o in COLIN]
    ops = [o.replace(",x4+1/2,-1", ",x4+1/2") for o in ops]
    g = group("(0,β,0)", ops)
    assert not g.is_magnetic
    assert allowed_waves(g, COLIN_HO, space_group="C m c m", harmonic=1,
                         kind="magnetic").n_free != 4


# -- settings, orbits and refusals --------------------------------------------

AMMA = SuperspaceTransform.build(p_matrix=((0, 0, 1), (1, 0, 0), (0, 1, 0)))
HO_AMMA = (COLIN_HO[2], COLIN_HO[0], COLIN_HO[1])


def test_a_site_in_another_basic_setting_is_refused_by_name():
    g = group("(0,β,0)", COLIN)
    with pytest.raises(ValueError, match="different basic settings"):
        allowed_waves(g, HO_AMMA, space_group="A m m a", harmonic=1, kind="magnetic")


def test_a_transform_carries_the_group_into_the_sites_setting():
    w = allowed_waves(group("(0,β,0)", COLIN), HO_AMMA, space_group="A m m a",
                      harmonic=1, kind="magnetic", transform=AMMA)
    assert w.group.q.label() == "(0,0,γ)"
    # x' = (z, x, y): Cmcm's b is Amma's c and Cmcm's c is Amma's a, so the
    # allowed My, Mz (cos and sin) are Mz', Mx'
    assert unit_coordinates(w) == {(0, 0), (1, 0), (0, 2), (1, 2)}
    assert w.n_free == 4


def test_a_transform_that_misses_the_sites_setting_is_refused():
    wrong = SuperspaceTransform.build(p_matrix=((0, 1, 0), (0, 0, 1), (1, 0, 0)))
    with pytest.raises(ValueError, match="different basic settings"):
        allowed_waves(group("(0,β,0)", COLIN), HO_AMMA, space_group="A m m a",
                      harmonic=1, kind="magnetic", transform=wrong)


def test_a_site_off_the_named_orbit_is_refused():
    g = group("(0,0,γ)", FIG4)
    with pytest.raises(ValueError, match="not on the orbit"):
        allowed_waves(g, (0, 0.21, 0), space_group="A 21 2 2", harmonic=1,
                      kind="magnetic", orbit=[(0, 0.21, 0), (0.25, 0, 0.37)])


def test_a_named_orbit_that_misses_a_member_is_refused():
    g = group("(0,0,γ)", FIG4)
    with pytest.raises(ValueError, match="not named"):
        allowed_waves(g, (0.13, 0.21, 0.37), space_group="A 21 2 2", harmonic=1,
                      kind="magnetic", orbit=[(0.13, 0.21, 0.37), (-0.13, 0.21, -0.37)])


def test_an_orbit_named_whole_or_modulo_centring_gives_one_answer():
    g = group("(0,0,γ)", FIG4)
    half = allowed_waves(g, (0, 0.21, 0), space_group="A 21 2 2", harmonic=1,
                         kind="magnetic", orbit=[(0, 0.21, 0), (0.5, -0.21, 0)])
    whole = allowed_waves(g, (0, 0.21, 0), space_group="A 21 2 2", harmonic=1,
                          kind="magnetic")
    assert len(half.orbit) == 2 and len(whole.orbit) == 4
    by_pos = {tuple(np.round(m.position % 1, 6)): m.basis for m in whole.orbit}
    for m in half.orbit:
        np.testing.assert_allclose(m.basis, by_pos[tuple(np.round(m.position % 1, 6))])


def test_the_whole_orbit_the_function_returns_can_be_named_back():
    g = group("(0,0,γ)", FIG4)
    kw = dict(space_group="A 21 2 2", harmonic=1, kind="magnetic")
    whole = allowed_waves(g, (0, 0.21, 0), **kw)
    named = [m.position for m in reversed(whole.orbit)]
    again = allowed_waves(g, (0, 0.21, 0), orbit=named, **kw)
    assert len(again.orbit) == 4
    for m, w in zip(again.orbit, reversed(whole.orbit), strict=True):
        np.testing.assert_allclose(m.position, w.position)
        np.testing.assert_allclose(m.basis, w.basis)


def test_an_orbit_named_partly_whole_or_twice_is_refused():
    g = group("(0,0,γ)", FIG4)
    kw = dict(space_group="A 21 2 2", harmonic=1, kind="magnetic")
    half = [(0, 0.21, 0), (0.5, -0.21, 0)]
    with pytest.raises(ValueError, match="centring image of an earlier one"):
        allowed_waves(g, half[0], orbit=[*half, (0, 0.71, 0.5)], **kw)
    with pytest.raises(ValueError, match="same member as an earlier one"):
        allowed_waves(g, half[0], orbit=[*half, (1, 0.21, 0)], **kw)


#: A ZrCuSiAs-type compound's 2a, 2b and 2c sites, written in origin choice 2.
ORIGIN_2 = {"O": (0.75, 0.25, 0), "Fe": (0.75, 0.25, 0.5), "La": (0.25, 0.25, 0.14)}


def _p4nmm(symbol):
    return candidate_groups(symbol, "(0,0,γ)", lambdas=[Fraction(1, 7)],
                            kind="magnetic", sites=ORIGIN_2)


def test_a_bare_symbol_with_two_origins_warns_with_what_each_implies():
    with pytest.warns(UserWarning, match=r"resolved to P 4/n m m:1.*"
                      r"P 4/n m m:1 → 4, 4, 8; P 4/n m m:2 → 2, 2, 2"):
        bare = _p4nmm("P 4/n m m")
    with pytest.warns(UserWarning, match="allowed_waves names space group"):
        allowed_waves(bare[0].group, ORIGIN_2["Fe"], space_group="P 4/n m m",
                      harmonic=1, kind="magnetic")


def test_a_symbol_that_names_its_setting_or_has_one_does_not_warn():
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        named = _p4nmm("P 4/n m m:2")
        allowed_waves(named[0].group, ORIGIN_2["Fe"], space_group="P 4/n m m:2",
                      harmonic=1, kind="magnetic")
        candidate_groups("C m c m", "(0,β,0)", lambdas=[Fraction(696, 1000)],
                         kind="magnetic", sites=[COLIN_HO])


@pytest.mark.parametrize("n, error", [(0, ValueError), (-1, ValueError), (True, TypeError),
                                      (1.0, TypeError)])
def test_a_harmonic_below_one_or_not_an_integer_is_refused(n, error):
    with pytest.raises(error, match="harmonic"):
        allowed_waves(group("(0,β,0)", COLIN), COLIN_HO, space_group="C m c m",
                      harmonic=n, kind="magnetic")


def test_the_kinds_extend_the_order_parameter_kinds():
    """Written out in ``superspace/`` (which imports nothing from
    ``representation/``), so held equal here."""
    assert WAVE_KINDS == (*ORDER_PARAMETER_KINDS, "occupational")


def test_an_unknown_kind_is_refused_naming_the_kinds():
    with pytest.raises(ValueError, match="unknown kind 'axial'.*'magnetic'"):
        allowed_waves(group("(0,β,0)", COLIN), COLIN_HO, space_group="C m c m",
                      harmonic=1, kind="axial")


@pytest.mark.parametrize("not_a_group", ["C m c m", ("C m c m", "(0,β,0)"), None])
def test_a_3d_group_and_q_in_place_of_a_superspace_group_is_refused(not_a_group):
    with pytest.raises(TypeError, match="SuperspaceGroup"):
        allowed_waves(not_a_group, COLIN_HO, space_group="C m c m", harmonic=1,
                      kind="magnetic")


def test_one_position_as_sites_or_a_bare_harmonic_is_refused_by_name():
    with pytest.raises(TypeError, match="not one position"):
        candidate_groups("C m c m", "(0,β,0)", lambdas=[Fraction(696, 1000)],
                         kind="magnetic", sites=COLIN_HO)
    with pytest.raises(TypeError, match="harmonics is a sequence"):
        candidate_groups("C m c m", "(0,β,0)", lambdas=[Fraction(696, 1000)],
                         kind="magnetic", sites=[COLIN_HO], harmonics=2)


def test_a_named_orbit_may_be_any_iterable():
    g = group("(0,0,γ)", FIG4)
    named = [(0, 0.21, 0), (0.5, -0.21, 0)]
    w = allowed_waves(g, named[0], space_group="A 21 2 2", harmonic=1, kind="magnetic",
                      orbit=(p for p in named))
    assert [tuple(m.position) for m in w.orbit] == named


def test_coefficients_needs_one_value_per_free_parameter():
    w = allowed_waves(group("(0,β,0)", COLIN), COLIN_HO, space_group="C m c m",
                      harmonic=1, kind="magnetic")
    assert w.coefficients(np.ones(4)).shape == (len(w.orbit), 2, 3)
    with pytest.raises(ValueError, match="4 free parameters"):
        w.coefficients([1.0])


# -- the rank cut ---------------------------------------------------------------

GAP_LINES = [("P n m a", "(0,β,0)"), ("C m c m", "(0,β,0)"), ("C 1 2/c 1", "(0,β,0)"),
             ("P 4/m m m", "(0,0,γ)"), ("P 63/m m c", "(0,0,γ)"), ("P 31 2 1", "(0,0,γ)"),
             ("P 4/m m m", "(1/2,0,γ)")]
GAP_SITES = [(0.17, 0.31, 0.23), (0, 0, 0), (0.5, 0, 0.29), (1 / 3, 2 / 3, 0.11),
             (0.17, 0.25, 0.23)]


def _gap(lines) -> dict:
    """Both cuts' margins over every candidate group of ``lines``: the
    projector's singular values either side of :data:`PROJECTOR_RANK_CUT`, and
    the row reduction's column maxima either side of :data:`BASIS_ZERO_TOL`."""
    sv: list[float] = []
    piv: list[tuple[float, bool]] = []
    idem: list[float] = []
    cases = 0
    for sg, q in lines:
        for kind in WAVE_KINDS:
            for c in candidate_groups(sg, q, lambdas=[Fraction(2917, 10000)], kind=kind,
                                      sites=[]):
                for site, n in itertools.product(GAP_SITES, (1, 2, 3, 4)):
                    ops, r_nu, stab, _, _ = cs._site_frame(c.group, site, cs.SITE_TOL)
                    trace: dict = {}
                    cs._fixed_basis([cs._action(ops[i], n, r_nu, kind) for i in stab],
                                    trace=trace)
                    sv += trace["sv"]
                    piv += trace.get("pivot", [])
                    idem += trace["idempotence"]
                    cases += 1
    sv_a = np.array(sv)
    out = {"cases": cases,
           "sv_dropped": float(sv_a[sv_a <= PROJECTOR_RANK_CUT].max(initial=0)),
           "sv_kept": float(sv_a[sv_a > PROJECTOR_RANK_CUT].min(initial=np.inf)),
           "idempotence": max(idem),
           "zero_largest": max((v for v, p in piv if not p), default=0.0),
           "pivot_smallest": min((v for v, p in piv if p), default=np.inf)}
    print(out)
    return out


def _assert_gaps(g: dict) -> None:
    assert g["sv_dropped"] < 1e-12 and g["sv_kept"] >= 1 - 1e-12 and g["idempotence"] < 1e-12
    # three orders of rounding below the zero test and six above it
    assert g["zero_largest"] < 1e-3 * BASIS_ZERO_TOL < BASIS_ZERO_TOL * 1e6 < g["pivot_smallest"]


@pytest.mark.slow
def test_the_projector_rank_cut_sits_in_a_gap():
    """The singular values of the stabiliser's Reynolds projector over every
    candidate group of seven lines, five sites, n = 1-4 and the three kinds:
    the dropped ones are rounding, the kept ones are >= 1 (an idempotent's
    nonzero singular values), and the projector is idempotent.  The same run
    measures the row reduction's zero test: every column maximum it treats as
    zero is rounding and every one it pivots on is far above
    :data:`BASIS_ZERO_TOL`.  The audit rows of both constants quote this run."""
    g = _gap(GAP_LINES)
    assert g["cases"] == 2640
    _assert_gaps(g)


def test_the_projector_rank_cut_sits_in_a_gap_fast():
    _assert_gaps(_gap([("C m c m", "(0,β,0)"), ("P 31 2 1", "(0,0,γ)")]))


# -- the basis is a function of the subspace -------------------------------------

def _rotations(k: int, seed: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(20):
        q, _ = np.linalg.qr(rng.normal(size=(k, k)))
        out.append(q)
    return out


def test_the_basis_does_not_depend_on_which_orthonormal_basis_the_svd_returns():
    """Reduced row-echelon form is unique for a span, so any orthonormal basis
    of one span gives the same rows.  A span with entries in the ratio 1:2, as
    hexagonal crystal axes give, is where a magnitude-ratio pivot rule picked
    its column by the last bit."""
    spans = [np.array([[1, 0, 2, 0, 0, 0], [0, 0, 0, 1, 0, 2]], dtype=float)]
    for c in candidate_groups("P 63/m m c", "(0,0,γ)", lambdas=[Fraction(2917, 10000)],
                              kind="magnetic", sites=[]):
        for site in ((0.17, 0.34, 0.25), (0.5, 0, 0), (1 / 3, 2 / 3, 0.25)):
            w = allowed_waves(c.group, site, space_group="P 63/m m c", harmonic=1,
                              kind="magnetic")
            if w.n_free:
                spans.append(w.basis.reshape(w.n_free, -1))
    assert len(spans) > 5
    for span in spans:
        q, _ = np.linalg.qr(span.T)
        ortho = q.T
        ref = cs._canonical(ortho)
        np.testing.assert_allclose(np.linalg.matrix_rank(np.vstack([ref, span])),
                                   span.shape[0])
        for rot in _rotations(span.shape[0], seed=len(span)):
            np.testing.assert_allclose(cs._canonical(rot @ ortho), ref, atol=1e-12)
