"""What a time-of-flight bank's fit reports.

The diagnostics only a ``neutron_tof`` histogram raises, kept beside each
other because they answer one question — what a reader of a bank's result
must know that the numbers do not say — and because the manual files a code
by the module that raises it (``docs/reference_pages.DIAGNOSTIC_GROUPS``), so
a bank's codes have one page of their own rather than a corner of the
refinement page.  They say what the flight-time model applied: specimen
absorption evaluated per reflection along the bank
(``SPECIMEN_ABSORPTION_TOF``, with the ``ABSORPTION_MU_R_OUT_OF_RANGE``
warning past the Rouse domain), and GSAS's channel width W(T), applied on a
bank declared ``"counts"`` (``TOF_CHANNEL_WIDTH_APPLIED``); an undeclared
basis never reaches here, being refused at the fit's door
(:func:`~rietx.schemas.pattern.require_intensity_basis`).

No "did not run here" line is left.  The hump-width guard's info line was
retired when the guard came to run on a bank in µs
(``strategy.staged.check_hump_width``; #1548 round 5, follow-up 4).  A check whose subject a bank's model does not have at all
(the eq (4) capillary offsets) is silent there, as it is on a flat plate
(#1548 round 5, item 1).

Called from ``refine._build_result``.
"""

from __future__ import annotations

from ..model.absorption import CYLINDER_MU_R_MAX
from ..schemas.common import Diagnostic


def _tof_absorption_diagnostics(model) -> list[Diagnostic]:
    """What the flight-time specimen absorption did, and over what µR range.

    ``refine._absorption_record`` returns ``None`` on this arm and always will:
    :class:`~rietx.schemas.results.AbsorptionCorrection` carries **one** µR and
    **one** wavelength, and a bank has neither.  Without these two lines the
    correction would be applied and the result would say nothing at all about
    it, which is the one outcome worse than not applying it.

    Two diagnostics, and the split matters.  The info line always fires when
    the correction ran, because a µR of 0.02 is worth knowing about too — it is
    the evidence that the number was *computed* rather than defaulted.  The
    warning fires only past the Rouse domain, at the same threshold and with
    the same code the constant-wavelength path uses, so a reader who knows one
    knows the other.  What is new is the *pair*: µ rises with λ, so a specimen
    can sit inside the domain at the short-wavelength end of a bank and outside
    it at the long one, and only two numbers can say so.
    """
    span = getattr(model, "mu_r_range", None)
    # a Pawley intensity takes the absorption up: the model applies none
    if span is None or getattr(model, "pawley", None) is not None:
        return []
    lo, hi = span
    where = ["instrument.geometry.capillary_radius_mm"]
    out = [Diagnostic(
        level="info", code="SPECIMEN_ABSORPTION_TOF", where=where,
        message=(f"specimen absorption was applied per reflection at its own "
                 f"wavelength: µR runs {lo:.3f} to {hi:.3f} across the fitted "
                 f"window, computed from the refined composition and the "
                 f"declared capillary radius (mu = sum n_i [sigma_abs_i "
                 f"lambda/1.798 + sigma_coh_i + sigma_inc_i]/V, Sears 1992). "
                 f"It is not a refinable parameter in this build"),
        suggestion=("quote a displacement parameter from this fit knowing the "
                    "correction was in the model, and check "
                    "geometry.capillary_radius_mm and packing_fraction against "
                    "the specimen if it matters at this size"))]
    if hi > CYLINDER_MU_R_MAX:
        # the range's end in µs, the number crop takes (#2173)
        end = model.mu_r_domain_end
        shorten = "" if end is None else (
            f". Ending the fitted range at {end:.0f} µs "
            "(PatternData.crop or excluded_regions) also brings the "
            "correction back inside its domain, at the cost of the "
            "reflections past it")
        out.append(Diagnostic(
            level="warning", code="ABSORPTION_MU_R_OUT_OF_RANGE", where=where,
            message=(f"µR reaches {hi:.2f} at the long-wavelength end of this "
                     f"bank, outside the Rouse et al. (1970) fit's range "
                     f"(µR <= {CYLINDER_MU_R_MAX:g}); the transmission factor "
                     f"is an extrapolation there. On a flight-time bank this "
                     f"can be true at one end and false at the other — µ "
                     f"follows the 1/v law, and here it is {lo:.2f} at the "
                     f"short-wavelength end"),
            suggestion=("dilute the specimen or use a narrower capillary"
                        + shorten)))
    return out


def _tof_intensity_basis_diagnostics(model) -> list[Diagnostic]:
    """What the flight-time model did about GSAS's channel width W.

    Two declared states, and only one of them is news:

    * ``"counts"`` — the calculated Bragg sum was multiplied by W, measured
      from the pattern's own abscissa.  An **info** line, and it always fires,
      for :func:`_tof_absorption_diagnostics`'s reason: nothing else in the
      result would say that a factor with a shape in flight time was in the
      model, and the number it moves most is a displacement parameter.
      Where W is the same in every channel (a constant-Δt bank), it is a
      scale the phase scale absorbs, and the line says that instead.
    * ``"density"`` — the caller declared the histogram already divided, so
      nothing was applied.  Silent: a declared state that produced the
      declared behaviour is not news.

    ``None`` does not reach here: a bank with no declared basis is refused
    before any work (:func:`~rietx.schemas.pattern.require_intensity_basis`,
    ruled on #1548, 2026-11-24).
    """
    if getattr(model, "intensity_basis", None) != "counts":
        return []
    where = ["intensity_basis"]
    w = model.channel_width_factor()
    lo, hi = (float(w[0]), float(w[-1])) if w is not None else (0.0, 0.0)
    head = ("this histogram declares intensity_basis='counts', so the "
            "calculated Bragg sum was multiplied by the channel width W(T) — "
            "GSAS's I_o = I'_o/(W·I_i) (LAUR 86-748, Technical Manual "
            "p. 127). W was measured from the pattern's own abscissa")
    # Equal as printed is equal (#1548 round 5, item 2): a W the message would
    # quote as one number in every channel is a constant, which the phase scale
    # absorbs, and the slope and Biso sentences are false of it.
    if w is not None and f"{float(w.min()):.3f}" == f"{float(w.max()):.3f}":
        return [Diagnostic(
            level="info", code="TOF_CHANNEL_WIDTH_APPLIED", where=where,
            message=(f"{head} and is {lo:.3f} µs in every channel of the "
                     f"fitted window. A constant W is a scale, and the phase "
                     f"scale absorbs it"),
            suggestion=("nothing to do; if this bank's export already divided "
                        "by the bin width, say so with "
                        "intensity_basis='density' — with equal widths, "
                        "applying W twice moves only the phase scale"))]
    return [Diagnostic(
        level="info", code="TOF_CHANNEL_WIDTH_APPLIED", where=where,
        message=(f"{head} and runs {lo:.3f} to {hi:.3f} µs across the fitted "
                 f"window, a factor of "
                 f"{(hi / lo if lo > 0 else float('nan')):.2f}. It is a slope "
                 f"in flight time and not a scale, so leaving it out would "
                 f"have been paid for by the displacement parameters rather "
                 f"than by the phase scale"),
        suggestion=("nothing to do; if this bank's export already divided "
                    "by the bin width, say so with "
                    "intensity_basis='density' — applying W twice biases "
                    "Biso the other way by the same amount"))]
