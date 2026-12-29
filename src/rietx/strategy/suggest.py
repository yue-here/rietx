"""Score, gate, group and rank held parameters from one Jacobian (WP-1050).

The score is the Rao / Gauss-Newton one-parameter gain
(:func:`~rietx.optimize.statistics.one_parameter_gains`); both gates run
through :func:`~rietx.optimize.statistics.block_projection_r2` — absorption
of a candidate by the currently-free block directly, candidate-vs-candidate
ties on the free-block-projected columns.  This module sees only matrices,
paths and constants: enumerating candidates, seeding floored roughness,
Stephens and FCJ aperture rows and compiling the probe model are
:meth:`rietx.refine.Refinement.suggest`'s job, and the Layer-2
cross-reference arrives as already-built *objects*,
because ``strategy`` builds no ``report`` object and imports none at module
scope.

The single exception is a *number*: ΔBIC (WP-1305) is
:func:`rietx.report.layer2.delta_bic`, imported inside the call the way
``indexing/extinction.py`` reaches the same function, so the package keeps one
BIC formula instead of a second copy pinned to the first by a test.  Writing
``gain − n·ln(N)`` here would have been that copy *and* a weaker statement: it
is the exact form only where the probe's χ²/N is 1, and the noise floor one
gate over already refuses that assumption (``max(chi2_red, 1)``).
"""

from __future__ import annotations

import fnmatch
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ..crystallography.symmetry import _order_with_ties
from ..optimize import lapack
from ..optimize.identifiability import _column_accuracy
from ..optimize.statistics import (
    _absorbed2,
    _group_columns,
    _off_span,
    _scaled_column,
    _span_basis,
    block_projection_r2,
    effective_sample_size,
    one_parameter_gains,
)
from ..schemas.suggest import (
    KNOWN_FROM_THE_OPTICS,
    SUGGEST_ABSORPTION_MAX,
    SUGGEST_GROUP_R2,
    SUGGEST_MIN_GAIN,
    CandidateGroup,
    ParameterCandidate,
    SuggestionResult,
)

# Probe seeds, per family.  Two kinds of floor candidate are scored at the
# seed the corresponding stage would start its solve from (the
# ``strategy/staged.py`` constants :data:`~.staged.ROUGHNESS_SEED` and
# :data:`~.staged.STRAIN_SEED_PPM`, which ``Refinement.suggest`` reads),
# and report ``seeded=True``.  A Stephens block at
# S ≡ 0 sits on √Σ's unbounded slope (an FD there returns an h-dependent
# value, not a derivative).  Suortti roughness at b = 0 is the *identity*,
# and 0.3 is ``_ROUGHNESS_STAGE``'s measured start.
#
# **An FCJ axial ratio on zero is scored at the stage's lift** (WP-1955):
# :func:`~rietx.model.forward.axial_lift_start`, S/L first, so the pair is
# never probed on the S/L = H/L line, and no seed constant of this module's
# own.  The FCJ profile is quadratic in an aperture at zero, so its exact
# column there is nearly zero, and scored from it the pair came second to
# the {zero, displacement} tie at 0.63 to 0.81 of the Δχ² a refit realised
# (synthetic rutile at lab counts, truths 0.03/0.02, 0.05/0.01 and
# 0.035/0.025, four noise seeds each, both ratios free or S/L alone).  From
# the lift it led at 0.75 to 0.98 of the refit, never above it; on data with
# both ratios at zero it stayed under the noise floor (gains 0.00 to 1.02
# against 9.4 to 9.8; ``tests/test_lab_instrument.py``).  On the GSAS-II
# tutorial fluorapatite (``examples/guides/next.py``) the exact column was
# further off: after the cell stage it scored S/L 14, under a floor of 693,
# where freeing it realised Δχ² 157 929 (seeded: 97 210); after the widths it
# read the pair as non-separable (absorption 0.956), where S/L freed alone
# realised 932 at t = 33.  Seeded, the pair leads there at 1385 and 1141, so a
# seeded gain can overstate one refit by up to 1.5× on real data.
#
# **A width on its floor is scored where it is, from its physical column.**
# Until WP-1938 a width at 0 was probed from 1e-3, because its softplus
# column there came out of the FD chain as rounding noise.  Kept after the
# physical coordinates arrived, that seed manufactured suggestions.  On BT-1
# X-ray it put ``phases.0.lor_size`` (predicted gain 18 910),
# ``lor_strain`` (15 040), ``gauss_size`` (11 000) and ``gauss_strain``
# (7 348) at the top.  On Si 640c it put ``instrument.profile.x`` (1 465)
# and ``profile.y`` (1 228) there.  Freed and refitted, every one of them
# stayed on its floor and χ² did not move (Δχ² = 0.000).  Unseeded, the top
# suggestion on BT-1 X-ray is ``phases.0.atoms.O3.occ`` (predicted gain
# 946.6, refitted Δχ² −945.5) and on Si 640c ``phases.0.extinction``
# (predicted 757.9, refitted −2478.9).
#
# The seeds live in a **second** probe build whose only contribution is
# those columns — never in the shared residual: measured on the layers
# suite's truth fixture, seeding the shared state instead broadens every
# peak, moves probe χ²_red from 1.01 to 7.1, and hands every width
# parameter a spurious gain ≈ 3×10⁴ at a *converged* fit
# (``Refinement.suggest`` implements the split and tells the same story).


