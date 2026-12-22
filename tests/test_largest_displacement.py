"""``largest_displacement``: the largest atomic shift of a mode block, tested against two hand values.

``report.distortion._largest_displacement`` is the figure ISODISPLACE prints
beside a mode: "the magnitude of the largest displacement experienced by any of
the atoms affected by the mode" (Campbell, Stokes, Tanner & Hatch 2006, *J.
Appl. Cryst.* **39**, 607, the worked mode-label example).  rietx reports it in
Å, in the record's reference metric, beside the amplitude A_τ (Perez-Mato,
Orobengoa & Aroyo 2010, *Acta Cryst.* A66, 558, eqs. 5–7), which is a different
quantity: A_τ sums over a primitive cell, the largest displacement is one atom's.

Two values, each worked by hand and independent of the code:

* **I4/mcm, R4+ tilt** of a cubic perovskite (cell a√2 × a√2 × 2a).  Only O2
  moves, by δ·(−1, −1, 0) in child fractions, so its shift is δ·√2·a·√2 = 2aδ Å
  and the ratio to A_τ = 4aδ is exactly ½ (four O2 per primitive cell).
* **NaTaO₃ P4/mbm at 843 K** (Kennedy, Prodjosantoso & Howard 1999, *J. Phys.:
  Condens. Matter* **11**, 6319, Table 1: a = 5.5503 Å, O2 at x = 0.2741, so
  u = 0.0241), stated from its cubic parent with ``reference="parent"``: the
  shift is u·a·√2 = 0.0241 × 5.5503 × √2 = 0.189168 Å.

The positive arm shows the check can fail: ``reference="average"``, the default
before 2026-12-04, reads 0.189311 Å, and the child's fractional shift without
any metric is unitless (0.034).  A 1e-6 Å bar separates both from the hand
value.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from rietx.crystallography.representation import distortion as D
from rietx.report import distortion as R

from .test_displacive_statement import (
    NATAO3_A,
    NATAO3_GROUP,
    NATAO3_T,
    NATAO3_U,
    natao3_child,
    natao3_parent,
)
from .test_distortion_modes import A_CUBIC, _i4mcm

BAR = 1e-6  # Å


def _largest_and_amplitude(parent, child, transform, reference):
    record = D.displacive_statement(parent, child, transform, seed=0.0,
                                    reference=reference).phase.distortion_modes
    amps = [m.amplitude.value for m in record.modes]
    largest = R._largest_displacement(record, list(range(len(amps))), amps)
    return record, amps, largest, float(np.linalg.norm(amps))


def test_the_i4mcm_r4_tilt_moves_o2_by_2a_delta_and_half_of_a_tau():
    delta = 0.01
    parent, child, transform = _i4mcm(delta)
    _, _, largest, a_tau = _largest_and_amplitude(parent, child, transform, "parent")
    assert largest == pytest.approx(2 * A_CUBIC * delta, abs=BAR)
    assert a_tau == pytest.approx(4 * A_CUBIC * delta, abs=BAR)
    assert largest / a_tau == pytest.approx(0.5, abs=1e-9)


@NATAO3_GROUP
def test_natao3_p4mbm_largest_displacement_is_u_a_root_two():
    hand = NATAO3_U * NATAO3_A * math.sqrt(2.0)
    assert hand == pytest.approx(0.189168, abs=5e-7)  # the hand arithmetic, as printed
    _, _, largest, a_tau = _largest_and_amplitude(
        natao3_parent(), natao3_child(), NATAO3_T, "parent")
    assert largest == pytest.approx(hand, abs=BAR)
    assert largest / a_tau == pytest.approx(0.5, abs=1e-4)


@NATAO3_GROUP
def test_the_hand_value_separates_the_wrong_reference_and_the_metric_free_figure():
    """Positive arm: the bar of 1e-6 Å fails on both wrong readings of the same mode."""
    hand = NATAO3_U * NATAO3_A * math.sqrt(2.0)
    _, _, average, _ = _largest_and_amplitude(
        natao3_parent(), natao3_child(), NATAO3_T, "average")
    assert average == pytest.approx(0.189311, abs=5e-7)
    assert abs(average - hand) > BAR
    record, amps, _, _ = _largest_and_amplitude(
        natao3_parent(), natao3_child(), NATAO3_T, "parent")
    # the same vectors summed in child fractions, no metric: unitless
    v = np.array([m.vectors for m in record.modes], dtype=np.float64)
    fractional = float(np.max(np.linalg.norm(np.tensordot(np.asarray(amps), v, axes=1), axis=1)))
    assert abs(fractional - hand) > BAR
