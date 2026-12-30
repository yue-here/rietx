"""``Refinement.suggest()`` result schemas and gates (WP-1050).

The contract mirrors ``IndexingResult``: there is **no** ``.best`` attribute,
only a gated :meth:`SuggestionResult.best_or_none` that returns ``None``
whenever the evidence does not pick one parameter.  A set of candidates the
data cannot separate comes back as a single multi-member
:class:`CandidateGroup` with ``resolved=False`` — the tie it is — rather than
as whichever member happened to score highest (Toby, 2024, J. Appl. Cryst.
57, 175 names exactly this failure: "a much larger derivative for an
instrumental broadening term than for sample broadening").

Constants live here beside the models they gate (the ``report/schemas.py``
pattern) so agent behaviour is reproducible from the serialized result alone.
"""

from __future__ import annotations

from pydantic import Field

from .common import Base

#: Noise-floor **multiple**: a candidate is quotable only when its predicted
#: Δχ² exceeds ``SUGGEST_MIN_GAIN · max(χ²_red, 1)``.  Under H₀ (the held
#: parameter's true gain is zero) the Rao score gain is ~χ²₁·χ²_red, and 9.0
#: is the 3σ point of χ²₁ (P[χ²₁ > 9] ≈ 0.0027).  ``max(·, 1)`` is
#: ``normal_covariance``'s ``chi2_floor`` convention one module over: an
#: imperfect model's locally-good χ² must not *deflate* the floor.
#: A convention, not a fit to data; checked on the layers suite's truth fixture (``tests/test_suggest.py``,
#: WP-1050): at the converged state the largest candidate gain measured is
#: 5.7 at χ²_red 1.011 — the floor of 9.10 clears it by 1.6× — while the
#: smallest injected-single-cause *top* gain in the misfit suite is ≈2.5×10³,
#: so the two sides of this gate sit ~440× apart.
SUGGEST_MIN_GAIN = 9.0

#: R² of a candidate's Jacobian column on the span of the currently-free
#: block above which the candidate is *non-separable*.  The gain has the free
#: block projected out, so it is the candidate's own; what the overlap inflates
#: is the variance the freed value would carry, by ``1/(1−R²)``, 20× at 0.95.
#: The number is rietx's own: any cut from 0.90 to 0.99 gave the same
#: ``best_or_none`` on eight standards (WP-2350).
SUGGEST_ABSORPTION_MAX = 0.95

#: Pairwise ρ² between two candidates' *projected* (free-block-removed)
#: columns above which they merge into one :class:`CandidateGroup`: the data
#: cannot tell them apart, so ranking one over the other would be a confident
#: singleton the evidence does not support.  The projected correlation is the
#: one the two would report if both were freed, so this is |ρ| > 0.975, inside
#: GSAS-II's listing (above 0.95 to 0.99; ``docs/practice.md`` § Correlations
#: against a parameter the data does not determine).  Each group keeps its own
#: value as :attr:`CandidateGroup.rho2`.
SUGGEST_GROUP_R2 = 0.95

#: The candidate the beam optics decide and the pattern does not (WP-2004): an
#: error in Biso, absorption or surface roughness scores on it as an error of
#: its own does.  It is ranked, and never the answer.
KNOWN_FROM_THE_OPTICS = "instrument.polarization"


