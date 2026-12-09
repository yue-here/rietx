"""WP-2314 angles 5 to 7: every site's orbit images in one block, f₀ once per
species, and the phase factor by axis.

``structure_factor._site_block`` builds A and B from one pass over every
site's orbit images, where the loop it replaced called ``_orbit_terms`` once per
site, and ``d_f2_d_sites`` reads its brackets off the same block.  The bar on
the numpy path is the bytes: the block regroups no arithmetic, so A, B, ⟨|F|²⟩
and every derivative equal the per-site loop's bit for bit.

The oracle is the loop as it stood before the change, copied below, over
``_orbit_terms``, which the block leaves in place as the one-site form
(``solve/moves.py`` reads it).  The fixtures carry what the block must pad or
branch on: sites of different multiplicity, anisotropic sites, a repeated
species, dispersion, and neutron scattering lengths.

Angle 7 changes the phase factor of both forms alike, so the bytes still
hold between them.  Against the direct exponential exp(2πi h·x) it
regroups arithmetic, and its bar there is rounding (the last section).
"""
from __future__ import annotations

import numpy as np
import pytest

from rietx import Instrument, PatternData
from rietx.backend import get_backend
from rietx.crystallography import structure_factor as SF
from rietx.crystallography.lattice import d_spacings
from rietx.crystallography.structure_factor import (
    _orbit_sum,
    _orbit_terms,
    _scattering_factor,
    d_f2_d_sites,
    structure_factors_squared,
)
from rietx.model import compiled
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import Dispersion
from rietx.schemas.structure import AnisoU, Atom, Cell, Phase, Structure


@pytest.fixture(autouse=True)
def _numpy_path():
    """Every assertion here is bit-identity, so the path is declared, never
    inherited: the numpy path, which the structure factor runs on either
    way."""
    was = compiled.set_enabled(False)
    try:
        yield
    finally:
        compiled.set_enabled(was)


def _pre_ab(h, stol, sites, xyz, occ, biso, uaniso, astar):
    """``_structure_factors_ab`` before WP-2314 angle 5: one site at a time."""
    xp = get_backend()
    A = xp.zeros(len(h), dtype=np.complex128)
    B = None if sites.f_anom is None else xp.zeros(len(h), dtype=np.complex128)
    for j in range(sites.n_asym):
        amp_a, amp_b, phase, dw = _orbit_terms(
            h, stol, sites, xyz, occ, biso, uaniso, astar, j)
        orbit = _orbit_sum(phase, dw)
        A = A + amp_a * orbit
        if B is not None:
            B = B + amp_b * orbit
    return A, B


def _pre_site_scalars(h, stol, sites, xyz, occ, biso, uaniso, astar):
    """``d_f2_d_sites``' Biso and occupancy halves before WP-2314 angle 5,
    for every atom, as ``({j: ∂/∂Biso}, {j: ∂/∂occ})``."""
    xp = get_backend()
    A, B = _pre_ab(h, stol, sites, xyz, occ, biso, uaniso, astar)
    d_b, d_o = {}, {}
    for j in range(sites.n_asym):
        amp_a, amp_b, phase, dw = _orbit_terms(
            h, stol, sites, xyz, occ, biso, uaniso, astar, j)
        orbit = _orbit_sum(phase, dw)
        if dw is None:
            ds = -(stol * stol)
            d_b[j] = (ds * (amp_a * orbit),
                      None if B is None else ds * (amp_b * orbit))
        else:
            zero = xp.zeros(len(h), dtype=np.complex128)
            d_b[j] = (zero, None if B is None else zero)
        f = _scattering_factor(stol, sites, j)
        fb = None if B is None else float(sites.f_anom[j].imag)
        if dw is None:
            t = xp.exp(-biso[j] * stol * stol)
            d_o[j] = (f * t * orbit, None if B is None else fb * t * orbit)
        else:
            d_o[j] = (f * orbit, None if B is None else fb * orbit)

    def close(dA, dB):
        out = 2.0 * xp.real(xp.conj(A) * dA)
        if B is not None:
            out = out + 2.0 * xp.real(xp.conj(B) * dB)
        return out

    return ({j: close(*t) for j, t in d_b.items()},
            {j: close(*t) for j, t in d_o.items()})