@dataclass(frozen=True)
class Candidate:
    """One held-but-refinable parameter as the caller enumerated it.

    ``index`` is the parameter's column in the probe Jacobian, in the
    parameter's own units (WP-1938), and ``value``/``lo``/``hi`` where on that
    axis it sits and what the solver would let it reach.  A roughness, Stephens
    or FCJ aperture candidate on its floor is scored at its seed and arrives
    here with ``seeded=True`` and its ``seed_value``.  Every other candidate, a
    width on 0 included, is
    scored at its stored value.
    """

    path: str
    index: int
    seeded: bool = False
    seed_value: float | None = None
    #: the point the column was measured at and the solver's box around it,
    #: all in the column's own units (WP-1998): ``ParameterTable.x0()`` and
    #: ``.bounds()`` after seeding, so a seeded row's box is measured from its
    #: seed.  ``value=None`` (or both sides infinite) means no box: the gain is
    #: the unbounded one, bit for bit.
    value: float | None = None
    lo: float = -np.inf
    hi: float = np.inf


def _union_find_groups(n: int, linked: list[tuple[int, int]]) -> list[list[int]]:
    """Connected components over ``n`` items from pairwise links."""
    parent = list(range(n))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    for a, b in linked:
        parent[find(a)] = find(b)
    comps: dict[int, list[int]] = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    return list(comps.values())


def _holding_r2(comp: Sequence[int], linked: dict[tuple[int, int], float]
                ) -> float | None:
    """The smallest pairwise ρ² the component ``comp`` needs to hold together.

    Links join from the strongest down, and the one that completes the
    component is returned: above that ρ² the group would split.  For a pair
    it is their ρ²; ``None`` for a component of one.  Links that leave
    ``comp`` are ignored.
    """
    left = {i: {i} for i in comp}
    if len(left) < 2:
        return None
    for (a, b), r2 in sorted(linked.items(), key=lambda kv: -kv[1]):
        if a in left and b in left and left[a] is not left[b]:
            merged = left[a] | left[b]
            if len(merged) == len(comp):
                return r2
            left.update(dict.fromkeys(merged, merged))
    return None


def _box_offsets(c: Candidate) -> tuple[float, float] | None:
    """The step room ``(lo − v, hi − v)`` a candidate's box leaves, or ``None``.

    ``None`` is "no box": no point given, or both sides infinite.  A value
    outside its own box (a tie window narrower than the stored value) gives a
    side of the wrong sign, which the callers read as no room that way.
    """
    if c.value is None or not (np.isfinite(c.lo) or np.isfinite(c.hi)):
        return None
    return float(c.lo) - float(c.value), float(c.hi) - float(c.value)


def _bounded_single(proj: np.ndarray, rt: np.ndarray, c: Candidate,
                    gain: float) -> float:
    """The one-parameter gain reachable inside ``c``'s box (WP-1998).

    With the free block ``F`` projected out of the column and the residual
    (:func:`one_parameter_gains`), the linearised Σr² along the candidate is
    the exact quadratic ``‖r̃ + j̃ δ‖²`` in its step δ: the free block is
    re-solved at every δ, so nothing else is approximated.  It falls by
    ``gain`` at the unconstrained step δ* = −j̃ᵀr̃ / j̃ᵀj̃ and by
    ``gain·α(2 − α)`` at the step α·δ*, so with ``d`` the room the box leaves
    in δ*'s direction the reachable gain is that at α = min(1, d/|δ*|) — zero
    on a bound with δ* pointing out of the box, ``gain`` to the bit when the
    bound is farther than the step (α = 1).
    """
    room = _box_offsets(c)
    if room is None or gain <= 0.0:
        return gain
    # ``proj`` is the Jacobian with the free block already projected out
    jt, f = _scaled_column(np.asarray(proj[:, c.index], dtype=np.float64))
    denom = float(jt @ jt)
    if denom <= 0.0:
        return gain
    step = -float(jt @ rt) / denom * f          # δ*, back in the column's units
    if step == 0.0:
        return gain
    d = room[1] if step > 0.0 else -room[0]
    if d <= 0.0:                    # on the bound (or past it), facing out
        return 0.0
    alpha = min(1.0, d / abs(step))
    return gain if alpha == 1.0 else gain * alpha * (2.0 - alpha)


