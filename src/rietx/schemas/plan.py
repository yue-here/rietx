"""The serializable mirror of a staged refinement plan — written once.

:class:`strategy.staged.Stage` and :class:`strategy.staged.RefinementPlan` are
dataclasses, constructed positionally (``Stage("cell", ["phases.*.cell.*"])``)
across the plan presets, the tests and the examples; pydantic models have no
positional constructor, so a *mirror* — not a conversion — is what crosses a
JSON boundary (a history node, an agent request, a project file).

Until v1.0 there were **two** mirrors, and the duplication was not merely
redundant — one of them lost data.  ``schemas/history.py`` carried
``from_stage``/``from_plan`` but no ``strain_seed``, reading
``getattr(stage, "seed", 0.0)`` and nothing else, so a Stephens stage's
``strain_seed`` silently round-tripped to **0.0** through the history tree
(un-caught because no Stephens stage had been checked out and re-run).
``agent.py`` carried ``strain_seed`` and the schema descriptions but had no
``from_*`` direction at all.  Both now re-export from here, and
``tests/test_schemas.py`` pins :class:`StageSpec`'s fields against
``dataclasses.fields(Stage)`` so the next field added to ``Stage`` cannot
silently fail to serialize.

``from_stage`` therefore reads every field by direct attribute access: a
``getattr`` default is exactly how the ``strain_seed`` loss was spelled.
"""

from __future__ import annotations

import math
import numbers
from collections.abc import Iterable
from fnmatch import fnmatchcase
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from .common import Base, check_mode
from .modulation import Q_GLOB

#: What :attr:`PlanSpec.intermediate_ftol` and
#: ``strategy.staged.RefinementPlan.intermediate_ftol`` both default to.
#:
#: **Here, at the lower layer, so the two mirrors quote one literal.**
#: ``strategy.staged`` imports this module and cannot be imported back from it
#: (every crossing in that direction is deferred inside a function), so a
#: constant the pydantic field needs at class-definition time cannot live
#: beside the dataclass.  ``strategy.staged`` re-exports it, which is where a
#: reader looking for plan policy will look; ``tests/test_schemas.py`` pins the
#: two names to one object.
#:
#: An expensive stage's evaluations are almost all *tail* — undamped
#: Gauss-Newton walking a near-degenerate direction (zero ↔ sample displacement
#: ↔ the low-order background terms) at ≈0.93 per iteration, the trust region
#: never binding — and 99.99 % of the stage's cost decrease is banked by
#: evaluation 55 of 93.  An intermediate stage's job is to seed its successor,
#: and the plan is cumulative, so the digits it stops short of are refined
#: again by every later stage: the *last* stage inherits the ridge walk once
#: (cpd-1a ``biso`` 47 → 49 evaluations) instead of every stage polishing it.
#: ``strategy.staged.RefinementPlan.stage_ftols`` is the rule that applies it.
#:
#: 1e-6 costs 1.2-1.6× fewer whole-plan evaluations across the WP-1111 harness
#: cases, for every non-degenerate parameter within 0.03 esd of the
#: fully-converged plan and QPA fractions within 0.0014 wt % (WP-1113 priced
#: it, WP-1123 made it the default and re-measured).  Both figures are
#: properties of the tree as much as of the schedule — 1113 measured 1.5-1.7×
#: and 0.02 esd before a Jacobian column changed underneath — so re-measure
#: rather than inherit them.  Re-measured on 2026-11-02 behind the closing
#: stage, with the last declared stage converged (WP-2045,
#: ``docs/wp/2045-batch/probe7.py``): 1.06-1.58× fewer evaluations on the
#: fluorapatite, 11-BM NAC and cpd-1a protocols, answers within 0.0004 esd;
#: 1.36× on SRM 660c at 0.000 esd since WP-2012 held its H/L (WP-2084).
#: **The bound is for one fit**: in a warm *chain*
#: each pattern seeds the next, and the effect there is unbounded and not even
#: fixed in sign.  Looser is a real choice and not a silly one — 1e-5 and 1e-4
#: bought 1.9-2.2× at 0.01-0.2 esd before the closing stage (WP-1113) — which
#: is why this is a number a plan carries
#: and not a mode with two positions.
INTERMEDIATE_FTOL = 1e-6

#: The cap on Le Bail passes (``PlanSpec.lebail_passes``).  Extracted
#: intensities are fixed inside a stage's solve, so one pass is a few cycles of
#: the method and not a converged fit, where every program with Le Bail
#: re-extracts in each least-squares cycle (``docs/practice.md`` § Structure-free
#: fitting).  Ten is a cap, above GSAS-II's default of three refinement
#: cycles and at the block of ten Jana2006's cookbook runs.  The passes stop
#: at the first that does not lower Rwp, which on most fits is the second.
LEBAIL_PASSES = 10

#: |ρ| above which a pair of free parameters is reported as highly correlated
#: (``HIGH_CORRELATION``).  The plan, its dataclass and ``run_stage`` each held
#: their own literal 0.98 until WP-2001.
CORRELATION_GUARD = 0.98

