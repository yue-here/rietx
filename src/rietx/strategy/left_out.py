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

**The background is not in it.**  No datum holds the background inside a cut,
so two fits can differ there for reasons that have nothing to do with
magnetism.

**σ in a channel left out never comes from that channel** (:func:`sigma_left_out`).
Dead channels read zero counts, whose Poisson σ is a floor and not a weight.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..schemas.instrument import BackgroundChebyshev
from ..schemas.pattern import PatternData


@dataclass(frozen=True)
class ReflectionDifference:
    """One reflection's part of :attr:`RivalDifference.left_out`.

    Each left-out channel's ((y_rival − y_leader)/σ)² is shared among the
    reflections drawn there in proportion to how much each one's own intensity
    differs between the two models, so the parts add up to the total, and
    overlapped reflections whose differences cancel get almost none.
    """

    hkl: tuple[int, int, int]
    #: the emission line's index, 0 the primary
    line: int
    #: where the model draws it, ° 2θ
    two_theta: float
    #: its part of :attr:`RivalDifference.left_out`
    left_out: float
    #: the :attr:`~rietx.strategy.magnetic.MagneticTrial.class_index` of the
    #: model whose cell ``hkl`` is stated in: the leader's, or the rival's for
    #: a reflection the leader does not draw there under that hkl
    cell_of: int


@dataclass(frozen=True)
class RivalDifference:
    """How far one class's calculated pattern is from the leading class's.

    ``left_out`` and ``fitted`` are Σ((y_rival − y_leader)/σ)² over the
    channels the fit left out and over those it took, y the phases' calculated
    intensity without the background, both models as they were ranked.  A
    ``left_out`` that is large beside ``fitted`` says the cut holds channels
    that separate the two models, and ``reflections`` names them, largest first.

    **A small number does not show that the cut was harmless.**  It compares
    two models with each other and neither with the data, so a line that every
    listed model gets wrong in the same way is not in it.  Neither number is a
    χ² or a ΔBIC, and nothing is ranked by them.

    σ in a fitted channel is the fit's.  In a channel left out it is
    :func:`sigma_left_out`'s, never the channel's own.
    """

    #: ``class_index`` of the leading class, the eligible one with the highest ΔBIC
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
    at ``x_out``.  Two steps, neither with a chosen number in it:

    1. The variance of a count is linear in its expectation, plus a constant
       where a background was subtracted or a scale applied, so
       σ² = a + b·y with a, b ≥ 0 is fitted over all the fitted channels, each
       weighted by 1/σ² (a relative misfit).
    2. That law is scaled by the ratio of σ² to it at the fitted channels on
       either side, interpolated linearly across the cut and constant past the
       pattern's fitted ends, because the counting time and the number of
       detectors behind a channel can change with angle.

    No value is below the smallest σ among the fitted channels.

    The two channels beside a cut bring their own counting scatter into it,
    1/√counts of σ² each.  Measured by hiding 4° windows of five public patterns
    that state their σ (two BT-1, two HB-2A, one 11-BM, each also with its
    background taken off), the file's σ² over this one had a median of
    0.98-1.04 and lay between 0.38 and 3.1 for 98 % of the hidden channels; σ
    interpolated across the window was up to 18 times too small in σ² under
    peaks.  Untested beyond them.
    """
    from scipy.optimize import nnls

    var = np.asarray(sigma_fit, dtype=np.float64) ** 2
    floor = float(var.min())
    y = np.maximum(np.asarray(y_fit, dtype=np.float64), 0.0)
    (a, b), _ = nnls(np.column_stack([np.ones_like(y), y]) / var[:, None],
                     np.ones_like(y))
    ratio = np.interp(x_out, x_fit, var / np.maximum(a + b * y, floor))
    law = a + b * np.maximum(np.asarray(y_out, dtype=np.float64), 0.0)
    return np.sqrt(np.maximum(law * ratio, floor))


class _Curves:
    """One fitted trial's phase intensity on every channel of the pattern."""

    def __init__(self, trial, grid: PatternData):
        from ..model.forward import compile_model
        from ..params.vector import ParameterTable

        structure = trial._refinement.fitted_structure
        # The background is no part of the answer, and a measured one need not
        # reach the channels left out; nor is a declared peak a phase's.
        instrument = trial._refinement.fitted_instrument.model_copy(update={
            "background": BackgroundChebyshev(), "extra_components": []})
        table = ParameterTable(structure, instrument)
        self.values = table.decode(table.x0())
        self.model = compile_model(structure, instrument, grid)
        self.y = np.asarray(self.model.bragg_component(self.values),
                            dtype=np.float64)

    def reflections(self, wanted: np.ndarray) -> dict:
        """``(phase, hkl, line) → (2θ, first channel, profile)`` of every
        reflection whose window holds a ``wanted`` channel, a phase's two
        width families summed."""
        from ..crystallography.symmetry import reflection_label_row

        m, v = self.model, self.values
        sl = v["instrument.geometry.axial_sl"]
        hl = v["instrument.geometry.axial_hl"]
        before = np.concatenate([[0], np.cumsum(wanted)])
        out: dict = {}
        for ip, cp in enumerate(m.phases):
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
                        hkl = tuple(int(h) for h in
                                    reflection_label_row(cp.reflections.hklm[k]))
                        out.setdefault((ip, hkl, il), []).append(
                            (float(pos[k]), i0,
                             float(inten[k]) * np.asarray(prof)))
        return out


