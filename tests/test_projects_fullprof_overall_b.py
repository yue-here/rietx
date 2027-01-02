"""FullProf's overall B: ``Bov`` joins each atom's own ``Biso`` (WP-2058).

The manual (Rodríguez-Carvajal 2001, p. 58) multiplies F² by
exp(-Bov·|h|²/2) = exp(-2·Bov·s²), s = sinθ/λ, which is Bov added to every B.
"""

import json
import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.adp import isotropic_u6
from rietx.io.projects.fullprof import (
    FullProfPcrError,
    limit_readings,
    read_fullprof_pcr,
    to_joint_refinement,
    to_structure,
)
from tests.fullprof_npr7 import joint_file
from tests.test_projects_fullprof import _SHARED_BISO_SITES, _pcr, _phase
from tests.test_projects_fullprof_flags import _RANGE, _file, _limit, _sites
from tests.test_projects_fullprof_magnetic import (
    _combined,
    _combined_sites,
    _magnetic,
    _moment_atom,
    _nuclear,
)

BOV = 0.52
ADDED = "FULLPROF_OVERALL_B_ADDED_TO_ATOMS"


def _with_bov(block: str, bov: float = BOV, code: float = 0.0) -> str:
    """``block`` (one phase) with its scale line's ``Bov`` and codeword set."""
    lines = block.split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("!  Scale")) + 1
    for i, value in ((at, bov), (at + 1, code)):
        fields = lines[i].split()
        fields[2] = f"{value:.5f}"
        lines[i] = "  " + "   ".join(fields)
    return "\n".join(lines)


def _build(tmp_path, *phases, **kw):
    found: list = []
    model = read_fullprof_pcr(_pcr(tmp_path, "b.pcr", *phases))
    return to_structure(model, diagnostics=found, **kw), found


def _b(structure, phase=0):
    return [a.biso.value for a in structure.phases[phase].atoms]


def test_a_nuclear_phase_s_overall_b_joins_every_atom(tmp_path):
    plain, silent = _build(tmp_path, _phase())
    warm, found = _build(tmp_path, _with_bov(_phase()))
    assert _b(warm) == pytest.approx([b + BOV for b in _b(plain)], abs=1e-12)
    (row,) = [d for d in found if d.code == ADDED]
    assert row.level == "info" and row.value == BOV
    assert row.where == [f"phases.0.atoms.{a.label}.biso" for a in warm.phases[0].atoms]
    assert "'Trirutile'" in row.message and "Bov = 0.52" in row.message
    assert not [d for d in found if d.code == "FULLPROF_TIE_DROPPED"]
    assert not [d for d in silent if "OVERALL_B" in d.code]
    # B alone moved
    a, b = (json.loads(s.model_dump_json()) for s in (plain, warm))
    for one, two in zip(a["phases"][0]["atoms"], b["phases"][0]["atoms"], strict=True):
        two["biso"] = one["biso"]
    assert a == b


def test_each_phase_takes_its_own(tmp_path):
    other = _phase(name="Other", labelled=2)
    structure, found = _build(tmp_path, _phase(), _with_bov(other, -0.1))
    assert _b(structure, 1) == pytest.approx([b - 0.1 for b in _b(structure, 0)])
    assert [d.value for d in found if d.code == ADDED] == [-0.1]