#: The significance a phase must reach to count as one the data can see, in σ,
#: and what :attr:`PlanSpec.phase_support_sigma` and
#: ``strategy.staged.RefinementPlan.phase_support_sigma`` default to.
#: It is a significance, not a height: the phase's scale must sit this many of
#: its own esds from zero, the esd taken against the counting noise
#: (WP-1523).  Three is :data:`~rietx.indexing.workflow.ABSENT_SIGMA`'s value
#: and meaning, the multiple of its propagated σ a line's net intensity must
#: reach to count as present, so a phase and a line are judged present on one
#: footing.  :meth:`~rietx.model.forward.CompiledModel.phase_support` is the
#: cheap screen against it, and ``refine._answer_significance`` the full test
#: where the screen passes.  Until WP-1523 this was 1.0 against one point's
#: height, and a scale fitted to pure noise lifted that point past it.
#:
#: **A plan carries it since WP-2002 (B1, ruled 2026-10-19)**, so a caller can
#: set another threshold or switch the significance test off (``None``; a
#: phase with no line in range is held either way, WP-1958).  It lives here,
#: beside the mirror, for :data:`INTERMEDIATE_FTOL`'s reason: the pydantic
#: field needs it at class definition.  ``model.forward`` re-exports it, where
#: the screen is.
PHASE_SUPPORT_SIGMA = 3.0


def check_phase_support_sigma(value: Any) -> float | None:
    """``value`` as a plan's ``phase_support_sigma``, or ``ValueError``.

    One sentence for every surface that takes it: :class:`PlanSpec`'s
    validator, the runners reading a ``RefinementPlan`` (a dataclass, which
    validates nothing), ``Refinement.run_stage``'s keyword and the ``.rxt``
    parser.  ``None`` is a value here, the hold switched off.  Zero or a
    negative would switch it off too, silently, an infinity would hold every
    phase, and a NaN compares false both ways, so all four are refused.
    """
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, numbers.Real)
            or not math.isfinite(value) or value <= 0.0):
        raise ValueError(
            f"phase_support_sigma is the number of esds a phase's scale must "
            f"sit from zero to count as seen, a positive finite number, or "
            f"None to switch the significance test off (a phase with no "
            f"line in range is still held); got {value!r}")
    return float(value)


#: The area each peak's window may drop in a plan's closing stage, which runs
#: where a caller asks for one or the fit frees a magnetic width
#: (WP-2002, the sixth round's Q1 and Q2, ruled 2026-10-21).
#: :attr:`PlanSpec.closing_window_tol` and
#: ``strategy.staged.RefinementPlan.closing_window_tol`` default to ``"auto"``
#: (#1854): no closing stage, the ``None`` WP-2222 ruled on 2026-11-19
#: (TOPAS-level accuracy is sufficient, and users found the closing stage's
#: time too high), unless the fit's table frees a magnetic width.  This is
#: the value to opt in at, for an answer to publish.
#:
#: **What the opt-in costs, measured 2026-11-19** (WP-2222; macOS arm64,
#: ``[dev]``, telemetry off): the whole fit takes 1.2-1.3× (11-BM NAC),
#: 1.7× (cpd-1a, cpd-2) and 1.9× (the simulated ``trigger`` bench case) its
#: time without the closing stage, and the answers move by 0.16, 0.92, 2.0 and
#: 1.24 plain esd.  The declared stages drop 2 %, as TOPAS does.
#:
#: **What the closing stage is.**  Every stage freezes its peak windows, its
#: reflection list and its axial-divergence nodes at the values it starts from
#: (root CLAUDE.md § Invariants).  So a plan's last stage computes on a model
#: frozen wherever the stages before it stopped.  Two errors follow.  The
#: windows drop ``forward.WINDOW_AREA_TOL`` (2 %) of each peak's area, more
#: once a peak widens inside a stage, and the answers carry it: up to 0.97 esd
#: on lab data (cpd-1a's zincite scale, the fluorapatite Lorentzian size), the
#: background 2 to 5 esd.  And two starts that stop the early stages in
#: different places reach different answers: Biso started at 0.5 and at
#: 1.5 Å² put cpd-1a's sample displacement 0.75 esd apart.  The closing stage
#: recompiles at the answer with windows dropping this fraction and solves
#: once more with every glob the plan freed.  Measured on 2026-10-21 against
#: the 5e-5 fixed point polished from the same start (macOS arm64, ``[dev]``):
#: within 0.008, 0.018 and 0.019 plain esd on the fluorapatite, cpd-1a and
#: 11-BM NAC, and two Biso starts within 0.000, 0.070 and 0.000 esd.  Through the shipped code
#: the whole fit takes 1.05-1.19× (LaB6), 2.03-2.05× (FAP), 1.37-1.38×
#: (cpd-1a) and 1.12-1.26× (NAC) its time without the closing stage, the last
#: declared stage then stopping at ``intermediate_ftol``; converging that stage
#: again costs 1.04-1.07× the evaluations (WP-2045).  SRM 660c LaB6 lands
#: in its mirrored axial minimum from either start under every setting
#: (WP-2012).
#:
#: **Practice.**  BGMN ends every refinement ladder with a closing run, all
#: free and restarted from the previous answer (Doebelin & Kleeberg 2015,
#: *J. Appl. Cryst.* **48**, 1573, §2).  RIETAN-FP's automatic mode ends with
#: everything refining together, its windows moving at every evaluation.
#: MAUD's wizard has no final cycle.  1e-3 drops less than TOPAS (0.001 of the
#: strongest line's height, 2 % of a Lorentzian), MAUD (±15 FWHM, 2.1 %),
#: RIETAN-FP and FullProf, and more than GSAS-II (0.5 %), BGMN and
#: EasyDiffraction, which compute the whole peak
#: (``docs/practice.md``).  At 1e-3 the window error is under
#: 0.1σ at every point on four families, and the closing answer lies within
#: 0.1 plain esd of the converged tails' on three of them
#: (``tests/test_window_domain.py``).  SRM 660c LaB6 misses by 0.55 esd on U
#: at any window (re-measured 2026-12-19): two high-angle reflections end the
#: closing stage a hair below the floor of the Gaussian width, and a solve
#: started there drops their limits (WP-2084).
CLOSING_WINDOW_TOL = 1e-3

