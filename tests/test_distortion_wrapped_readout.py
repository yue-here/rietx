"""A landing displaced by a lattice translation reads as the structure it describes.

A child refined on its mode amplitudes can converge where the amplitudes put
some atoms a whole lattice translation (and, through the pairing, onto
another image of the same species) from their parent positions: the crystal,
the pattern and χ² are those of an ordinary landing, and the parameter vector
is not.  At fit close the fitted structure is decomposed as
``mode_amplitudes`` decomposes a child, read modulo the child lattice in the
record's frozen reference metric, and where that reading differs from the
parameters the block totals report it, with one ``info``.

Four checks, each able to fail:

* an exact construction: a statement whose amplitudes carry a lattice
  translation of two atoms reports the untranslated statement's totals to
  round-off, names both translations, and the suggestion's ``set_values``
  puts back a parameter vector with the same pattern;
* an ordinary landing reports its parameters bit for bit and no ``info``;
* the Γ1 strain (``reference_strain`` and its esd) is the same on a translated
  statement as on the plain one, with the parent edge stated off the reference;
* the reproducer the critical review measured (LaMnO₃ Cu Kα, 300 counts at
  the top, noise seed 7, the default parent-cell reference, the staged plan from
  block-sign starts): two starts land lattice-shifted, and their totals reproduce the unshifted landings'
  to 1e-4.
"""

from __future__ import annotations

import ast
import itertools
import re

import numpy as np
import pytest

import rietx as rx
import rietx.report.distortion as RD
from rietx.crystallography.representation import distortion as D
from rietx.schemas.structure import Structure
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_displacive_statement import (
    LAMNO3_T,
    at_parent,
    lamno3_child,
    lamno3_parent,
    neutron,
    simulate,
)
from tests.test_distortion_totals import amplitudes, with_amplitudes

CODE = "DISTORTION_LATTICE_SHIFTED"
AMP = "phases.0.distortion_modes.modes.{}.amplitude"
SCALE_ONLY = RefinementPlan(stages=[Stage("scale", ["phases.*.scale"])])
AMPS_TOO = RefinementPlan(stages=[Stage("all", ["phases.*.scale",
                                                "phases.*.distortion_modes.modes.*.amplitude"])])


def _statement():
    return D.displacive_statement(lamno3_parent(), lamno3_child(), LAMNO3_T)


def _lattice_step(phase, moves) -> np.ndarray:
    """The amplitude change that moves each listed atom j by the lattice vector ``moves[j]``.

    Exact where the modes span the listed atoms' allowed directions (LaMnO₃'s
    seven modes span La1's and O3's two and O4's three); the residual is asserted.
    """
    vectors = np.array([m.vectors for m in phase.distortion_modes.modes])  # (M, J, 3)
    target = np.zeros(vectors.shape[1:])
    for j, m in moves.items():
        target[j] = m
    flat = vectors.reshape(len(vectors), -1).T
    step, *_ = np.linalg.lstsq(flat, target.ravel(), rcond=None)
    assert np.abs(flat @ step - target.ravel()).max() < 1e-12
    return step


def _index(phase, label):
    (j,) = [j for j, a in enumerate(phase.atoms) if a.label == label]
    return j


def _fit(phase, data, plan):
    ref = rx.Refinement(Structure(phases=[phase]), neutron(), history=False)
    return ref, ref.fit(data, plan=plan)


def _norms(phase, amps):
    return [float(np.linalg.norm(np.asarray(amps)[m]))
            for m in RD.distortion_blocks(phase).values()]


def _shifted(code_rows):
    return [d for d in code_rows if d.code == CODE]


@pytest.fixture(scope="module")
def shifted_statement():
    """(the phase, its amplitudes, the same with La1 and O4 translated, the data, the two labels)."""
    st = _statement()
    phase = st.phase
    truth = amplitudes(phase)
    la, o4 = _index(phase, "La1"), _index(phase, "O4")  # 4c on a mirror; 8d, general
    step = _lattice_step(phase, {la: (1.0, 0.0, 0.0), o4: (0.0, 0.0, -1.0)})
    data = simulate(phase, seed=11)
    return phase, truth, truth + step, data, ("La1", "O4")