def _bounded_group(jac: np.ndarray, q: np.ndarray | None, rt: np.ndarray,
                   members: Sequence[Candidate], gain: float,
                   n_exact: int = 0) -> float:
    """A group's joint gain reachable inside its members' boxes (WP-1998).

    The group's own linearised problem is min ‖r̃ + J̃_G u‖² over the box.  When
    the unconstrained least-squares step already lies inside it the joint gain
    is returned unchanged; otherwise the bounded problem is solved exactly
    (Lawson & Hanson's bounded-variable least squares, Stark & Parker 1995,
    *Comput. Stat.* 10, 129, as ``scipy.optimize.lsq_linear(method="bvls")``),
    and the gain is what that answer reaches, never more than the unbounded
    joint gain.  Both solves take the columns the unbounded gain was computed
    from (:func:`~rietx.optimize.statistics._group_columns`, WP-2115), so a
    member with no column there takes no part here.
    """
    rooms = [_box_offsets(c) for c in members]
    if all(r is None for r in rooms) or gain <= 0.0:
        return gain
    b, kept, unit = _group_columns(jac, [c.index for c in members], q,
                                   _absorbed2(len(jac), q, n_exact))
    rooms = [rooms[k] for k in kept]
    # a value outside its own box leaves a side of the wrong sign: no room
    # that way, as in :func:`_bounded_single`
    lo = np.minimum([-np.inf if r is None else r[0] for r in rooms], 0.0) / unit
    hi = np.maximum([np.inf if r is None else r[1] for r in rooms], 0.0) / unit
    w, *_ = lapack.lstsq(b, -rt, rcond=None)
    if np.all((w >= lo) & (w <= hi)):
        return gain
    from scipy.optimize import lsq_linear

    hi = np.where(hi > lo, hi, np.nextafter(lo, np.inf))   # BVLS wants lo < hi
    sol = lsq_linear(b, -rt, bounds=(lo, hi), method="bvls")
    after = rt + b @ sol.x
    return min(gain, max(float(rt @ rt) - float(after @ after), 0.0))


def _matched_action_kind(path: str, actions: Sequence) -> str | None:
    """First action, in the report's order, whose paths match this candidate.

    The two-way fnmatch mirrors :func:`rietx.report.apply_strategy_veto`:
    either side of the comparison may be the glob.
    """
    for action in actions:
        for glob in getattr(action, "parameter_paths", []):
            if fnmatch.fnmatchcase(glob, path) or fnmatch.fnmatchcase(path, glob):
                return str(action.kind)
    return None


