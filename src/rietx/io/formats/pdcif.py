"""Powder CIF (pdCIF) — the IUCr interchange format for a measured profile.

Spec: IUCr pdCIF dictionary; Toby (2003), "CIF applications. XIII. CIFtbx and
pdCIF", J. Appl. Cryst. **36**, 1240.  Parsed through gemmi, so the CIF grammar
is not this package's problem; what is, is which of the alternative tags to
prefer and how a weight becomes a σ.

**The format is claimed on content as well as on the suffix** (issue #1449).
IUCr journals deposit Rietveld profiles as pdCIF under ``.rtv``, and a pdCIF is
as often saved ``.txt``.  Such a file fell to the ASCII catch-all, whose first
column is then ``_pd_proc_point_id``: the point number was read as 2θ and 2θ as
the intensity.  :func:`_looks_pdcif` is the content half.  The tags name the
columns, so reading by them repairs nothing and there is nothing to report.

**A profile measured at a constant step may state its 2θ as three numbers**
in place of a column (dictionary, ``_pd_meas.2theta_range_min``, ``_max`` and
``_inc``, and the same three under ``_pd_proc``).  :func:`_fixed_step` builds
the axis from them.  A block with a 2θ column is always read by its column.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np

from ...schemas.common import Diagnostic
from ...schemas.pattern import PatternData
from .base import (
    PatternFormat,
    ascending,
    divergence_slit,
    excluded_runs,
    head,
    integral,
    is_count_per_s,
    pattern_data,
    per_monitor,
    per_second,
    report_missing_points,
    report_varying_monitor,
    report_varying_time,
    sigma_by_arithmetic,
    varies,
)

#: pdCIF tag alternatives, in preference order.  A refinement CIF this build
#: writes states one grid and one intensity, the measured ones
#: (``io/cif/powder.py``), so the order decides only a foreign file stating
#: both, and is kept as it was so such a file reads as it did.
_PDCIF_TT = ("_pd_proc_2theta_corrected", "_pd_meas_2theta_scan")
#: The two item families that state a constant-step scan, and the three single
#: values each does it with.
_FAMILIES = ("_pd_proc", "_pd_meas")
_RANGE = ("_2theta_range_min", "_2theta_range_max", "_2theta_range_inc")
#: What a profile with no 2θ states its positions by, for the refusal.
_OTHER_POSITIONS = {
    "_pd_meas_time_of_flight": "times of flight",
    "_pd_proc_d_spacing": "d-spacings",
    "_pd_proc_recip_len_q": "values of Q",
    "_pd_proc_energy_incident": "energies",
    "_pd_proc_energy_detection": "energies",
    "_pd_proc_wavelength": "wavelengths",
    "_pd_meas_position": "distances along the detector",
    "_pd_meas_channel": "channel numbers",
}
#: ``_pd_proc_intensity_net`` is **last**, so a file stating a total column
#: beside it reads as it always did; a file stating only a net column (COD
#: 2242872, a TOPAS-Academic deposit) was refused before it.
_PDCIF_Y = ("_pd_proc_intensity_total", "_pd_meas_intensity_total",
            "_pd_meas_counts_total", "_pd_proc_intensity_net")
_PDCIF_NET = "_pd_proc_intensity_net"
#: The measured column whose unit the block may state, and may be a rate.
_PDCIF_MEAS = "_pd_meas_intensity_total"
#: The measured column the dictionary defines as raw counts, which may stand
#: beside a counting time of its own for each point.
_PDCIF_COUNTS = "_pd_meas_counts_total"
#: The incident beam recorded with each point, "to calibrate the flux on the
#: specimen" (dictionary).
_PDCIF_MONITOR = ("_pd_meas_counts_monitor", "_pd_meas_intensity_monitor")
#: The one for "measurements where intensity values are not counts"
#: (dictionary), so it may hold a rate.
_PDCIF_MONITOR_INTENSITY = "_pd_meas_intensity_monitor"
#: The authors' calculated curve, never read as y.
_PDCIF_CALC = ("_pd_calc_intensity_total", "_pd_calc_intensity_net")
#: A weight column whose :func:`weight_slope` exceeds this is reported as
#: probably holding esds (issue #1449).  1/4 is midway between 0, a weight that
#: does not depend on the intensity, and 1/2, the esd of a count; a weight
#: 1/σ² of counts has −1.
#: *(Chosen: WP-1933, 2026-12-23 — Yue, "Warn and read it"; none of 81 real
#: deposited patterns lies between −0.228 and 0.296.)*
WEIGHT_ESD_MIN_SLOPE = 0.25
#: an su column is the intensity column's own: ``<intensity tag>`` + one of these
_PDCIF_SU_SUFFIXES = ("_su", "_esd")


def _looks_pdcif(path: Path) -> bool:
    """A file whose text is a pdCIF profile, whatever its suffix.

    Two clauses, both read in the bounded head.  The first line that is neither
    blank nor a comment opens a data block (``data_``, which a CIF must start
    with).  And one ``loop_`` names an intensity item this reader takes
    (:data:`_PDCIF_Y`), with a 2θ item in it (:data:`_PDCIF_TT`) or the three
    values of a constant-step range before it.  A structure CIF has no such
    loop.  CIF keywords and data names are case-insensitive.
    """
    text = head(path).text.lower()
    opening = next((s for line in text.splitlines()
                    if (s := line.strip()) and not s.startswith("#")), "")
    if not opening.startswith("data_"):
        return False
    names: set[str] | None = None      # the open loop_ header's data names
    singles: set[str] = set()          # and those outside every loop
    for line in text.splitlines():
        for word in line.partition("#")[0].split():
            if word == "loop_":
                names = set()
            elif names is not None and word.startswith("_"):
                names.add(word)
                if not names.isdisjoint(_PDCIF_Y) and (
                        not names.isdisjoint(_PDCIF_TT)
                        or any(singles.issuperset(f + r for r in _RANGE)
                               for f in _FAMILIES)):
                    return True
            elif word.startswith("_"):
                singles.add(word)
            else:
                names = None
    return False


def read_pdcif(path: str | Path, *, block: str | None = None,
               diagnostics: list[Diagnostic] | None = None) -> PatternData:
    """Read a powder pattern from a pdCIF file.

    Parameters
    ----------
    path
        The pdCIF file.
    block
        The reader option of that name ([reader options](settings.md#reader-options)).
        ``None`` reads the first block with an intensity column and a 2θ column, else
        the first that states a constant-step range.
    diagnostics
        A list that collects what the reader repaired or assumed. ``None`` drops those
        notes; ``read_pattern`` keeps them on the pattern.

    Notes
    -----
    ``block`` selects a data block by substring match on its name (a pdCIF
    often carries several — e.g. the NIST SRM certification files hold both a
    ``…_meas`` and a ``…_calc`` block with identical tags); by default the
    first block containing a recognised 2θ + intensity loop is used, and where
    no block has a 2θ column, the first that states a constant-step range.

    The axis of a constant-step profile is ``n`` equal steps from the stated
    minimum to the stated maximum, ``n`` being the number of intensities.  That
    number has to agree with the range and its step, or with the point count
    the block states, and the file is refused where it does not: a point too
    few would move every other one.  With a 2θ column, a file holding fewer
    points than it states reads, with ``PATTERN_FEWER_POINTS_THAN_DECLARED``.

    σ handling: an explicit ``…_su``/``…_esd`` column wins; then an su in
    parentheses on every intensity (``1234(35)``, the form the DDLm
    dictionaries make equivalent to a ``_su`` item); otherwise
    ``_pd_proc_ls_weight`` is interpreted as the least-squares weight
    w = 1/σ² (its pdCIF definition), so σ = 1/√w.  With none of these, a
    negative weight, a missing one (``?`` or ``.``), or no positive weight at
    all, ``sigma`` is left unset and the Poisson fallback applies downstream;
    ``PATTERN_WEIGHT_UNUSABLE`` (info) says so when a weight column was there
    and could not be used.  ``_pd_meas_intensity_total`` is the item for a
    column that is not counts, so with no σ it is asked whether it is a rate:
    ``_pd_meas_units_of_intensity`` and ``_pd_meas_step_count_time`` go to
    :func:`base.sigma_by_arithmetic`.  ``_pd_meas_counts_total`` is raw counts
    by definition, and the dictionary has a counting time that varies stand
    beside it as ``_pd_meas_step_count_time``: with no σ, each point is then
    divided by its own (:func:`base.per_second`).

    A beam monitor listed beside a ``_pd_meas_*`` intensity
    (``_pd_meas_counts_monitor``) puts the points on different scales where it
    changes along the scan, since the dictionary has neither column corrected
    for the other.  Raw counts with no σ are divided by it
    (:func:`base.per_monitor`).  An intensity that may not be counts, counts
    beside a σ, and a scan with a point that states no monitor keep their values,
    and ``PATTERN_INTENSITY_SCALED`` says so (:func:`base.report_varying_monitor`).
    A scan with a position-sensitive detector does this at both ends, where
    fewer detector positions reach each angle.  A ``_pd_proc_*`` intensity is
    the depositor's corrected one and is asked nothing.

    A weight of **0** is the dictionary's mark of "a data point not used for
    refinement" (``_pd_proc.ls_weight``), so it excludes that point and only
    that one: each run of zero-weight points becomes an ``excluded_regions``
    entry, its σ is the Poisson value √max(y, 1) as a placeholder the fit never
    reads, and ``PATTERN_ZERO_WEIGHT_EXCLUDED`` (info) counts them.  Every other
    point keeps σ = 1/√w.  The zero excludes its point too where σ comes from an
    su, or from the counts because another weight is missing
    (:func:`_zero_weights`).

    A run of ``.`` weights at an end of the scan, on points whose calculated
    intensity is ``.`` as well, is a range the authors left out of their fit:
    GSAS writes a point outside its fitted range so (:func:`_left_out_ends`).
    Each run becomes an ``excluded_regions`` entry, whichever item gave σ, and
    ``PATTERN_ZERO_WEIGHT_EXCLUDED`` says how many points and how to fit them.
    σ is untouched: an empty weight still costs the column, as above.

    Intensity: the first of ``_pd_proc_intensity_total``,
    ``_pd_meas_intensity_total``, ``_pd_meas_counts_total`` and
    ``_pd_proc_intensity_net`` the block states.  A net column is read and
    **reported, never repaired**: ``PATTERN_INTENSITY_NET`` (info) and
    ``metadata["intensity_item"]`` say which item was read, because the item
    is defined as background-subtracted and whether a background still needs
    refining is the caller's call.  The note carries the column's smallest
    y/σ: a subtracted pattern comes near zero between its peaks.

    A weight column that grows with the intensity probably holds esds, and it
    is read as the dictionary defines it all the same:
    ``PATTERN_WEIGHT_SCALES_AS_ESD`` (warning) reports it, see
    :func:`_esd_like_weights`.
    """
    import gemmi

    p = Path(path)
    h = head(p)
    if h.bom:
        # gemmi stops at a byte-order mark, and a .txt saved on Windows has one
        try:
            doc = gemmi.cif.read_string(p.read_text(encoding=h.encoding))
        except ValueError as err:
            raise ValueError(f"{p}: {err}") from err
    else:
        doc = gemmi.cif.read(str(p))
    measured = [b for b in doc if (block is None or block in b.name)
                and _first_loop(b, _PDCIF_Y) is not None]
    chosen = next((b for b in measured if _first_loop(b, _PDCIF_TT) is not None),
                  None) or next((b for b in measured if _ranges(b)), None)
    if chosen is None:
        raise ValueError(_no_pattern(p, block, measured))

    y = _first_loop(chosen, _PDCIF_Y)
    # σ is read off the column y came from, never another one's: a file stating
    # both a measured and a processed intensity has an su for each
    y_tag = next(t for t in _PDCIF_Y if len(chosen.find_loop(t)) > 0)
    tt = _first_loop(chosen, _PDCIF_TT)
    if tt is None:
        tt = _fixed_step(p, chosen, y_tag, len(y))
    elif len(tt) != len(y):
        raise ValueError(f"2θ and intensity loops differ in length in {p}")
    else:
        # a processed column may have been cut or rebinned from the measured
        # one, so it answers to its own count alone; a measured one listed
        # beside its processing (this package's own export) to the smaller
        families = ("_pd_proc",) if y_tag.startswith("_pd_proc") else _FAMILIES
        counts = [(n, f) for f in families if (n := _stated_count(chosen, f)) is not None]
        if counts:
            declared, family = min(counts)
            report_missing_points(p, f"{family}_number_of_points", declared, len(y),
                                  float(tt[-1]), diagnostics=diagnostics)
    sigma = None
    esd_like = False
    wt = _first_loop(chosen, ("_pd_proc_ls_weight",))
    zero = _zero_weights(wt, len(y))
    su = _first_loop(chosen, tuple(y_tag + s for s in _PDCIF_SU_SUFFIXES))
    stated = _parenthesised_su(chosen, (y_tag,))
    if su is not None and len(su) == len(y):
        sigma = su
    elif stated is not None and len(stated) == len(y):
        sigma = stated
    else:
        if wt is not None and len(wt) == len(y):
            if np.all(wt >= 0) and np.any(wt > 0):
                # σ = ∞ marks a zero weight through ``ascending``, which may
                # reverse or thin the columns; it never reaches the pattern
                with np.errstate(divide="ignore"):
                    sigma = 1.0 / np.sqrt(wt)
                finding = _esd_like_weights(p, y, wt)
                esd_like = finding is not None
                if esd_like and diagnostics is not None:
                    diagnostics.append(finding)
            elif diagnostics is not None:
                # a column with no positive weight would exclude every point,
                # a negative one has no σ and a CIF null (``?`` or ``.``,
                # which gemmi reads as NaN) states none: each reads as no
                # weight column, and each is counted on its own
                n_neg = int((wt < 0).sum())
                n_null = int(np.isnan(wt).sum())
                parts = ([f"{n_neg} negative weight(s)"] if n_neg else []) + (
                    [f"{n_null} missing weight(s)"] if n_null else [])
                found = " and ".join(parts) if parts else "no positive weight"
                diagnostics.append(Diagnostic(
                    level="info", code="PATTERN_WEIGHT_UNUSABLE",
                    message=(f"{p.name}: _pd_proc_ls_weight holds {found} "
                             f"in {wt.size} points, so σ is not read from it. "
                             f"The Poisson σ = √max(y, 1) is used instead."),
                    value=float(n_neg + n_null), where=["_pd_proc_ls_weight"]))

    time = _count_times(chosen, len(y)) if y_tag.startswith("_pd_meas") else None
    unit = _single(chosen, "_pd_meas_units_of_intensity")
    unit = "" if unit is None else gemmi.cif.as_string(unit)
    if y_tag == _PDCIF_COUNTS:
        if sigma is None:
            # a time divided out takes that much of the monitor's change with it
            counts, rate_time = y, time if varies(time) else None
            if rate_time is not None:
                y, sigma = per_second(y, sigma, time, tt, path=p,
                                      field="_pd_meas_step_count_time",
                                      diagnostics=diagnostics)
            tag = _monitor_tag(chosen)
            if tag == _PDCIF_MONITOR_INTENSITY and rate_time is not None:
                _report_monitor(p, chosen, counts, rate_time, diagnostics)
            elif tag is not None:
                y, sigma = per_monitor(y, sigma, _first_loop(chosen, (tag,)), tt,
                                       counts=counts, count_time_s=rate_time, path=p,
                                       field=tag, diagnostics=diagnostics)
        elif not _report_monitor(p, chosen, y, None, diagnostics) and varies(time):
            # the column that gave σ describes another profile in the block, so
            # neither is divided by what only the counts are known to need.  The
            # monitor counted for as long as the detector, so its correction is
            # the time's too and one of them is said
            report_varying_time(y, time, path=p, field="_pd_meas_step_count_time",
                                diagnostics=diagnostics)
    if y_tag == _PDCIF_MEAS:
        rate = is_count_per_s(unit)
        ask = sigma is None and (time is not None or rate)
        if ask:
            sigma = sigma_by_arithmetic(
                y, time, unit, path=p, diagnostics=diagnostics,
                no_time="the block states no _pd_meas_step_count_time")
            rate = rate or sigma is not None
        said = (_report_monitor(p, chosen, y, None, diagnostics)
                if time is None or not rate else
                _report_monitor(p, chosen, y * time, time, diagnostics))
        if ask and sigma is None and varies(time) and integral(y) and not said:
            report_varying_time(y, time, path=p, field="_pd_meas_step_count_time",
                                diagnostics=diagnostics)

    ends, calc_tag = _left_out_ends(chosen, len(y))
    left_out, unused = tt[ends], tt[zero]
    # σ = +∞ is the zero-weight marker above, so the finite-row check keeps it
    tt, y, sigma = ascending(tt, y, sigma, path=p, fmt=PDCIF,
                             keep_infinite_sigma=True, diagnostics=diagnostics)
    used = np.ones(tt.size, dtype=bool)
    excluded: list[tuple[float, float]] = []
    if sigma is not None and np.isinf(sigma).any():
        used = ~np.isinf(sigma)
        sigma = np.where(used, sigma, np.sqrt(np.maximum(y, 1.0)))
        excluded = excluded_runs(tt, ~used)
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="PATTERN_ZERO_WEIGHT_EXCLUDED",
                message=(f"{p.name}: {int((~used).sum())} of {tt.size} points "
                         f"carry _pd_proc_ls_weight = 0, which the pdCIF "
                         f"dictionary defines as 'a data point not used for "
                         f"refinement'. They became {len(excluded)} excluded "
                         f"region(s); every other point keeps σ = 1/√w."),
                value=float((~used).sum()), where=["_pd_proc_ls_weight"]))
    elif (skipped := np.isin(tt, unused)).any():
        # σ came from an su or from the counts, and the zeros still say which
        # points the authors did not use
        used = ~skipped
        excluded = excluded_runs(tt, skipped)
        n_zero = int(skipped.sum())
        if diagnostics is not None:
            diagnostics.append(Diagnostic(
                level="info", code="PATTERN_ZERO_WEIGHT_EXCLUDED",
                message=(f"{p.name}: {n_zero} of {tt.size} points "
                         f"({100 * n_zero / tt.size:.2g} %), at 2θ {_spans(tt, skipped)}, "
                         f"carry _pd_proc_ls_weight = 0, which the pdCIF "
                         f"dictionary defines as 'a data point not used for "
                         f"refinement'. They became {len(excluded)} excluded "
                         f"region(s). {_HOW_TO_FIT_THEM}"),
                value=float(n_zero), where=["_pd_proc_ls_weight"]))
    ends = np.isin(tt, left_out)
    if ends.any():
        used = used & ~ends
        runs = excluded_runs(tt, ends)
        excluded += runs
        if diagnostics is not None:
            diagnostics.append(_left_out_note(
                p, tt, ends, len(runs), calc_tag,
                _of_the_file(doc, chosen, "_pd_proc_info_excluded_regions")))
    net = y_tag == _PDCIF_NET
    if net and diagnostics is not None:
        diagnostics.extend(_net_findings(p, tt[used], y[used],
                                         None if sigma is None else sigma[used],
                                         esd_like))
    # 'yes' is the dictionary's word for a slit that is "theta-compensated to
    # yield a constant illumination length"
    flag, length = (chosen.find_value(tag) for tag in (
        "_pd_instr_cons_illum_flag", "_pd_instr_cons_illum_len"))
    constant = flag is not None and gemmi.cif.as_string(flag).lower() in {"yes", "y"}
    length_mm = gemmi.cif.as_number(length) if constant and length else np.nan
    slit = divergence_slit(
        "automatic" if constant else None, path=p, field="_pd_instr_cons_illum_flag",
        length_mm=float(length_mm) if np.isfinite(length_mm) else None,
        diagnostics=diagnostics)
    data = pattern_data(p, tt, y, sigma, **slit, **_monochromators(doc, chosen),
                        temperature_k=_temperature(doc, chosen),
                        source_file=p.name, format="pdcif", block=chosen.name,
                        intensity_item=y_tag if net else None)
    if excluded:
        data.excluded_regions = excluded
    return data


#: what a note on excluded points tells the caller who wants them fitted
_HOW_TO_FIT_THEM = ("To fit them, set the pattern's excluded_regions to [], or in a "
                    "project call project.set_excluded_regions([]).")


def _zero_weights(wt: np.ndarray | None, n: int) -> np.ndarray:
    """The points whose ``_pd_proc_ls_weight`` is 0, the dictionary's mark of a
    point not used for refinement, whatever gave σ.

    A null beside them does not unsay it: GSAS writes ``0.0`` below its fitted
    range and inside an excluded region, and ``.`` above the range, in one
    column.  107 of 404 deposits hold both, every zero on a point with no
    calculated intensity (WP-2006, counted 2026-12-30).  A column with a
    negative value, or with no positive one, holds no weights and marks nothing.
    """
    if wt is None or len(wt) != n or not np.any(wt > 0) or np.any(wt < 0):
        return np.zeros(n, dtype=bool)
    return wt == 0


def _spans(tt: np.ndarray, mask: np.ndarray) -> str:
    """The 2θ runs of ``mask`` in words, the first four of them."""
    at = np.flatnonzero(mask)
    runs = np.split(at, np.flatnonzero(np.diff(at) > 1) + 1)
    said = [f"{tt[i[0]]:.6g}-{tt[i[-1]]:.6g}°" for i in runs[:4]]
    if len(runs) > 4:
        said.append(f"{len(runs) - 4} more")
    return " and ".join(said) if len(said) < 3 else ", ".join(said[:-1]) + f" and {said[-1]}"


def _left_out_ends(block, n: int) -> tuple[np.ndarray, str | None]:
    """The points the file marks as outside its authors' fit, and the
    calculated column that says so with the weight.

    A run of ``.`` weights that reaches an end of the scan, as far as every
    calculated intensity the block states is ``.`` too.  CIF defines ``.`` as
    "not applicable" and ``?`` as unknown, so a ``?`` marks nothing.  The
    dictionary gives a missing weight no meaning, so the calculated column has
    to say the same.  Of 404 deposits with the column, 97 leave out 20 points
    or more this way and 79 their last point; none has a missing weight inside
    the scan (WP-2006, counted 2026-12-27).
    """
    calc = [t for t in _PDCIF_CALC if len(block.find_loop(t)) == n]
    out = np.zeros(n, dtype=bool)
    if not calc or len(block.find_loop("_pd_proc_ls_weight")) != n:
        return out, None
    empty = np.logical_and.reduce([np.array([v == "." for v in block.find_loop(t)])
                                   for t in ("_pd_proc_ls_weight", *calc)])
    stated = np.flatnonzero(~empty)
    if stated.size and empty.any():
        out[:stated[0]] = out[stated[-1] + 1:] = True
    return out, calc[0] if out.any() else None


def _left_out_note(p: Path, tt: np.ndarray, ends: np.ndarray, n_regions: int,
                   calc_tag: str, authors: str | None) -> Diagnostic:
    """``PATTERN_ZERO_WEIGHT_EXCLUDED`` for :func:`_left_out_ends`, with the
    authors' own words on it (``_pd_proc_info_excluded_regions``) if any."""
    n = int(ends.sum())
    quote = " ".join((authors or "").split())
    return Diagnostic(
        level="info", code="PATTERN_ZERO_WEIGHT_EXCLUDED",
        message=(f"{p.name}: {n} of {tt.size} points ({100 * n / tt.size:.2g} %), at 2θ "
                 f"{_spans(tt, ends)}, have neither a weight nor a calculated intensity, so the "
                 f"file's authors left them out of their fit. They became {n_regions} "
                 f"excluded region(s). {_HOW_TO_FIT_THEM}"
                 + (f" The file's _pd_proc_info_excluded_regions reads: {quote!r}."
                    if quote else "")),
        value=float(n), where=["_pd_proc_ls_weight", calc_tag])


def weight_slope(y: np.ndarray, w: np.ndarray) -> float | None:
    """The exponent b of w ∝ y^b, by least squares of ln w on ln y.

    A weight w = 1/σ² of counts has b = −1 and an esd σ = √y has b = 1/2
    (Poisson: the variance of a count is its mean).  Rescaling y or w moves only
    the intercept, so b needs no intensity scale.  Points with y ≤ 0 or w ≤ 0
    have no logarithm and are left out.  ``None`` where every point left has the
    same y, which says nothing about b.
    """
    ok = (y > 0) & (w > 0) & np.isfinite(y) & np.isfinite(w)
    if not ok.any() or np.ptp(y[ok]) == 0:
        return None
    x = np.log(y[ok])
    x -= x.mean()
    return float(x @ np.log(w[ok]) / (x @ x))


def _esd_like_weights(p: Path, y: np.ndarray, w: np.ndarray) -> Diagnostic | None:
    """A ``_pd_proc_ls_weight`` column that grows with the intensity as an esd
    does, reported and never converted (issue #1449).

    Read as w = 1/σ², a column of esds gives σ = 1/√σ_true: the strong points
    get the most weight and every esd and χ² is wrong.  Which of the two the
    depositor wrote is a fact about the file's history, so the dictionary's
    definition stands and the caller decides.  Silent where the intensity
    hardly varies, and where a subtracted background carried most of the
    variance, since an esd is then nearly constant.
    """
    b = weight_slope(y, w)
    if b is None or b <= WEIGHT_ESD_MIN_SLOPE:
        return None
    ok = (y > 0) & (w > 0)
    root = np.sqrt(y[ok])
    as_weight = float(np.median(1.0 / (np.sqrt(w[ok]) * root)))
    as_esd = float(np.median(w[ok] / root))
    return Diagnostic(
        level="warning", code="PATTERN_WEIGHT_SCALES_AS_ESD",
        message=(f"{p.name}: the _pd_proc_ls_weight column grows with the "
                 f"intensity, as y^{b:.2f}. For counts a weight 1/σ² falls as "
                 f"y^-1 and an esd grows as y^0.5, so the column probably holds "
                 f"esds. It is read as the pdCIF dictionary defines it, 1/σ², "
                 f"which gives a median σ of {as_weight:.3g}·√y. The column's "
                 f"own median is {as_esd:.3g}·√y."),
        value=b, where=["_pd_proc_ls_weight"],
        suggestion=(
            "compare the column with √y before fitting, or with "
            "√(y + background) if a background was subtracted. If it holds esds, "
            "write 2θ, intensity and the right σ to a three-column .xye file "
            "and read that. Setting pattern.sigma is not enough for a "
            "project, which reads the original file again. If it holds "
            "weights, the σ read is right"))


def _net_findings(p: Path, tt: np.ndarray, y: np.ndarray,
                  sigma: np.ndarray | None,
                  esd_like: bool = False) -> list[Diagnostic]:
    """The record that a ``_pd_proc_intensity_net`` column was read, with its
    smallest y/σ as ``value``.

    The σ is the one the pattern will be fitted with: the file's, else the
    Poisson fallback √max(y, 1) that ``PatternData.sig()`` applies.

    ``esd_like`` says the weight column was reported as probably holding esds.
    y over the σ read would then be wrong by orders of magnitude, so the column
    itself is the σ of this one number and the message says so.
    """
    s = sigma if sigma is not None else np.sqrt(np.maximum(y, 1.0))
    if esd_like:
        s = 1.0 / s ** 2      # the weight column as the file states it
    z = y / s
    i = int(np.argmin(z))
    return [Diagnostic(
        level="info", code="PATTERN_INTENSITY_NET",
        message=(f"{p.name}: the intensities are the file's "
                 f"{_PDCIF_NET} column, which the pdCIF dictionary defines as "
                 f"the values 'after background subtraction, normalization and "
                 f"other correction factors have been applied'. Whether a "
                 f"background still needs refining is the caller's call. The "
                 f"smallest y/σ is {z[i]:.3g} (y = {y[i]:.6g} at 2θ = {tt[i]:.6g}°"
                 + (", with the weight column taken as σ" if esd_like else "")
                 + "). A subtracted pattern reads near 0 between its peaks."),
        value=float(z[i]), where=[_PDCIF_NET])]


def _of_the_file(doc, chosen, *tags: str) -> str | None:
    """The first of ``tags`` the pattern's own block states, else the value the
    one other block that states it gives.

    A pdCIF may keep the instrument in a block of its own (NIST SRM 660c does).
    Where two other blocks state the tag, or the file holds two patterns, which
    of them it belongs to is a question of block links this reader does not
    follow, so none is taken.  Patterns of one length are one pattern: a
    ``_meas`` block and its ``_calc`` twin are.
    """
    import gemmi

    for tag in tags:
        if (own := _single(chosen, tag)) is not None:
            return gemmi.cif.as_string(own).strip()
    if len({len(y) for b in doc if (y := _first_loop(b, _PDCIF_Y)) is not None}) > 1:
        return None
    for tag in tags:
        others = [v for b in doc if (v := _single(b, tag)) is not None]
        if len(others) == 1:
            return gemmi.cif.as_string(others[0]).strip()
    return None


def _temperature(doc, chosen) -> float | None:
    """``_diffrn_ambient_temperature``, K, or ``None``: 0 or below is none."""
    import gemmi

    value = gemmi.cif.as_number(
        _of_the_file(doc, chosen, "_diffrn_ambient_temperature") or "?")
    return value if np.isfinite(value) and value > 0.0 else None


def _monochromators(doc, chosen) -> dict[str, str | None]:
    """The crystals ``_pd_instr_monochr_pre_spec`` and ``…_post_spec`` state.

    Both items are free text, and the dictionary's own examples include
    ``'Zr filter'`` and ``'none'``, which are no crystal.  A stated take-off
    angle after the specimen (``_pd_instr_2theta_monochr_post``) says there is
    one too, and it alone gives the polarisation without naming the crystal.
    """
    found = {}
    for side in ("pre", "post"):
        text = (_of_the_file(doc, chosen, f"_pd_instr_monochr_{side}_spec") or "").lower()
        found[side] = bool(text) and "filter" not in text and text not in {
            "none", "no", "n/a", "absent"}
    try:
        angle = abs(float(_of_the_file(doc, chosen, "_pd_instr_2theta_monochr_post") or 0.0))
    except ValueError:
        angle = 0.0
    found["post"] = found["post"] or angle > 0.0
    return dict(
        beam_optics="monochromator" if any(found.values()) else None,
        diffracted_beam_optics="monochromator" if found["post"] else None,
        # two crystals have no single K
        monochromator_two_theta_deg=f"{angle:g}" if angle and not found["pre"] else None)


def _single(b, tag: str) -> str | None:
    """The one value a block states for ``tag``, or ``None`` for a CIF null."""
    value = b.find_value(tag)
    return None if value in (None, "?", ".") else value


def _count_times(b, n: int) -> np.ndarray | None:
    """``_pd_meas_step_count_time`` in seconds, one value or one per point, or
    ``None`` where the block states none that is positive on every point."""
    import gemmi

    times = _first_loop(b, ("_pd_meas_step_count_time",))
    if times is None:
        value = _single(b, "_pd_meas_step_count_time")
        times = None if value is None else np.array([gemmi.cif.as_number(value)])
    if times is None or len(times) not in (1, n) or not np.all(times > 0):
        return None
    return times


def _stated_count(b, family: str) -> int | None:
    import gemmi

    value = _single(b, f"{family}_number_of_points")
    n = math.nan if value is None else gemmi.cif.as_number(value)
    return int(n) if n > 0 and n == int(n) else None


def _monitor_tag(b) -> str | None:
    """The block's beam-monitor column, or ``None``."""
    return next((t for t in _PDCIF_MONITOR if len(b.find_loop(t))), None)


def _report_monitor(p: Path, b, counts: np.ndarray, time: np.ndarray | None,
                    diagnostics: list[Diagnostic] | None) -> bool:
    """Whether the block's beam monitor changes along the scan, reported.
    ``time`` is given where the intensities are a rate."""
    tag = _monitor_tag(b)
    unsure = tag == _PDCIF_MONITOR_INTENSITY and varies(_count_times(b, len(counts)))
    return tag is not None and report_varying_monitor(
        counts, _first_loop(b, (tag,)), time, rate_unknown=unsure, path=p, field=tag,
        diagnostics=diagnostics)


def _ranges(b) -> dict[str, tuple[str, str, str]]:
    """The constant-step ranges a block states whole, as text, per family."""
    stated = {f: tuple(_single(b, f + r) for r in _RANGE) for f in _FAMILIES}
    return {f: values for f, values in stated.items() if None not in values}


def _half_digit(text: str) -> float:
    """Half a unit in the last decimal place a CIF number states."""
    m = _NUMBER.match(text)
    return 0.5 * 10.0 ** (int(m["exp"] or 0) - len(m["frac"] or "")) if m else 0.0


def _fixed_step(p: Path, b, y_tag: str, n: int) -> np.ndarray:
    """2θ of the ``n`` points of a constant-step profile, or a refusal.

    The range of the intensity's own family is read, else the other's.  The
    stated maximum is the last point's 2θ by the dictionary, and the step is
    often rounded: COD 1567181 states 5 to 50.0026 in steps of 0.009 with 5000
    points, whose step is 0.0090023.  So the axis runs from the minimum to the
    maximum, and the step and the count are what check it: ``n`` − 1 is the
    range over the step to within half a step.  Failing that, the block states
    ``n``, the step rounds to the one it states, and the maximum lies on no
    whole number of stated steps.  A maximum that does shows the step exact,
    and then a smaller count is a scan that stopped short of it.
    """
    import gemmi

    ranges = _ranges(b)
    own = y_tag[:len("_pd_proc")]
    family = own if own in ranges else next(iter(ranges))
    lo, hi, inc = (gemmi.cif.as_number(v) for v in ranges[family])
    text = " to ".join(ranges[family][:2]) + f"° in steps of {ranges[family][2]}°"
    where = f"{p}: block {b.name!r} states 2θ from {text} ({family}_2theta_range_*)"
    if not (inc > 0 and hi > lo):
        raise ValueError(f"{where}, which is no range of 2θ.")
    stated = _stated_count(b, family)
    steps = (hi - lo) / inc
    hi_digit, inc_digit = (_half_digit(v) for v in ranges[family][1:])
    rounded = (n > 1 and abs((hi - lo) / (n - 1) - inc) <= inc_digit * (1 + 1e-6)
               and abs(steps - round(steps)) > hi_digit / inc)
    if (n < 2 or (stated is not None and stated != n)
            or not (abs(steps - (n - 1)) <= 0.5 + 1e-6 or (stated == n and rounded))):
        says = "" if stated is None else f" and {stated} points"
        raise ValueError(
            f"{where}{says}, which is {steps + 1:.6g} points, and holds {n} "
            f"intensities ({y_tag}). The 2θ of each point follows from its place "
            f"in the list, so rietx does not read it. If the file was cut short, "
            f"use the whole one; otherwise add a 2θ column (_pd_meas_2theta_scan).")
    return np.linspace(lo, hi, n)


def _no_pattern(p: Path, block: str | None, measured: list) -> str:
    """The refusal of a CIF with no profile this reader can place in 2θ."""
    what = "pattern block" if block is None else f"pattern block matching {block!r}"
    if not measured:
        return (f"no pdCIF {what} found in {p}: it has no loop of measured "
                f"intensities ({', '.join(_PDCIF_Y)}).")
    b = measured[0]
    has = next((f"It gives their positions as {name} ({tag}), and rietx reads "
                f"a pdCIF in 2θ only."
                for tag, name in _OTHER_POSITIONS.items() if len(b.find_loop(tag))),
               "")
    return (f"no pdCIF {what} found in {p}: block {b.name!r} lists intensities and "
            f"no 2θ, as a column ({' or '.join(_PDCIF_TT)}) or as a constant-step "
            f"range (_pd_meas_2theta_range_min, _max and _inc). {has}").rstrip()


def _first_loop(b, tags: tuple[str, ...]) -> np.ndarray | None:
    """First present loop column among ``tags``, parsed as float (esds stripped)."""
    import gemmi

    for tag in tags:
        col = b.find_loop(tag)
        if len(col) > 0:
            return np.array([gemmi.cif.as_number(v) for v in col], dtype=np.float64)
    return None


def _parenthesised_su(b, tags: tuple[str, ...]) -> np.ndarray | None:
    """The su written in parentheses on the first present column, if every
    value carries one (``12.5(3)`` is 0.3): the digits count in the last
    decimal place the value states (Hall, Allen & Brown 1991)."""
    for tag in tags:
        col = b.find_loop(tag)
        if len(col) == 0:
            continue
        out = []
        for v in col:
            m = _SU.fullmatch(v)
            if m is None:
                return None
            decimals = len(m["frac"] or "")
            out.append(int(m["su"]) * 10.0 ** (int(m["exp"] or 0) - decimals))
        return np.array(out, dtype=np.float64)
    return None


_NUMBER = re.compile(r"[+-]?\d*(?:\.(?P<frac>\d*))?(?:\(\d+\))?(?:[eE](?P<exp>[+-]?\d+))?$")
_SU = re.compile(r"[+-]?\d*(?:\.(?P<frac>\d*))?\((?P<su>\d+)\)(?:[eE](?P<exp>[+-]?\d+))?")


PDCIF = PatternFormat(
    name="pdcif",
    title="Powder CIF (pdCIF)",
    extensions=(".cif", ".rtv"),
    sniff="the .cif suffix, or under any other suffix a text that opens with a "
          "data_ block and has a loop of a pdCIF 2θ item and intensity item, or an "
          "intensity loop and a constant-step 2θ range; then a recognised 2θ column "
          "or range with an intensity loop",
    sigma=("an explicit …_su/…_esd loop on the intensity column read "
           "(_pd_proc_intensity_net, the last choice, included), else the su "
           "in parentheses on every intensity, else _pd_proc_ls_weight read "
           "as w = 1/σ² (a column that grows as an esd does is still read so, "
           "with PATTERN_WEIGHT_SCALES_AS_ESD), else the Poisson fallback. A zero weight "
           "excludes its point whichever gave σ, per the dictionary, unless the column "
           "holds a negative weight or no positive one. An end "
           "of the scan with neither a weight nor a calculated intensity is excluded"),
    matches=lambda p: p.suffix.lower() == ".cif" or _looks_pdcif(p),
    read=read_pdcif,
    options=("block", "nonpositive_sigma"),
)
