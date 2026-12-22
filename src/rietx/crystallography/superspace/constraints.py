"""The Fourier waves a (3+1)D (magnetic) superspace group allows on a site.

Given a superspace group as its operator list, a site of the average
structure, a harmonic n ≥ 1 and a kind, :func:`allowed_waves` returns the real
(cos, sin) Fourier coefficients the group allows on the site's representative,
and for every member of the site's orbit those coefficients as a linear map of
the free parameters.  :func:`candidate_groups` lists, for a parent space group,
a line of q and a kind, every group the line's small irreps give, each with
its per-site, per-harmonic counts, and picks none.

The rule
--------
A modulation of atom μ is A_μ(x₄) = Σ_n [A_μ,nc cos 2πn x₄ + A_μ,ns sin 2πn x₄]
with x₄ = q·(L + r_μ), the *full* basic position of the atom in cell L
(Perez-Mato, Ribeiro, Petříček & Aroyo 2012, *J. Phys.: Condens. Matter*
**24**, 163201, eqs (1)-(2); Petříček, Fuksa & Dušek 2010, *Acta Cryst.*
A**66**, 649, eq. (13), x₄,μ = k·r_μ), shifted by a global phase t (de Wolff,
Janssen & Janner 1981, *Acta Cryst.* A**37**, 625, eqs (3.9)-(3.10)).  An operation (R, θ | v, δ) of the
group, in the lattice basis of :mod:`.operators` (x₄ ↦ M·x + εx₄ + δ, with
qR = εq + M), that takes atom ν to atom μ + l imposes

    A_μ(εx₄ + δ + M·r_ν) = T(R, θ) A_ν(x₄)

(Perez-Mato 2012 eqs (5)-(7), whose τ₀ = τ + q·t is this basis's δ and whose
H_R is M; Petříček 2010 eqs (12)-(13)), with T = θ det(R) R for a moment
(``kind="magnetic"``, an axial, time-odd vector), R for a displacement
(``"displacive"``, a polar vector) and 1 for an occupation
(``"occupational"``, a scalar field: Perez-Mato 2012 p. 25 and Table 7; de
Wolff et al. 1981 eq. (3.13)).  R acts on a vector field **untransposed**, in
crystal-axis components, as :func:`rietx.crystallography.wyckoff.axial_basis`
and ``coordinate_basis`` take it; Rᵀ is for hkl only.  A lattice translation
(l, 0) leaves x₄ alone in this basis, so the coefficients of an orbit member
do not depend on which cell its position is written in.

For harmonic n, writing a = 2πn(δ + M·r_ν), the rule reads on the
coefficients

    (C_μ, S_μ) = K(a, ε) ⊗ T · (C_ν, S_ν),
    K(a, ε) = [[cos a, −ε sin a], [sin a, ε cos a]],

so ε = −1 reflects the (cos, sin) pair (at a = 0 it reverses the sine part
alone) and an internal shift c rotates the pair of harmonic n by 2πnc.

The operations that keep the site form its stabiliser H (modulo the
lattice), and the coefficients the group allows on the site are the fixed
space of that action.  It is read off the Reynolds average
P = |H|⁻¹ Σ_{h∈H} K⊗T(h), an exact projector onto the fixed space (the action
is a representation of H), whose nonzero singular values are ≥ 1 while the
zero ones are rounding; :data:`PROJECTOR_RANK_CUT` sits in that gap.  The
other operations carry the representative's coefficients onto each orbit
member: one operation per left coset of H, the first one
:func:`rietx.crystallography.symmetry.site_orbit`'s coset walk reaches, with
the same snap onto a special position (issue #215), so the orbit and its
maps are one answer.

Settings
--------
A site is written in some setting of its space group, and a superspace group
in some setting of its basic group.  ``space_group`` is required: the group's
basic operations (R, v), centrings included, must all be operations of it,
or the call is refused by name.  A :class:`.SuperspaceTransform` given as
``transform`` carries the group into the site's setting first
(:meth:`.SuperspaceGroup.transformed`), and the result is in that setting.
Nothing is restated silently.

Kinds
-----
``kind`` takes the vocabulary of
:data:`rietx.crystallography.representation.order_parameter.ORDER_PARAMETER_KINDS`
(``"magnetic"``, ``"displacive"``), which
:meth:`.SuperspaceOperator.harmonic_factor` and
:func:`~rietx.crystallography.representation.incommensurate.line_order_parameter`
already use for the same choice of T, plus ``"occupational"`` for a scalar.
The kind reads the moment M itself; the part a neutron sees (M ⟂ Q) is the
forward model's.

Not here
--------
n = 0 (the average structure's constraints are :mod:`rietx.crystallography.wyckoff`'s),
more than one modulation vector, crenel, sawtooth, ADP or rotation waves, the
structure factors, and any ranking of the candidates.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction

import numpy as np

from ..._nearmiss import check_choice
from ..representation.order_parameter import ORDER_PARAMETER_KINDS
from ..symmetry import (
    _COINCIDENCE_TOL,
    SITE_TOL,
    _coset_images,
    _group_arrays,
    _snapped_stabilizer,
    as_group,
    group_key,
)
from .operators import SuperspaceGroup, SuperspaceOperator, SuperspaceTransform

#: What a wave modulates, and so how it transforms (module docstring, § Kinds):
#: a moment (θ det(R) R), a displacement (R), an occupation (1).
WAVE_KINDS = (*ORDER_PARAMETER_KINDS, "occupational")

#: Rank cut on the singular values of the stabiliser's Reynolds projector
#: (:func:`_fixed_basis`): a singular value above it spans an allowed
#: coefficient.  The projector is idempotent, so its nonzero singular values
#: are ≥ 1 and its zero ones are rounding; any cut strictly between does the
#: same.  The measured gap is in ``_audit.py``'s row and asserted by
#: ``tests/test_superspace_constraints.py::test_the_projector_rank_cut_sits_in_a_gap``.
#: *(Chosen: WP-2381, 2026-12-22 — the middle of the proven gap (0, 1).)*
PROJECTOR_RANK_CUT = 0.5

#: Zero test of the row reduction that puts the allowed basis in reduced
#: row-echelon form (:func:`_canonical`): an entry of the working matrix at or
#: below it is not a pivot.  It changes no subspace and no count, only which
#: basis of the subspace is returned; its job is that symmetry's exact zeros
#: (rounding, under 1e-15) are never pivots, on every platform, and that the
#: entries a quarter-turn or rational phase gives always can be.  With a
#: rational part of q (M ≠ 0) a phase 2πn M·r within 1e-9 of a coordinate
#: zero moves the chosen basis, never the span.  The measured gap is in
#: ``_audit.py``'s row, asserted by the same test as :data:`PROJECTOR_RANK_CUT`.
#: *(Chosen: WP-2381, 2026-12-22 — the zero test of
#: ``representation.order_parameter._rref``, inside the measured gap.)*
BASIS_ZERO_TOL = 1e-9


@dataclass(frozen=True, eq=False)
class OrbitMember:
    """One member of the site's orbit.

    ``position`` is the member's fractional position (as the caller named it
    in ``orbit``, else the image in [0, 1)); ``operation`` is the group
    operation that carries the representative onto it (modulo the lattice);
    ``basis`` has the shape of :attr:`AllowedWaves.basis`: free parameter p
    puts ``basis[p, 0]`` on the cosine and ``basis[p, 1]`` on the sine of
    this member's n-th harmonic.
    """

    position: np.ndarray
    operation: SuperspaceOperator
    basis: np.ndarray


@dataclass(frozen=True, eq=False)
class AllowedWaves:
    """The n-th harmonic a group allows on one site, and on its orbit.

    ``basis`` is ``(n_free, 2, c)``: row p is the representative's
    (cos, sin) coefficients for free parameter p, c = 3 crystal-axis
    components for a moment or a displacement and 1 for an occupation.  It is
    in reduced row-echelon form over the flattened (cos₁..c, sin₁..c)
    coordinates, so a parameter that a single coefficient carries reads as a
    unit entry.  An empty basis (``n_free == 0``) means the group forbids that
    harmonic on the site.  Without a named ``orbit``, ``orbit[0]`` is the
    representative itself; with one, the members follow the named order and
    ``basis`` stays the representative's.
    ``group`` is the group used, in the site's setting (transformed when a
    ``transform`` was given).
    """

    group: SuperspaceGroup
    site: np.ndarray
    harmonic: int
    kind: str
    basis: np.ndarray
    orbit: tuple[OrbitMember, ...]

    @property
    def n_free(self) -> int:
        """The number of free real parameters of this harmonic on the orbit."""
        return int(self.basis.shape[0])

    def coefficients(self, params) -> np.ndarray:
        """Every orbit member's (cos, sin) coefficients, ``(n_members, 2, c)``,
        for the free parameters ``params`` (length :attr:`n_free`)."""
        p = np.asarray(params, dtype=float).reshape(-1)
        if p.shape[0] != self.n_free:
            raise ValueError(f"params has {p.shape[0]} values; this harmonic has "
                             f"{self.n_free} free parameters")
        return np.stack([np.tensordot(p, m.basis, axes=1) for m in self.orbit])


def _components(kind: str) -> int:
    return 1 if kind == "occupational" else 3


def _field_matrix(op: SuperspaceOperator, kind: str) -> np.ndarray:
    """T(R, θ): how the modulated quantity's components transform."""
    if kind == "occupational":
        return np.ones((1, 1))
    r = np.asarray(op.rotation, dtype=float)
    if kind == "magnetic":
        return op.theta * op.determinant * r
    return r


