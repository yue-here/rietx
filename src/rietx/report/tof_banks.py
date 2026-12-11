"""What a joint fit over time-of-flight banks owes its reader about the banks.

A joint fit sums the banks' χ² with unit weights, each point weighted by 1/σ²
from the file's propagated counting statistics (``joint._refuse_sigma_less_banks``
says why), and shares the structure.  Its answer is one set of numbers, so
which bank determined which number, whether the banks agree, and whether their
σ can carry the weight are questions the pooled statistics cannot answer.  Six
codes answer them, each raised from :class:`rietx.joint.JointRefinement`
when the list holds at least one bank and two patterns (the documented defaults
it rests on are in ``docs/practice.md``, "Several time-of-flight banks in one fit"):

* ``BANK_WEIGHT_SHARES`` (info): per pattern, the shares of points, χ²,
  Bragg weight Σ((y_calc − y_bkg)/σ)² and, per shared column, Fisher
  information diag(J_hᵀJ_h)/diag(JᵀJ).
* ``BANK_DOMINATES_MISFIT`` (warning): a bank whose reduced χ² stands well
  above the other banks' median, with its shares of the banks' excess χ² and
  of the Bragg weight.
* ``BANK_CELL_INCONSISTENT`` (warning): with every DIFC held, a bank reads the
  shared cell at a different d-scale from the reference bank.
* ``BANK_SCALE_INCONSISTENT`` (info): vanadium-normalised banks whose
  absolute-normalisation factors (Paddison 2025; eq. 19 of its arXiv v1) disagree.
* ``BANK_SIGMA_SUSPECT`` (warning): a bank's esd column is not its own
  channel-to-channel scatter.
* ``BANK_REFERENCE_NOT_HIGHEST_ANGLE`` (warning): the DIFC held to pin the
  cell's scale is not the backscattering bank's.

``BANK_LEAVE_ONE_OUT`` (info) is the opt-in seventh, ``fit(leave_one_out=True)``,
built in ``joint.py`` because it refits.  So is the opt-in refit that measures a
``BANK_CELL_INCONSISTENT`` screen, ``fit(confirm_cell_offsets=True)``, whose
``BANK_CELL_UNCONFIRMED`` (info) keeps a screen the refit does not confirm
(:func:`cell_refit_diagnostic`).
"""

from __future__ import annotations

import math

import numpy as np

from ..model import rows as row_layout
from ..optimize import lapack
from ..optimize.least_squares import NFEV_PER_ITERATION
from ..schemas.common import Diagnostic