def _atom(label, species, xyz, aniso=None, biso=0.6, occ=1.0) -> Atom:
    x, y, z = xyz
    return Atom(label=label, species=species, x=Parameter(value=x),
                y=Parameter(value=y), z=Parameter(value=z),
                biso=Parameter(value=biso), occ=Parameter(value=occ),
                aniso=aniso)


def _structure(special: bool) -> Structure:
    """P2₁/c, O three times.  With ``special`` a Fe sits on the 2a centre
    (two images against the general four), so the block pads it."""
    atoms = [
        _atom("O1", "O", (0.23, 0.31, 0.42), biso=0.5),
        _atom("O2", "O", (0.61, 0.18, 0.77), AnisoU.from_values(
            (0.014, 0.011, 0.016, 0.002, -0.001, 0.003))),
        _atom("Si", "Si", (0.12, 0.66, 0.29), biso=0.4, occ=0.85),
        _atom("O3", "O", (0.41, 0.93, 0.08), biso=0.9),
    ]
    if special:
        atoms.insert(1, _atom("Fe", "Fe", (0.0, 0.0, 0.0), AnisoU.from_values(
            (0.010, 0.012, 0.009, 0.001, 0.002, -0.001))))
    return Structure(phases=[Phase(
        name="toy", space_group="P21/c",
        cell=Cell(a=Parameter(value=5.2), b=Parameter(value=6.4),
                  c=Parameter(value=7.8), alpha=Parameter(value=90.0),
                  beta=Parameter(value=105.0), gamma=Parameter(value=90.0)),
        scale=Parameter(value=1e-3), atoms=atoms)])


