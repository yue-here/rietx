"""WP-2007: the indexing numbers no answer rests on, each shown the way its row claims.

``rietx._audit`` calls these constants tier 1 or invariant.  A guard's test states
the gap it sits in: what legitimate input needs on one side, the guard on the other.
An invariant's test moves the number well past any value a reader would pick and
requires the same answer, or the same answer in all but a list's length.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from rietx.crystallography.lattice import reciprocal_metric_tensor
from rietx.indexing import ambiguity, dichotomy, engines, fom, peaks, reduce, trial_error
from rietx.indexing.qspace import af_from_cell
from rietx.indexing.trial_error import search_trial_error
from rietx.schemas.indexing import q_esd_of_two_theta, q_of_two_theta
from rietx.solve import cost
from tests.test_indexing_engines import LAM, spec_for, synthetic_peaks
from tests.test_indexing_reduce_boundaries import PAIRS, _arrays

#: a unimodular change of basis with no small entries to spare
SHEAR = np.array([[1, 3, -7], [0, 1, 5], [0, 0, 1]]) @ np.array(
    [[1, 0, 0], [4, 1, 0], [-9, 2, 1]])


def _random_lattices(n: int, seed: int = 20261223):
    """Reduced triclinic cells with axis ratios up to 100."""
    rng = np.random.default_rng(seed)
    for _ in range(n):
        lengths = np.exp(rng.uniform(np.log(2.0), np.log(200.0), 3))
        while True:
            angles = rng.uniform(30.0, 150.0, 3)
            cos = np.cos(np.radians(angles))
            if 1.0 - np.sum(cos**2) + 2.0 * np.prod(cos) > 0.02:
                break
        yield reduce.reduce_cell((*lengths, *angles)).cell


def _largest_cosine(gstar: np.ndarray) -> float:
    d = np.sqrt(np.diag(gstar))
    cos = np.abs(gstar / np.outer(d, d))
    return float(np.max(cos[np.triu_indices(3, 1)]))


# --- the search domain ------------------------------------------------------

def test_every_lattice_has_a_setting_inside_the_obliquity_bound():
    """``MAX_ANGLE_COSINE`` is cos 30° = 0.866 and no lattice needs more than 0.71.

    Triclinic: the reduced cell.  Monoclinic P: the two shortest in-plane vectors,
    |cos β| ≤ 1/2.  Monoclinic C: an I lattice on those vectors has (a, a + c) as a
    C setting with cos² = (1 − x)/2 at worst, x ≥ 0, so at most 1/√2.
    """
    triclinic = max(_largest_cosine(np.asarray(reciprocal_metric_tensor(*c)))
                    for c in _random_lattices(400))
    rng = np.random.default_rng(1)
    monoclinic = 0.0
    for ratio, x in zip(rng.uniform(1.0, 30.0, 4000), rng.uniform(0.0, 0.5, 4000)):
        # a = 1, c = ratio, a·c = −x (reduced: |a·c| ≤ a²/2)
        monoclinic = max(monoclinic, x / ratio,
                         (1.0 - x) / np.sqrt(1.0 + ratio**2 - 2.0 * x))
    assert triclinic < 0.75
    assert monoclinic <= np.sqrt(0.5) + 1e-12
    assert dichotomy.MAX_ANGLE_COSINE > 1.15 * max(triclinic, np.sqrt(0.5))


# --- termination guards -----------------------------------------------------

def test_the_reduction_step_guards_are_far_above_the_steps_a_lattice_takes(monkeypatch):
    """A tenth of each guard finishes on lattices far more skewed than a search returns."""
    monkeypatch.setattr(reduce, "_SELLING_STEPS", reduce._SELLING_STEPS // 10)
    monkeypatch.setattr(reduce, "_SETTING_STEPS", reduce._SETTING_STEPS // 10)
    rng = np.random.default_rng(3)
    for cell in _random_lattices(200):
        skewed = reduce.cell_from_vectors(SHEAR @ reduce.lattice_vectors(cell))
        g = np.linalg.inv(np.asarray(reciprocal_metric_tensor(*skewed)))
        assert reduce._selling_vectors(g) is not None
    for _ in range(200):
        a, c = np.exp(rng.uniform(np.log(2.0), np.log(200.0), 2))
        plane = np.array([[1, 0], [rng.integers(-30, 31), 1]]) @ np.array(
            [[a, 0.0], [c * np.cos(np.radians(100.0)), c * np.sin(np.radians(100.0))]])
        la, lc = np.linalg.norm(plane, axis=1)
        beta = float(np.degrees(np.arccos(plane[0] @ plane[1] / (la * lc))))
        for centring in ("P", "C"):
            reduce.conventional_setting(
                af_from_cell((la, 7.0, lc, 90.0, beta, 90.0)), "monoclinic", centring)


# --- gates in front of a test that decides -----------------------------------

@pytest.mark.parametrize("sigmas, relative, depth", [
    (2.0, 1.0, (1, 2)), (1.0, 2.0, (1, 2)), (1.0, 1.0, (2, 3))])
def test_a_wider_selling_gate_gives_every_pair_the_same_verdict(
        monkeypatch, sigmas, relative, depth):
    """The gate selects descriptions and the χ² decides, so widening it moves none."""
    pairs = [_arrays(p) for key in ("lab6", "bethanechol", "distinct")
             for p in PAIRS[key]]
    cells = list(_random_lattices(60))
    rng = np.random.default_rng(11)
    for cell in cells:
        red = reduce.reduced_af(af_from_cell(cell))
        for size in (1e-4, 3e-3, 2e-2):
            pairs.append((red, red * (1.0 + size * rng.standard_normal(6)), None, None))

    # one lattice either side of a reduction boundary, which only the gate joins
    straddling = [reduce.reduced_af(af_from_cell((5.0, 6.0, 7.0, 95.0, 100.0, g)))
                  for g in (90.002, 89.998)]
    pairs.append((*straddling, None, None))

    def verdicts():
        reduce._selling_form.cache_clear()
        return [bool(reduce.equal_reduced(a, b, cov_a=ca, cov_b=cb)[0])
                for a, b, ca, cb in pairs]

    before = verdicts()
    assert any(before) and not all(before) and before[-1]
    with monkeypatch.context() as shut:
        shut.setattr(reduce, "SELLING_GATE_RELATIVE", 1e-9)
        assert not verdicts()[-1]
    monkeypatch.setattr(reduce, "SELLING_GATE_SIGMAS",
                        sigmas * reduce.SELLING_GATE_SIGMAS)
    monkeypatch.setattr(reduce, "SELLING_GATE_RELATIVE",
                        relative * reduce.SELLING_GATE_RELATIVE)
    monkeypatch.setattr(reduce, "_SELLING_DEPTH", depth)
    assert verdicts() == before


def test_the_volume_prefilter_never_decides_a_derivative_pair(monkeypatch):
    """Ten times the band pairs the same candidates; the metric test decides."""
    rng = np.random.default_rng(5)
    pairs = []
    for k, parent in enumerate(_random_lattices(12)):
        for index in (2, 3, 4):
            hs = ambiguity.hnf_matrices(index)
            child = ambiguity.transform_cell(parent, hs[k % len(hs)])
            for size in (0.0, 1e-3, 1e-2):
                scale = 1.0 + size * rng.standard_normal(3)
                pairs.append((parent, (*(np.asarray(child[:3]) * scale), *child[3:])))
    before = [ambiguity._derivative_transform(p, c) is not None for p, c in pairs]
    assert any(before) and not all(before)
    monkeypatch.setattr(ambiguity, "_DERIVATIVE_VOLUME_RTOL",
                        10.0 * ambiguity._DERIVATIVE_VOLUME_RTOL)
    assert [ambiguity._derivative_transform(p, c) is not None
            for p, c in pairs] == before


def _answer(search, system, **kwargs):
    peak_list, _cell = synthetic_peaks(system)
    got = search(peak_list, spec=spec_for(system), **kwargs)
    assert got.search_complete[system]
    if search is dichotomy.search_dichotomy:
        # more leaves than the shortest dedup interval below, so it binds
        assert got.stats[f"{system}.harvest"] > 2
    return [(c.centring, c.cell, c.n_indexed) for c in got.candidates]


@pytest.mark.parametrize("module, name, values", [
    (dichotomy, "DEDUP_EVERY", (2, 10**9)),
    (dichotomy, "MAX_DEPTH", (40, 200)),
    ])
def test_a_dichotomy_guard_moves_no_answer_of_a_finished_search(
        monkeypatch, module, name, values):
    systems = ("tetragonal", "hexagonal", "trigonal")
    before = [_answer(dichotomy.search_dichotomy, s) for s in systems]
    assert all(before)
    for value in values:
        monkeypatch.setattr(module, name, value)
        assert [_answer(dichotomy.search_dichotomy, s) for s in systems] == before


def test_how_many_systems_one_solve_takes_moves_no_answer(monkeypatch):
    """A base set of this list has at most 17² assignments, so 50 splits them."""
    before = _answer(search_trial_error, "tetragonal", probe=False)
    assert before
    solves = []
    solve = np.linalg.solve
    monkeypatch.setattr(np.linalg, "solve",
                        lambda a, b: solves.append(len(a)) or solve(a, b))
    for chunk in (50, 10**7):
        solves.clear()
        monkeypatch.setattr(trial_error, "SOLVE_CHUNK", chunk)
        after = _answer(search_trial_error, "tetragonal", probe=False)
        assert [(c, n) for c, _cell, n in after] == [(c, n) for c, _cell, n in before]
        for (_, got, _n), (_, want, _m) in zip(after, before):
            assert got == pytest.approx(want, rel=1e-9)
        assert (max(solves) <= 50) == (chunk == 50)


# --- lengths of a list, never what is in the answer ---------------------------

def test_how_far_and_how_many_tie_breakers_are_listed_moves_no_partner(monkeypatch):
    parent = (4.1566,) * 3 + (90.0,) * 3
    child = ambiguity.transform_cell(parent, np.diag([1, 1, 2]))
    _hkl, q = fom.predicted_lines(child, "triclinic", "P", LAM, 90.0)
    q = np.unique(np.round(q, 9))
    tt = np.degrees(2.0 * np.arcsin(LAM * np.sqrt(q) / 2.0))
    esd = q_esd_of_two_theta(tt, np.full_like(tt, 0.005), LAM)

    def partners():
        found = ambiguity.ambiguity_partners(parent, "cubic", "P", q, esd, LAM, 90.0,
                                             max_index=2)
        return [(p.cell, p.transformation, p.index, p.volume) for p in found], found

    before, full = partners()
    assert before
    for factor, many in ((1.0, 6), (2.0, 6), (1.5, 1), (1.5, 40)):
        monkeypatch.setattr(ambiguity, "AMBIGUITY_EXTEND_FACTOR", factor)
        monkeypatch.setattr(ambiguity, "MAX_DISCRIMINATING", many)
        now, listed = partners()
        assert now == before
        assert all(len(p.discriminating_reflections) <= many for p in listed)


def test_the_provisional_stream_length_is_read_by_the_stream_alone(monkeypatch):
    """The event carries the first cells of the unit's list, and the unit keeps its list."""
    peak_list, _cell = synthetic_peaks("tetragonal")

    def run():
        got = search_trial_error(peak_list, spec=spec_for("tetragonal"))
        return got.candidates, engines.provisional_payload(got.candidates)

    before, shown = run()
    monkeypatch.setattr(engines, "PROVISIONAL_STREAM_TOP", 1)
    after, one = run()
    assert [c.cell for c in after] == [c.cell for c in before]
    assert one == shown[:1]