#: The two magnetic broadening widths (WP-1343).  A fit whose parameter table
#: frees either keeps the closing stage by default (#1708's ruling, 2026-11-19;
#: #1850; read from the table at fit time, Yue's ruling of 2026-12-07):
#: :func:`default_closing_window_tol`.
MAGNETIC_WIDTH_NAMES: tuple[str, ...] = ("magnetic_lor_size", "magnetic_lor_strain")


def is_magnetic_width_path(path: str) -> bool:
    """Whether ``path`` is a magnetic width's table row, bare or joint-scoped.

    ``phases.<i>.magnetic_lor_size`` and ``…_strain``, and the same under a
    joint fit's ``pattern.<h>.``: the last dotted name decides.
    """
    return path.rsplit(".", 1)[-1] in MAGNETIC_WIDTH_NAMES


def default_closing_window_tol(freed: Iterable[str]) -> float | None:
    """What a plan's ``closing_window_tol`` of ``"auto"`` settles to, from the table.

    :data:`CLOSING_WINDOW_TOL` when ``freed``, the parameter-table paths the
    plan's stages would free (``ParameterTable.would_free``, ``set_vary``'s own
    matcher), holds a magnetic width, else ``None``, WP-2222's default.  Ruled
    on #1708 (2026-11-19, before WP-2222 merged) and built for #1850: a
    magnetic width freed from zero is drawn on windows sized at
    ``MAGNETIC_SIZING_FLOOR``, whose ground is "behind the closing stage
    only".  Without it the moment lands 0.07-0.57 esd from the closing-stage
    answer (WP-2002, the seventh round's Q2), and on #1850's MnF₂ repro 0.12
    plain esd under the ``magnetic_width`` preset and 0.25 under one stage
    freeing the same globs, so the answer depends on how the plan was staged.
    With it both land on one answer (``tests/test_magnetic_width_closing.py``).

    **The table decides, never the text of a glob** (Yue, 2026-12-07, option
    C on #1854).  A catch-all such as ``*`` or ``phases.*`` on a nuclear fit
    reaches no magnetic width, so that fit keeps ``None``; a tied, locked or
    held width, or one the pattern's source cannot draw (force-fixed), is not
    reached and does not count.  An explicit ``None`` still declines it, and
    ``strategy.magnetic._close`` keeps its own 1e-3 as before.
    """
    return CLOSING_WINDOW_TOL if any(is_magnetic_width_path(p) for p in freed) else None


#: Where a plan's last declared stage stops, in the esd of each free parameter
#: (WP-2317 R6, ruled 2026-11-27): at the first point where no free
#: parameter's undamped Gauss-Newton shift reaches this fraction of its esd
#: (``optimize.lm._max_shift_over_esd``).  What
#: :attr:`PlanSpec.shift_over_esd_tol` and
#: ``strategy.staged.RefinementPlan.shift_over_esd_tol`` default to, here for
#: :data:`INTERMEDIATE_FTOL`'s reason.
#:
#: **0.1 is the field's test of a published refinement**: converged when the
#: largest shift/esd of the final cycle is 0.1 or less (McCusker et al. 1999,
#: *J. Appl. Cryst.* **32**, 36-50, §7, the band
#: ``optimize.statistics.MAX_SHIFT_CONVERGED`` quotes; checkCIF raises alert B
#: above 0.10).  It is the accuracy other programs' users publish, which is
#: Rule 5's bar.  The programs' own default stops are not that accuracy: run
#: inside rietx on the damped step, GSAS-II's 1e-3 change in χ² and FullProf's
#: 0.2 ended a pattern of the cpd-1 series 18 esd from its answer and reported
#: convergence.  So the test reads the undamped step, as FullProf's own
#: undamped cycles do.
#:
#: **What it buys, measured 2026-11-28** against the 1e-9 stop it replaces
#: (``docs/wp/2317-probe/r6/RESULTS.md``; macOS arm64, development data): the
#: 17-pattern CuCr₂O₄ ramp took 848 evaluations against 1 326, its worst
#: quantity the cell of a 1 wt% CuO phase 0.68 esd off and the main phase
#: within 0.006 esd; the 8-pattern cpd-1 chain took 453 against 504, worst
#: 0.13 esd (the axial term), weight fractions within 0.03 esd.  On eleven
#: single fits re-measured 2026-12-10 it saves 3-28 % of a fit's iterations,
#: and ten land within 0.04 esd of the 1e-9 answer.  The eleventh, a
#: large-cell Pawley fit with half its 1 650 intensities on their zero floor,
#: saves 68 % and stops up to 1.08 esd short on its cell lengths and zero
#: shift: its undamped step was exact, so the quadratic model saw no further
#: walk.  The test stays as it is for that fit (settled by Claude under Rule 5
#: *Arithmetic accuracy*, WP-2317's handover of 2026-12-10).  GSAS-II, in its
#: own program on the same fit, reports convergence 5.7-16.8 of its own esds
#: from where its last step goes when run on, though that 200-cycle run did
#: not converge and its Pawley holds no intensity positivity, so part of the
#: walk may lie along a direction rietx's zero floor closes.  The 2026-11-19 ruling turning
#: the closing stage off accepted 0.9-2.0 esd on three fits (WP-2222).  Two
#: checks on the realised last step left that fit 1.05 and 1.07 esd short,
#: and a 0.03 tolerance brought it to 0.06 esd at 1.8× its iterations.
#: The esd the test reads takes χ²_red at no more than 1
#: (``lm._max_shift_over_esd``), so a fit far from the data cannot stop on it.
#: An ordinary series keeps the test: neither chain's departure grew from one
#: pattern to the next, so it is not one of the compounding places below.
#: ``None`` stops on the solver's 1e-9 alone, every fit before WP-2317 bit for
#: bit, and is what the three places an error compounds declare: the
#: ``instrument_calibrate`` preset, a Pawley series carrying its intensities, and the
#: guides that publish numbers (WP-2222's three).
SHIFT_OVER_ESD_TOL = 0.1

