"""What a joint fit over time-of-flight banks owes its reader about the banks.

A joint fit sums the banks' χ² with unit weights, each point weighted by 1/σ²
from the file's propagated counting statistics (``joint._refuse_sigma_less_banks``
says why), and shares the structure.  Its answer is one set of numbers, so
which bank determined which number, whether the banks agree, and whether their
σ can carry the weight are questions the pooled statistics cannot answer.  Four
codes answer them, each raised from :class:`rietx.joint.JointRefinement`
when the list holds at least one bank and two patterns (the documented defaults
it rests on are in ``docs/practice.md``, "Several time-of-flight banks in one fit"):

* ``BANK_WEIGHT_SHARES`` (info): per pattern, the shares of points, χ²,
  Bragg weight Σ((y_calc − y_bkg)/σ)² and, per shared column, Fisher
  information diag(J_hᵀJ_h)/diag(JᵀJ).
* ``BANK_MISFIT_ABOVE_OTHERS`` (warning): a bank whose reduced χ² stands well
  above the other banks' median, with its shares of the banks' excess χ² and
  of the Bragg weight.
* ``BANK_SIGMA_SUSPECT`` (warning): a bank's esd column is not its own
  channel-to-channel scatter.
* ``BANK_REFERENCE_NOT_HIGHEST_ANGLE`` (warning): the DIFC held to pin the
  cell's scale is not the backscattering bank's.

``BANK_LEAVE_ONE_OUT`` (info) is the opt-in fifth, ``fit(leave_one_out=True)``,
built in ``joint.py`` because it refits.
"""

from __future__ import annotations

import numpy as np

from ..model import rows as row_layout
from ..optimize.least_squares import NFEV_PER_ITERATION
from ..schemas.common import Diagnostic

#: ``BANK_MISFIT_ABOVE_OTHERS`` fires on a bank whose reduced χ² is more than this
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
#: ×(1 + 5e-3) reads 1.54 there (2026-12-10).  Untested beyond ISIS, LANSCE
#: and J-PARC banks.
MISFIT_CHI2_RATIO = 2.0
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
#: ``Stage.max_iter`` of each opt-in leave-one-out refit
#: (``fit(leave_one_out=True)``): a runaway guard, never a timer.  The driver
#: caps residual evaluations at ``NFEV_PER_ITERATION`` times it
#: (:func:`refit_cap`), the unit ``StageResult.n_iterations`` counts and the
#: rows print.  A refit stopped there settles nothing: its row carries no
#: value.  The refit frees the answer's free set from the answer.  The synthetic
#: offset pair of ``tests/test_tof_multibank.py`` converges in 3 and 4
#: evaluations (#2018 round 2); on HRPD LaTaO4 (furnace and room-temperature
#: runs, both DIFCs held) the refits took 6-11, and 7-36 with a bank's rise
#: and decay rates free (2026-12-10); a test reaches the cap.
LEAVE_ONE_OUT_MAX_ITER = 10


def refit_cap() -> int:
    """:data:`LEAVE_ONE_OUT_MAX_ITER` in residual evaluations, the driver's cap."""
    return LEAVE_ONE_OUT_MAX_ITER * NFEV_PER_ITERATION


def _is_bank(model) -> bool:
    return getattr(model, "axis", "two_theta") == "tof"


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


def misfit_above_others(models, per_ycalc, per_ybkg, n_free, weights) -> list[Diagnostic]:
    """``BANK_MISFIT_ABOVE_OTHERS``: a bank whose per-point misfit stands out.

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

    χ² here is each bank's own, without the caller's ``weights``: they say how
    hard a bank pulls, not how well it is fitted, and multiplied in they make a
    clean bank at weight 4 read χ²_red 4 and hide a misfitting one at 0.2.  The
    Bragg weight is the pull, so it carries them.
    """
    banks = [h for h, m in enumerate(models) if _is_bank(m)]
    if len(banks) < 2:
        return []
    chi2 = {h: float(np.sum(((models[h].y_obs - per_ycalc[h])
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
                level="warning", code="BANK_MISFIT_ABOVE_OTHERS", where=[f"pattern.{h}"],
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
    """Whether bank ``h``'s DIFC can move: a free column, or a row tied to one."""
    moving = set(mtable.moving_paths)
    return (f"pattern.{h}.instrument.source.difc" in moving
            or "instrument.source.difc" in moving)


def reference_bank(models, mtable) -> int | None:
    """The bank whose DIFC pins the scale: the highest-angle bank holding it.

    A sample-position error moves a reflection's flight time by
    dt/t = dL/L + cot θ·dθ (a path-length and an angle error): the cot θ term
    is smallest at backscattering, so the highest-angle bank carries the least
    of it and is the best reference (McCusker et al. 1999, p. 45).  A bank
    "holds" its DIFC when nothing moves it: not a free column and not a row
    tied to one (:attr:`MultiParameterTable.moving_paths`).
    """
    held = [h for h, m in enumerate(models) if _is_bank(m) and not _difc_free(mtable, h)]
    return max(held, key=lambda h: _bank_angle(mtable, h)) if held else None


def reference_not_highest(models, mtable) -> list[Diagnostic]:
    """``BANK_REFERENCE_NOT_HIGHEST_ANGLE``: a lower-angle bank pins the scale.

    dt/t = dL/L + cot θ·dθ, so a sample-position error moves the
    backscattering bank least; the cell then carries the position error of
    the bank whose DIFC is held, and a lower-angle reference carries more of
    it than the highest-angle bank would.
    """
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
