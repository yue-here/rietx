"""The transcription of Hill (1992) Tables 7, 8 and 9 checks itself (WP-1943).

``tests/data/hill1992_pbso4_round_robin.json`` carries the IUCr CPD round
robin's published reference values — the participants' range, weighted mean and
σ_ext for every PbSO₄ parameter — which ``test_acceptance_pbso4_round_robin.py``
asserts a fit against.  A wrong digit there would move a gate without anyone
seeing it, so the transcription is held to relations **the paper itself states**,
each with a planted error showing the check can fail
(memory ``controls-need-a-positive-arm``; the digitisation protocol's § 3):

1. **Every weighted mean lies inside its own range** (Table 7, both arms;
   Table 9's neutron rows).  A mean outside the span of the values it averages
   is a misread digit or a shifted row.
2. **Table 7's parenthesised esd is Table 8's σ_ext rounded to the mean's last
   printed digit.**  Table 8 prints σ_ext to two or three figures on its own
   scale (×10⁶ Å for the cell, ×10⁶ for Pb, ×10⁵ for S and O, ×10³ Å² for B);
   Table 7 prints the same number as an esd in the mean's last place.  Two
   tables, one quantity, so a slip in either shows.
3. **ℜ = (σ_ext/σ_int)²** (Hill eqs 2-4, pp. 601-603), within what Table 8's
   rounding allows: both σ columns are printed as integers, ±0.5 of their unit.
4. **The row counts are the page's**: 19 rows in Table 7 (a, b, c, eleven
   coordinates, five B), 22 in Table 9.

An independent lineage for the round robin's own numbers does not exist, so (5)
bounds the transcription against GSAS-II's own converged fit of the same two
patterns, ``tests/data/gsas2_pbso4.gpx``: it cannot prove a value, but it catches
a decimal slip or a swapped row, which is the error shape a scan produces.

**Table 9's β convention** (WP-2325).  Hill defines no exponent, and his caption
prints Å² for a dimensionless quantity.  The single-crystal column settles it: it
is Miyake et al. (1978) Table 2 with the axes permuted from P b n m to P n m a,
digit for digit in all 22 rows, and Miyake states the exponent (p. 507, footnote
1), exp[−(β₁₁h² + β₂₂k² + β₃₃l² + 2β₁₂hk + 2β₁₃hl + 2β₂₃kl)].  Against
T = exp(−2π² Σ U^ij h_i h_j a*_i a*_j) that is β_ij = 2π²a*_i a*_j U^ij, the
off-diagonal ones included, with no factor of 2.  Table 7's five single-crystal B
confirm the diagonal ones from Hill's paper alone.  ``gsas2_pbso4.gpx`` cannot
arbitrate: every site in it is isotropic.

**Table 9's signs are not Table 7's.**  Table 7 lists S, O1, O2 and O3 at the
image ½ − x, −y, ½ + z of Miyake's sites, and that rotation reverses β₁₃ and β₂₃.
Table 9 prints them with Miyake's signs.  ``single_crystal_betas`` carries the
tensors to Table 7's sites, where a fit of Table 7's model states them.  All five
reversed values then share the sign of the participants' mean.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import gemmi
import numpy as np
import pytest

from rietx.crystallography.adp import (
    U_NAMES,
    VOIGT,
    reciprocal_axis_lengths,
    tensor_from_voigt,
)

DATA = Path(__file__).parent / "data"
FIXTURE = DATA / "hill1992_pbso4_round_robin.json"


@pytest.fixture(scope="module")
def tables():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def _means_outside_range(doc) -> list[str]:
    bad = []
    for row in doc["table7"]:
        for arm in ("xray", "neutron"):
            lo, hi = row[arm]["range"]
            if not lo <= row[arm]["mean"] <= hi:
                bad.append(f"T7 {row['key']} {arm}")
    for row in doc["table9"]:
        lo, hi = row["neutron"]["range"]
        if not lo <= row["neutron"]["mean"] <= hi:
            bad.append(f"T9 {row['atom']} b{row['ij']}")
    return bad


def _esd_disagreements(doc) -> list[str]:
    """Table 7's ``(n)`` against Table 8's σ_ext at the mean's last digit."""
    bad = []
    for row in doc["table7"]:
        for arm in ("xray", "neutron"):
            printed = row[arm]["mean_as_printed"]          # e.g. "0.06490 (17)"
            value, esd = printed.split(" (")
            esd = int(esd.rstrip(")"))
            decimals = len(value.split(".")[1])
            unit = 10.0 ** -decimals
            sext = row[arm]["sigma_ext"]
            # Table 8 is the more precise; Table 7 rounds it to its own unit,
            # half-up or half-even, so allow the half-unit either way
            if abs(sext / unit - esd) > 0.5 + 1e-9:
                bad.append(f"{row['key']} {arm}: {printed} vs σ_ext {sext:g}")
    return bad