class ParameterCandidate(Base):
    """One held-but-refinable parameter, scored at the current state.

    ``gain`` is the Rao-score / Gauss-Newton predicted Δχ² from freeing this
    parameter alone (weighted SSR units, **not** reduced — compare against
    ``SuggestionResult.noise_floor``), **as far as its bounds let it move**
    (WP-1998): the exact linearised drop at the step clipped to the solver's
    box, which is 0 for a parameter on its floor whose gradient points
    through it.  ``gain_unbounded`` is the same prediction with the box
    ignored; the two are equal whenever the bound is farther than the step.
    ``gradient`` is the derivative of χ² along the parameter with the free
    parameters re-solved, in the parameter's physical units: freed, it moves
    the other way.  That is the χ² ``gain`` is read on, so the two agree on
    the direction; the plain 2·jᵀr can have the other sign where a free
    parameter is off its minimum, as after ``set_values`` (WP-2115).  0.0
    where the free block absorbs the column.  ``absorption`` is the R² of the candidate's
    column on the span of the currently-free block (0.0 when nothing is
    free).  ``delta_bic`` is ``gain`` read as :attr:`CandidateGroup.delta_bic`
    reads a group's, for this parameter alone; ``None`` where that is, and in
    a result stored before the field.

    ``seeded`` marks a candidate whose stored value sits on a floor the probe
    lifts it off (surface roughness at 0, a Stephens block at S ≡ 0, an FCJ
    axial ratio on zero, WP-1955): the score was measured at ``seed_value``,
    not at the stored value, and an assumed probe point must never look like
    a measured state.  A width on 0 is scored at 0 and is never seeded
    (WP-1938).

    ``action_kind`` is the FitReport Layer-2 cross-reference: when this
    candidate's path matches a ``SuggestedAction``'s paths, the action's kind
    is recorded — two independent methods agreeing.  It is a plain ``str``
    because ``report`` imports ``schemas``, never the reverse; a meta-test
    pins the values to ``typing.get_args(ActionKind)``.

    Attributes
    ----------
    path
        The parameter's dot-path.
    gain
        The fall in χ² predicted from refining this parameter alone, within its
        limits. It is on the scale of the result's ``noise_floor``. No fit was run
        to measure it.
    gradient
        How χ² changes as the parameter increases, per unit of the parameter.
        Refined, the parameter moves the other way. 0 where the refined parameters
        already imitate it fully.
    gain_unbounded
        The same prediction with the parameter's limits ignored. Where it is much
        larger than ``gain``, a limit is what stops the parameter. ``None`` where
        ``suggest()`` did not build the row.
    absorption
        How much of the parameter's effect the refined parameters can already
        imitate, from 0 (none) to 1 (all).
    delta_bic
        The gain after a charge for one more parameter (ΔBIC). Above 0 favours
        refining it. ``None`` where the prediction breaks down.
    seeded
        ``True`` where the parameter was scored at ``seed_value`` because it has no
        slope to measure at its stored value.
    seed_value
        The value it was scored at in place of the stored one. ``None`` where the
        stored value was used.
    action_kind
        The kind of a ``SuggestedAction`` in the fit report that names the same
        parameter, so two methods agree. ``None`` where the report names none.
    """

    path: str
    gain: float
    gradient: float
    #: the predicted Δχ² with the parameter's bounds ignored, ≥ ``gain``.
    #: ``None`` where the candidate was not built by ``suggest`` (written by
    #: ``build_suggestion``).
    gain_unbounded: float | None = None
    absorption: float = 0.0
    delta_bic: float | None = None
    seeded: bool = False
    seed_value: float | None = None
    action_kind: str | None = None