def _argument_shift(op: SuperspaceOperator, r_nu: np.ndarray) -> float:
    """δ + M·r_ν, the internal argument's shift at the source site."""
    return float(op.delta) + float(np.dot(op.m, r_nu))


#: cos and sin of 2πp at the quarter turns, exact (as
#: :meth:`.SuperspaceOperator.harmonic_factor` keeps them), so a group whose
#: shifts are 0, ¼, ½ or ¾ gives a basis with no rounding in it.
_QUARTER_TURNS = {Fraction(0): (1.0, 0.0), Fraction(1, 4): (0.0, 1.0),
                  Fraction(1, 2): (-1.0, 0.0), Fraction(3, 4): (0.0, -1.0)}


def _cos_sin(op: SuperspaceOperator, n: int, r_nu: np.ndarray) -> tuple[float, float]:
    """cos a, sin a for a = 2πn(δ + M·r_ν), exactly at a quarter turn."""
    if op.m == (0, 0, 0):
        exact = _QUARTER_TURNS.get((n * op.delta) % 1)
        if exact is not None:
            return exact
    a = 2.0 * np.pi * n * _argument_shift(op, r_nu)
    return float(np.cos(a)), float(np.sin(a))


def _action(op: SuperspaceOperator, n: int, r_nu: np.ndarray, kind: str) -> np.ndarray:
    """K(a, ε) ⊗ T on the flattened (cos₁..c, sin₁..c) coefficients."""
    c, s = _cos_sin(op, n, r_nu)
    e = op.epsilon
    k = np.array([[c, -e * s],
                  [s, e * c]])
    return np.kron(k, _field_matrix(op, kind))


