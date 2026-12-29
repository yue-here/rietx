"""One-call background automation: a refinable background over the fitted range.

``auto_background(pattern)`` builds a
:class:`~rietx.schemas.instrument.BackgroundPSpline` with a knot every
:data:`_KNOT_STEP_DEG`, or on request a Chebyshev whose order the BIC +
Durbin-Watson machinery in :mod:`.select` chose.  It returns a
:class:`BackgroundChoice`: the background, and beside it the knot spacing or the
order scan (WP-2002, B12).
"""

from __future__ import annotations

import warnings
from typing import Any, ClassVar, Literal, get_args

from pydantic import model_validator

from .._nearmiss import check_choice
from ..schemas.common import Base
from ..schemas.instrument import (
    PSPLINE_LAMBDA_SMOOTH,
    Background,
    BackgroundChebyshev,
    BackgroundPSpline,
)
from ..schemas.pattern import PatternData, require_two_theta
from ..schemas.project import check_interval
from .select import BackgroundSelection, select_chebyshev_order

#: P-spline knot spacing, degrees 2θ, on every pattern (Yue, 2026-12-27, in place
#: of a pick between 3 and 8 and of a pick on the air term).  Not tested on
#: neutron data, or on Bragg peaks so broad that 3° knots could follow them.
_KNOT_STEP_DEG = 3.0
#: fewest fitted channels ``two_theta_limits`` may leave: ``compile_model``'s
#: own floor, below which no fit runs
_MIN_FIT_CHANNELS = 10
#: the low percentile of the fitted counts ``seed=True`` starts the background
#: from: under every Bragg peak yet above the floor of the counting noise
AUTO_BACKGROUND_SEED_PERCENTILE = 10.0


class BackgroundChoice(Base):
    """What :func:`auto_background` built, and what it chose on (WP-2002, B12).

    ``background`` is the model, ready for ``Instrument.background``.  A P-spline
    has a knot every ``knot_step_deg``, the same on every pattern, and no
    air-scatter term.  A Chebyshev's order is the minimum-BIC order of the scan
    in ``selection``, whose ``scores`` hold every order tried with its BIC and
    Durbin-Watson d, and whose ``stopped_by_whiteness`` says whether d reached
    the scan's stop.

    A field is ``None`` where the kind has no such thing: ``knot_step_deg`` on a
    Chebyshev, ``selection`` on a P-spline, and ``seed_level`` unless
    ``seed=True``.
    """

    background: Background
    kind: Literal["pspline", "chebyshev"]
    #: the P-spline's knot spacing, degrees 2θ
    knot_step_deg: float | None = None
    #: the Chebyshev order scan, every order with its scores
    selection: BackgroundSelection | None = None
    #: the count every coefficient starts at under ``seed=True``
    #: (:data:`AUTO_BACKGROUND_SEED_PERCENTILE` of the fitted counts)
    seed_level: float | None = None

    #: What 1.14 and earlier stored: the two scores, their triggers, and whether
    #: the air term was declared, which ``background.air_scatter`` says.
    _REMOVED_FIELDS: ClassVar[frozenset[str]] = frozenset({
        "amorphous_hump_score", "hump_trigger", "air_scatter_gain",
        "air_scatter_trigger", "air_scatter"})

    @model_validator(mode="before")
    @classmethod
    def _drop_removed_fields(cls, value: Any) -> Any:
        """Open a record stored while a removed field was here."""
        if isinstance(value, dict):
            value = {k: v for k, v in value.items()
                     if k not in cls._REMOVED_FIELDS}
        return value