def _args(radiation: str, special: bool):
    """The structure-factor arguments of one compiled phase: (hkl, d, sites,
    xyz, occ, biso, uaniso, astar)."""
    structure = _structure(special)
    if radiation == "neutron":
        ins = Instrument.constant_wavelength_neutron(1.5)
    else:
        ins = Instrument.debye_scherrer(wavelength=1.5406)
        ins.source.dispersion = Dispersion() if radiation == "dispersion" else None
    grid = np.arange(10.0, 120.0, 0.05)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=np.zeros_like(grid).tolist())
    model = compile_model(structure, ins, pattern, mode="rietveld")
    cp = model.phases[0]
    table = ParameterTable(structure, ins)
    values = table.decode(table.x0())
    cell = tuple(values[f"phases.0.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    d = d_spacings(cp.reflections.index, *cell)
    xyz, occ, biso, uaniso, astar = model._site_values(0, values, cell)
    return cp.reflections.hkl, d, cp.sites, xyz, occ, biso, uaniso, astar


CASES = [("xray", True), ("dispersion", True), ("neutron", True),
         ("dispersion", False)]
IDS = ["xray-padded", "dispersion-padded", "neutron-padded", "dispersion-uniform"]


def _assert_same_bytes(got: dict, want: dict) -> None:
    assert got.keys() == want.keys()
    for j in want:
        assert got[j].tobytes() == want[j].tobytes(), j


@pytest.mark.parametrize(("radiation", "special"), CASES, ids=IDS)
def test_the_block_is_the_per_site_loop_to_the_bit(radiation, special):
    """A, B and ⟨|F|²⟩ equal the per-site loop's bytes, on a padded block
    and on one whose sites all carry the same number of images."""
    hkl, d, sites, xyz, occ, biso, uaniso, astar = _args(radiation, special)
    assert (sites.f_anom is not None) is (radiation == "dispersion")
    assert (sites.b_coh is not None) is (radiation == "neutron")
    assert (SF._site_layout(sites).mask is not None) is special
    stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
    h = np.asarray(hkl, dtype=np.float64)
    A, B = SF._structure_factors_ab(h, stol, sites, xyz, occ, biso, uaniso, astar)
    A0, B0 = _pre_ab(h, stol, sites, xyz, occ, biso, uaniso, astar)
    assert A.tobytes() == A0.tobytes()
    assert (B is None) is (B0 is None)
    if B is not None:
        assert B.tobytes() == B0.tobytes()
    f2 = structure_factors_squared(hkl, d, sites, xyz, occ, biso, uaniso, astar)
    want = np.real(A0 * np.conj(A0))
    if B0 is not None:
        want = want + np.real(B0 * np.conj(B0))
    assert f2.tobytes() == want.tobytes()


@pytest.mark.parametrize(("radiation", "special"), CASES, ids=IDS)
def test_the_biso_and_occupancy_derivatives_are_the_loops_bytes(radiation, special):
    """The two scalar halves of ``d_f2_d_sites`` read the block's rows; the
    coordinate and U^ij halves are held to the pre-WP-2314 kernels by
    ``test_structural_hoist.py``."""
    hkl, d, sites, xyz, occ, biso, uaniso, astar = _args(radiation, special)
    atoms = range(sites.n_asym)
    _gx, _gu, g_b, g_o = d_f2_d_sites(hkl, d, sites, xyz, occ, biso, uaniso,
                                      astar, biso_atoms=atoms, occ_atoms=atoms)
    stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
    h = np.asarray(hkl, dtype=np.float64)
    want_b, want_o = _pre_site_scalars(h, stol, sites, xyz, occ, biso, uaniso, astar)
    _assert_same_bytes(g_b, want_b)
    _assert_same_bytes(g_o, want_o)


@pytest.mark.parametrize(("radiation", "special"), CASES, ids=IDS)
def test_a_one_site_block_changes_no_bit(radiation, special, monkeypatch):
    """``_SITE_BLOCK_ELEMENTS`` bounds memory and nothing else: blocks of one
    site return what one block of every site returns."""
    args = _args(radiation, special)
    sites = args[2]
    atoms = range(sites.n_asym)
    aniso = [j for j in atoms if sites.aniso[j]]
    kw = dict(xyz_atoms=atoms, u_atoms=aniso, biso_atoms=atoms, occ_atoms=atoms)
    whole_f2 = structure_factors_squared(*args)
    whole = d_f2_d_sites(*args, **kw)
    assert len(SF._site_blocks(sites, len(args[0]))) == 1
    monkeypatch.setattr(SF, "_SITE_BLOCK_ELEMENTS", 1)
    assert len(SF._site_blocks(sites, len(args[0]))) == sites.n_asym
    assert structure_factors_squared(*args).tobytes() == whole_f2.tobytes()
    for got, want in zip(d_f2_d_sites(*args, **kw), whole, strict=True):
        _assert_same_bytes(got, want)


def test_f0_is_evaluated_once_per_species(monkeypatch):
    """Angle 6: five X-ray sites of three species cost three f₀ evaluations
    per structure factor and per gradient call, where the per-site loop
    evaluated five."""
    args = _args("xray", True)
    sites = args[2]
    species = set(sites.species)
    assert (sites.n_asym, len(species)) == (5, 3)
    calls = []
    real = SF.f0

    def counting(sp, stol):
        calls.append(sp)
        return real(sp, stol)

    monkeypatch.setattr(SF, "f0", counting)
    structure_factors_squared(*args)
    assert sorted(calls) == sorted(species)
    calls.clear()
    atoms = range(sites.n_asym)
    d_f2_d_sites(*args, xyz_atoms=atoms, biso_atoms=atoms, occ_atoms=atoms)
    assert sorted(calls) == sorted(species)


# -- angle 7: the phase factor by axis ----------------------------------------
def _positions(sites, xyz):
    lay = SF._site_layout(sites)
    return np.matmul(lay.rot, xyz[:, None, :, None])[..., 0] + lay.tran


@pytest.mark.parametrize(("radiation", "special"), CASES, ids=IDS)
def test_the_phase_by_axis_is_the_direct_exponential_to_rounding(radiation, special):
    """Angle 7 regroups the phase factor: exp(2πi h·x) as the product of
    three one-axis factors, each tabulated over the axis's indices.  The bar
    is a rounding bound, not the bit.  Every image is a unit complex number,
    and the direct form's own argument rounds at |h·x|·ε ~ 10⁻¹⁴ here, so
    1e-13 per image, and on A per unit of Σ_j |a_j|·m_j, is the rounding
    scale.  Neither form is the more accurate one."""
    hkl, d, sites, xyz, occ, biso, uaniso, astar = _args(radiation, special)
    h = np.asarray(hkl, dtype=np.float64)
    pos = _positions(sites, xyz)
    got = SF._image_phase(pos, SF._hkl_axes(h))
    want = np.exp(2.0j * np.pi * np.matmul(pos, h.T))
    assert np.abs(got - want).max() < 1e-13
    stol = 1.0 / (2.0 * np.asarray(d, dtype=np.float64))
    A, B = SF._structure_factors_ab(h, stol, sites, xyz, occ, biso, uaniso, astar)
    lay = SF._site_layout(sites)
    A0 = np.zeros(len(h), dtype=np.complex128)
    B0 = None if B is None else np.zeros(len(h), dtype=np.complex128)
    for j in range(sites.n_asym):
        amp_a, amp_b, _phase, dw = _orbit_terms(
            h, stol, sites, xyz, occ, biso, uaniso, astar, j)
        orbit = _orbit_sum(np.exp(2.0j * np.pi * (pos[j, :lay.m[j]] @ h.T)), dw)
        A0 = A0 + amp_a * orbit
        if B0 is not None:
            B0 = B0 + amp_b * orbit
    amp_a, amp_b, _f, _t = SF._site_amplitudes(stol, sites, occ, biso)
    m = np.asarray(lay.m, dtype=np.float64)[:, None]
    assert np.all(np.abs(A - A0) <= 1e-13 * (np.abs(amp_a) * m).sum(axis=0))
    if B is not None:
        assert np.all(np.abs(B - B0) <= 1e-13 * (np.abs(amp_b) * m).sum(axis=0))


def test_an_integer_axis_and_a_sorted_axis_give_the_same_bits():
    """``_hkl_axes`` offsets an integer column and sorts any other.  Both
    give an index the same table value, so the phase cannot depend on which
    path ran; a fractional index (a satellite's h + k) takes the sort and
    stays within the rounding bar of the direct form."""
    hkl, _d, sites, xyz, *_ = _args("xray", True)
    h = np.asarray(hkl, dtype=np.float64)
    pos = _positions(sites, xyz)
    fast = SF._hkl_axes(h)
    assert all(len(v) == int(h[:, c].max() - h[:, c].min()) + 1
               for c, (v, _i) in enumerate(fast))
    sorted_ = tuple(np.unique(h[:, c], return_inverse=True) for c in range(3))
    assert (SF._image_phase(pos, fast).tobytes()
            == SF._image_phase(pos, sorted_).tobytes())
    frac = h + np.array([0.0, 0.37, -0.21])
    got = SF._image_phase(pos, SF._hkl_axes(frac))
    want = np.exp(2.0j * np.pi * np.matmul(pos, frac.T))
    assert np.abs(got - want).max() < 1e-13
    wide = np.array([[-40.0, 0.0, 1.0], [40.0, 3.0, 2.0]])
    assert [len(v) for v, _i in SF._hkl_axes(wide)] == [2, 2, 2]
    got = SF._image_phase(pos, SF._hkl_axes(wide))
    want = np.exp(2.0j * np.pi * np.matmul(pos, wide.T))
    assert np.abs(got - want).max() < 1e-13
    empty = SF._image_phase(pos, SF._hkl_axes(np.zeros((0, 3))))
    assert empty.shape == pos.shape[:-1] + (0,)
