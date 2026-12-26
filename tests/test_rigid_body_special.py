"""A rigid body on a special position (WP-1807, #876).

The rotation DOFs are the axial directions the origin's site symmetry fixes,
``wyckoff.axial_basis`` (0, 1 or 3 of them), and the origin keeps its site
basis.  Two refusals keep a body on its sites: ``RIGID_BODY_NOT_INVARIANT``
(an atom on an element its origin is not on, a torsion moving an on-site
atom, a site in rhombohedral axes, a template that does not map onto itself)
and ``RIGID_BODY_IMAGE_OVERLAP`` (a body straddling a symmetry element, the
silent doubled composition of #876).

The cases are the design's (``r6-design-20261015``): diacetylene at 5 K on
the Pnma mirror (COD 1577467, against its Wombat profile), perhydropyrene's
half molecule on the P2₁/n centre (COD 1550439), a constructed body on the
C2/c 2-fold, PbSO₄'s SO₄ on its mirror (``gsas2_pbso4.gpx``, #876's own) and
HKUST-1's BTC linker on .3m (COD 4002052).
"""

from __future__ import annotations

import math
import re
import warnings
from pathlib import Path

import numpy as np
import pytest

from rietx import Instrument, PatternData, Refinement
from rietx.crystallography import rotation
from rietx.crystallography.bodies import (
    add_body,
    body_from_atoms,
    place_body_atoms,
    zmatrix_body_from_atoms,
)
from rietx.crystallography.cif import structure_from_cif
from rietx.crystallography.magnetic.operators import allowed_moment_basis
from rietx.crystallography.symmetry import resolve_group, site_orbit
from rietx.crystallography.wyckoff import axial_basis, coordinate_basis
from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure
from rietx.io.readers import read_pattern
from rietx.model.forward import WINDOW_MIN_DEG, compile_model
from rietx.optimize.qpa import phase_zmv
from rietx.params.bodies import RigidBodyBlock, compose_rotation
from rietx.params.derived import cartesian_frame
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.structure import (
    RIGID_BODY_INVARIANCE_TOL,
    RIGID_BODY_OVERLAP_FACTOR,
    Atom,
    BodyTorsion,
    BondRestraint,
    Cell,
    Phase,
    Structure,
    ZLine,
)
from rietx.strategy.staged import RefinementPlan, Stage

DATA = Path(__file__).parent / "data"
OUT = Path(__file__).parent / "output"
LAB = Instrument.debye_scherrer(wavelength=1.5406)
LAB.profile.w.value = 8e-3
BODY = ["phases.*.rigid_bodies.*.origin.dof.*", "phases.*.rigid_bodies.*.rotation.*"]
#: the deposited body origin of COD 1577467 (the molecule's centre, the
#: midpoint of C2 and C3) and GSAS-II's esds on it, from the same 943 points
DIAC_X, DIAC_X_ESD = 0.12673, 0.00105
DIAC_Z, DIAC_Z_ESD = 0.49939, 0.00212


# ------------------------------------------------------------------ helpers
def _fixed(phase: Phase) -> Phase:
    """``phase`` with every coordinate's refine flag cleared: left to the plan
    (``None``), which is what ``False`` meant before WP-2341."""
    d = phase.model_dump()
    for a in d["atoms"]:
        for c in "xyz":
            a[c]["vary"] = None
    return Phase.model_validate(d)


def _with_body(phase: Phase, *bodies) -> Structure:
    return Structure(phases=[Phase.model_validate(
        {**phase.model_dump(), "rigid_bodies": [b.model_dump() for b in bodies]})])


def _counts(phase: Phase) -> dict[str, float]:
    zmv = phase_zmv(phase.space_group, phase.cell.lengths_angles(),
                    [(a.species, a.x.value, a.y.value, a.z.value, a.occ.value)
                     for a in phase.atoms])
    return {k: round(v, 9) for k, v in zmv.element_counts.items()}


def _dofs(table: ParameterTable, b: int = 0) -> tuple[int, int]:
    paths = [e.path for e in table.entries]
    return (sum(f".rigid_bodies.{b}.origin.dof." in p for p in paths),
            sum(f".rigid_bodies.{b}.rotation." in p for p in paths))


def _xyz(phase: Phase) -> np.ndarray:
    return np.array([[a.x.value, a.y.value, a.z.value] for a in phase.atoms])


def _decoded_xyz(table: ParameterTable, values, n: int) -> np.ndarray:
    return np.array([[values[f"phases.0.atoms.{j}.{c}"] for c in "xyz"]
                     for j in range(n)])


def _cart(frac: np.ndarray, cell) -> np.ndarray:
    return frac @ np.asarray(cartesian_frame(tuple(cell)), dtype=np.float64).T


def _distances(cart: np.ndarray) -> np.ndarray:
    return np.linalg.norm(cart[:, None] - cart[None], axis=2)


def _quat(deg: float, axis) -> np.ndarray:
    a = np.asarray(axis, dtype=np.float64) / np.linalg.norm(axis)
    return np.asarray(rotation.canonical_quaternion(np.asarray(
        rotation.quaternion_from_vector(math.radians(deg) * a))), dtype=np.float64)


def _angle_deg(qa, qb) -> float:
    ra = np.asarray(rotation.matrix_from_quaternion(np.asarray(qa)))
    rb = np.asarray(rotation.matrix_from_quaternion(np.asarray(qb)))
    return math.degrees(float(np.linalg.norm(
        np.asarray(rotation.vector_from_matrix(ra @ rb.T)))))


def _draw(result, stem: str) -> None:
    from rietx.viz.plots import plot_result

    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / f"{stem}.png"))


def _synthesize(structure: Structure, ins: Instrument, tt, *, peak: float,
                background: float, seed: int) -> PatternData:
    blank = PatternData(two_theta=list(tt), intensity=np.zeros(len(tt)).tolist())
    model = compile_model(structure, ins, blank, mode="rietveld")
    table = ParameterTable(structure, ins)
    y = model.evaluate(table.decode(table.x0()))
    y = y * (peak / y.max()) + background
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


def _diacetylene() -> Phase:
    return _fixed(structure_from_cif(str(DATA / "cod_1577467.cif")).phases[0])


def _diacetylene_body(phase: Phase, **kw):
    return body_from_atoms(phase, [a.label for a in phase.atoms], "C4H2", **kw)


def _pbso4() -> Phase:
    return _fixed(to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0])


def _pbso4_with_o5_image(dy: float = 0.0) -> Phase:
    """#876's five-atom SO₄: S2, O3, O4, O5 and O5's mirror image O5′, all
    moved ``dy`` in y."""
    d = _pbso4().model_dump()
    o5 = next(a for a in d["atoms"] if a["label"] == "O5")
    d["atoms"].append({**o5, "label": "O5p",
                       "y": {**o5["y"], "value": 0.5 - o5["y"]["value"]}})
    for a in d["atoms"]:
        if a["label"] in ("S2", "O3", "O4", "O5", "O5p"):
            a["y"]["value"] += dy
    return Phase.model_validate(d)


SO4_5 = ["S2", "O3", "O4", "O5", "O5p"]


# ----------------------------------------------------- (a) the axial basis
class _Op:
    """The three fields ``allowed_moment_basis`` reads off an operation."""

    def __init__(self, r):
        self.matrix = np.asarray(r, dtype=np.int64)
        self.determinant = int(round(np.linalg.det(r)))
        self.time_reversal = 1


