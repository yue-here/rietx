"""Preferred orientation in a TOPAS ``.inp``: March-Dollase, written and read, and
a spherical-harmonics texture, written.

rietx multiplies a reflection's intensity by the March factor
(r²·cos²α + sin²α/r)^(−3/2) averaged over the equivalent planes, where α is the
angle between a plane's normal and the axis's plane normal
(:mod:`rietx.model.preferred_orientation`: March 1932, *Z. Kristallogr.* 81,
285; Dollase 1986, *J. Appl. Cryst.* 19, 267). TOPAS has a statement for each
part of that, so the writer spells the equation out and no convention of a
macro is relied on (WP-1911). Page numbers are the printed ones of the public
TOPAS 5 *Technical Reference* (Bruker DOC-M88-EXX066 V5, October 2014):

- ``str_hkl_angle N h k l`` names the angle, in radians, between a reflection's
  plane normal and the normal of (h k l) (p. 187). The three indices are a
  plane's on every cell, as rietx's ``axis`` is, so a hexagonal c axis is
  ``0 0 1``;
- ``scale_pks E`` multiplies the peak intensities, and repeats (p. 173), so it
  stands beside the extinction's;
- § 11.5.4 "March-Dollase model" (p. 142) gives the same factor, with r and not
  1/r, as ``scale_pks = Multiplicities_Sum((p1^2 Cos(ang1)^2 +
  Sin(ang1)^2/p1)^(-1.5))``;
- ``Mi`` iterates the equivalents and ``M`` counts them (Tables 2.2 and 3.1,
  pp. 13 and 16). The manual does not say in words that
  ``Multiplicities_Sum`` divides by ``M``, so the writer spells the mean itself.

No file written here has been run in TOPAS.

The reader takes back that form, the manual's, and the library macro
``Preferred_Orientation(c, v, ang, hkl)`` or ``PO(…)``, documented as "based on
March (1932)" with the March parameter as ``v`` (p. 217). It takes one
direction per phase, which is what :class:`~rietx.PreferredOrientation` holds.
``PO_Two_Directions``, a second direction and every other ``scale_pks`` stay in
``model.coverage``. No macro body was read.

A spherical-harmonics texture is written the same way (:func:`texture_items`),
as rietx's own series over ``H``, ``K``, ``L`` and ``D_spacing``, which § 11.5
(p. 138, Table 11.1) lists for ``scale_pks`` and for this use. TOPAS's
``spherical_harmonics_hkl`` is not used: the manual states neither its
normalisation nor its frame. The reader does not take the series back, and
``model.coverage`` names its ``scale_pks``.
"""

from __future__ import annotations

import math
import re

from .topas_refined import Affine, Expr, RefinedSet, number

#: The path of the March parameter under its phase, and the key it is read by.
R_KEY = "preferred_orientation.r"

_MARCH_CALL = re.compile(r"\b(?:Preferred_Orientation|PO)\s*\(")
_OTHER_TEXTURE = re.compile(
    r"\b(?:PO_Two_Directions|PO_Spherical_Harmonics)\s*\(|\bspherical_harmonics_hkl\b")
_ANGLE = re.compile(r"\bstr_hkl_angle\s+([A-Za-z_]\w*)\s+([-+]?\d+)\s+([-+]?\d+)"
                    r"\s+([-+]?\d+)(?![\w.])")
_SCALE_PKS = re.compile(r"\bscale_pks\s*=([^;]*);")
_HKL = re.compile(r"\s*([-+]?\d+)\s+([-+]?\d+)\s+([-+]?\d+)\s*")

#: Angles (radians) an equation is compared with the March factor at, and the
#: relative difference allowed: the two are the same arithmetic, so it is
#: rounding, with room for a constant written to ten digits.
_TEST_ANGLES = (0.0, 0.3, 0.7, 1.1, math.pi / 2)
_SAME = 1e-9


# ----------------------------------------------------------------- writing

def march_equation(r: str, angle: str) -> str:
    """The orbit mean of the March factor as a TOPAS expression, over the texts
    of r and of the ``str_hkl_angle`` name."""
    return (f"Sum(({r}^2*Cos({angle})^2 + Sin({angle})^2/{r})^(-1.5), "
            f"Mi = 0, Mi < M, Mi = Mi+1)/M")