def test_a_lattice_translated_statement_reports_the_structure_it_describes(shifted_statement):
    phase, truth, shifted, data, (la, o4) = shifted_statement
    _, plain = _fit(with_amplitudes(phase, truth), data, SCALE_ONLY)
    ref, moved = _fit(with_amplitudes(phase, shifted), data, SCALE_ONLY)
    # the construction is the same crystal: one pattern, one χ²
    assert moved.statistics.chi2 == pytest.approx(plain.statistics.chi2, rel=1e-10)
    # positive arm: the parameters' own block norms are far from the truth's
    assert max(abs(a - b) for a, b in zip(_norms(phase, shifted), _norms(phase, truth))) > 1.0

    want = {t.irrep + str(t.k): t for t in plain.distortion_totals}
    for t in moved.distortion_totals:
        w = want[t.irrep + str(t.k)]
        assert t.a_tau == pytest.approx(w.a_tau, abs=1e-10)
        assert t.largest_displacement == pytest.approx(w.largest_displacement, abs=1e-10)
    (info,) = _shifted(moved.diagnostics)
    assert info.level == "info"
    assert f"{la} (1, 0, 0)" in info.message and f"{o4} (0, 0, -1)" in info.message

    # the suggestion's set_values call writes back the decomposed amplitudes: the
    # same pattern, and parameters whose own norms are the reported totals
    call = re.search(r"set_values\((\{.*?\})\)", info.suggestion)
    values = ast.literal_eval(call.group(1))
    back = np.array([values[AMP.format(i)] for i in range(len(truth))])
    np.testing.assert_allclose(back, truth, atol=1e-7)
    ref.set_values(values)
    y_back = np.asarray(ref.predict(np.asarray(moved.two_theta)))
    np.testing.assert_allclose(y_back, np.asarray(moved.y_calc), rtol=1e-9)


def test_the_message_glosses_its_two_terms_once(shifted_statement):
    # a reading with both translated atoms paired elsewhere: each term's gloss is
    # written once, however many atoms the message names
    phase, truth, _, _, (la, o4) = shifted_statement
    paths = [AMP.format(i) for i in range(len(truth))]
    reading = D.FittedReading(
        amplitudes=truth, linear_map=np.eye(len(truth)),
        shifted={_index(phase, la): (1, 0, 0), _index(phase, o4): (0, 0, -1)},
        repaired=(_index(phase, la), _index(phase, o4)), largest_pair_distance=0.5)
    info = RD._lattice_shifted(0, phase, dict(zip(paths, truth)), paths, reading)
    msg = info.message
    assert msg.count("child fractions") == 1
    assert msg.count("units of the child cell's edges") == 1
    assert msg.count("paired with another image of its species") == 2
    assert msg.count("to a reference site of its species other than its own") == 1
    assert f"{la} (1, 0, 0), paired" in msg and f"{o4} (0, 0, -1), paired" in msg


def test_an_ordinary_landing_reports_its_parameters_bit_for_bit(shifted_statement):
    phase, truth, _, data, _ = shifted_statement
    _, result = _fit(with_amplitudes(phase, truth), data, AMPS_TOO)
    params = {p.path: p.value for p in result.parameters}
    landed = np.array([params[AMP.format(i)] for i in range(len(truth))])
    assert [t.a_tau for t in result.distortion_totals] == _norms(phase, landed)
    assert not _shifted(result.diagnostics)


def test_a_freed_lattice_shifted_fit_carries_the_unshifted_esd_and_t2(shifted_statement):
    """Both starts converge onto one crystal, so the decomposed block and its esd agree."""
    phase, truth, shifted, data, _ = shifted_statement
    _, plain = _fit(with_amplitudes(phase, truth), data, AMPS_TOO)
    _, moved = _fit(with_amplitudes(phase, shifted), data, AMPS_TOO)
    assert _shifted(moved.diagnostics) and not _shifted(plain.diagnostics)
    for t, w in zip(moved.distortion_totals, plain.distortion_totals, strict=True):
        assert t.a_tau == pytest.approx(w.a_tau, abs=1e-6)
        assert t.esd == pytest.approx(w.esd, rel=1e-4)
        assert t.t2 == pytest.approx(w.t2, rel=1e-4)