def build_suggestion(jac: np.ndarray, resid: np.ndarray, free: list[int],
                     candidates: Sequence[Candidate], *, chi2_red: float,
                     top_n: int = 5, actions: Sequence = (),
                     esd_inflation: float | None = None,
                     n_exact: int = 0) -> SuggestionResult:
    """Rank ``candidates`` by predicted Δχ², gated so a tie is never a winner.

    ``jac``/``resid`` are the solver's weighted rows for the **combined**
    table (free ∪ candidates — penalty and restraint rows included, or
    absorption is overstated); ``free`` indexes the currently-free columns,
    ``n_exact`` of them a Pawley block's intensities.
    ``actions`` are FitReport Layer-2 ``SuggestedAction``s (duck-typed:
    ``.kind`` and ``.parameter_paths``), in the report's order, used only
    to annotate agreement between the two methods.

    Every gain is the one **reachable inside the candidate's box** (WP-1998;
    :func:`_bounded_single`, :func:`_bounded_group`): a parameter on its
    floor whose gradient points through it scores zero, and the unbounded
    figure rides beside it as ``gain_unbounded``.  A candidate whose
    unbounded gain clears the noise floor and whose reachable one does not
    is listed in ``bound_limited``, and every other separable one at or
    below the floor in ``below_floor``: each scored candidate is in one list,
    unless ``top_n`` cut the group of a separable one.

    ``esd_inflation`` is the Bérar-Lelann factor of the state's data rows;
    ΔBIC is charged at ``effective_sample_size`` of it (#270), and at the raw
    row count when it is ``None``.
    """
    jac = np.asarray(jac)
    resid = np.asarray(resid, dtype=np.float64)
    targets = [(c.index, c.path) for c in candidates]
    # the free block's one QR: every gain and absorption below reads it, a
    # tie's joint gain included (WP-2115)
    q = _span_basis(jac, free) if free else None
    gains = one_parameter_gains(jac, resid, free, targets, basis=q,
                                n_exact=n_exact)
    absorption = block_projection_r2(jac, free, targets, basis=q) if free else {}
    skipped = [c.path for c in candidates if c.path not in gains]
    rt = _off_span(q, resid) if q is not None else resid
    # the projected columns, built once: the bounded gains read them here and
    # the candidate-vs-candidate ties below
    proj = _off_span(q, jac) if q is not None else jac

    # the restricted model's own weighted SSR and row count: what each ΔBIC
    # below compares the predicted freed model against (the residual carries
    # every block — penalty and restraint rows included — because the gain does)
    chi2_state = float(resid @ resid)
    n_rows = len(resid)
    n_eff = (None if esd_inflation is None
             else effective_sample_size(n_rows, esd_inflation))

    scored: list[tuple[Candidate, ParameterCandidate]] = []
    for c in candidates:
        if c.path not in gains:
            continue
        # on the χ² the gain is read on, the free block re-solved, so the row
        # names one direction (WP-2115); 0 where that block absorbs the column
        gradient = (2.0 * float(proj[:, c.index] @ rt)
                    if gains[c.path] > 0.0 else 0.0)
        gain_c = _bounded_single(proj, rt, c, gains[c.path])
        scored.append((c, ParameterCandidate(
            path=c.path, gain=gain_c, gain_unbounded=gains[c.path],
            gradient=gradient,
            absorption=absorption.get(c.path, 0.0),
            delta_bic=_predicted_delta_bic(gain_c, 1, chi2_state,
                                           n_rows, n_eff),
            seeded=c.seeded,
            seed_value=c.seed_value,
            action_kind=_matched_action_kind(c.path, actions))))

    floor = SUGGEST_MIN_GAIN * max(chi2_red, 1.0)
    survivors = [(c, pc) for c, pc in scored
                 if pc.absorption <= SUGGEST_ABSORPTION_MAX and pc.gain > floor]
    # what the box, not the data, kept off the list: leverage above the floor
    # that no step inside the bounds can reach
    bound_limited = [pc for _, pc in scored
                     if pc.absorption <= SUGGEST_ABSORPTION_MAX
                     and pc.gain <= floor < pc.gain_unbounded]
    below_floor = _by_gain([pc for _, pc in scored
                            if pc.absorption <= SUGGEST_ABSORPTION_MAX
                            and pc.gain_unbounded <= floor], lambda pc: pc.path,
                           chi2_state)
    # what the summary names: a gain that is rounding alone is nobody's
    lower = _by_gain([pc for pc in (*below_floor, *bound_limited)
                      if pc.gain > _column_accuracy() ** 2 * chi2_state],
                     lambda pc: pc.path, chi2_state)

    # candidate-vs-candidate ties, measured on the free-block-projected
    # columns (one shared projection, then ρ² per pair through the same
    # block_projection_r2 every other collinearity statistic uses)
    # — against the absorbed candidates too, or a survivor whose twin the
    # absorption gate took reads as the data's one choice (WP-2350: one of a
    # phase's two occupancies on three of eight standards)
    n_listed = len(survivors)
    absorbed = [(c, pc) for c, pc in scored
                if pc.absorption > SUGGEST_ABSORPTION_MAX]
    survivors += [(c, pc) for c, pc in absorbed if pc.gain > floor]
    links: dict[tuple[int, int], float] = {}
    for a in range(len(survivors)):
        ca = survivors[a][0]
        others = [(survivors[b][0].index, str(b)) for b in range(a + 1, len(survivors))]
        if not others:
            continue
        rho2 = block_projection_r2(proj, [ca.index], others)
        links.update({(a, int(key)): r2 for key, r2 in rho2.items()
                      if r2 > SUGGEST_GROUP_R2})

    groups: list[CandidateGroup] = []
    # only a listed candidate's links form a group; one between two absorbed
    # candidates only says how strongly a group they are both in holds together
    joins = [ab for ab in links if ab[0] < n_listed]
    for comp in _union_find_groups(len(survivors), joins):
        if min(comp) >= n_listed:       # absorbed, and no listed one's twin
            continue
        members = _by_gain([survivors[i][1] for i in comp], lambda pc: pc.path,
                          chi2_state)
        if len(members) == 1:
            gain = members[0].gain
        else:
            cols = [survivors[i][0].index for i in comp]
            gain = one_parameter_gains(jac, resid, free, [(cols, "g")],
                                       basis=q, n_exact=n_exact)["g"]
            gain = _bounded_group(jac, q, rt, [survivors[i][0] for i in comp],
                                  gain, n_exact)
        groups.append(CandidateGroup(
            members=members, gain=gain, resolved=len(members) == 1,
            rho2=_holding_r2(comp, links),
            delta_bic=_predicted_delta_bic(gain, len(members),
                                           chi2_state, n_rows, n_eff),
            delta_bic_raw_n=_predicted_delta_bic(gain, len(members),
                                                 chi2_state, n_rows)))
    groups = _by_gain(groups, lambda g: g.members[0].path, chi2_state)
    n_cut = len(groups[top_n:])
    groups = groups[:top_n]
    # read after the cut, so an absorbed twin whose group ``top_n`` dropped is
    # still reported
    tied = {pc.path for g in groups for pc in g.members}
    non_separable = [pc for _, pc in absorbed if pc.path not in tied]

    return SuggestionResult(
        groups=groups, non_separable=non_separable,
        bound_limited=bound_limited, below_floor=below_floor,
        skipped=skipped, n_evaluated=len(scored), chi2_red=chi2_red,
        noise_floor=floor, n_effective=n_eff,
        summary=_summary(groups, floor, len(scored), len(absorbed),
                         len(skipped), n_rows, n_eff, chi2=chi2_state,
                         n_bound_limited=len(bound_limited), n_cut=n_cut,
                         largest_below=lower[0] if lower else None,
                         n_admitted_below=sum(
                             pc.delta_bic is not None and pc.delta_bic > 0.0
                             for pc in (*bound_limited, *below_floor))))