def _angle_name(ip: int, part: str) -> str:
    # one name per `str`, so a phase's magnetic part states its own
    return f"p{ip}_march_angle" + ("_magnetic" if part == "magnetic" else "")


def _angle_line(ip: int, phase, part: str) -> str:
    h, k, l_ = phase.preferred_orientation.axis
    return f"  str_hkl_angle {_angle_name(ip, part)} {h} {k} {l_}\n"


def march_lines(ip: int, phase) -> list[str]:
    """The structure-only writer's lines: r under its own name, held. None at
    r = 1, where the factor is 1 for every reflection."""
    po = phase.preferred_orientation
    if po is None or po.r.value == 1.0:
        return []
    name = f"p{ip}_{R_KEY.replace('.', '_')}"
    return [f"  prm !{name} {number(po.r.value)}",
            _angle_line(ip, phase, "all").rstrip("\n"),
            f"  scale_pks = {march_equation(name, _angle_name(ip, 'all'))};"]


def march_items(ip: int, phase, refined: RefinedSet, part: str) -> list:
    """The refined writer's items for one ``str``: r under its own name, free
    or held. None where r is held at 1."""
    po = phase.preferred_orientation
    if po is None:
        return []
    path = f"phases.{ip}.{R_KEY}"
    if po.r.value == 1.0 and not refined.affine(path, 1.0).terms:
        return []
    refined.named.add(path)
    return [_angle_line(ip, phase, part), "  scale_pks = ",
            Expr(march_equation("{0}", _angle_name(ip, part)),
                 [refined.affine(path, po.r.value)]), ";\n"]


def texture_stated(instrument) -> bool:
    """Whether a file written with ``instrument`` states a phase's texture: the
    series needs ψ, the angle between the scattering vector and the specimen's
    axis, which the geometry gives."""
    from ...model.preferred_orientation import TEXTURE_SAMPLE_PSI_DEG

    return instrument is not None and instrument.geometry.kind in TEXTURE_SAMPLE_PSI_DEG


def texture_items(ip: int, phase, refined: RefinedSet, instrument) -> list:
    """A spherical-harmonics texture as a ``scale_pks`` equation.

    P_h = 1 + Σ_t w_t·C_t·K_t(h) (Von Dreele 1997, *J. Appl. Cryst.* 30, 517,
    eq. 3; :mod:`rietx.model.preferred_orientation`). Each K_t is a polynomial
    of degree l in the unit vector along the reflection, and that vector is
    ``D_spacing`` times a linear function of ``H``, ``K``, ``L``, so
    w_t·K_t is written as ``D_spacing^l`` times a polynomial in the indices
    with numbers for coefficients. It is the same for every equivalent plane,
    so no sum over them is needed. The numbers hold at the written cell: a cell
    refined in TOPAS by one part in 10⁴ moves K_t by about l parts in 10⁴.
    Nothing is written where every coefficient is held at zero.
    """
    from ...crystallography.spherical_harmonics import texture_basis
    from ...model.preferred_orientation import (
        TEXTURE_SAMPLE_PSI_DEG,
        texture_term_weights,
    )

    block = phase.texture
    if block is None or not texture_stated(instrument):
        return []
    cell = phase.cell.lengths_angles()
    basis = texture_basis(phase.space_group, block.order, cell)
    weights = texture_term_weights([t.degree for t in basis.terms],
                                   TEXTURE_SAMPLE_PSI_DEG[instrument.geometry.kind])
    parts: list[Affine] = []
    terms = []
    for term, coef, weight in zip(basis.terms, basis.coefficients, weights, strict=True):
        path = f"phases.{ip}.texture.{term.name}"
        stored = block.coefficients.get(term.name)
        aff = refined.affine(path, 0.0 if stored is None else stored.value)
        if not aff.terms and aff.const == 0.0:
            continue
        poly = _harmonic_polynomial(term.degree, coef * weight, basis.rule, cell)
        terms.append(f"{{{len(parts)}}}*D_spacing^{term.degree}*({poly})")
        parts.append(aff)
    if not terms:
        return []
    return ["  scale_pks = ", Expr("1 + " + " + ".join(terms), parts), ";\n"]