def _canonical(rows: np.ndarray, trace: list | None = None) -> np.ndarray:
    """Reduced row-echelon form of a row basis (same span).

    Columns are taken in coordinate order; each pivot is the largest remaining
    entry of the first column with one above :data:`BASIS_ZERO_TOL` (partial
    pivoting), so the form is unique for the span and a parameter that a single
    coefficient carries reads as a unit entry.  ``trace``, when given, collects
    (largest entry of each column tested, whether it pivoted), for the test
    that measures the zero test's gap.
    """
    b = np.array(rows, dtype=float)
    k, m = b.shape
    r = 0
    for j in range(m):
        if r == k:
            break
        col = np.abs(b[r:, j])
        i = r + int(np.argmax(col))
        pivot = bool(col.max() > BASIS_ZERO_TOL)
        if trace is not None:
            trace.append((float(col.max()), pivot))
        if not pivot:
            continue
        b[[r, i]] = b[[i, r]]
        b[r] /= b[r, j]
        for other in range(k):
            if other != r:
                b[other] -= b[other, j] * b[r]
        b[:, j] = 0.0
        b[r, j] = 1.0
        r += 1
    if r != k:  # pragma: no cover - an orthonormal basis has rank k
        raise ArithmeticError(f"row reduction found {r} pivots for a basis of {k} rows")
    return b


def _fixed_basis(actions: list[np.ndarray], trace: dict | None = None) -> np.ndarray:
    """Row basis of the subspace every action fixes, via the Reynolds projector.

    ``trace``, when given, collects the projector's singular values (``"sv"``),
    its idempotence error and the row reduction's pivot tests (``"pivot"``),
    for the gap tests."""
    proj = np.mean(actions, axis=0)
    u, s, _ = np.linalg.svd(proj)
    if trace is not None:
        trace.setdefault("sv", []).extend(float(x) for x in s)
        trace.setdefault("idempotence", []).append(float(np.abs(proj @ proj - proj).max()))
    rank = int(np.count_nonzero(s > PROJECTOR_RANK_CUT))
    if rank == 0:
        return np.zeros((0, proj.shape[0]))
    return _canonical(u[:, :rank].T,
                      None if trace is None else trace.setdefault("pivot", []))