def _by_gain(rows: list, path, chi2_state: float) -> list:
    """``rows`` with the largest gain first, and equal gains in path order.

    A phase's two occupancies beside its free scale are one direction, so their
    gains are equal and their last digits are not (WP-2018).  √gain is the
    residual's length along the candidate's unit column, so an error in the
    column moves it by that error times the whole residual's length.
    """
    rows = sorted(rows, key=path)
    along = np.sqrt([max(row.gain, 0.0) for row in rows])
    return [rows[i] for i in _order_with_ties(
        -along, _column_accuracy() * chi2_state ** 0.5)]


def _predicted_delta_bic(gain: float, n_added: int, chi2_state: float,
                         n_rows: int, n_effective: float | None = None
                         ) -> float | None:
    """Schwarz's ΔBIC for freeing ``n_added`` parameters, predicted not fitted.

    The package's one BIC form (:func:`rietx.report.layer2.delta_bic`,
    positive favouring the fuller model) evaluated at the Gauss-Newton answer:
    the freed model is predicted to reach ``chi2_state - gain``.  Imported
    inside the call — see this module's docstring on the one edge to
    ``report``.
    """
    from ..report.layer2 import delta_bic

    return delta_bic(chi2_state, chi2_state - gain, n_rows, n_added,
                     n_effective=n_effective)