def _point_group_subgroups() -> set[tuple]:
    """Every subgroup of m-3m and of 6/mmm (in their own integer bases).

    Grown one generator at a time from the cyclic groups — the closure of a
    subgroup and one more element, repeated until nothing new appears — so
    every subgroup a pair or a triple of generators closes to is reached; no
    crystallographic point group needs more than three.  Closure runs on a
    multiplication table of operation indices.
    """
    out: set[tuple] = set()
    for symbol in ("P m -3 m", "P 6/m m m"):
        rots = sorted({tuple(map(tuple, (np.array(op.rot) // 24).astype(int)))
                       for op in resolve_group(symbol, None).operations()})
        index = {r: i for i, r in enumerate(rots)}
        table = [[index[tuple(map(tuple, np.array(a) @ np.array(b)))] for b in rots]
                 for a in rots]

        def closure(elems: frozenset) -> frozenset:
            group = set(elems)
            frontier = list(group)
            while frontier:
                new = {table[a][b] for a in frontier for b in group} | {
                    table[b][a] for a in frontier for b in group}
                frontier = list(new - group)
                group |= new
            return frozenset(group)

        found = {closure(frozenset({i})) for i in range(len(rots))}
        layer = set(found)
        while layer:
            layer = {closure(h | {g}) for h in layer for g in range(len(rots))
                     if g not in h} - found
            found |= layer
        out |= {tuple(sorted(rots[i] for i in h)) for h in found}
    return out


def test_the_axial_basis_is_the_moment_law_on_every_point_group_subgroup():
    """``axial_basis`` equals ``allowed_moment_basis`` without time reversal,
    array for array, on all 98 subgroups of m-3m and the 54 of 6/mmm, and its
    dimension is 0, 1 or 3 on every one (the design's D3).  The positive arm
    drops the determinant, the polar law a wrong implementation would carry:
    a mirror then gives the two in-plane directions."""
    groups = _point_group_subgroups()
    # O_h's 98 subgroups and D_6h's 54, sharing the 16 a common basis allows
    assert len(groups) == 136
    orders = sorted({len(g) for g in groups})
    assert orders == [1, 2, 3, 4, 6, 8, 12, 16, 24, 48]
    dims = set()
    for g in groups:
        rots = [np.array(r) for r in g]
        got = axial_basis(rots)
        ref = allowed_moment_basis([_Op(r) for r in rots], use_time_reversal=False)
        assert np.array_equal(got, ref), g
        dims.add(len(got))
    assert dims == {0, 1, 3}
    mirror = [np.eye(3, dtype=int), np.diag([1, -1, 1])]
    assert axial_basis(mirror).tolist() == [[0, 1, 0]]
    polar = allowed_moment_basis([_Op(r) for r in mirror], use_determinant=False,
                                 use_time_reversal=False)
    assert len(polar) == 2 and np.array_equal(polar, coordinate_basis(mirror))


# --------------------------------------- (b) diacetylene builds as a site body
def test_diacetylene_builds_on_the_mirror_with_two_plus_one_dofs():
    """COD 1577467's six atoms, all at y = 3/4 on the 4c mirror, with the body
    origin at their centroid: 2 origin DOFs (x, z) and 1 rotation (about b, a
    linear body in the mirror).  A 3° turn keeps every atom on the mirror and
    every distance the template's; the decode at zero is exact."""
    phase = _diacetylene()
    assert phase.space_group == "P n m a"
    assert phase.cell.lengths_angles() == (9.3478, 5.989, 5.6746, 90.0, 90.0, 90.0)
    assert all(a.y.value == 0.75 for a in phase.atoms)
    s = _with_body(phase, _diacetylene_body(phase, rotation_vary=True))
    table = ParameterTable(s, LAB)
    assert _dofs(table) == (2, 1)
    n = len(phase.atoms)
    theta = table.x0()
    assert np.abs(_decoded_xyz(table, table.decode(theta), n) - _xyz(phase)).max() < 1e-12
    theta[table.free_paths.index("phases.0.rigid_bodies.0.rotation.0")] = math.radians(3.0)
    turned = _decoded_xyz(table, table.decode(theta), n)
    assert np.abs(turned[:, 1] - 0.75).max() < 1e-12
    cell = phase.cell.lengths_angles()
    d0 = _distances(_cart(_xyz(phase), cell))
    assert np.abs(_distances(_cart(turned, cell)) - d0).max() < 1e-12
    assert np.abs(turned - _xyz(phase)).max() > 1e-3      # it did turn


def test_the_polar_law_would_take_diacetylene_out_of_its_mirror():
    """The positive arm of the y check: E from the polar law (no det), the
    in-plane direction perpendicular to the molecule, tilts it out of the
    mirror by far more than 1e-3 Å for a 1° turn."""
    phase = _diacetylene()
    table = ParameterTable(_with_body(phase, _diacetylene_body(phase)), LAB)
    block = table._bodies[0][2]
    values = table.decode(table.x0())
    x = np.array([values[q] for q in block.inputs])
    u = block.r0 @ np.cross(block.body_axes[:, 0], block.body_axes[:, 1])
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()), dtype=np.float64)
    sg = resolve_group(phase.space_group, None)
    stab = site_orbit(sg, np.array(block.evaluate(x)[:3])).stabilizer
    polar = allowed_moment_basis([_Op(r) for r in stab], use_determinant=False,
                                 use_time_reversal=False)
    plane = m @ polar.T.astype(float)
    wrong = plane @ np.linalg.lstsq(plane, np.cross(u, [0.0, 1.0, 0.0]), rcond=None)[0]
    wrong /= np.linalg.norm(wrong)
    assert abs(wrong @ u) < 1e-9 and abs(wrong[1]) < 1e-12   # in the mirror plane
    good = RigidBodyBlock(phase_base="p", body_base="b", atom_bases=["a"] * 6,
                          template=block.template, q0=block.q0,
                          site_axes=wrong.reshape(3, 1))
    x[9] = math.radians(1.0)
    moved = good.evaluate(x).reshape(-1, 3)
    out = float(np.abs(moved[:, 1] - 0.75).max() * phase.cell.b.value)
    assert out >= 1e-3, out


# ---------------------------------------- (c) diacetylene against its profile
def _diacetylene_instrument() -> Instrument:
    ins = Instrument.constant_wavelength_neutron(2.413, fwhm_deg=0.6)
    # GSAS-II's zero on this Wombat run is not in the file; the default
    # ±0.5° box held it at −0.5° and the cell paid 0.2 % for it
    ins.zero_shift.min, ins.zero_shift.max = -3.0, 3.0
    return ins


_PROFILE = ["instrument.profile.u", "instrument.profile.v", "instrument.profile.w",
            "instrument.profile.x"]


def _diacetylene_plan() -> RefinementPlan:
    b = ["phases.*.scale", "instrument.background.*"]
    late = b + ["phases.*.cell.*", "instrument.zero_shift", *_PROFILE,
                "phases.0.atoms.0.biso", *BODY]
    return RefinementPlan(stages=[
        Stage("scale_bkg", b, max_iter=100),
        Stage("cell_zero", b + ["phases.*.cell.*", "instrument.zero_shift"], max_iter=100),
        Stage("profile", b + ["phases.*.cell.*", "instrument.zero_shift", *_PROFILE],
              max_iter=200),
        Stage("body", late, max_iter=200),
        # the windows recompiled at the answer: the stage before ends 1.3 %
        # in χ² from a compile at its own values
        Stage("final", late, max_iter=200)], intermediate_ftol=1e-6)


def test_diacetylene_origin_matches_the_deposited_model_on_its_wombat_profile():
    """The WP's acceptance line, on the 943 points deposited with COD 1577467
    (Wombat, λ = 2.413 Å, 5 K): scale, a four-term Chebyshev background, zero,
    cell, U V W X, one Biso shared by every atom, the origin and the one
    rotation.  Measured (macOS arm64, 2026-10-16): x = 0.12732(309) against
    0.12673(105), z = 0.49837(757) against 0.49939(212), both inside the
    deposited esd; Rwp 4.00 % against GSAS-II's 3.57 %, which also refined a
    March-Dollase [010] term and the FCJ asymmetry this protocol leaves out.
    The y origin and every atom stay at 3/4 exactly, after the fit and at the
    next build, and the cell holds C 16, H 8."""
    phase = _diacetylene()
    s = _with_body(phase, _diacetylene_body(phase, rotation_vary=True,
                                            origin_vary=True))
    data = read_pattern(DATA / "cod_1577467.cif")
    assert len(data.two_theta) == 943
    ref = Refinement(s, _diacetylene_instrument(), history=False)
    ref.tie_equal(["phases.0.atoms.*.biso"])
    result = ref.fit(data, plan=_diacetylene_plan())
    _draw(result, "diacetylene_5K_site_body")
    assert result.status == "converged"
    assert result.statistics.rwp < 0.05
    fitted = ref.fitted_structure.phases[0]
    origin = fitted.rigid_bodies[0].origin
    assert abs(origin.x.value - DIAC_X) <= DIAC_X_ESD, origin.x.value
    assert abs(origin.z.value - DIAC_Z) <= DIAC_Z_ESD, origin.z.value
    assert origin.y.value == 0.75
    assert all(abs(a.y.value - 0.75) < 1e-12 for a in fitted.atoms)
    table = ParameterTable(ref.fitted_structure, ref.fitted_instrument)
    y = _decoded_xyz(table, table.decode(table.x0()), len(fitted.atoms))[:, 1]
    assert np.abs(y - 0.75).max() < 1e-12
    assert _counts(fitted) == {"C": 16.0, "H": 8.0}


def test_a_displaced_diacetylene_comes_back_on_a_synthetic_profile():
    """The positive arm: a synthetic Wombat-like pattern from the deposited
    model, the fit started 0.3 Å off in x, −0.3 Å in z and 5° in the mirror.
    The origin comes back within 2σ and the orientation within 0.1°."""
    phase = _diacetylene()
    truth = _with_body(phase, _diacetylene_body(phase))
    ins = Instrument.constant_wavelength_neutron(2.413, fwhm_deg=0.6)
    tt = read_pattern(DATA / "cod_1577467.cif").two_theta
    pattern = _synthesize(truth, ins, tt, peak=2e4, background=2e3, seed=7)
    body = truth.phases[0].rigid_bodies[0]
    d = truth.phases[0].model_dump()
    o = d["rigid_bodies"][0]["origin"]
    o["x"]["value"] += 0.3 / phase.cell.a.value
    o["z"]["value"] -= 0.3 / phase.cell.c.value
    d["rigid_bodies"][0]["orientation"] = tuple(float(v) for v in _quat(5.0, (0, 1, 0)))
    d["rigid_bodies"][0]["rotation_vary"] = True
    for c in "xz":
        o[c]["vary"] = True
    start = Structure(phases=[place_body_atoms(Phase.model_validate(d))])
    ref = Refinement(start, ins, history=False)
    result = ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", ["phases.*.scale", "instrument.background.*", *BODY],
              max_iter=200)]))
    _draw(result, "diacetylene_displaced_site_body")
    assert result.status == "converged"
    fitted = ref.fitted_structure.phases[0].rigid_bodies[0]
    for c, k in (("x", 0), ("z", 1)):
        esd = result.parameter(f"phases.0.rigid_bodies.0.origin.dof.{k}").stderr
        err = getattr(fitted.origin, c).value - getattr(body.origin, c).value
        assert esd is not None and abs(err) < 2 * esd, (c, err, esd)
    assert _angle_deg(fitted.orientation, body.orientation) < 0.1
    assert all(abs(a.y.value - 0.75) < 1e-12 for a in ref.fitted_structure.phases[0].atoms)


# ------------------------------------ (d) perhydropyrene, half a molecule on −1
def _perhydropyrene() -> Phase:
    return _fixed(structure_from_cif(str(DATA / "cod_1550439.cif")).phases[0])


def _shortest_cross_centre_contact(phase: Phase) -> float:
    """The shortest distance from an atom to an inverted image of another
    (through the origin's centre): the bond the half molecules share."""
    frac = _xyz(phase)
    d = frac[:, None, :] + frac[None, :, :]           # x_i − (−x_j)
    d -= np.round(d)
    cart = d @ np.asarray(cartesian_frame(phase.cell.lengths_angles())).T
    return float(np.linalg.norm(cart, axis=2).min())


@pytest.mark.parametrize("off_deg", [3.0, 10.0])
def test_perhydropyrene_half_molecule_on_the_centre_recovers_its_orientation(off_deg):
    """P2₁/n with Z = 2: the asymmetric unit is half of C₁₆H₂₆ about the 2a
    centre, so the body's origin is fixed (0 DOFs) and its rotation free (3:
    −1 fixes every axial direction).  ``RIGID_BODY_IMAGE_OVERLAP`` stays
    silent, the shortest cross-centre contact being C1–C1′, 1.505 Å against
    a 1.02 Å threshold.  A synthetic Cu Kα₁ pattern from the COD model, the
    fit started 3° and 10° off: the orientation comes back within 0.1° and
    each increment's esd covers the truth."""
    phase = _perhydropyrene()
    assert phase.space_group == "P 1 21/n 1" and len(phase.atoms) == 21
    assert _counts(phase) == {"C": 32.0, "H": 52.0}
    body = body_from_atoms(phase, [a.label for a in phase.atoms], "C16H26",
                           origin=(0.0, 0.0, 0.0), rotation_vary=True)
    truth = _with_body(phase, body)
    assert _dofs(ParameterTable(truth, LAB)) == (0, 3)
    contact = _shortest_cross_centre_contact(phase)
    assert contact == pytest.approx(1.505, abs=1e-3)
    assert contact > RIGID_BODY_OVERLAP_FACTOR * 2 * 0.76 - 1e-6
    tt = np.arange(8.0, 60.0, 0.02)
    # 1e5 counts at the strongest line: at 2e4 the noise alone put the answer
    # 0.05-0.08° off over five seeds, against the 0.1° bar; here 0.013-0.039°
    pattern = _synthesize(truth, LAB, tt, peak=1e5, background=50.0, seed=11)
    d = truth.phases[0].model_dump()
    d["rigid_bodies"][0]["orientation"] = tuple(
        float(v) for v in _quat(off_deg, (0.3, 0.8, -0.5)))
    start = Structure(phases=[place_body_atoms(Phase.model_validate(d))])
    ref = Refinement(start, LAB, history=False)
    result = ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("body", ["phases.*.scale", "instrument.background.*", *BODY],
              max_iter=200)]))
    _draw(result, "perhydropyrene_site_body" if off_deg == 10.0
          else f"perhydropyrene_site_body_{off_deg:g}deg")
    assert result.status == "converged"
    fitted = ref.fitted_structure.phases[0].rigid_bodies[0]
    assert _angle_deg(fitted.orientation, body.orientation) < 0.1
    rf = np.asarray(rotation.matrix_from_quaternion(np.asarray(fitted.orientation)))
    rt = np.asarray(rotation.matrix_from_quaternion(np.asarray(body.orientation)))
    w_true = np.asarray(rotation.vector_from_matrix(rt @ rf.T))
    for k in range(3):
        par = result.parameter(f"phases.0.rigid_bodies.0.rotation.{k}")
        assert par.stderr is not None and abs(w_true[k]) < 3 * par.stderr