@pytest.mark.parametrize("kind", ["isotropic", "anisotropic"])
def test_the_sum_is_the_factor_the_manual_puts_on_f_squared(tmp_path, kind):
    """Each peak of the built phase is the plain one's times exp(-2·Bov·s²).

    The reader refuses a β block, so the anisotropic arm adds the same isotropic
    amount to a tensor by hand: it holds the arithmetic, not a read."""
    if kind == "isotropic":
        plain, warm = (_build(tmp_path, block)[0]
                       for block in (_phase(), _with_bov(_phase())))
    else:
        cell = (5.0, 5.0, 9.0, 90.0, 90.0, 90.0)
        own = np.array([0.004, 0.004, 0.009, 0.0, 0.0, 0.0])
        extra = isotropic_u6(BOV / (8 * math.pi**2), cell)
        plain, warm = (_build(tmp_path, _phase())[0] for _ in range(2))
        for structure, u in ((plain, own), (warm, own + extra)):
            for atom in structure.phases[0].atoms:
                atom.aniso = rx.AnisoU.from_values(u)
    lam = 2.4
    neutron = rx.Instrument.constant_wavelength_neutron(wavelength=lam)
    # narrow and Gaussian, so no other peak's tail, at its own s, reaches these windows
    neutron.profile.w.value = 1e-3
    neutron.profile.x.value = 0.0
    for h, k, m in ((1, 1, 0), (1, 0, 1), (2, 1, 1), (3, 0, 1)):  # a P 42/m n m cell
        s = 0.5 * math.sqrt((h * h + k * k) / 25.0 + m * m / 81.0)
        centre = 2 * math.degrees(math.asin(lam * s))
        grid = np.linspace(centre - 0.05, centre + 0.05, 11)
        a, b = (np.asarray(rx.Refinement(x, neutron, history=False).predict(grid))
                for x in (plain, warm))
        assert a.max() > 0
        np.testing.assert_allclose(b / a, math.exp(-2 * BOV * s * s), rtol=1e-12)


@pytest.mark.parametrize("phases", [
    lambda bov: (_with_bov(_nuclear(), bov), _with_bov(_magnetic(), bov)),
    lambda bov: (_with_bov(_combined(), bov),)], ids=["pair", "combined"])
def test_a_phase_with_moments_takes_its_overall_b(tmp_path, phases):
    """Answered by Mike's session on #1075, 2026-12-25."""
    plain, _ = _build(tmp_path, *phases(0.0))
    warm, found = _build(tmp_path, *phases(BOV))
    assert warm.phases[0].magnetic_symmetry is not None
    assert _b(warm) == pytest.approx([b + BOV for b in _b(plain)], abs=1e-12)
    (row,) = [d for d in found if "OVERALL_B" in d.code]
    assert (row.code, row.level, row.value) == (ADDED, "info", BOV)


@pytest.mark.parametrize("nuclear, magnetic, biso, said", [
    (0.0, 0.0, "0.42000", r"B = 0\.42 \(Biso 0\.42 \+ Bov 0\).*B = 0\.4 \(Biso 0\.4 \+ Bov 0\)"),
    (BOV, 0.50, "0.40000", r"B = 0\.9 \(Biso 0\.4 \+ Bov 0\.5\).*B = 0\.92 \(Biso 0\.4 \+ Bov 0\.52\)"),
    (0.0, BOV, "0.40000", r"Bov 0\.52\).*Bov 0\)"),
], ids=["biso", "bov", "one-bov"])
def test_two_values_of_b_on_one_site_are_refused(tmp_path, nuclear, magnetic, biso, said):
    """The manual constrains the two phases' B equal, and B is Biso + Bov."""
    phases = (_with_bov(_nuclear(), nuclear),
              _with_bov(_magnetic(atom=_moment_atom(biso=biso)), magnetic))
    with pytest.raises(FullProfPcrError, match=said) as err:
        _build(tmp_path, *phases)
    assert "nuclear_only=True" in str(err.value)
    _build(tmp_path, *phases, nuclear_only=True)


def test_two_overall_b_with_equal_sums_are_one_b(tmp_path):
    warm, _ = _build(tmp_path, _with_bov(_nuclear(), BOV),
                     _with_bov(_magnetic(atom=_moment_atom(biso="0.42000")), 0.50))
    assert _b(warm)[0] == pytest.approx(0.92, abs=1e-12)


def test_a_refined_overall_b_of_a_phase_with_moments_drops_its_tie(tmp_path):
    structure, found = _build(tmp_path, _with_bov(_nuclear(), BOV, 121.0),
                              _with_bov(_magnetic(), BOV, 121.0))
    (row,) = [d for d in found if d.code == "FULLPROF_TIE_DROPPED"]
    assert "Bov" in row.message
    assert row.where == [f"phases.0.atoms.{a.label}.biso" for a in structure.phases[0].atoms]


@pytest.mark.parametrize("nuclear, magnetic, said", [
    (0.0, 121.0, True), (131.0, 121.0, True), (121.0, 121.0, False), (121.0, 0.0, False)])