#: ``BANK_DOMINATES_MISFIT`` fires on a bank whose reduced χ² is more than this
#: factor above the other banks' median; the bank's share of the excess χ² and
#: of the Bragg weight are reported, and gate nothing (#2018, D160).
#: A sharper or better-counted bank legitimately shows a larger χ²_red (Toby
#: 2006, *Powder Diffr.* 21, 67, p. 69), so the factor keeps the ordinary spread
#: of reduced χ² across banks out.  Set on ISIS development data (the HRPD Si
#: fits, 1.0-1.3 on 2026-11-06, and GEM); public ISIS readings stay under it:
#: WISH 1.38 (MnNdMnSbO6), POLARIS Li7Zn0.5SiS6 1.12 (rietx) and 1.24 and 1.65
#: (the authors' TOPAS fits).  On LANSCE NPDF development runs (rietx fits)
#: the two long-d banks of two runs fire, and they carry unmodelled lines
#: between the reflections (2026-12-10).  The authors' GSAS-II fits of three
#: hexaferrites on SuperHRPD (J-PARC, doi:10.1107/S1600576723002133) read
#: 2.65-4.02 on the 172° backscattering bank and fire, with no known truth.
#: On synthetic WISH banks a 90° bank's DIFC offset by 3e-3 reads 2.3-4.96 and
#: fires in 60 of 60 fits, 1e-3 reads 1.08-1.48 and fires in none, and clean
#: fits read at most 1.09 (2026-12-09).  A real fault the shared cell absorbs
#: can stay under it: the public WISH fit with one bank's DIFC planted
#: ×(1 + 5e-3) reads 1.54 there, and ``BANK_CELL_INCONSISTENT`` flags it
#: (2026-12-10).  Untested beyond ISIS, LANSCE and J-PARC banks.
MISFIT_CHI2_RATIO = 2.0
#: ``BANK_CELL_INCONSISTENT`` fires above this |Δd/d| as well as above
#: :data:`INCONSISTENT_SIGMA` esds: the HRPD era-to-era calibration scatter is
#: 2-6e-4 in bank 2 and the furnace sample-position offset −1.65e-3
#: (measured on HRPD focused banks, 2026-11-06; the data are not in the tree), so a
#: smaller difference is inside what a delivered calibration promises.
CELL_SCALE_TOLERANCE = 2e-4
#: The significance both consistency codes ask of a difference, in esds.
INCONSISTENT_SIGMA = 3.0
#: ``BANK_SIGMA_SUSPECT``'s band on (lag-difference scatter)/(propagated σ).
#: Measured 0.92-1.04 on the three HRPD Si banks and 1.0-1.28 on the LaTaO4
#: banks (2026-11-06), and 0.78-0.87 at lags 2-3 on the five public WISH bank
#: pairs (MnNdMnSbO6, DataShare 10.7488/ds/1408), which the earlier 0.8 edge
#: flagged.  The lower edge 0.7 was retuned on those WISH banks and on
#: ordinarily reduced GEM development banks (2026-11-09).  Poisson synthetic
#: banks read 0.88-1.11 in 240 fits.  A badly fitted WISH set (CaFeFeNbO6
#: 300 K, χ²_red 26-63, DataShare 10.7488/ds/7460) reads 1.17-2.08: the band
#: reads misfit as σ when the fit is poor.  Beyond ISIS (2026-12-10): J-PARC
#: SuperHRPD (doi:10.1107/S1600576723002133, the authors' fits) 0.93-1.03;
#: POLARIS (doi:10.1021/acs.chemmater.2c00320, the authors' fits) 0.82-0.85,
#: and 0.66 on bank 5 at 448 K, whose σ is about 1.5× its scatter; SNS POWGEN
#: and LANSCE NPDF development banks (rietx fits) inside it when well fitted,
#: while NPDF long-d banks with unmodelled lines between the reflections cross
#: the upper edge, rising with lag.  σ := √y on normalised data reads 0.02-0.06
#: on SuperHRPD and POLARIS.  Measured on ISIS, SNS (POWGEN), LANSCE (NPDF)
#: and J-PARC (SuperHRPD) banks; development data.
SIGMA_RATIO_BAND = (0.7, 1.25)
#: The lags of the σ test, in channels.  Short, because the difference is of
#: y − y_calc and a fitted model misfits between peaks: on the HRPD Si banks
#: (χ²_red 12-13) the ratio is 1.00 at lag 1 and rises to 2.1-2.2 at lag 20,
#: which is the misfit's structure and not σ (2026-11-06, T-5 acceptance).
#: Not lag 1, the neighbour correlation that rebinning leaves, not a σ error:
#: chosen on the GEM development banks and the public WISH banks (2026-11-09),
#: where on WISH (DataShare 10.7488/ds/1408) lag 1 reads 0.66-0.71 against
#: 0.78-0.89 at lags 2-3 (2026-12-09).  Lag 1 is not depressed on SNS POWGEN,
#: LANSCE NPDF or J-PARC SuperHRPD banks (the authors' fits: 0.90-1.04 against
#: 0.92-1.04); it is on POLARIS (0.48-0.77 against 0.64-0.86), and where it
#: is, lags 2-20 read flat (2026-12-10).
SIGMA_LAGS = (2, 3)
#: Pairs a lag needs before it is read.  A coverage gap, not only a guard: on
#: POLARIS Li7Zn0.5SiS6 448 K with its sample can (four phases, the open data
#: of doi:10.1021/acs.chemmater.2c00320) every bank offers fewer than 10
#: peak-free pairs per lag, so the test is silent there by construction, as on
#: a dense GEM development pattern.  Honest white noise falls outside the band
#: 10.5 % / 5.1 % / 1.3 % of the time at 20 / 30 / 50 pairs (0.1 % at 100);
#: the silent banks measured offer under 40 pairs, a window-width gap a lower
#: floor does not reach (2026-12-10).
SIGMA_MIN_PAIRS = 50
#: Relative step of the central difference giving a bank's ∂y/∂ln DIFC column.
DIFC_STEP = 1e-5
#: ``Stage.max_iter`` of the opt-in confirming refit
#: (``fit(confirm_cell_offsets=True)``) and of each leave-one-out refit: a
#: runaway guard, never a timer.  The driver caps residual evaluations at
#: ``NFEV_PER_ITERATION`` times it (:func:`refit_cap`), the unit
#: ``StageResult.n_iterations`` counts and the rows print.  The refit frees the
#: answer's free set, profile rates included.  On POLARIS Li7Zn0.5SiS6 (the open
#: data of doi:10.1021/acs.chemmater.2c00320) that free set ran 114
#: evaluations, the last 111 trading a rise rate against the DIFC (2026-12-09),
#: so the opt-in there ends at the cap, reports ``max_iter`` and leaves the
#: screen standing ("settled nothing").  The synthetic offset pair of
#: ``tests/test_tof_multibank.py`` converges in 4 evaluations, and in 13-15
#: with a rise rate free (#2018 round 2); a test reaches the cap.
CELL_REFIT_MAX_ITER = 10