def test_perhydropyrene_listed_whole_is_refused_as_an_image_overlap():
    """The positive arm of the overlap check: both halves listed put each
    atom on its own inverted image (0 Å), and the cell would hold twice the
    formula — the refusal says so."""
    phase = _perhydropyrene()
    d = phase.model_dump()
    d["atoms"] += [{**a, "label": a["label"] + "i",
                    **{c: {**a[c], "value": -a[c]["value"]} for c in "xyz"}}
                   for a in phase.model_dump()["atoms"]]
    whole = Phase.model_validate(d)
    assert _counts(whole) == {"C": 64.0, "H": 104.0}
    body = body_from_atoms(whole, [a.label for a in whole.atoms], "C16H26",
                           origin=(0.0, 0.0, 0.0))
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_IMAGE_OVERLAP: rigid body 'C16H26' has the image of its "
            r"atom 'C1' under -x,-y,-z 0 Å from its atom 'C1i' .* "
            r"C 64, H 104 per cell")):
        ParameterTable(_with_body(whole, body), LAB)


# --------------------------------------------- (e) a body on the C2/c 2-fold
def _c2c(space_group: str = "C 1 2/c 1") -> Phase:
    P = Parameter
    cell = Cell(a=P(value=10.2), b=P(value=8.1), c=P(value=9.3),
                alpha=P(value=90.0), beta=P(value=104.0), gamma=P(value=90.0))
    seed = Atom(label="Na", species="Na", x=P(value=0.0), y=P(value=0.0), z=P(value=0.0))
    return Phase(name="c2c", space_group=space_group, cell=cell, atoms=[seed])


#: a C₂-symmetric template about Cartesian y (b): N and O on the axis, a C pair
C2_TEMPLATE = np.array([[0.0, 1.1, 0.0], [0.0, -1.3, 0.0], [1.0, -0.4, 0.8],
                        [-1.0, -0.4, -0.8]])


def test_a_body_on_the_c2c_two_fold_stays_on_its_axis_as_the_cell_moves():
    """The 4e site (0, y, 1/4) of C2/c: 1 origin DOF (y) and 1 rotation (about
    b).  ``add_body`` keeps one atom per image, warning about the one it drops.
    With β moved ±2° and the body turned, N stays on the 2-fold to 1e-12: E
    is b in every monoclinic unique-b cell."""
    with pytest.warns(UserWarning, match=r"places \['Cp'\] as images"):
        phase = add_body(_c2c(), "c2", ["N", "O", "C", "Cp"], ["N", "O", "C", "C"],
                         C2_TEMPLATE, (0.0, 0.31, 0.25), centre=False,
                         rotation_vary=True, origin_vary=True)
    assert [a.label for a in phase.atoms] == ["Na", "N", "O", "C"]
    s = Structure(phases=[phase])
    s.phases[0].cell.beta.vary = True
    table = ParameterTable(s, LAB)
    assert _dofs(table) == (1, 1)
    for dbeta in (2.0, -2.0):
        theta = table.x0()
        theta[table.free_paths.index("phases.0.cell.beta")] += dbeta
        theta[table.free_paths.index("phases.0.rigid_bodies.0.rotation.0")] = 0.2
        values = table.decode(theta)
        assert values["phases.0.cell.beta"] == pytest.approx(104.0 + dbeta)
        for j in (1, 2):                                     # N and O
            n = [values[f"phases.0.atoms.{j}.{c}"] for c in "xyz"]
            assert abs(n[0]) < 1e-12 and abs(n[2] - 0.25) < 1e-12
        c = [values[f"phases.0.atoms.3.{k}"] for k in "xyz"]
        assert abs(c[0] - phase.atoms[3].x.value) > 1e-3       # C did turn


def _trigonal_body(space_group: str, cell, origin, on_axis, general) -> Structure:
    P = Parameter
    phase = Phase(name="r3m", space_group=space_group, cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                                      cell, strict=True)}), atoms=[
        Atom(label="X", species="N", x=P(value=on_axis[0]), y=P(value=on_axis[1]),
             z=P(value=on_axis[2])),
        Atom(label="A", species="C", x=P(value=general[0]), y=P(value=general[1]),
             z=P(value=general[2]))])
    return _with_body(phase, body_from_atoms(phase, ["X", "A"], "r3", origin=origin))


#: the obverse rhombohedral axes in hexagonal components (columns a_R, b_R, c_R;
#: International Tables A, Table 5.1.3.1)
HEX_FROM_RHOMB = np.array([[2.0, -1.0, -1.0], [1.0, 1.0, -2.0], [1.0, 1.0, 1.0]]) / 3.0


def test_a_site_body_in_rhombohedral_axes_is_refused_and_builds_in_hexagonal():
    """The 3m axis of R-3m.  Its mirrors contain the axis, so no turn is
    allowed at all, but the axis itself is the site: in rhombohedral axes it
    is M·(1, 1, 1), which turns with the refined α while the template is fixed
    in Å, so the atom on it would leave it inside a stage (D8).  Refused there,
    pointing to :H; the same body in hexagonal axes, the axis along c, builds
    with 1 origin DOF (z) and no rotation."""
    hexa_cell = (6.0, 6.0, 15.0, 90.0, 90.0, 120.0)
    points = [np.array(p) for p in ((0.0, 0.0, 0.2), (0.0, 0.0, 0.28), (0.35, 0.07, 0.23))]
    hexa = _trigonal_body("R -3 m:H", hexa_cell, *points)
    assert _dofs(ParameterTable(hexa, LAB)) == (1, 0)
    g = np.asarray(cartesian_frame(hexa_cell))
    basis = g @ HEX_FROM_RHOMB
    a_r = float(np.linalg.norm(basis[:, 0]))
    alpha = math.degrees(math.acos(basis[:, 0] @ basis[:, 1] / a_r ** 2))
    to_r = np.linalg.inv(HEX_FROM_RHOMB)
    rhom = _trigonal_body("R -3 m:R", (a_r, a_r, a_r, alpha, alpha, alpha),
                          *(tuple(float(v) for v in to_r @ p) for p in points))
    assert rhom.phases[0].atoms[0].x.value == pytest.approx(0.28)   # on (x, x, x)
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_NOT_INVARIANT: rigid body 'r3' has its origin .* "
            r"rhombohedral axes.*hexagonal axes \(:H\)")):
        ParameterTable(rhom, LAB)


# -------------------------------------------- (f) PbSO₄'s SO₄ on its mirror
def test_876s_body_off_the_mirror_is_refused_as_an_image_overlap():
    """#876's route: the five-atom SO₄ moved 0.03 off the mirror in y built in
    silence with Pb 4, S 8, O 32 per cell.  Now the S sits 2·0.03·b = 0.32 Å
    from its own mirror image, and the refusal names the pair, the operation
    and the doubled counts."""
    phase = _pbso4_with_o5_image(0.03)
    assert _counts(phase) == {"Pb": 4.0, "S": 8.0, "O": 32.0}
    body = body_from_atoms(phase, SO4_5, "SO4")
    with pytest.raises(ValueError) as err:
        ParameterTable(_with_body(phase, body), LAB)
    msg = str(err.value)
    m = re.match(r"RIGID_BODY_IMAGE_OVERLAP: rigid body 'SO4' has the image of its "
                 r"atom 'S2' under x,-y\+1/2,z ([0-9.]+) Å from its atom 'S2'", msg)
    assert m, msg
    assert float(m.group(1)) == pytest.approx(2 * 0.03 * phase.cell.b.value, abs=1e-3)
    assert "O 32, S 8 per cell" in msg


def test_876s_body_on_the_mirror_is_an_image_overlap_not_an_origin_refusal():
    """With its centroid on the mirror the old table refused on the origin
    and advised a move off it.  Now the origin is fine and the overlap check
    names what is wrong: O5′ is O5's mirror image, 0 Å away."""
    phase = _pbso4_with_o5_image()
    body = body_from_atoms(phase, SO4_5, "SO4")
    assert body.origin.y.value == pytest.approx(0.25)
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_IMAGE_OVERLAP: rigid body 'SO4' has the image of its "
            r"atom 'O5' under x,-y\+1/2,z 0 Å from its atom 'O5p'")):
        ParameterTable(_with_body(phase, body), LAB)


def _pbso4_pattern() -> tuple[Structure, PatternData]:
    phase = _pbso4()
    truth = _with_body(phase, body_from_atoms(phase, ["S2", "O3", "O4", "O5"], "SO4",
                                              origin="S2"))
    tt = np.arange(10.0, 90.0, 0.02)
    return truth, _synthesize(truth, LAB, tt, peak=2e4, background=50.0, seed=3)


def _two_stage_fit(truth: Structure, pattern: PatternData, stem: str):
    d = truth.phases[0].model_dump()
    d["rigid_bodies"][0]["orientation"] = tuple(float(v) for v in _quat(0.5, (0, 1, 0)))
    d["rigid_bodies"][0]["rotation_vary"] = True
    start = Structure(phases=[place_body_atoms(Phase.model_validate(d))])
    globs = ["phases.*.scale", "instrument.background.*", "phases.*.atoms.*.dof.*",
             *BODY]
    ref = Refinement(start, LAB, history=False)
    # one declared slack on both stages: since WP-2317 (R7) a stage a later
    # one refits sizes its windows from what it frees, so a boundary would
    # change the windows and the cost with them (4 679 -> 2 262 here)
    result = ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("s1", globs, max_iter=100, window_slack_deg=WINDOW_MIN_DEG),
        Stage("s2", globs, max_iter=100, window_slack_deg=WINDOW_MIN_DEG)],
        closing_window_tol=None))
    _draw(result, stem)
    return ref, result