def auto_background(data: PatternData, *, kind: str = "pspline",
                    two_theta_limits: tuple[float, float] | None = None,
                    seed: bool = False) -> BackgroundChoice:
    """A refinable background over the fitted range.

    Parameters
    ----------
    data
        The pattern the background is for.
    kind
        ``"pspline"`` is a smoothed spline with a knot every 3°. ``"chebyshev"`` is a
        Chebyshev polynomial whose order is chosen from the pattern.
    two_theta_limits
        The ``(low, high)`` range in degrees 2θ that the fit will use, the same pair
        ``fit`` takes. The knots or the order are chosen over it, so pass it wherever
        the fit has one. ``None`` uses the whole pattern.
    seed
        ``True`` starts the background at a low percentile of the counts in that range.
        ``False`` starts it at zero, which can give background to the reflections in the
        first Le Bail cycles.

    Notes
    -----
    Returns a :class:`BackgroundChoice`.  Its ``background`` is the model to
    put on ``Instrument.background`` (WP-2002, B12).

    ``kind="pspline"`` (default): a penalised spline with a knot every 3°, and a
    moderate fixed λ whose second-difference penalty keeps it stiff against
    Bragg intensity.  It carries no air-scatter term.  Where the pattern rises
    towards low angle and the fit leaves that rise in the residual, declare one:
    ``background.air_scatter = Parameter(value=1e-3, min=0.0)``.  Another spacing
    is ``BackgroundPSpline.for_range(lo, hi, knot_step_deg=...)``.
    ``kind="chebyshev"``: order from masked-channel BIC + Durbin-Watson stop.

    One spacing serves every pattern measured: against a measured empty
    capillary, 3° knots ended nearer than 8° on all four 11-BM patterns in Kapton
    (WP-2017).  It has not been tested on neutron data or on very broad peaks.

    ``two_theta_limits`` is the range the fit will use, the same tuple
    ``fit`` takes.  The order selection and the knots are taken over it.
    Without it the knots span the whole file, and every coefficient past the
    fitted range is held by the penalty alone, which extends the curve to
    wherever its slope points (WP-1454: on a private series, negative from 75°
    past a 40° limit).

    ``seed=False`` (default) returns every coefficient at 0.0.  That is the
    start that hurts a Le Bail fit: ``lebail_update`` runs at stage compile,
    before the background has been fitted, so a pedestal that is large
    against the peaks goes to the Bragg reflections.  ``seed=True`` starts
    the background at the ``AUTO_BACKGROUND_SEED_PERCENTILE`` of the counts in
    the fitted range: every P-spline coefficient (a spline whose coefficients
    are equal is that constant) or a Chebyshev's constant term.  Whether this should be
    the default is #725's question; the default is unchanged here.

    ``kind="chebyshev"`` carries the whole order scan on ``selection``.  What
    the scan reports about its own answer is on ``selection.diagnostics``, and
    it also arrives as a ``UserWarning`` whose text starts with its code:
    ``BACKGROUND_ORDER_AT_CAP`` when the order is the scan's cap of 16 rather
    than a choice (issue #833).
    """
    check_choice("kind", kind, get_args(BackgroundChoice.model_fields["kind"].annotation))
    require_two_theta(data, "auto_background()")
    if two_theta_limits is not None:
        lo, hi = (float(v) for v in two_theta_limits)
        check_interval("two_theta_limits", lo, hi)
        # the channels a fit under these limits uses, asked of the one
        # authority for that (WP-1033); imported here, since project sits
        # above this package
        from ..project import fitted_mask

        n_fit = int(fitted_mask(data, (lo, hi)).sum())
        if n_fit < _MIN_FIT_CHANNELS:
            raise ValueError(
                f"two_theta_limits ({lo}, {hi}) leave {n_fit} fitted channels, "
                f"fewer than the {_MIN_FIT_CHANNELS} a fit needs")
        data = data.crop(lo, hi)
    if kind == "chebyshev":
        sel = select_chebyshev_order(data)
        for d in sel.diagnostics:
            warnings.warn(str(d),
                          UserWarning, stacklevel=2)
        cheb = BackgroundChebyshev.with_terms(int(sel.selected))
        level = None
        if seed and cheb.coefficients:
            level = _seed_level(data)
            cheb.coefficients[0].value = level
        return BackgroundChoice(background=cheb, kind="chebyshev",
                                selection=sel, seed_level=level)

    tt = data.tt()[data.in_range_mask()]
    bkg = BackgroundPSpline.for_range(float(tt[0]), float(tt[-1]),
                                      knot_step_deg=_KNOT_STEP_DEG,
                                      lambda_smooth=PSPLINE_LAMBDA_SMOOTH)
    level = None
    if seed:
        level = _seed_level(data)
        for c in bkg.coefficients:
            c.value = level
    return BackgroundChoice(background=bkg, kind="pspline",
                            knot_step_deg=_KNOT_STEP_DEG, seed_level=level)


def _seed_level(data: PatternData) -> float:
    """The seed percentile of the counts ``data`` carries (already cropped to
    the fitted range)."""
    import numpy as np

    return float(np.percentile(np.asarray(data.intensity, dtype=float),
                               AUTO_BACKGROUND_SEED_PERCENTILE))
