"""The covariance of a history step, computed again at its stored values (WP-1990).

A step stores each parameter's own esd and no correlation between two of them
(root CLAUDE.md, History nodes), so a number built from several parameters (a
weight fraction, a cell volume, a bond length) has no esd until a covariance
exists.  :func:`covariance_at` takes one Jacobian at the stored values and reads
it through the function a solve reads its own through
(:func:`~.least_squares.measure_uncertainties`).  Nothing is refined and
nothing is written.

**The step's own esds decide whether the answer is used.**  They are the fit's,
so each column's recomputed esd has a reference value.

- A column off by more than :data:`RECORD_AGREEMENT` is marked as measuring
  nothing, and so is one the fit gave no esd.  Every number built on it is then
  absent, by the rule a flat column already follows (WP-1110).
- A column that agrees takes the recorded esd, so one quantity has one esd
  wherever it is shown, and only the correlations are new.
- A Le Bail stage divides the intensities again after its last solve, so the
  χ² a step records is not the one its esds were scaled by.  That puts every
  column off by one factor, which is read off the columns, and each is held to
  the same bar after it.  The peak heights must be the solve's
  (``refine._solved_model``): with the stored ones the columns disagree among
  themselves by up to 30 %.

**Which columns the solve had** is not on the step: ``free_paths`` lists a
parameter the stage held (WP-1301) among the free ones, and neither a held row
nor an unmeasured one has a recorded esd.  Both readings are therefore tried,
the declared set first, and the second only where the first disagrees.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..model.origin import compile_origin
from .least_squares import (
    ResolvedTable,
    Uncertainties,
    _FiniteJacobianGuard,
    _jacobian_for,
    _make_residual,
    _NonFiniteJacobian,
    measure_uncertainties,
    without_esd,
)
from .statistics import count_free_parameters

#: How far a recomputed esd may sit from the one the fit recorded, as a
#: fraction, and still be read as the fit's.  An esd is quoted as at most 19 in
#: its last two digits (the IUCr's rule of 19), so an error under 2.6 % moves
#: it by less than half a unit there, and this bar sits inside that.  It checks
#: each column's own esd.  What is built on them is measured in WP-1990's
#: handover of 2026-12-23, and bounded by ``tests/test_step_covariance.py`` and
#: ``test_sample2_brucite_march_dollase``.
#: *(Chosen: WP-1990, 2026-12-23 — tight enough that no printed esd changes)*
RECORD_AGREEMENT = 0.01


@dataclass
class StepCovariance:
    """What a result build needs in place of a solve's outcome."""

    theta: np.ndarray
    #: as :class:`~.least_squares.LSQOutcome` spells it, ``inf`` where a column
    #: measured nothing, which ``measure_screens`` blanks a pair on
    stderr_internal: np.ndarray
    correlation: np.ndarray
    subspace: object | None
    esd_inflation: float | None
    background_esd: np.ndarray | None
    #: the table's columns, its test of each moment angle and the length of a
    #: Pawley block, as :class:`~.least_squares.LSQOutcome` spells them, for
    #: ``strategy.staged.measure_screens``
    jac: np.ndarray
    moment_angle_tests: list | None
    n_aux: int
    #: the strain-face test's ratios, as :class:`~.least_squares.LSQOutcome`
    #: spells them, for the ρ of a coefficient whose esd the floor sets
    face_esd_ratios: dict[str, float] | None
    #: a Pawley step's resolved table correlations, as
    #: :class:`~.least_squares.LSQOutcome` spells them
    resolved: ResolvedTable | None
    #: the free columns whose esd did not match the record, now absent
    withheld: list[str]


def _agree(mine: float | None, recorded: float | None) -> bool:
    if mine is None or recorded is None:
        return mine is recorded
    return recorded > 0.0 and abs(mine / recorded - 1.0) <= RECORD_AGREEMENT


@dataclass
class _Linearised:
    """The residual and its Jacobian at a table's values."""

    x: np.ndarray
    free: list[str]
    fun: np.ndarray
    jac: np.ndarray
    residual: object
    jacobian: object


@dataclass
class _Reading:
    """One free set's esds, and the columns they disagree with the record on."""

    at: _Linearised
    unc: Uncertainties
    #: the fit's χ² and serial-correlation factor over the ones measured here
    factor: float
    esds: dict[str, float]
    bad: list[int]
    #: a merged Pawley group's summed-intensity esds, which no step records
    group_sums: list | None


def _linearise(model, table, wider: _Linearised | None = None) -> _Linearised | None:
    """The Jacobian at ``table``'s values, or ``None`` where it is not finite.

    ``wider`` is the same model's with more columns free: its rows are these
    rows and its columns hold these, so nothing is evaluated.
    """
    free = list(table.free_paths)
    residual = _make_residual(model, table)
    jacobian = _FiniteJacobianGuard(_jacobian_for(model, table, "numpy"))
    if wider is not None:
        keep = set(free)
        n = len(wider.free)
        cols = [i for i, p in enumerate(wider.free) if p in keep]
        cols += range(n, len(wider.x))
        return _Linearised(wider.x[cols], free, wider.fun, wider.jac[:, cols],
                           residual, jacobian)
    x = table.x0()
    if model.pawley is not None:
        x = np.concatenate([x, model.pawley_x0()])
    fun = residual(x)
    if not np.all(np.isfinite(fun)):
        return None
    try:
        jac = np.asarray(jacobian(x))
    except _NonFiniteJacobian:
        return None
    return _Linearised(x, free, fun, jac, residual, jacobian)