#: How much of χ² the shift test may leave on the table (WP-2317, #2721): a
#: stage does not stop on :data:`SHIFT_OVER_ESD_TOL` while the same undamped
#: step is predicted to lower χ² by more than this fraction of it
#: (``optimize.lm._predicted_fall``).  Every stage that runs the shift test runs
#: this beside it, and it can only delay the stop.
#:
#: **The case**: correlated parameters each have a wide esd, so a step along a
#: combination the data fix well passes on every single shift.  #2721's two
#: simulated peaks, a scale and two B values free, stopped at χ²_red 1.21 where
#: 1.06 was in reach, its values right and its esds 45 % too wide.
#:
#: **0.01 comes from how an esd is read** (Rule 5, *Intent*).  A fall left behind
#: widens an esd twice: by √χ², and by the Bérar-Lelann factor, which reads
#: the leftover misfit as serial correlation and grows faster.  Measured
#: 2027-01-01 on #2721's fit (``docs/wp/2317-probe/joint_shift/esd_left.py``), the widest
#: reported esd was 1.0-1.3 % too wide with 1 % of χ² left, 3 % with 2 %,
#: 8-11 % with 5 % and 43-54 % with 12 %; the plain esd followed √χ².  So 1 %
#: is worth at most about one in the second printed digit of an esd.  MINUIT
#: stops on the same predicted fall (James & Roos 1975, *Comput. Phys. Commun.* **10**, 343-367), which is where the form comes from
#: and not the number.  No program or paper read gives a number for this use.
#: Measured 2026-12-31 (``docs/wp/2317-probe/joint_shift/RESULTS.md``,
#: development data): of 277 stops of the shift test none left over 1 %, one
#: left 0.48 % (a background hump its polynomial can already draw) and the
#: next 0.002 %.  At 0.1 % that one fit runs to its evaluation limit to make
#: an esd 2 % smaller.
PREDICTED_CHI2_REDUCTION_TOL = 0.01


def check_predicted_chi2_reduction_tol(value: Any) -> float | None:
    """``value`` as ``run_stage``'s ``predicted_chi2_reduction_tol``, or ``ValueError``.

    ``None`` is a value, the shift test alone.  A predicted fall is between
    nothing and all of χ², so a fraction outside (0, 1) either always holds the
    stop back or never does.
    """
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, numbers.Real)
            or not 0.0 < value < 1.0):
        raise ValueError(
            f"predicted_chi2_reduction_tol is the fraction of chi2 the next step may "
            f"still be predicted to take off when the shift test stops a stage, "
            f"a number between 0 and 1 such as 0.01, or None for the shift test "
            f"alone; got {value!r}")
    return float(value)


def check_shift_over_esd_tol(value: Any) -> float | None:
    """``value`` as a plan's ``shift_over_esd_tol``, or ``ValueError``.

    The one check behind :attr:`PlanSpec.shift_over_esd_tol`, the dataclass
    plan's field (read where the runners read it, since a dataclass validates
    nothing), ``Refinement.run_stage``'s keyword and the ``.rxt`` parser.
    ``None`` is a value, the stop on 1e-9 alone.  Zero or a negative can never
    be met, an infinity would stop every stage where it starts, and a NaN
    compares false both ways, so all four are refused.
    """
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, numbers.Real)
            or not math.isfinite(value) or value <= 0.0):
        raise ValueError(
            f"shift_over_esd_tol is the fraction of its esd every free "
            f"parameter's shift must fall under for the last stage to stop, "
            f"a positive finite number such as 0.1, or None to stop on the "
            f"solver's 1e-9 change in chi2 alone; got {value!r}")
    return float(value)