def refit_cap() -> int:
    """:data:`CELL_REFIT_MAX_ITER` in residual evaluations, the driver's cap."""
    return CELL_REFIT_MAX_ITER * NFEV_PER_ITERATION


def _is_bank(model) -> bool:
    return getattr(model, "axis", "two_theta") == "tof"


def _sci(x: float) -> str:
    """``2e-4``, as the explanations write a tolerance."""
    m, e = f"{x:.0e}".split("e")
    return f"{m}e{int(e)}"


def _pct(x: float) -> str:
    return f"{100.0 * x:.0f}"


def _shares(values) -> list[float]:
    total = float(sum(values))
    return [float(v) / total if total > 0 else 0.0 for v in values]


def _dense_jac(jac) -> np.ndarray | None:
    if jac is None:
        return None
    to = getattr(jac, "toarray", None)
    return np.asarray(to() if to is not None else jac, dtype=np.float64)


def _hist_rows(models) -> list[slice]:
    """Each pattern's *data* rows in the stacked residual.

    The stack is every pattern's data rows, then every pattern's rows below its
    data (the background penalty, Pawley restraints), so a pattern's data sit at
    the running sum of the data blocks.  Each block's size is read from
    ``model/rows.py``'s layout, never restated from ``n_points``.
    """
    out, start = [], 0
    for m in models:
        n = row_layout.block(m, "data").n
        out.append(slice(start, start + n))
        start += n
    return out


def _data_jac(J, models) -> np.ndarray | None:
    """The Jacobian's data rows, or ``None`` when it has fewer rows than the
    patterns have data.  Penalty rows below the data are dropped: they act on
    the background columns, which the Fisher shares and the DIFC step do not read."""
    if J is None:
        return None
    n_data = _hist_rows(models)[-1].stop
    return J[:n_data] if J.shape[0] >= n_data else None


def _family(path: str) -> str:
    """The family a shared column's Fisher share is summed over, so the
    message carries one share per kind of parameter rather than one per atom."""
    tail = path.rsplit(".", 1)[-1]
    if ".cell." in path:
        return "cell"
    if ".dof." in path or tail in ("x", "y", "z"):
        return "coordinates"
    if tail == "biso" or ".adp." in path:
        return "ADPs"
    if tail == "occ":
        return "occupancies"
    return path


def weight_shares(models, mtable, per_ycalc, per_ybkg, jac, weights) -> list[Diagnostic]:
    """``BANK_WEIGHT_SHARES``: which pattern determines which number.

    The Fisher shares are summed per family of shared column (:func:`_family`):
    cell, coordinates, ADPs, occupancies, and any other shared path by name.
    """
    n = len(models)
    pts = [m.n_points for m in models]
    chi2 = [w * float(np.sum(((m.y_obs - yc) / m.sigma) ** 2))
            for m, yc, w in zip(models, per_ycalc, weights, strict=True)]
    bragg = [w * float(np.sum(((yc - yb) / m.sigma) ** 2))
             for m, yc, yb, w in zip(models, per_ycalc, per_ybkg, weights, strict=True)]
    parts = [f"points {'/'.join(_pct(s) for s in _shares(pts))} %",
             f"χ² {'/'.join(_pct(s) for s in _shares(chi2))} %",
             f"Bragg weight {'/'.join(_pct(s) for s in _shares(bragg))} %"]
    J = _data_jac(_dense_jac(jac), models)
    if J is not None and mtable.n_shared:
        rows = _hist_rows(models)
        families: dict[str, list[int]] = {}
        for k, path in enumerate(mtable.free_paths[:mtable.n_shared]):
            families.setdefault(_family(path), []).append(k)
        for name, ks in families.items():
            total = float(np.sum(J[:, ks] ** 2))
            if total <= 0.0:
                continue
            per = [float(np.sum(J[r][:, ks] ** 2)) / total for r in rows]
            parts.append(f"{name} {'/'.join(_pct(s) for s in per)} %")
    elif mtable.n_shared:
        parts.append("Fisher shares not computed: no Jacobian with a row for "
                     "every channel reached the report")
    order = ", ".join(f"pattern {h}" for h in range(n))
    return [Diagnostic(
        level="info", code="BANK_WEIGHT_SHARES",
        message=(f"Shares per pattern ({order}): " + "; ".join(parts) + ". "
                 "The Bragg weight is the pull on scale, ADPs and occupancies; a "
                 "column's Fisher share is the pull on that shared parameter. A "
                 "bank's χ² share follows its point count, not its information."),
        suggestion=None)]