def _harmonic_polynomial(degree: int, coef, rule, cell) -> str:
    """Σ coef·Y_ln of the unit vector along (H K L), over ``D_spacing^degree``,
    as a polynomial in the indices.

    ``spherical_harmonics.real_harmonics``' own recurrence, run on polynomials
    (exponents of H, K, L → coefficient) in place of numbers, with the 1 of a
    unit vector's length written as x² + y² + z² so every term has one degree.
    """
    import numpy as np

    from ...crystallography.adp import cartesian_basis
    from ...crystallography.spherical_harmonics import frame_matrix

    def mul(p, q):
        out: dict = {}
        for a, u in p.items():
            for b, v in q.items():
                key = (a[0] + b[0], a[1] + b[1], a[2] + b[2])
                out[key] = out.get(key, 0.0) + u * v
        return out

    def add(p, q, k=1.0):
        out = dict(p)
        for key, v in q.items():
            out[key] = out.get(key, 0.0) + k * v
        return out

    def times(p, k):
        return {key: k * v for key, v in p.items()}

    # rows: x, y, z of the texture frame over H, K, L (g = M⁻ᵀh)
    recip = np.linalg.inv(np.asarray(cartesian_basis(*cell), dtype=np.float64)).T
    rows = frame_matrix(rule, cell) @ recip
    axes = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    x, y, z = ({a: float(v) for a, v in zip(axes, row)} for row in rows)
    one = add(add(mul(x, x), mul(y, y)), mul(z, z))
    total: dict = {}
    re_, im_ = {(0, 0, 0): 1.0}, {}
    q_nn = 1.0 / math.sqrt(2.0)
    for n in range(degree + 1):
        if n > 0:
            q_nn *= math.sqrt((2 * n + 1) / (2 * n))
            re_, im_ = (add(mul(re_, x), mul(im_, y), -1.0),
                        add(mul(im_, x), mul(re_, y)))
        before: dict = {}
        last = {(0, 0, 0): q_nn}
        for j in range(n + 1, degree + 1):
            a = math.sqrt((4 * j * j - 1) / (j * j - n * n))
            b = math.sqrt(((j - 1) ** 2 - n * n) / (4 * (j - 1) ** 2 - 1))
            before, last = last, times(add(mul(z, last), mul(one, before), -b), a)
        if n == 0:
            total = times(last, float(coef[degree]) / math.sqrt(2.0 * math.pi))
        else:
            norm = math.sqrt(math.pi)
            total = add(total, mul(last, re_), float(coef[degree + n]) / norm)
            total = add(total, mul(last, im_), float(coef[degree - n]) / norm)
    floor = 1e-13 * max(map(abs, total.values()))    # the symmetry's zeros
    return " + ".join(
        "*".join([f"({number(v)})"] + [name if power == 1 else f"{name}^{power}"
                                        for name, power in zip("HKL", key) if power])
        for key, v in sorted(total.items(), reverse=True) if abs(v) > floor)


# ----------------------------------------------------------------- reading

def read_march(text: str, symbols, *, own_macro: bool):
    """``((h, k, l), read, spans)`` for the one March-Dollase correction ``text``
    states, or None.

    ``text`` is a ``str`` block with its strings blanked. ``read`` is the
    :class:`~.topas._Read` of r and ``spans`` the statements read, as offsets
    into ``text``. ``own_macro``: the file defines a macro of the library's
    name, so a call to it states nothing known.
    """
    from . import topas

    blanked = list(text)
    # a loop left as written reaches other phases too
    for m, close in topas._top_level_loops(text):
        blanked[m.start():close] = topas._blank(text[m.start():close])
    text = "".join(blanked)
    if _OTHER_TEXTURE.search(text):
        return None
    calls = list(_MARCH_CALL.finditer(text))
    found = []
    for m in calls:
        got = None if own_macro else _read_call(text, m, symbols)
        if got is None:
            return None
        found.append(got)
    angles = {}
    for m in _ANGLE.finditer(text):
        angles[m[1]] = (tuple(int(v) for v in m.groups()[1:]), m.span())
    for m in _SCALE_PKS.finditer(text):
        inner = _orbit_mean(m[1])
        if inner is None:
            continue
        got = _read_equation(inner, angles, symbols)
        if got is not None:
            hkl, read, angle_span = got
            found.append((hkl, read, [angle_span, m.span()]))
    if len(found) != 1 or not any(found[0][0]):
        return None
    return found[0]