def check_closing_window_tol(value: Any) -> float | None:
    """``value`` as a closing stage's window area fraction, or ``None`` for no closing stage.

    The one check behind :attr:`PlanSpec.closing_window_tol`, the dataclass
    plan's field (read where the runner reads it, since a dataclass validates
    nothing) and the ``.rxt`` parser.  A fraction of a peak's area lies
    strictly between 0 and 1: zero would ask for an infinite window, one for
    none, and a NaN compares false both ways.  A plan's ``"auto"`` never
    reaches it: the plan's own validator passes ``"auto"`` through, and a fit
    settles it to a number or ``None`` before any stage reads it (#1854).
    """
    if value is None:
        return None
    if (isinstance(value, bool) or not isinstance(value, numbers.Real)
            or not math.isfinite(value) or not 0.0 < value < 1.0):
        raise ValueError(
            f"closing_window_tol is the fraction of each peak's area the "
            f"closing stage's windows may drop, a number strictly between 0 "
            f"and 1, or None for no closing stage; got {value!r}")
    return float(value)


#: What :attr:`PlanSpec.intermediate_lorentz_window_tol` and
#: ``strategy.staged.RefinementPlan.intermediate_lorentz_window_tol`` both
#: default to (issue #193) — the per-side area fraction a time-of-flight
#: bank's frozen windows may leave outside themselves **in the Lorentzian
#: component alone**, in every declared stage but the last.  Here for the
#: reason :data:`INTERMEDIATE_FTOL` is: the pydantic field needs it at
#: class-definition time.
#:
#: The last declared stage and the closing stage always size their windows at
#: ``model.forward_tof.TOF_WINDOW_AREA_TOL`` (1e-4, one rule for every
#: component), so the reported numbers are never a coarse stage's
#: (``RefinementPlan.stage_lorentz_window_tols`` takes ``stage_ftols``'
#: endpoints verbatim).  The exponential wings and the Gaussian extent stay at
#: that 1e-4 in every stage too: on a real standard's bank with a flat
#: direction, a coarse *whole* window at 1e-2 prefers a state measurably off
#: the true minimum, and the Gaussian branch is cheap anyway.  The Lorentzian
#: tail is the one that is not: at 1e-4 it is ~η/(π·tol) FWHM long, which on
#: the committed synthetic Si bank at γ₁ = 10 µs/Å is most of the grid and
#: 1.4 s an evaluation against 0.7 ms on the Gaussian branch.
#:
#: Measured on the committed synthetic Si bank (``tests/test_tof_refine.py``):
#: three noise seeds at γ₁ = 2 and 10, the five-stage TOF acceptance plan,
#: every final parameter within **0.006 esd** of the all-1e-4 plan (bar 0.1),
#: stage count identical; and on a real standard's bank with a flat
#: direction, a staged plan (1e-2 on the *whole* window, the
#: harsher test) lands on the same minimum from the state a coarse window
#: prefers.  The
#: coarse stages cost 10-50× less; the whole fit 1.2-3.6× less in wall clock
#: under load (CPU 0.33-0.72× of the all-1e-4 fit on three counted fits),
#: because the answer stage frees every parameter at 1e-4, is most of what is
#: left, and after a coarse start takes anywhere from 0.6× to 1.9× the
#: evaluations it took after a fine one.  Those fits ran before the closing
#: stage (WP-2002) existed; it adds one more solve at 1e-4 to both arms,
#: which narrows the whole-fit ratio.  **Not renormalised**: a truncated
#: Lorentzian's lost area lives in wings far from the core, and putting it back
#: raises the peak 1.6 % of its height at η = 0.27 (against 0.18 % left
#: unrenormalised) while buying no measured parameter agreement.
#: ``None`` = 1e-4 in every stage, bit for bit the pre-schedule windows.
INTERMEDIATE_LORENTZ_WINDOW_TOL = 1e-2


#: What :attr:`StageSpec.tie_axial_ratios` takes: ``False`` or ``"auto"``.
TieAxialRatios = Literal[False, "auto"]


def check_tie_axial_ratios(value: Any) -> TieAxialRatios:
    """``value`` as a stage's ``tie_axial_ratios``, or ``ValueError`` (WP-2012).

    ``strategy.staged.Stage`` is a dataclass, which validates nothing, so it
    asks here at construction.  ``True`` is refused: it would have to mean a
    tie over a declared slit height, which no stage makes.
    """
    if value is False or (isinstance(value, str) and value == "auto"):
        return value
    raise ValueError(
        f"tie_axial_ratios is False (leave the two axial ratios as they are) or 'auto' "
        f"(refine them as one number where no slit height is declared, H/L at "
        f"0); got {value!r}. To tie them whatever H/L is, call "
        f"ref.tie_equal(['instrument.geometry.axial_sl', "
        f"'instrument.geometry.axial_hl'])")