def dominates_misfit(models, per_ycalc, per_ybkg, n_free, weights) -> list[Diagnostic]:
    """``BANK_DOMINATES_MISFIT``: a bank whose per-point misfit stands out.

    Fires on a time-of-flight bank with excess χ² whose reduced χ² is above
    :data:`MISFIT_CHI2_RATIO` times the other banks' median.  Its share of the
    banks' positive excess χ² and its share of every pattern's Bragg weight are
    reported as numbers and gate nothing: a share follows point count, so a
    share gate silenced two banks misfitting together and low-count banks.

    Ranks the time-of-flight banks against each other only.  A constant-
    wavelength or X-ray scan in the same list is left out of the excess, the
    share and the median: its reduced χ² is set by another instrument's
    resolution and counting, and a combined fit's scan can hold nearly all of
    the excess (the authors' TOPAS fits of Li7Zn0.5SiS6 with five POLARIS banks
    and an I11 scan put 0.95-0.98 of it on the scan,
    doi:10.1021/acs.chemmater.2c00320), which says nothing about the banks.
    Silent with fewer than two banks.
    """
    banks = [h for h, m in enumerate(models) if _is_bank(m)]
    if len(banks) < 2:
        return []
    chi2 = {h: weights[h] * float(np.sum(((models[h].y_obs - per_ycalc[h])
                                         / models[h].sigma) ** 2)) for h in banks}
    dof = {h: max(models[h].n_points - n_free[h], 1) for h in banks}
    excess = {h: chi2[h] - dof[h] for h in banks}
    red = {h: chi2[h] / dof[h] for h in banks}
    positive = sum(e for e in excess.values() if e > 0.0)
    bragg = _shares([w * float(np.sum(((yc - yb) / m.sigma) ** 2))
                     for m, yc, yb, w in zip(models, per_ycalc, per_ybkg, weights,
                                             strict=True)])
    out = []
    for h in banks:
        med = float(np.median([red[k] for k in banks if k != h]))
        if excess[h] > 0.0 and red[h] > MISFIT_CHI2_RATIO * med:
            out.append(Diagnostic(
                level="warning", code="BANK_DOMINATES_MISFIT", where=[f"pattern.{h}"],
                value=excess[h] / positive,
                message=(f"Pattern {h}'s χ²_red is {red[h]:.3g}, above "
                         f"{MISFIT_CHI2_RATIO:g} × the other banks' median {med:.3g}. "
                         f"It holds {_pct(excess[h] / positive)} % of the banks' "
                         f"excess χ² (χ² − (N − p)) and {_pct(bragg[h])} % of the "
                         f"Bragg weight: its pull on the shared scale, ADPs and "
                         f"occupancies is that Bragg-weight share, and on each shared "
                         f"column its Fisher share (BANK_WEIGHT_SHARES). A sharper or "
                         f"better-counted bank legitimately shows a larger χ²_red "
                         f"(Toby 2006, p. 69): this locates the misfit, it does not "
                         f"condemn the bank. Measured on ISIS and LANSCE NPDF banks; "
                         f"on J-PARC SuperHRPD's published fits it fires on the 172° "
                         f"bank with no known truth; untested beyond these."),
                suggestion=(f"look at pattern {h}'s difference curve: crop its "
                            f"window, free its profile or background, add a phase "
                            f"or term missing from the model (an impurity, a "
                            f"sample-environment line, a magnetic phase), or drop "
                            f"it; a smaller weight still biases the shared "
                            f"parameters")))
    return out


def _bank_angle(mtable, h: int) -> float:
    return float(mtable.instruments[h].source.two_theta_bank_deg)


def _difc_free(mtable, h: int) -> bool:
    free = set(mtable.free_paths)
    return (f"pattern.{h}.instrument.source.difc" in free
            or "instrument.source.difc" in free)


