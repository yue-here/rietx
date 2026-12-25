"""The printed cell and the printed centring letter name one lattice (#2635).

A search asked for A or B centring found the lattice, wrote its axes in the C
setting and kept the letter it was asked for, so the cell and letter as printed
missed the lines the cell came from.  Nothing here lists an expected cell or
letter.  Each case asks two things of what is reported: every input line is a
line of the printed cell under the printed letter, and the volume per primitive
cell is the input's.  The second alone passes with the wrong letter, and the
first alone passes for a cell twice too big.
"""

from __future__ import annotations

from itertools import permutations

import gemmi
import numpy as np
import pytest

from rietx.crystallography.lattice import cell_volume
from rietx.indexing.engines import (
    SYSTEM_ORDER,
    EngineCandidate,
    SearchSpec,
    get_engine,
    provisional_payload,
    to_cell_candidate,
)
from rietx.indexing.fom import lattice_group, predicted_lines
from rietx.indexing.qspace import refine_candidate
from rietx.schemas.indexing import PeakList

LAM = 1.5406
#: Lattice points per cell, by letter
POINTS = {"P": 1, "A": 2, "B": 2, "C": 2, "I": 2, "F": 4, "R": 3}
#: One metric per system, unlike axes wherever the system lets them differ
METRICS = {
    "triclinic": (6.1, 7.3, 8.9, 95.0, 102.0, 98.0),
    "monoclinic": (9.0, 5.7, 10.4, 90.0, 95.0, 90.0),
    "orthorhombic": (5.1, 7.9, 11.3, 90.0, 90.0, 90.0),
    "tetragonal": (6.1, 6.1, 9.7, 90.0, 90.0, 90.0),
    "trigonal": (5.3, 5.3, 13.1, 90.0, 90.0, 120.0),
    "hexagonal": (5.3, 5.3, 8.9, 90.0, 90.0, 120.0),
    "cubic": (8.3, 8.3, 8.3, 90.0, 90.0, 90.0),
}


def _settings(system: str) -> list[tuple]:
    """The metric under every relabelling of axes that keeps its system's form."""
    a, b, c, al, be, ga = METRICS[system]
    if system == "orthorhombic":
        return [(*axes, al, be, ga) for axes in permutations((a, b, c))]
    if system == "monoclinic":          # b unique: a and c trade, β either side
        return [(*axes, al, angle, ga) for axes in ((a, b, c), (c, b, a))
                for angle in (be, 180.0 - be, 118.0)]
    return [METRICS[system]]


def _accepted() -> list[tuple[str, str]]:
    """Every (system, letter) whose lattice group exists, so a search can run."""
    out = []
    for system in SYSTEM_ORDER:
        for letter in POINTS:
            group = gemmi.find_spacegroup_by_name(lattice_group(system, letter))
            if group is not None and group.crystal_system_str() == system:
                out.append((system, letter))
    return out


CASES = [(system, letter, cell) for system, letter in _accepted()
         for cell in _settings(system)]


def _lines(system: str, letter: str, cell: tuple, two_theta_max: float = 90.0):
    return predicted_lines(tuple(cell), system, letter, LAM, two_theta_max)


def _peaks(q: np.ndarray) -> PeakList:
    tt = 2.0 * np.degrees(np.arcsin(LAM * np.sqrt(q) / 2.0))
    return PeakList.from_positions(tt, LAM, two_theta_esd=0.005)


def _assert_one_lattice(cell, system: str, letter: str, q: np.ndarray,
                        primitive_volume: float, tol: float) -> None:
    """The two properties, in Q and in volume per lattice point."""
    _hkl, printed = _lines(system, letter, cell, 100.0)
    miss = max(float(np.min(np.abs(printed - value))) for value in q)
    assert miss < tol, (f"{system} {letter} {np.round(cell, 3)} misses an "
                        f"input line by {miss:.5f} Å⁻²")
    assert (cell_volume(*cell) / POINTS[letter]
            == pytest.approx(primitive_volume, rel=2e-3))


def _engine_candidate(system: str, letter: str, cell: tuple):
    """What an engine hands on: the exact lines, fitted in the setting given."""
    hkl, q = _lines(system, letter, cell)
    hkl, q = hkl[:40], q[:40]
    peaks = _peaks(q)
    fit = refine_candidate(peaks.q(), peaks.q_esd(), hkl, system=system)
    return EngineCandidate(fit=fit, system=system, centring=letter,
                           engine="svd", hkl=hkl, line_index=np.arange(len(q)),
                           n_lines=len(q)), peaks, q


def test_the_cases_hold_every_letter_a_default_search_tries():
    """A guard on the guard: gemmi's table decides the cases, so a name it
    stopped knowing would drop a case in silence."""
    from rietx.indexing.engines import CENTRINGS

    accepted = set(_accepted())
    assert {(s, c) for s, letters in CENTRINGS.items() for c in letters} <= accepted
    assert {("monoclinic", "A"), ("orthorhombic", "A"), ("orthorhombic", "B"),
            ("monoclinic", "I")} <= accepted