class StageSpec(Base):
    """One stage of a staged plan as data that round-trips through JSON, mirroring ``Stage``."""

    name: str
    turn_on: list[str] = Field(
        default_factory=list,
        description="dot-path globs freed this stage, e.g. 'phases.*.cell.*'")
    turn_off: list[str] = Field(
        default_factory=list,
        description=(
            "dot-path globs this stage fixes after it frees turn_on, e.g. "
            "'instrument.profile.*'; the flag carries to later stages until "
            "a later turn_on frees the path again"))
    # no ``ge=1`` here: a stored plan that holds 0 (the GUI's field had no
    # minimum, and the agent skill once taught ``max_iter=0`` for an
    # evaluation) must still open.  New input is refused where it enters:
    # ``Stage.__post_init__`` and the GUI's plan route (WP-1947).
    max_iter: int = Field(100, description=(
        "approximate solver iterations for this stage, at least 1 for a new "
        "stage (to read the model at its values without a fit, "
        "Refinement.evaluate); both drivers cap "
        "evaluations rather than iterations, so it is scaled by the "
        "measured worst-case rejection rate (NFEV_PER_ITERATION)"))
    ftol: float | None = Field(None, gt=0.0, description=(
        "this stage's own relative cost-decrease termination tolerance, "
        "overriding the plan's schedule; null = take it from the plan "
        "(intermediate_ftol for every declared stage but the last, the "
        "solver's 1e-9 for the last declared stage and for the closing stage "
        "when the plan has one)"))
    lebail_cycles: int = Field(25000, description=(
        "the most intensity-partitioning cycles run before and after the "
        "solve in lebail mode, a Newton iteration counting as one; unread in "
        "pawley and rietveld mode"))
    lebail_tol: float = Field(1e-7, ge=0.0, description=(
        "the share of the Bragg counts a Newton step may still move and end "
        "the partition; 0 runs exactly lebail_cycles cycles of an older rule, "
        "which drops the counts below the background and reads intensities "
        "high at low counts"))
    seed: float = Field(0.0, description=(
        "start at this value every parameter this stage frees that sits "
        "exactly on a lower bound of 0 or above (e.g. surface roughness, "
        "whose correction is the identity at 0); an axial-divergence ratio "
        "takes a start sized from the scan instead"))
    strain_seed: float = Field(0.0, description=(
        "microstrain (ppm) of the isotropic ray a freed Stephens block is put "
        "on before solving: it starts an all-zero block (exploding-gradient "
        "pathology — the opposite fix) and, under the LM driver, is where a "
        "block that starts outside its positivity cone is moved"))
    restraint_weight_scale: float = Field(1.0, ge=0.0, description=(
        "c_w of McCusker eq (7), S = S_y + c_w·S_G: this stage's weight on the "
        "geometric restraints against the diffraction data; high early, "
        "reduced as the model improves.  1.0 = no scaling"))
    window_slack_deg: float | None = Field(None, ge=0.0, description=(
        "absolute window capture slack in deg 2-theta this stage compiles "
        "with, replacing the default WINDOW_MIN_DEG — declared by fits whose "
        "start may sit far from the data (the indexing Pawley validation); "
        "null = the default"))
    lorentz_window_tol: float | None = Field(None, gt=0.0, lt=0.5, description=(
        "time-of-flight only: the per-side area fraction of a peak's "
        "Lorentzian component this stage's frozen windows may leave outside, "
        "overriding the plan's schedule; null = take it from the plan "
        "(intermediate_lorentz_window_tol for every declared stage but the "
        "last, TOF_WINDOW_AREA_TOL = 1e-4 for the last declared stage and for "
        "the closing stage when the plan has one).  Ignored on a "
        "constant-wavelength pattern and on a Gaussian-branch bank"))
    tie_axial_ratios: TieAxialRatios = Field(False, description=(
        "refine the two axial-divergence ratios as one number, H/L following "
        "S/L, from this stage on.  \"auto\" = where no slit height is "
        "declared (H/L at 0), never over a ratio the caller fixed, set to "
        "refine (H/L), held or tied; false = leave the pair as it is"))

    @field_validator("tie_axial_ratios", mode="before")
    @classmethod
    def _tie_axial_ratios_is_false_or_auto(cls, value: Any) -> Any:
        return check_tie_axial_ratios(value)

    @model_validator(mode="before")
    @classmethod
    def _accept_the_dataclass(cls, value: Any) -> Any:
        """A ``Stage`` read as a ``StageSpec`` — see :meth:`PlanSpec._accept_the_dataclass`."""
        from ..strategy.staged import Stage

        return cls.from_stage(value).model_dump() if isinstance(value, Stage) else value

    @classmethod
    def from_stage(cls, stage: Any) -> "StageSpec":
        return cls(name=stage.name, turn_on=list(stage.turn_on),
                   turn_off=list(stage.turn_off),
                   max_iter=stage.max_iter, ftol=stage.ftol,
                   lebail_cycles=stage.lebail_cycles, lebail_tol=stage.lebail_tol,
                   seed=stage.seed, strain_seed=stage.strain_seed,
                   restraint_weight_scale=stage.restraint_weight_scale,
                   window_slack_deg=stage.window_slack_deg,
                   lorentz_window_tol=stage.lorentz_window_tol,
                   tie_axial_ratios=stage.tie_axial_ratios)

    def to_stage(self) -> Any:
        from ..strategy.staged import Stage

        return Stage(name=self.name, turn_on=list(self.turn_on),
                     turn_off=list(self.turn_off),
                     max_iter=self.max_iter, ftol=self.ftol,
                     lebail_cycles=self.lebail_cycles, lebail_tol=self.lebail_tol,
                     seed=self.seed, strain_seed=self.strain_seed,
                     restraint_weight_scale=self.restraint_weight_scale,
                     window_slack_deg=self.window_slack_deg,
                     lorentz_window_tol=self.lorentz_window_tol,
                     tie_axial_ratios=self.tie_axial_ratios)