def test_the_sulfate_with_its_origin_on_s_refines_across_a_stage_boundary():
    """The four-atom body ``body_from_atoms(..., origin="S2")``: S2, O3, O4 on
    the mirror, O5 general.  It builds 2 + 1 with the cell at Pb 4, S 4, O 16,
    and a two-stage fit's second stage starts where the first ended, to 1e-9
    relative: nothing is counted twice at the boundary (#840 measured the
    start ×119 worse)."""
    truth, pattern = _pbso4_pattern()
    assert _dofs(ParameterTable(truth, LAB)) == (2, 1)
    assert _counts(truth.phases[0]) == {"Pb": 4.0, "S": 4.0, "O": 16.0}
    ref, result = _two_stage_fit(truth, pattern, "pbso4_so4_two_stage_site_body")
    s1, s2 = result.stages
    assert s2.cost_initial == pytest.approx(s1.cost_final, rel=1e-9)
    fitted = ref.fitted_structure.phases[0]
    assert _counts(fitted) == {"Pb": 4.0, "S": 4.0, "O": 16.0}
    assert _angle_deg(fitted.rigid_bodies[0].orientation,
                      truth.phases[0].rigid_bodies[0].orientation) < 0.1


def test_an_unrestricted_turn_on_the_mirror_breaks_the_stage_boundary(monkeypatch):
    """The revert arm: E = I, today's general-position basis, patched in.  The
    body turns off the mirror in stage 1, and stage 2 either refuses or starts
    far from where stage 1 ended."""
    monkeypatch.setattr(RigidBodyBlock, "_increment_basis",
                        lambda self, r0: np.eye(3))
    truth, pattern = _pbso4_pattern()
    try:
        _, result = _two_stage_fit(truth, pattern, "pbso4_so4_unrestricted_turn")
    except ValueError as exc:
        assert "RIGID_BODY_" in str(exc)
        return
    s1, s2 = result.stages
    assert s2.cost_initial > 1.5 * s1.cost_final


# ----------------------------------------------- (g) HKUST-1's BTC on .3m
def test_the_hkust1_linker_on_its_3m_site_has_no_rotation_at_all():
    """The BTC ring centred on the .3m site at (0.156915, 0.343085, 0.156915)
    of Fm-3m: the origin moves along [1, −1, 1] and the 3-fold and its mirrors
    leave no turn (k = 0).  The cell keeps C 288, H 96, O 192, Cu 48."""
    phase = _fixed(structure_from_cif(str(DATA / "cod_4002052.cif")).phases[0])
    body = body_from_atoms(phase, ["C1", "C2", "C3", "O1", "H3"], "BTC",
                           origin=(0.156915, 0.343085, 0.156915))
    s = _with_body(phase, body)
    table = ParameterTable(s, LAB)
    assert _dofs(table) == (1, 0)
    values = table.decode(table.x0())
    assert np.abs(_decoded_xyz(table, values, len(phase.atoms)) - _xyz(phase)).max() < 1e-12
    assert _counts(phase) == {"Cu": 48.0, "O": 192.0, "C": 288.0, "H": 96.0}


# ------------------------------------------------- (h) refusals and rewrites
def test_an_atom_on_an_element_its_origin_is_not_on_is_refused_naming_both():
    """A body on the C2/c 2-fold with a member atom on an inversion centre:
    the centre is not in the origin's site symmetry, so a turn would move the
    atom off it.  The refusal names the atom and the operation."""
    P = Parameter
    phase = _c2c().model_copy(update={"atoms": [
        Atom(label="Na", species="Na", x=P(value=0.0), y=P(value=0.0), z=P(value=0.0)),
        Atom(label="O", species="O", x=P(value=0.0), y=P(value=0.12), z=P(value=0.25))]})
    phase = Phase.model_validate(phase.model_dump())
    body = body_from_atoms(phase, ["Na", "O"], "NaO", origin="O")
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_NOT_INVARIANT: rigid body 'NaO' has its atom 'Na' at "
            r"\(0.0, 0.0, 0.0\) .* \(site symmetry of order 2\), on the element of "
            r"operation -x,-y,-z that the body's origin \(0.0, 0.12, 0.25\)")):
        ParameterTable(_with_body(phase, body), LAB)


def test_a_torsion_moving_an_atom_on_the_mirror_is_refused_naming_both():
    phase = _pbso4()
    body = body_from_atoms(phase, ["S2", "O3", "O4", "O5"], "SO4", origin="S2")
    body = body.model_copy(update={"torsions": [
        BodyTorsion(name="t0", axis=("S2", "O5"), moves=["O4"], angle=0.0)]})
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_NOT_INVARIANT: rigid body 'SO4' has its torsion 't0' "
            r"move atom 'O4', which sits on a special position")):
        ParameterTable(_with_body(phase, body), LAB)


def _so4_template() -> tuple[list[str], list[str], np.ndarray, np.ndarray]:
    phase = _pbso4_with_o5_image()
    by = {a.label: a for a in phase.atoms}
    frac = np.array([[by[k].x.value, by[k].y.value, by[k].z.value] for k in SO4_5])
    cart = _cart(frac - frac[0], phase.cell.lengths_angles())
    return SO4_5, ["S", "O", "O", "O", "O"], cart, frac[0]


def test_add_body_on_the_mirror_keeps_one_atom_per_image():
    """The whole SO₄ placed on the mirror at S: four atoms appended, O5′
    dropped with a warning, and the table builds 2 + 1 at S 4, O 16."""
    labels, species, template, s_at = _so4_template()
    base = _pbso4()
    base = Phase.model_validate({**base.model_dump(), "atoms": [
        a.model_dump() for a in base.atoms if a.label == "Pb1"]})
    with pytest.warns(UserWarning, match=r"places \['O5p'\] as images"):
        phase = add_body(base, "SO4", labels, species, template, s_at, centre=False)
    assert [a.label for a in phase.atoms] == ["Pb1", "S2", "O3", "O4", "O5"]
    s = Structure(phases=[phase])
    assert _dofs(ParameterTable(s, LAB)) == (2, 1)
    assert _counts(phase) == {"Pb": 4.0, "S": 4.0, "O": 16.0}


@pytest.mark.parametrize("tilt", [5.0, 30.0])
def test_add_body_refuses_a_diacetylene_tilted_out_of_the_mirror(tilt):
    """D6 at any angle: the table's overlap backstop only sees a tilt below
    about 42°, the template check sees every one."""
    ref = _diacetylene()
    cell = ref.cell.lengths_angles()
    frac = _xyz(ref)
    centre = frac.mean(axis=0)
    template = _cart(frac - centre, cell)
    base = Phase.model_validate({**ref.model_dump(), "atoms": [
        {**ref.atoms[0].model_dump(), "label": "Q", "x": {"value": 0.5},
         "y": {"value": 0.25}, "z": {"value": 0.0}}]})
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_NOT_INVARIANT: add_body 'C4H2' has its origin on a "
            r"special position .* its point 'C1' maps under x,-y\+1/2,z")):
        add_body(base, "C4H2", [a.label for a in ref.atoms],
                 [a.species for a in ref.atoms], template, centre,
                 orientation=_quat(tilt, (1, 0, 0)))


def test_a_target_orientation_off_the_site_is_refused_and_one_on_it_reached():
    phase = _diacetylene()
    table = ParameterTable(_with_body(phase, _diacetylene_body(phase,
                                                               rotation_vary=True)), LAB)
    base = "phases.0.rigid_bodies.0"
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_NOT_INVARIANT: the target orientation of rigid body "
            r"'C4H2' turns it 2° about a direction its origin's site symmetry "
            r"does not allow")):
        table.displace_anchored_dofs({}, lambda p: True,
                                     orientations={base: _quat(2.0, (1, 0, 0))})
    moved = table.displace_anchored_dofs({}, lambda p: True,
                                         orientations={base: _quat(2.0, (0, 1, 0))})
    assert moved == [f"{base}.rotation.0"]
    assert table.decode(table.x0())[f"{base}.rotation.0"] == pytest.approx(
        math.radians(2.0), abs=1e-12)


def _refusal(build) -> str:
    with pytest.raises(ValueError) as err:
        build()
    return str(err.value)


def test_no_rigid_body_message_keeps_a_numpy_repr_or_the_old_advice():
    """#876's two message defects: the origin printed ``np.float64(...)``
    reprs and advised a move off the site that doubles the composition.  The
    source no longer carries the advice, and no refusal of a body on or near a
    site prints a numpy repr or opens with anything but its code."""
    root = Path(__file__).parents[1] / "src" / "rietx"
    for path in (root / "params" / "vector.py", root / "params" / "bodies.py",
                 root / "crystallography" / "bodies.py"):
        assert "move the origin to a general position" not in path.read_text(encoding="utf-8"), path
    off, on = _pbso4_with_o5_image(0.03), _pbso4_with_o5_image()
    pbso4 = _pbso4()
    twisted = body_from_atoms(pbso4, ["S2", "O3", "O4", "O5"], "SO4", origin="S2")
    twisted = twisted.model_copy(update={"torsions": [
        BodyTorsion(name="t0", axis=("S2", "O5"), moves=["O4"], angle=0.0)]})
    hill = body_from_atoms(pbso4, ["S2", "O3", "O4", "O5"], "SO4")
    messages = [
        _refusal(lambda: ParameterTable(_with_body(off, body_from_atoms(off, SO4_5, "SO4")),
                                        LAB)),
        _refusal(lambda: ParameterTable(_with_body(on, body_from_atoms(on, SO4_5, "SO4")),
                                        LAB)),
        _refusal(lambda: ParameterTable(_with_body(pbso4, twisted), LAB)),
        _refusal(lambda: ParameterTable(_with_body(pbso4, hill), LAB)),
    ]
    for msg in messages:
        assert msg.startswith("RIGID_BODY_") and "np.float64(" not in msg, msg


# ------------------------------------- Yue's round 1 on #1005 (items 1-4)
def _p21c() -> Phase:
    P = Parameter
    cell = Cell(a=P(value=7.1), b=P(value=9.2), c=P(value=8.3), alpha=P(value=90.0),
                beta=P(value=101.0), gamma=P(value=90.0))
    return Phase(name="p21c", space_group="P 1 21/c 1", cell=cell, atoms=[
        Atom(label="Na", species="Na", x=P(value=0.1), y=P(value=0.2), z=P(value=0.3))])


def test_a_body_spanning_two_inversion_centres_is_refused_not_built_with_three_dofs():
    """Item 1: -1 fixes (0,0,0) and (1/2,0,0) alike modulo the lattice, so the
    old test saw one site symmetry for both and let the body build with three
    turns; any turn takes the second atom off its centre, one lattice vector
    from where -1 holds it.  The exact test in unwrapped body coordinates,
    R·(p − o) = p − o, refuses it; the positive arm, the origin's centre with
    a general atom beside it, still builds."""
    P = Parameter
    base = _p21c()
    for second, ok in (((0.5, 0.0, 0.0), False), ((0.2, 0.1, 0.15), True)):
        atoms = [base.atoms[0], Atom(label="A", species="C", x=P(value=0.0),
                                     y=P(value=0.0), z=P(value=0.0)),
                 Atom(label="B", species="O", x=P(value=second[0]),
                      y=P(value=second[1]), z=P(value=second[2]))]
        phase = Phase.model_validate({**base.model_dump(),
                                      "atoms": [a.model_dump() for a in atoms]})
        body = body_from_atoms(phase, ["A", "B"], "pair", origin="A")
        if ok:
            ParameterTable(_with_body(phase, body), LAB)
            continue
        with pytest.raises(ValueError, match=(
                r"RIGID_BODY_NOT_INVARIANT: rigid body 'pair' has its atom 'B' at "
                r"\(0.5, 0.0, 0.0\).*-x,-y,-z.*lattice")):
            ParameterTable(_with_body(phase, body), LAB)