def _require_group(group) -> SuperspaceGroup:
    if isinstance(group, SuperspaceGroup):
        return group
    raise TypeError(
        f"group must be a SuperspaceGroup (an operator list), not "
        f"{type(group).__name__}: a 3D space group and q leave free the relative "
        f"phases the k -> -k operations fix. Build the group with "
        f"SuperspaceGroup.from_operations(q, ops), or take one from "
        f"candidate_groups(space_group, q, ...)")


def _require_harmonic(harmonic) -> int:
    if isinstance(harmonic, bool) or not isinstance(harmonic, (int, np.integer)):
        raise TypeError(f"harmonic is an integer n >= 1, not {harmonic!r}")
    n = int(harmonic)
    if n < 1:
        raise ValueError(
            f"harmonic must be >= 1, not {n}: n = 0 is the average structure, whose "
            f"constraints are rietx.crystallography.wyckoff's (coordinate_basis, "
            f"axial_basis), and harmonic -n is the complex conjugate of n")
    return n


def _require_kind(kind) -> str:
    check_choice("kind", kind, WAVE_KINDS)
    return kind


def _basic_key(rot) -> tuple:
    return tuple(int(round(float(x))) for x in np.asarray(rot).ravel())


def _check_setting(group: SuperspaceGroup, space_group) -> None:
    """Refuse a group whose basic operations are not operations of ``space_group``."""
    sg = as_group(space_group)
    _, rot, tran = _group_arrays(group_key(sg))
    by_r: dict = {}
    for i in range(len(rot)):
        by_r.setdefault(_basic_key(rot[i]), []).append(tran[i])
    for op in group.all_operations():
        v = np.array([float(t) for t in op.translation])
        found = False
        for t in by_r.get(_basic_key(op.rotation), ()):
            d = v - t
            d -= np.round(d)
            if np.all(np.abs(d) <= _COINCIDENCE_TOL):
                found = True
                break
        if not found:
            label = getattr(sg, "xhm", None)
            name = label() if callable(label) else str(space_group)
            raise ValueError(
                f"the superspace group's operation {op.xyz()!r} has the basic part "
                f"(R, v) of no operation of {name!r}: the group and the site are in "
                f"different basic settings (or the group is not over this space "
                f"group). Give transform=SuperspaceTransform(...) carrying the "
                f"group into the site's setting, or the space group the site's "
                f"coordinates are written in")


def _orbit_arrays(ops: tuple[SuperspaceOperator, ...]) -> tuple[np.ndarray, np.ndarray]:
    rot = np.array([np.asarray(o.rotation, dtype=float) for o in ops])
    tran = np.array([[float(t) for t in o.translation] for o in ops])
    return rot, tran


def _hits(images: np.ndarray, p: np.ndarray, tol: float) -> list[int]:
    d = images - p
    d -= np.round(d)
    return [int(i) for i in np.flatnonzero(np.all(np.abs(d) <= tol, axis=1))]


def _match_orbit(images: np.ndarray, named, centring: np.ndarray, tol: float) -> list[int]:
    """Index of the image each named position is.

    A published table lists an orbit either whole or modulo the centring
    translations (Stokes & Campbell 2022 Fig. 4 prints two of 4b's four
    members of an A-centred group); both are accepted.  Every named position
    must be a member, no two may be centring-equivalent, and the named ones
    and their centring images must cover the orbit.
    """
    named = [np.asarray(p, dtype=float).reshape(3) for p in named]
    taken: list[int] = []
    covered: set[int] = set()
    for p in named:
        hit = _hits(images, p, tol)
        if not hit:
            raise ValueError(
                f"position {tuple(round(float(x), 6) for x in p)} named in orbit is "
                f"not on the orbit of this site, whose {len(images)} members are "
                f"{[tuple(round(float(x), 6) for x in im) for im in images]}: the site "
                f"and the named orbit are different orbits, or in different settings")
        if hit[0] in covered:
            raise ValueError(
                f"position {tuple(round(float(x), 6) for x in p)} named in orbit is "
                f"the same member as an earlier one, or a centring image of it")
        taken.append(hit[0])
        for c in centring:
            covered.update(_hits(images, p + c, tol))
    if len(covered) != len(images):
        missing = [tuple(round(float(x), 6) for x in images[i])
                   for i in range(len(images)) if i not in covered]
        raise ValueError(
            f"orbit names {len(named)} positions, which with their centring images "
            f"cover {len(covered)} of the site's {len(images)} members; not named: "
            f"{missing}")
    return taken