def _read(model, table, at: _Linearised | None, recorded: dict[str, float],
          statistics) -> _Reading | None:
    """The covariance ``at`` gives, against the record, or ``None`` for none."""
    if at is None or len(at.fun) <= len(at.x):
        return None
    unc = measure_uncertainties(model, table, at.x, at.jac, at.fun,
                                probe=at.residual, face_jacobian=at.jacobian)
    if unc.stderr is None:
        return None
    # A stage solved on the windows its start gave it, and this compile's are
    # the answer's, so the residual here is not quite the solve's.  An esd is
    # √χ² times the serial-correlation factor times what the Jacobian says, and
    # the step recorded the first two.
    rows = at.fun[:model.n_points]
    chi2 = float(rows @ rows) / max(len(rows) - count_free_parameters(model, table), 1)
    factor = 1.0
    if chi2 > 0.0 and statistics.chi2 > 0.0:
        factor = float(np.sqrt(statistics.chi2 / chi2))
    if unc.esd_inflation and statistics.esd_inflation:
        factor *= statistics.esd_inflation / unc.esd_inflation
    n = len(at.free)
    esds = {p: factor * e for p, e in table.stderr_physical(
        at.x[:n], unc.stderr, unc.correlation, discarded=unc.subspace).items()}
    bad = [c for c, p in enumerate(at.free)
           if not _agree(esds.get(p), recorded.get(p))]
    ratios = [recorded[p] / esds[p] for p in at.free
              if recorded.get(p) and esds.get(p)]
    if ratios and any(cp.mode == "lebail" for cp in model.phases):
        common = float(np.median(ratios))
        scaled = {p: common * e for p, e in esds.items()}
        left = [c for c, p in enumerate(at.free)
                if not _agree(scaled.get(p), recorded.get(p))]
        if len(left) <= len(bad):
            factor, esds, bad = common * factor, scaled, left
    return _Reading(at, unc, factor, esds, bad,
                    None if model.pawley is None else model.pawley.group_sum_stderr)


def covariance_at(model, table, recorded: dict[str, float],
                  statistics) -> StepCovariance | None:
    """The covariance of ``table``'s free columns at its own values, or ``None``.

    ``recorded`` and ``statistics`` are the step's ``metrics.stderr`` and
    ``metrics.statistics``.  ``None`` where nothing can be measured: no
    recorded esd, no free column, fewer rows than columns, a Jacobian that is
    not finite, or no column that agrees.  ``table`` comes back holding what
    the kept reading held.
    """
    declared = list(table.free_paths)
    if not recorded or not declared:
        return None
    # what a stage adds to its compile before it solves: the ridge on a Pawley
    # intensity centred off the data, and the origin rows of a phase its free
    # set can slide (WP-1912)
    if model.pawley is not None:
        model.build_pawley_restraint()
    model.origin = compile_origin(model, table)
    whole = _linearise(model, table)
    read = _read(model, table, whole, recorded, statistics)
    held = [p for p in declared if p not in recorded]
    if held and len(held) < len(declared) and (read is None or read.bad):
        origin = model.origin
        table.set_vary(held, False)
        model.origin = compile_origin(model, table)
        same_rows = origin is None and model.origin is None
        other = _read(model, table,
                      _linearise(model, table, whole if same_rows else None),
                      recorded, statistics)
        if other is not None and (read is None or len(other.bad) < len(read.bad)):
            read = other
        else:
            table.set_vary(declared, True)
            model.origin = origin
    if model.pawley is not None:
        model.pawley.group_sum_stderr = None if read is None or read.bad else [
            None if e is None else read.factor * e for e in read.group_sums or []]
    if read is None or len(read.bad) == len(read.at.free):
        return None

    free = read.at.free
    wrong = set(read.bad)
    stderr = np.array(read.unc.stderr, dtype=np.float64)
    for c, p in enumerate(free):
        if c not in wrong and np.isfinite(stderr[c]):
            stderr[c] *= read.factor * recorded[p] / read.esds[p]
    stderr, subspace = without_esd(stderr, read.unc.subspace, read.bad)
    curve = None
    if not wrong and read.unc.background_esd is not None:
        curve = read.factor * read.unc.background_esd
    # no factor to make up, so this residual is the solve's and its own
    # serial-correlation factor is the one in the esds
    same = np.isclose(read.factor, 1.0, rtol=0.0, atol=1e-6)
    return StepCovariance(theta=read.at.x[:len(free)], stderr_internal=stderr,
                          correlation=read.unc.correlation, subspace=subspace,
                          esd_inflation=(read.unc.esd_inflation if same
                                         else statistics.esd_inflation),
                          background_esd=curve,
                          jac=read.at.jac[:, :len(free)],
                          moment_angle_tests=read.unc.moment_angle_tests,
                          n_aux=len(read.at.x) - len(free),
                          face_esd_ratios=read.unc.face_ratios,
                          resolved=read.unc.resolved,
                          withheld=[free[c] for c in read.bad])
