"""How far two magnetic models differ in the channels a fit left out (#2542).

A cut can hold the line that decides between two magnetic models, and the
ranking then rests on the rest of the pattern without saying so.  For each
rival of :func:`~rietx.strategy.magnetic.solve_magnetic`'s leading class this
module sums

    D = Σ_i ((y_i^rival − y_i^leader) / σ_i)²

once over the channels left out and once over the channels fitted, y being the
**phases'** calculated intensity.  It is a number: nothing here has a
threshold, warns, or moves a rank.

**Left out** is every channel of the pattern the fit did not take: excluded
regions, channels outside ``two_theta_limits``, and channels dropped because
their σ is zero or below.

**The background is not in it.**  No fitted channel holds the refined
background inside a cut, so two fits can differ there for reasons that have
nothing to do with magnetism.

**σ in a channel left out never comes from that channel** (:func:`sigma_left_out`).
Dead channels read zero counts, whose Poisson σ is a floor and not a weight.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..schemas.instrument import BackgroundChebyshev
from ..schemas.pattern import PatternData


@dataclass(frozen=True)
class ReflectionDifference:
    """One line position's part of :attr:`RivalDifference.left_out`.

    The reflections of one d-spacing are one line, whatever hkl each class
    lists them under, because two classes can be stated in different cells and
    in groups that split the same line differently.  Each left-out channel's
    ((y_rival − y_leader)/σ)² is shared among the lines drawn there in
    proportion to how much each one's whole intensity differs between the two
    models, so the parts add up to the total, and a line on which the models
    agree gets almost none.

    Attributes
    ----------
    hkl
        The leading model's strongest reflection at that d-spacing, or the rival's
        where the leading model has none there.
    line
        The place of the emission line in the source's list. 0 is the primary line.
    two_theta
        Where the model draws the line, in degrees.
    left_out
        This line's share of ``RivalDifference.left_out``.
    cell_of
        The ``class_index`` of the model whose cell ``hkl`` refers to.
    phase
        The name of the phase the line belongs to, as the nuclear fit has it. Where
        another phase has that name too, the phase's place in the list is added.
    """

    hkl: tuple[int, int, int]
    line: int
    two_theta: float
    left_out: float
    #: a :attr:`~rietx.strategy.magnetic.MagneticTrial.class_index`: the
    #: leader's, or the rival's for a line the leader does not list
    cell_of: int
    #: It equals
    #: :attr:`~rietx.strategy.magnetic.MagneticSolution.phase` for a line of
    #: the solved phase alone, whose supercell carries a longer name at k ≠ 0.
    #: Another phase the fit holds, which two models can also refine
    #: differently, takes its index too where a second one has its name
    phase: str


@dataclass(frozen=True)
class RivalDifference:
    """How far one class's calculated pattern is from the leading class's.

    ``left_out`` and ``fitted`` are Σ((y_rival − y_leader)/σ)², y the phases'
    calculated
    intensity without the background, both models as they were ranked.  A
    ``left_out`` that is large beside ``fitted`` says the cut holds channels
    that separate the two models, and ``reflections`` names them.

    **A small number does not show that the cut was harmless.**  It compares
    two models with each other and neither with the data, so a line that every
    listed model gets wrong in the same way is not in it.  Neither number is a
    χ² or a ΔBIC, and nothing is ranked by them.

    σ in a fitted channel is the fit's.  In a channel left out it is
    :func:`sigma_left_out`'s, never the channel's own.

    Attributes
    ----------
    leader
        The ``class_index`` of the leading model, the one compared with.
    left_out
        The squared difference between the two calculated patterns, each point
        divided by its σ, summed over the points the fit left out. It has no unit
        and is not a χ².
    fitted
        The same sum over the points the fit used.
    n_left_out
        How many points the fit left out.
    n_fitted
        How many points the fit used.
    reflections
        The lines that ``left_out`` comes from, largest share first.
    """

    #: the eligible class with the highest ΔBIC
    leader: int
    left_out: float
    fitted: float
    n_left_out: int
    n_fitted: int
    reflections: tuple[ReflectionDifference, ...]


def sigma_left_out(x_fit, y_fit, sigma_fit, x_out, y_out) -> np.ndarray:
    """σ at the channels ``x_out`` a fit left out, from its fitted channels.

    ``y_fit`` and ``sigma_fit`` are the calculated intensity and σ of the
    fitted channels ``x_fit`` (ascending); ``y_out`` is the intensity expected
    at ``x_out``.  Two steps:

    1. The variance of a count is linear in its expectation, plus a constant
       where a background was subtracted or a scale applied, so
       v = a + b·y with a, b ≥ 0 is fitted to σ² over all the fitted channels,
       by the largest Σ(σ²·ln v − v).  That is the Poisson form of a
       quasi-likelihood, which asks only for the relation between a mean and
       its variance (Wedderburn, 1974, Biometrika 61, 439).  It has one
       maximum, and a dead channel (zero counts, σ = 1) is one channel in it,
       where weights of 1/σ² would let it outweigh the rest.
    2. That law is scaled by the median ratio of σ² to it over the fitted
       channels within :data:`~rietx.report.fit_range.CUT_WINDOW_DEG` of the
       cut, interpolated linearly from one side to the other and constant past
       the pattern's fitted ends, because the counting time and the number of
       detectors behind a channel can change with angle.  A median, since one
       dead channel kept beside the cut would otherwise scale all of it.

    No value is below the smallest σ among the fitted channels.  Dead channels
    that fill more than half of that window still set the scale.

    Measured by hiding 4° windows of five public patterns that state their σ
    (two BT-1, two HB-2A, one 11-BM), each also with its background taken off:
    the file's σ² over this one had a median of 0.98-1.01 and lay between 0.53
    and 2.8 for 98 % of the hidden channels, where σ interpolated across the
    window was up to 18 times too small in σ² under peaks.  Untested beyond
    them.  A summed difference on a simulated pattern (12 noise draws) was
    within 6 % of the one at the known σ on a background of 40 counts, and 1.3
    to 1.9 times it on one of 4, where the fits themselves weight by √counts.
    """
    from scipy.optimize import minimize_scalar

    from ..report.fit_range import CUT_WINDOW_DEG

    x_fit, x_out = (np.asarray(v, dtype=np.float64) for v in (x_fit, x_out))
    var = np.asarray(sigma_fit, dtype=np.float64) ** 2
    floor = float(var.min())
    y = np.maximum(np.asarray(y_fit, dtype=np.float64), 0.0)
    # at the maximum Σv = Σσ², so one number is left to find: b·y's share of it
    mean = float(var.mean())
    shape = y / y.mean() if y.any() else np.ones_like(y)

    def law_at(share: float, of: np.ndarray) -> np.ndarray:
        return mean * ((1.0 - share) + share * of)

    share = float(minimize_scalar(
        lambda f: -np.sum(var * np.log(law_at(f, shape))),
        bounds=(0.0, 1.0), method="bounded").x)
    ratio = var / np.maximum(law_at(share, shape), floor)
    scale = np.empty(x_out.size)
    after = np.searchsorted(x_fit, x_out)    # one value per cut
    for i in np.unique(after):
        inside = after == i
        sides = []
        if i > 0:
            near = np.searchsorted(x_fit, x_fit[i - 1] - CUT_WINDOW_DEG)
            sides.append((x_fit[i - 1], np.median(ratio[near:i])))
        if i < x_fit.size:
            near = np.searchsorted(x_fit, x_fit[i] + CUT_WINDOW_DEG, side="right")
            sides.append((x_fit[i], np.median(ratio[i:near])))
        scale[inside] = np.interp(x_out[inside], *zip(*sides))
    expected = np.maximum(np.asarray(y_out, dtype=np.float64), 0.0)
    law = law_at(share, expected / y.mean() if y.any() else np.ones_like(expected))
    return np.sqrt(np.maximum(law * scale, floor))


class _Curves:
    """One fitted trial's phase intensity on every channel of the pattern."""

    def __init__(self, trial, grid: PatternData):
        from ..model.forward import compile_model
        from ..params.vector import ParameterTable

        structure = trial._refinement.fitted_structure
        # the background is no part of the answer, and a measured one need not
        # reach the channels left out
        instrument = trial._refinement.fitted_instrument.model_copy(update={
            "background": BackgroundChebyshev()})
        table = ParameterTable(structure, instrument)
        self.values = table.decode(table.x0())
        self.model = compile_model(structure, instrument, grid)
        self.y = np.asarray(self.model.bragg_component(self.values),
                            dtype=np.float64)
        #: the declared sharp peaks: no phase's, so not in ``y``
        self.declared = np.asarray(self.model.extra_peak_curve(self.values),
                                   dtype=np.float64)
        self.index = trial.class_index
        #: each phase's cell before any fit, the parent's exactly
        self.stated = [p.cell.lengths_angles() for p in trial._stated.phases]

    def reflections(self, wanted: np.ndarray) -> list[tuple]:
        """``(phase, emission line, d, hkl, 2θ, first channel, profile)`` of
        every reflection whose window holds a ``wanted`` channel, a phase's two
        width families apart.  ``d`` is taken in the stated cell, where one line
        of the parent is one d in every class."""
        from ..crystallography.lattice import d_spacings
        from ..crystallography.symmetry import reflection_label_row

        m, v = self.model, self.values
        sl = v["instrument.geometry.axial_sl"]
        hl = v["instrument.geometry.axial_hl"]
        before = np.concatenate([[0], np.cumsum(wanted)])
        out: list[tuple] = []
        for ip, cp in enumerate(m.phases):
            hkls = [tuple(int(h) for h in reflection_label_row(row))
                    for row in cp.reflections.hklm]
            if not hkls:
                continue
            d = d_spacings(np.asarray(hkls), *self.stated[ip])
            for component in (0, 1):
                if component and cp.batch_mag is None:
                    continue
                win = cp.win if component == 0 else cp.win_mag
                peaks = m.phase_peaks(ip, v, component=component)
                boxes, tails = m.box_widths(v, peaks), m.tail_extents(v, peaks)
                for il, (pos, w1, w2, inten) in enumerate(peaks):
                    for k in range(len(pos)):
                        i0, i1 = int(win[il, k, 0]), int(win[il, k, 1])
                        if i1 <= i0 or before[i1] == before[i0]:
                            continue
                        prof = m._reflection_profile(
                            cp, il, k, pos[k], w1[k], w2[k], sl, hl,
                            component=component,
                            box=None if boxes is None else boxes[il][k],
                            tail=None if tails is None else tails[il][k])
                        out.append((ip, il, float(d[k]), hkls[k], float(pos[k]),
                                    i0, float(inten[k]) * np.asarray(prof)))
        return out