def _by_reflection(rival: dict, leader: dict, rival_index: int,
                   leader_index: int, x: np.ndarray, left_out: np.ndarray,
                   weighted: np.ndarray) -> tuple[ReflectionDifference, ...]:
    """``weighted`` (((y_rival − y_leader)/σ)² per channel) shared out over the
    left-out channels as :class:`ReflectionDifference` says.  ``rival`` and
    ``leader`` are each model's :meth:`_Curves.reflections`.

    A reflection of the rival is the leader's where both give it one hkl and
    line and the rival draws it inside the leader's window.  Two classes can be
    stated in different magnetic cells, where one hkl is two reflections.
    """
    n = x.size
    rows = {("leader", *key): [parts[0][0], leader_index, key,
                               [(i0, -p) for _pos, i0, p in parts]]
            for key, parts in leader.items()}
    for key, parts in rival.items():
        pieces = [(i0, p) for _pos, i0, p in parts]
        row = rows.get(("leader", *key))
        at = int(np.searchsorted(x, parts[0][0]))
        if row is not None and any(i0 <= at <= i0 + p.size for i0, p in row[3]):
            row[3].extend(pieces)
        else:
            rows[("rival", *key)] = [parts[0][0], rival_index, key, pieces]
    spans = []
    total = np.zeros(n)
    for two_theta, index, key, parts in rows.values():
        lo = min(i0 for i0, _p in parts)
        hi = max(i0 + p.size for i0, p in parts)
        delta = np.zeros(hi - lo)
        for i0, p in parts:
            delta[i0 - lo:i0 - lo + p.size] += p
        delta = np.abs(delta)
        total[lo:hi] += delta
        spans.append((two_theta, index, key, lo, hi, delta))
    per_unit = np.divide(np.where(left_out, weighted, 0.0), total,
                         out=np.zeros(n), where=total > 0.0)
    found = [ReflectionDifference(
        hkl=key[1], line=key[2], two_theta=two_theta,
        left_out=float(np.sum(per_unit[lo:hi] * delta)), cell_of=index)
        for two_theta, index, key, lo, hi, delta in spans]
    return tuple(sorted((r for r in found if r.left_out > 0.0),
                        key=lambda r: (-r.left_out, r.two_theta)))


def rival_differences(trials, leader, data: PatternData,
                      limits: tuple[float, float] | None
                      ) -> dict[int, RivalDifference]:
    """``class_index → RivalDifference`` for every refined trial but ``leader``.

    ``trials`` are fits of ``data`` under ``limits``, each still holding its
    refinement.  Empty when the fit left no channel out.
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
    lead_reflections = lead.reflections(left_out)

    result = leader._result
    background = np.asarray(result.y_background, dtype=np.float64)
    sigma = np.empty(x.size)
    sigma[fitted] = result.sig()
    sigma[left_out] = sigma_left_out(
        x[fitted], np.asarray(result.y_calc, dtype=np.float64), sigma[fitted],
        x[left_out],
        np.interp(x[left_out], x[fitted], background) + lead.y[left_out])

    out: dict[int, RivalDifference] = {}
    for trial in rivals:
        curves = _Curves(trial, grid)
        weighted = ((curves.y - lead.y) / sigma) ** 2
        out[trial.class_index] = RivalDifference(
            leader=leader.class_index,
            left_out=float(weighted[left_out].sum()),
            fitted=float(weighted[fitted].sum()),
            n_left_out=int(left_out.sum()), n_fitted=int(fitted.sum()),
            reflections=_by_reflection(
                curves.reflections(left_out), lead_reflections,
                trial.class_index, leader.class_index, x, left_out, weighted))
    return out