def _cell_length_free(mtable) -> bool:
    return any(".cell." in p and p.rsplit(".", 1)[-1] in ("a", "b", "c")
               and not p.startswith("pattern.") for p in mtable.free_paths)


def reference_bank(models, mtable) -> int | None:
    """The bank whose DIFC pins the scale: the highest-angle bank holding it."""
    held = [h for h, m in enumerate(models) if _is_bank(m) and not _difc_free(mtable, h)]
    return max(held, key=lambda h: _bank_angle(mtable, h)) if held else None


def reference_not_highest(models, mtable) -> list[Diagnostic]:
    """``BANK_REFERENCE_NOT_HIGHEST_ANGLE``: a lower-angle bank pins the scale."""
    banks = [h for h, m in enumerate(models) if _is_bank(m)]
    if len(banks) < 2 or not any(_difc_free(mtable, h) for h in banks):
        return []
    top = max(banks, key=lambda h: _bank_angle(mtable, h))
    ref = reference_bank(models, mtable)
    if ref is None or not _difc_free(mtable, top):
        return []
    return [Diagnostic(
        level="warning", code="BANK_REFERENCE_NOT_HIGHEST_ANGLE",
        where=[f"pattern.{top}.instrument.source.difc"],
        value=_bank_angle(mtable, ref),
        message=(f"The DIFC held to pin the cell's scale is pattern {ref}'s "
                 f"(2θ = {_bank_angle(mtable, ref):g}°), while pattern {top}'s, "
                 f"the highest-angle bank (2θ = {_bank_angle(mtable, top):g}°), is "
                 f"free. dt/t = dL/L + cot θ·dθ, so a sample-position error moves "
                 f"the backscattering bank least, and the cell then carries the "
                 f"held bank's position error."),
        suggestion=(f"hold pattern.{top}.instrument.source.difc and free the others' "
                    f"(McCusker et al. 1999, p. 45)"))]


def cell_inconsistent(models, mtable, per_values, jac, weights) -> list[Diagnostic]:
    """``BANK_CELL_INCONSISTENT``: each held bank's d-scale against the reference.

    Read at the joint answer by one Gauss-Newton step: the joint Jacobian is
    extended by one column per non-reference bank whose DIFC is held, its
    ∂r/∂ln DIFC by central difference on that bank's compiled model, and the
    stacked residual is solved over the extended set.  The step on a bank's
    new column is ε = Δd/d, the d-scale that bank alone reads the shared cell
    at against the reference (d_h/d_joint = DIFC_fit/DIFC_held), with the esd
    of the extended covariance.  Linear in ε: an offset the joint fit has
    split leaves each bank a fraction of a peak width from its own optimum,
    where one step is the answer to the order the step is small in.  Silent
    unless a shared cell length is free, at least two banks hold their DIFC,
    and the Jacobian has a row for every channel; the penalty rows below the
    data (a P-spline background's) are left out of the step.

    **A screen, which a refit measures only when asked.**  Far from linear the
    step overshoots: on HRPD LaTaO4 in the furnace (χ²_red 159/169 with both
    DIFCs held) it read −2.37e-3 where a refit with the bank's DIFC free gives
    −1.75e-3, against −1.14e-3 and −1.11e-3 on the 483 K run.  So the row
    says its number is the linearised screen's and names the refit.
    ``JointRefinement.fit(confirm_cell_offsets=True)`` runs that refit from
    the answer with each flagged bank's DIFC free and reports its Δd/d
    (:func:`cell_refit_diagnostic`), the one-step reading beside it.  It is
    opt-in, as ``leave_one_out`` is, because it is a second joint fit: on
    POLARIS Li7Zn0.5SiS6 it ran 114 evaluations, hours on a laptop.
    """
    banks = [h for h, m in enumerate(models) if _is_bank(m)]
    if len(banks) < 2 or not _cell_length_free(mtable):
        return []
    ref = reference_bank(models, mtable)
    test = [h for h in banks if h != ref and not _difc_free(mtable, h)]
    J = _data_jac(_dense_jac(jac), models)
    if ref is None or not test or J is None:
        return []
    rows = _hist_rows(models)
    r = np.concatenate([
        math.sqrt(w) * (m.y_obs - np.asarray(m.evaluate(v), dtype=np.float64)) / m.sigma
        for m, v, w in zip(models, per_values, weights, strict=True)])
    cols = []
    for h in test:
        k = np.zeros(J.shape[0])
        k[rows[h]] = -math.sqrt(weights[h]) * difc_column(
            models[h], per_values[h]) / models[h].sigma
        cols.append(k)
    A = np.hstack([J, np.column_stack(cols)])
    norm = np.sqrt(np.sum(A ** 2, axis=0))
    norm[norm == 0.0] = 1.0
    An = A / norm
    step, *_ = lapack.lstsq(An, -r, rcond=None)
    dof = max(A.shape[0] - A.shape[1], 1)
    s2 = float(np.sum((r + An @ step) ** 2)) / dof
    cov = lapack.pinv(An.T @ An) * s2
    out = []
    for i, h in enumerate(test):
        c = J.shape[1] + i
        eps = float(step[c] / norm[c])
        esd = float(math.sqrt(max(cov[c, c], 0.0)) / norm[c])
        if cell_confirmed(eps, esd):
            out.append(cell_diagnostic(mtable, h, ref, eps, esd, screen=None))
    return out