def _variance_ratio_disagreements(doc) -> list[str]:
    """ℜ = (σ_ext/σ_int)² with both σ printed to ±½ of Table 8's unit."""
    def unit(key: str) -> float:
        if key.endswith("biso"):
            return 1e-3
        return 1e-6 if key.startswith(("cell.", "Pb.")) else 1e-5

    bad = []
    rows = [(f"T7 {r['key']} {arm}", r[arm], unit(r["key"]))
            for r in doc["table7"] for arm in ("xray", "neutron")]
    rows += [(f"T9 {r['atom']} b{r['ij']}", r["neutron"], 1e-5) for r in doc["table9"]]
    for name, entry, unit in rows:
        sext, sint, ratio = entry["sigma_ext"], entry["sigma_int"], entry["variance_ratio"]
        lo = ((sext - 0.5 * unit) / (sint + 0.5 * unit)) ** 2
        hi = ((sext + 0.5 * unit) / (sint - 0.5 * unit)) ** 2
        # ℜ itself is printed to 2-3 figures: half its last place either way
        slack = 0.05 if ratio < 100 else 0.5
        if not lo - slack <= ratio <= hi + slack:
            bad.append(f"{name}: ℜ {ratio} outside [{lo:.3g}, {hi:.3g}]")
    return bad


def test_the_row_counts_are_the_pages(tables):
    assert len(tables["table7"]) == 19
    assert len(tables["table9"]) == 22
    assert [r["key"] for r in tables["table7"]][:3] == ["cell.a", "cell.b", "cell.c"]
    # Table 9 prints X-ray ranges for the Pb and S rows only
    assert {r["atom"] for r in tables["table9"] if r["xray_range"]} == {"Pb", "S"}


def test_the_provenance_names_the_file_holding_these_checks(tables):
    """The json's ``transcribed`` field says where its transcription is checked,
    and that is this file (pre-review of WP-1943, 2026-11-23)."""
    named = tables["transcribed"].rsplit("checks in ", 1)[1].strip()
    assert Path(__file__).parent.parent / named == Path(__file__)


def test_every_mean_lies_inside_its_range(tables):
    assert _means_outside_range(tables) == []


def test_table7_esds_are_table8s_sigma_ext(tables):
    assert _esd_disagreements(tables) == []


def test_the_variance_ratio_is_the_square_of_the_esd_ratio(tables):
    assert _variance_ratio_disagreements(tables) == []


@pytest.mark.parametrize("plant,check", [
    (lambda d: d["table7"][7]["neutron"].__setitem__("mean", 0.98057),
     _means_outside_range),                   # O1 x, one digit misread
    (lambda d: d["table9"][13]["neutron"].__setitem__("mean", 0.0128),
     _means_outside_range),                   # O2 β22, 2↔8 confusion
    (lambda d: d["table7"][5]["neutron"].__setitem__("sigma_ext", 71e-5),
     _esd_disagreements),                     # S x, Table 8's 17 read as 71
    (lambda d: d["table7"][0]["xray"].__setitem__("mean_as_printed", "8.4804 (9)"),
     _esd_disagreements),                     # a, Table 7's 4 read as 9
    (lambda d: d["table7"][14]["xray"].__setitem__("variance_ratio", 48.7),
     _variance_ratio_disagreements),          # B Pb, a decimal slip
    (lambda d: d["table9"][11]["neutron"].__setitem__("sigma_int", 3e-5),
     _variance_ratio_disagreements),          # O1 β13, 9 read as 3
])
def test_each_check_catches_a_planted_error(tables, plant, check):
    doc = copy.deepcopy(tables)
    assert check(doc) == []
    plant(doc)
    assert check(doc) != []