class PlanSpec(Base):
    """A staged plan as data that round-trips through JSON, mirroring ``RefinementPlan``.

    ``stages`` is deliberately *not* ``min_length=1`` here, because this schema
    also has to read history trees written by earlier versions and a header is
    persisted before the first stage runs.  ``Refinement.fit`` refuses an empty
    stage list instead, before it builds a history tree.

    Attributes
    ----------
    stages
        The stages, in the order they run. A fit refuses an empty list.
    correlation_guard
        The size of a correlation coefficient above which a fit reports the pair of
        parameters as ``HIGH_CORRELATION``.
    intermediate_ftol
        The relative fall in the cost at which every stage but the last stops,
        unless the stage sets its own ``ftol``. ``None`` uses the solver's 1e-9 in
        every stage.
    lebail_passes
        The most times a Le Bail fit runs the plan. It stops at the first pass that
        does not lower Rwp, and keeps the best. Other modes ignore it.
    phase_support_sigma
        How many esds a phase's scale must lie above zero for the data to count as
        showing the phase. Below that, a stage holds everything of the phase but its
        scale. ``None`` turns the test off, though a phase with no reflection in
        range is still held whole.
    closing_window_tol
        The share of each peak's area that may fall outside its window in the
        closing stage, a last refinement added after the plan's own. ``auto`` adds
        the stage only where a magnetic peak width is refined, and ``None`` never
        adds it.
    shift_over_esd_tol
        The last stage stops once every parameter's next step is below this fraction
        of its esd, unless that step is predicted to lower χ² by more than 1 %. A
        stage that sets its own ``ftol`` stops on that alone. ``None`` leaves the
        solver's own tolerance to stop it.
    intermediate_lorentz_window_tol
        The share of a time-of-flight peak's Lorentzian area that may fall outside
        its window on each side, in every stage but the last, unless the stage sets
        its own ``lorentz_window_tol``. Coarser windows are faster. ``None`` uses
        1e-4, the last stage's default, throughout.
    """

    stages: list[StageSpec] = Field(default_factory=list)
    correlation_guard: float = CORRELATION_GUARD
    intermediate_ftol: float | None = Field(INTERMEDIATE_FTOL, gt=0.0)
    lebail_passes: int = Field(LEBAIL_PASSES, ge=1)
    phase_support_sigma: float | None = Field(PHASE_SUPPORT_SIGMA)

    closing_window_tol: float | None | Literal["auto"] = Field("auto")
    shift_over_esd_tol: float | None = Field(SHIFT_OVER_ESD_TOL)
    intermediate_lorentz_window_tol: float | None = Field(INTERMEDIATE_LORENTZ_WINDOW_TOL, gt=0.0, lt=0.5)

    @field_validator("phase_support_sigma")
    @classmethod
    def _a_threshold_or_none(cls, value: Any) -> float | None:
        return check_phase_support_sigma(value)

    @field_validator("closing_window_tol")
    @classmethod
    def _a_fraction_none_or_auto(cls, value: Any) -> float | str | None:
        # "auto" passes as itself: the table settles it when a fit runs (#1854)
        return value if value == "auto" else check_closing_window_tol(value)

    # before coercion, so True and "0.1" are refused here as the dataclass
    # and run_stage refuse them, rather than read as 1.0 and 0.1
    @field_validator("shift_over_esd_tol", mode="before")
    @classmethod
    def _a_shift_or_none(cls, value: Any) -> float | None:
        return check_shift_over_esd_tol(value)

    @model_validator(mode="before")
    @classmethod
    def _accept_the_dataclass(cls, value: Any) -> Any:
        """A ``RefinementPlan`` read as a ``PlanSpec`` (WP-1110 item 15).

        The mirror is written once — this module — and it is *crossed* in two
        places, this one inbound and ``strategy.staged.resolve_plan`` outbound.
        Before WP-1110 it was crossed nowhere, so a caller had to know which of
        two same-shaped types each surface wanted: two agents driving the
        trigger dataset took a preset out of ``PLAN_PRESETS``, were refused by
        the JSON request surface of the day, and rebuilt the plan field by
        field.  Here rather than at any one boundary because every JSON
        boundary in the package asks the same question — a ``TreeHeader``, a
        ``ProjectDoc``, whatever a caller validates — and one of them answering
        differently is the duplication ``schemas/plan.py`` exists to end.  (The
        request surface that provoked it went in WP-1303; the other boundaries
        are why the rule outlived it.)

        By ``isinstance`` on the real class, never by duck-typing on
        ``.stages``: the two types share **every** field name, which is what
        makes one silently usable where the other is meant.  Measured on this
        tree — ``fit(plan=PlanSpec(...))`` ran to a bit-identical answer through
        the annotation ``RefinementPlan | str``, so a structural test would have
        certified an accident.  The import is local; ``strategy.staged`` imports
        this module.
        """
        from ..strategy.staged import RefinementPlan

        return cls.from_plan(value).model_dump() if isinstance(value, RefinementPlan) else value

    @classmethod
    def from_plan(cls, plan: Any) -> "PlanSpec":
        return cls(stages=[StageSpec.from_stage(s) for s in plan.stages],
                   correlation_guard=plan.correlation_guard,
                   intermediate_ftol=plan.intermediate_ftol,
                   lebail_passes=plan.lebail_passes,
                   phase_support_sigma=plan.phase_support_sigma,
                   closing_window_tol=plan.closing_window_tol,
                   shift_over_esd_tol=plan.shift_over_esd_tol,
                   intermediate_lorentz_window_tol=plan.intermediate_lorentz_window_tol)

    def to_plan(self) -> Any:
        from ..strategy.staged import RefinementPlan

        return RefinementPlan(stages=[s.to_stage() for s in self.stages],
                              correlation_guard=self.correlation_guard,
                              intermediate_ftol=self.intermediate_ftol,
                              lebail_passes=self.lebail_passes,
                              phase_support_sigma=self.phase_support_sigma,
                              closing_window_tol=self.closing_window_tol,
                              shift_over_esd_tol=self.shift_over_esd_tol,
                              intermediate_lorentz_window_tol=(
                                  self.intermediate_lorentz_window_tol))

    def preset_name(self, mode: str | None = None,
                    geometry: str | None = None, modulated: bool = False) -> str | None:
        """The registered preset this plan equals, or ``None`` if it was edited.

        **Derived, never stored.**  A project records the *expanded* plan, the
        stages and settings that will run, so "which preset was this?" has no
        field to read — and adding one would be a second authority that can
        disagree with the stages beside it.  Two consumers already ask: the GUI's
        plan editor, which labels the menu, and the text document, which prints
        ``plan mccusker_default`` instead of eight stage lines.  Every field is
        matched by equality, ``closing_window_tol`` too: a preset stores
        ``"auto"`` there, which the fit's table completes when it runs (#1854),
        so a recorded run, which carries the number the closing stage ran at,
        is a plan of its own.  A ``None`` there still matches a preset with no
        stage for a magnetic width: ``"auto"`` settles to ``None`` for it in
        every fit, so the two are one plan, and 1.14.0 stored every preset so.
        So does its ``lebail_passes`` of 1 where ``mode`` is not Le Bail, since
        nothing else reads the field.  A switch to Le Bail then expands the
        preset again, at today's cap (``gui.method.follow_plan``).

        ``mode`` and ``geometry`` are the project's: a name stored through
        ``resolve_plan`` under a declared geometry carries that geometry's
        additions (WP-2015), so the bare preset alone no longer matches it.

        ``modulated`` says that a phase of the project has a modulation.  A preset's
        cell stage frees q (WP-2420), which matches nothing on any other phase, so
        without one a plan stored before that still matches.  With one it differs
        from the preset, since it leaves q where it is.
        """
        from ..strategy.staged import _MODE_SUBSTITUTES, PLAN_PRESETS, resolve_plan

        if mode is not None:
            check_mode(mode)
        for name, build in PLAN_PRESETS.items():
            if geometry is not None and PlanSpec.from_plan(
                    resolve_plan(name, "rietveld", geometry)
            ) != PlanSpec.from_plan(build()):
                # under this geometry the name no longer runs its bare plan, so
                # a stored bare expansion (made before the name swapped) must
                # not wear it: a fresh pick of the name would run something else
                continue
            if self._runs_as(PlanSpec.from_plan(build()), mode, modulated):
                return name
        if geometry is None:
            return None
        # a name that runs as another's plan under this mode is asked last, so
        # the plan wears the name of the preset it is, as the bare pass does
        for name in sorted(PLAN_PRESETS, key=lambda n: (n, mode) in _MODE_SUBSTITUTES):
            try:
                plan = resolve_plan(name, mode or "rietveld", geometry)
            except ValueError:
                continue
            if self._runs_as(PlanSpec.from_plan(plan), mode, modulated):
                return name
        return None

    def _runs_as(self, preset: PlanSpec, mode: str | None,
                 modulated: bool = False) -> bool:
        """Equal, or equal once ``preset``'s ``"auto"`` closing window is the
        ``None`` it settles to in every fit, and its Le Bail cap the 1 that was
        the default through 1.14, where ``mode`` runs no Le Bail pass, and its
        cell stage frees no q, where no phase has one."""
        if not modulated and not any(Q_GLOB in s.turn_on for s in self.stages):
            preset = preset.model_copy(update={"stages": [
                s.model_copy(update={"turn_on": [g for g in s.turn_on if g != Q_GLOB]})
                for s in preset.stages]})
        if self.lebail_passes == 1 and mode not in (None, "lebail"):
            preset = preset.model_copy(update={"lebail_passes": 1})
        if self.closing_window_tol is None and preset.closing_window_tol == "auto":
            freed = [f"phases.0.{name}" for name in MAGNETIC_WIDTH_NAMES
                     for stage in preset.stages for glob in stage.turn_on
                     if fnmatchcase(f"phases.0.{name}", glob)]
            if default_closing_window_tol(freed) is None:
                preset = preset.model_copy(update={"closing_window_tol": None})
        return preset == self