def _summary(groups: list[CandidateGroup], floor: float, n_evaluated: int,
             n_non_separable: int, n_skipped: int, n_rows: int,
             n_eff: float | None = None, *, chi2: float, n_bound_limited: int = 0,
             n_cut: int = 0, n_admitted_below: int = 0,
             largest_below: ParameterCandidate | None = None) -> str:
    """One deterministic sentence a human or agent can quote.

    The sentence carries both numbers because they answer different questions
    and can disagree: ``Δχ²`` is the leverage that ranks, ΔBIC is whether the
    leverage pays for the parameter at this ``N`` (WP-1305).  The gain is also
    given as a share of the state's χ², penalty and restraint rows included
    as they are in the gain (WP-2004): where the cause is no row of the model
    (an absent atom, a wrong cell, a texture block not declared) the leader is
    only the held row nearest to it.  At a χ²_red well above 1 a small share
    says that no single held row explains most of the misfit.

    Both are printed no finer than a rerun reproduces them (WP-2002): three
    significant figures of Δχ² and one decimal of ΔBIC.  Both move with where the fit stopped.  On the
    fluorapatite guide, starts 1e-14 apart put Δχ² at 96.109 to 96.114 and
    ΔBIC at −1.29940 to −1.29971, and four figures printed that ΔBIC as
    −1.299 or −1.3 by the start.  The noise floor is the data's and did not
    move, so it keeps four.

    A resolved leader ΔBIC refuses is said to *lead*, never to be freed next
    (WP-1998): :meth:`~rietx.schemas.suggest.SuggestionResult.best_or_none`
    returns ``None`` for it, and the sentence says the same thing.  So with a
    leading group that holds the polarisation fraction (WP-2004).  The
    candidates a bound kept below the floor are counted in the tail only when
    there are any, so a box that changed nothing changes no text.  So are the
    groups ``top_n`` cut, whose members are in no list (WP-2115).

    **An empty ranking says what was predicted, never that the fit is
    converged** (WP-2012).  A gain is one linear step at the current values, and
    a non-separable candidate is not ranked.  On COD 4001054 both FCJ ratios
    were non-separable at predicted gains of 15 and 19, and the tied pair then
    took 182 off χ² and moved two cell edges by 0.02 Å.  So the sentence names
    the largest gain below the floor, unless each is rounding (the first by
    :func:`_by_gain`, so the name is the list's), and the tail counts what was not ranked.
    """
    tail = (f"{n_evaluated} candidate(s) evaluated, {n_non_separable} "
            f"non-separable from the free set, {n_skipped} without leverage"
            + (f", {n_bound_limited} held back by a bound"
               if n_bound_limited else "")
            + (f", {n_cut} lower group(s) past top_n" if n_cut else "")
            + f"; noise floor {floor:.4g}")
    if not groups and n_admitted_below:
        # ln N_eff under the floor's 9 (uncorrelated residuals, up to about
        # 8100 points) or χ²_red under 1: ΔBIC admits what the floor does not
        return ("no separable held parameter's predicted gain clears the noise "
                f"floor, and {n_admitted_below} candidate(s) below it have a "
                f"positive ΔBIC ({tail})")
    if not groups:
        below = ("" if largest_below is None else
                 f"; the largest below it is Δχ² {largest_below.gain:.3g} for "
                 f"{largest_below.path}")
        return ("no separable held parameter's predicted gain clears the noise "
                f"floor{below} ({tail})")
    top = groups[0]
    dbic = top.delta_bic
    said = ("ΔBIC undefined, since the predicted χ² is not positive"
            if dbic is None else f"ΔBIC {dbic:+.1f}")
    optics = any(pc.path == KNOWN_FROM_THE_OPTICS for pc in top.members)
    share = top.gain / chi2 if chi2 > 0.0 else 0.0
    gain = (f"Δχ² {top.gain:.3g} "
            f"({'under 1%' if share < 0.01 else f'{share:.0%}'} of χ²)")
    if top.resolved:
        verb = ("free {} next" if dbic is not None and dbic > 0.0 and not optics
                else "{} leads")
        head = (verb.format(top.members[0].path)
                + f": predicted {gain}, {said}")
        if top.members[0].action_kind:
            head += f" (Layer 2 agrees: {top.members[0].action_kind})"
    else:
        paths = ", ".join(pc.path for pc in top.members)
        head = (f"the data cannot separate {paths}: joint predicted "
                f"{gain}, {said} — free one, "
                "not on this evidence alone")
    if dbic is not None and dbic <= 0.0:
        head += (f"; ΔBIC refuses it — the predicted gain does not pay for "
                 f"{len(top.members)} parameter(s) at "
                 + (f"N={n_rows}" if n_eff is None else
                    f"N_eff={n_eff:.0f} ({n_rows} rows over the squared "
                    f"esd inflation)"))
    if optics:
        head += (f"; {KNOWN_FROM_THE_OPTICS} is known from the beam optics, and a "
                 "wrong Biso, absorption or surface roughness looks the same: set "
                 "it from the optics, fix it with set_vary(path, False), and ask "
                 "again")
    return f"{head} ({tail})"