def difc_column(model, values, step: float = DIFC_STEP) -> np.ndarray:
    """∂y/∂ln DIFC of one bank, by a central difference of relative size ``step``.

    ``tests/test_tof_multibank.py`` bounds its error against a finer step.
    """
    v = dict(values)
    difc = v["instrument.source.difc"]
    v["instrument.source.difc"] = difc * (1.0 + step)
    up = np.asarray(model.evaluate(v), dtype=np.float64)
    v["instrument.source.difc"] = difc * (1.0 - step)
    dn = np.asarray(model.evaluate(v), dtype=np.float64)
    return (up - dn) / (2.0 * step)


def cell_diagnostic(mtable, h: int, ref: int, eps: float, esd: float, *,
                    screen: float | None, refit: str = "") -> Diagnostic:
    """One ``BANK_CELL_INCONSISTENT`` warning.  ``screen`` is the one-step
    reading when ``eps`` is the confirming refit's, ``None`` when ``eps`` is the
    one-step reading itself, a linearised estimate and not a measurement;
    ``refit`` is what the confirming refit did (its status and evaluations)."""
    how = ("Linearised at the joint answer (one Gauss-Newton step with this bank's "
           "DIFC added): a screen, not a measurement, and where the fit is far from "
           "linear, one step can be several times off." if screen is None else
           f"Measured by a refit from the joint answer with this bank's DIFC free "
           f"({refit}); the one-step screen read {screen:+.3g}.")
    fix = _cell_fix(h, ref)
    if screen is None:
        fix += (", or fit with confirm_cell_offsets=True to have the fit run that "
                "refit and report it")
    return Diagnostic(
        level="warning", code="BANK_CELL_INCONSISTENT",
        where=[f"pattern.{h}.instrument.source.difc"], value=eps,
        message=(f"Pattern {h} (2θ = {_bank_angle(mtable, h):g}°) reads the shared "
                 f"cell at Δd/d = {eps:+.3g} ± {esd:.2g} against pattern {ref} "
                 f"(2θ = {_bank_angle(mtable, ref):g}°, the reference), with every "
                 f"DIFC held. That is a sample-position or calibration offset of the "
                 f"bank, and the joint cell splits it between the banks. {how}"),
        suggestion=fix)


def _cell_fix(h: int, ref: int) -> str:
    return (f"free pattern.{h}.instrument.source.difc (or its TZERO) and keep "
            f"pattern.{ref}.instrument.source.difc held, then refit")


def _unconfirmed_fix(h: int, ref: int) -> str:
    """``BANK_CELL_UNCONFIRMED``'s suggestion: the refit that just ran, and
    the one with this bank's profile rates held, neither picked.  A rate the
    answer freed stays free in the confirming refit and can trade against the
    DIFC (POLARIS, 114 evaluations).  Held, the reading follows the values
    held: on POLARIS Li7Zn0.5SiS6 bank 1 reads Δd/d +1.7e-5 with its rates
    at the joint answer and +4.0e-3 at the instrument file's; on a synthetic
    pair the joint answer's rates keep a third to a half of a planted offset
    (#2018 round 2).  So the suggestion asks for the comparison, not one
    hold."""
    return (f"{_cell_fix(h, ref)}; or, since a profile rate freed beside the DIFC "
            f"can trade against it, refit with pattern {h}'s rates "
            f"(profile_tof.alpha*, beta*) held, once at the joint answer and once "
            f"at the bank's calibration values: a DIFC that moves with the rates "
            f"is that trade, not a cell offset")