class CandidateGroup(Base):
    """One candidate, or a tie of candidates the data cannot split.

    Attributes
    ----------
    members
        The parameters of the group. More than one means the data cannot tell them
        apart.
    gain
        The fall in χ² predicted from refining the whole group. No fit was run to
        measure it.
    resolved
        ``True`` for a single parameter, and ``False`` for a tie. Choose within a
        tie on what you know of the sample or the instrument.
    delta_bic
        The same gain after a charge for each added parameter (ΔBIC). Above 0
        favours refining the group. ``None`` where the prediction breaks down.
    delta_bic_raw_n
        ΔBIC with every data point counted as independent, which overstates the
        evidence. Compare it with ``delta_bic``.
    rho2
        How alike the members are, as the squared correlation the fit would report
        between them. ``None`` for a single parameter.

    Notes
    -----
    ``resolved`` is ``False`` exactly when the group has more than one member
    — the pairwise-ρ² union-find merged candidates whose projected columns
    are interchangeable, and ``gain`` is then the *joint* gain of freeing the
    whole group (what the data actually measures; per-member gains are the
    members' own, near-equal by construction).

    ``delta_bic`` is the same gain read as a **model-selection** answer
    (WP-1305).  ``gain`` ranks; it does not say whether the improvement pays
    for the parameter it costs, and at powder-pattern channel counts that is
    the question — the protocol's §4 rule reads the t-ratio first and ΔBIC
    at N/f² beside it (WP-1417), and the ramp run that motivated this field held zero shift and sample
    displacement on a ΔBIC its agent had to measure by hand with two extra
    refits per candidate.  It is :func:`~rietx.report.layer2.delta_bic`
    (Schwarz 1978) — the package's one BIC form — evaluated at the
    Gauss-Newton *prediction* of what freeing this group reaches:
    ``chi2_restricted`` the probe's own weighted SSR, ``chi2_full`` that SSR
    minus :attr:`gain`, ``n_added`` the number of members, one its bound stops
    included (a refit freeing the group counts it too), and — since #270 —
    N the **effective** count :attr:`SuggestionResult.n_effective`, the probe
    residual's length divided by the square of its own Bérar-Lelann factor
    (:func:`~rietx.optimize.statistics.effective_sample_size`).  Raw N let any
    improvement outvote the ln N penalty on a serially correlated powder
    residual, blessing parameters their own esds put within 1σ of zero; at
    N_eff one parameter's ΔBIC is its predicted t² at the inflated esd minus
    ln N_eff.  :attr:`delta_bic_raw_n` is the raw-N figure, kept beside it.  **Positive favours freeing**, the sign
    layer2 defines, so a full refit's ΔBIC computed the same way — charged at
    ``effective_sample_size`` of the **restricted** fit's ``esd_inflation``,
    since the probe measures f on the restricted state's residual — is
    directly comparable.  :func:`~rietx.report.compare_freed` computes it that
    way from two fitted refinements, and ``test_suggest.py`` pins the two
    against each other.

    Predicted, not measured: the linearisation is the same one ``gain`` is,
    and a group whose predicted ``chi2_full`` reaches zero leaves the linear
    regime entirely, and ``delta_bic`` is then ``None``: no claim rather than
    an infinite one.

    A positive ``gain`` above the noise floor with ``delta_bic`` at or below
    zero is not a contradiction and is the common case on a long pattern: the
    floor is the 3σ point of χ²₁ (:data:`SUGGEST_MIN_GAIN`) while BIC charges
    ``ln N`` per parameter, ≈ 10 at 22 000 channels.  Read it as "this
    parameter has leverage, and the leverage does not pay for it".
    """

    members: list[ParameterCandidate] = Field(min_length=1)
    gain: float
    resolved: bool
    delta_bic: float | None
    #: the same ΔBIC at the raw residual row count, the pre-#270 figure: an
    #: upper bound on the evidence, which the serial correlation measured in
    #: :attr:`SuggestionResult.n_effective` says to discount.  ``None`` where
    #: the group was not built by ``suggest`` (written by ``build_suggestion``),
    #: and where :attr:`delta_bic` is.
    delta_bic_raw_n: float | None = None
    #: how alike the members are: the squared correlation a pair would report
    #: if both were freed, and for a larger group the smallest one it needs to
    #: hold together.  ``None`` for one member, and where the group was not
    #: built by ``suggest`` (written by ``build_suggestion``).
    rho2: float | None = None


