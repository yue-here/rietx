"""A Pawley fit whose background is found under a penalty on the intensities (WP-2368).

Where reflections crowd, free Pawley intensities bounded at zero can stand in
for the background, which falls at almost no cost in χ².  Wright (2004, Z.
Kristallogr. 219, 791, p. 794) adds a term w·χ²_R·ΣI²/ΣI₀² to χ² for it.
``Refinement.fit(pawley_intensity_penalty=w)`` runs three fits of the plan, all
from the state the call starts in:

1. the plan as it stands, whose χ² is χ²_R (:func:`_chi2`);
2. the plan with the penalty in every stage's rows
   (``CompiledModel.build_pawley_restraint``), I₀ being the first fit's
   intensities;
3. the plan with the background held at the curve the second fit found, and no
   penalty.  This one is the answer.

χ²_R and ΣI₀² both come from the first fit, so a weight names one function
whatever the plan.  Read from each stage's start, ΣI₀² fell as the penalty
shrank the intensities, and one weight penalised more in three stages than in
one (``docs/wp/2368-probe/penalty_scale.py``).

The third is what keeps the penalty out of the answer.  In the WP's first probe,
which read I₀ at each stage's start, a penalty left on moved the simulated cells
by a median 3.2 and at worst 17.7 of their esds; held and refitted, by 0.9 and
4.5, as with the true background held (the WP, § Part B).

The first two are the package's own fits.  They run on copies, so the history
gains no node from them, and they emit no event.  The third is made of verbs a
caller has: the values are a ``set_value`` step, the hold a ``set_vary`` one,
then the plan's stages, then the caller's own settings back.  So a checkout, a
replay and a project need nothing new, and no document gains a field but
the result (:class:`~rietx.schemas.results.PawleyIntensityPenalty`).
"""

from __future__ import annotations

import math
import numbers
from typing import TYPE_CHECKING

import numpy as np

from .. import _writer, runs
from ..history.events import _attach_progress, as_event_stream
from ..model.components import COMPONENT_AGGREGATE
from ..optimize.cancel import RefinementCancelled
from ..schemas.results import PawleyIntensityPenalty

if TYPE_CHECKING:
    from ..refine import Refinement
    from ..schemas.pattern import PatternData
    from ..schemas.results import RefinementResult
    from .staged import RefinementPlan


def check_pawley_intensity_penalty(value: object, mode: str) -> float | None:
    """``value`` as a fit's ``pawley_intensity_penalty``, or ``ValueError``.

    ``None`` and 0 are no penalty, in any mode.  A weight outside
    ``mode="pawley"`` is refused.  A Rietveld fit holding a phase with
    ``intensities="pawley"`` refines such intensities too, and the penalty was
    never measured there.
    """
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, numbers.Real)
            or not math.isfinite(value) or value < 0.0):
        raise ValueError(
            "pawley_intensity_penalty is the weight w of the penalty "
            "w·χ²·ΣI²/ΣI₀² on the Pawley intensities, a finite number of 0 or "
            f"more, or None for no penalty; got {value!r}")
    if value == 0.0:
        return None
    if mode != "pawley":
        raise ValueError(
            "pawley_intensity_penalty works in mode='pawley' alone, where every "
            f"phase has free intensities, and this fit has mode={mode!r}. Pass "
            "mode='pawley', or leave pawley_intensity_penalty out")
    return float(value)


def _chi2(result: RefinementResult) -> float:
    """Σ((y_obs − y_calc)/σ)² over the fitted channels: the data rows alone."""
    delta = np.asarray(result.y_obs) - np.asarray(result.y_calc)
    return float(np.sum((delta / result.sig()) ** 2))


def _held_background(ref: Refinement, plan: RefinementPlan) -> list[str]:
    """What ``plan`` refines that moves the background curve, or a refusal.

    The curve is ``instrument.background`` and every declared hump, since the
    result draws both as one; a declared peak is no part of it.  A variable the
    curve is tied to counts, being what moves.  So does a row a later stage's
    ``turn_off`` fixes: left out, the answer's fit would refine it unpenalised.
    """
    curve = ("instrument.background.", *(
        f"instrument.extra_components.{i}."
        for i, c in enumerate(ref.instrument.extra_components)
        if COMPONENT_AGGREGATE[c.kind] == "background"))
    table = ref._table_for(ref.structure)
    reach = table.entry_reach()
    freed = {*table.would_free(plan._stage_globs()),
             *table.would_free(table.paths_with_setting(True))}
    held = sorted(p for p in freed
                  if any(q.startswith(curve) for q in (p, *reach.get(p, ()))))
    if not held:
        raise ValueError(
            "pawley_intensity_penalty finds the background and then holds it, "
            "and this fit refines no background parameter. Free it with "
            "set_vary('instrument.background.*', None) and name a plan that "
            "refines it, or leave pawley_intensity_penalty out")
    return held


