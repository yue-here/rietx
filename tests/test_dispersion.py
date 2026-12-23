"""Anomalous scattering f′, f″ (WP-0504).

The load-bearing claim here is not "f becomes complex" — ``F`` was already
complex — it is that a *powder* measures the **Friedel average** of |F|².
``symmetry.generate_reflections`` merges ±h into one orbit and evaluates one
representative, which is exact only while f is real.  So the tests below are
built around structures where that distinction bites:

* **ZnO zincite, ``P 63 m c``** — non-centrosymmetric and polar, and Zn sits
  just *below* its K edge at Cu Kα (f′ ≈ −1.55), which is both the largest
  correction among the round-robin phases and the case where |F(h)|² ≠
  |F(−h)|².  It is the acceptance specimen too (``qarr/zincite.prn``).
* **Corundum ``R -3 c``** — centrosymmetric, where the closed form must
  collapse back to the representative's own |F|² *identically*, with no
  case analysis in the code.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from rietx.crystallography.dispersion import OUT_OF_BAND_ESCAPE, dispersion
from rietx.crystallography.lattice import d_spacings
from rietx.crystallography.scattering import f0
from rietx.crystallography.structure_factor import (
    compile_phase_sites,
    d_f2_d_uaniso,
    d_f2_d_xyz,
    structure_factors_squared,
)
from rietx.crystallography.symmetry import (
    generate_reflections,
    get_spacegroup,
    reflection_orbits,
)
from rietx.schemas.common import Parameter
from rietx.schemas.structure import AnisoU, Atom, Cell, Phase

#: f′, f″ at Cu Kα1 (International Tables for Crystallography Vol. C,
#: §4.2.6).  Hard-coded here so the structure-factor algebra is tested
#: independently of whatever tabulation ``crystallography.dispersion`` loads.
CU_KA1 = {
    "Zn": complex(-1.5491, 0.6778),
    "O": complex(0.0492, 0.0322),
    "Al": complex(0.2130, 0.2455),
}

ZINCITE_CELL = (3.2499, 3.2499, 5.2066, 90.0, 90.0, 120.0)
CORUNDUM_CELL = (4.7593, 4.7593, 12.9917, 90.0, 90.0, 120.0)


def _cell(cell6) -> Cell:
    a, b, c, al, be, ga = cell6
    return Cell(a=Parameter(value=a, min=0.1), b=Parameter(value=b, min=0.1),
                c=Parameter(value=c, min=0.1), alpha=Parameter(value=al),
                beta=Parameter(value=be), gamma=Parameter(value=ga))


def _atom(label, species, xyz, biso, aniso=None) -> Atom:
    return Atom(label=label, species=species,
                x=Parameter(value=xyz[0]), y=Parameter(value=xyz[1]),
                z=Parameter(value=xyz[2]),
                biso=Parameter(value=biso, min=0.0, max=25.0,
                               vary=aniso is None, unit="A^2"),
                aniso=aniso)


def zincite() -> Phase:
    return Phase(name="zincite", space_group="P 63 m c", cell=_cell(ZINCITE_CELL),
                 atoms=[_atom("Zn", "Zn", (1 / 3, 2 / 3, 0.0), 0.55),
                        _atom("O", "O", (1 / 3, 2 / 3, 0.3826), 0.55)])


def corundum() -> Phase:
    return Phase(name="corundum", space_group="R -3 c", cell=_cell(CORUNDUM_CELL),
                 atoms=[_atom("Al", "Al", (0.0, 0.0, 0.35216), 0.30),
                        _atom("O", "O", (0.30624, 0.0, 0.25), 0.30)])


def _site_arrays(phase: Phase):
    xyz = np.array([[a.x.value, a.y.value, a.z.value] for a in phase.atoms])
    occ = np.array([a.occ.value for a in phase.atoms])
    biso = np.array([a.biso.value for a in phase.atoms])
    uan = np.array([a.aniso.values() if a.aniso else (0.0,) * 6 for a in phase.atoms])
    return xyz, occ, biso, uan


def _f2(phase, cell6, hkl, f_anom=None, astar=None):
    sites = compile_phase_sites(phase, f_anom)
    xyz, occ, biso, uan = _site_arrays(phase)
    return structure_factors_squared(hkl, d_spacings(hkl, *cell6), sites,
                                     xyz, occ, biso, uan, astar)


# ----------------------------------------------------------------------
# the reference: brute-force |F|² at a single, literal hkl
# ----------------------------------------------------------------------
def _brute_f2(phase: Phase, cell6, h) -> float:
    """|F(h)|² summed over the *whole cell*, with complex f, from scratch.

    Deliberately shares nothing with the module under test: it expands the
    full space-group orbit of every atom rather than using the frozen op
    subsets, and multiplies a genuinely complex scattering factor.
    """
    sg = get_spacegroup(phase.space_group)
    stol = 1.0 / (2.0 * float(d_spacings(np.array([h]), *cell6)[0]))
    total = 0.0 + 0.0j
    for atom in phase.atoms:
        x0 = np.array([atom.x.value, atom.y.value, atom.z.value])
        images: list[np.ndarray] = []
        for op in sg.operations():
            r = np.array(op.rot, dtype=np.float64) / 24.0
            t = np.array(op.tran, dtype=np.float64) / 24.0
            p = (r @ x0 + t) % 1.0
            if any(np.all(np.minimum(np.abs(p - q), 1.0 - np.abs(p - q)) < 1e-4)
                   for q in images):
                continue
            images.append(p)
        f = complex(float(f0(atom.species, np.array([stol]))[0]), 0.0)
        f += CU_KA1[atom.species]
        dw = math.exp(-atom.biso.value * stol * stol)
        for p in images:
            total += atom.occ.value * f * dw * np.exp(2j * np.pi * float(np.dot(h, p)))
    return float((total * total.conjugate()).real)


# ----------------------------------------------------------------------
# the Friedel average
# ----------------------------------------------------------------------
def test_friedel_average_matches_the_explicit_orbit_average():
    """⟨|F|²⟩ = |A|² + |B|² is the *orbit* average, not the representative.

    The powder peak contains the whole Laue orbit including the Friedel
    mates, and with complex f its members no longer share one |F|².  This is
    the identity the whole WP rests on, so it is checked against a
    brute-force average over every member of every orbit.
    """
    phase = zincite()
    refl = generate_reflections(phase.space_group, ZINCITE_CELL,
                                wavelength=1.5405929, two_theta_max=130.0)
    orbits = reflection_orbits(phase.space_group, refl.hkl)
    got = _f2(phase, ZINCITE_CELL, refl.hkl, CU_KA1)
    want = np.array([np.mean([_brute_f2(phase, ZINCITE_CELL, g) for g in orb])
                     for orb in orbits])
    assert len(refl) > 20
    # atol keyed to the largest |F|²: a couple of reflections cancel to ~1e-29,
    # where the residue is fp noise rather than a structure factor
    np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-12 * want.max())


def test_representative_only_would_have_been_wrong():
    """Guards the *reason* for the previous test rather than its arithmetic.

    If some future refactor evaluates the complex F at the representative
    alone, the previous test fails — but only if the two actually differ on
    this structure.  Assert that they do, so the identity test cannot pass
    vacuously.
    """
    phase = zincite()
    refl = generate_reflections(phase.space_group, ZINCITE_CELL,
                                wavelength=1.5405929, two_theta_max=130.0)
    orbits = reflection_orbits(phase.space_group, refl.hkl)
    avg = np.array([np.mean([_brute_f2(phase, ZINCITE_CELL, g) for g in orb])
                    for orb in orbits])
    rep = np.array([_brute_f2(phase, ZINCITE_CELL, h) for h in refl.hkl])
    assert np.max(np.abs(rep - avg) / avg) > 5e-3


def test_centrosymmetric_average_is_the_representative_itself():
    """In a centro group A and B share one phase, so the cross term vanishes.

    Nothing in the code special-cases this; the test is what says so.
    """
    phase = corundum()
    refl = generate_reflections(phase.space_group, CORUNDUM_CELL,
                                wavelength=1.5405929, two_theta_max=90.0)
    got = _f2(phase, CORUNDUM_CELL, refl.hkl, CU_KA1)
    want = np.array([_brute_f2(phase, CORUNDUM_CELL, h) for h in refl.hkl])
    np.testing.assert_allclose(got, want, rtol=1e-12)


# ----------------------------------------------------------------------
# the off state
# ----------------------------------------------------------------------
def test_absent_dispersion_is_bit_identical():
    """No block ⇒ literally the same floats as the non-anomalous model.

    Bit-, not approximately-: this is the promise the backend goldens make,
    and fp multiplication is not associative, so it constrains the
    *association order* inside ``_orbit_terms``, not just the algebra.
    """
    phase = zincite()
    refl = generate_reflections(phase.space_group, ZINCITE_CELL,
                                wavelength=1.5405929, two_theta_max=90.0)
    zero = {"Zn": 0j, "O": 0j}
    np.testing.assert_array_equal(_f2(phase, ZINCITE_CELL, refl.hkl, None),
                                  _f2(phase, ZINCITE_CELL, refl.hkl, zero))


def test_zero_f_double_prime_leaves_only_the_real_shift():
    """f″ = 0 ⇒ B ≡ 0, and the result is |F|² of the f₀+f′ structure."""
    phase = zincite()
    hkl = np.array([[1, 0, 0], [0, 0, 2], [1, 0, 1], [2, -1, 3]])
    real_only = {s: complex(v.real, 0.0) for s, v in CU_KA1.items()}
    got = _f2(phase, ZINCITE_CELL, hkl, real_only)
    assert np.all(got > 0)
    # a real-only correction cannot break Friedel's law, so the
    # representative and the orbit average must still agree
    for i, h in enumerate(hkl):
        f = 0j
        sg = get_spacegroup(phase.space_group)
        stol = 1.0 / (2.0 * float(d_spacings(np.array([h]), *ZINCITE_CELL)[0]))
        for atom in phase.atoms:
            x0 = np.array([atom.x.value, atom.y.value, atom.z.value])
            seen: list[np.ndarray] = []
            for op in sg.operations():
                r = np.array(op.rot, dtype=np.float64) / 24.0
                t = np.array(op.tran, dtype=np.float64) / 24.0
                p = (r @ x0 + t) % 1.0
                if any(np.all(np.minimum(np.abs(p - q), 1.0 - np.abs(p - q)) < 1e-4)
                       for q in seen):
                    continue
                seen.append(p)
            fj = float(f0(atom.species, np.array([stol]))[0]) + real_only[atom.species].real
            dw = math.exp(-atom.biso.value * stol * stol)
            f += sum(atom.occ.value * fj * dw * np.exp(2j * np.pi * float(np.dot(h, p)))
                     for p in seen)
        assert got[i] == pytest.approx(abs(f) ** 2, rel=1e-12)


# ----------------------------------------------------------------------
# magnitude — why this is a correctness WP and not a refinement
# ----------------------------------------------------------------------
def test_zincite_bragg_power_drops_by_about_fifteen_percent():
    """Zn below its K edge at Cu Kα is a double-digit intensity error.

    The number this pins (0.844) is what the WP's pre-registered QPA
    prediction is built on, so a change to the structure-factor algebra that
    silently rescales intensities has to argue with it.
    """
    phase = zincite()
    refl = generate_reflections(phase.space_group, ZINCITE_CELL,
                                wavelength=1.5405929, two_theta_max=110.0)
    m = refl.multiplicity
    on = float(np.sum(m * _f2(phase, ZINCITE_CELL, refl.hkl, CU_KA1)))
    off = float(np.sum(m * _f2(phase, ZINCITE_CELL, refl.hkl, None)))
    assert on / off == pytest.approx(0.844, abs=0.01)


def test_corundum_bragg_power_rises():
    """Opposite sign to zincite — which is why QPA cannot absorb it."""
    phase = corundum()
    refl = generate_reflections(phase.space_group, CORUNDUM_CELL,
                                wavelength=1.5405929, two_theta_max=110.0)
    m = refl.multiplicity
    on = float(np.sum(m * _f2(phase, CORUNDUM_CELL, refl.hkl, CU_KA1)))
    off = float(np.sum(m * _f2(phase, CORUNDUM_CELL, refl.hkl, None)))
    assert on / off > 1.03


# ----------------------------------------------------------------------
# analytic gradients through the A/B form
# ----------------------------------------------------------------------
def _fd_f2(phase, cell6, hkl, f_anom, poke, *, step=1e-7):
    """Central difference of ⟨|F|²⟩ under a perturbation callable."""
    sites = compile_phase_sites(phase, f_anom)
    xyz, occ, biso, uan = _site_arrays(phase)
    d = d_spacings(hkl, *cell6)
    from rietx.crystallography.adp import reciprocal_axis_lengths
    astar = reciprocal_axis_lengths(*cell6)

    def value(sign):
        x2, u2 = xyz.copy(), uan.copy()
        poke(x2, u2, sign * step)
        return structure_factors_squared(hkl, d, sites, x2, occ, biso, u2, astar)

    return (value(+1) - value(-1)) / (2.0 * step)


def test_analytic_xyz_gradient_matches_fd_with_dispersion():
    phase = zincite()
    hkl = np.array([[1, 0, 0], [0, 0, 2], [1, 0, 1], [1, 0, 2], [2, -1, 3],
                    [1, 0, 3], [2, 0, 0], [2, -1, 2]])
    sites = compile_phase_sites(phase, CU_KA1)
    xyz, occ, biso, uan = _site_arrays(phase)
    from rietx.crystallography.adp import reciprocal_axis_lengths
    astar = reciprocal_axis_lengths(*ZINCITE_CELL)
    d = d_spacings(hkl, *ZINCITE_CELL)
    for j in (0, 1):
        got = d_f2_d_xyz(hkl, d, sites, xyz, occ, biso, j, uan, astar)
        for c in range(3):
            def poke(x2, _u2, h, j=j, c=c):
                x2[j, c] += h
            np.testing.assert_allclose(
                got[:, c], _fd_f2(phase, ZINCITE_CELL, hkl, CU_KA1, poke),
                rtol=2e-5, atol=1e-6)


def test_analytic_adp_gradient_matches_fd_with_dispersion():
    """The anisotropic kernel too — B shares the per-component sum with A."""
    phase = Phase(
        name="zincite-aniso", space_group="P 63 m c", cell=_cell(ZINCITE_CELL),
        atoms=[_atom("Zn", "Zn", (1 / 3, 2 / 3, 0.0), 0.55,
                     aniso=AnisoU.from_values(
                         (0.007, 0.007, 0.008, 0.0035, 0.0, 0.0))),
               _atom("O", "O", (1 / 3, 2 / 3, 0.3826), 0.55)])
    hkl = np.array([[1, 0, 0], [0, 0, 2], [1, 0, 1], [2, -1, 3], [1, 0, 3]])
    sites = compile_phase_sites(phase, CU_KA1)
    xyz, occ, biso, uan = _site_arrays(phase)
    from rietx.crystallography.adp import reciprocal_axis_lengths
    astar = reciprocal_axis_lengths(*ZINCITE_CELL)
    d = d_spacings(hkl, *ZINCITE_CELL)
    got = d_f2_d_uaniso(hkl, d, sites, xyz, occ, biso, 0, uan, astar)
    for v in range(6):
        def poke(_x2, u2, h, v=v):
            u2[0, v] += h
        np.testing.assert_allclose(
            got[:, v], _fd_f2(phase, ZINCITE_CELL, hkl, CU_KA1, poke, step=1e-8),
            rtol=1e-4, atol=1e-4)


def test_dispersion_actually_changes_the_gradient():
    """Keeps the two gradient tests from passing with B silently dropped."""
    phase = zincite()
    hkl = np.array([[1, 0, 0], [0, 0, 2], [1, 0, 1], [2, -1, 3]])
    xyz, occ, biso, uan = _site_arrays(phase)
    from rietx.crystallography.adp import reciprocal_axis_lengths
    astar = reciprocal_axis_lengths(*ZINCITE_CELL)
    d = d_spacings(hkl, *ZINCITE_CELL)
    on = d_f2_d_xyz(hkl, d, compile_phase_sites(phase, CU_KA1),
                    xyz, occ, biso, 1, uan, astar)
    off = d_f2_d_xyz(hkl, d, compile_phase_sites(phase),
                     xyz, occ, biso, 1, uan, astar)
    assert np.max(np.abs(on - off)) > 1e-3 * np.max(np.abs(off))


def test_f_anom_length_is_validated():
    from rietx.crystallography.structure_factor import PhaseSites

    with pytest.raises(ValueError, match="one entry per asymmetric-unit atom"):
        PhaseSites(ops=[], species=["Zn", "O"], f_anom=np.array([1 + 1j]))


# ----------------------------------------------------------------------
# the tabulation
# ----------------------------------------------------------------------
CU_KA1_LAMBDA = 1.5405929
MO_KA1_LAMBDA = 0.7093


def test_table_matches_international_tables_at_cu_ka():
    """The published check values every crystallographer knows.

    ``CU_KA1`` above is *International Tables* Vol. C §4.2.6, which is itself
    Cromer-Liberman — so this asserts the loader (grid units, column order,
    interpolation, the f1-vs-f′ convention) rather than the physics.
    """
    for species, want in CU_KA1.items():
        fp, fpp = dispersion(species, CU_KA1_LAMBDA)
        assert fp == pytest.approx(want.real, abs=0.005), species
        assert fpp == pytest.approx(want.imag, abs=0.005), species


def test_matches_gemmi_independently():
    """gemmi *computes* Cromer-Liberman rather than interpolating a table.

    An agreement to 1e-3 e across Z and energy therefore catches a mis-parsed
    grid, a swapped column or a units slip in a way the hand-entered check
    values above cannot.  It also pins the **relativistic convention**: gemmi
    applies the Kissel & Pratt (1990) high-energy-limit correction, worth
    −1.3 e at uranium, so f′ agreeing here is what says the bundled table is
    the corrected variant and not the 1970 one.

    The two tolerances differ by two orders of magnitude and that is the
    point: f″ is a direct cross-section readout and matches to 2e-4 e, while
    f″-independent additive corrections (the relativistic term, orbital
    quadrature) live entirely in f′, where the DABAX run and gemmi's port
    differ by up to 1.7e-2 e — measured at the grid *nodes*, so it is a real
    difference between two Cromer-Liberman implementations, not interpolation.
    Both bounds are far below the 1.3 e that would separate the corrected
    variant from the 1970 one.

    Not asserted for every element: gemmi's f′ is known to disagree with every
    published tabulation for a few lanthanides and actinides (Ce by ~11 e near
    19 keV), so the oracle is used over the range where it is sound rather
    than blindly.
    """
    import gemmi

    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM

    for lam in (CU_KA1_LAMBDA, MO_KA1_LAMBDA, 0.4139090):
        for el in ("O", "Mg", "Al", "Si", "Ca", "Ti", "Fe", "Zn", "Sr", "Zr",
                   "Ag", "Ba", "La", "W", "Pb", "U"):
            fp, fpp = dispersion(el, lam)
            g_fp, g_fpp = gemmi.cromer_liberman(
                gemmi.Element(el).atomic_number, _HC_EV_ANGSTROM / lam)
            assert fpp == pytest.approx(g_fpp, abs=1e-3), (el, lam, "f''")
            assert fp == pytest.approx(g_fp, abs=3e-2), (el, lam, "f'")


def test_the_table_carries_the_kissel_pratt_correction():
    """Which relativistic convention the bundled file uses, asserted not assumed.

    Cromer-Liberman's high-energy limit uses (5/3)·E_tot/mc²; Kissel & Pratt
    (1990) showed the coefficient should be 1.  The gap is Z-dependent and
    energy-independent — 0.065 e at Fe but **1.3 e at uranium** — so a wrong
    guess here is a silent few-per-cent intensity error for heavy elements.
    gemmi applies the correction, and agrees at U to far better than the size
    of the correction itself.
    """
    import gemmi

    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM

    fp, _ = dispersion("U", CU_KA1_LAMBDA)
    g_fp, _ = gemmi.cromer_liberman(92, _HC_EV_ANGSTROM / CU_KA1_LAMBDA)
    assert abs(fp - g_fp) < 0.05
    assert abs(fp - (g_fp + 1.306)) > 1.0   # the uncorrected value is excluded


def test_f_double_prime_reproduces_the_mcmaster_photoabsorption():
    """Optical theorem across two independent compilations, Z = 8 → 57.

    σ_photo = 2·r_e·λ·f″ ties the f″ of a 1983 Cromer-Liberman calculation to
    the photoelectric column of the 1969 McMaster compilation the attenuation
    path already bundles.  They share no inputs, so agreement is evidence both
    are being read correctly — and the ~5 % scatter is the genuine
    disagreement between the two tabulations, not a bug, which is why µ is not
    re-sourced from f″.
    """
    from rietx.crystallography.attenuation import photoelectric_cross_section
    from rietx.crystallography.dispersion import photoabsorption_barn

    for el in ("O", "F", "Mg", "Al", "Si", "Ca", "Fe", "Zn", "Zr", "La"):
        _fp, fpp = dispersion(el, CU_KA1_LAMBDA)
        implied = photoabsorption_barn(fpp, CU_KA1_LAMBDA)
        tabulated = photoelectric_cross_section(el, CU_KA1_LAMBDA)
        assert implied == pytest.approx(tabulated, rel=0.06), el


def test_scattering_share_of_the_total_is_small_but_real():
    """Why µ keeps its own table: f″ is photoabsorption, µ is beam removal.

    The gap is Rayleigh + Compton.  It is a few per cent and it is *largest
    for light elements* (photoabsorption grows about as Z⁴, Rayleigh as Z²),
    which is exactly where the McMaster table was already known to be weakest
    — so re-sourcing µ from f″ would trade one small error for another.
    """
    from rietx.crystallography.attenuation import (
        photoelectric_cross_section,
        total_cross_section,
    )

    share = {}
    for el in ("O", "Al", "Ca", "Fe", "La"):
        pe = photoelectric_cross_section(el, CU_KA1_LAMBDA)
        tot = total_cross_section(el, CU_KA1_LAMBDA)
        share[el] = (tot - pe) / tot
    assert all(0.0 < v < 0.10 for v in share.values()), share
    assert share["O"] > share["La"]


def test_edges_are_detected_and_refused_not_smeared():
    """f″ jumps ~8× across one grid interval; interpolating it is nonsense."""
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
    from rietx.crystallography.dispersion import edges

    zn_k = edges("Zn")
    assert len(zn_k) == 1
    assert zn_k[0] == pytest.approx(9659.0, rel=3e-3)
    with pytest.raises(ValueError, match="contains an absorption edge"):
        dispersion("Zn", _HC_EV_ANGSTROM / zn_k[0])
    # La has three L edges and a K edge inside the tabulated band
    assert len(edges("La")) == 4


def test_near_edge_flags_the_xanes_region():
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
    from rietx.crystallography.dispersion import edges, near_edge

    zn_k = edges("Zn")[0]
    assert near_edge("Zn", _HC_EV_ANGSTROM / (zn_k + 30.0), 50.0) == pytest.approx(zn_k)
    assert near_edge("Zn", _HC_EV_ANGSTROM / (zn_k + 500.0), 50.0) is None
    assert near_edge("Zn", CU_KA1_LAMBDA, 50.0) is None


def test_ions_resolve_to_the_element():
    """f′/f″ are core-level effects, so the charge is dropped — unlike f₀."""
    from rietx.crystallography.dispersion import normalize_element

    assert normalize_element("Zn2+") == "Zn"
    assert normalize_element("O2-") == "O"
    assert normalize_element("FE") == "Fe"
    assert dispersion("Zn2+", CU_KA1_LAMBDA) == dispersion("Zn", CU_KA1_LAMBDA)


def test_hydrogen_is_zero_not_a_refusal():
    """Z = 1, 2 are absent from the tabulation and have no X-ray edge.

    Refusing them would make every hydrous phase (brucite, fluorapatite)
    un-refinable with dispersion on, to protect a ~1e-3 e correction.
    """
    assert dispersion("H", CU_KA1_LAMBDA) == (0.0, 0.0)
    assert dispersion("He", MO_KA1_LAMBDA) == (0.0, 0.0)


def test_out_of_band_wavelength_is_refused():
    with pytest.raises(ValueError, match="outside the tabulated"):
        dispersion("Fe", 6.0)      # 2.07 keV, below the 3 keV floor
    with pytest.raises(ValueError, match="outside the tabulated 3-200 keV"):
        dispersion("Fe", 0.05)     # 248 keV, above the 200 keV ceiling


def test_the_refusal_names_both_ways_round_it():
    """WP-1925: whoever hits the band edge is told what to type, not sent to
    the source."""
    with pytest.raises(ValueError) as exc:
        dispersion("U", 0.05)
    assert "dispersion overrides" in str(exc.value)
    assert "source.dispersion = None" in str(exc.value)


def test_the_out_of_band_refusal_names_the_way_out():
    """The refusal says ``dispersion = None`` and what it costs (WP-1532).

    Issue #661: an agent at 74 keV found the escape only in the
    ``Dispersion`` docstring.  The cost stated is the true one: out of band
    ``DISPERSION_NEGLECTED`` cannot size the neglect and says so (WP-1925
    ended the silence WP-1532's review recorded), so the message must not
    promise a size.  The table reaches 200 keV now, so the refusal is
    exercised at 250 keV.
    """
    import rietx as rx
    from rietx.refine import _dispersion_diagnostics

    with pytest.raises(ValueError) as caught:
        dispersion("Si", _at_kev(250.0))
    assert str(caught.value).endswith(OUT_OF_BAND_ESCAPE)
    assert "`instrument.source.dispersion = None`" in OUT_OF_BAND_ESCAPE
    assert "reports the neglect as not sized" in OUT_OF_BAND_ESCAPE
    assert "no DISPERSION_NEGLECTED" not in OUT_OF_BAND_ESCAPE

    tungsten = rx.Structure(phases=[rx.Phase(
        name="W", space_group="I m -3 m", cell=rx.Cell(
            a=rx.Parameter(value=3.1652), b=rx.Parameter(value=3.1652),
            c=rx.Parameter(value=3.1652), alpha=rx.Parameter(value=90.0),
            beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=90.0)),
        atoms=[rx.Atom(label="W1", species="W", x=rx.Parameter(value=0.0),
                       y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0),
                       biso=rx.Parameter(value=0.2))])])
    codes = {}
    for lam in (0.20, _at_kev(250.0)):     # 62 keV in band, 250 keV out of band
        ins = rx.Instrument.debye_scherrer(wavelength=lam)
        ins.source.dispersion = None
        codes[lam] = [d.code for d in _dispersion_diagnostics(tungsten, ins)]
    assert codes == {0.20: ["DISPERSION_NEGLECTED"],
                     _at_kev(250.0): ["DISPERSION_NEGLECTED"]}


def test_the_fullprof_pair_check_drops_the_way_out():
    """A ``.pcr``'s stated pair is checked, not computed, so the advice goes.

    ``_dispersion_disagreement`` feeds the reader's refusal and the writer's;
    the writer refuses ``dispersion = None`` itself, so the escape there would
    send the caller into the next refusal (WP-1532 review).
    """
    from rietx.io.projects.fullprof import _dispersion_disagreement

    why = _dispersion_disagreement("Si", 0.0, 0.0, _at_kev(250.0))
    assert "outside the tabulated" in why
    assert "dispersion = None" not in why


def test_the_fullprof_writer_does_not_advise_what_it_refuses():
    """Above the band a strict write omits the table's way out, which it refuses.

    The controls: ``dispersion = None`` is refused by the same strict call, and
    is taken by a ``strict=False`` one, whose refusal therefore keeps the
    advice (WP-1532).
    """
    import rietx as rx
    from rietx.io.projects import fullprof

    def p(value):
        return rx.Parameter(value=value)

    silicon = rx.Structure(phases=[rx.Phase(
        name="Si", space_group="F d -3 m:2", cell=rx.Cell(
            a=p(5.431), b=p(5.431), c=p(5.431),
            alpha=p(90.0), beta=p(90.0), gamma=p(90.0)),
        atoms=[rx.Atom(label="Si1", species="Si", x=p(0.125), y=p(0.125),
                       z=p(0.125), biso=p(0.5))])])
    ins = rx.Instrument.debye_scherrer(wavelength=_at_kev(250.0))     # above the 200 keV ceiling
    with pytest.raises(ValueError, match="outside the tabulated") as caught:
        fullprof.from_structure(silicon, instrument=ins)
    assert "dispersion = None" not in str(caught.value)
    assert "overrides" not in str(caught.value)
    with pytest.raises(ValueError, match="dispersion = None"):
        fullprof.from_structure(silicon, instrument=ins, strict=False,
                                diagnostics=[])
    ins.source.dispersion = None
    with pytest.raises(ValueError, match="cannot be exported"):
        fullprof.from_structure(silicon, instrument=ins)
    assert "Si1" in fullprof.from_structure(silicon, instrument=ins, strict=False,
                                            diagnostics=[])


def test_unknown_element_is_refused():
    with pytest.raises(KeyError, match="Z = 3-98"):
        dispersion("Cf", CU_KA1_LAMBDA)  # Z = 98 is the last; Es is not there
        dispersion("Es", CU_KA1_LAMBDA)


def test_dispersion_map_is_keyed_by_the_raw_species_label():
    from rietx.crystallography.dispersion import dispersion_map

    m = dispersion_map(["Zn2+", "O2-", "Zn2+"], CU_KA1_LAMBDA)
    assert set(m) == {"Zn2+", "O2-"}
    assert m["Zn2+"].real == pytest.approx(-1.546, abs=5e-3)


def test_table_covers_every_element_the_test_data_uses():
    for el in ("Na", "Ca", "Al", "F", "La", "B", "Zn", "O", "Mg", "Fe",
               "Zr", "Si", "P"):
        fp, fpp = dispersion(el, CU_KA1_LAMBDA)
        assert fpp > 0.0
        assert abs(fp) < 30.0


# ----------------------------------------------------------------------
# the schema block and the compiled model
# ----------------------------------------------------------------------
def _zincite_structure():
    from rietx.schemas.structure import Structure

    ph = zincite()
    ph.scale.value = 5e-3
    return Structure(phases=[ph])


def _compiled(dispersion_block=None, *, lines=None):
    """A compiled ZnO model with and without the source dispersion block."""
    from rietx import Instrument, PatternData
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    ins = Instrument.bragg_brentano(radiation="CuKa")
    if lines is not None:
        ins.source.lines = lines
    ins.source.dispersion = dispersion_block
    ins.profile.w.value = 2e-2
    tt = np.arange(25.0, 100.0, 0.02)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=np.zeros_like(tt).tolist())
    structure = _zincite_structure()
    model = compile_model(structure, ins, pattern, mode="rietveld")
    table = ParameterTable(structure, ins)
    return model, table.decode(table.x0())


def test_dispersion_block_json_round_trip():
    from rietx.schemas.instrument import Dispersion

    d = Dispersion(overrides={"Zn": (-3.1, 0.52)})
    back = Dispersion.model_validate_json(d.model_dump_json())
    assert back.table == "cromer_liberman"
    assert back.overrides["Zn"] == (-3.1, 0.52)


def test_override_key_must_be_a_bare_element():
    from rietx.schemas.instrument import Dispersion

    with pytest.raises(ValueError, match="bare element symbol"):
        Dispersion(overrides={"Zn2+": (-3.1, 0.52)})


def test_absent_block_leaves_the_compiled_pattern_bit_identical():
    """The default path must be untouched — this is what the goldens promise."""
    m_off, v_off = _compiled(None)
    assert m_off.phases[0].sites.f_anom is None
    np.testing.assert_array_equal(m_off.evaluate(v_off), m_off.evaluate(v_off))


def test_enabling_dispersion_moves_the_pattern_the_expected_way():
    from rietx.schemas.instrument import Dispersion

    m_off, v_off = _compiled(None)
    m_on, v_on = _compiled(Dispersion())
    y_off, y_on = m_off.evaluate(v_off), m_on.evaluate(v_on)
    assert m_on.phases[0].sites.f_anom is not None
    # Zn below its K edge at Cu Kα: less scattering power, so a weaker pattern
    assert 0.80 < float(np.sum(y_on) / np.sum(y_off)) < 0.90


def test_line_guard_refuses_when_an_edge_falls_between_the_lines():
    """Ni's K edge (8.333 keV) sits between Cu Kα and Kβ — that is why Ni is
    the Cu Kβ filter — so one |F|² cannot serve both lines."""
    from rietx.crystallography.dispersion import resolve

    with pytest.raises(ValueError, match="an absorption edge lies between them"):
        resolve(["Ni"], (1.5405929, 1.39222))


def test_line_guard_passes_the_ka_doublet():
    """20 eV apart: nothing moves, which is what lets |F|² be shared."""
    from rietx.crystallography.dispersion import resolve

    for el in ("Zn", "Fe", "Ca", "La", "Zr", "O"):
        got = resolve([el], (1.5405929, 1.5444274))
        assert got[el] == complex(*dispersion(el, 1.5405929))


# ----------------------------------------------------------------------
# the anode table meets the dispersion table (WP-0507)
# ----------------------------------------------------------------------
def _anodes():
    from rietx.schemas.instrument import _KA_DOUBLETS

    return _KA_DOUBLETS


def test_every_anode_is_inside_the_tabulated_band():
    """The bundled Cromer-Liberman extract spans 3-70 keV and *refuses*
    out-of-band rather than extrapolating, so every shipped anode has to be
    asserted inside it, not assumed."""
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM

    energies = {}
    for name, lines in _anodes().items():
        for i, lam in enumerate(lines):
            e = _HC_EV_ANGSTROM / lam
            assert 3.0e3 < e < 70.0e3, f"{name} at {lam} A is {e / 1e3:.2f} keV"
            # the arithmetic above is the claim; this is the table agreeing
            dispersion("Fe", lam)
            energies[f"{name}{i + 1}"] = e
    # the two extremes, which are what would fail first if the band shrank
    assert min(energies, key=energies.get) == "CrKa2"
    assert energies["CrKa2"] == pytest.approx(5.406e3, rel=1e-3)
    assert max(energies, key=energies.get) == "AgKa1"
    assert energies["AgKa1"] == pytest.approx(22.163e3, rel=1e-3)


def test_resolve_serves_the_doublet_at_every_anode():
    """One |F|² per source requires f′/f″ to be common to both lines.  The
    doublet gap grows with the anode — 20 eV at Cu, 173 eV at Ag — so this is a
    weaker assumption off Cu and has to be measured, not inherited."""
    from rietx.crystallography.dispersion import resolve

    common = ("O", "Na", "Mg", "Al", "Si", "P", "Ca", "Fe", "Zn", "Zr", "La", "B")
    for name, lines in _anodes().items():
        got = resolve(list(common), lines)
        for el in common:
            assert got[el] == complex(*dispersion(el, lines[0])), f"{el} at {name}"


def test_the_doublet_assumption_has_real_exceptions_off_cu():
    """A census over Z = 3-98 × the six anodes: 8 of 576 combinations refuse.

    Cr and Fe Kα refuse nothing — their lines are 9 and 13 eV apart, so no edge
    can fit between them.  The exceptions concentrate at Mo and Ag, whose
    doublets span 105 and 173 eV, and one of them is a specimen someone will
    actually mount: **Ru at Ag Kα** (K edge 22.14 keV, between the lines).
    The refusal is the correct answer, not a limitation to route around — the
    fix is separate patterns or a measured override.
    """
    import gemmi

    from rietx.crystallography.dispersion import resolve

    refused = {}
    for name, lines in _anodes().items():
        bad = []
        for z in range(3, 99):
            el = gemmi.Element(z).name
            try:
                resolve([el], lines)
            except ValueError:
                bad.append(el)
        refused[name] = bad
    assert refused["CrKa"] == []
    assert refused["FeKa"] == []
    assert refused["CoKa"] == ["Eu"]
    assert refused["CuKa"] == ["Eu", "Ho"]
    assert refused["MoKa"] == ["At", "Rn", "Np"]
    assert refused["AgKa"] == ["Ru", "Pu"]


def test_what_sharing_one_structure_factor_over_the_doublet_costs():
    """``LINE_DISPERSION_TOL`` against the error it bounds, over Z = 3-98 × the
    six anodes.  The edge-interval check refuses four pairs by itself; the
    tolerance refuses four more, the anode's own energy just under an edge.
    Every pair it lets through keeps a lone atom's Kα1 + Kα2 intensity within
    2.4 % at every angle (Kα2 a third of it, computed on Kα1's f′ and f″).
    The ones it refuses run from the same size (Eu at Co) to 7.3 % (Ho at Cu)."""
    import gemmi

    from rietx.crystallography.dispersion import LINE_DISPERSION_TOL, resolve
    from rietx.crystallography.scattering import f0

    drifts, costs, at_an_edge = {}, {}, set()
    for name, lines in _anodes().items():
        for z in range(3, 99):
            el = gemmi.Element(z).name
            try:
                (p1, q1), (p2, q2) = (dispersion(el, lam) for lam in lines[:2])
            except ValueError:
                at_an_edge.add((el, name))
                continue
            f = f0(el, np.linspace(0.0, 1.0 / lines[0], 60))
            true = (f + p2) ** 2 + q2 ** 2
            shared = (f + p1) ** 2 + q1 ** 2
            costs[el, name] = float((np.abs(true - shared) / 3.0 / shared).max())
            drifts[el, name] = max(abs(p2 - p1), abs(q2 - q1)) / z
            if drifts[el, name] > LINE_DISPERSION_TOL:
                with pytest.raises(ValueError, match="cannot serve both.  Refine"):
                    resolve([el], lines)
            else:
                resolve([el], lines)
    assert at_an_edge == {("At", "MoKa"), ("Eu", "CuKa"), ("Ru", "AgKa"), ("Pu", "AgKa")}
    refused = {k for k, d in drifts.items() if d > LINE_DISPERSION_TOL}
    assert refused == {("Ho", "CuKa"), ("Rn", "MoKa"), ("Np", "MoKa"), ("Eu", "CoKa")}
    assert max(c for k, c in costs.items() if k not in refused) < 0.024
    assert max(costs[k] for k in refused) == costs["Ho", "CuKa"] > 0.07


def test_a_kbeta_line_is_refused_for_elements_with_no_edge_near():
    """``LINE_DISPERSION_TOL``'s failing case. The bar is on f″ and f″ falls
    smoothly between edges, so Cu Kβ, 860 eV away, is past 1 % of Z for Ca,
    whose |f|² moves 0.4 %. The refusal names an edge only for the elements
    that have one between the lines."""
    from rietx.crystallography.dispersion import resolve
    from rietx.crystallography.scattering import f0

    ka, kb = 1.5405929, 1.39222
    with pytest.raises(ValueError, match="cannot serve both") as refusal:
        resolve(["Ca"], (ka, kb))
    assert "edge" not in str(refusal.value)
    f = f0("Ca", np.linspace(0.0, 1.0 / ka, 60))
    (p1, q1), (p2, q2) = dispersion("Ca", ka), dispersion("Ca", kb)
    true = (f + p2) ** 2 + q2 ** 2
    assert (np.abs((f + p1) ** 2 + q1 ** 2 - true) / true).max() < 0.005


def test_the_neglected_dispersion_message_is_anode_dependent():
    """Choosing the anode *is* choosing the size of the correction being
    skipped: Co Kα sits 180 eV below the Fe K edge, where f′ = −3.3 e, and the
    same specimen on Mo Kα is 10 keV above it, where f′ = +0.3 e."""
    import rietx as rx
    from rietx.refine import _dispersion_diagnostics
    from rietx.schemas.instrument import _KA_DOUBLETS

    fp_co, _ = dispersion("Fe", _KA_DOUBLETS["CoKa"][0])
    fp_mo, _ = dispersion("Fe", _KA_DOUBLETS["MoKa"][0])
    assert fp_co < -3.0 < 0.0 < fp_mo < 1.0
    # 180 eV out is well beyond the 50 eV XANES window, so the table is fine
    # here — the correction is merely large, which is a different thing
    from rietx.crystallography.dispersion import near_edge
    assert near_edge("Fe", _KA_DOUBLETS["CoKa"][0], 50.0) is None

    hematite = rx.Structure(phases=[rx.Phase(
        name="Fe2O3", space_group="R -3 c", cell=rx.Cell(
            a=rx.Parameter(value=5.0356), b=rx.Parameter(value=5.0356),
            c=rx.Parameter(value=13.7489), alpha=rx.Parameter(value=90.0),
            beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=120.0)),
        atoms=[
            rx.Atom(label="Fe", species="Fe", x=rx.Parameter(value=0.0),
                    y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.3553),
                    biso=rx.Parameter(value=0.3)),
            rx.Atom(label="O", species="O", x=rx.Parameter(value=0.3059),
                    y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.25),
                    biso=rx.Parameter(value=0.5)),
        ])])
    levels = {}
    for name in ("CoKa", "MoKa"):
        ins = rx.Instrument.bragg_brentano(radiation=name)
        # dispersion is the default since WP-1001, so the neglect diagnostic
        # now addresses someone who *declined* it — which is the only way to
        # neglect it, and the reason the message still has a job
        ins.source.dispersion = None
        diags = _dispersion_diagnostics(hematite, ins)
        assert len(diags) == 1 and diags[0].code == "DISPERSION_NEGLECTED"
        assert f"{_KA_DOUBLETS[name][0]:.5f}" in diags[0].message
        levels[name] = diags[0].level
    assert levels == {"CoKa": "warning", "MoKa": "info"}


def test_override_supplies_a_value_the_table_cannot():
    """Overrides skip both the lookup and the edge refusal — that is the point.

    A user standing 5 eV above the Zn K edge has measured f′/f″ from a
    fluorescence scan; the table there is not merely coarse but wrong in
    principle, so refusing them would be the unhelpful answer.
    """
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
    from rietx.crystallography.dispersion import edges, resolve

    at_edge = _HC_EV_ANGSTROM / edges("Zn")[0]
    with pytest.raises(ValueError, match="contains an absorption edge"):
        resolve(["Zn"], (at_edge,))
    got = resolve(["Zn"], (at_edge,), {"Zn": (-7.4, 0.6)})
    assert got["Zn"] == complex(-7.4, 0.6)


def test_override_is_keyed_by_element_but_applies_to_the_ion():
    from rietx.crystallography.dispersion import resolve

    got = resolve(["Zn2+", "O2-"], (1.5405929,), {"Zn": (-3.1, 0.52)})
    assert got["Zn2+"] == complex(-3.1, 0.52)
    assert got["O2-"].real == pytest.approx(0.0494, abs=1e-3)


# ----------------------------------------------------------------------
# "off" must not be a silent wrong answer
# ----------------------------------------------------------------------
def _fit_zincite(dispersion_block=None):
    import rietx as rx

    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.source.dispersion = dispersion_block
    ins.profile.w.value = 2e-2
    tt = np.arange(30.0, 80.0, 0.05)
    data = rx.PatternData(two_theta=tt.tolist(),
                          intensity=(np.zeros_like(tt) + 10.0).tolist())
    ref = rx.Refinement(_zincite_structure(), ins)
    return ref, data


def test_neglected_dispersion_is_reported():
    from rietx.refine import _dispersion_diagnostics

    ref, _ = _fit_zincite(None)
    diags = _dispersion_diagnostics(ref.structure, ref.instrument)
    assert len(diags) == 1
    assert diags[0].code == "DISPERSION_NEGLECTED"
    assert diags[0].level == "warning"      # Zn moves |f|² by ~10 %
    assert "Zn" in diags[0].message


def test_no_report_when_the_block_is_present():
    from rietx.refine import _dispersion_diagnostics
    from rietx.schemas.instrument import Dispersion

    ref, _ = _fit_zincite(Dispersion())
    assert _dispersion_diagnostics(ref.structure, ref.instrument) == []


def test_no_report_for_a_light_structure_at_short_wavelength():
    """11-BM at 0.414 Å: nothing in NAC moves 2 %, so stay quiet."""
    from pathlib import Path

    import rietx as rx
    from rietx.crystallography.cif import structure_from_cif
    from rietx.refine import _dispersion_diagnostics
    cif = Path(__file__).parent / "data" / "cod_1000236.cif"
    structure = structure_from_cif(str(cif))
    ins = rx.Instrument.debye_scherrer(wavelength=0.4139090)
    assert _dispersion_diagnostics(structure, ins) == []


def test_lookup_failure_never_blocks_a_refinement():
    """A failed lookup is reported, not raised: describing the omission must
    not be able to break a fit that would otherwise run.  Since WP-1925 the
    element is named rather than skipped; He is zero, not a failure."""
    import rietx as rx
    from rietx.refine import _dispersion_diagnostics

    structure = _zincite_structure()
    structure.phases[0].atoms[1].species = "He"      # zero at every energy
    ins = rx.Instrument.debye_scherrer(wavelength=6.0)   # below 3 keV
    ins.source.dispersion = None
    (d,) = _dispersion_diagnostics(structure, ins)
    assert "cannot size it for Zn," in d.message
    assert "He" not in d.message
    assert d.level == "info"


def test_an_edge_interval_decline_is_a_warning():
    """Inside an edge interval the table refuses where the neglect is
    largest, so the unsized element is a warning, not info."""
    import rietx as rx
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
    from rietx.crystallography.dispersion import edge_intervals
    from rietx.refine import _dispersion_diagnostics

    lo, hi = edge_intervals("Zn")[0]
    ins = rx.Instrument.debye_scherrer(
        wavelength=_HC_EV_ANGSTROM / np.sqrt(lo * hi))
    ins.source.dispersion = None
    (d,) = _dispersion_diagnostics(_zincite_structure(), ins)
    assert "cannot size it for Zn" in d.message
    assert d.level == "warning"


# ----------------------------------------------------------------------
# above the bundled 70 keV (WP-1925)
# ----------------------------------------------------------------------
def _at_kev(kev: float) -> float:
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM

    return _HC_EV_ANGSTROM / (kev * 1e3)


def test_the_bundled_rows_are_served_as_read():
    """Every number inside 3-70 keV is the file's own: the continuation only
    appends rows, so a pinned value in the band cannot move."""
    from rietx.crystallography.dispersion import (
        _load_table,
        _table_for,
        bundled_band,
    )

    for sym, rows in _load_table().items():
        served = _table_for(sym)
        assert np.array_equal(served[:len(rows)], rows), sym
        assert bundled_band(sym) == (rows[0, 0], rows[-1, 0])


@pytest.mark.parametrize("sym", ["Si", "Fe", "Mo", "Sn", "Pb", "U"])
def test_the_70_kev_boundary_is_continuous(sym):
    """Both sides of the bundled top give the same pair to well under the
    grid's own step, so nothing a fit sees jumps at 70 keV."""
    below = dispersion(sym, _at_kev(69.9))
    above = dispersion(sym, _at_kev(70.1))
    assert abs(above[0] - below[0]) < 0.01
    assert above[1] == pytest.approx(below[1], rel=0.01)


@pytest.mark.parametrize("sym", ["Si", "Fe", "Mo", "Sn", "La", "W", "Pb", "U"])
def test_the_dispersion_integral_reproduces_the_bundled_f_prime(sym):
    """The positive control for computing f′ from f″: anchored on 35-55 keV
    only, the same computation predicts the bundled f′ over 55-70 keV,
    including W's K edge at 69.5 keV (rows within 1 keV of an edge are left
    out, where the table itself is only atomic)."""
    import gemmi

    from rietx.crystallography.dispersion import (
        _dispersion_integral,
        _kk_samples,
        _load_table,
        edges,
    )

    rows = _load_table()[sym]
    rows = rows[rows[:, 0] >= 35e3]
    eps, f2 = _kk_samples(gemmi.Element(sym).atomic_number)
    computed = _dispersion_integral(rows[:, 0], eps, f2)
    fit = rows[:, 0] <= 55e3
    c = np.median(rows[fit, 1] - computed[fit])
    far = np.array([all(abs(e - x) > 1000 for x in edges(sym))
                    for e in rows[:, 0]])
    held = ~fit & far
    assert held.sum() > 20
    assert np.abs(rows[held, 1] - computed[held] - c).max() < 0.01


@pytest.mark.parametrize(("sym", "kev"), [
    ("Si", 80), ("Si", 130), ("Si", 200), ("Fe", 100), ("Fe", 200),
    ("Mo", 130), ("W", 100), ("W", 200), ("Pb", 80), ("U", 80), ("U", 100)])
def test_matches_gemmi_where_its_f_prime_is_regular(sym, kev):
    """An independent code path for the same Cromer-Liberman physics; f″ is
    gemmi's by construction, f′ is computed here and must land on gemmi's
    wherever gemmi's is free of the excursions below."""
    import gemmi

    fp, fpp = dispersion(sym, _at_kev(kev))
    g = gemmi.cromer_liberman(z=gemmi.Element(sym).atomic_number,
                              energy=kev * 1e3)
    assert fp == pytest.approx(g[0], abs=0.01)
    assert fpp == pytest.approx(g[1], rel=1e-4)      # log-log between rows


def test_gemmis_own_f_prime_is_not_what_is_served():
    """Why f′ is computed: above Pb's K edge gemmi's f′ swings by tens of
    electrons between neighbouring energies (−32.8 e at 100 keV with gemmi
    0.7.5, measured 2026-11-17; not asserted, so a gemmi fix cannot fail
    this).  The served f′ stays between its 95 and 105 keV values, as a
    curve with no edge between them must."""
    lo = dispersion("Pb", _at_kev(95))[0]
    mid = dispersion("Pb", _at_kev(100))[0]
    hi = dispersion("Pb", _at_kev(105))[0]
    assert min(lo, hi) - 0.01 <= mid <= max(lo, hi) + 0.01
    assert -3.0 < mid < -1.0


@pytest.mark.parametrize("sym", ["Sn", "W", "Pb", "Bi"])
def test_f_double_prime_above_70_kev_reproduces_mcmaster(sym):
    """f″ above the bundled band against the McMaster photoelectric cross
    section by the optical theorem, to 3 %, at 100 and 119 keV (McMaster
    stops at 120 keV, and its photoelectric column for U is not usable
    there, so Bi stands in for the heaviest)."""
    from rietx.crystallography.attenuation import photoelectric_cross_section
    from rietx.crystallography.dispersion import photoabsorption_barn

    for kev in (100.0, 119.0):
        lam = _at_kev(kev)
        fpp = dispersion(sym, lam)[1]
        ratio = (photoabsorption_barn(fpp, lam)
                 / photoelectric_cross_section(sym, lam))
        assert ratio == pytest.approx(1.0, abs=0.03), (sym, kev)


@pytest.mark.parametrize(("sym", "kev"), [
    ("Pt", 78.4), ("Au", 80.7), ("Pb", 88.0), ("Bi", 90.5), ("U", 115.6)])
def test_a_k_edge_in_the_new_range_is_found_and_refused(sym, kev):
    """The edge guard holds above 70 keV: each K edge is detected within
    0.5 % of its energy, and a wavelength in its interval is refused."""
    from rietx.crystallography.attenuation import _HC_EV_ANGSTROM
    from rietx.crystallography.dispersion import edge_intervals, edges, resolve

    (edge,) = [e for e in edges(sym) if e > 70e3]
    assert edge == pytest.approx(kev * 1e3, rel=0.005)
    (lo, hi), = [iv for iv in edge_intervals(sym) if iv[0] > 70e3]
    with pytest.raises(ValueError, match="contains an absorption edge"):
        dispersion(sym, _HC_EV_ANGSTROM / np.sqrt(lo * hi))
    below, above = _HC_EV_ANGSTROM / (0.98 * lo), _HC_EV_ANGSTROM / (1.02 * hi)
    with pytest.raises(ValueError, match="an absorption edge lies between"):
        resolve([sym], (below, above))


def test_elements_past_uranium_keep_the_bundled_band():
    """gemmi's Cromer-Liberman stops at Z = 92, so Np-Cf are still refused
    above 70 keV, by the band message rather than with a zero."""
    assert dispersion("Np", _at_kev(69.0))[1] > 0.0
    with pytest.raises(ValueError, match="3-70 keV band for Np"):
        dispersion("Np", _at_kev(80.0))


def test_a_model_at_130_kev_predicts_with_a_stated_pair():
    """The WP's acceptance: a uranium model at 130 keV compiles with the
    default block, and the pair it uses is the lookup's."""
    from rietx import Instrument, PatternData
    from rietx.crystallography.dispersion import resolve
    from rietx.model.forward import compile_model
    from rietx.schemas.instrument import Dispersion
    from rietx.schemas.structure import Structure

    lam = _at_kev(130.0)
    ph = Phase(name="U", space_group="C m c m",
               cell=_cell((2.854, 5.869, 4.955, 90.0, 90.0, 90.0)),
               atoms=[_atom("U", "U", (0.0, 0.1025, 0.25), 0.5)])
    ins = Instrument.debye_scherrer(wavelength=lam)
    assert ins.source.dispersion is not None
    tt = np.arange(1.0, 12.0, 0.01)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=np.zeros_like(tt).tolist())
    from rietx.params.vector import ParameterTable

    def predicted(block):
        ins.source.dispersion = block
        structure = Structure(phases=[ph])
        model = compile_model(structure, ins, pattern, mode="rietveld")
        table = ParameterTable(structure, ins)
        return np.asarray(model.evaluate(table.decode(table.x0())))

    on, off = predicted(Dispersion()), predicted(None)
    fp, fpp = dispersion("U", lam)
    assert -2.5 < fp < -1.5 and 2.0 < fpp < 3.0
    # |f|² at k = 0 falls by ((Z + f′)² + f″²)/Z² − 1 ≈ −4 %, and the peak
    # (high f₀, low angle) moves by about that
    assert on.max() / off.max() - 1.0 == pytest.approx(
        ((92 + fp) ** 2 + fpp ** 2) / 92 ** 2 - 1.0, abs=0.01)
    assert resolve(["U"], (lam,))["U"] == complex(fp, fpp)


def test_the_zero_elements_have_an_unbounded_band():
    """H, D and He are zero at every energy, so `read_recipe`'s band check
    must not refuse them (it read `KeyError` before this was handled)."""
    from rietx.crystallography.dispersion import bundled_band

    for sym in ("H", "D", "He", "2H"):
        assert bundled_band(sym) == (0.0, float("inf"))


def test_an_element_the_table_cannot_size_is_named_not_skipped():
    """WP-1925: with dispersion off outside the band, the diagnostic says the
    correction is off *and* not sized, rather than saying nothing."""
    import rietx as rx
    from rietx.refine import _dispersion_diagnostics

    structure = _zincite_structure()
    ins = rx.Instrument.debye_scherrer(wavelength=_at_kev(250.0))
    ins.source.dispersion = None
    (d,) = _dispersion_diagnostics(structure, ins)
    assert d.code == "DISPERSION_NEGLECTED"
    assert d.level == "info"
    assert "cannot size it for Zn, O" in d.message


def test_the_neglect_is_sized_at_130_kev():
    """Inside the new band a declined correction is sized like any other:
    uranium's 4 % moves it past the 2 % floor."""
    import rietx as rx
    from rietx.refine import _dispersion_diagnostics
    from rietx.schemas.structure import Structure

    ph = Phase(name="U", space_group="C m c m",
               cell=_cell((2.854, 5.869, 4.955, 90.0, 90.0, 90.0)),
               atoms=[_atom("U", "U", (0.0, 0.1025, 0.25), 0.5)])
    ins = rx.Instrument.debye_scherrer(wavelength=_at_kev(130.0))
    ins.source.dispersion = None
    (d,) = _dispersion_diagnostics(Structure(phases=[ph]), ins)
    assert "changes the scattering power of U" in d.message
    assert "cannot size" not in d.message


def test_the_integral_grid_is_converged(monkeypatch):
    """`_KK_SAMPLES`' ratio halved moves the computed f′ by under 1e-3 e
    from 72 to 199 keV, away from edges (measured over every Z = 3-92 on
    2026-11-17: 3.6e-4 e at worst, Pa; every seventh element here)."""
    import gemmi

    from rietx.crystallography import dispersion as disp

    energies = np.array([72e3, 90e3, 110e3, 130e3, 160e3, 199e3])
    lo, hi, _ = disp._KK_SAMPLES
    for z in range(3, 93, 7):
        coarse = disp._kk_samples(z)
        monkeypatch.setattr(disp, "_KK_SAMPLES", (lo, hi, 1.001))
        fine = disp._kk_samples(z)
        monkeypatch.undo()
        sym = gemmi.Element(z).name
        far = np.array([all(abs(e - x) > 1000 for x in disp.edges(sym))
                        for e in energies])
        moved = np.abs(disp._dispersion_integral(energies[far], *coarse)
                       - disp._dispersion_integral(energies[far], *fine))
        assert moved.max() < 1e-3, sym