class SuggestionResult(Base):
    """Ranked, gated answer to "which parameter should be freed next?".

    Attributes
    ----------
    groups
        The parameters worth refining next, largest gain first. Empty means that no
        parameter the data can tell from the refined ones is predicted to improve
        the fit by more than noise.
    non_separable
        Parameters whose effect the refined ones can already imitate. Each one's
        ``absorption`` says how fully.
    bound_limited
        Parameters the data would move, but only past one of their limits.
    below_floor
        The other parameters scored, whose gain is no more than noise. ``None`` on a
        result from before this field.
    skipped
        Paths that change nothing in the calculated pattern at the current values.
    n_evaluated
        How many parameters were scored. At 0, an empty ``groups`` says nothing
        about the fit.
    chi2_red
        The reduced χ² of the current fit, from which ``noise_floor`` is set.
    noise_floor
        The gain a group must exceed to be listed in ``groups``.
    summary
        The answer in one sentence.
    n_effective
        How many independent observations the data are worth, below the number of
        points where neighbouring residuals run together. ``delta_bic`` uses it.
        ``None`` where that was not measured.

    Notes
    -----
    ``groups`` is ranked by descending gain and carries only candidates above
    ``noise_floor``.  An empty list is a statement about linear predictions at
    the current values, so it is no proof of convergence.  ``below_floor`` holds the separable candidates at
    or below it, largest gain first, each with the ``delta_bic`` it was
    charged.  That can be positive under the floor where ln N_eff is under 9
    (uncorrelated residuals, up to about 8100 points) or χ²_red under 1.  ``non_separable`` holds candidates the absorption gate refused
    (their ``absorption`` says why), except one that is a listed candidate's
    twin, which is a member of that candidate's group (WP-2350), ``skipped`` the paths whose columns have
    zero norm at this state (no leverage either way), and ``n_evaluated`` how
    many candidates were scored in total, so "no suggestion" is
    distinguishable from "nothing was looked at".  ``bound_limited`` holds the
    separable candidates whose leverage clears the floor only with their
    bounds ignored (``gain_unbounded`` above ``noise_floor``, ``gain`` at or
    below it): the data would move them, and their box will not (WP-1998).
    Every scored candidate is in exactly one of the four lists, except a
    separable one whose group ``top_n`` cut; an absorbed member of a cut group
    is in ``non_separable``.

    ``noise_floor`` is the applied ``SUGGEST_MIN_GAIN · max(chi2_red, 1)``,
    stored so the serialized result explains its own gate.
    """

    groups: list[CandidateGroup] = Field(default_factory=list)
    non_separable: list[ParameterCandidate] = Field(default_factory=list)
    bound_limited: list[ParameterCandidate] = Field(default_factory=list)
    #: ``None`` in a result stored before the field (written by
    #: ``build_suggestion``).
    below_floor: list[ParameterCandidate] | None = None
    skipped: list[str] = Field(default_factory=list)
    n_evaluated: int = 0
    chi2_red: float
    noise_floor: float
    summary: str
    #: the observation count every :attr:`CandidateGroup.delta_bic` was
    #: charged at: the probe's residual rows over the square of their
    #: Bérar-Lelann factor (#270).  ``None`` where no factor was measured, in
    #: which case the groups' ΔBIC is at the raw count.
    n_effective: float | None = None

    def _optics_lead(self) -> bool:
        """Whether the top group holds :data:`KNOWN_FROM_THE_OPTICS`."""
        return bool(self.groups) and any(
            pc.path == KNOWN_FROM_THE_OPTICS for pc in self.groups[0].members)

    def best_or_none(self) -> ParameterCandidate | None:
        """The one defensible winner, or ``None``.

        ``None`` whenever there is nothing above the noise floor, the top
        group is an unresolved tie, or the top group's own ``delta_bic`` is
        ``None`` or at or below zero (WP-1998) — never a confident singleton the gates
        cannot defend, and never a parameter the same result's ΔBIC refuses.
        The ΔBIC gate is Schwarz's (1978) criterion, which the summary
        already applied to the same group ("ΔBIC refuses it"); it is read on
        the **leader** only, so a lower-ranked group ΔBIC admits is not
        promoted — the groups are ranked by Δχ², and choosing among them on
        a second statistic is the caller's.  A caller who wants the full
        evidence reads ``groups`` directly.

        ``None`` too where the top group holds ``instrument.polarization``
        (WP-2004).  The beam optics fix that fraction, and a wrong Biso, an
        absorption or a surface roughness raises the same gain on it.  Set it
        from the optics, fix it with ``set_vary``, and the next ranking
        leaves it out.
        """
        if (not self.groups or not self.groups[0].resolved
                or self._optics_lead()
                or self.groups[0].delta_bic is None
                or self.groups[0].delta_bic <= 0.0):
            return None
        return self.groups[0].members[0]
