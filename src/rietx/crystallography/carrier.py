"""A phase's blocks, carried into another cell of the same crystal or refused.

A builder that restates a phase in another cell (``magnetic_supercell``
today, a change of basis later) writes the child's atoms, cell, group and
scale itself.  Every other block the parent declares is this module's: it is
either carried **exactly**, so that the child with no new content computes
the parent's pattern, or refused by name before any work.  A block dropped
in silence is the failure this module exists to prevent: the child then
computes another pattern, and nothing says so.

"Exactly" is one test.  The child's value must be determined by the parent's
value and the transform alone, and the child's pattern must equal the
parent's to rounding.  :data:`CARRIED`, :data:`REFUSED` and :data:`STATED`
partition :class:`~rietx.schemas.structure.Phase`'s fields, and
:data:`ATOM_CARRIED`, :data:`ATOM_REFUSED` and :data:`ATOM_STATED` partition
:class:`~rietx.schemas.structure.Atom`'s; a test walks both against the live
models, so a new field fails until it is placed.

The transform is ``basis``, the BNS P: its columns are the child's axes in
the parent's (``2a,b,a+c`` is ``((2,0,1),(0,1,0),(0,0,1))``), as
``supercell.child_basis`` and ``operators.parse_transform`` return it.  A
reflection's child indices are the row h′ = h·P, its parent indices
h = h′·P⁻¹.

Values come through with their bounds and units, and never with their
``vary`` flag or esd: which parameters a fit frees is its plan's call, and
an esd belongs to the fit that measured it.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import gcd, isfinite, lcm

from ..schemas.common import Parameter
from ..schemas.structure import Phase, PreferredOrientation, StephensStrain
from .stephens import S_EXPONENTS, S_NAMES

#: What reaches the child unchanged, and why that is exact.
CARRIED: dict[str, str] = {
    "lor_size": "a width law in 2θ alone (1/cosθ): the same crystallites in "
                "any cell",
    "lor_strain": "a width law in 2θ alone (tanθ)",
    "gauss_size": "a width law in 2θ alone (1/cos²θ)",
    "gauss_strain": "a width law in 2θ alone (tan²θ)",
    "magnetic_lor_size": "a width law in 2θ alone, on the magnetic reflections",
    "magnetic_lor_strain": "a width law in 2θ alone, on the magnetic "
                           "reflections",
    "extinction": "x ∝ ext·|F|²·(λ/V)² (Sabine, Von Dreele & Jørgensen 1988, "
                  "*Acta Cryst.* A44, 374, eq. 6), and on every parent reflection the "
                  "child's F and V are both |det P| times the parent's",
    "particle_radius_um": "Brindley's radius is the specimen's, and the "
                          "child's linear absorption is the parent's",
    "preferred_orientation": "the axis is a reciprocal direction, restated as "
                             "h·P; the March factor reads only its angle "
                             "to each reflection, and the sum over a parent "
                             "orbit is the sum over the child orbits it "
                             "splits into",
    "microstrain": "σ²(M) is a quartic form in h, restated by substituting "
                   "h = h′·P⁻¹ (exact rational coefficients)",
    "formula_units": "a cell count: the child cell holds |det P| parent cells, "
                     "so its Z is the parent's times |det P|",
    "propagation_vector": "a parent k whose child indices k·P are "
                          "integers names reflections of the child lattice "
                          "itself, so the child states it through its cell",
}

#: What the builder states itself, from the parent and the transform.
STATED: dict[str, str] = {
    "name": "the builder's",
    "space_group": "the child group, derived",
    "symmetry_operations": "the child group, derived",
    "cell": "the parent's cell carried through the transform, its bounds "
            "with it where they map exactly",
    "atoms": "the parent's atoms placed in the child cell",
    "scale": "the parent's over |det P|², its bounds with it",
    "floating_origin": "the parent's declaration",
}

#: What cannot reach the child exactly, and why.
REFUSED: dict[str, str] = {
    "texture": "its harmonics are tabulated in the parent's Laue class and "
               "axes; restated in the child's they are a different expansion, "
               "which this module does not derive",
    "rigid_bodies": "a body names the parent's atom labels, which the child "
                    "splits into several sites",
    "restraints": "a restraint names the parent's atoms by index and "
                  "symmetry operation, and the child renumbers both",
    "peak_equations": "an equation reads h, k, l in the parent's axes, and "
                      "this module does not rewrite an expression",
    "tables": "a table is read by the parent's peak equations, which this "
              "module does not carry, and one read at h, k or l is in the "
              "parent's axes",
    "distortion_modes": "the modes are stated against the parent's own "
                        "reference structure, which is not the child's",
    "magnetic_symmetry": "the parent already states a magnetic structure, and "
                         "restating it is not this builder's job",
    "parent_cell": "the parent is itself stated through a cell above it, and "
                   "the child would need that chain composed",
    "intensities": "a structure-free phase's intensities are per reflection "
                   "of the parent's orbits, which the child's group can split",
    "extracted_intensities": "the table is per reflection of the parent's "
                             "orbits, which the child's group can split",
    "modulation": "a modulation's q and its waves are stated in the parent's "
                  "axes and on its atoms, and this module does not restate "
                  "a superspace description in a child cell",
}

#: Per atom: what the builder states, what arrives, what is refused.
ATOM_STATED = {"label": "parent label + a suffix per child site",
               "species": "the parent's",
               "x": "the parent's coordinate placed in the child cell",
               "y": "as x", "z": "as x"}
ATOM_CARRIED = {"occ": "a site property, with its bounds",
                "biso": "isotropic, so the same in every cell, with its bounds",
                "disorder_assembly": "a label nothing in the model reads",
                "disorder_group": "a label nothing in the model reads; a "
                                  "negative one is refused where the child "
                                  "splits the site's orbit"}
ATOM_REFUSED = {"aniso": "a tensor turns with each image's rotation",
                "moment": "the parent already states a magnetic structure",
                "waves": "a wave is stated against the parent's modulation, "
                         "which is refused (REFUSED['modulation'])"}


class BlockNotCarried(ValueError):
    """A block of the parent that the child cannot carry exactly.

    A ``ValueError``, so a caller catching the builder's refusals catches it
    too; ``field`` is the :class:`~rietx.schemas.structure.Phase` (or
    ``atoms[i].<name>``) field refused.
    """

    def __init__(self, message: str, field: str):
        super().__init__(message)
        self.field = field


@dataclass(frozen=True)
class CarriedBlocks:
    """What :func:`carry_blocks` hands the builder.

    ``phase`` holds keyword arguments for the child ``Phase`` (the carried
    blocks only).  ``atoms[j]`` holds the keyword arguments every child site
    of parent atom ``j`` takes (occupancy, Biso, disorder labels).  ``scale``
    is the child's scale.  ``cell_bounds`` holds the child's six cell
    ``(min, max)`` pairs where the parent's map exactly (a diagonal transform
    with a positive diagonal), and is ``None`` where the parent states none;
    ``cell_refusal`` is the refusal text for a child that states its own six
    parameters while the parent's bounds do not map, and a child stated
    through ``Phase.parent_cell`` carries the parent's bounds there instead.
    """

    phase: dict
    atoms: tuple[dict, ...]
    scale: Parameter
    cell_bounds: tuple[tuple[float, float], ...] | None
    cell_refusal: BlockNotCarried | None


def _refusal(verb: str, field: str, why: str, fix: str | None = None) -> BlockNotCarried:
    fix = fix or (f"Drop it on the parent (parent.model_copy(update="
                  f"{{'{field}': None}})) and build again, or set it on the "
                  f"child after building")
    return BlockNotCarried(
        f"{verb}: the parent declares {field} and the child cannot carry it "
        f"exactly: {why}. {fix}.", field)


def _matrix(basis) -> list[list[Fraction]]:
    return [[Fraction(v) for v in row] for row in basis]


def _inverse(m: list[list[Fraction]]) -> list[list[Fraction]]:
    n = len(m)
    a = [row[:] + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(m)]
    for col in range(n):
        pivot = next(r for r in range(col, n) if a[r][col] != 0)
        a[col], a[pivot] = a[pivot], a[col]
        p = a[col][col]
        a[col] = [v / p for v in a[col]]
        for r in range(n):
            if r != col and a[r][col] != 0:
                f = a[r][col]
                a[r] = [v - f * w for v, w in zip(a[r], a[col], strict=True)]
    return [row[n:] for row in a]


def _determinant(m: list[list[Fraction]]) -> Fraction:
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def _positive_diagonal(m: list[list[Fraction]]) -> bool:
    return all((m[i][j] > 0) if i == j else (m[i][j] == 0)
               for i in range(3) for j in range(3))


def _restated(p: Parameter, factor: float = 1.0) -> Parameter:
    """A value with its bounds and unit, times a positive ``factor``."""
    return Parameter(value=p.value * factor, min=p.min * factor,
                     max=p.max * factor, unit=p.unit)


def _bounded(p: Parameter) -> bool:
    return isfinite(p.min) or isfinite(p.max)


def _row_times(h, m: list[list[Fraction]]) -> list[Fraction]:
    """The row vector h·m."""
    return [sum(Fraction(h[j]) * m[j][i] for j in range(3)) for i in range(3)]


def child_axis(axis, basis) -> tuple[int, int, int]:
    """A reciprocal direction's child indices h·P, as the shortest integer
    triple along it (only the direction is read).

    P is fractional for a centred parent's primitive magnetic cell, so h·P
    may be too (``C m c m`` at k = (0, 0, ½): (1, 0, 0) gives (½, ½, 0)).  The
    row is scaled by the lcm of its denominators first, which leaves the
    direction, and so the March-Dollase factor (Dollase 1986, *J. Appl.
    Cryst.* 19, 267: it reads only the angle between the axis and each
    reflection), as it was.
    """
    h = _row_times(axis, _matrix(basis))
    scale = lcm(*(v.denominator for v in h))
    ints = [int(v * scale) for v in h]
    g = gcd(*ints)
    return tuple(v // g for v in ints)


def stephens_map(basis) -> list[list[Fraction]]:
    """The 15×15 map from the parent's Stephens coefficients to the child's.

    σ²(h) = Σ S_HKL h^H k^K l^L on the parent's indices; on the child's,
    h = h′·P⁻¹, so each monomial expands into the child's monomials with
    exact rational coefficients.  ``map[c][p]`` is the weight of parent
    coefficient p in child coefficient c.  The form is Stephens (1999, *J.
    Appl. Cryst.* 32, 281, eq. 3): σ²(M_hkl) = Σ S_HKL h^H k^K l^L over
    H + K + L = 4.
    """
    inv = _inverse(_matrix(basis))
    index = {e: i for i, e in enumerate(S_EXPONENTS)}
    out = [[Fraction(0)] * len(S_EXPONENTS) for _ in S_EXPONENTS]
    for p, exps in enumerate(S_EXPONENTS):
        poly: dict[tuple[int, int, int], Fraction] = {(0, 0, 0): Fraction(1)}
        for comp, power in enumerate(exps):
            for _ in range(power):
                grown: dict[tuple[int, int, int], Fraction] = {}
                for e, coeff in poly.items():
                    for j in range(3):
                        c = inv[j][comp]     # h[comp] = Σ_j h′[j]·P⁻¹[j][comp]
                        if c:
                            f = list(e)
                            f[j] += 1
                            key = (f[0], f[1], f[2])
                            grown[key] = grown.get(key, Fraction(0)) + coeff * c
                poly = grown
        for e, coeff in poly.items():
            out[index[e]][p] += coeff
    return out


def _child_stephens(block: StephensStrain, basis) -> StephensStrain:
    """The child's coefficients.  Values and unit come through; ``min`` and
    ``max`` are inert on a Stephens component (σ² ≥ 0 couples all fifteen,
    so it is a cone, never a box), so the child takes the defaults."""
    m = stephens_map(basis)
    s = [getattr(block, n) for n in S_NAMES]
    return StephensStrain(**{
        name: Parameter(value=float(sum(m[c][p] * Fraction(s[p].value)
                                        for p in range(len(S_NAMES)))),
                        unit=s[c].unit)
        for c, name in enumerate(S_NAMES)})


def carry_blocks(parent: Phase, basis, *, verb: str,
                 splits_orbits: bool) -> CarriedBlocks:
    """The parent's blocks for a child in the cell ``basis``, or a refusal.

    ``verb`` names the caller in a refusal (``"magnetic_supercell()"``).
    ``splits_orbits`` says whether a parent site's symmetry copies can land
    on different child sites: true whenever |det P| > 1 (lattice cosets)
    or the child's group is smaller than the parent's.

    Raises :class:`BlockNotCarried` for the first block that cannot be
    carried, naming it, why, and what to do.  Call it before any work.
    """
    m = _matrix(basis)
    n = abs(_determinant(m))
    for field in ("texture", "rigid_bodies", "restraints", "peak_equations",
                  "tables", "distortion_modes", "magnetic_symmetry", "parent_cell",
                  "modulation"):
        value = getattr(parent, field)
        if value not in (None, [], (), {}):
            fix = None
            if field in ("rigid_bodies", "restraints", "peak_equations"):
                fix = (f"Drop it on the parent (parent.model_copy(update="
                       f"{{'{field}': []}})) and build again, or set it on the "
                       f"child after building")
            if field == "tables":
                fix = ("Drop them on the parent (parent.model_copy(update="
                       "{'tables': {}, 'peak_equations': []})) and build again, "
                       "or set them on the child after building")
            if field == "magnetic_symmetry":
                fix = ("Drop it on the parent, building from its nuclear "
                       "phase (no magnetic_symmetry, no atom moment), or set "
                       "the moments on the child after building")
            raise _refusal(verb, field, REFUSED[field], fix)
    for j, atom in enumerate(parent.atoms):
        if atom.moment is not None:
            raise _refusal(verb, "magnetic_symmetry", REFUSED["magnetic_symmetry"]
                           + f" (atom {atom.label!r} carries a moment)",
                           "Drop it on the parent, building from its nuclear "
                           "phase (no magnetic_symmetry, no atom moment), or set "
                           "the moments on the child after building")
    if parent.extracted_intensities is not None:
        raise _refusal(verb, "extracted_intensities",
                       REFUSED["extracted_intensities"],
                       "Drop it on the parent (intensities='structure', no "
                       "table) and build again, or extract the child's own "
                       "table after building")
    if parent.intensities != "structure":
        raise _refusal(verb, "intensities", REFUSED["intensities"],
                       "Set intensities='structure' on the parent and build "
                       "again, or set the child's intensities after building")
    if parent.propagation_vector is not None:
        k = [Fraction(v) for v in parent.propagation_vector]
        kc = _row_times(k, m)
        if any(v.denominator != 1 for v in kc):
            raise _refusal(
                verb, "propagation_vector",
                f"its child indices k·P = ({', '.join(map(str, kc))}) are "
                f"not integers, so the satellites are not child reflections, "
                f"and a child that states a magnetic group cannot also state "
                f"a k", "Drop it on the parent (parent.model_copy(update="
                "{'propagation_vector': None})) and build again")
    for j, atom in enumerate(parent.atoms):
        for axis in ("x", "y", "z"):
            if _bounded(getattr(atom, axis)):
                raise _refusal(
                    verb, f"atoms[{j}].{axis}",
                    f"atom {atom.label!r} bounds {axis}, and a child "
                    f"coordinate mixes the parent's through the transform and "
                    f"each image's operation, so a box does not map to a box",
                    "Clear the bound on the parent and build again, or bound "
                    "the child's coordinates after building")
        group = atom.disorder_group
        if splits_orbits and group is not None and group.strip().startswith("-"):
            raise _refusal(
                verb, f"atoms[{j}].disorder_group",
                f"atom {atom.label!r} has a negative disorder_group ({group}), "
                f"which says its symmetry copies are alternatives of each "
                f"other, and the child lists some of those copies as "
                f"separate sites", "Clear it on the parent and build again, "
                "or label the child's sites after building")

    phase: dict = {}
    for field in ("lor_size", "lor_strain", "gauss_size", "gauss_strain",
                  "magnetic_lor_size", "magnetic_lor_strain", "extinction"):
        source = getattr(parent, field)
        if source is not None:
            phase[field] = _restated(source)
    if parent.particle_radius_um is not None:
        phase["particle_radius_um"] = parent.particle_radius_um
    if parent.formula_units is not None:
        z = parent.formula_units * n
        if z.denominator != 1:
            raise _refusal(verb, "formula_units",
                           f"Z·|det P| = {parent.formula_units}·{n} = {z} is not a "
                           f"whole number of formula units")
        phase["formula_units"] = int(z)
    if parent.preferred_orientation is not None:
        po = parent.preferred_orientation
        phase["preferred_orientation"] = PreferredOrientation(
            axis=child_axis(po.axis, basis), r=_restated(po.r))
    if parent.microstrain is not None:
        phase["microstrain"] = _child_stephens(parent.microstrain, basis)

    atoms = tuple({"occ": _restated(a.occ), "biso": _restated(a.biso),
                   "disorder_assembly": a.disorder_assembly,
                   "disorder_group": a.disorder_group} for a in parent.atoms)
    scale = _restated(parent.scale, float(1 / (n * n)))

    cell = parent.cell
    names = ("a", "b", "c", "alpha", "beta", "gamma")
    params = [getattr(cell, name) for name in names]
    cell_bounds = None
    cell_refusal = None
    if any(_bounded(p) for p in params):
        if _positive_diagonal(m):
            factors = [float(m[0][0]), float(m[1][1]), float(m[2][2]), 1.0, 1.0, 1.0]
            cell_bounds = tuple((p.min * f, p.max * f)
                                for p, f in zip(params, factors, strict=True))
        else:
            bounded = [f"cell.{name}" for name, p in zip(names, params, strict=True)
                       if _bounded(p)]
            cell_refusal = _refusal(
                verb, bounded[0],
                f"the parent bounds {', '.join(bounded)}, and under a transform "
                f"that mixes the axes each child length and angle depends on "
                f"several of the parent's, so a box does not map to a box",
                "Clear the bounds on the parent and build again, bound the "
                "child's cell after building, or state the child through the "
                "parent's cell (parent_cell=True), which keeps them")
    return CarriedBlocks(phase=phase, atoms=atoms, scale=scale,
                         cell_bounds=cell_bounds, cell_refusal=cell_refusal)