def _site_frame(g: SuperspaceGroup, site, tol: float):
    """The operations, the snapped representative, its stabiliser and orbit.

    :func:`rietx.crystallography.symmetry.site_orbit`'s snap and coset walk
    over the superspace group's operations (modulo ℤ⁴), so the stabiliser is
    a subgroup and the orbit has |G| / |stabiliser| members.
    """
    ops = g.all_operations()
    rot, tran = _orbit_arrays(ops)
    x = np.asarray(site, dtype=float).reshape(3)
    snapped, _shift, stab = _snapped_stabilizer(rot, tran, x, tol)
    images, keep = _coset_images(rot, tran, snapped, min(tol, _COINCIDENCE_TOL))
    if len(images) * len(stab) != len(ops):
        raise ValueError(
            f"site {tuple(float(c) for c in x)} expands to {len(images)} images "
            f"against a stabiliser of order {len(stab)} in a group of order "
            f"{len(ops)} (modulo the lattice): tol={tol:g} admitted operations that "
            f"are not a subgroup, so the coordinates are not consistent with this "
            f"group's setting")
    return ops, snapped % 1.0, stab, images, keep


def allowed_waves(group, site, *, space_group, harmonic: int, kind: str,
                  transform: SuperspaceTransform | None = None,
                  orbit: Sequence | None = None,
                  tol: float = SITE_TOL) -> AllowedWaves:
    """The n-th harmonic Fourier coefficients ``group`` allows on ``site``.

    ``group`` is a :class:`.SuperspaceGroup` (an operator list; a 3D group and
    q are refused, since they leave free the relative phases the k → −k
    operations fix).  ``site`` is the representative's fractional position in
    the setting of ``space_group``, the 3D space group (symbol or group
    object) the site's coordinates are written in; the group's basic
    operations must be operations of it, or ``transform`` must carry the group
    there.  ``harmonic`` is n ≥ 1; ``kind`` is one of :data:`WAVE_KINDS`.
    ``orbit``, when given, is the orbit's positions as the caller lists them
    (a published table's order); each must be a member, all members must be
    named (whole, or modulo the centring translations as tables print it),
    and the result follows that order.  ``tol`` is the site tolerance
    of :func:`rietx.crystallography.symmetry.site_orbit`.

    Returns an :class:`AllowedWaves`: the representative's free (cos, sin)
    basis and every orbit member's map.  Built from Perez-Mato, Ribeiro,
    Petříček & Aroyo (2012), *J. Phys.: Condens. Matter* **24**, 163201,
    eqs (5)-(7), in the lattice basis of :mod:`.operators` (module docstring).

    The setting check trusts ``space_group`` to be the setting the site's
    coordinates are written in: no test on a point can see its setting.  The
    likeliest misuse is a site written in another setting of its space
    group than the group's (Colin et al. 2025, *Acta Cryst.* B**81**, 37,
    print one compound in Cmcm and in Amma); that is refused by name unless ``transform`` is given.
    """
    g = _require_group(group)
    n = _require_harmonic(harmonic)
    kind = _require_kind(kind)
    if transform is not None:
        if not isinstance(transform, SuperspaceTransform):
            raise TypeError(f"transform must be a SuperspaceTransform, not "
                            f"{type(transform).__name__}")
        g = g.transformed(transform)
    _check_setting(g, space_group)

    ops, r_nu, stab, images, keep = _site_frame(g, site, tol)
    basis = _fixed_basis([_action(ops[i], n, r_nu, kind) for i in stab])
    c = _components(kind)

    centring = np.array(sorted({tuple(float(t) for t in cen.translation)
                                for cen in g.centerings}))
    named = None if orbit is None else [np.asarray(p, dtype=float).reshape(3)
                                        for p in orbit]
    order = list(range(len(images))) if named is None else _match_orbit(
        images, named, centring, tol)
    members = []
    for pos_index, img in enumerate(order):
        op = ops[keep[img]]
        m_basis = (_action(op, n, r_nu, kind) @ basis.T).T
        position = images[img] if named is None else named[pos_index]
        members.append(OrbitMember(position=np.array(position), operation=op,
                                   basis=m_basis.reshape(-1, 2, c)))
    return AllowedWaves(group=g, site=r_nu, harmonic=n, kind=kind,
                        basis=basis.reshape(-1, 2, c), orbit=tuple(members))