@pytest.mark.parametrize(("system", "letter", "cell"), CASES)
def test_a_reported_cell_and_letter_give_the_lines_it_came_from(system, letter,
                                                               cell):
    """The report and the provisional stream, for every letter a search accepts."""
    cand, peaks, q = _engine_candidate(system, letter, cell)
    truth = cell_volume(*cell) / POINTS[letter]

    out = to_cell_candidate(cand, peaks)
    _assert_one_lattice(out.cell, system, out.centring, q, truth, 1e-7)
    assert out.lattice_group == lattice_group(system, out.centring)
    # no engine ranked this one, so the panel is scored here, on the same pair
    assert out.fom_value("indexed_fraction") == pytest.approx(1.0)

    row = provisional_payload([cand])[0]
    _assert_one_lattice(tuple(row["cell"]), system, row["centring"], q, truth,
                        1e-6)


@pytest.mark.parametrize("letter", ["A", "B", "C"])
@pytest.mark.parametrize("cell", _settings("orthorhombic")[::2])
def test_the_exhaustive_engine_finds_a_face_centred_lattice_under_any_letter(
        letter, cell):
    """The dichotomy searches one half of each pair of swapped axes.  Asked for
    A or B it replayed no images, so for half the axis orders it called itself
    complete and offered only a cell of the wrong volume."""
    _hkl, q = _lines("orthorhombic", letter, cell)
    result = get_engine("dichotomy")(_peaks(q[:30]), spec=SearchSpec(
        systems=("orthorhombic",), centrings={"orthorhombic": (letter,)},
        min_d_axis=4.5, max_d_axis=12.0, max_volume=600.0,
        shift_allowance_deg=1e-9, budget_seconds=60.0))
    assert result.search_complete["orthorhombic"]
    best = result.candidates[0]
    _assert_one_lattice(best.cell, "orthorhombic", best.centring, q[:30],
                        cell_volume(*cell) / 2.0, 1e-5)


def test_letters_that_name_the_same_lattices_are_searched_once():
    """A, B and C ask an orthorhombic search for the same lattices, and A and C
    a monoclinic one; asked for together they are one pass, not three."""
    spec = SearchSpec(centrings={"orthorhombic": ("A", "P", "C", "B"),
                                 "monoclinic": ("A", "C")})
    assert spec.centrings_for("orthorhombic") == ("A", "P", "C", "B")
    assert spec.search_centrings("orthorhombic") == ("C", "P")
    assert spec.search_centrings("monoclinic") == ("C",)
    # a triclinic cell is reported as found, so its letters stay its own
    from rietx.indexing.reduce import conventional_centring
    assert conventional_centring("triclinic", "A") == "A"
    default = SearchSpec()
    assert all(default.search_centrings(s) == default.centrings_for(s)
               for s in SYSTEM_ORDER)


@pytest.mark.parametrize(("system", "letter"), [
    ("orthorhombic", "A"), ("orthorhombic", "B"), ("monoclinic", "A")])
def test_a_prior_in_an_a_setting_joins_the_lattice_an_engine_found_as_c(system,
                                                                       letter):
    """A prior is checked in the axes it was stated with.  It is still the
    lattice an engine found as C, so the two are one row.  Reported on its own,
    it keeps the stated cell and the change of basis to the reported one."""
    from rietx.indexing.engines import conventional_candidate, dedup_groups
    from rietx.indexing.priors import build_prior_candidates
    from rietx.indexing.qspace import af_from_cell
    from rietx.indexing.quality import assess_peak_list
    from rietx.indexing.reduce import af_map

    cell = METRICS[system]
    _hkl, q = _lines(system, letter, cell)
    peaks = _peaks(q[:30])
    spec = SearchSpec(systems=(system,), centrings={system: (letter,)},
                      prior_cells=(cell,))
    (prior,), _reports = build_prior_candidates(peaks, spec,
                                                assess_peak_list(peaks))
    found, _change = conventional_candidate(prior)
    assert found.centring != prior.centring
    assert len(dedup_groups([found, prior])) == 1
    # C on the stated axes centres another face: another lattice, another row
    other, _peaks_c, _q = _engine_candidate(system, "C", cell)
    assert len(dedup_groups([other, prior])) == 2

    out = to_cell_candidate(prior, peaks)
    _assert_one_lattice(out.cell, system, out.centring, q[:30],
                        cell_volume(*cell) / 2.0, 1e-5)
    assert out.engine_cell == pytest.approx(cell, abs=1e-3)
    assert np.allclose(af_map(out.change_of_basis) @ af_from_cell(out.engine_cell),
                       out.af, rtol=1e-9, atol=1e-12)


@pytest.mark.parametrize(("system", "letter", "cell"), [
    case for case in CASES
    if case[:2] in {("orthorhombic", "A"), ("orthorhombic", "B"),
                    ("monoclinic", "A")}])
def test_a_prior_in_an_a_setting_still_seeds_the_random_search(
        system, letter, cell, monkeypatch):
    """The ladder is switched off, so only the seeded start runs.  A seed left
    in A axes and started against C's reflections found none of these."""
    from rietx.indexing import svd

    monkeypatch.setattr(svd, "volume_window", lambda *a, **k: (1.0, 0.0))
    _hkl, q = _lines(system, letter, cell)
    result = get_engine("svd")(_peaks(q[:30]), spec=SearchSpec(
        systems=(system,), centrings={system: (letter,)}, prior_cells=(cell,),
        max_volume=2000.0))
    assert any(abs(c.volume / cell_volume(*cell) - 1.0) < 2e-3
               for c in result.candidates)