def test_an_overall_b_refined_by_the_magnetic_phase_alone_is_said(
        tmp_path, nuclear, magnetic, said):
    """The merged phase has one B, so a codeword the nuclear phase does not
    share went without a word (WP-2058)."""
    _structure, found = _build(tmp_path, _with_bov(_nuclear(), BOV, nuclear),
                               _with_bov(_magnetic(), BOV, magnetic))
    (row,) = [d for d in found if d.code == "FULLPROF_MAGNETIC_PHASE_READ"]
    assert ("The file refines Bov of the magnetic phase under a codeword" in row.message) is said
    assert ("cannot refine the two apart" in row.message) is said


def test_everything_the_pair_shares_is_said_when_the_magnetic_phase_refines_it_alone(tmp_path):
    x_and_b = _moment_atom().replace("0.00    0.00    0.00    0.00     0.00  81",
                                     "111.00    0.00    0.00    121.00     0.00  81")
    block = _magnetic(atom=x_and_b).split("\n")
    at = next(i for i, line in enumerate(block) if line.startswith("!  Scale")) + 2
    block[at] = block[at].replace(block[at].split()[0], "141.00000", 1)
    _structure, found = _build(tmp_path, _nuclear(), "\n".join(block))
    (row,) = [d for d in found if d.code == "FULLPROF_MAGNETIC_PHASE_READ"]
    assert "The file refines Scale, x of 'Fe', Biso of 'Fe' of the magnetic phase" in row.message


@pytest.mark.parametrize("phases", [
    lambda: (_with_bov(_nuclear()), _with_bov(_magnetic(), 0.5)),
    lambda: (_with_bov(_combined()),)], ids=["pair", "combined"])
def test_the_nuclear_subset_is_a_nuclear_phase(tmp_path, phases):
    structure, found = _build(tmp_path, *phases(), nuclear_only=True)
    plain, _ = _build(tmp_path, *(_with_bov(p, 0.0) for p in phases()),
                      nuclear_only=True)
    assert _b(structure) == pytest.approx([b + BOV for b in _b(plain)])
    assert [d.value for d in found if "OVERALL_B" in d.code] == [BOV]


def test_a_limit_on_a_biso_moves_with_a_held_overall_b(tmp_path):
    """The file bounds Biso, and biso holds Biso + Bov. Where the file refines
    Bov too, from 0 as well, no fixed interval on the sum is that limit."""
    sites = _sites(Cr="0 0 0 111 0")
    limit = _limit(11, 0.1, 0.5) + _RANGE
    held, free, zero = (read_fullprof_pcr(_file(
        tmp_path, name, nre=1, trailing=limit,
        phase=_with_bov(_phase(atoms=sites), bov, code)))
        for name, bov, code in (("held.pcr", BOV, 0.0), ("free.pcr", BOV, 121.0),
                                ("zero.pcr", 0.0, 121.0)))
    found: list = []
    cr = to_structure(held, diagnostics=found).phases[0].atoms[0].biso
    assert (cr.min, cr.max) == (0.1 + BOV, 0.5 + BOV)
    assert not [d for d in found if "LIMIT" in d.code]
    cr = to_structure(free, diagnostics=found).phases[0].atoms[0].biso
    assert math.isinf(cr.min) and math.isinf(cr.max)
    (row,) = [d for d in found if "LIMIT" in d.code]
    assert row.code == "FULLPROF_LIMITS_NOT_APPLIED" and "Bov" in row.message
    assert [r.applied for m in (held, free, zero)
            for r in limit_readings(m)] == [True, False, False]


def test_a_limit_on_a_biso_of_a_phase_with_moments_moves_too(tmp_path):
    o_codes = "0.00     0.00     0.00     0.00      0.00"
    sites = _combined_sites().removesuffix(o_codes) + o_codes.replace(
        "0.00      0.00", "111.00     0.00")
    held, free = (read_fullprof_pcr(_file(
        tmp_path, name, nre=1, trailing=_limit(11, 0.1, 0.9) + _RANGE,
        phase=_with_bov(_combined(atoms=sites), BOV, code)))
        for name, code in (("held.pcr", 0.0), ("free.pcr", 121.0)))
    o = to_structure(held).phases[0].atoms[1].biso
    assert (o.value, o.min, o.max) == pytest.approx((0.5 + BOV, 0.1 + BOV, 0.9 + BOV))
    found: list = []
    o = to_structure(free, diagnostics=found).phases[0].atoms[1].biso
    assert math.isinf(o.min) and math.isinf(o.max)
    assert "Bov" in next(d for d in found if d.code == "FULLPROF_LIMITS_NOT_APPLIED").message