@dataclass(frozen=True, eq=False)
class WaveCandidate:
    """One group a small irrep on the line gives, with its per-site counts.

    The irrep is identified by ``characters`` (its characters on the coset
    representatives of ``little``, the little group G_k on the line), never by
    a label.  ``order_parameter_dimension`` is the dimension of the order
    parameter's subspace a multidimensional irrep's isotropy group fixes (the
    free real parameters of its modes; Gallego et al. 2016, *J. Appl. Cryst.*
    **49**, 1941, Fig. 6 prints it as n for one atom carrying each mode
    once), and ``None`` for a one-dimensional irrep's N = 1 group.  ``counts`` maps
    (site label, harmonic) to the number of free real parameters
    (:attr:`AllowedWaves.n_free`) the group allows there.
    """

    group: SuperspaceGroup
    characters: np.ndarray
    little: object
    irrep_dimension: int
    order_parameter_dimension: int | None
    counts: Mapping


def candidate_groups(space_group, q, *, lambdas, kind: str, sites,
                     harmonics: Sequence[int] = (1,)) -> tuple[WaveCandidate, ...]:
    """Every (magnetic) superspace group the small irreps on a line give,
    with the free-parameter counts each allows on each site.  No pick.

    ``space_group`` is the parent (any symbol gemmi resolves); ``q`` the
    declared line (``"(0,β,0)"`` or a :class:`.ModulationVector`); ``lambdas``
    the position on it, which the little group needs to be built at (the
    groups do not depend on it); ``kind`` one of :data:`WAVE_KINDS` (a moment
    gives magnetic groups, containing {1′|000½}; a displacement or an
    occupation gives superspace groups); ``sites`` the average structure's
    sites, a mapping label → position or a sequence (labelled by index), in
    the parent's setting; ``harmonics`` the n ≥ 1 to count.

    Each one-dimensional small irrep gives one group, by the N = 1 rule
    (:func:`~rietx.crystallography.representation.incommensurate.n1_superspace_group`);
    a larger one gives one per class of order-parameter directions
    (:func:`~rietx.crystallography.representation.incommensurate.isotropy_superspace_groups`).
    Perez-Mato, Ribeiro, Petříček & Aroyo (2012), *J. Phys.: Condens. Matter*
    **24**, 163201, §§ 3-4.  The list is enumerated, never ranked: absences
    and a score belong to a later step.
    """
    from ..representation.incommensurate import (
        isotropy_superspace_groups,
        line_irreps,
        line_order_parameter,
        n1_superspace_group,
    )

    kind = _require_kind(kind)
    if isinstance(harmonics, (int, np.integer)):
        raise TypeError(f"harmonics is a sequence of integers n >= 1, such as "
                        f"({int(harmonics)},), not the bare integer {harmonics!r}")
    ns = [_require_harmonic(h) for h in harmonics]
    if isinstance(sites, Mapping):
        labelled = dict(sites)
    else:
        seq = list(sites)
        if seq and all(isinstance(x, (int, float, np.integer, np.floating)) for x in seq):
            raise TypeError(f"sites is a mapping label -> position or a sequence of "
                            f"positions, not one position {tuple(seq)!r}; pass "
                            f"[{tuple(seq)!r}]")
        labelled = dict(enumerate(seq))
    parity = "magnetic" if kind == "magnetic" else "displacive"
    out = []
    for irrep in line_irreps(space_group, q, lambdas):
        lop = line_order_parameter(irrep, kind=parity)
        if irrep.dimension == 1:
            found = [(n1_superspace_group(lop), None)]
        else:
            found = [(iso.group, int(iso.dimension))
                     for iso in isotropy_superspace_groups(lop)]
        for group, opd in found:
            _check_setting(group, space_group)
            counts = {}
            for label, pos in labelled.items():
                ops, r_nu, stab, _, _ = _site_frame(group, pos, SITE_TOL)
                for n in ns:
                    counts[(label, n)] = int(_fixed_basis(
                        [_action(ops[i], n, r_nu, kind) for i in stab]).shape[0])
            out.append(WaveCandidate(group=group,
                                     characters=np.array(irrep.characters),
                                     little=irrep.little,
                                     irrep_dimension=int(irrep.dimension),
                                     order_parameter_dimension=opd,
                                     counts=counts))
    return tuple(out)


__all__ = [
    "BASIS_ZERO_TOL",
    "PROJECTOR_RANK_CUT",
    "WAVE_KINDS",
    "AllowedWaves",
    "OrbitMember",
    "WaveCandidate",
    "allowed_waves",
    "candidate_groups",
]