def cell_refit_diagnostic(mtable, h: int, ref: int, screen: Diagnostic, *,
                          eps: float | None, esd: float | None, status: str,
                          n_evals: int | None) -> Diagnostic:
    """What ``fit(confirm_cell_offsets=True)`` writes for one flagged bank.

    ``screen`` is the bank's one-step row; ``eps`` and ``esd`` the refit's
    Δd/d and its esd, on the screen's basis (``stderr_uncorrected``), ``None``
    where the refit gave none; ``status`` the refit's (``"cancelled"`` or
    ``"not run"`` when it did not finish).  A converged refit that passes the
    firing test replaces the screen (:func:`cell_diagnostic`).  One that does
    not leaves the screen as a ``BANK_CELL_UNCONFIRMED`` info row carrying both
    readings, never deleted: a second code, since a code raises at one level.  A refit that did not converge, or gave no esd, settles nothing,
    so the screen's warning stands with the refit's reading beside it.
    """
    ran = (f"refit {status}, {n_evals} evaluations, cap "
           f"{refit_cap()} evaluations"
           if n_evals is not None else f"refit {status}")
    got = ("no Δd/d" if eps is None else
           f"Δd/d = {eps:+.3g} ± {esd:.2g}" if esd is not None else
           f"Δd/d = {eps:+.3g} with no esd")
    if status == "converged" and eps is not None and esd is not None:
        if cell_confirmed(eps, esd):
            return cell_diagnostic(mtable, h, ref, eps, esd, screen=screen.value,
                                   refit=ran)
        return Diagnostic(
            level="info", code="BANK_CELL_UNCONFIRMED", where=list(screen.where),
            value=eps,
            message=(f"Pattern {h}: the one-step screen read Δd/d = "
                     f"{screen.value:+.3g} against pattern {ref}; a refit from the "
                     f"joint answer with this bank's DIFC free reads {got} ({ran}), "
                     f"below the bar (|Δd/d| above "
                     f"{INCONSISTENT_SIGMA:g} esd and above {_sci(CELL_SCALE_TOLERANCE)}). "
                     f"Not confirmed means not measurable with this refit's free set, "
                     f"not that the banks agree."),
            suggestion=_unconfirmed_fix(h, ref))
    return screen.model_copy(update={"message": (
        f"{screen.message} The confirming refit settled nothing: it read {got} "
        f"({ran})."), "suggestion": _cell_fix(h, ref)})


def cell_confirmed(eps: float, esd: float) -> bool:
    """The firing test, applied to the screen and to the confirming refit
    alike, on one esd basis: √(χ²_red·(JᵀJ)⁻¹) without the Bérar-Lelann
    factor, the screen's own and the refit's ``stderr_uncorrected``."""
    return abs(eps) > CELL_SCALE_TOLERANCE and abs(eps) > INCONSISTENT_SIGMA * esd


def scale_inconsistent(models, mtable, per_values, esd_of) -> list[Diagnostic]:
    """``BANK_SCALE_INCONSISTENT``: normalisation factors that disagree.

    On a vanadium-normalised bank (one declaring no incident spectrum) the
    absolute-normalisation factor is s_t ∝ scale·sinθ/DIFC (Paddison 2025,
    *J. Appl. Cryst.* 58, 1022, eq. 19 of the arXiv v1, with the d⁴·sinθ
    Lorentz factor rietx uses too).  Banks normalised to one vanadium are one
    physical quantity, so their s_t should agree (our inference from the
    equation; the paper reports one bank).  A disagreement points at
    absorption, extinction or normalisation in the outlying bank.
    """
    banks = [h for h, m in enumerate(models) if _is_bank(m)
             and getattr(mtable.instruments[h].source.incident_spectrum, "itype", 0) == 0]
    if len(banks) < 2:
        return []
    out = []
    n_phases = min(len(m.phases) for m in models)
    for ip in range(n_phases):
        rows = []
        for h in banks:
            path = f"pattern.{h}.phases.{ip}.scale"
            esd = esd_of(path)
            if esd is None:
                continue
            v = per_values[h]
            q = (v[f"phases.{ip}.scale"] * math.sin(math.radians(0.5 * _bank_angle(mtable, h)))
                 / v["instrument.source.difc"])
            rel = esd / v[f"phases.{ip}.scale"] if v[f"phases.{ip}.scale"] else math.inf
            rows.append((h, q, rel))
        if len(rows) < 2:
            continue
        ref = max(rows, key=lambda t: _bank_angle(mtable, t[0]))
        bad = [(h, q / ref[1] - 1.0, math.hypot(rel, ref[2]))
               for h, q, rel in rows if h != ref[0]]
        bad = [b for b in bad if abs(b[1]) > INCONSISTENT_SIGMA * b[2]]
        if bad:
            worst = max(bad, key=lambda b: abs(b[1]))
            out.append(Diagnostic(
                level="info", code="BANK_SCALE_INCONSISTENT",
                where=[f"pattern.{h}.phases.{ip}.scale" for h, _r, _e in bad],
                value=worst[1],
                message=(f"Phase {ip}: the banks' normalisation factors "
                         f"scale·sinθ/DIFC (Paddison 2025; eq. 19 of its arXiv v1) differ from "
                         f"pattern {ref[0]}'s by "
                         + ", ".join(f"{100 * r:+.2g} % (pattern {h}, ± {100 * e:.2g})"
                                     for h, r, e in bad)
                         + ". On banks normalised to one vanadium these are one "
                           "quantity; a difference points at absorption, extinction "
                           "or normalisation in the outlying bank."),
                suggestion=("check the bank's absorption (capillary radius, packing) "
                            "and its vanadium normalisation before reading its ADPs")))
    return out