def _usable(r) -> bool:
    from ...schemas.structure import MARCH_R_MIN

    return r is not None and math.isfinite(r) and r >= MARCH_R_MIN


def _read_call(text: str, call: re.Match, symbols):
    from . import topas

    args = topas._call_args(text, call.end() - 1)
    if args is None or len(args) != 4 or not (hkl := _HKL.fullmatch(args[3])):
        return None
    read = topas._read_tail(f"{args[0]} {args[1]}", symbols)
    if (read is None or not topas._ARG_EQUATION_REST.fullmatch(read.rest)
            or not _usable(read.value)):
        return None
    return (tuple(int(v) for v in hkl.groups()), read,
            [(call.start(), _after_call(text, call.end()))])


def _after_call(text: str, start: int) -> int:
    """One past the ``)`` closing the call whose arguments begin at ``start``."""
    depth = 1
    while depth:
        depth += {"(": 1, ")": -1}.get(text[start], 0)
        start += 1
    return start


def _orbit_mean(expr: str) -> str | None:
    """What ``expr`` averages over the equivalent planes, or None."""
    from .topas import _call_args

    m = re.match(r"\s*(Multiplicities_Sum|Sum)\s*\(", expr)
    if m is None or (args := _call_args(expr, m.end() - 1)) is None:
        return None
    tail = "".join(expr[_after_call(expr, m.end()):].split())
    if m[1] == "Multiplicities_Sum":
        return args[0] if len(args) == 1 and not tail else None
    loop = ["".join(a.split()) for a in args[1:]]
    if loop == ["Mi=0", "Mi<M", "Mi=Mi+1"] and tail == "/M":
        return args[0]
    return None


def _read_equation(inner: str, angles: dict, symbols):
    """The March factor's r and axis if ``inner`` is that factor of one named
    angle, compared by value at :data:`_TEST_ANGLES`."""
    from .topas import _Read
    from .topas_tof import _Eq, _Unreadable

    try:
        eq = _Eq(inner, {})
    except _Unreadable:
        return None
    names = {v for k, v in eq.toks if k == "name"}
    used = [a for a in angles if a in names]
    if len(used) != 1:
        return None
    (angle,) = used
    refs = sorted(n for n in names - {angle} if n in symbols)
    if set(refs) & set(getattr(symbols, "several", ())):
        return None
    table = {n: symbols[n] for n in refs}

    def at(a: float, d: float) -> float:
        eq.names = {**table, angle: a}
        return eq(d)

    def march(r: float) -> bool:
        for a in _TEST_ANGLES:
            want = (r * r * math.cos(a) ** 2 + math.sin(a) ** 2 / r) ** -1.5
            for d in (1.0, 2.3):
                if abs(at(a, d) - want) > _SAME * want:
                    return False
        return True

    try:
        r = at(0.0, 1.0) ** (-1.0 / 3.0)
        if not _usable(r) or not march(r):
            return None
        # a name must be r itself, at another value too: one that is r only as
        # stored would refine as something else
        if refs:
            table[refs[0]] = 1.25 * r
            if len(refs) != 1 or not march(1.25 * r):
                return None
            table[refs[0]] = symbols[refs[0]]
    except (_Unreadable, ArithmeticError, ValueError, TypeError):
        return None
    hkl, span = angles[angle]

    def is_r(v) -> bool:
        return isinstance(v, (int, float)) and abs(v - r) <= _SAME * r

    if refs:
        (name,) = refs
        doubt = getattr(symbols, "doubts", {}).get(name, ())
        if doubt:
            symbols.said.update(dict.fromkeys(doubt))
        return hkl, _Read(float(table[name]), None, expr=name, refs=(name,),
                          doubt=tuple(doubt)), span
    r = next((v for k, v in eq.toks if k == "num" and is_r(v)), r)
    return hkl, _Read(float(r), None), span