def test_a_refusal_counts_every_reflection_it_does_not_name(monkeypatch):
    rows = np.arange(9)
    cp = SimpleNamespace(reflections=SimpleNamespace(
        hklm=[(h, 0, 0, 0) for h in range(1, 10)]))
    for shown in (cost.NAMED_REFLECTIONS, 2):
        monkeypatch.setattr(cost, "NAMED_REFLECTIONS", shown)
        text = cost._named(cp, rows)
        assert text.count("(") == shown
        assert text.endswith(f" and {9 - shown} more")


# --- numbers between rounding and the data -----------------------------------

def test_the_boundary_tie_sits_between_rounding_and_the_closest_lines():
    """Two settings a search reports for one lattice agree in Q far below the tie.

    The settings are the unimodular ones with entries in {-1, 0, 1}, the ones that
    separate a reduced cell from a conventional one.  (A basis sheared to angles
    near 0° loses more in its own cell parameters, and no engine returns one.)
    """
    cell = (8.875, 16.408, 7.137, 90.0, 93.84, 90.0)
    hkl = np.array([[h, k, m] for h in range(-3, 4) for k in range(-5, 6)
                    for m in range(-3, 4) if (h, k, m) != (0, 0, 0)])
    q = np.einsum("ni,ij,nj->n", hkl, np.asarray(reciprocal_metric_tensor(*cell)), hkl)
    rounding = 0.0
    for m in ambiguity._unit_unimodular()[::97]:
        other = reduce.cell_from_vectors(m @ reduce.lattice_vectors(cell))
        moved = hkl @ m.T
        q2 = np.einsum("ni,ij,nj->n", moved,
                       np.asarray(reciprocal_metric_tensor(*other)), moved)
        rounding = max(rounding, float(np.max(np.abs(q2 / q - 1.0))))
    # σ(Q)/Q at the finest σ(2θ) a laboratory quotes, 1e-4°, at the far end of the range
    tt = np.array([150.0])
    finest = float(q_esd_of_two_theta(tt, np.array([1e-4]), LAM)[0]
                   / q_of_two_theta(tt, LAM)[0])
    assert 100.0 * rounding < fom._BOUNDARY_RTOL < 0.01 * finest


@pytest.mark.parametrize("gap", [1.5, 30.0])
def test_the_gap_rule_moves_the_look_elsewhere_count_by_less_than_a_part_in_200(
        monkeypatch, gap):
    """A step it misreads is worth its own width over a FWHM, in a count of hundreds."""
    tt = np.arange(10.0, 100.0, 0.02)
    keep = np.ones(len(tt), dtype=bool)
    for lo, hi in ((20.0, 20.05), (38.0, 38.5), (60.0, 63.0)):
        keep &= (tt < lo) | (tt > hi)
    tt = tt[keep]
    fwhm = np.full(len(tt), 0.12)
    before = peaks._resolution_elements(tt, fwhm)
    monkeypatch.setattr(peaks, "TRIAL_GAP_STEPS", gap)
    assert peaks._resolution_elements(tt, fwhm) == pytest.approx(before, rel=0.01)