def _by_line(rival: _Curves, leader: _Curves, rival_lines: list[tuple],
             leader_lines: list[tuple], left_out: np.ndarray,
             weighted: np.ndarray, names: Sequence[str]
             ) -> tuple[ReflectionDifference, ...]:
    """``weighted`` (((y_rival − y_leader)/σ)² per channel) shared out over the
    left-out channels as :class:`ReflectionDifference` says."""
    drawn = sorted([(*r[:3], 0, r) for r in leader_lines]
                   + [(*r[:3], 1, r) for r in rival_lines],
                   key=lambda e: e[:4])
    lines: list[list] = []
    for entry in drawn:
        last = lines[-1][-1] if lines else None
        # one d to rounding: both stated cells are the parent's
        if (last is not None and last[:2] == entry[:2]
                and math.isclose(last[2], entry[2])):
            lines[-1].append(entry)
        else:
            lines.append([entry])
    spans = []
    total = np.zeros(left_out.size)
    for members in lines:
        lo = min(r[5] for *_k, r in members)
        hi = max(r[5] + r[6].size for *_k, r in members)
        net = np.zeros(hi - lo)
        for _ip, _il, _d, of_rival, r in members:
            net[r[5] - lo:r[5] - lo + r[6].size] += r[6] if of_rival else -r[6]
        net = np.abs(net)
        total[lo:hi] += net
        spans.append((members, lo, hi, net))
    per_unit = np.divide(np.where(left_out, weighted, 0.0), total,
                         out=np.zeros(left_out.size), where=total > 0.0)
    found = []
    for members, lo, hi, net in spans:
        part = float(np.sum(per_unit[lo:hi] * net))
        if part <= 0.0:
            continue
        ip, il, _d, of_rival, r = min(
            members, key=lambda e: (e[3], -float(e[4][6].sum())))
        found.append(ReflectionDifference(
            hkl=r[3], line=il, two_theta=r[4], left_out=part,
            cell_of=rival.index if of_rival else leader.index,
            phase=names[ip]))
    return tuple(sorted(found, key=lambda r: (-r.left_out, r.two_theta)))