def test_a_scaled_biso_tie_is_told_the_offset_that_keeps_its_values(tmp_path):
    """FullProf's multiplier scales the shift, so the tie holds at the values
    the file states, whatever their ratio and whatever Bov adds."""
    line = "81.00      0.00\nO1"
    assert line in _SHARED_BISO_SITES
    halved = _SHARED_BISO_SITES.replace(line, line.replace("81.00", "80.50"), 1)
    structure, found = _build(tmp_path, _with_bov(_phase(atoms=halved)))
    (row,) = [d for d in found if d.code == "FULLPROF_TIE_DROPPED"]
    assert "offset=path's value - m*source's value" in row.suggestion
    before = _b(structure)
    ref = rx.Refinement(structure, rx.Instrument.bragg_brentano(), history=False)
    ref.tie("phases.0.atoms.W.biso", "phases.0.atoms.Cr.biso", scale=0.5,
            offset=before[1] - 0.5 * before[0])
    assert _b(ref.structure) == pytest.approx(before, abs=1e-12)


@pytest.mark.parametrize("bov", [0.0, BOV])
def test_a_refined_overall_b_is_a_constraint_that_did_not_come_over(tmp_path, bov):
    structure, found = _build(tmp_path, _with_bov(_phase(), bov, 121.0))
    (row,) = [d for d in found if d.code == "FULLPROF_TIE_DROPPED"]
    assert row.level == "warning" and "Bov" in row.message
    assert row.where == [f"phases.0.atoms.{a.label}.biso" for a in structure.phases[0].atoms]
    before = _b(structure)
    ref = rx.Refinement(structure, rx.Instrument.bragg_brentano(), history=False)
    for path, b in zip(row.where[1:], before[1:], strict=True):
        ref.tie(path, row.where[0], offset=b - before[0])
    assert _b(ref.structure) == pytest.approx(before, abs=1e-12)
    ref.set_values({row.where[0]: before[0] + 0.2})
    assert _b(ref.structure) == pytest.approx([b + 0.2 for b in before], abs=1e-12)


def _joint_bov(first: str, second: str):
    """An edit giving PbSO4 these ``Bov`` in patterns 1 and 2."""
    def edit(text: str) -> str:
        lines = text.split("\n")
        for pattern, bov in ((1, first), (2, second)):
            head = f"! Profile Parameters for Pattern # {pattern} Phase PbSO4"
            at = next(i for i, line in enumerate(lines) if line.startswith(head)) + 2
            fields = lines[at].split()
            fields[2] = bov
            lines[at] = " ".join(fields)
        return "\n".join(lines)
    return edit


def test_a_joint_refinement_adds_the_overall_b_its_patterns_share(tmp_path):
    instruments = [rx.Instrument.constant_wavelength_neutron(wavelength=1.91),
                   rx.Instrument.bragg_brentano(radiation="CuKa")]
    plain = to_joint_refinement(read_fullprof_pcr(joint_file(tmp_path)), instruments)
    found: list = []
    warm = to_joint_refinement(read_fullprof_pcr(joint_file(
        tmp_path, name="warm.pcr", edit=_joint_bov("0.52000", "0.52000"))),
        instruments, diagnostics=found)
    for a, b in zip(plain.structure, warm.structure, strict=True):
        assert _b(b) == pytest.approx([x + BOV for x in _b(a)])
        assert _b(b, 1) == _b(a, 1)
    assert [d.value for d in found if d.code == ADDED] == [BOV]
    apart = read_fullprof_pcr(joint_file(
        tmp_path, name="apart.pcr", edit=_joint_bov("0.52000", "0.10000")))
    with pytest.raises(FullProfPcrError, match=(
            r"'PbSO4' has Bov = 0\.52 in pattern 1 and 0\.1 in pattern 2.*dataset=N")):
        to_joint_refinement(apart, instruments)