def _preparatory(ref: Refinement, data: PatternData, plan: RefinementPlan,
                 window: dict, staged: bool | None, cancel, which: str,
                 penalty: dict[str, float] | None = None) -> tuple[Refinement, RefinementResult]:
    """One of the two fits that find the background, on a copy of ``ref``.

    Raises ``RuntimeError`` where it diverged: a background read off a fit that
    ended nowhere would reach the answer with nothing on the result to say so.
    """
    trial = ref._trial(record=False)
    # a fit from this start and not a refit of the last one, so it weighs the
    # channels as its own compile does and may start where a series' warm start
    # put a row past its limits
    trial._answer_sigma = None
    trial._opened_limits = dict(ref._opened_limits)
    trial._carried_axial_hl = ref._carried_axial_hl
    trial._pawley_penalty = penalty or {}
    result = trial.fit(data, mode="pawley", plan=plan, staged=staged,
                       cancel=cancel, telemetry=False, **window)
    if result.status == "diverged" or not math.isfinite(_chi2(result)):
        raise RuntimeError(
            f"pawley_intensity_penalty found no background to hold: its {which} "
            "fit diverged. Nothing was changed. Run the same fit without the "
            "penalty to see where it goes wrong")
    return trial, result


def fit_under_penalty(ref: Refinement, data: PatternData, weight: float, *,
                      plan: RefinementPlan, limits, window: dict,
                      staged: bool | None, stage_reports: bool, events, cancel,
                      telemetry, label, progress) -> RefinementResult:
    """:meth:`Refinement.fit`'s three fits, once its refusals have passed.

    ``plan`` is the resolved plan; ``limits`` the fit range on the pattern's own
    axis and ``window`` the caller's keyword for it.  One run directory for the
    call, as the Le Bail passes have, so a request to stop reaches all three.
    """
    held = _held_background(ref, plan)
    stream = _attach_progress(as_event_stream(events), progress)
    recorder = runs.attach(stream, events, telemetry=telemetry,
                           project_hint=ref._project_hint(), label=label)
    if recorder is not None and stream is None:
        stream = recorder
    cancel = runs.attach_cancel(runs.recorder_of(stream), cancel)
    claim = None
    try:
        claim = ref._hold_project()
        try:
            first, free = _preparatory(ref, data, plan, window, staged, cancel, "first")
            chi2, total = _chi2(free), first._model.pawley_intensity_sum()
            under, penalised = _preparatory(
                ref, data, plan, window, staged, cancel, "penalised",
                dict(intensity_penalty=weight * chi2,
                     intensity_sum=total))
        except RefinementCancelled as exc:
            # the copies' stages are not the caller's, whose state never moved
            raise RefinementCancelled(str(exc), stage=exc.stage,
                                      node_id=ref._head_id) from None
        try:
            result = _fit_on_held(
                ref, data, {p: _value(under, p) for p in held}, weight,
                plan=plan, limits=limits, staged=staged, stage_reports=stage_reports,
                events=stream, cancel=cancel, telemetry=False, **window)
        except RefinementCancelled as exc:
            exc.node_id = ref._head_id      # past the step that gives the settings back
            raise
        ref._penalty_stages = [*free.stages, *penalised.stages]
        result.pawley_intensity_penalty = PawleyIntensityPenalty(
            weight=weight, chi2_free=chi2, intensity_sum_free=total,
            free_status=free.status, penalised_status=penalised.status, held=held)
        if recorder is not None:
            recorder.write_summary(result)
        return result
    except RefinementCancelled:
        # the two fits on copies emit no ``fit_end`` for the recorder to read it off
        if recorder is not None:
            recorder.close("cancelled")
        raise
    except BaseException:
        if recorder is not None:
            recorder.close("failed")
        raise
    finally:
        if claim is not None:
            _writer.release(claim)
        if stream is not None and stream is not events:
            stream.close()        # built here from a path or a callable
        if recorder is not None:
            recorder.close()


def _value(ref: Refinement, path: str) -> float:
    return next(e.value for e in ref._table_for(ref.structure).entries
                if e.path == path)


def _fit_on_held(ref: Refinement, data: PatternData, values: dict[str, float],
                 weight: float, *, plan: RefinementPlan, limits,
                 **fit) -> RefinementResult:
    """The answer: ``plan`` on ``ref`` itself with the background at ``values``.

    Held through the refine setting, which every stage's glob yields to, and
    each row's own setting goes back afterwards, on a failure too.
    """
    table = ref._table_for(ref.structure)
    was = {p: table.setting(p) for p in values}
    # as a fit's first act has them, for the steps recorded before it
    ref._mode, ref._limits, ref._free_paths, ref._held = "pawley", limits, [], []
    ref._excluded_regions = list(data.excluded_regions)
    tree = ref._ensure_history(
        data, plan._settled_for(table.would_free(plan._stage_globs())))
    ref._set_values(values, past_limits=True)
    if tree is not None:
        tree.annotate(ref._head_id,
                      notes={"pawley_intensity_penalty": f"{weight:g}"})
    ref._held_by_penalty = frozenset(values)
    try:
        ref._write_vary(list(values), False)
        return ref.fit(data, mode="pawley", plan=plan, **fit)
    finally:
        ref._held_by_penalty = frozenset()
        for setting in (None, True):
            back = [p for p, v in was.items() if v is setting]
            if back:
                ref._write_vary(back, setting)