def test_the_lattice_shift_map_leaves_the_parent_strain_alone(shifted_statement):
    """A' = M·A + b moves amplitudes, never the Γ1 strain, which is read off the parent cell.

    The parent edges are stated a further 1 % off the statement's, so the
    strain is 0.0193 (the statement's own 0.0093, compounded) and a leak of
    the map into it would show.  The translated and the
    plain statement report the same strain on every block, and it is
    ``distortion.reference_strain`` of the stated phase.
    """
    phase, truth, shifted, data, _ = shifted_statement
    cell = phase.parent_cell.cell
    edges = {"phases.0.parent_cell.cell.a": 1.01 * cell.a.value}  # b and c are tied to it

    def fit(amps):
        ref = rx.Refinement(Structure(phases=[with_amplitudes(phase, amps)]), neutron(),
                            history=False)
        ref.set_values(edges)  # the verb that re-derives the child's cell
        return ref, ref.fit(data, plan=SCALE_ONLY)

    base = D.reference_strain(phase)
    ref, plain = fit(truth)
    want = D.reference_strain(ref.structure.phases[0])
    assert want == pytest.approx(tuple((1.0 + e) * 1.01 - 1.0 for e in base), abs=1e-12)
    assert min(want) > 0.019  # positive arm: a strain to leak
    _, moved = fit(shifted)
    assert _shifted(moved.diagnostics) and not _shifted(plain.diagnostics)
    assert moved.distortion_totals
    for t, w in zip(moved.distortion_totals, plain.distortion_totals, strict=True):
        assert t.reference_strain == pytest.approx(want, abs=1e-12)
        assert t.reference_strain == w.reference_strain
        assert t.reference_strain_esd == w.reference_strain_esd


# --------------------------------------------------------------------------
# the reproducer (critical review of 2026-12-03: 2 of 8 block-sign starts)
# --------------------------------------------------------------------------

def _cu_pattern(peak: float, noise_seed: int):
    """The review's reproducer, at the default parent-cell reference.

    LaMnO₃ Cu Kα, 300 counts at the top, noise seed 7: two of the eight
    block-sign starts land lattice-shifted (++- and -++), each at a χ² equal
    to an unshifted landing's.  Lattice-shifted starts occur under both
    ``reference="parent"`` and ``"average"`` at similar rates (a sweep of
    960 fits over both references, 300/1000/3000 counts and seeds 1-20 found
    20 of 480 and 18 of 480); seed 4, where the review first measured them in
    the Γ-average metric, simply gives none at the default.
    """
    parent, truth = lamno3_parent(), lamno3_child()
    st_truth = D.displacive_statement(parent, truth, LAMNO3_T)
    inst = rx.Instrument.bragg_brentano(radiation="CuKa")
    inst.source.dispersion = rx.Dispersion()   # declared: the default, on (pinned numbers)
    tt = np.arange(15.0, 90.0, 0.02)
    y = np.asarray(rx.Refinement(Structure(phases=[st_truth.phase]), inst, history=False)
                   .predict(tt))
    y = y / y.max() * peak + peak / 30.0
    counts = np.random.default_rng(noise_seed).poisson(y).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=counts.tolist(),
                          sigma=np.sqrt(np.maximum(counts, 1.0)).tolist())
    start = D.displacive_statement(parent, at_parent(parent, truth, LAMNO3_T), LAMNO3_T)
    return start.phase, inst, data


def _class_start(seed_vec, signs):
    """One start per block-sign class: M2+ (mode 2), R5+ (3, 4) and R4+ (6) flipped by ``signs``."""
    v = np.array(seed_vec, dtype=float)
    v[2] *= signs[0]
    v[3:5] *= signs[1]
    v[6] *= signs[2]
    return v


# Fast tier, though eight staged fits (~4-5 s locally, three runs): it is the acceptance row
# the change answers to, on synthetic data.
def test_the_two_lattice_shifted_starts_reproduce_their_unshifted_landings():
    phase, inst, data = _cu_pattern(300.0, 7)
    seed_vec = amplitudes(phase)
    landed = {}
    for signs in itertools.product([1, -1], repeat=3):
        ref = rx.Refinement(Structure(phases=[phase]), inst, history=False)
        ref.set_values({AMP.format(i): float(v)
                        for i, v in enumerate(_class_start(seed_vec, signs))})
        result = ref.fit(data, plan=rx.RefinementPlan.mccusker_structural())
        assert result.status == "converged"
        landed[signs] = result
    shifted = {s for s, r in landed.items() if _shifted(r.diagnostics)}
    # positive arm: these two land lattice-shifted, their parameters' norms reaching 9 Å and more
    assert shifted == {(1, 1, -1), (-1, 1, 1)}
    for s in shifted:
        params = {p.path: p.value for p in landed[s].parameters}
        amps = np.array([params[AMP.format(i)] for i in range(len(seed_vec))])
        assert max(_norms(phase, amps)) > 9.0
    for s, partner in (((1, 1, -1), (-1, 1, -1)), ((-1, 1, 1), (1, 1, 1))):
        for t, w in zip(landed[s].distortion_totals, landed[partner].distortion_totals,
                        strict=True):
            assert t.a_tau == pytest.approx(w.a_tau, abs=1e-4)
            assert t.esd == pytest.approx(w.esd, rel=1e-3)
            assert t.largest_displacement == pytest.approx(w.largest_displacement, abs=1e-4)