def test_two_fold_axes_a_lattice_vector_apart_are_refused_on_c2c():
    """Item 1's other cases: C2/c's 2-folds at x = 0 and x = 1/2 are the same
    element modulo the lattice and different elements for a turn."""
    P = Parameter
    base = _c2c()
    atoms = [Atom(label="A", species="N", x=P(value=0.0), y=P(value=0.3), z=P(value=0.25)),
             Atom(label="B", species="O", x=P(value=0.5), y=P(value=0.3), z=P(value=0.25))]
    phase = Phase.model_validate({**base.model_dump(),
                                  "atoms": [a.model_dump() for a in atoms]})
    body = body_from_atoms(phase, ["A", "B"], "pair", origin="A")
    with pytest.raises(ValueError, match=r"RIGID_BODY_NOT_INVARIANT.*atom 'B'.*lattice"):
        ParameterTable(_with_body(phase, body), LAB)


def _mirror_triangle(y_origin: float, y_atom: float) -> Structure:
    P = Parameter
    cell = Cell(a=P(value=8.0), b=P(value=6.0), c=P(value=7.0), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=90.0))
    atoms = [Atom(label=lab, species=sp, x=P(value=x), y=P(value=y), z=P(value=z))
             for lab, sp, x, y, z in (("A", "C", 0.1, y_origin, 0.2),
                                      ("B", "O", 0.3, y_atom, 0.4),
                                      ("C", "N", 0.25, 0.25, 0.05))]
    phase = Phase(name="pnma", space_group="P n m a", cell=cell, atoms=atoms)
    return _with_body(phase, body_from_atoms(phase, ["A", "B", "C"], "tri", origin="A"))


def test_the_exact_site_test_holds_two_typed_residuals_and_refuses_a_lattice_vector(
        monkeypatch):
    """``_BODY_SITE_MISS_FACTOR`` (#1005's follow-up): the origin and an atom
    on the P n m a mirror, each typed SITE_TOL/2 off it on opposite sides (the
    most the mirror snaps), miss by exactly 2 × SITE_TOL, the step-1 bound; the
    factor sits above 6 × SITE_TOL, the bound for an operation the snap added,
    so the body builds at 8 and is refused at 1.9.  The mirror a
    lattice vector away (y = 3/4) misses by 1 and is refused."""
    from rietx.crystallography.symmetry import SITE_TOL
    from rietx.params import vector

    assert 6.0 < vector._BODY_SITE_MISS_FACTOR < 1.0 / SITE_TOL - 6.0
    h = SITE_TOL / 2.0
    corner = _mirror_triangle(0.25 - h, 0.25 + h)
    assert _dofs(ParameterTable(corner, LAB)) == (2, 1)
    monkeypatch.setattr(vector, "_BODY_SITE_MISS_FACTOR", 1.9)
    with pytest.raises(ValueError, match=r"RIGID_BODY_NOT_INVARIANT.*atom 'B'.*lattice"):
        ParameterTable(corner, LAB)
    monkeypatch.undo()
    with pytest.raises(ValueError, match=r"RIGID_BODY_NOT_INVARIANT.*atom 'B'.*lattice"):
        ParameterTable(_mirror_triangle(0.25, 0.75), LAB)


def test_a_linear_body_off_its_site_axis_by_cif_precision_is_accepted():
    """Item 2: the site check snaps within SITE_TOL, so a linear body whose
    end is typed 4e-5 (fractional) off the mirror passes it and must not then
    be refused at 89.99° by a 1e-9 axis test; a tilt of 3e-2 still is."""
    ref = _diacetylene()
    for dy, ok in ((4e-5, True), (3e-2, False)):
        d = ref.model_dump()
        d["atoms"][0]["y"]["value"] += dy
        phase = Phase.model_validate(d)
        try:
            body = _diacetylene_body(phase, rotation_vary=True)
            table = ParameterTable(_with_body(phase, body), LAB)
        except ValueError as exc:
            assert not ok, exc
            continue
        assert ok and _dofs(table) == (2, 1)


# ------------- #1226's finding: a linear body typed within the site's snap builds
CO = 1.16  # Å, the C-O bond of the CO2-like body


def _co2(space_group: str, cell, at, group=None) -> Phase:
    """A CO2-like body, C at ``at`` and each O ``CO`` Å from it, whose typed
    offsets the caller adds; ``group`` sets every atom's ``disorder_group``,
    which exempts the body from the overlap refusal."""
    P = Parameter
    return Phase(name="co2", space_group=space_group, cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"), cell,
                                      strict=True)}),
        atoms=[Atom(label=label, species=label[0], x=P(value=x), y=P(value=y),
                    z=P(value=z), disorder_group=group)
               for label, (x, y, z) in zip(("C", "O1", "O2"), at, strict=True)])


def _mirror_co2(b: float, dy1: float, dy2: float = 0.0, group=None) -> Phase:
    """The body in the P n m a mirror y = ¼, along a, O1 and O2 typed ``dy1``
    and ``dy2`` (fractional) off it."""
    dx = CO / 8.0
    return _co2("P n m a", (8.0, b, 7.0, 90.0, 90.0, 90.0),
                [(0.3, 0.25, 0.3), (0.3 + dx, 0.25 + dy1, 0.3), (0.3 - dx, 0.25 + dy2, 0.3)],
                group)


def _axis_co2(dx: float, dz: float, dx2: float = 0.0, group=None) -> Phase:
    """The body along the P 1 2 1 2-fold (0, y, 0), O1 typed ``dx``, ``dz``
    and O2 ``dx2`` (fractional) off it."""
    dy = CO / 8.0
    return _co2("P 1 2 1", (7.0, 8.0, 9.0, 90.0, 100.0, 90.0),
                [(0.0, 0.3, 0.0), (dx, 0.3 + dy, dz), (dx2, 0.3 - dy, 0.0)], group)


def _build_co2(phase: Phase) -> ParameterTable:
    body = body_from_atoms(phase, ["C", "O1", "O2"], "CO2", origin="C", rotation_vary=True)
    return ParameterTable(_with_body(phase, body), LAB)


@pytest.mark.parametrize("b", [6.0, 20.0])
def test_a_linear_body_typed_within_the_mirror_snap_builds_at_any_cell_edge(b):
    """#1226's finding: the axis test compared the sine of a tilt with the
    fractional SITE_TOL, so on ``main`` this body, whose atoms all pass the site
    check, was refused at "90°" from an O typed 4e-5 off at b = 6 Å and 2e-5 at
    b = 20 Å.  Every offset the mirror snaps (up to SITE_TOL/2) builds with its
    one turn about the normal, the two O on opposite sides included."""
    from rietx.crystallography.symmetry import SITE_TOL

    h = SITE_TOL / 2.0 * (1.0 - 1e-6)
    for dy1, dy2 in ((1e-5, 0.0), (2e-5, 0.0), (4e-5, 0.0), (h, 0.0), (h, -h)):
        table = _build_co2(_mirror_co2(b, dy1, dy2))
        block = table._bodies[0][2]
        assert block.body_axes.shape[1] == 2 and _dofs(table) == (2, 1), (dy1, dy2)


def test_a_linear_body_typed_off_the_two_fold_builds_along_it():
    """The parallel case of the same test: the body along the P 1 2 1 2-fold
    with O1 typed SITE_TOL/2 off it in x and z, which the 2-fold snaps, tilts
    by 2.2e-4 rad, more than SITE_TOL, and builds with no turn."""
    from rietx.crystallography.symmetry import SITE_TOL

    h = SITE_TOL / 2.0 * (1.0 - 1e-6)
    table = _build_co2(_axis_co2(h, h))
    assert table._bodies[0][2].body_axes.shape[1] == 2 and _dofs(table) == (1, 0)


def test_a_linear_molecule_tilted_off_its_site_is_not_a_linear_body():
    """#2602: the listed atoms lie on one line and their images on another, so
    the body is the crossed pair and the site's one turn moves it.  A CO2
    tilted 5° off the mirror, or off the 2-fold, and disordered over the two
    orientations builds with that turn, where the table read the listed atoms
    alone and refused both.  Without the ``disorder_group`` the tilt puts O1
    beside its own image, refused as an overlap naming O1."""
    dy = CO * math.sin(math.radians(5.0)) / 20.0
    for phase, dofs in ((_mirror_co2(20.0, dy, -dy, group="1"), (2, 1)),
                        (_axis_co2(0.015, 0.0, -0.015, group="1"), (1, 1))):
        assert _dofs(_build_co2(phase)) == dofs
    with pytest.raises(ValueError, match=(
            r"RIGID_BODY_IMAGE_OVERLAP: rigid body 'CO2' has the image of its atom 'O1'")):
        _build_co2(_mirror_co2(20.0, dy, -dy))


# ------- #1551's review, follow-up 2: a block built directly takes the nearer case
def _typed_exactly(direction: np.ndarray) -> RigidBodyBlock:
    """A CO2-like linear body called directly, its axis typed exactly along
    ``direction`` on a site whose one turn axis is n = (1, 1, 1)/√3.  R₀ is
    read back from its quaternion record, so the axis is off by rounding."""
    x = np.array([1.0, 0.0, 0.0])
    w = np.cross(x, direction)
    w *= math.acos(float(np.clip(x @ direction, -1.0, 1.0))) / np.linalg.norm(w)
    q0 = rotation.canonical_quaternion(rotation.quaternion_from_matrix(
        compose_rotation(w, np.eye(3))))
    return RigidBodyBlock(phase_base="p", body_base="b", atom_bases=["a0", "a1", "a2"],
                          template=np.array([[-CO, 0.0, 0.0], [0.0, 0.0, 0.0], [CO, 0.0, 0.0]]),
                          q0=np.asarray(q0, dtype=np.float64),
                          site_axes=_N111.reshape(3, 1))


_N111 = np.ones(3) / math.sqrt(3.0)
_IN_PLANE = (np.array([1.0, -1.0, 0.0]) / math.sqrt(2.0),
             np.array([1.0, 1.0, -2.0]) / math.sqrt(6.0))   # ⊥ n, orthonormal