def test_the_transcription_sits_near_gsas2s_own_fit_of_the_same_data(tables):
    """A gross-slip bound, not a proof: GSAS-II's converged joint fit of the two
    round-robin patterns (the vendored tutorial project) lands within 0.004 of
    every neutron mean coordinate and within 0.3 % of every cell edge — a
    decimal slip or a swapped row in the transcription moves by far more."""
    from rietx.io.projects.gsas2 import read_gsas2_gpx, to_structure

    phase = to_structure(read_gsas2_gpx(DATA / "gsas2_pbso4.gpx")).phases[0]
    labels = {"Pb": "Pb1", "S": "S2", "O1": "O3", "O2": "O4", "O3": "O5"}
    atoms = {a.label: a for a in phase.atoms}
    for row in tables["table7"]:
        key, mean = row["key"], row["neutron"]["mean"]
        if key.startswith("cell."):
            got = getattr(phase.cell, key.split(".")[1]).value
            assert math.isclose(got, mean, rel_tol=3e-3), (key, got, mean)
        elif not key.endswith("biso"):
            atom, axis = key.split(".")
            got = getattr(atoms[labels[atom]], axis).value
            # a lattice translation is the same site: GSAS-II stores O1 at x − 1
            assert abs((got - mean + 0.5) % 1.0 - 0.5) < 4e-3, (key, got, mean)


# ------------------------------------------------ Table 9's convention (WP-2325)
#: Hill's P n m a axes (a, b, c) are Miyake's P b n m (b, c, a).
PNMA_FROM_PBNM = [1, 2, 0]


def _miyake_in_pnma(doc, atom, column="value"):
    """One atom's coordinates and β tensor as Miyake prints them, axes permuted."""
    row = doc["miyake1978"]["atoms"][atom]
    beta = tensor_from_voigt([row["beta"].get(n[1:], {}).get(column, 0.0) for n in U_NAMES])
    axes = PNMA_FROM_PBNM
    return np.array(row["xyz"])[axes], beta[np.ix_(axes, axes)]


def _rotation_to_table7(doc, atom) -> np.ndarray:
    """The rotation of a P n m a operation carrying Miyake's site onto Table 7's."""
    xyz, _beta = _miyake_in_pnma(doc, atom)
    table7 = {r["key"]: r["single_crystal"]["value"] for r in doc["table7"]}
    target = np.array([table7[f"{atom}.x"], table7.get(f"{atom}.y", 0.25), table7[f"{atom}.z"]])
    for op in gemmi.SpaceGroup("P n m a").operations():
        gap = np.array(op.apply_to_xyz(xyz.tolist())) - target
        # both papers print the same digits, so only float rounding separates them
        if np.abs(gap - np.round(gap)).max() < 1e-9:
            return np.array(op.rot) / op.DEN
    raise AssertionError(f"no P n m a operation carries Miyake's {atom} onto Table 7's")


def single_crystal_betas(doc) -> dict[tuple[str, str], tuple[float, float]]:
    """``(atom, "ij") -> (β, esd)`` of Miyake et al. (1978) at Table 7's sites.

    β contracts with h twice, so it transforms as U* does, R·β·Rᵀ with R
    untransposed (root ``CLAUDE.md``)."""
    out = {}
    for atom in doc["miyake1978"]["atoms"]:
        rotation = _rotation_to_table7(doc, atom)
        beta = rotation @ _miyake_in_pnma(doc, atom)[1] @ rotation.T
        esd = np.abs(rotation) @ _miyake_in_pnma(doc, atom, "esd")[1] @ np.abs(rotation).T
        out |= {(atom, n[1:]): (beta[i, j], esd[i, j]) for n, (i, j) in zip(U_NAMES, VOIGT)}
    return out


def beta_per_uij(cell, ij: str) -> float:
    """β_ij/U^ij = 2π²a*_i a*_j, the factor every row of Table 9 takes."""
    astar = reciprocal_axis_lengths(*cell)
    return 2.0 * math.pi ** 2 * float(astar[int(ij[0]) - 1] * astar[int(ij[1]) - 1])