def sigma_lag_ratios(model, y_calc) -> dict[int, float]:
    """Lag-difference scatter over the propagated σ, per lag, off every window.

    For each lag k in :data:`SIGMA_LAGS`, the standard deviation of
    ((y − y_calc)[i+k] − (y − y_calc)[i]) / √(σ_i² + σ_{i+k}²) over pairs both
    outside every frozen reflection window.  1 when σ is the channel-to-channel
    scatter; a reading that grows with lag is signal between the reflections.
    A lag with fewer than :data:`SIGMA_MIN_PAIRS` peak-free pairs is left out.
    """
    n = model.n_points
    inside = np.zeros(n, dtype=bool)
    for idx, _seg in getattr(model, "flat_windows", ()):
        inside[np.asarray(idx, dtype=np.intp)] = True
    free = ~inside
    d = model.y_obs - np.asarray(y_calc, dtype=np.float64)
    s = model.sigma
    ratios: dict[int, float] = {}
    for k in SIGMA_LAGS:
        if k >= n:
            continue
        m = free[:-k] & free[k:]
        if int(m.sum()) < SIGMA_MIN_PAIRS:
            continue
        z = (d[k:] - d[:-k])[m] / np.sqrt(s[k:] ** 2 + s[:-k] ** 2)[m]
        ratios[k] = float(np.std(z))
    return ratios


def sigma_ratio(model, y_calc) -> float | None:
    """The median over :data:`SIGMA_LAGS` of :func:`sigma_lag_ratios`, or
    ``None`` with too few peak-free pairs at every lag."""
    ratios = sigma_lag_ratios(model, y_calc)
    return float(np.median(list(ratios.values()))) if ratios else None


def sigma_suspect(h: int, model, y_calc, *, measured: bool) -> list[Diagnostic]:
    """``BANK_SIGMA_SUSPECT``: σ that is not the bank's own scatter.

    ``measured``: whether the σ is the file's; a √y fallback is not tested.
    """
    lags = sigma_lag_ratios(model, y_calc) if measured else {}
    ratio = float(np.median(list(lags.values()))) if lags else None
    lo, hi = SIGMA_RATIO_BAND
    if ratio is None or lo <= ratio <= hi:
        return []
    readings = ", ".join(f"lag {k}: {r:.3g}" for k, r in lags.items())
    return [Diagnostic(
        level="warning", code="BANK_SIGMA_SUSPECT", where=[f"pattern.{h}"], value=ratio,
        message=(f"Pattern {h}'s channel-to-channel scatter off the reflections is "
                 f"{ratio:.3g} × its esd column ({readings}, in channels). A joint "
                 f"fit weights each point by 1/σ²: if this scatter is counting noise, "
                 f"the bank carries {ratio ** 2:.2g} × the weight its counts justify "
                 f"against the others. A reading that grows with lag is unmodelled "
                 f"signal between the reflections, not σ. Measured on ISIS, SNS and "
                 f"LANSCE banks; J-PARC read on published fits."),
        suggestion=("check how the bank's σ was propagated through reduction "
                    "(rebinning, smoothing, a σ written as √y on normalised data) "
                    "before quoting the joint esds; if the scatter grows with lag, "
                    "model the extra lines first"))]