def test_a_linear_body_across_or_along_its_axis_takes_that_case_past_rounding():
    """#1551's review: a tilt computed in floating point is rarely zero, so a
    linear body's axis is along n or across it to rounding only (5.5e-17 rad
    on Linux).  The nearer case is taken, across (one turn about n) or along
    it (none), and a commit after a turn, which reads the case again, keeps
    it."""
    tilts = []
    for k in range(12):
        t = math.radians(7.0 + 30.0 * k)
        block = _typed_exactly(math.cos(t) * _IN_PLANE[0] + math.sin(t) * _IN_PLANE[1])
        u = block.r0 @ np.cross(block.body_axes[:, 0], block.body_axes[:, 1])
        tilts.append(abs(float(_N111 @ u)))
        assert block.n_rot == 1
        assert np.array_equal(block.axes[:, 0], _N111)
        assert block.commit_rotation(np.array([math.radians(3.0)])) is not None
        block.settle_anchor()
        assert block.n_rot == 1
    along = _typed_exactly(_N111)
    u = along.r0 @ np.cross(along.body_axes[:, 0], along.body_axes[:, 1])
    tilts.append(float(np.linalg.norm(u - (_N111 @ u) * _N111)))
    assert along.n_rot == 0
    # the precondition, on this platform: rounding tilted some axis
    assert 0.0 < max(tilts) < 1e-14, tilts


def test_add_body_refuses_a_torsion_naming_an_atom_it_dropped():
    """Item 3: on the C2/c 2-fold ``add_body`` drops Cp, an image of C.  A
    torsion that moves Cp used to ride through to a later, unrelated error;
    now the call refuses naming the torsion and the dropped atom."""
    torsion = BodyTorsion(name="t0", axis=("N", "O"), moves=["Cp"], angle=0.0)
    with pytest.warns(UserWarning, match=r"places \['Cp'\] as images"):
        with pytest.raises(ValueError, match=(
                r"add_body 'c2': its torsion 't0' names 'Cp', which the space group "
                r"places as an image of an atom kept")):
            add_body(_c2c(), "c2", ["N", "O", "C", "Cp"], ["N", "O", "C", "C"],
                     C2_TEMPLATE, (0.0, 0.31, 0.25), centre=False,
                     torsions=[torsion])


def test_a_disorder_group_exempts_a_body_across_the_mirror_from_the_overlap_refusal():
    """Item 4: the skill's remedy for IMAGE_OVERLAP, tested.  The whole SO₄ on
    the mirror at its centroid is refused (test above); with a disorder_group
    on its atoms the same body builds."""
    d = _pbso4_with_o5_image().model_dump()
    for a in d["atoms"]:
        if a["label"] in SO4_5:
            a["disorder_group"] = "1"
    phase = Phase.model_validate(d)
    body = body_from_atoms(phase, SO4_5, "SO4")
    ParameterTable(_with_body(phase, body), LAB)


def test_the_overlap_refusal_reads_occupancy_and_the_exemption_keeps_the_composition():
    """Yue's round 2: #876's SO₄ moved 0.03 off the mirror is two half-occupied
    images at occupancy 1/2, so it builds, with no ``disorder_group``, at
    S 4, O 16; at 0.6 a pair sums to 1.2, the double count, still refused.
    A ``disorder_group`` at occupancy 1/2 gives the same cell composition."""
    def with_atoms(o, group=None):
        d = _pbso4_with_o5_image(0.03).model_dump()
        for a in d["atoms"]:
            if a["label"] in SO4_5:
                a["occ"]["value"] = o
                a["disorder_group"] = group
        return Phase.model_validate(d)

    for phase in (with_atoms(0.5), with_atoms(0.5, "1")):
        ParameterTable(_with_body(phase, body_from_atoms(phase, SO4_5, "SO4")), LAB)
        assert _counts(phase) == {"Pb": 4.0, "S": 4.0, "O": 16.0}
    over = with_atoms(0.6)
    with pytest.raises(ValueError, match="RIGID_BODY_IMAGE_OVERLAP"):
        ParameterTable(_with_body(over, body_from_atoms(over, SO4_5, "SO4")), LAB)


# ------------------- the invariance tolerance is the bound on typed precision
H = 0.5e-3  # the most a coordinate typed to three decimals in Å can be off by
SITES = [("P 1 2 1", (7.0, 8.0, 9.0, 90.0, 90.0, 90.0)),
         ("P 2 3", (8.0, 8.0, 8.0, 90.0, 90.0, 90.0)),
         ("P 3", (7.0, 7.0, 9.0, 90.0, 90.0, 120.0)),
         ("P 4", (7.0, 7.0, 9.0, 90.0, 90.0, 90.0)),
         ("P 6", (7.0, 7.0, 9.0, 90.0, 90.0, 120.0))]


def _site_phase(space_group: str, cell) -> Phase:
    P = Parameter
    return Phase(name="s", space_group=space_group, cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                                      cell, strict=True)}),
        atoms=[Atom(label="Q", species="Na", x=P(value=0.4), y=P(value=0.3),
                    z=P(value=0.2))])


def _site_ops(phase: Phase) -> list[np.ndarray]:
    """The Cartesian W_g of the origin's site group, in the check's own frames."""
    from rietx.crystallography.bodies import _frames

    sg = resolve_group(phase.space_group, phase.symmetry_operations)
    m, minv = _frames(phase.cell.lengths_angles())
    return [m @ r.astype(np.float64) @ minv
            for r in site_orbit(sg, np.zeros(3)).stabilizer]


def _try_template(phase: Phase, template: np.ndarray) -> None:
    n = len(template)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        add_body(phase, "B", [f"A{k}" for k in range(n)], ["C"] * n, template,
                 (0.0, 0.0, 0.0), centre=False)


Q_POINT = np.array([-2.2, 1.9, 0.8])


def _two_orbits(ops, p, q) -> np.ndarray:
    """Every site image of two general points: a body needs two atoms to be one,
    and each orbit must be whole for the template to map onto itself."""
    return np.array([w @ x for x in (p, q) for w in ops])


def _perturb(template, ops, g, ei, ej) -> None:
    """Move the first orbit's identity image by ``ei`` and its image under
    ``ops[g]`` by ``ej``: the pair the site operation g relates."""
    ident = next(a for a, w in enumerate(ops) if np.allclose(w, np.eye(3)))
    template[ident] += ei
    template[g] += ej


def _worst_pair(ops, scale: float):
    """The operation and the two corner error vectors (each coordinate ±scale)
    maximising |W·e_i − e_j|, the miss a point and its partner can show
    (the identity relates a point to itself, so it is not a pair)."""
    corners = scale * np.array([[a, b, c] for a in (-1, 1) for b in (-1, 1)
                                for c in (-1, 1)], dtype=np.float64)
    return max(((float(np.linalg.norm(w @ ei - ej)), g, ei, ej)
                for g, w in enumerate(ops) if not np.allclose(w, np.eye(3))
                for ei in corners for ej in corners),
               key=lambda t: t[0])


@pytest.mark.parametrize("space_group,cell", SITES)
def test_every_three_decimal_template_is_accepted_on_a_site(space_group, cell):
    """``RIGID_BODY_INVARIANCE_TOL`` = √3 × 10⁻³ Å is arithmetic: each coordinate
    typed to three decimals is off by ≤ 0.5e-3 Å, a point by ≤ √3·0.5e-3 and a
    pair by twice that.  On 2-, 3-, 4- and 6-fold sites, 200 random templates
    (every site image of a general point, typed to three decimals) are
    accepted, and so is the worst corner pair, 1e-6 inside the bound."""
    phase = _site_phase(space_group, cell)
    ops = _site_ops(phase)
    assert len(ops) > 1
    rng = np.random.default_rng(5)
    for _ in range(200):
        _try_template(phase, np.round(_two_orbits(ops, *rng.uniform(-3.0, 3.0, (2, 3))), 3))
    p = np.array([1.3, -0.7, 2.1])
    miss, g, ei, ej = _worst_pair(ops, H * (1 - 1e-6))
    template = _two_orbits(ops, p, Q_POINT)
    _perturb(template, ops, g, ei, ej)
    assert miss <= RIGID_BODY_INVARIANCE_TOL
    _try_template(phase, template)


def test_the_bound_is_attained_on_the_cubic_three_fold_and_refused_beyond_it():
    """Under (x, y, z) → (z, x, y) the errors h(1, 1, −1) and h(1, −1, −1) miss
    by √3 × 10⁻³ exactly; a template carrying them, 1e-6 inside the bound, is
    accepted, and 1 % outside it is refused naming the point."""
    phase = _site_phase("P 2 3", (8.0, 8.0, 8.0, 90.0, 90.0, 90.0))
    ops = _site_ops(phase)
    miss = _worst_pair(ops, H)[0]
    assert miss == pytest.approx(RIGID_BODY_INVARIANCE_TOL, rel=1e-12)
    for scale, ok in ((1 - 1e-6, True), (1.01, False)):
        _, g, ei, ej = _worst_pair(ops, H * scale)
        p = np.array([1.3, -0.7, 2.1])
        template = _two_orbits(ops, p, Q_POINT)
        _perturb(template, ops, g, ei, ej)
        if ok:
            _try_template(phase, template)
        else:
            with pytest.raises(ValueError, match="RIGID_BODY_NOT_INVARIANT"):
                _try_template(phase, template)


# --------------------------------------------- round 3: a place, not a pair
def _p3_body_phase(o: float) -> Phase:
    """P 3 with C1 0.15 Å off the 3-fold axis (its three images 0.26 Å apart)
    and C2 far from it, both at occupancy ``o``."""
    P = Parameter
    cell = Cell(a=P(value=7.0), b=P(value=7.0), c=P(value=9.0), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=120.0))
    return Phase(name="p3", space_group="P 3", cell=cell, atoms=[
        Atom(label="C1", species="C", x=P(value=0.025), y=P(value=0.0), z=P(value=0.3),
             occ=P(value=o)),
        Atom(label="C2", species="C", x=P(value=0.35), y=P(value=0.15), z=P(value=0.3),
             occ=P(value=o))])


def test_the_overlap_refusal_sums_a_three_fold_place_not_a_pair():
    """Round 3 item 1: at occupancy 1/2 every pair of C1's three images sums to
    1, so a pairwise exemption let the place through while it holds 1.5 atoms.
    The sum over the place refuses 1/2 and builds 1/3 with C 2 per cell."""
    over = _p3_body_phase(0.5)
    with pytest.raises(ValueError, match="RIGID_BODY_IMAGE_OVERLAP"):
        ParameterTable(_with_body(over, body_from_atoms(over, ["C1", "C2"], "B")), LAB)
    third = _p3_body_phase(1.0 / 3.0)
    ParameterTable(_with_body(third, body_from_atoms(third, ["C1", "C2"], "B")), LAB)
    assert _counts(third) == {"C": 2.0}


# ---------------------------------- round 3: centring commutes with the site
def _centred_misses(phase: Phase, template: np.ndarray, centre_on) -> float:
    """The worst image miss of ``template`` after shifting it by ``centre_on``."""
    pts = template - centre_on
    return max(float(np.linalg.norm(pts - w @ p, axis=1).min())
               for w in _site_ops(phase) for p in pts)


