"""``PEAK_*`` and ``INDEX_*`` diagnostics — a peak list's flags and a
data-quality verdict translated into the package's one structured-message
grammar.

Same shape as ``refine._guard_diagnostics``: the fitter records *facts* on each
line (``at_bound``, ``asymmetry_t``, a flag) and this module alone decides what
level they are and what to suggest.  Keeping the two apart is what lets a
threshold move without touching the fitter, and what stops a level being
implied by where the code happens to live.

The two translators stay separate (:func:`peak_diagnostics`,
:func:`quality_diagnostics`) because a peak list's flags and a verdict on whether
the list can be indexed are different statements about the same lines: an agent
that re-picks peaks in response to the first would be answering the wrong
question for the second.

Every message names a concrete call in its ``suggestion``, and ``where`` carries
the 2θ the statement is about — a peak list has no dot-paths (peak parameters
deliberately never enter a history node's ``free_paths``), so 2θ is the only
address a consumer can act on.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from ..background import contamination_flags_from_peaks
from ..background.diagnostics import GHOST_N_PARENTS
from ..model.profiles.fcj import fcj_live
from ..schemas.common import Diagnostic
from ..schemas.indexing import (
    _MODE_NAMES,
    MAX_RELATIVE_SIGMA_Q,
    METRIC_DOF,
    MIN_LINES_PER_DOF,
    PEAK_MIN_USABLE_LINES,
    PEAK_NO_INTENSITY_SIGMA,
    PEAK_POSITION_BOUND_FWHM,
    PEAK_WIDTH_BOUND_FACTORS,
    PEAK_WIDTH_CENSUS_N,
    DataQualityReport,
    ObservedPeak,
    PeakList,
)
from ..schemas.instrument import Instrument, ProfileTCHZ
from ..strategy.staged import BOUND_HIT_RTOL
from .peaks import Detection, PeakGroup, fdr_screen

#: Physical cause of each shift template, for the messages.  The template names
#: themselves come from ``report/layer2.py``'s ``_POSITION_ACTIONS`` — one
#: physical cause, one name, package-wide.
SHIFT_CAUSE: dict[str, str] = {
    "constant": "a detector zero-point error (instrument.zero_shift)",
    "cos_theta": ("specimen displacement from the focusing circle "
                  "(instrument.geometry.sample_displacement)"),
    "sin_2theta": ("specimen transparency, where the beam penetrates a weakly "
                   "absorbing specimen (instrument.geometry.sample_transparency)"),
}

#: Ratio of measured to instrument-predicted FWHM above which the declared
#: instrument is reported as inconsistent with the data rather than merely
#: broadened by the sample.  3 is loose on purpose: real sample broadening of
#: 2-3× is ordinary, whereas the case worth shouting about is the ``ProfileTCHZ``
#: default (``W = 1e-3 deg²``, FWHM ≈ 0.03°, a *synchrotron* line) left on lab
#: data, which lands near 13.
WIDTH_MISMATCH_RATIO = 3.0


def peak_diagnostics(peaks: PeakList, detection: Detection | None = None,
                     *,
                     windows: Sequence[PeakGroup] | Mapping[int, Any] | None = None,
                     ) -> list[Diagnostic]:
    """Translate a peak list's flags and a detection's width census.

    Public and separate from :func:`rietx.indexing.pick_peaks` because a list
    that arrives from outside — ``PeakList.from_positions``, i.e. the form the
    bethanechol benchmark comes in — needs the same translation without any
    detection to go with it.

    ``windows`` are the fitting windows ``ObservedPeak.group`` indexes, read
    for the bounds the fit ran into (each a multiple of its window's seed
    FWHM).  Detection's own groups by default, which is what
    :func:`~rietx.indexing.pick_peaks` fitted; a caller that fitted other
    windows passes those (:func:`~rietx.indexing.fit_peaks` does).  A mapping
    keyed by group number serves a caller whose numbers are not a
    ``0..n-1`` sequence, each value anything with a ``seed_fwhm`` (the peak
    editor passes its own ``GroupMeta`` windows).
    """
    if windows is None and detection is not None:
        windows = detection.groups
    out: list[Diagnostic] = []
    usable = peaks.usable()

    if len(usable) < PEAK_MIN_USABLE_LINES:
        out.append(Diagnostic(
            level="warning", code="PEAK_LIST_TOO_SHORT",
            message=(f"The list has {len(usable)} usable lines, below the "
                     f"{PEAK_MIN_USABLE_LINES} that the classical figures of "
                     "merit (M20, F_N) and Smith's volume envelope are scored "
                     "on, so this list can be searched but not scored."),
            where=[f"2θ {peaks.two_theta_min:.2f}-{peaks.two_theta_max:.2f}°"],
            suggestion=("Extend the 2θ range, count for longer or lower "
                        f"PEAK_MIN_HEIGHT_SIGMA until {PEAK_MIN_USABLE_LINES} "
                        "lines are usable.")))

    if peaks.source == "positions":
        out.append(Diagnostic(
            level="warning", code="PEAK_SIGMA_ASSUMED",
            message=("Every σ(2θ) in this list is an assumed value, so any "
                     "per-line weighting downstream weights every line equally."),
            where=[f"{len(peaks.peaks)} lines"],
            suggestion=("Run rietx.indexing.pick_peaks(data, instrument) on the "
                        "pattern, if you have it, to replace them with fitted "
                        "values.")))

    shoulders = [p for p in peaks.peaks if "unresolved_shoulder" in p.flags]
    if shoulders:
        out.append(Diagnostic(
            level="info", code="PEAK_UNRESOLVED_SHOULDER",
            message=(f"{len(shoulders)} line(s) never separated from a "
                     "neighbour by half a FWHM."),
            where=[f"{p.two_theta:.4f}°" for p in shoulders],
            suggestion=("Keep them, since their σ already carries the penalty. "
                        "Quote neither line of a pair as an independent "
                        "line.")))

    repair = [p for p in peaks.peaks if "not_separable" in p.flags]
    if repair:
        out.append(Diagnostic(
            level="warning", code="PEAK_NOT_SEPARABLE",
            message=(f"{len(repair)} component(s) were added by a re-seed pass "
                     "inside a much stronger neighbour's own profile, in a "
                     "group whose fit is still refuted."),
            where=[f"{p.two_theta:.4f}°" for p in repair],
            suggestion=("Leave them in the model, because removing one "
                        "displaces the real line it sits on. If many fire, "
                        "check the declared instrument profile, since "
                        "undeclared axial divergence reproduces this.")))

    split = [p for p in peaks.peaks if "unresolved_split" in p.flags]
    if split:
        out.append(Diagnostic(
            level="info", code="PEAK_UNRESOLVED_SPLIT",
            message=(f"{len(split)} component(s) lie within Sparrow's limit of "
                     "a comparable group-mate, so each pair is reported as one "
                     "line whose σ(2θ) reaches both."),
            where=[f"{p.two_theta:.4f}°" for p in split],
            suggestion=("Collect with a finer step, or declare the instrument "
                        "profile, to resolve real close pairs. If many appear, "
                        "suspect flat-topped or other non-pseudo-Voigt "
                        "lines.")))

    capped = [p for p in peaks.peaks if "width_capped" in p.flags]
    if capped:
        f_hi = PEAK_WIDTH_BOUND_FACTORS[1]
        out.append(Diagnostic(
            level="info", code="PEAK_WIDTH_CAPPED",
            message=(f"{len(capped)} component(s) ran into the width bound of "
                     f"{f_hi:g} times the pattern's own width law at their "
                     "angle (PEAK_WIDTH_BOUND_FACTORS), and are excluded from "
                     "usable()."),
            where=[_at(p, f"FWHM {p.fwhm:.4f}°"
                       + (f", Γ_G/Γ_L bound {f_hi * s:.4f}° each"
                          if (s := _seed_fwhm(p, windows)) else ""))
                   for p in capped],
            suggestion=("On a steep or structured background, check whether "
                        "the background envelope followed it. For a broad "
                        "second phase, pick it separately at its own "
                        "width.")))

    out.extend(_bound_diagnostics(peaks, windows))

    tails = [p for p in peaks.peaks if "axial_tail" in p.flags]
    if tails:
        # WP-2120: the ones also on their position bound are flagged, and stay usable
        n_out = sum("tail_shoulder" in p.flags for p in tails)
        out.append(Diagnostic(
            level="info", code="PEAK_AXIAL_TAIL",
            message=(f"{len(tails)} weak component(s) sit on the "
                     "axial-divergence tail side of a much stronger "
                     "group-mate."
                     + (f" {n_out} of them also sit on their position bound "
                        "(tail_shoulder)."
                        if n_out else "")),
            where=[f"{p.two_theta:.4f}°" for p in tails],
            suggestion=("Check each group's fit, then exclude the flagged "
                        "components on a well-aligned Bragg-Brentano pattern: "
                        "append \"excluded\" to each one's flags. On SRM 660c, "
                        "five such components carried 125 ppm of cell "
                        "bias.")))

    residuals = [p for p in peaks.peaks if "kalpha2_residual" in p.flags]
    if residuals:
        out.append(Diagnostic(
            level="info", code="PEAK_KALPHA2_RESIDUAL",
            message=(f"{len(residuals)} weak component(s) sit at a strong "
                     "group-mate's predicted Kα2 maximum, at a few per cent of "
                     "its area."),
            where=[f"{p.two_theta:.4f}°" for p in residuals],
            suggestion=("Exclude them before indexing, unless the pattern "
                        "gives you a reason to believe a genuine reflection "
                        "hides under the doublet.")))

    out.extend(contamination_diagnostics(peaks))

    asym = [p for p in peaks.peaks if "asymmetry_unmodelled" in p.flags]
    if asym:
        out.append(Diagnostic(
            level="warning", code="PEAK_ASYMMETRY_UNMODELLED",
            message=(f"{len(asym)} line(s) leave a significant odd residual "
                     "after fitting."),
            where=[f"{p.two_theta:.4f}°" for p in asym],
            suggestion=("Set instrument.geometry.axial_sl and axial_hl to the "
                        "real aperture ratios, then re-pick.")))

    if detection is not None and peaks.source == "fitted":
        out.append(_false_line_diagnostic(peaks, detection))
        out.extend(_width_diagnostics(detection))
    elif detection is not None:
        out.extend(_width_diagnostics(detection))
    return out


#: The flag each ghost search writes, the search's key, and the line's name.
_GHOST_FLAGS = (("ghost_kbeta", "kbeta", "Kβ"),
                ("ghost_tungsten", "tungsten_la", "W Lα"))


def contamination_diagnostics(peaks: PeakList) -> list[Diagnostic]:
    """``PEAK_CONTAMINATION_LINE``: which lines were left out of indexing as
    Kβ or W Lα copies, on what evidence, and the call that keeps them.

    Read off the list alone, so :func:`~rietx.index_pattern` puts it on its
    result as the picker puts it on the list (WP-2007).  The flags say which
    lines went.  The evidence (each line's parent and ratio, the shared ratio
    and how many strong reflections agree on it) is the ghost screen asked
    again of the same list, since the flag does not carry it.  A line a person
    marked by hand, or whose parent an edit has moved, has no match there and
    is named by its position alone.
    """
    marked = {flag: [k for k, p in enumerate(peaks.peaks) if flag in p.flags]
              for flag, _, _ in _GHOST_FLAGS}
    if not any(marked.values()):
        return []
    tt = np.array([p.two_theta for p in peaks.peaks])
    found = contamination_flags_from_peaks(
        tt, np.array([p.intensity for p in peaks.peaks]),
        np.array([p.two_theta_esd for p in peaks.peaks]), peaks.wavelength,
        tt_range=(peaks.two_theta_min, peaks.two_theta_max))
    said, where = [], []
    for flag, kind, name in _GHOST_FLAGS:
        if not marked[flag]:
            continue
        match = {int(np.argmin(np.abs(tt - f.two_theta))): f
                 for f in found if f.kind == kind}
        part = f"{len(marked[flag])} at {name} positions"
        lead = next((match[k] for k in marked[flag] if k in match), None)
        if lead is not None:
            part += (f" ({lead.n_parents} of the {lead.n_parents_searched} "
                     "strongest reflections searched carry one, at about "
                     f"{lead.leak_ratio:.2g} of their own intensity)")
        said.append(part)
        for k in marked[flag]:
            f = match.get(k)
            where.append(_at(peaks.peaks[k], f"{name} copy" if f is None else
                             f"{name} copy of {f.parent_two_theta:.4f}°, "
                             f"{f.intensity_ratio:.2g} of its intensity"))
    # a line can copy one reflection at Kβ and another at W Lα: two entries in
    # ``where``, one line gone
    n = len({k for ks in marked.values() for k in ks})
    return [Diagnostic(
        level="info", code="PEAK_CONTAMINATION_LINE",
        message=(f"{n} line(s) are left out of indexing as copies of stronger "
                 f"reflections at another wavelength in the beam: "
                 f"{'; '.join(said)}. Copies are looked for under the "
                 f"{GHOST_N_PARENTS} strongest reflections only, so a weaker "
                 "reflection's copy, if there is one, is still used."),
        where=where,
        suggestion=("A laboratory tube with a filter, or with nothing, can leak "
                    "these lines, and leaving them out is then right. A "
                    "monochromated beam, a synchrotron's included, cannot: "
                    "declare instrument.source.kbeta = 'monochromator' and pick "
                    "the peaks again, since a list already picked keeps its "
                    "flags. To keep a listed line you believe is real, call "
                    "index_pattern(data=data, instrument=instrument, "
                    "flag_contamination=False), or pick_peaks(data, instrument, "
                    "flag_contamination=False) for the list alone. Either costs "
                    "one more search, and the two rankings can be compared. To "
                    "leave out a line this did not list, append \"excluded\" to "
                    "its flags in the peak list and index that list."))]


def _false_line_diagnostic(peaks: PeakList, det: Detection) -> Diagnostic:
    """``PEAK_EXPECTED_FALSE_LINES``: the threshold the pattern set, how many
    components it rejected, and how many of the kept lines are expected to be
    noise (``value``).  Always emitted for a detected list, because a peak list
    that never states its null is the defect (F2 § 3, G4); a line-free pattern
    reads 0 here, which is the answer, not an absence."""
    screen = fdr_screen(peaks.peaks, det)
    weak = [peaks.peaks[k] for k in screen.weak]
    message = (f"{screen.n_kept} of {screen.n_tested} fitted component(s) clear "
               f"the pattern's false-discovery bar (I/σ_I ≥ "
               f"{screen.z_threshold:.2f}, Benjamini–Hochberg at q = "
               f"{screen.q:g} over {screen.n_trials:.0f} resolution elements). "
               f"The expected number of noise lines among those kept is at "
               f"least {screen.expected_false:.2f}.")
    if weak:
        message += (f" {len(weak)} weaker component(s) are flagged "
                    "weak_line.")
    return Diagnostic(
        level="info", code="PEAK_EXPECTED_FALSE_LINES", message=message,
        where=[_at(p, f"I/σ_I {_significance(p):.2f}, bar "
                      f"{screen.z_threshold:.2f}") for p in weak],
        suggestion=("Keep weak_line components unless the list is known to "
                    "carry flank or tail junk. Count longer to tell weak "
                    "lines from noise."),
        value=screen.expected_false)


def _at(p: ObservedPeak, detail: str) -> str:
    """A ``where`` entry: the line's 2θ, then the number the statement is
    about in brackets, so a reader acting on one line reads its value
    without re-deriving it from the list."""
    return f"{p.two_theta:.4f}° ({detail})"


def _significance(p: ObservedPeak) -> float:
    """I/σ_I, or NaN where the esd is not a finite positive number."""
    esd = float(p.intensity_esd)
    return (float(p.intensity) / esd if math.isfinite(esd) and esd > 0.0
            else float("nan"))


def _seed_fwhm(p: ObservedPeak,
               windows: Sequence[PeakGroup] | Mapping[int, Any] | None
               ) -> float | None:
    """The seed FWHM of the window ``p`` was fitted in, which every bound of
    the group's fit is a multiple of (``peakfit._GroupModel.bounds``).

    ``None`` where no windows stand behind the list, or where ``p.group`` is
    not one of them (the peak editor numbers a window a person opened past
    detection's): the bound is then named by its rule, without a number.  Not
    a test of ``p`` lying inside the window: a component on its position
    bound may have left it.
    """
    if windows is None:
        return None
    if isinstance(windows, Mapping):
        window = windows.get(p.group)
    else:
        window = windows[p.group] if 0 <= p.group < len(windows) else None
    if window is None:
        return None
    s = float(window.seed_fwhm)
    return s if math.isfinite(s) and s > 0.0 else None


def _bound_diagnostics(peaks: PeakList,
                       windows: Sequence[PeakGroup] | Mapping[int, Any] | None) -> list[Diagnostic]:
    """One diagnostic per bound of the picker's group fit that a component
    ended on, each ``where`` entry naming the bound and the value (#934 (c)).

    The fit has three kinds of bound (``peakfit._GroupModel.bounds``): each
    position within :data:`~rietx.schemas.indexing.PEAK_POSITION_BOUND_FWHM`
    of the group's seed FWHM from its seed (``position_at_bound``); each
    intensity ≥ 0 (``no_intensity``, which also carries the
    :data:`~rietx.schemas.indexing.PEAK_NO_INTENSITY_SIGMA` floor, so the
    entry says which of the two put it there); and the two widths between
    :data:`~rietx.schemas.indexing.PEAK_WIDTH_BOUND_FACTORS` × the seed FWHM,
    whose upper end is ``width_capped`` (``PEAK_WIDTH_CAPPED``).  The lower
    end is a positivity floor and gets no flag: one width there is a pure
    Gaussian or Lorentzian line, which is a shape, not a failure, and both
    there at once never happened on the public corpus or the reproducers.
    """
    out: list[Diagnostic] = []
    moved = [p for p in peaks.peaks if "position_at_bound" in p.flags]
    if moved:
        # the hazard is a line still offered at full weight: one under the
        # false-discovery bar is already marked as evidence a consumer weighs
        offered = [p for p in moved
                   if p.usable and "weak_line" not in p.flags]
        out.append(Diagnostic(
            level="info",
            code="PEAK_POSITION_AT_BOUND",
            message=(f"{len(moved)} component(s) ended on their position "
                     f"bound, {PEAK_POSITION_BOUND_FWHM:g} of the group's "
                     "seed FWHM from where they were seeded "
                     "(PEAK_POSITION_BOUND_FWHM): the fit stopped on its "
                     "bound, so the reported 2θ is the bound's; "
                     f"{len(offered)} of them usable and above the "
                     "false-discovery bar"),
            where=[_at(p, (f"bound ±{PEAK_POSITION_BOUND_FWHM * s:.4f}°"
                           if (s := _seed_fwhm(p, windows)) else "at the bound")
                       + f", I/σ_I {_significance(p):.1f}")
                   for p in moved],
            suggestion=("the reported 2θ is the bound's: the fit stopped on "
                        "its bound, and its σ(2θ) is the curvature there, "
                        "which leaves out how far past the bound the fit "
                        "would have moved"),
            value=float(len(offered))))

    empty = [p for p in peaks.peaks if "no_intensity" in p.flags]
    if empty:
        n_zero = sum(_at_zero(p) for p in empty)
        # the fit's own cause is the zero bound or the floor; a component the
        # editor's ``set_flags`` marked by hand on a line the data can tell
        # from zero is neither, and its entry must not print a comparison
        # that is false
        by_hand = [p for p in empty
                   if not _at_zero(p)
                   and not _significance(p) < PEAK_NO_INTENSITY_SIGMA
                   and not math.isnan(_significance(p))]
        out.append(Diagnostic(
            level="info", code="PEAK_NO_INTENSITY",
            message=(f"{len(empty)} component(s) excluded from usable() and "
                     "kept in peaks so a report can say why: "
                     f"{n_zero} on the fit's zero-intensity bound, "
                     f"{len(empty) - n_zero - len(by_hand)} under "
                     f"PEAK_NO_INTENSITY_SIGMA ({PEAK_NO_INTENSITY_SIGMA:g}) "
                     f"of their own esd and {len(by_hand)} marked by hand"),
            where=[_at(p, f"I = {float(p.intensity):.3g}, at the zero bound"
                       if _at_zero(p) else
                       f"I/σ_I {_significance(p):.2f}, marked by hand"
                       if p in by_hand else
                       f"I/σ_I {_significance(p):.2f} < "
                       f"{PEAK_NO_INTENSITY_SIGMA:g}")
                   for p in empty],
            suggestion=("these components are excluded from usable() and "
                        "kept in peaks so a report can say why; a component "
                        "on the zero bound has a 2θ and σ(2θ) that are not "
                        "measurements, one under its esd has a weak "
                        "gradient and a large σ(2θ), and one marked by hand "
                        "was withheld by the caller, whatever its "
                        "intensity"),
            value=float(n_zero)))
    return out


def _at_zero(p: ObservedPeak) -> bool:
    """On the zero-intensity bound, by the refinement's own bound test
    (``no_intensity``'s first half, ``pick._flags_for``)."""
    return float(p.intensity) <= BOUND_HIT_RTOL


def _width_diagnostics(det: Detection) -> list[Diagnostic]:
    """The width census against the instrument's own law."""
    out: list[Diagnostic] = []
    if det.fwhm_predicted <= 0.0:
        return out
    ratio = det.fwhm_measured / det.fwhm_predicted
    if ratio >= WIDTH_MISMATCH_RATIO or ratio <= 1.0 / WIDTH_MISMATCH_RATIO:
        out.append(Diagnostic(
            level="warning", code="PEAK_WIDTH_LAW_MISMATCH",
            message=(f"The measured FWHM of {det.fwhm_measured:.4f}° differs "
                     f"by a factor of {ratio:.1f} from the "
                     f"{det.fwhm_predicted:.4f}° that the instrument's U, V, "
                     f"W, X and Y predict. Seeds and windows were scaled by "
                     f"{det.width_scale:.2f} to match the data."),
            where=[f"median of the {PEAK_WIDTH_CENSUS_N} most prominent lines"],
            suggestion=("Run instrument_calibrate on a standard, or set U, V, W, X "
                        "and Y from one. A factor near 13 means the "
                        "ProfileTCHZ default (W = 1e-3 deg²), a synchrotron "
                        "line, is still in place.")))
    if len(det.alias_two_theta):
        out.append(Diagnostic(
            level="info", code="PEAK_KALPHA2_ALIAS",
            message=(f"{len(det.alias_two_theta)} candidate(s) were dropped as "
                     "the Kα2 maximum of a stronger line, so each reported "
                     "position is a Kα1 position."),
            where=[f"{t:.4f}°" for t in det.alias_two_theta],
            suggestion=("Confirm with an incident-side monochromator "
                        "(Instrument.bragg_brentano with Kα1-only radiation) "
                        "if one of these lines matters.")))
    if det.n_shoulder_seeds:
        out.append(Diagnostic(
            level="info", code="PEAK_SHOULDER_SEEDED",
            message=(f"{det.n_shoulder_seeds} curvature seed(s) were offered "
                     "for components with no local maximum, and ΔBIC decided "
                     "which survived."),
            where=[f"{len(det.groups)} groups"],
            suggestion=("Pass shoulders=False to pick_peaks to see the list "
                        "without them.")))
    return out


def refinement_width_diagnostics(measured: float,
                                 modelled: dict[int, tuple[str, float]],
                                 ) -> list[Diagnostic]:
    """``PEAK_WIDTH_LAW_MISMATCH`` on a refinement: the census against the
    fitted model's own widths (WP-1336, issue #249).

    ``measured`` is :func:`~rietx.indexing.peaks.width_census`'s median FWHM;
    ``modelled`` maps a phase index to its name and the median FWHM the
    *returned* parameters give that phase at the census lines — instrument
    U,V,W,X,Y plus the phase's isotropic size and strain terms.  It fires when
    no phase comes within :data:`WIDTH_MISMATCH_RATIO` of the data, either
    way, and reports the phase that came closest.

    **Why the census is wired into the fit rather than shipped as a
    precondition call** (issue #249 asked which).  The siloing was real — the
    census sat inside :func:`~rietx.indexing.peaks.detect_peaks`, and a
    refinement builds no :class:`~rietx.indexing.peaks.Detection` — but only
    the census half of a detection is needed, and it needs no groups.  Three
    reasons decide it the other way:

    * a ``check_instrument_against(data)`` call says nothing to the caller who
      does not know to make it, and #249's caller had no reason to, with a
      correctly transcribed profile;
    * a precondition can only compare against the *declared* instrument, which
      is the wrong comparator for a refinement: every sample whose size or
      strain the plan refines would trip it, and so would every fit whose
      refined U,V,W cured the mismatch — a warning true of the start and false
      of the answer.  The fit is the one place the reported widths exist;
    * cost: one ``find_peaks`` pass and twelve ``peak_widths`` on channels the
      fit already holds — measured at 1–3 ms on the three ``examples/`` fits
      (5 332–22 003 channels), against fits of seconds.

    The code and its row are the indexing path's, unchanged, because the
    statement is the same — the data's widths disagree with the widths the
    package was told to expect — and the help entry's fork (a broadened
    specimen is a finding, a wrong instrument a setup error) is the reading
    both paths need.  The *comparator* differs, and the message says which.
    """
    if not modelled or not measured > 0.0:
        return []
    ratios = {ip: measured / fw for ip, (_name, fw) in modelled.items() if fw > 0.0}
    if not ratios:
        return []
    ip = min(ratios, key=lambda k: abs(np.log(ratios[k])))
    ratio = ratios[ip]
    if 1.0 / WIDTH_MISMATCH_RATIO < ratio < WIDTH_MISMATCH_RATIO:
        return []
    name, fw = modelled[ip]
    others = "" if len(modelled) == 1 else ", the closest of the model's phases"
    if ratio >= WIDTH_MISMATCH_RATIO:
        suggestion = ("Free the phase's lor_size and lor_strain if the "
                      "specimen is broadened, or calibrate on a standard and "
                      "load the profile if instrument.profile is too narrow "
                      "for this diffractometer. Do not quote intensities, "
                      "occupancies or ADPs until the widths agree.")
    else:
        suggestion = ("Read SIZE_UNUSUALLY_SMALL, STRAIN_UNUSUALLY_LARGE and "
                      "BOUND_HIT for a width term that ran away, then check "
                      "that instrument.profile is not broader than this "
                      "diffractometer.")
    return [Diagnostic(
        level="warning", code="PEAK_WIDTH_LAW_MISMATCH",
        message=(f"The measured FWHM of {measured:.4f}° (median of the "
                 f"{PEAK_WIDTH_CENSUS_N} most prominent lines) differs by a "
                 f"factor of {ratio:.1f} from the {fw:.4f}° that the fitted "
                 f"widths of phase {ip} ({name}{others}) give."),
        where=[f"phases.{ip}", "instrument.profile"],
        suggestion=suggestion, value=ratio)]


#: How far a single line may sit from one of an anode's three declared
#: wavelengths (:func:`lab_lines`) and still be that anode, Å.  Four decimals
#: typed by hand (``1.5405``, 9e-5 off) and the weighted mean quoted to four
#: (``1.5418`` for Cu, 7e-5 off) are within it.  The six anodes' lines are at
#: least 0.14 Å apart (Fe Kα1 to Co Kα2 is the nearest, 0.143 Å), so it names
#: one anode at most.
LAB_LINE_TOLERANCE_ANGSTROM = 5e-4


def lab_lines() -> dict[str, tuple[float, float, float]]:
    """Per anode, the three wavelengths a source may declare as one line: Kα1,
    Kα2, and the intensity-weighted mean (2λ₁ + λ₂)/3, which is what ``.uxd``
    files and older exports write (1.5418 for Cu).  The GUI's metadata reader
    asks the same three of a file's wavelength."""
    from ..schemas.instrument import _KA_DOUBLETS

    return {name: (a1, a2, (2.0 * a1 + a2) / 3.0)
            for name, (a1, a2) in _KA_DOUBLETS.items()}


def lab_source(instrument: Instrument) -> bool:
    """Does ``instrument`` declare a laboratory X-ray tube?

    Read off the declared source, never guessed from the pattern (WP-2030): a
    constant-wavelength X-ray source carrying a Kα doublet, or whose one line is
    an anode's Kα1, Kα2 or weighted mean (:func:`lab_lines`) to within
    :data:`LAB_LINE_TOLERANCE_ANGSTROM`, so the value
    :meth:`~rietx.schemas.instrument.Instrument.bragg_brentano`'s ``radiation=``
    writes, GSAS-II's six-decimal ``1.540593``, a hand-typed ``1.5406`` and the
    ``1.5418`` of a vendor header all read alike.  A synchrotron or neutron
    source is not one, and nor is a single line more than the tolerance from
    every anode's three: it states none, so this answers ``False`` and nothing
    is said that the declaration does not support.
    """
    source = instrument.source
    if source.kind != "xray_cw":
        return False
    if len(source.lines) >= 2:
        return True
    wavelength = source.lines[0].wavelength.value
    return any(abs(wavelength - line) <= LAB_LINE_TOLERANCE_ANGSTROM
               for lines in lab_lines().values() for line in lines)


def undeclared_instrument(instrument: Instrument) -> dict[str, str]:
    """What the instrument a peak list was picked with still leaves at default,
    keyed by the block that holds it, on a laboratory source (:func:`lab_source`).

    The picker holds both and applies them (:func:`~rietx.indexing.pick_peaks`),
    so a default stands in for a measurement.  Axial divergence at S/L = H/L = 0
    leaves a lab line's low-angle asymmetry to the position, and the default
    ``ProfileTCHZ`` (W = 1e-3 deg²) is a synchrotron line, so the width seeds
    and the separation floor are a lab pattern's several times over.  Measured
    on one lab capillary pattern (WP-1510, ``solution case 1``): declaring both
    took median σ(Q)/Q from 1.05e-3 to 6.9e-4 and the gate passed.

    On any other source it is empty (:func:`picked_undeclared` records ``None``
    there, "not checked", on the list): a correctly declared synchrotron
    instrument has zero axial apertures and a narrow profile too, so the same
    two tests would name a correct declaration as missing (WP-2030).
    """
    out: dict[str, str] = {}
    if not lab_source(instrument):
        return out
    geo = instrument.geometry
    if not fcj_live(geo.axial_sl.value, geo.axial_hl.value):
        out["instrument.geometry"] = (
            "geometry.axial_sl and geometry.axial_hl are 0, so no axial "
            "divergence is modelled")
    default = ProfileTCHZ()
    if all(getattr(instrument.profile, k).value == getattr(default, k).value
           for k in "uvwxy"):
        out["instrument.profile"] = (
            "instrument.profile is the default ProfileTCHZ, a synchrotron line "
            f"(W = {default.w.value:g} deg²)")
    return out


def picked_undeclared(instrument: Instrument) -> dict[str, str] | None:
    """What a picker records in ``PeakList.instrument_undeclared``:
    :func:`undeclared_instrument` on a laboratory source, ``None`` on any other,
    where the check does not apply.  ``{}`` therefore only ever says "checked,
    and everything was declared"."""
    return undeclared_instrument(instrument) if lab_source(instrument) else None


def _in_system_order(systems) -> list[str]:
    """``systems`` in the engines' search order, so two messages naming systems
    side by side list them alike (``DataQualityReport.systems_supported`` is
    sorted by name)."""
    from .engines import SYSTEM_ORDER
    wanted = set(systems)
    return [s for s in SYSTEM_ORDER if s in wanted]


#: the remedies that add usable lines, shared by every message whose fix is a
#: longer list (``INDEX_DATA_INSUFFICIENT``, ``INDEX_SYSTEMS_NOT_COVERED``)
_ADD_LINES = ("Extend the 2θ range, count for longer or re-pick with a lower "
              "PEAK_MIN_HEIGHT_SIGMA")


def quality_diagnostics(report: DataQualityReport, peaks: PeakList,
                        instrument: Instrument | None = None,
                        ) -> list[Diagnostic]:
    """Translate a :class:`DataQualityReport` into the ``INDEX_*`` messages.

    Separate from :func:`peak_diagnostics` on purpose: a peak list's flags and a
    data-quality *verdict* are different statements about the same lines, and an
    agent that re-picks peaks in response to the first would be answering the
    wrong question for the second.  The peak-level messages are not repeated
    here — a caller that wants both calls both.
    """
    out: list[Diagnostic] = []
    where_range = [f"2θ {report.two_theta_min:.2f}-{report.two_theta_max:.2f}°"]

    if report.abstained_reason is not None:
        suggestion = _ADD_LINES + "."
        # the instrument is named first because it is the cheapest of the
        # remedies: a re-pick, where the others are a new measurement
        # only a fitted list was picked with an instrument; a position list
        # has no picker to re-run.  What the list recorded at its pick is the
        # instrument it was picked with, so it outranks one handed in beside
        # it; a list from before the record falls back to that one (WP-2030)
        if peaks.source != "fitted":
            missing = {}
        elif peaks.instrument_undeclared is not None:
            missing = dict(peaks.instrument_undeclared)
        else:
            missing = ({} if instrument is None
                       else undeclared_instrument(instrument))
        if missing:
            suggestion = ("Declare the instrument before re-picking, because "
                          "a default widens each position's esd: "
                          + "; ".join(missing.values()) + ". Otherwise "
                          + suggestion[0].lower() + suggestion[1:])
        out.append(Diagnostic(
            level="error", code="INDEX_DATA_INSUFFICIENT",
            message=report.abstained_reason,
            where=where_range + list(missing),
            suggestion=suggestion))
    elif report.fom_undefined:
        absent = "; ".join(f"{name}: {why}"
                           for name, why in sorted(report.fom_undefined.items()))
        # a statement about the list, never about a search (WP-2149): this runs
        # inside assess_peak_list, before any search exists, and a caller may run
        # it with none.  What a run searched is IndexingResult.systems_searched,
        # and INDEX_SYSTEMS_NOT_COVERED is its message.
        # never empty here: an empty support list is an abstention, the branch above
        supported = _in_system_order(report.systems_supported)
        out.append(Diagnostic(
            level="warning", code="INDEX_PANEL_REDUCED",
            message=(f"The list has {report.n_usable} usable lines, below the "
                     f"{PEAK_MIN_USABLE_LINES} that the classical figures of "
                     f"merit are defined on, so the ranking panel omits: "
                     f"{absent}. Only {', '.join(supported)} "
                     f"{'has' if len(supported) == 1 else 'have'} "
                     f"at least {MIN_LINES_PER_DOF:g} usable lines per "
                     "metric degree of freedom, enough to determine a cell."),
            where=where_range,
            suggestion=("Read quality.fom_undefined for the reason each "
                        "figure is absent, or add lines to restore the full "
                        "panel.")))

    if np.isfinite(report.relative_sigma_q_median):
        level = ("warning" if report.relative_sigma_q_median
                 > 0.3 * MAX_RELATIVE_SIGMA_Q else "info")
        out.append(Diagnostic(
            level=level, code="PEAK_POSITION_PRECISION",
            message=(f"The median σ(2θ) is {report.sigma_two_theta_median:.4f}° "
                     f"and the worst is {report.sigma_two_theta_worst:.4f}°. "
                     f"The median σ(Q)/Q is {report.relative_sigma_q_median:.2e} "
                     f"and σ(Q) is {report.sigma_over_spacing:.3f} of the mean "
                     "line spacing."
                     + (" All σ values were assumed."
                        if report.source == "positions" else "")),
            where=where_range,
            suggestion=("Re-pick from the pattern with rietx.pick_peaks to "
                        "replace the assumed σ with a fitted one."
                        if report.source == "positions" else None)))

    shift = report.shift
    if shift is not None and shift.source == "measured" and shift.best:
        best = next(t for t in shift.templates if t.name == shift.best)
        if shift.separable:
            out.append(Diagnostic(
                level="warning", code="INDEX_SHIFT_DETECTED",
                message=(f"A systematic 2θ shift of {best.coefficient:+.4f}° "
                         f"± {best.stderr:.4f} follows the {shift.best} "
                         "template, the signature of "
                         f"{SHIFT_CAUSE.get(shift.best, shift.best)}. "
                         f"The runner-up leaves "
                         f"{shift.separability_ratio:.1f}× more unexplained."),
                where=where_range,
                suggestion=(f"Carry the {shift.best} template into the "
                            "candidate refinement and correct the matching "
                            "instrument parameter.")))
        else:
            out.append(Diagnostic(
                level="warning", code="INDEX_SHIFT_MODEL_AMBIGUOUS",
                message=(f"A shift is present ({shift.best} fits at "
                         f"{best.coefficient:+.4f}°), but the templates are "
                         "not separable over this range. The runner-up leaves "
                         f"only {shift.separability_ratio:.2f}× more "
                         "unexplained, the largest template collinearity is "
                         f"{shift.max_collinearity:.3f}, and the templates "
                         "that fit comparably disagree by up to "
                         f"{shift.prediction_spread_deg:.4f}° over the angles "
                         "sampled."),
                where=where_range,
                suggestion=("Extend the 2θ range to high angle, where cos θ "
                            "and sin 2θ separate from a constant. Carry "
                            f"{shift.prediction_spread_deg:.4f}° as a "
                            "systematic on every position, and correct no "
                            "instrument fault from these data.")))

    return out


# ----------------------------------------------------------------------
# The answer's diagnostics (WP-1024)
# ----------------------------------------------------------------------
#: Cell systematic a Bragg-Brentano geometry carries that no esd reports, in ppm.
#: Measured (tag ``guillemot-study``, ``audit_tools.py`` check A): sweeping
#: ``Geometry.goniometer_radius_mm`` over 180-320 mm moves Rwp by 0.029 points —
#: i.e. **the data cannot identify R** — while specimen displacement absorbs the
#: change 4.6× and ≈ ±85 ppm lands on the lattice parameters, larger than the
#: fit's own 1σ.  It bites hardest here of anywhere in the package, because
#: indexing *produces* a cell from lab data with nothing to compare it against.
BRAGG_BRENTANO_CELL_PPM = 85.0

#: Where a per-candidate statement belongs.  Statements about **one** candidate go
#: on that candidate (``CellCandidate.diagnostics``); statements about the
#: **result** — that it found nothing, what it did not search, that nothing validated
#: it — go on the result.  Not duplicated: ``INDEX_ABSTAINED`` names the top
#: candidates' caveats, which is the pointer from one level to the other, and
#: duplicating the text would let the two copies disagree.
_PER_CANDIDATE_CODES = ("INDEX_GEOMETRIC_AMBIGUITY", "INDEX_BRAVAIS_AMBIGUOUS",
                        "INDEX_PREDICTED_BUT_ABSENT", "INDEX_IMPURITY_LINES",
                        "INDEX_VOLUME_TOO_SMALL", "INDEX_VOLUME_TOO_LARGE",
                        "INDEX_SUPERCELL_REFUTED")


def candidate_diagnostics(cand) -> list[Diagnostic]:
    """Everything to say about **one** candidate cell.

    Attached to the candidate rather than to the result, so a caller reading the
    third-ranked cell sees why it is third — and so a twelve-candidate answer does
    not bury its own abstention under thirty-six messages.

    A formula's check is no longer here (WP-2030): the number of formula units
    a cell holds is recorded on the candidate
    (:attr:`~rietx.schemas.indexing.CellCandidate.formula_units`), and no
    diagnostic judges it, since against Hofmann's (2002) volumes a correct
    inorganic cell looks like a wrong Z.
    """
    out: list[Diagnostic] = []
    where = [f"{cand.system} {cand.centring}, "
             f"V = {cand.volume:.1f} Å³, cell {_cell_str(cand.cell)}"]
    if cand.ambiguity:
        tt = [t for p in cand.ambiguity for t in p.discriminating_two_theta]
        out.append(Diagnostic(
            level="warning", code="INDEX_GEOMETRIC_AMBIGUITY",
            message=(f"{len(cand.ambiguity)} distinct lattice(s) explain these "
                     "line positions as well as this one does."),
            where=where,
            suggestion=("Collect to the 2θ in each partner's "
                        "discriminating_two_theta and look for the reflections "
                        "it names"
                        + (f" (nearest: {min(tt):.2f}°)" if tt else "")
                        + ".")))

    if cand.bravais is not None and (cand.bravais.ambiguous
                                     or cand.bravais.methods_disagree):
        b = cand.bravais
        detail = []
        if b.ambiguous:
            detail.append(f"{b.system_loosest} appears only at a loose tolerance "
                          f"while {b.system} survives the whole sweep")
        if b.methods_disagree:
            detail.append(f"gemmi says {b.system_gemmi} and spglib says "
                          f"{b.system_spglib} at their tightest tolerances")
        out.append(Diagnostic(
            level="warning", code="INDEX_BRAVAIS_AMBIGUOUS",
            message="The lattice symmetry is not settled: " + "; ".join(detail) + ".",
            where=where,
            suggestion=("Refine in the lower symmetry and test the higher "
                        "one.")))

    # keyed on the validation's own counts, not on the caveat (#941 round 1):
    # the code then reads the same on a candidate validated directly, before
    # the gate has run, and on a validation the gate reads as failed; and a
    # count outside de Wolff's window is said, at ``info``, rather than lost
    validation = cand.pawley
    in_window = outside = 0
    # a diverged fit is as unread as a failed one: consensus.caveats_for
    # reports both as validation_failed, and this block must not say otherwise
    if validation is not None and validation.status not in ("failed", "diverged"):
        if validation.absent_source == "line_screen":
            in_window = validation.predicted_but_absent_uncancellable_in_window or 0
            outside = (validation.predicted_but_absent_uncancellable or 0) - in_window
        else:
            in_window = validation.predicted_but_absent or 0
    if in_window > 0 or outside > 0:
        tt = validation.predicted_but_absent_two_theta
        if validation.absent_source == "line_screen":
            message = (
                f"{in_window} of the "
                "lines this lattice predicts inside the first twenty observed "
                "lines, that no extinction could remove, have nothing above the "
                "picker's background envelope at the measured width "
                f"({validation.predicted_but_absent} absent over the whole range, "
                f"{validation.predicted_but_absent_uncancellable} uncancellable)."
                + ("" if in_window else " None of them is in the window, so "
                   "the count caps nothing: above it a correct cell's weak "
                   "general reflections go undetected too."))
        else:
            message = (
                f"{validation.predicted_but_absent} of {validation.n_reflections} "
                "reflections this lattice predicts have no net intensity "
                "above the fitted background.")
        out.append(Diagnostic(
            level="warning" if in_window else "info",
            code="INDEX_PREDICTED_BUT_ABSENT",
            message=message,
            where=where + ([f"first at {tt[0]:.3f}°"] if tt else []),
            suggestion=("Compare the smaller cell that indexes the same lines: "
                        "the pairwise supercell check against it is what "
                        "refutes, this count only caps. pawley.rwp cannot "
                        "separate them: a converged fit of a cell that "
                        "predicts every reflection of another fits at least "
                        "as well (0.164 against 0.164 for a doubled cell on "
                        "rietx's synthetic LaB6 pattern)."
                        if in_window else
                        "Look at the pattern at these positions if the cell "
                        "is in doubt; the grade does not read them.")))

    refuting = [c for c in cand.supercell_checks or [] if c.verdict == "refuted"]
    if refuting:
        # the checks run in the parents' rank order and the candidate sits
        # below the lowest-ranked parent that refutes it, which is the last
        check = refuting[-1]
        chance = check.p0 * check.n_extra
        others = (f" {len(refuting) - 1} other candidate(s) refute it the same "
                  "way." if len(refuting) > 1 else "")
        out.append(Diagnostic(
            level="warning", code="INDEX_SUPERCELL_REFUTED",
            message=(f"This lattice is an index-{check.index} superlattice of "
                     f"the {check.parent_system} {check.parent_centring} "
                     f"candidate {_cell_str(check.parent_cell)} and ranks "
                     f"below it. Of the {check.n_extra} extra line(s) it "
                     f"predicts that no extinction could remove, "
                     f"{check.n_seen} sit on an observed line, against "
                     f"{chance:.1f} expected by chance (p = "
                     f"{check.p_value:.2g})." + others),
            where=where + ([f"first missing extra at {check.absent_two_theta[0]:.3f}°"]
                           if check.absent_two_theta else []),
            suggestion=("Read the smaller cell as the lattice. If the "
                        "chemistry suggests a superstructure, look at the "
                        "pattern at absent_two_theta before you discard "
                        "this cell.")))

    if validation is not None and validation.unmatched_observed:
        tt = validation.unmatched_observed_two_theta
        out.append(Diagnostic(
            level="warning", code="INDEX_IMPURITY_LINES",
            message=(f"{validation.unmatched_observed} observed peak(s) have no "
                     "calculated reflection nearby after a whole-pattern "
                     f"{_MODE_NAMES[validation.mode]} "
                     "fit of this cell."),
            where=where + ([f"strongest region near {tt[0]:.3f}°" ] if tt else []),
            suggestion=("If a handful of lines remain, subtract the solved "
                        "phase and index the remainder. If most of the "
                        "pattern is unmatched, treat the cell as wrong.")))

    if "volume_too_small" in cand.confidence_caveats:
        from .engines import DEFAULT_MIN_VOLUME
        out.append(Diagnostic(
            level="warning", code="INDEX_VOLUME_TOO_SMALL",
            message=(f"The cell volume {cand.volume:.1f} Å³ is below "
                     f"{DEFAULT_MIN_VOLUME:g} Å³, the floor a search keeps by "
                     "default."),
            where=where,
            suggestion=("Check the wavelength, since a wrong one scales every "
                        "volume by its cube. The cell may be a fraction of the "
                        "true one: compare it with a larger candidate that "
                        "indexes the same lines, or pass formula= and read "
                        "formula_units. A real cell can be this small too, "
                        "such as the primitive cell of copper or iron (about "
                        "11.8 Å³) or a high-pressure phase.")))
    if "volume_too_large" in cand.confidence_caveats:
        from .quality import VOLUME_ENVELOPE_SLACK
        out.append(Diagnostic(
            level="warning", code="INDEX_VOLUME_TOO_LARGE",
            message=(f"The cell volume {cand.volume:.1f} Å³ is over "
                     f"{VOLUME_ENVELOPE_SLACK:g} times Smith's (1977) estimate "
                     "for the lines observed, so the cell predicts more lines "
                     "than the pattern shows."),
            where=where,
            suggestion=("Check the peak list for weak lines the picker "
                        "missed, since each one raises the estimate. Otherwise narrow "
                        "max_volume to the envelope assess_peak_list supplied, "
                        "which drops this cell, or measure more lines.")))
    return out


def index_diagnostics(result, instrument=None) -> list[Diagnostic]:
    """Result-level ``INDEX_*`` messages: an empty list, coverage, validation.

    Separate from :func:`candidate_diagnostics` on the rule stated at
    :data:`_PER_CANDIDATE_CODES`, and separate from the engines' own diagnostics
    (which arrive already built on :attr:`IndexingResult.diagnostics`) for the same
    reason :func:`quality_diagnostics` is separate from :func:`peak_diagnostics`:
    "the search did not finish" and "the answer does not qualify" are different
    statements, and an agent acting on one would be answering the wrong question
    for the other.
    """
    from ..schemas.indexing import Confidence  # noqa: F401  (documented vocabulary)
    from .engines import SYSTEM_ORDER

    out: list[Diagnostic] = []
    high = [c for c in result.candidates if c.confidence == "high"]

    if len(high) > 1:
        out.append(Diagnostic(
            level="warning", code="INDEX_MULTIPLE_SOLUTIONS",
            message=(f"{len(high)} candidate lattices each satisfy the whole "
                     "confidence gate."),
            where=[f"{c.system} {c.centring}, V = {c.volume:.1f} Å³"
                   for c in high],
            suggestion=("Compare their figure-of-merit panels, and their "
                        "pawley.rwp where neither cell predicts every "
                        "reflection of the other (supercell_checks says), "
                        "and extend the 2θ range to reach a high-angle "
                        "reflection that separates them.")))

    # Only the empty list: each listed candidate prints its own grade and its
    # caveats, and no default path picks one (WP-2007, ruled 2026-12-22).
    if not result.candidates:
        out.append(Diagnostic(
            level="error", code="INDEX_ABSTAINED",
            message="No candidate cell was found in the systems searched.",
            where=[f"searched: {', '.join(result.systems_searched) or 'nothing'}"],
            suggestion=("Read search_complete before you treat the absence as "
                        "evidence.")))

    if not result.validated:
        out.append(Diagnostic(
            level="warning", code="INDEX_NOT_VALIDATED",
            message=("No pattern was supplied, so no candidate was tested "
                     "against the whole profile."),
            where=[f"{len(result.candidates)} candidate(s) from a peak list only"],
            suggestion="Pass data= and instrument= to index_pattern."))

    missing = [s for s in SYSTEM_ORDER if s not in result.systems_searched]
    if missing:
        message, suggestion = _not_covered_text(missing, result.quality)
        out.append(Diagnostic(
            level="info", code="INDEX_SYSTEMS_NOT_COVERED",
            message=message, where=missing, suggestion=suggestion))

    systematic = _cell_systematic(instrument, bool(result.candidates))
    if systematic is not None:
        out.append(systematic)
    return out


def _not_covered_text(missing: list[str], quality) -> tuple[str, str]:
    """``INDEX_SYSTEMS_NOT_COVERED``'s message and suggestion (WP-2149).

    A missing system is one of two kinds, and only one of them a search can
    fix.  Where the list has :data:`MIN_LINES_PER_DOF` usable lines per metric
    degree of freedom, searching it is the remedy, whatever kept it out (not
    requested, or a budget that never reached it: ``INDEX_BUDGET_EXHAUSTED``
    names those).  Where it has fewer, the list cannot determine a cell there
    (the definition ``systems_supported`` carries), so the remedy is more lines.
    Below the scoring bar it is also the only remedy, since
    ``workflow._restrict_to_supported`` drops such a system from the request
    again on a re-run.  At or above the bar a re-run would search it, and the
    suggestion still names the line count, because a cell found there is not
    over-determined.

    Both kinds are read off ``quality.systems_supported``, the authority the
    restriction itself reads, so no second record of what was dropped is kept.
    The split never says "not requested": the result does not record the
    request, and a system the budget left unreached was requested.
    """
    head = f"{len(missing)} crystal system(s) were not searched"
    if quality is None:
        return (head + ".", "Search the missing systems before you conclude "
                "anything about the specimen.")
    if not quality.supports_indexing:
        return (head + ", because the list does not support a search.",
                "Act on INDEX_DATA_INSUFFICIENT, which says why.")
    supported = set(quality.systems_supported)
    short = [s for s in missing if s not in supported]
    searchable = [s for s in missing if s in supported]
    message = head + "."
    if short:
        message += (f" The list has fewer than {MIN_LINES_PER_DOF:g} usable "
                    "lines per metric degree of freedom in "
                    f"{', '.join(short)}, too few to determine a cell there.")
    parts = []
    if searchable:
        parts.append(f"Search {', '.join(searchable)} before you conclude "
                     "anything about the specimen.")
    if short:
        needs = [(s, math.ceil(MIN_LINES_PER_DOF * METRIC_DOF[s]))
                 for s in short]
        (system, n), rest = needs[0], needs[1:]
        parts.append(f"A cell in {system} needs {n} usable lines"
                     + "".join(f", in {s} {k}" for s, k in rest)
                     + f", and the list has {quality.n_usable}. "
                     + _ADD_LINES + " to add lines.")
    return message, " ".join(parts)


def _cell_systematic(instrument, have_candidates: bool) -> Diagnostic | None:
    """``INDEX_CELL_SYSTEMATIC_UNQUANTIFIED`` — the cell's esd is not its accuracy.

    **The trigger the plan named is unreachable, and the reachable one is
    stronger.**  WP-1024 asked for this to fire "on Bragg-Brentano data when no
    radius was supplied"; ``Geometry._bb_needs_radius`` *raises* on exactly that,
    so no such instrument exists.  The real gap is that a **declared** radius is
    not identifiable from the data either — Rwp moves 0.029 points across
    180-320 mm — so the systematic is present whatever the caller declared, and it
    is unquantified because the fit cannot measure it.
    """
    if not have_candidates:
        return None
    if instrument is None or instrument.geometry.kind == "unstated":
        # WP-2015: an instrument stating no geometry knows no more about the
        # systematic error than no instrument does, so one variant serves both
        missing, act = (("No instrument was supplied", "Pass instrument= to "
                         "index_pattern") if instrument is None else
                        ("The instrument states no geometry",
                         "Set instrument.geometry.kind"))
        return Diagnostic(
            level="info", code="INDEX_CELL_SYSTEMATIC_UNQUANTIFIED",
            message=(f"{missing}, so the geometry that sets the cell's "
                     "systematic error is unknown. The reported cell_esd is a "
                     "precision from the line positions and says nothing "
                     "about accuracy."),
            where=["geometry unknown"],
            suggestion=(f"{act}. On a Bragg-Brentano diffractometer the "
                        "goniometer radius alone carries about "
                        f"±{BRAGG_BRENTANO_CELL_PPM:.0f} ppm onto the cell."))
    if instrument.geometry.kind != "bragg_brentano":
        return None
    return Diagnostic(
        level="info", code="INDEX_CELL_SYSTEMATIC_UNQUANTIFIED",
        message=(f"A Bragg-Brentano cell carries about ±{BRAGG_BRENTANO_CELL_PPM:.0f} "
                 "ppm that no esd reports. Sweeping the goniometer radius over "
                 "180-320 mm moves Rwp by only 0.029 points, and specimen "
                 "displacement absorbs the change 4.6×."),
        where=[f"R = {instrument.geometry.goniometer_radius_mm:g} mm (declared, "
               "not measured by the fit)"],
        suggestion=("Quote the cell to no better than this level, or calibrate "
                    "against a certified standard (instrument_calibrate with the "
                    "certified cell held fixed) and carry the correction."))


# ----------------------------------------------------------------------
# WP-1025 — the extinction screen
# ----------------------------------------------------------------------
def extinction_class_diagnostics(cand) -> list[Diagnostic]:
    """Everything to say about **one** extinction class.

    Same split as :data:`_PER_CANDIDATE_CODES` one level up: a refutation belongs
    to the class it refutes, while "your answer is not one space group" is a
    statement about the answer and lives on the screen.
    """
    out: list[Diagnostic] = []
    where = [f"{cand.symbol} (fitted as {cand.representative})"]
    if cand.refuted and cand.forbidden_hkl:
        pairs = ", ".join(f"{tuple(h)} at {t:.3f}°" for h, t in
                          zip(cand.forbidden_hkl[:4],
                              cand.forbidden_two_theta[:4]))
        out.append(Diagnostic(
            level="warning", code="EXTINCTION_FORBIDDEN_INTENSITY",
            message=(f"{cand.n_present} of the {cand.n_testable} forbidden "
                     "position(s) this class could be tested at carry intensity "
                     "its own Pawley fit cannot account for."),
            where=where + [pairs],
            suggestion=("Check those 2θ positions against IndexingResult's "
                        "unmatched_observed for an impurity line before you "
                        "drop the class. Declare an excess about a degree wide "
                        "as a HumpComponent in a Pawley pre-fit.")))
    if cand.n_absent and cand.n_testable == 0:
        out.append(Diagnostic(
            level="info", code="EXTINCTION_SYMBOL_AMBIGUOUS",
            message=(f"None of the {cand.n_absent} line(s) this class forbids "
                     "can be tested by these data: each lies outside the "
                     "fitted range, coincides with a line the class still "
                     "allows, or sits in a neighbour's tail."),
            where=where,
            suggestion=("Extend the range or resolve the overlap to separate "
                        "this class from a less restrictive one. The nested "
                        "comparison counts only testable lines, so an absence "
                        "nobody could see earns this class no preference.")))
    if not cand.conditions_complete:
        out.append(Diagnostic(
            level="info", code="EXTINCTION_CONDITIONS_PARTIAL",
            message=("The reflection conditions printed for this class do not "
                     "name every absence in it."),
            where=where + [f"conditions: {'; '.join(cand.conditions) or 'none'}"],
            suggestion="Use space_groups as the reliable statement."))
    return out


def extinction_diagnostics(screen, fit_errors=None) -> list[Diagnostic]:
    """Screen-level messages: what the answer is, and why it may not be one.

    ``fit_errors`` maps a class's symbol to the error one of its fits raised.
    Such a class is unscored rather than refuted, and the abstention names the
    error, since a solver failure is no evidence about the absences.

    ``EXTINCTION_GROUPS_NOT_SEPARABLE`` fires whenever the leading class holds
    more than one space group — **always**, not only when the data are weak.
    That is a statement about the physics: those groups differ by symmetry
    elements a powder pattern cannot carry, so no amount of counting time
    separates them, and a caller who needs one of them is using chemistry, not
    these data.
    """
    from ..schemas.indexing import ExtinctionScreen  # noqa: F401  (documented)
    from .extinction import DECISIVE_DELTA_BIC, _decisive_margin

    out: list[Diagnostic] = []
    if screen.status == "unreliable":
        from .extinction import REFERENCE_NET_RWP_MAX

        net = screen.reference_rwp_net
        perfect = screen.perfect_fit_rwp_net
        prefit = ("" if screen.prefit_rwp is None else
                  f" (after a cell-free Pawley prefit at Rwp "
                  f"{screen.prefit_rwp:.3f})")
        # which of the two failed, by arithmetic on the screen's own numbers:
        # a fit leaving only the noise reads √(N/(N+S)), past the bound when
        # S < N, so no model of these data could pass it
        if net is None or perfect is None:
            which = ""
        elif perfect > REFERENCE_NET_RWP_MAX:
            which = (f". A fit that left only the counting noise would read "
                     f"{perfect:.3f} (√(N/(N+S)), N channels, S the weighted net "
                     "Bragg power), past the bound too, so no cell or model passes it. "
                     "Two causes give that, and these numbers cannot tell them "
                     "apart: the data are weak (S < N), or the peak picker's "
                     "envelope sits inside the lines over this range (a "
                     "continuum, as at high angle in a low-symmetry pattern), "
                     "which raises both readings with strong data")
        else:
            which = (f". A fit that left only the counting noise would read "
                     f"{perfect:.3f} (√(N/(N+S)), N channels, S the weighted net "
                     "Bragg power), so the data could pass and the reference "
                     f"misfits them, by {net / perfect:.1f}× that (√(χ²/N))")
        out.append(Diagnostic(
            level="warning", code="EXTINCTION_SCREEN_UNRELIABLE",
            message=(f"the reference fit of the lattice group "
                     f"{screen.lattice_group}{prefit} leaves "
                     + ("its net signal unmeasured" if net is None else
                        f"a background-subtracted Rwp of {net:.3f}, above the "
                        f"{REFERENCE_NET_RWP_MAX:g} at which the allowed lines "
                        "are modelled well enough to read an absence against")
                     + ", so every refutation and ΔBIC below may measure that "
                     "misfit; the classes are ranked but best_or_none() "
                     "abstains" + which),
            where=[f"{screen.system} {screen.centring}, cell "
                   f"{_cell_str(screen.cell)}"],
            suggestion=("any of these, in no order: the cell (at synchrotron "
                        "resolution, about 1 % off is outside the basin the "
                        "cell-free Pawley fit can refine it from, and a few tenths "
                        "of a per cent with refine_cell=False; re-index it from a "
                        "better start), a phase the reference does not model, "
                        "weak data (counting longer helps; re-indexing does "
                        "not), the range, the wavelength, the width law")))
    alive = [c for c in screen.candidates if not c.refuted and c.screened]
    # the classes a declared prior leaves a member in; every class without one
    admissible = [c for c in alive if c.space_groups]
    unscreened = [c for c in screen.candidates if not c.refuted and not c.screened]
    if not screen.candidates and screen.status == "cancelled":
        return out + [Diagnostic(
            level="warning", code="EXTINCTION_SYMBOL_AMBIGUOUS",
            message=("the screen was stopped before any extinction class was "
                     f"screened (lattice {screen.lattice_group}); nothing here "
                     "says anything about the cell"),
            where=[f"{screen.system} {screen.centring}"],
            suggestion="run the screen again to completion")]
    if not screen.candidates:
        return out + [Diagnostic(
            level="warning", code="EXTINCTION_SYMBOL_AMBIGUOUS",
            message=("No extinction class could be screened: the lattice "
                     f"{screen.lattice_group} produced no fittable reflections in "
                     f"{screen.two_theta_range[0]:.1f}-"
                     f"{screen.two_theta_range[1]:.1f}° 2θ."),
            where=[f"{screen.system} {screen.centring}"],
            suggestion="Check the cell and the wavelength.")]

    top = (admissible[0] if admissible
           else alive[0] if alive else screen.candidates[0])
    if screen.prior is not None:
        out.append(_prior_diagnostic(screen, alive, top))
    if len(top.laue_classes) > 1:
        out.append(Diagnostic(
            level="info", code="LAUE_CLASS_NOT_SEPARABLE",
            message=(f"the groups {top.symbol} admits fall in "
                     f"{len(top.laue_classes)} Laue classes, which share every "
                     "position and absence and differ only in which reflections "
                     "are equivalent — the intensity partition inside overlapped "
                     "multiplets, which a powder pattern does not expose"),
            where=[f"{laue}: {', '.join(groups)}"
                   for laue, groups in top.laue_classes.items()],
            suggestion=("carry one structure solution per Laue class, not one "
                        "per group: the members of one Laue class differ only "
                        "in elements a solution can try cheaply, the Laue "
                        "classes in which intensities are equivalent")))
    if len(top.space_groups) > 1:
        out.append(Diagnostic(
            level="info", code="EXTINCTION_GROUPS_NOT_SEPARABLE",
            message=(f"Extinction symbol {top.symbol} is compatible with "
                     f"{len(top.space_groups)} space groups."),
            where=[", ".join(top.space_groups)],
            suggestion=("Choose between them with chemistry (an optically "
                        "active or polar compound cannot be centrosymmetric) "
                        "or a structure solution. Pass any of them to "
                        "structure_from_candidate for the next fit.")))

    reasons = []
    rivals = admissible if admissible else alive
    contradicting = [c for c in alive if not c.space_groups
                     and top.delta_bic - c.delta_bic >= DECISIVE_DELTA_BIC]
    need, d = (_decisive_margin(screen.n_points, top, rivals[1])
               if len(rivals) > 1 else (DECISIVE_DELTA_BIC, 0))
    if len(rivals) > 1 and not rivals[1].delta_bic - top.delta_bic > need:
        undecided = _undecided_positions(top, rivals[1])
        bar = (f"decisive is {need:.1f}, 2·ln N + d with "
               f"N = {screen.n_points} points and d = {d}"
               if need > DECISIVE_DELTA_BIC else f"decisive is {need:g}")
        reasons.append(f"{rivals[1].symbol} is within ΔBIC "
                       f"{rivals[1].delta_bic - top.delta_bic:.1f} of it "
                       f"({bar})"
                       + (f", and the two differ at the tested position(s) "
                          f"{undecided}" if undecided else ""))
    if contradicting:
        reasons.append(f"the data prefer {contradicting[0].symbol}, which the "
                       "declared prior excludes, by ΔBIC "
                       f"{top.delta_bic - contradicting[0].delta_bic:.1f}")
    if alive and not admissible:
        reasons.append("the declared prior leaves no member in any surviving "
                       "class")
    if screen.density_contradicts_z():
        reasons.append("the declared density does not give "
                       + (f"the declared Z = {screen.prior.z}"
                          if screen.prior.z is not None else "a whole Z")
                       + " on this cell")
    if top.n_absent and top.n_testable == 0:
        reasons.append("none of its absences is testable in this range")
    errors = fit_errors or {}
    unasked = [c for c in unscreened if c.symbol not in errors]
    if unasked:
        reasons.append(f"{len(unasked)} class(es) were never fitted, so their "
                       "standing is unknown")
    failed = [c for c in unscreened if c.symbol in errors]
    if failed:
        reasons.append(f"{len(failed)} class(es) could not be scored, so their "
                       f"standing is unknown: {errors[failed[0].symbol]}"
                       + (f" (and {len(failed) - 1} more)" if len(failed) > 1
                          else ""))
    if not alive and not unscreened:
        reasons.append("every class was refuted, including the absence-free "
                       "lattice, so the fit itself failed")
    if reasons:
        out.append(Diagnostic(
            level="warning", code="EXTINCTION_SYMBOL_AMBIGUOUS",
            message=("The extinction symbol is not settled by these data: "
                     + "; ".join(reasons) + "."),
            where=[f"leading: {top.symbol}"]
            + [f"then: {c.symbol} (ΔBIC {c.delta_bic:+.1f})"
               for c in rivals[1:3]]
            + [f"excluded by the prior: {c.symbol} (ΔBIC {c.delta_bic:+.1f})"
               for c in contradicting[:2]],
            suggestion=(("Count longer at the forbidden positions where the "
                         "leading classes disagree, or extend the 2θ range.")
                        if not failed or len(reasons) > 1 else
                        ("Run the screen again. If the same fit raises, check "
                         "the cell and 2θ range it ran at."))))
    return out


def _undecided_positions(a, b, limit: int = 4) -> str:
    """The tested forbidden positions one of two classes has and the other lacks.

    These are the positions the margin between them rests on (WP-2076), so
    they are where counting longer would separate the two, and their count is
    the margin's d (:func:`~rietx.indexing.extinction._differing_positions`).
    """
    from .extinction import _differing_positions

    pairs = _differing_positions(a, b)
    text = ", ".join(f"{h} at {t:.3f}°" for t, h in pairs[:limit])
    return text + (f" and {len(pairs) - limit} more" if len(pairs) > limit else "")


def _prior_diagnostic(screen, alive, top) -> Diagnostic:
    """``EXTINCTION_PRIOR_APPLIED``: what the declared facts removed, by class.

    ``info`` when the declaration only narrowed the classes the data rank;
    ``warning`` when it emptied the class the data rank first, since that is
    either the declaration doing work the data could not, or the data
    contradicting it — and the reader must see which before acting.  Also a
    ``warning`` when a declared density does not give the Z on this cell.
    Each removed group is named with the facts it fails, each member of the
    answer's class kept at a Z′ that is not whole with the special positions it
    needs, and each kept member whose orbits cannot hold the declared count with
    that statement.  A density that fits several whole Z is said to, and only
    declares nothing; a ``z`` with no formula says it filters nothing and why,
    rather than counting the groups it removed, none.
    """
    prior = screen.prior
    declared = ", ".join(f"{k}={v}" for k, v in prior.declared().items())
    removed = [c for c in screen.candidates if c.excluded_groups]
    emptied = [c.symbol for c in removed if not c.space_groups]
    first_emptied = bool(alive) and not alive[0].space_groups
    contradicted = screen.density_contradicts_z()
    n_removed = sum(len(c.excluded_groups) for c in removed)
    message = (f"the declared prior ({declared}) removed {n_removed} space "
               f"group(s) from {len(removed)} class(es)")
    if prior.z is not None and prior.formula is None:
        # a z alone has no atoms per cell to count against a member's orbits
        why = ("with no formula there are no atoms per cell to count against "
               "a member's orbits, so it names only the special positions a "
               "Z′ that is not whole needs (declare the formula to count them)")
        message = (f"the declared z={prior.z} filters no group: {why}"
                   if set(prior.declared()) == {"z"}
                   else f"{message}; z={prior.z} filtered none of them: {why}")
    if contradicted:
        message = (f"the declared density and formula put "
                   f"{screen.z_from_density:.2f} formula units in this cell, "
                   + (f"not the declared z = {prior.z}"
                      if prior.z is not None else "not one whole number")
                   + ", so no group was filtered by Z and best_or_none() "
                     "abstains; " + message)
    elif prior.density is not None and screen.z is None and screen.z_candidates:
        message = (f"the declared density and formula put "
                   f"{screen.z_from_density:.2f} formula units in this cell, "
                   f"which fits Z = {', '.join(map(str, screen.z_candidates))} "
                   "within the density's tolerance, so no group was filtered "
                   "by Z (declare z to filter); " + message)
    if emptied:
        message += f", emptying {', '.join(emptied)}"
    if first_emptied and top.space_groups:
        message += (f"; the data's leading class {alive[0].symbol} is among "
                    f"them, so the answer is read from {top.symbol}, the "
                    "first class the declaration admits")
    elif first_emptied:
        message += (f"; the data's leading class {alive[0].symbol} is among "
                    "them and the declaration admits no member of any "
                    "surviving class, so there is no admissible answer")

    def _named(c) -> str:
        return ", ".join(f"{g} ({c.exclusion_reasons[g]})"
                         if g in c.exclusion_reasons else g
                         for g in c.excluded_groups)

    return Diagnostic(
        level="warning" if (first_emptied or contradicted) else "info",
        code="EXTINCTION_PRIOR_APPLIED",
        message=message + ".  A filter on the members, never evidence: no ΔBIC "
                          "moved and every class was fitted",
        where=[f"{c.symbol}: excluded {_named(c)}" for c in removed]
        + _special_lines(top, screen.z) + _count_lines(top)
        + _uncounted_lines(prior, screen.z),
        suggestion=("check the declaration before the answer: a class it "
                    "emptied that leads on the data is either chemistry doing "
                    "what a powder cannot, or a wrong declaration (a racemate "
                    "declared enantiopure, a polar sample measured as a "
                    "centrosymmetric twin, a Z read off the wrong cell).  "
                    "best_or_none() abstains when the data prefer an excluded "
                    "class by the decisive margin"))


def _special_lines(top, z) -> list[str]:
    """The Z′ statements of the answer's class, one per member — or, when
    every member carries one, one line per kind of note, as an ionic solid's
    all need special positions, since the statement then tells no member of
    that kind from another.  The two kinds say different things: a member
    holds Z with formula units on special positions, or Z is no sum of its
    orbit multiplicities and no member of the formula unit sits whole
    (:func:`~rietx.indexing.extinction.special_site_note`).  A kind held by one
    member keeps that member's own note."""
    from .extinction import _places_no_whole_unit

    notes = top.special_positions
    if not notes:
        return []
    if len(top.space_groups) < 2 or len(notes) != len(top.space_groups):
        return [f"{top.symbol}: {note}" for note in notes.values()]
    no_sum = [g for g, note in notes.items() if _places_no_whole_unit(note)]
    special = [g for g in notes if g not in no_sum]
    every = not no_sum or not special
    out = []
    if len(special) > 1:
        who = ("every member holds" if every
               else f"{', '.join(special)} hold")
        out.append(f"{top.symbol}: {who} Z = {z} only with formula units on "
                   "special positions (special_positions names them)")
    elif special:
        out.append(f"{top.symbol}: {notes[special[0]]}")
    if len(no_sum) > 1:
        who = ("no member" if every else f"none of {', '.join(no_sum)}")
        out.append(f"{top.symbol}: {who} holds Z = {z} as whole formula units, "
                   "Z being no sum of its orbit multiplicities, so the formula "
                   "unit is not one molecule (special_positions gives them)")
    elif no_sum:
        out.append(f"{top.symbol}: {notes[no_sum[0]]}")
    return out


def _count_lines(top) -> list[str]:
    """What the declared Z says of the answer's class members whose orbits
    cannot hold some element's count: kept, a disordered model may share a site."""
    return [f"{top.symbol}: {g} kept though {why} (a disordered model shares "
            "a site; ExtinctionPrior(ordered=True) removes it)"
            for g, why in top.count_notes.items()]


def _uncounted_lines(prior, z) -> list[str]:
    """The elements an ordered count could not test: their atoms per cell are
    not whole, so no group was removed for them and none was counted."""
    if not (prior.ordered and prior.formula and z is not None):
        return []
    from ..crystallography.atomic_volume import _exact_formula_counts
    from .extinction import uncounted_elements

    skipped = uncounted_elements(z, _exact_formula_counts(prior.formula))
    return [f"ordered: {el} not counted, {per_cell:g} atoms per cell at z={z} "
            "is not whole, so no ordered model holds it (the other elements "
            "were counted)" for el, per_cell in skipped.items()]


def _cell_str(cell) -> str:
    a, b, c, al, be, ga = cell
    return (f"{a:.4f} {b:.4f} {c:.4f} Å, {al:.3f} {be:.3f} {ga:.3f}°")


def significant(values: np.ndarray, threshold: float) -> np.ndarray:
    """``|values| >= threshold`` with non-finite entries counted as False.

    A NaN t-statistic means the projection had no norm (a zero-width or
    all-masked window), which is "not measured", not "significant".
    """
    v = np.asarray(values, dtype=np.float64)
    return np.isfinite(v) & (np.abs(v) >= threshold)


__all__ = ["BRAGG_BRENTANO_CELL_PPM", "SHIFT_CAUSE", "WIDTH_MISMATCH_RATIO",
           "candidate_diagnostics", "extinction_class_diagnostics",
           "extinction_diagnostics", "index_diagnostics", "peak_diagnostics",
           "quality_diagnostics", "significant"]