def rival_differences(trials, leader, data: PatternData,
                      limits: tuple[float, float] | None,
                      names: Sequence[str] | None = None
                      ) -> dict[int, RivalDifference]:
    """``class_index → RivalDifference`` for every refined trial but ``leader``.

    ``trials`` are fits of ``data`` under ``limits``, each still holding its
    refinement.  ``names`` are the phases' names in the nuclear fit, in order,
    for :attr:`ReflectionDifference.phase`; without them the leader's own
    stand, which at k ≠ 0 name the solved phase as its supercell.  Empty when
    the fit left no channel out.
    """
    from ..project import fitted_mask

    fitted = fitted_mask(data, limits)
    left_out = ~fitted
    rivals = [t for t in trials if t.status == "refined" and t is not leader]
    if not left_out.any() or not rivals:
        return {}
    x = data.tt()
    # the channels alone: no count and no σ of the pattern reaches the models
    grid = PatternData(two_theta=x.tolist(), intensity=[0.0] * x.size)
    lead = _Curves(leader, grid)
    names = names or [p.name for p in leader._stated.phases]
    lead_reflections = lead.reflections(left_out)

    result = leader._result
    background = np.asarray(result.y_background, dtype=np.float64)
    sigma = np.empty(x.size)
    sigma[fitted] = result.sig()
    sigma[left_out] = sigma_left_out(
        x[fitted], np.asarray(result.y_calc, dtype=np.float64), sigma[fitted],
        x[left_out],
        np.interp(x[left_out], x[fitted], background)
        + lead.y[left_out] + lead.declared[left_out])

    # The background is interpolated even where a declared hump or a measured
    # blank says what it is inside the cut: with one of 1000-5000 counts on 40
    # there, the summed difference read 1.2 to 2.2 times too large.
    out: dict[int, RivalDifference] = {}
    for trial in rivals:
        curves = _Curves(trial, grid)
        weighted = ((curves.y - lead.y) / sigma) ** 2
        out[trial.class_index] = RivalDifference(
            leader=leader.class_index,
            left_out=float(weighted[left_out].sum()),
            fitted=float(weighted[fitted].sum()),
            n_left_out=int(left_out.sum()), n_fitted=int(fitted.sum()),
            reflections=_by_line(curves, lead, curves.reflections(left_out),
                                 lead_reflections, left_out, weighted, names))
    return out