@pytest.mark.parametrize("space_group,cell", [s for s in SITES if s[0] in ("P 3", "P 6")])
def test_the_default_centring_keeps_the_typed_precision_bound_on_a_site(space_group, cell):
    """Round 3 item 2: the plain centroid moves every point by its rounding
    error ε̄, which adds (I − W)·ε̄ to each miss.  A template whose points sit
    at corner errors (seeded search, 2.0e-3 Å on P 3, 2.4e-3 on P 6) misses by more than
    ``RIGID_BODY_INVARIANCE_TOL`` once centred on the plain mean (asserted, so
    the case stays a corner), and ``add_body``'s default ``centre=True``
    accepts it by centring on the centroid's fixed part."""
    phase = _site_phase(space_group, cell)
    ops = _site_ops(phase)
    exact = _two_orbits(ops, np.array([1.3, -0.7, 2.1]), Q_POINT)
    corners = H * np.array([[a, b, c] for a in (-1, 1) for b in (-1, 1)
                            for c in (-1, 1)], dtype=np.float64)
    rng = np.random.default_rng(1)
    worst = (0.0, None)
    for _ in range(3000):
        k = rng.integers(0, 8, len(exact))
        if rng.random() < 0.5:  # the worst cases are mostly one corner, a few another
            k = np.full(len(exact), rng.integers(0, 8))
            k[rng.integers(0, len(exact), rng.integers(1, 3))] = rng.integers(0, 8)
        typed = exact + corners[k]
        miss = _centred_misses(phase, typed, typed.mean(axis=0))
        if miss > worst[0]:
            worst = (miss, typed)
    assert worst[0] > RIGID_BODY_INVARIANCE_TOL
    n = len(worst[1])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        add_body(phase, "B", [f"A{k}" for k in range(n)], ["C"] * n, worst[1],
                 (0.0, 0.0, 0.0))


# ----- #2602: whether a body is linear is read off the listed atoms and their images
def _rigid_motions(phase: Phase, origin) -> tuple[np.ndarray, np.ndarray]:
    """The rigid motions that keep a body on its site, derived without the axial law.

    The whole body is every image of its listed atoms (all but the first,
    which is a spectator) under the operations fixing ``origin``, each taken
    on the lattice branch that does.  A rigid motion is the field
    u(q) = t + ω × q, six numbers, and it keeps the symmetry when the field at
    an image is the operation's rotation of the field at the atom,
    u(W·q) = W·u(q), for every atom and operation.  Returns the listed atoms'
    displacements under a basis of those motions, (3n, d), and the whole body's
    points (Å): the rank of the first is the count of parameters the body has,
    with a turn that moves nothing, or only shifts the body, counted out by
    the rank itself."""
    o = np.asarray(origin, dtype=np.float64)
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()), dtype=np.float64)
    ws = []
    for op in resolve_group(phase.space_group, None).operations():
        r = np.array(op.rot, dtype=np.float64) / op.DEN
        miss = r @ o + np.array(op.tran, dtype=np.float64) / op.DEN - o
        if np.abs(miss - np.round(miss)).max() < 1e-9:
            ws.append(m @ r @ np.linalg.inv(m))
    listed = (_xyz(phase)[1:] - o) @ m.T

    def field(q):
        x, y, z = q
        return np.hstack([np.eye(3), [[0, z, -y], [-z, 0, x], [y, -x, 0]]])

    law = np.vstack([field(w @ q) - w @ field(q) for w in ws for q in listed])
    _, s, vt = np.linalg.svd(law)
    keeps = vt[np.concatenate([s, np.zeros(6 - len(s))]) < 1e-9]
    whole = np.array([w @ q for w in ws for q in listed])
    return np.vstack([field(q) for q in listed]) @ keeps.T, whole


def _table_motions(table: ParameterTable, phase: Phase) -> np.ndarray:
    """The listed atoms' displacements (Å) per free body DOF, by central difference."""
    m = np.asarray(cartesian_frame(phase.cell.lengths_angles()), dtype=np.float64)
    theta, n = table.x0(), len(phase.atoms)
    free = [k for k, p in enumerate(table.free_paths) if ".rigid_bodies." in p]
    cols = []
    for k in free:
        ends = []
        for h in (1e-4, -1e-4):
            x = theta.copy()
            x[k] += h
            ends.append(_decoded_xyz(table, table.decode(x), n)[1:])
        cols.append((((ends[0] - ends[1]) / 2e-4) @ m.T).ravel())
    return np.array(cols).reshape(len(free), 3 * (n - 1)).T


def _rank(a: np.ndarray) -> int:
    return int(np.linalg.matrix_rank(a, tol=1e-6)) if a.size else 0


ORTHO = (11.0, 12.0, 13.0, 90.0, 90.0, 90.0)
MONO = (11.0, 12.0, 13.0, 90.0, 103.0, 90.0)
TETRA = (11.0, 11.0, 13.0, 90.0, 90.0, 90.0)
HEXA = (12.0, 12.0, 13.0, 90.0, 90.0, 120.0)
CUBIC = (12.0, 12.0, 12.0, 90.0, 90.0, 90.0)
#: site symmetry, space group, cell, origin on it, the site's axis (fractional)
_SITES_BY_SYMMETRY = [
    ("1", "P 1", (11.0, 12.0, 13.0, 85.0, 97.0, 103.0), (0.1, 0.2, 0.3), (0, 0, 1)),
    ("-1", "P -1", (11.0, 12.0, 13.0, 85.0, 97.0, 103.0), (0.5, 0.0, 0.5), (0, 0, 1)),
    ("2", "P 1 2 1", MONO, (0.0, 0.2, 0.5), (0, 1, 0)),
    ("m", "P 1 m 1", MONO, (0.1, 0.5, 0.3), (0, 1, 0)),
    ("2/m", "P 1 2/m 1", MONO, (0.0, 0.0, 0.5), (0, 1, 0)),
    ("mm2", "P m m 2", ORTHO, (0.5, 0.0, 0.2), (0, 0, 1)),
    ("222", "P 2 2 2", ORTHO, (0.0, 0.5, 0.0), (0, 0, 1)),
    ("4", "P 4", TETRA, (0.5, 0.5, 0.2), (0, 0, 1)),
    ("-4", "P -4", TETRA, (0.5, 0.5, 0.5), (0, 0, 1)),
    ("4/m", "P 4/m", TETRA, (0.0, 0.0, 0.5), (0, 0, 1)),
    ("3", "P 3", HEXA, (1 / 3, 2 / 3, 0.2), (0, 0, 1)),
    ("-3", "P -3", HEXA, (0.0, 0.0, 0.5), (0, 0, 1)),
    ("32", "P 3 2 1", HEXA, (0.0, 0.0, 0.0), (0, 0, 1)),
    ("-6", "P -6", HEXA, (1 / 3, 2 / 3, 0.5), (0, 0, 1)),
    ("23", "P 2 3", CUBIC, (0.5, 0.5, 0.5), (1, 1, 1)),
]
#: a body as its listed atoms, each (along the axis, across it, across both) in Å
_BODIES_BY_SHAPE = {
    "centre and one arm": [(0.0, 0.0, 0.0), (0.9, 1.1, 0.3)],
    "centre and one arm across": [(0.0, 0.0, 0.0), (0.0, 1.45, 0.0)],
    "centre and one arm along": [(0.0, 0.0, 0.0), (1.45, 0.0, 0.0)],
    "two atoms on one arm": [(0.7, 0.9, 0.4), (1.4, 1.8, 0.8)],
    "two atoms across, on one arm": [(0.0, 1.0, 0.0), (0.0, 2.2, 0.0)],
    "two atoms along": [(0.8, 0.0, 0.0), (2.0, 0.0, 0.0)],
    "two atoms off a line": [(0.8, 1.0, 0.0), (1.0, 1.9, 1.2)],
    "three atoms": [(0.0, 0.0, 0.0), (0.9, 1.1, 0.3), (1.3, 2.4, 0.2)],
}


def _site_body(space_group, cell, origin, axis, shape) -> tuple[Phase, Structure]:
    """A phase of one spectator and the listed atoms of ``shape``, and its body."""
    m = np.asarray(cartesian_frame(cell), dtype=np.float64)
    e1 = m @ np.asarray(axis, dtype=np.float64)
    e1 /= np.linalg.norm(e1)
    # across the axis along a cell edge, where a mirror or a 2-fold of the
    # higher sites may hold it
    e2 = m @ np.array([1.0, 0.0, 0.0])
    e2 -= (e2 @ e1) * e1
    e2 /= np.linalg.norm(e2)
    frame = np.array([e1, e2, np.cross(e1, e2)])
    frac = np.asarray(origin) + np.array(shape) @ frame @ np.linalg.inv(m).T
    P = Parameter
    phase = Phase(name="s", space_group=space_group, cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"), cell,
                                      strict=True)}),
        atoms=[Atom(label="Q", species="Na", x=P(value=0.27), y=P(value=0.36),
                    z=P(value=0.08))] + [
            Atom(label=f"A{k}", species="S" if not np.any(shape[k]) else "O",
                 x=P(value=float(x)), y=P(value=float(y)), z=P(value=float(z)))
            for k, (x, y, z) in enumerate(frac)])
    body = body_from_atoms(phase, [f"A{k}" for k in range(len(shape))], "B",
                           origin=tuple(origin))
    return phase, _with_body(phase, body)


@pytest.mark.parametrize("site", _SITES_BY_SYMMETRY, ids=[s[0] for s in _SITES_BY_SYMMETRY])
def test_a_site_body_refines_every_motion_its_site_allows_and_no_flat_one(site):
    """#2602: the table's body DOFs against the rigid motions that keep the
    site, derived from the images alone (:func:`_rigid_motions`).  Three
    statements per body: the DOFs are as many as the motions that move the
    listed atoms, none of them is flat, and they span the same displacements.
    A shape the site's images crowd is refused and skipped: five of the eight
    or more build on every site but 23, whose twelve images leave the two along
    its 3-fold."""
    symmetry, sg, cell, origin, axis = site
    built = 0
    for name, shape in _BODIES_BY_SHAPE.items():
        phase, structure = _site_body(sg, cell, origin, axis, shape)
        try:
            table = ParameterTable(structure, LAB)
        except ValueError as exc:
            assert "RIGID_BODY_IMAGE_OVERLAP" in str(exc), (name, exc)
            continue
        built += 1
        for glob in BODY:
            table.set_vary(glob, True)
        want, _ = _rigid_motions(phase, origin)
        got = _table_motions(table, phase)
        assert got.shape[1] == _rank(want) == _rank(got), (name, got.shape[1], _rank(want))
        assert _rank(np.hstack([got, want])) == _rank(want), name
    assert built >= (2 if symmetry == "23" else 5), built