def test_table9s_single_crystal_column_is_miyakes_table_permuted(tables):
    """All 22 values, signs included, with no factor on the off-diagonal ones:
    so Miyake's exponent is Table 9's."""
    for row in tables["table9"]:
        _xyz, beta = _miyake_in_pnma(tables, row["atom"])
        i, j = (int(c) - 1 for c in row["ij"])
        assert row["single_crystal"] == beta[i, j], (row["atom"], row["ij"])


def test_miyakes_exponent_is_two_pi_squared_u_on_every_component(tables):
    """The exponent he states, written out, against the U^ij Debye-Waller factor
    of ``crystallography.adp`` under ``beta_per_uij``.  Doubling the off-diagonal
    factor breaks it."""
    cell = (8.482, 5.398, 6.959, 90.0, 90.0, 90.0)
    astar = reciprocal_axis_lengths(*cell)
    beta = _miyake_in_pnma(tables, "O3")[1]
    h, k, ell = hkl = np.array([3, 2, 5])
    stated = (beta[0, 0] * h ** 2 + beta[1, 1] * k ** 2 + beta[2, 2] * ell ** 2
              + 2 * beta[0, 1] * h * k + 2 * beta[0, 2] * h * ell + 2 * beta[1, 2] * k * ell)

    def exponent(off_diagonal: float) -> float:
        u = [beta[i, j] / (beta_per_uij(cell, n[1:]) * (1.0 if i == j else off_diagonal))
             for n, (i, j) in zip(U_NAMES, VOIGT)]
        x = hkl * astar
        return 2.0 * math.pi ** 2 * float(x @ tensor_from_voigt(u) @ x)

    assert exponent(1.0) == pytest.approx(stated, rel=1e-12)
    assert exponent(2.0) != pytest.approx(stated, rel=1e-2)


def test_table7s_equivalent_b_confirms_the_diagonal(tables):
    """B = (4/3) Σ β_ii a_i² (Hamilton 1959; the axes are orthogonal), which holds
    only for a dimensionless β_ii = 2π²a*_i²U_ii: Table 7's five single-crystal B
    come back to their last printed digit, 0.01 Å²."""
    table7 = {r["key"]: r["single_crystal"]["value"] for r in tables["table7"]}
    axes = [table7[f"cell.{n}"] for n in "abc"]
    for atom in ("Pb", "S", "O1", "O2", "O3"):
        beta = {r["ij"]: r["single_crystal"] for r in tables["table9"] if r["atom"] == atom}
        b = 4.0 / 3.0 * sum(beta[ij] * a ** 2 for ij, a in zip(("11", "22", "33"), axes))
        assert b == pytest.approx(table7[f"{atom}.biso"], abs=0.01), atom


def test_table9_prints_miyakes_signs_at_sites_table7_has_moved(tables):
    """Hill's Table 7 moves every atom but Pb by ½ − x, −y, ½ + z, which reverses
    β₁₃ and β₂₃; his Table 9 does not reverse them.  Carried to Table 7's sites,
    each reversed value has the sign of the participants' weighted mean."""
    moved = single_crystal_betas(tables)
    reversed_ = {(r["atom"], r["ij"]) for r in tables["table9"]
                 if moved[r["atom"], r["ij"]][0] == -r["single_crystal"]}
    assert reversed_ == {("S", "13"), ("O1", "13"), ("O2", "13"), ("O3", "13"), ("O3", "23")}
    for row in tables["table9"]:
        key = row["atom"], row["ij"]
        if key in reversed_:
            assert moved[key][0] * row["neutron"]["mean"] > 0, key
        else:
            assert moved[key][0] == row["single_crystal"], key


def test_gsas2s_stored_fit_holds_no_anisotropic_tensor():
    """Issue #1485 named this file as the arbiter of the convention.  Its atoms
    refine ``XU`` with isotropic displacements, so it states no U_ij at all."""
    from rietx.io.projects.gsas2 import read_gsas2_gpx

    atoms = read_gsas2_gpx(DATA / "gsas2_pbso4.gpx").phases[0].atoms
    assert [(a.refine_flags, a.adp) for a in atoms] == [("XU", "I")] * 5