def test_a_sulfate_on_a_four_bar_site_builds_and_turns_about_its_axis():
    """#2602's own case, through ``add_body``: a regular SO4 on -4 keeps S and
    one O, two points on a line, and was refused as a linear body tilted off
    its site.  It builds with no origin DOF and one turn, about c."""
    d = 1.49 / math.sqrt(3.0)
    template = [(0.0, 0.0, 0.0), (d, d, d), (-d, -d, d), (d, -d, -d), (-d, d, -d)]
    with pytest.warns(UserWarning, match="lists 2 of the template's 5 points"):
        phase = add_body(_site_phase("P -4", TETRA), "SO4", ["S", "O1", "O2", "O3", "O4"],
                         ["S", "O", "O", "O", "O"], template, (0.5, 0.5, 0.5))
    table = ParameterTable(Structure(phases=[phase]), LAB)
    assert _dofs(table) == (0, 1)
    assert np.allclose(table._bodies[0][2].axes[:, 0], (0.0, 0.0, 1.0))
    assert _counts(phase)["O"] == 4.0


# --------------------- #2603: centre=True puts the centroid on the origin given
def _whole_centroid(phase: Phase, origin) -> np.ndarray:
    """The placed body's centroid less ``origin`` (Å): the appended atoms and
    their images under the operations fixing ``origin``, each point once."""
    _, whole = _rigid_motions(phase, origin)
    return np.unique(np.round(whole, 6), axis=0).mean(axis=0)


@pytest.mark.parametrize("site", _SITES_BY_SYMMETRY, ids=[s[0] for s in _SITES_BY_SYMMETRY])
def test_centring_puts_the_whole_bodys_centroid_on_any_site(site):
    """#2603: a body symmetric under the site, its template written in a frame
    turned at random and measured from a point 3 Å or so away, is placed with
    its centroid on the origin and one atom kept per image.  Exact templates
    and templates typed to three decimals, whose centroid is off by their
    rounding alone."""
    symmetry, sg, cell, origin, _ = site
    phase = _site_phase(sg, cell)
    m = np.asarray(cartesian_frame(cell), dtype=np.float64)
    group = resolve_group(sg, None)
    ops = [m @ r.astype(np.float64) @ np.linalg.inv(m)
           for r in site_orbit(group, np.array(origin)).stabilizer]
    rng = np.random.default_rng(11)
    pair = np.array([(0.9, 2.3, 3.9), (3.1, -0.8, 1.7)])
    exact = np.array([w @ p for p in pair for w in ops])
    exact -= exact.mean(axis=0)            # a polar site leaves it along the axis
    for typed in (False, True):
        for _ in range(4):
            q = _quat(float(rng.uniform(20, 170)), rng.normal(size=3))
            r0 = np.asarray(rotation.matrix_from_quaternion(q))
            template = exact @ r0 + rng.uniform(-3.0, 3.0, 3)   # R₀ᵀ·p, moved
            template = np.round(template, 3) if typed else template
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                out = add_body(phase, "B", [f"A{k}" for k in range(len(template))],
                               ["C"] * len(template), template, origin, orientation=q)
            assert len(out.rigid_bodies[0].atoms) == 2, symmetry
            off = float(np.linalg.norm(_whole_centroid(out, origin)))
            assert off < (RIGID_BODY_INVARIANCE_TOL if typed else 1e-5), (symmetry, off)


def test_a_benzene_ring_written_from_its_first_atom_is_centred_on_its_site():
    """#2603's two rows and the Z-matrix form.  On -1 the ring keeps three
    atoms, where the call refused it.  On a 2-fold along b, turned so that its
    2 Å offset lies along b, it sits on the origin, where it sat 2 Å off.  A
    Z-matrix always starts at its first atom, so its ring was refused too."""
    ring = np.array([(1.39 * math.cos(t), 1.39 * math.sin(t), 0.0)
                     for t in np.radians(range(0, 360, 60))])
    labels = [f"C{i}" for i in range(6)]
    P = Parameter
    zmatrix = [ZLine(atom="C0"), ZLine(atom="C1", b=0, r=P(value=1.39)),
               ZLine(atom="C2", b=1, c=0, r=P(value=1.39), angle=P(value=120.0)),
               *(ZLine(atom=f"C{k}", b=k - 1, c=k - 2, d=k - 3, r=P(value=1.39),
                       angle=P(value=120.0), dihedral=P(value=0.0)) for k in (3, 4, 5))]
    turn = _quat(90.0, (0, 0, 1))
    for sg, template, kw in (("P -1", ring - ring[0], {}),
                             ("P 1 2 1", ring + (2.0, 0.0, 0.0), {"orientation": turn}),
                             ("P -1", None, {"zmatrix": zmatrix})):
        with pytest.warns(UserWarning, match="as images of the atoms kept"):
            out = add_body(_site_phase(sg, ORTHO), "bz", labels, ["C"] * 6, template,
                           (0.0, 0.0, 0.0), **kw)
        assert np.linalg.norm(_whole_centroid(out, np.zeros(3))) < 1e-6, (sg, kw)
        if sg == "P -1":
            assert out.rigid_bodies[0].atoms == ["C0", "C1", "C2"]
            assert _dofs(ParameterTable(Structure(phases=[out]), LAB)) == (0, 3)


def test_a_two_atom_molecule_centred_on_a_site_is_refused_with_its_way_on():
    """N2 on -1 keeps one atom, which is no body.  The refusal said "needs at
    least two atoms" to a caller who passed two; it names the atom to add now,
    and the restraint it names measures the N-N distance."""
    phase = _site_phase("P -1", ORTHO)
    with pytest.raises(ValueError, match="image of 'N1'.*BondRestraint with atom_i = atom_j"):
        add_body(phase, "N2", ["N1", "N2"], ["N", "N"],
                 [(0.0, 0.0, 0.55), (0.0, 0.0, -0.55)], (0.0, 0.0, 0.0))
    P = Parameter
    alone = phase.model_copy(update={
        "atoms": [*phase.atoms, Atom(label="N1", species="N", x=P(value=0.0), y=P(value=0.0),
                                     z=P(value=0.55 / ORTHO[2]))]})
    k = len(phase.atoms)
    alone = alone.model_copy(update={"restraints": [
        BondRestraint(atom_i=k, atom_j=k, target=1.0, sigma=0.01)]})
    structure = Structure(phases=[alone])
    data = PatternData(two_theta=list(np.linspace(10, 60, 501)), intensity=[1.0] * 501)
    model = compile_model(structure, LAB, data)
    table = ParameterTable(structure, LAB)
    row = model.restraint_residual(table.decode(table.x0()))
    assert row == pytest.approx([10.0], abs=1e-6)       # (1.10 - 1.00)/0.01


@pytest.mark.parametrize("bad", [math.nan, math.inf])
def test_a_body_builder_refuses_a_number_that_is_not_finite_by_name(bad):
    """#2603: a NaN origin on any site never returned."""
    phase = _site_phase("P -1", ORTHO)
    ends = [(0.0, 0.0, 0.7), (0.0, 0.0, -0.7)]
    good = {"template": ends, "origin": (0.1, 0.2, 0.3), "orientation": (1.0, 0.0, 0.0, 0.0),
            "biso": 1.0, "occ": 1.0}
    for arg, value in (("origin", (bad, 0.0, 0.0)), ("orientation", (bad, 0.0, 0.0, 1.0)),
                       ("template", [(0.0, 0.0, bad), ends[1]]), ("biso", bad), ("occ", bad)):
        with pytest.raises(ValueError, match=f"add_body 'B': {arg} .* is not finite"):
            add_body(phase, "B", ["N1", "N2"], ["N", "N"], **{**good, arg: value})
    with pytest.raises(ValueError, match="orientation .* has no length"):
        add_body(phase, "B", ["N1", "N2"], ["N", "N"], **{**good, "orientation": (0.0,) * 4})
    placed = add_body(phase, "B", ["N1", "N2"], ["N", "N"], **good)
    with pytest.raises(ValueError, match="body_from_atoms 'B': origin .* is not finite"):
        body_from_atoms(placed, ["N1", "N2"], "B", origin=(0.0, bad, 0.0))


# ----- a Z-matrix bend whose plane no turn chooses, on a body its images take off a line
@pytest.mark.parametrize("space_group", ["P 4", "P 4/m"])
def test_a_straight_arm_of_a_site_body_still_refuses_its_bend(space_group):
    """Ni(CN)4 on a 4-fold lists Ni, C and N on one line, and its images take
    the whole body off it, so the body's own rank no longer says that the bend
    at C has no plane.  The angle is refused on the line's own atoms."""
    P = Parameter
    phase = Phase(name="s", space_group=space_group, cell=Cell(**{
        k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"), TETRA,
                                      strict=True)}),
        atoms=[Atom(label=sp, species=sp, x=P(value=0.5 + 0.8 * r / TETRA[0]),
                    y=P(value=0.5 + 0.6 * r / TETRA[1]), z=P(value=0.0))
               for sp, r in (("Ni", 0.0), ("C", 1.86), ("N", 3.01))])
    body = zmatrix_body_from_atoms(phase, ["Ni", "C", "N"], "B", origin="Ni",
                                   tree=[("Ni", "C"), ("C", "N")])
    table = ParameterTable(_with_body(phase, body), LAB)
    block = table._bodies[0][2]
    assert block.body_axes.shape[1] == 3 and block.n_rot == 1
    table.set_vary(["*"], False)
    assert table.set_vary(["*.zmatrix.2.angle"], True)
    with pytest.raises(ValueError, match=r"^RIGID_BODY_LINEAR_BEND: .* line 2 \(N\)'s angle "
                                         r".* the line is straight"):
        table.refuse_free_internals()


def test_a_real_bend_of_a_site_body_listing_two_atoms_is_free():
    """The other arm: HNNH on a centre lists N and H, two points on a line, and
    its N-N-H angle is a bend in the molecule's own plane.  The dummy line is
    the second N, which no freed length moves, so the angle alone is free."""
    P = Parameter
    zmatrix = [ZLine(atom="N1"), ZLine(atom="N2", b=0, r=P(value=1.25)),
               ZLine(atom="H1", b=0, c=1, r=P(value=1.02), angle=P(value=107.0)),
               ZLine(atom="H2", b=1, c=0, d=2, r=P(value=1.02), angle=P(value=107.0),
                     dihedral=P(value=180.0))]
    with pytest.warns(UserWarning, match="as images of the atoms kept"):
        phase = add_body(_site_phase("P -1", ORTHO), "B", ["N1", "N2", "H1", "H2"],
                         ["N", "N", "H", "H"], None, (0.0, 0.0, 0.0), zmatrix=zmatrix)
    assert phase.rigid_bodies[0].atoms == ["N1", "H1"]
    table = ParameterTable(Structure(phases=[phase]), LAB)
    table.set_vary(["*"], False)
    assert table.set_vary(["*.zmatrix.2.angle"], True)
    table.refuse_free_internals()
