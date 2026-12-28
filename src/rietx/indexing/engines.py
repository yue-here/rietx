"""What every search engine shares: the registry, the option surface, the
budget, the crash guard, and the shape of an answer.

Three engines search for a cell (WP-1021 dichotomy, WP-1022 trial and error,
WP-1023 Monte Carlo) and their **agreement** is the confidence WP-1024 reports —
the same device as ``sequential.py``'s ``direction="both"`` and the cross-backend
Jacobian matrix.  That only works if they are genuinely independent *searches*
that answer in one vocabulary, so everything shared but non-searching lives here:

* :class:`SearchSpec` — one option object, so a caller sets ``max_volume`` once
  and every engine means the same thing by it;
* :class:`EngineCandidate` / :class:`EngineResult` — the answer shape, carrying
  the ``CandidateFit`` (hence ``cov_af``, hence WP-1020's χ² dedup) rather than
  only the schema object, because consensus needs the covariance;
* :func:`register_engine` / :func:`engine_names` — the **live registry**
  WP-1024's agent schema quotes, so a fourth engine cannot be absent from the
  exported tool definition (the WP-0602 meta-test pattern);
* :class:`Budget` and ``search_complete`` — an engine that ran out of time must
  say so per system, because *silence is only evidence when the search finished*;
* :func:`reflection_ceiling_ok` — the crash guard.

**The crash guard is not a quality guard, and it is the most load-bearing
function here.**  Measured in this repo's own prior art (tag ``guillemot-study``,
``audit_tools.py`` check B): a runaway cell on a 1.7 wt % phase made the
reflection generator ask for **1.6 PiB**.  ``generate_reflections`` enumerates a
box ``hmax = floor(a/d_min) + 1`` per axis, so the count goes as the volume, and a
search that *proposes* cells — all three of these do — will eventually propose one
big enough to exhaust memory.  Every path that reaches ``generate_reflections``
from a trial cell goes through :func:`reflection_ceiling_ok` first.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from numbers import Integral
from typing import NamedTuple

import numpy as np

from .._nearmiss import check_choice
from ..schemas.common import Diagnostic
from ..schemas.indexing import (
    METRIC_DOF,
    PEAK_UNDRIVEN_FLAGS,
    SHIFT_TEMPLATES,
    TRUSTED_SHIFT_SOURCES,
    CellCandidate,
    PeakList,
)
from .fom import MATCH_SIGMA, fom_panel, lattice_group, match_lines
from .qspace import CandidateFit, design_matrix, metric_basis, refine_candidate, trial_hkl

#: Systems in decreasing lattice-point-group order — the order every engine
#: searches in.  Highest symmetry first is not a preference, it is a cost
#: statement: the metric has 1 degree of freedom in cubic and 6 in triclinic, so
#: a cubic answer costs seconds while a triclinic search costs minutes, and a
#: caller who gets the cubic answer first can stop.
SYSTEM_ORDER: tuple[str, ...] = ("cubic", "hexagonal", "trigonal", "tetragonal",
                                 "orthorhombic", "monoclinic", "triclinic")

#: Bravais centrings a search tries by default in each system, in the
#: conventional setting.  A search
#: over metrics alone would miss every centred lattice whose *primitive* cell is
#: not in the same system — a body-centred cubic lattice has a rhombohedral
#: primitive cell, so a cubic-subspace search that assumed P would never see it.
#: Centring costs nothing to carry: it is a filter on the trial hkl set, and a
#: filtered set is *harder* to satisfy, so it prunes rather than adds work.
CENTRINGS: dict[str, tuple[str, ...]] = {
    "cubic": ("P", "I", "F"),
    "hexagonal": ("P",),
    "trigonal": ("P", "R"),
    "tetragonal": ("P", "I"),
    "orthorhombic": ("P", "C", "I", "F"),
    "monoclinic": ("P", "C"),
    "triclinic": ("P",),
}

#: Bravais centrings a caller may ask for: :data:`CENTRINGS`, monoclinic A and
#: I, and orthorhombic A and B (Mike, 2026-12-25, PR #2616).  Each of these
#: lattices is a C lattice on other axes, so the default search finds it as C.
#: Asked for, A and B are answered in C, and I in I unless C is asked for too
#: (:meth:`SearchSpec.searched_as`, #2635).
ASKABLE_CENTRINGS: dict[str, tuple[str, ...]] = {
    **CENTRINGS, "orthorhombic": (*CENTRINGS["orthorhombic"], "A", "B"),
    "monoclinic": (*CENTRINGS["monoclinic"], "A", "I")}


def check_time_budget(name: str, seconds: float) -> None:
    """Refuse a time budget that is not a time above 0, before any search.

    0 used to run a search with no limit, which is not what a caller who types
    it can be sure of (#1059, 2026-12-26).  :class:`SearchSpec` and
    ``SearchSpecSpec`` both ask here.
    """
    if not seconds > 0.0:
        raise ValueError(f"{name}={seconds} is not a time in seconds: give one "
                         "above 0. For a run with no whole-run limit pass "
                         "preset='full', which leaves budget_seconds as the "
                         "limit of each engine on each system")


def check_search_words(*, systems: Iterable[str] | None = None,
                       centrings: Mapping[str, Iterable[str]] | None = None,
                       shift_template: str | None = None) -> None:
    """Refuse a word of a search that names nothing, before any search (WP-2421).

    A misspelt system matched no system, so the search looked in none of them
    and reported that it found no cell.  :class:`SearchSpec` and its stored
    mirror ``SearchSpecSpec`` both ask here.
    """
    if isinstance(systems, str):
        # a bare name would be read letter by letter
        raise ValueError(f"systems takes a list of names, as in "
                         f"systems=[{systems!r}]; got the string {systems!r}")
    for name in systems or ():
        check_choice("systems", name, SYSTEM_ORDER)
    for system, letters in (centrings or {}).items():
        check_choice("centrings", system, SYSTEM_ORDER)
        if not letters:
            raise ValueError(
                f"empty centring list for {system!r} — a system with no "
                "centrings would be silently skipped; omit the key to "
                "keep its default set, or drop the system from `systems`")
        for letter in letters:
            check_choice(f"centrings[{system!r}]", letter,
                         ASKABLE_CENTRINGS[system])
    if shift_template is not None:
        check_choice("shift_template", shift_template, SHIFT_TEMPLATES)


#: Predicted reflections above which a trial cell is refused rather than
#: enumerated.  Two million integer triples is ~48 MB of hkl plus the d-spacing
#: pass — large enough that no legitimate cell in a bounded search reaches it
#: (SRM 660c to 90° 2θ predicts 24) and small enough to be an instant, survivable
#: refusal.  See the module docstring for the 1.6 PiB that motivated it.
MAX_PREDICTED_REFLECTIONS = 2_000_000
#: Relative agreement in reduced-cell volume below which two candidates are worth
#: comparing properly.  A gate, not a test: two lattices whose volumes differ by
#: more than this cannot pass the χ² metric equality, so the gate only skips
#: comparisons whose answer is already known — which is what keeps a dedup pass
#: over thousands of raw candidates from being O(N²) pinv solves.
DEDUP_VOLUME_RTOL = 0.01
#: The first stack of a candidate's χ² tests, each later one four times the
#: last (WP-1519).  A stack answers past the first match, so this bounds the
#: waste when a match comes early, while a run of misses costs a few solves.
#: It moves the clock, never a verdict.
DEDUP_STACK_FIRST = 16

#: Default shortest principal d-spacing (Å) a search will consider.  A bound on
#: *d(100)*, not on *a*: for an oblique cell d(100) = a·sin β < a, so this is
#: slightly the stronger statement, and it is the one the Q-space box actually
#: constrains (A = 1/d(100)²).
DEFAULT_MIN_D_AXIS = 2.0
#: Default longest principal d-spacing (Å).  25 Å covers small-molecule organics
#: (the bethanechol benchmark's longest axis is 15.9 Å); a caller with a protein
#: or a layered phase raises it and pays for it in search volume.
DEFAULT_MAX_D_AXIS = 25.0
#: Smallest unit-cell volume (Å³) a search will report.  It keeps the metric
#: cone's tiny numerical artefacts out of a default search, and it is not a
#: physical bound: the primitive cells of fcc Cu and bcc Fe hold one atom in
#: about 11.8 Å³.  A caller looking for such a cell lowers ``min_volume``, and
#: the ``volume_too_small`` caveat then caps it at medium (Yue's ruling of
#: 2026-12-03, WP-2249).
DEFAULT_MIN_VOLUME = 15.0
#: Observed lines a search is *driven* by — **the strongest N**, in Q order once
#: chosen (:func:`search_line_order`, which is where the ranking rule and its
#: measured grounds live).  Scoring afterwards uses **every** usable line, so a
#: candidate that explains these N and nothing else is ranked down rather than
#: hidden.
#:
#: **Enumerate liberally, sort conservatively** (Oishi-Tomiyasu 2014, *J. Appl.
#: Cryst.* **47**, 593, §3): a *false* line costs only computation — "the success
#: rate in obtaining the correct solution remains the same if Λ^obs is replaced
#: with Λ^obs ∪ {q^obs}" — while a *missing* line costs success, and the figures
#: of merit, unlike the enumeration, are "severely affected" by both.
#:
#: **That asymmetry is asserted there, not proved, and the difference is worth
#: keeping** (WP-1039 read the paper rather than the summary of it): §3 is running
#: prose with no proposition or proof, the statement is made for a *single* added
#: element, and the superset argument that would justify it is never written down.
#: Conograph's own numbers are likewise softer than they are usually quoted —
#: ``N_peak`` is **AUTO** with 48 an *upper threshold* (Table 1), the enumeration
#: cost ∝ N_zone² ∝ N_peak⁴ is hedged twice and defers to supporting information
#: absent from our corpus, and the celebrated 18-250× zone-sorting speedup is
#: 1/rate² computed from measured *selection rates* under that assumed cost model,
#: never a timed A/B.  Read as this package's own rule would have it: a cost model
#: reasoned from an algorithm's structure is not a profile.
#:
#: Twenty, then, is measured here rather than deferred to (WP-1039).  Swept over
#: the known-cell corpus, raising N bought **nothing** at any price — every
#: dataset that indexes at 20 indexes at 20 — and on ``11BM_NAC.fxye``, the
#: pattern that motivated the whole question, N = 48 still spends 16 of its 48
#: lines on background components.  What fixed NAC was the *rank*, not the count.
#: Note also that the split here is not Conograph's shape: it enumerates on ≤ 48
#: and *sorts* on 20-30, where this package searches on these N and scores on
#: **every** usable line, which is the more conservative half of the two.
DEFAULT_SEARCH_LINES = 20
#: Multiple of ``n_search_lines`` forming the low-Q pool the strongest N are drawn
#: from (:func:`search_line_order`).  **A cost bound, and the reason it exists is
#: measured** (WP-1039): ranking by intensity over the *whole* list lets the driven
#: set reach the pattern's high-angle end — on the qarr corundum list, 25.5-150.1°
#: where the low-Q rule gives 5.2-76.8° — and dichotomy sizes its recursion trial
#: set by the driven lines' largest Q, so every box test then carries a far larger
#: set.  Measured on that pattern's trigonal search: 72 s unbounded against 26 s at
#: this bound and 6 s for the old low-Q-only rule, all three ranking the certified
#: cell first.
#:
#: **Two is the smallest pool that gives the rank any freedom at all** — at one the
#: selection *is* the lowest N and intensity cannot act — which is the argument for
#: it, rather than a tuned optimum.  It is also enough to preserve what the rule was
#: for: a list of 2N lines or fewer (SRM 660c's 30) is selected exactly as the
#: unbounded rule would select it, which is why the caveat that rule cleared stays
#: cleared.
#:
#: **What it costs is a little selection quality, and that is the honest trade.**
#: NAC goes from 20 of 20 unbounded to 18, corundum 19 to 17, zircon 18 to 17 — all
#: still far above the 6 of 20 the low-Q rule gives NAC, and every acceptance row
#: passes either way.  What it buys is the whole indexing acceptance file at
#: **~12 min against ~25** (against ~6 before this WP): the rule is a correctness
#: change that is not free, and half its price was avoidable.
SEARCH_POOL_MULTIPLE = 2
#: Lines a search may leave unindexed and still accept a cell, on the default
#: first pass (``SearchSpec.n_unindexed=None``) and on a list with no anchor.
#: DICVOL06's own reported gain: without a tolerance one impurity line prunes
#: the true box and the engine returns nothing, confidently.  **Raising the
#: count manufactures cells** — every extra tolerated line is one more
#: coincidence a wrong metric is allowed to have — so 2 is a default and 4 is a
#: statement about the specimen.  When the first pass ends with no lattice two
#: engines agree on, the run is searched again under :data:`INLIERS`.
DEFAULT_N_UNINDEXED = 2
#: ``SearchSpec.n_unindexed`` value that accepts by inlier count
#: (:data:`INLIER_FRACTION`): what a default run retries under, and what a
#: caller may declare to search that way from the start.
INLIERS = "inliers"
#: **The inlier rule counts inliers, it does not cap outliers** (RANSAC's
#: acceptance, Fischler & Bolles 1981, *Commun. ACM* 24, 381,
#: doi:10.1145/358669.358692).  Under :data:`INLIERS` a cell is accepted when it
#: indexes at least ``max(n_dof + INLIER_DOF_MARGIN, ⌈INLIER_FRACTION · N⌉)`` of
#: the N lines the search is driven by, *and* the :data:`ANCHOR_LINES` strongest
#: of them; how many it leaves is an **output** (``CellCandidate.
#: n_search_unindexed``, ``unindexed_two_theta``) under every rule.
#:
#: Why a fraction and not the old absolute 2: an exhaustive search over a list
#: carrying more off-lattice lines than the cap *completes* and says "no cell".
#: Measured on a synthetic Si pattern (λ 0.8257 Å, 12.1–60°) with twelve planted
#: lines at 1–5 % of the strongest, 53 usable: a cubic search at a cap of 2 or 3
#: returns no candidate within 1 % of the truth (rank 1 is a 15.6 or 7.7 Å P
#: cell indexing 44–53 of 53); at 8 of 20 driven lines the truth is rank 1, found
#: by two engines.  0.6 is that measurement's 12 of 20 (0.7 and 0.75 lose the
#: truth there again, and 8 anchors put a planted line among them); Le Bail
#: (2004, *Powder Diffr.* 19, 249)'s "under 35 % impurity lines by number the
#: correct cell is generally first" is the published bound it sits inside.
#:
#: **Why a retry and not the default for every run**: it changes the pool the
#: panel's Borda count ranks, and that ranking is not independent of the pool.
#: On SRM 660c LaB6 as picked (four systems), the inlier rule's anchors take
#: the merged pool from 171 lattices to 129 and the certified cubic cell from
#: rank 1 to rank 3, behind a 0.13 %-distorted tetragonal description and its
#: isospectral half cell, although it beats both on five of the seven members.
#: A run whose first pass found a lattice two engines agree on is therefore
#: left exactly as it was.
INLIER_FRACTION = 0.6
#: Fraction of the strongest usable line's intensity below which a line is set
#: aside for the **weak-line retry** (WP-2078; ruled by the maintainer
#: 2026-11-13 as a retry, never a floor applied before every search).  When the
#: full list, inlier retry included, ends with no lattice two engines agree on,
#: the search runs once more on the lines at or above this fraction and is
#: scored on those lines alone.  The value is the round robin's: Bergmann, Le
#: Bail, Shirley & Zlokazov (2004, *Z. Kristallogr.* 219, 783) gave every
#: program the raw list and the I ≥ 5 % Imax list, and treated removing weak
#: peaks as a second attempt after the raw list failed.  Measured on the
#: molybdenum fixture with a trace of its oxide (``tests/_synthetic_weak_lines``,
#: 38 usable lines, 29 the oxide's): the truth is absent from the full list's
#: ranking and first at 0.5, 1, 2 and 5 %.  On the 23 runs of WP-2078's 19
#: lists the trigger fires on no run whose truth ranked first.  A position-only
#: list (one intensity everywhere) loses no line, so it is never retried.
WEAK_LINE_RETRY_FLOOR = 0.05
#: Inliers beyond the metric's own degrees of freedom: a cell with n_dof free
#: A..F parameters fits any n_dof lines exactly, so the count only means
#: something past them, and four spare lines is the minimal-subset-plus-
#: verification margin RANSAC's acceptance needs.  Binds only on short lists
#: (N < 17 for triclinic); at N = 20 the fraction decides for every system.
INLIER_DOF_MARGIN = 4
#: Strongest driven lines every accepted cell must index.  **What stops a
#: fraction from manufacturing cells**: an oversized cell explains impurity lines
#: by having a reflection everywhere, but a cell that misses one of the
#: pattern's strongest lines is not the pattern's cell whatever it covers
#: elsewhere.  Ties in intensity fall back to Q order, the rule
#: :func:`search_line_order` follows; a list whose driven lines all carry one
#: intensity (a position-only list) has no anchor, and therefore keeps the
#: absolute :data:`DEFAULT_N_UNINDEXED` (:meth:`SearchSpec.miss_budget`).  The
#: anchor is also a sound prune for the exhaustive engine — a box none of whose
#: reflections can reach an anchor line has no sub-box that can.
ANCHOR_LINES = 5
#: Fewest lines a search is driven by before a line carrying one of
#: :data:`~rietx.schemas.indexing.PEAK_UNDRIVEN_FLAGS` is taken back, strongest
#: first (:func:`search_line_order`): six is the triclinic metric's parameter
#: count, so a shorter driven set cannot determine every lattice a search may be
#: asked for.  A floor, not an optimum; below it a flagged line is still a line.
DRIVEN_MIN_LINES = 6
#: Systematic 2θ allowance (degrees) added in quadrature to every line's fitted σ
#: when **no shift has been measured** — which is the normal state at index time,
#: because a shift is only identifiable against a reference and there is no cell
#: yet (``quality.py``).
#:
#: **Why it exists is measured; its value is a policy, and the gap between the two
#: is recorded rather than hidden.**  Fitted per-line σ on the bundled qarr corundum
#: pattern has a median of 0.0056° 2θ, while the pattern's lines sit a median
#: **0.060°** from the certified cell's positions — a cos θ specimen displacement of
#: −0.065°, i.e. an **11σ** systematic.  At σ_eff = fitted σ the certified cell
#: therefore indexes *zero* lines and both engines return nothing, measured on a
#: pattern whose answer is known.  That is the whole reason a global "position
#: tolerance" of ~0.03° 2θ is the literature's default, and 0.05 is that number with
#: margin.
#:
#: **Widening it was never what that pattern needed, and the correction matters
#: more than the constant.**  WP-1023 measured that at 0.05 the trial-and-error
#: engine still found nothing and dichotomy ranked a wrong 618 Å³ cell first, and
#: that at 0.08 trial-and-error recovered a = 4.7659 Å against the certified
#: 4.7593 (+1400 ppm, the shift absorbed into the cell).  Those numbers stand.
#: The *attribution* did not: WP-1026 found the obstruction was the **peak list**,
#: not the tolerance.  ``pick_peaks`` was reporting one phantom line per strong
#: peak — a re-seeded component ~1 FWHM below it at ~10 % of its area, bought by a
#: ΔBIC gate judging a profile the group model cannot fit — so 19 % of the lines
#: offered to the search were not lines at all.  With those flagged
#: ``not_separable`` (:data:`~rietx.schemas.indexing.PEAK_REFUTED_SIGMA`) **both
#: engines index the certified pattern and rank it first**, at this allowance and
#: without widening it.  The lesson is worth more than either number: a search
#: that finds nothing indicts its input before its tolerance.
#:
#: What the allowance is still for is unchanged, and so is what it cannot do: it
#: opens the window wide enough for a systematic to fit through, and a cell found
#: inside a widened window has absorbed it.  Fixing that is
#: :func:`refine_with_shift`, *after* a candidate survives — a shift is only
#: identifiable against reference positions and a candidate cell is what supplies
#: them.  Every result records which allowance it used and says so with
#: ``INDEX_SHIFT_ALLOWANCE``.
DEFAULT_UNKNOWN_SHIFT_DEG = 0.05
#: **When the pair screen declines on a picked list, the allowance is the list's
#: own resolution, capped at** :data:`DEFAULT_UNKNOWN_SHIFT_DEG` (indexing C6).
#: The median of the usable lines' fitted FWHM, times this multiple.  It was
#: their lower quartile until #1059's answer of 2026-12-26: 11-BM NAC and seven
#: simulated synchrotron lists keep their rank under the median, which is one
#: number fewer.  A list where more than half the lines are the picker's broad
#: unresolved ones would open too wide a window, up to the cap.  The cap keeps every lab pattern where it was
#: (FWHM ≥ 0.05°) and stays below the windows measured to manufacture cells
#: (SRM 660c returns a cell 293 000 ppm off at ``high`` at 0.060°; corundum
#: loses its lattice at 0.0767°); the change acts on high-resolution data, where
#: a 0.05° allowance is two to six FWHM.
#:
#: Measured on the synthetic Si twin of F2's T5 arms (λ 0.8257 Å, FWHM 0.021°,
#: the pair screen declining on every arm: two agreeing pairs of the three Dong
#: (1999) needs), with the inlier acceptance in place: at 1 FWHM the truth is
#: rank 1, found by all three engines, with no shift, a +0.03° zero, a 100 µm
#: displacement (−0.052° at low angle) and both; the 0.05° allowance's −228 ppm
#: bias on the unshifted truth falls to −7 ppm, and the √2·a₀ cI cell it graded
#: ``medium`` drops out of ``medium``.  At 0.5 FWHM the displaced truth keeps
#: one finder of three.  **It needs the inlier rule**: under the absolute count of
#: two the same 1-FWHM window refuses the unshifted truth, because the 0.05°
#: window had been absorbing the picker's over-resolved side components into
#: true lines.  Not a measurement of the shift — the shift is still unmeasured,
#: so ``INDEX_SHIFT_ALLOWANCE`` still fires and still caps the grade.
WIDTH_ALLOWANCE_FWHM = 1.0
#: Wall-clock seconds a single system may consume before the engine gives up on
#: it and reports ``search_complete[system] = False``.
DEFAULT_BUDGET_SECONDS = 30.0
#: Candidates the **reported** list holds — the cap
#: :func:`~rietx.indexing.consensus.consensus` applies to the merged, ranked
#: answer, and the bound :func:`estimate_ceiling` prices validation by
#: (:func:`~rietx.indexing.consensus.checked_indices` never exceeds it).
#:
#: **It used to be applied one layer down as well, and there it was a ranking**
#: (WP-1046).  Each (engine × system) unit ran the panel and Borda over its own
#: harvest and truncated *there*, before consensus ever saw the candidates —
#: and Borda is a rank-sum over the pool being ranked, so a unit's ordering is a
#: function of what else that unit happened to find.  Measured on bethanechol
#: set F in the paper's manual mode: the published lattice is found by both
#: ``svd`` and ``trial_error``, the consensus panel ranks it **3rd** — and at
#: this constant it was **absent from the result entirely**, because a longer
#: search enlarged each unit's pool until the truth fell below twelfth in both
#: of them.  The score was therefore non-monotonic in the search budget: rank 1
#: at 5 s and 15 s, gone at 30 s and 60 s, repeats agreeing exactly.  What a
#: unit hands to the merge is :data:`ENGINE_POOL_MULTIPLE` times this now, and
#: this number caps only the layer whose ordering the design says is
#: authoritative.
DEFAULT_MAX_CANDIDATES = 12
#: How much larger a unit's hand-off pool is than the reported cap.
#:
#: The two numbers are separate because they buy different things.  The pool
#: bounds the **panel cost** — ``rank_candidates`` scores
#: ``shortlist × pool`` candidates, ~1 ms each — while the reported cap bounds
#: the **validated** list, where a Le Bail fit is 0.6-8.5 s apiece.  Measured on
#: set F (WP-1026's sweep): a pool of 200 cost 91.6 s against 90.7 s at 12, so
#: the pool is nearly free and the cap is not, which is exactly why one number
#: could not serve both.  Five because it is the multiple that makes the default
#: pool the **measured** 60: that is the value WP-1026's sweep raised the cap to,
#: and at it the set-F truth returns, ranked 3rd of the merged list.  Smaller
#: multiples were not measured, so this is a value with evidence rather than a
#: minimum with none.  A caller who raises ``max_candidates`` raises the pool
#: with it, so there is still one knob.
ENGINE_POOL_MULTIPLE = 5
#: Engines that must stand behind a lattice for it to count as corroborated —
#: :func:`~rietx.indexing.consensus.grade`'s own floor, and since WP-1046 also
#: the boundary :func:`rank_candidates` sorts on.  One constant, two readers, so
#: "the reported order mirrors the gate" is structural rather than a
#: coincidence that could drift.
MIN_AGREEMENT = 2
#: ``found_by`` entry for a checked analogue prior (WP-1045).  It lives here
#: rather than in ``priors`` because :func:`agreement` — the ranking's first key
#: — has to know which finders are *engines*, and ``priors`` imports this module.
#: This is the one public spelling; the ``priors.PRIOR_FINDER`` re-export was
#: deleted pre-freeze (WP-1003).
PRIOR_FINDER = "prior"


@dataclass(frozen=True)
class SearchSpec:
    """Everything a search needs that is not the peak list itself.

    One object rather than a dozen keyword arguments per engine, because the
    three engines must mean the *same* thing by ``max_volume`` and
    ``n_unindexed`` for their agreement to be evidence of anything.

    ``max_volume`` is a **per-system** dict when it comes from
    :func:`~rietx.indexing.quality.assess_peak_list` (Smith's envelope differs
    by up to 96× across systems), a float when a caller declares one, and ``None``
    to take the envelope from the data-quality report.
    """

    systems: tuple[str, ...] = SYSTEM_ORDER
    centrings: dict[str, tuple[str, ...]] | None = None
    min_d_axis: float = DEFAULT_MIN_D_AXIS
    max_d_axis: float = DEFAULT_MAX_D_AXIS
    min_volume: float = DEFAULT_MIN_VOLUME
    max_volume: float | dict[str, float] | None = None
    #: ``None`` (the default): :data:`DEFAULT_N_UNINDEXED` driven lines may go
    #: unindexed, and a run that ends with no lattice two engines agree on is
    #: searched again under :data:`INLIERS`; ``"inliers"``: the inlier rule
    #: from the start; an int: that absolute count, the pre-1.9 rule
    n_unindexed: int | str | None = None
    n_search_lines: int = DEFAULT_SEARCH_LINES
    k_sigma: float = MATCH_SIGMA
    #: systematic 2θ **allowance** the matching window must span (°), the
    #: quantity :class:`~rietx.schemas.indexing.ShiftScreen` calls
    #: ``allowance_deg`` — **never** its ``sigma_sys_deg``, the residual scatter
    #: the winning template leaves.  This field was named ``sigma_sys_deg`` too
    #: until WP-1045, and the collision made the obvious calibration protocol
    #: (measure the screen on a standard, declare its number here) fail
    #: *silently*: matching happens against **uncorrected** positions, so
    #: declaring the 4.3×-smaller scatter finds nothing at all (SRM 660c,
    #: 0.0078° vs 0.037° — the story in :func:`effective_shift_allowance`).
    shift_allowance_deg: float = 0.0
    shift_template: str | None = None
    budget_seconds: float = DEFAULT_BUDGET_SECONDS
    #: whole-run wall-clock ceiling (WP-1037), or ``None`` to let the preset
    #: decide — since WP-1042 ``index_pattern`` fills the ``quick`` default's
    #: ceiling in when this is ``None`` (``preset="full"`` declines one).
    #: ``budget_seconds`` is **per (engine × system)** — an unbounded run is
    #: 3 × 7 × 30 s of search before the probe and the validation fits, and
    #: nothing used to state that.  Under this ceiling a unit runs at most
    #: :func:`unit_share_seconds`, the search's time over the engines (#1374).
    #: This is the bound a caller actually means: ``index_pattern`` wraps it in
    #: a :class:`Deadline` that every existing
    #: cooperative check reads, the run returns a complete
    #: :class:`~rietx.schemas.indexing.IndexingResult` over whatever was
    #: reached, and ``INDEX_BUDGET_EXHAUSTED`` names what was not.
    total_budget_seconds: float | None = None
    max_candidates: int = DEFAULT_MAX_CANDIDATES
    #: seeded RNG for the stochastic engine; recorded in every result so a run
    #: is reproducible from what it reports
    seed: int = 0
    #: analogue priors (WP-1045, ``indexing/priors.py``): cells and space-group
    #: symbols an isostructural compound suggests.  A prior *steers* — its
    #: system jumps the queue, its metric seeds ``search_svd``'s starting
    #: basin, and the cell itself is checked against the peak list, entering
    #: consensus as finder ``"prior"`` — and never *gates*: no system dropped,
    #: no range changed, prior-only candidates appended after the ranked list
    #: so a wrong prior costs time, never truth.  ``INDEX_PRIOR_USED`` records
    #: what was supplied and what it changed.
    prior_cells: tuple[tuple[float, float, float, float, float, float], ...] = ()
    prior_spacegroups: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        n = self.n_unindexed
        if isinstance(n, str) and n != INLIERS:
            raise ValueError(f"n_unindexed={n!r}: an int, {INLIERS!r} or None")
        if isinstance(n, int) and not isinstance(n, bool) and n < 0:
            raise ValueError(f"n_unindexed={n} is negative")
        for name in ("budget_seconds", "total_budget_seconds"):
            v = getattr(self, name)
            if v is not None:
                check_time_budget(name, v)
        check_search_words(systems=self.systems, centrings=self.centrings,
                           shift_template=self.shift_template)

    @classmethod
    def from_formula(cls, formula: str, *,
                     z: int | tuple[int, int] | None = None,
                     temperature: float = 298.0, **fields) -> SearchSpec:
        """A spec whose volume ceiling comes from the chemical formula
        (WP-1510; a ceiling only since WP-2030).

        One formula unit's volume is Hofmann's (2002) sum of average atomic
        volumes at ``temperature`` in K
        (:func:`~rietx.crystallography.atomic_volume.formula_unit_volume`).
        ``max_volume`` is ``z`` formula units times the upper ratio bound,
        1.25 (:data:`~rietx.crystallography.atomic_volume.VOLUME_RATIO_BOUNDS`).
        Hofmann's 0.8-1.25 band is where he starts calling a structure
        unusual, not an error bound he measured: about 1 % of his 182 239 CSD
        structures lie past 25 % either way (1746), and the typical scatter is
        about 4 % (Fig. 1).  The window has no floor, for any formula.  An
        ionic or mainly inorganic cell comes out smaller than the estimate
        (his § 3 (iii)): every inorganic cell measured lies at 0.38-0.87 of it,
        and nine of the 16 below 0.57, so a floor would exclude the truth.  A
        ceiling only tolerates that direction.  What it does not hold is a
        cell larger than its formula: a framework whose formula leaves out
        what fills its pores (HKUST-1 reads 2.28).

        ``z`` counts formula units in the conventional cell: an integer, a
        ``(min, max)`` pair, or ``None``.  Only the largest ``z`` sets the
        ceiling: **a pair's minimum is checked and then ignored**, so
        ``z=(4, 8)`` and ``z=(1, 8)`` give the same spec, and nothing here
        raises a floor from it (1.10.0's window did).  **With ``z=None`` the
        window narrows nothing:** ``min_volume`` stays
        :data:`DEFAULT_MIN_VOLUME` and ``max_volume`` is left to the
        data-quality envelope, because a formula says nothing about how many
        units the cell holds.  Every other field passes through ``fields``,
        ``min_volume`` included, for a caller who declares a floor of their own.

        Narrowing the search is the caller's own act, so ``index_pattern``
        never builds this window from its ``formula=`` argument, which only
        records the formula units each cell holds
        (:attr:`~rietx.schemas.indexing.CellCandidate.formula_units`).
        """
        from ..crystallography.atomic_volume import (
            VOLUME_RATIO_BOUNDS,
            formula_unit_volume,
        )

        if "max_volume" in fields:
            raise ValueError("from_formula sets max_volume from the formula; "
                             "build SearchSpec directly to declare it")
        if z is None:
            z_min, z_max = 1, None
        elif isinstance(z, (tuple, list)):
            z_min, z_max = z
        else:
            z_min = z_max = z
        whole = all(float(v).is_integer() for v in (z_min, z_max)
                    if v is not None)
        if not whole or z_min < 1 or (z_max is not None and z_max < z_min):
            raise ValueError(f"z must be a whole number of formula units, at "
                             f"least 1, with min <= max; got {z!r}")
        v_fu, _ = formula_unit_volume(formula, temperature)
        v_max = None if z_max is None else z_max * v_fu * VOLUME_RATIO_BOUNDS[1]
        floor = fields.get("min_volume", DEFAULT_MIN_VOLUME)
        if floor is None:
            raise ValueError("min_volume must be a number of Å³, not None; "
                             "leave it out for the default floor")
        if v_max is not None and v_max < floor:
            # the floor binds above the formula's ceiling: an empty window would
            # search nothing and report silence
            raise ValueError(f"{formula!r} with z={z!r} allows at most "
                             f"{v_max:.1f} Å³, below the {floor:g} Å³ floor")
        return cls(max_volume=v_max, **fields)

    def engine_pool(self) -> int:
        """Candidates one (engine × system) unit hands to the merge.

        :data:`ENGINE_POOL_MULTIPLE` × :attr:`max_candidates`, and the one
        authority for it — every engine asks this rather than reading the
        reported cap, so "what a unit may keep" and "what the answer reports"
        cannot drift apart again (WP-1046).
        """
        return max(int(self.max_candidates), 1) * ENGINE_POOL_MULTIPLE

    def centrings_for(self, system: str) -> tuple[str, ...]:
        if self.centrings is not None and system in self.centrings:
            return self.centrings[system]
        return CENTRINGS.get(system, ("P",))

    def search_centrings(self, system: str) -> tuple[str, ...]:
        """The letters an engine searches for :meth:`centrings_for`'s.

        A lattice is reported in its conventional setting, where an A or B one
        is C (``reduce.conventional_centring``).  All three letters therefore
        ask for the same lattices, and an engine searches them once, as C.
        Searched as A, the dichotomy's axis-swap prune lost those whose every
        A description lay in the half it drops (#2635).  Monoclinic I names
        those lattices too.  Asked for with C it is searched as C, so the axis
        range bounds the C axes; without C it is searched and reported as I.
        """
        return tuple(dict.fromkeys(self.searched_as(system, letter)
                                   for letter in self.centrings_for(system)))

    def searched_as(self, system: str, letter: str) -> str:
        """The letter an engine searches for one of :meth:`centrings_for`'s."""
        from .reduce import conventional_centring
        return conventional_centring(system, letter, c_asked=self.asks_c(system))

    def asks_c(self, system: str) -> bool:
        """Is C among the letters searched, under any letter reported as C?"""
        from .reduce import conventional_centring
        return any(conventional_centring(system, letter) == "C"
                   for letter in self.centrings_for(system))

    @property
    def inliers(self) -> bool:
        """Is this search accepting by inlier count (:data:`INLIERS`)?"""
        return self.n_unindexed == INLIERS

    def miss_budget(self, n_search: int, system: str | None = None, *,
                    anchored: bool = True) -> int:
        """Driven lines a cell may leave unindexed — the one authority.

        A declared int verbatim; :data:`DEFAULT_N_UNINDEXED` for the default
        (``None``) and for a list with no anchor (``anchored=False``: its driven
        lines carry one intensity, see :func:`search_anchors`); else, under
        :data:`INLIERS`, what the inlier rule leaves: N minus
        ``max(n_dof + INLIER_DOF_MARGIN, ⌈INLIER_FRACTION·N⌉)``, never below
        zero.  ``system=None`` drops the n_dof term, which is the
        figure the FoM panel trims by (:func:`~rietx.indexing.fom.trimmed_mean`:
        a score must tolerate what the search tolerated, and the panel ranks
        candidates of every system against one another, so it takes the
        system-free count — equal to every system's at N ≥ 17).

        **No anchor, no fraction**, and both halves were measured on
        position-only lists, where every intensity is 1: a tetragonal list
        cropped below its long axis's lines gained a 20 × 2.7 Å cell the old
        rule refused (``test_a_dominant_row_is_raised_from_the_engines_own_
        experience``), and the exhaustive monoclinic search lost its pruning —
        ~85 s to past its 900 s budget.  The anchor is what makes the fraction
        safe, so a list that cannot have one keeps the absolute count.
        """
        if self.n_unindexed is None or not self.inliers:
            return (DEFAULT_N_UNINDEXED if self.n_unindexed is None
                    else int(self.n_unindexed))
        if not anchored:
            return DEFAULT_N_UNINDEXED
        n = max(int(n_search), 0)
        need = math.ceil(INLIER_FRACTION * n - 1e-9)
        if system is not None:
            need = max(need, METRIC_DOF.get(system, 6) + INLIER_DOF_MARGIN)
        # never below the count a default run tolerates: on a short list the
        # DOF term alone sets a budget of 0 or 1 (triclinic N = 10, monoclinic
        # N = 9), stricter than the rule the retry stands in for (#951)
        return max(n - min(need, n), DEFAULT_N_UNINDEXED)

    def volume_limit(self, system: str, fallback: float) -> float:
        if self.max_volume is None:
            return fallback
        if isinstance(self.max_volume, dict):
            return float(self.max_volume.get(system, fallback))
        return float(self.max_volume)


@dataclass
class EngineCandidate:
    """One cell an engine proposes, with the fit and the assignment behind it.

    Carries the :class:`~rietx.indexing.qspace.CandidateFit` rather than only
    the schema object because everything downstream needs what the schema drops:
    ``cov_af`` is what makes dedup a χ² test rather than a percentage
    (``reduce.same_lattice``), and the assignment is what a Pawley validation
    (WP-1024) starts from.
    """

    fit: CandidateFit
    system: str
    centring: str
    engine: str
    #: hkl assigned to the indexed lines, and which usable lines those were
    hkl: np.ndarray
    line_index: np.ndarray
    #: usable lines the engine was offered — the denominator of ``n_indexed``
    n_lines: int
    #: the FoM panel, filled by :func:`rank_candidates` (which is what ranks) so
    #: ``to_cell_candidate`` does not enumerate the same reflections twice
    fom: list = field(default_factory=list)
    #: hkl the engine *assumed* for its base lines, where it assumed any
    #: (WP-1022).  Kept because it is the evidence a dominant zone is reported
    #: from: a solution whose base indices sit at the table's edge is one the table
    #: nearly excluded.
    base_hkl: np.ndarray | None = None
    #: every engine that produced **this lattice**, filled by WP-1024's consensus
    #: merge from :func:`dedup_groups`.  Empty means "not merged yet", and
    #: :func:`to_cell_candidate` then reports ``[engine]`` — so a single-engine run
    #: needs no merge step and the field can never disagree with ``engine``.
    found_by: list[str] = field(default_factory=list)

    @property
    def n_indexed(self) -> int:
        return int(len(self.line_index))

    @property
    def cell(self) -> tuple[float, float, float, float, float, float]:
        return self.fit.cell

    @property
    def volume(self) -> float:
        return self.fit.volume


@dataclass
class EngineResult:
    """One engine's answer: candidates, what it covered, and what it did not.

    ``search_complete`` is the half that makes a *negative* result meaningful.
    An exhaustive engine that finishes a system and finds nothing has said
    something ("no cell of that symmetry and volume fits these lines"); the same
    engine stopped by its budget has said nothing at all, and the difference must
    survive into the report rather than being inferred from an empty list.
    """

    engine: str
    candidates: list[EngineCandidate] = field(default_factory=list)
    systems_searched: tuple[str, ...] = ()
    search_complete: dict[str, bool] = field(default_factory=dict)
    stats: dict[str, float] = field(default_factory=dict)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    #: how many leading ``candidates`` an earlier pass over the same systems
    #: returned: the inlier retry puts the first pass's list ahead of its own,
    #: and each pass ranked its own
    n_first_pass: int = 0

    @property
    def complete(self) -> bool:
        return all(self.search_complete.values())


# ----------------------------------------------------------------------
# Registry
# ----------------------------------------------------------------------
#: name → callable.  Populated by each engine module at import; read by
#: ``index_pattern`` and by ``capabilities()``, which must quote it **live**
#: so a new engine cannot be missing from what a client is told exists.
_REGISTRY: dict[str, Callable[..., EngineResult]] = {}
#: name → one line of what the engine is for, quoted into ``capabilities()``
#: and the CLI help.  Kept beside the callable so an engine cannot register
#: without saying what it does.
_DESCRIPTIONS: dict[str, str] = {}


def register_engine(name: str, fn: Callable[..., EngineResult], description: str,
                    ) -> Callable[..., EngineResult]:
    """Register a search engine under ``name`` (idempotent per name).

    The callable's contract is
    ``fn(peaks, *, spec, quality, cancel, progress) -> EngineResult`` —
    ``progress`` (WP-1037) is a :class:`Progress` the engine feeds one unit per
    system it searches, or ``None`` from a direct call.  An engine claims a
    system in ``systems_searched`` only when it *starts* it, so a run stopped
    by its token reports the un-entered systems as not reached rather than as
    zero-second searches.
    """
    if name in _REGISTRY and _REGISTRY[name] is not fn:
        raise ValueError(f"engine {name!r} is already registered")
    _REGISTRY[name] = fn
    _DESCRIPTIONS[name] = description
    return fn


def engine_names() -> tuple[str, ...]:
    """Registered engines, in registration order."""
    return tuple(_REGISTRY)


def engine_descriptions() -> dict[str, str]:
    return dict(_DESCRIPTIONS)


def get_engine(name: str) -> Callable[..., EngineResult]:
    if name not in _REGISTRY:
        raise ValueError(f"unknown indexing engine {name!r}; registered: "
                         f"{sorted(_REGISTRY)}")
    return _REGISTRY[name]


# ----------------------------------------------------------------------
# Budget
# ----------------------------------------------------------------------
class Budget:
    """A wall-clock deadline, read cooperatively between units of search work.

    Deliberately the same posture as ``optimize.cancel.CancelToken`` (which it
    also carries): nothing is interrupted, the loop is simply not asked for more.
    ``expired()`` is cheap enough to call per box.
    """

    __slots__ = ("seconds", "_start", "_cancel")

    def __init__(self, seconds: float, cancel=None) -> None:
        self.seconds = float(seconds)
        self._start = time.perf_counter()
        self._cancel = cancel

    # perf_counter, never monotonic: before Python 3.13, Windows' monotonic
    # clock ticks every 15.6 ms, so a budget read back at once had not begun
    # to run and every budget was rounded to that tick (WP-2385).
    def restart(self) -> "Budget":
        self._start = time.perf_counter()
        return self

    @property
    def elapsed(self) -> float:
        return time.perf_counter() - self._start

    def expired(self) -> bool:
        if self._cancel is not None and bool(self._cancel):
            return True
        return self.seconds > 0.0 and self.elapsed >= self.seconds


class Deadline(Budget):
    """The whole-run wall clock, shaped as a cancel token (WP-1037).

    A :class:`Budget` that also answers ``bool()`` and ``is_set()`` the way
    :class:`~rietx.optimize.cancel.CancelToken` does — which is the entire
    design: every cooperative check in the indexing package reads
    ``bool(cancel)``, every per-system ``Budget`` the engines construct takes
    that same object as its ``cancel``, and ``least_squares`` reads
    ``.is_set()`` — so a deadline passed *as the token* nests under all of them
    with no engine changes, and cancellation stays cooperative by construction
    (the deadline is read between units of work, never an interrupt).

    It composes with the caller's own token the way ``Budget`` always has:
    ``Deadline(seconds, cancel=user_token)`` is true when *either* the clock
    has run out or the user cancelled — the any-of token, written once.

    **The consumers that must tell the two apart** — a ceiling is a statement
    about the budget, a user cancellation is not, and :meth:`cancelled_by_user`
    is the question each of them asks:

    * ``index_pattern``'s engine loop — ``INDEX_BUDGET_EXHAUSTED`` is written
      only when the *clock* stopped the run;
    * ``index_pattern``'s validation loop — same rule; either way the un-run
      candidates keep ``pawley = None`` and read as ``not_validated``;
    * :func:`~rietx.indexing.workflow.validate_by_pawley` re-raises
      ``RefinementCancelled`` whoever triggered it — classification is its
      caller's job, and swallowing it into ``status="failed"`` would refute a
      cell the run merely ran out of time on.

    Sites that need no distinction, deliberately: ``Budget.expired()`` (an
    expired per-system budget and an expired ceiling both just stop the
    system), and every caller *outside* ``index_pattern`` — the deadline is
    constructed inside the run from ``SearchSpec.total_budget_seconds``, never
    handed in, so a GUI's own token keeps its meaning.
    """

    __slots__ = ()

    def __bool__(self) -> bool:
        return self.expired()

    def is_set(self) -> bool:
        return self.expired()

    @property
    def remaining(self) -> float:
        """Seconds left on the clock (0.0 once expired; ``inf`` if unbounded)."""
        if self.seconds <= 0.0:
            return float("inf")
        return max(self.seconds - self.elapsed, 0.0)

    def cancelled_by_user(self) -> bool:
        """Did the *caller's* token fire — as opposed to the clock?"""
        return self._cancel is not None and bool(self._cancel)


class Progress:
    """A flat unit counter over everything an indexing run does (WP-1037).

    One ladder, not two: search units — one per (engine × system) — plus the
    dominant-zone probe's per-system rungs and the per-candidate validation
    fits, all emitted on the *existing* ``stage_start``/``stage_end`` kinds
    (``history/events.py``: adding fields is not a schema bump; a nested
    second ladder on the same kind is what made the GUI's progress bar jump,
    so the per-engine pair this replaces must not come back beside it).

    ``total`` is **revisable mid-run** by :meth:`add` — the probe runs only
    when an engine found nothing and the validation count is known only after
    consensus — so a consumer treats ``n_stages`` as the current best claim,
    not a constant (the same reading ``watch`` and the GUI already apply).

    ``stream=None`` is a working no-op, so a direct engine call in a unit test
    neither needs a stream nor emits anything.

    Every emission also carries the run's **progress facts** (WP-1042):
    ``elapsed_seconds`` since the ladder was built, and ``remaining_seconds``
    when a whole-run :class:`Deadline` was declared — added fields on the
    existing kinds, not a new kind, so ``EVENT_SCHEMA_VERSION`` holds.
    """

    __slots__ = ("stream", "total", "done", "deadline", "_t0")

    def __init__(self, stream=None, total: int = 0, deadline=None) -> None:
        self.stream = stream
        self.total = int(total)
        self.done = 0
        self.deadline = deadline
        self._t0 = time.perf_counter()  # Budget's clock, so one fake drives both

    def add(self, n: int) -> None:
        """Revise the total: ``n`` more units now known to be coming."""
        self.total += int(n)

    def _facts(self) -> dict:
        facts = {"elapsed_seconds": round(time.perf_counter() - self._t0, 2)}
        if self.deadline is not None:
            remaining = self.deadline.remaining
            if remaining != float("inf"):
                facts["remaining_seconds"] = round(remaining, 2)
        return facts

    def start(self, stage: str, **data) -> None:
        if self.stream is not None:
            self.stream.emit("stage_start", stage=stage, index=self.done + 1,
                             n_stages=self.total, **self._facts(), **data)

    def end(self, stage: str, **data) -> None:
        self.done += 1
        if self.stream is not None:
            self.stream.emit("stage_end", stage=stage, index=self.done,
                             n_stages=self.total, **self._facts(), **data)


#: Cells a just-finished (engine × system) unit streams as provisional.  Three:
#: enough to show a search is converging on something, few enough that a
#: 21-unit run stays a readable log.
PROVISIONAL_STREAM_TOP = 3


def provisional_payload(cands: Sequence[EngineCandidate]) -> list[dict]:
    """The few cells a just-finished search unit streams (WP-1042).

    Deliberately **without** a confidence field, and each entry labelled
    ``provisional``: rank comes from Borda over the FoM panel *after* the
    cross-engine merge, dedup, the Bravais screen and the gate, and a freshly
    found engine candidate has been through none of those.  A consumer may
    show these; it must not order a shortlist by them.  A **completed**
    system's candidates stream graded instead — the per-system consensus
    snapshot in :func:`~rietx.indexing.workflow.index_pattern`, which uses
    the WP-1043 evidence shape.
    """
    top = sorted(cands, key=lambda c: (-c.n_indexed, c.volume))
    return [{"cell": [round(float(v), 6) for v in c.cell],
             "system": c.system, "centring": c.centring,
             "n_indexed": int(c.n_indexed),
             "volume": round(float(c.volume), 2), "provisional": True}
            for c, _change in map(conventional_candidate,
                                  top[:PROVISIONAL_STREAM_TOP])]


# ----------------------------------------------------------------------
# The crash guard
# ----------------------------------------------------------------------
def predicted_reflection_count(cell: Sequence[float], wavelength: float,
                               two_theta_max: float) -> int:
    """How many hkl ``generate_reflections`` would enumerate for this cell.

    Not an estimate of the *answer* — an exact count of the integer box that
    function allocates: ``hmax = floor(a/d_min) + 1`` per axis over ±hmax, so
    ``(2h+1)(2k+1)(2l+1)``.  Reproducing the generator's own arithmetic is the
    point: a guard computed a different way would drift from the thing it guards
    (``tests/test_indexing_engines.py`` pins the two together).
    """
    d_min = wavelength / (2.0 * np.sin(np.radians(max(two_theta_max, 1e-6) / 2.0)))
    n = 1.0
    for axis in tuple(cell)[:3]:
        n *= 2.0 * (np.floor(float(axis) / d_min) + 1.0) + 1.0
        if n > 1e18:                      # saturate rather than overflow int64
            return int(1e18)
    return int(n)


def reflection_ceiling_ok(cell: Sequence[float], wavelength: float,
                          two_theta_max: float, *,
                          ceiling: int = MAX_PREDICTED_REFLECTIONS) -> bool:
    """Is this cell safe to hand to ``generate_reflections``?

    Call it **before** every such call that a search reached: the alternative,
    measured, is a 1.6 PiB allocation request from a cell that ran away.
    """
    return predicted_reflection_count(cell, wavelength, two_theta_max) <= ceiling


# ----------------------------------------------------------------------
# Shared scoring / assignment
# ----------------------------------------------------------------------
#: Largest ``Σ|A..F| / λ_min(G*)`` a cell may have for :class:`TrialIndex` to
#: bound its rows.  The bound's soundness needs the rounding in a 6-term dot to
#: stay far below its margin (:data:`_INDEX_MARGIN`): the error is at most
#: ~6.7e-16 of ``Σ|mⱼ·afⱼ|`` ≤ ``‖h‖²·Σ|af|``, while Q ≥ ``λ_min·‖h‖²``, so it
#: is a fraction ``6.7e-16 × this`` of Q — 6.7e-10 here against a 1e-6 margin.
#: λ_min is bounded below by ``4·det/trace²`` (λ_mid·λ_max ≤ (trace/2)²), so the
#: test is conservative.  A cell past it takes the whole set, as before.
_INDEX_MAX_CONDITION = 1e6
#: Smallest ``det G* / ΠG*ᵢᵢ`` (and leading 2×2 minor over its diagonal) the
#: closed-form inverse is trusted at.  Every term of the 3×3 determinant is at
#: most ``ΠG*ᵢᵢ`` for a positive-definite metric, so its rounding is ≲ 1.3e-14 of
#: that product and, above this floor, ≲ 1.3e-8 of the determinant; the axis
#: lengths it gives inherit that.  A real reduced cell sits near 1 (its
#: orthogonality defect); a metric below the floor takes the whole set.
_INDEX_MIN_DEFECT = 1e-6
#: Relative slack on each per-axis index bound.  Covers the product's rounding
#: above and the inverse's (≲ 1.7e-8) with fifty-fold room to spare; a looser
#: bound costs rows, never correctness.
_INDEX_MARGIN = 1e-6
#: Fraction of the trial set above which a bounded row list is not worth
#: building: gathering most of a set costs what scanning it does.
_INDEX_MAX_SHARE = 0.5
#: Rows below which a trial set is not indexed at all: the bound's fixed cost
#: per call is paid whatever the set's size, the scan it replaces costs ~8 ns a
#: row.  Measured with the reuse defeated (two cells alternating, one BLAS
#: thread, WP-1509): even at ~12 000 rows, ahead from ~18 000, 1188 → 138 µs at
#: 150 381.  trial_error's monoclinic unit scores against 2456 rows, where an
#: earlier, LAPACK-bound index made it 19 % slower before there was a floor.
_INDEX_MIN_ROWS = 15_000


class TrialIndex:
    """Where each (h, k) run of a trial set sits, so the rows a cell can put
    inside the observed range are found without scanning the set (WP-1509).

    ``assign_lines`` scanned its whole trial set on every call — up to
    ``MAX_TRIAL_HKL`` rows through a gemv, an in-range mask and two gathers, per
    anneal pass, per centring, per dichotomy leaf — to keep the ~1 % of rows a
    cell puts inside the observed range: 1039 of 150 381 on corundum's
    hexagonal unit.  The measured 12.7 % (gemv) + 17.5 % (mask and gathers) of
    that unit was spent on rows no line could be matched to.  With an index the
    mask and gathers run over the bounded rows everywhere, and the product too
    wherever :func:`row_local_product` measured that it may.

    **The bound is exact, not a heuristic.**  For a positive-definite G* the
    least Q over every h with a given hᵢ is ``hᵢ² / (G*⁻¹)ᵢᵢ = hᵢ²/aᵢ²`` (aᵢ the
    direct axis), so a row with ``|hᵢ| > aᵢ·√Q_top`` for any i has Q > Q_top and
    is outside the range whatever the rest of its indices are.  The margins
    (:data:`_INDEX_MARGIN`, :data:`_INDEX_MAX_CONDITION`) carry that from exact
    arithmetic to the product ``assign_lines`` actually computes; a cell outside
    them gets ``None`` and the whole set.

    **Rows come back in their original order**, which is the other half of
    exactness: symmetry-equivalent reflections tie in Q, the in-range sort
    breaks ties by position, and a reordered set assigns another equivalent.  A
    trial set is indexed only if its rows are in strictly increasing
    lexicographic (h, k, l) order — :func:`~rietx.indexing.qspace.trial_hkl`'s
    own, and any mask of it — because that is what makes every (h, k) run and
    every |l| ≤ L slice of one contiguous; :meth:`build` returns ``None``
    otherwise.
    """

    def __init__(self, key: np.ndarray, width: int, offset: int,
                 pair_hk: np.ndarray) -> None:
        self.n = len(key)
        #: each row's (h, k, l) as one integer, strictly increasing
        self._key = key
        self._width = width
        self._offset = offset
        #: the distinct (h, k) present, in row order
        self._pair_hk = pair_hk
        #: the last (H, K, L) bound asked and its rows
        self._last: tuple[tuple[int, ...], np.ndarray | None] | None = None

    @classmethod
    def build(cls, hkl: np.ndarray, *,
              min_rows: int = _INDEX_MIN_ROWS) -> TrialIndex | None:
        """Index ``hkl``, or ``None`` if its rows are not in (h, k, l) order
        or it is too small for a bound to pay (:data:`_INDEX_MIN_ROWS`)."""
        h = np.asarray(hkl, dtype=np.int64)
        if h.ndim != 2 or h.shape[1] != 3 or len(h) < max(min_rows, 2):
            return None
        offset = int(np.max(np.abs(h)))
        width = 2 * offset + 1
        shifted = h + offset
        key = (shifted[:, 0] * width + shifted[:, 1]) * width + shifted[:, 2]
        if not np.all(np.diff(key) > 0):
            return None
        pair = key // width
        starts = np.flatnonzero(np.r_[True, pair[1:] != pair[:-1]])
        return cls(key, width, offset, h[starts, :2])

    def rows_within(self, af: np.ndarray, q_top: float) -> np.ndarray | None:
        """Every row whose Q under ``af`` can be ≤ ``q_top``, in order.

        A superset of them — rows whose index bound admits them — and never a
        row fewer.  ``None`` when no bound is safe (a metric that is not
        positive definite, or too ill-conditioned for the margins) or when the
        bound would keep most of the set anyway.  The anneal passes of one leaf
        mostly land on the same integer bounds, so the last answer is kept and
        handed back (read-only) when they repeat.

        The 3×3 arithmetic is closed-form in python floats rather than two
        LAPACK calls, which were most of this function's ~120-190 µs (WP-1509's
        re-profile put it at 15 % of a 2-D unit); the guards and margins above
        are what that arithmetic is trusted within.
        """
        if not q_top > 0.0:
            return None
        a0, a1, a2, a3, a4, a5 = (float(v) for v in af)
        g00, g11, g22 = a0, a1, a2
        g12, g02, g01 = 0.5 * a3, 0.5 * a4, 0.5 * a5      # D, E, F = 2·G*ᵢⱼ
        c00 = g11 * g22 - g12 * g12
        c11 = g00 * g22 - g02 * g02
        c22 = g00 * g11 - g01 * g01
        det = (g00 * c00 - g01 * (g01 * g22 - g12 * g02)
               + g02 * (g01 * g12 - g11 * g02))
        # Sylvester's criterion, each minor with room above its own rounding
        if not (g00 > 0.0 and g11 > 0.0 and g22 > 0.0
                and c22 >= _INDEX_MIN_DEFECT * g00 * g11
                and det >= _INDEX_MIN_DEFECT * g00 * g11 * g22):
            return None
        trace = g00 + g11 + g22
        if (abs(a0) + abs(a1) + abs(a2) + abs(a3) + abs(a4) + abs(a5)) * trace \
                * trace > _INDEX_MAX_CONDITION * 4.0 * det:
            return None
        bound = []
        for cof in (c00, c11, c22):              # aᵢ² = (G*⁻¹)ᵢᵢ = cofactor/det
            reach = math.sqrt(q_top * cof / det) * (1.0 + _INDEX_MARGIN)
            if not math.isfinite(reach):
                return None
            bound.append(min(math.floor(reach), self._offset))
        key = tuple(bound)
        last = self._last             # one read: a tuple swap is atomic
        if last is not None and last[0] == key:
            return last[1]
        rows = self._rows_in(*key)
        if rows is not None:
            rows.flags.writeable = False
        self._last = (key, rows)
        return rows

    def _rows_in(self, big_h: int, big_k: int, big_l: int) -> np.ndarray | None:
        """The rows with |h| ≤ H, |k| ≤ K and |l| ≤ L, in order."""
        hk = self._pair_hk
        take = (np.abs(hk[:, 0]) <= big_h) & (np.abs(hk[:, 1]) <= big_k)
        if not take.any():
            return np.zeros(0, dtype=np.int64)
        base = ((hk[take] + self._offset) * np.array([self._width, 1])).sum(
            axis=1) * self._width + self._offset
        start = np.searchsorted(self._key, base - big_l, side="left")
        stop = np.searchsorted(self._key, base + big_l, side="right")
        lens = stop - start
        total = int(lens.sum())
        if total > _INDEX_MAX_SHARE * self.n:
            return None
        return (np.arange(total, dtype=np.int64)
                + np.repeat(start - (np.cumsum(lens) - lens), lens))


_ROW_LOCAL: bool | None = None


def row_local_product() -> bool:
    """Does a product over *some* rows of a design matrix give those rows of
    the whole product, bit for bit, on this machine?  Asked once a process.

    :class:`TrialIndex` saves the gathers either way; whether it may also save
    the product — ``dm[rows] @ af`` rather than ``(dm @ af)[rows]`` — depends
    on the BLAS, because the whole-set product is what an unrestricted search
    computes and a subset's rows must round the same.  They do wherever a
    kernel's association inside a row does not depend on the row's position,
    thread chunk or neighbours: measured on OpenBLAS 0.3.34's Haswell kernel
    (numpy 2.5.3, Linux x86-64), 0 mismatches over 12 000 subsets of 2-5000
    rows of a 113 490-row product, which itself differs from a left-to-right
    sum on a third of its rows (WP-1509).  A single row is the exception —
    numpy hands a (1, 6) product to ``dot`` rather than gemv — so it is never
    asked of a subset.  Nothing promises this of every BLAS, so the answer is
    **measured here** on the shapes the search uses, and a machine where any
    row differs keeps the whole product; the result is then exactly what it
    always was, only slower.
    """
    global _ROW_LOCAL
    if _ROW_LOCAL is None:
        rng = np.random.default_rng(1509)
        dm = design_matrix(trial_hkl(26, "P"))
        cells = (np.array([0.0441, 0.0441, 0.00592, 0.0, 0.0, 0.0441]),
                 np.array([0.0127, 0.00371, 0.0196, 0.0, -0.00288, 0.0]),
                 rng.uniform(0.002, 0.05, 6) * np.array([1, 1, 1, -1, 1, -1]))
        ok = True
        for af in cells:
            whole = dm @ af
            for size in (2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 33, 64, 257,
                         1000, 4099):
                for _ in range(3):
                    rows = np.sort(rng.choice(len(dm), size, replace=False))
                    ok = ok and np.array_equal(dm[rows] @ af, whole[rows])
        _ROW_LOCAL = bool(ok)
    return _ROW_LOCAL


def _product_on(dm: np.ndarray, af: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """``(dm @ af)[rows]``, computed over ``rows`` alone where that is the same
    bits (:func:`row_local_product`)."""
    if not len(rows):
        return np.zeros(0)
    if len(rows) > 1 and dm.flags.c_contiguous and row_local_product():
        return dm[rows] @ af
    return (dm @ af)[rows]


def assign_lines(q_obs: np.ndarray, sigma: np.ndarray, hkl: np.ndarray,
                 af: np.ndarray, *, k_sigma: float = MATCH_SIGMA,
                 design: np.ndarray | None = None,
                 index: TrialIndex | None = None,
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Give each observed line the hkl whose Q is nearest, within k·σ.

    Returns ``(line_index, hkl_assigned)`` over the lines that matched.  The
    window is per line, which is the whole contract ``schemas/indexing.py``
    establishes: a strong sharp line and a weak shoulder are not held to the same
    tolerance.

    ``design`` is ``design_matrix(hkl)`` when the caller already has it — a
    search calls this once per accepted cell over the same trial set, and
    rebuilding the (N, 6) matrix each time is the difference between a matvec and
    a matrix build in the engine's warm path.  ``index`` is
    ``TrialIndex.build(hkl)`` for the same reason, and with it only the rows the
    cell can put in range are handled (:class:`TrialIndex`); the answer is the
    same either way.
    """
    dm = design_matrix(hkl) if design is None else design
    af = np.asarray(af, dtype=np.float64)
    # Drop predictions outside the observed Q range **before** matching.  The
    # trial set is sized for the whole search domain, so on any one cell most of
    # it is far out of range, and ``match_lines`` costs an (observed × predicted)
    # matrix: measured on an orthorhombic search, filtering first took a rejected
    # leaf from ~30 ms to well under one, and leaf rejection was 90 % of the run.
    window = k_sigma * float(np.max(sigma)) if len(sigma) else 0.0
    q_lo = float(np.min(q_obs)) - window
    q_top = float(np.max(q_obs)) + window
    rows = None if index is None else index.rows_within(af, q_top)
    if rows is None:
        q_pred = dm @ af
        inside = np.flatnonzero((q_pred >= q_lo) & (q_pred <= q_top))
        q_pred = q_pred[inside]
    else:
        q_rows = _product_on(dm, af, rows)
        keep = (q_rows >= q_lo) & (q_rows <= q_top)
        inside, q_pred = rows[keep], q_rows[keep]
    if not len(q_pred):
        return np.zeros(0, dtype=np.int64), np.zeros((0, 3), dtype=np.int64)
    order = np.argsort(q_pred)
    idx, _ = match_lines(q_obs, sigma, q_pred[order], k_sigma=k_sigma)
    hit = idx >= 0
    # only the matched rows' hkl are gathered: the in-range set is ~20× the
    # lines, and gathering all of it was the costliest step after the product
    return np.flatnonzero(hit), np.asarray(hkl)[inside[order[idx[hit]]]]


def search_line_order(peaks: PeakList, spec: SearchSpec) -> np.ndarray:
    """Indices of the observed lines a search is **driven** by: the strongest
    ``n_search_lines`` of them, returned in Q order.

    One function rather than the slice each engine used to open-code, because
    "which lines drive the search" has to mean the same thing in both or their
    agreement stops being evidence (the reason :class:`SearchSpec` is one object).
    Scoring is unaffected and stays over the whole usable list — the
    enumerate-liberally / sort-conservatively split :data:`DEFAULT_SEARCH_LINES`
    states.

    **The count was never the defect; the rank was** (WP-1039).  Taking the first
    N lines *in 2θ order* assumes the lowest-angle components are the phase's
    strongest reflections — true of a lab pattern that opens after its first
    Bragg peak, false of anything that opens on background.  Measured on
    ``11BM_NAC.fxye``, which starts at 0.76° 2θ: of the first twenty lines in 2θ
    order the true cell explains **six**, against 268 of the whole 285.  The
    fourteen others are low-angle components at 0.1–0.6 % of the strongest line's
    intensity carrying a fitted σ(2θ) two orders above their real neighbours'.
    Raising N does not reach past them — 32 of 48 at N = 48, and paid for at
    whatever the enumeration actually scales as (Conograph's own N_peak⁴ is
    hedged twice and defers to supporting information; see
    :data:`DEFAULT_SEARCH_LINES`).  Ranking by intensity takes the same twenty
    lines to **18** of 20, and within the :data:`SEARCH_POOL_MULTIPLE` bound that
    keeps the cost sane — unbounded it is 20 of 20, which is not worth what it
    costs; that trade is measured in the constant's own docstring.

    Ties fall back to Q order, and that is not a detail.  A
    :meth:`PeakList.from_positions` list has no measured intensities and every
    line comes back weight 1, so a bare position list — which is the whole
    bethanechol benchmark — selects **exactly** as it did before this rule
    existed.  An assumed intensity may no more reorder a search than an assumed σ
    may refuse one.

    **A line flagged** :data:`~rietx.schemas.indexing.PEAK_UNDRIVEN_FLAGS`
    **is scored and never driven** (#934 (c)): it stays in ``usable()``, so the
    panel still counts it and a cell may still explain it, but it is drawn into
    neither the pool nor the N, because an accepted cell must index the driven
    lines and a noise line there charges the truth for missing it.  Measured on
    #916's flat synthetic silicon (11 lines, 6-7 ``weak_line`` components) the
    driven set falls from 17-18 to 11: a cubic search with a declared count of
    2 goes from no cell to the truth first, and an all-systems search from the
    truth sixth, or absent, to fourth or fifth.  Below :data:`DRIVEN_MIN_LINES` unflagged lines the
    strongest flagged ones come back, so a list of weak lines still searches.

    **Do not propagate this rule into** ``fom.py``.  M₂₀'s "first twenty" is de
    Wolff's *definition* — the figure is N_poss counted up to the twentieth
    observed line in Q order — so re-ranking there would not tune a figure of
    merit, it would compute a different one under the same name.
    """
    q = peaks.q()
    inten = peaks.intensity()
    eligible = np.flatnonzero([not set(p.flags) & PEAK_UNDRIVEN_FLAGS
                               for p in peaks.usable()]).astype(np.int64)
    floor = min(DRIVEN_MIN_LINES, len(q))
    if len(eligible) < floor:
        # too few lines left to determine a metric: the strongest flagged lines
        # come back, in the order the ranking below would take them
        rest = np.setdiff1d(np.arange(len(q)), eligible)
        rest = rest[np.lexsort((q[rest], -inten[rest]))][:floor - len(eligible)]
        eligible = np.sort(np.concatenate([eligible, rest]))
    n = min(spec.n_search_lines, len(eligible))
    pool = eligible[np.argsort(q[eligible], kind="stable")][
        :min(SEARCH_POOL_MULTIPLE * n, len(eligible))]
    order = pool[np.lexsort((q[pool], -inten[pool]))[:n]]
    return order[np.argsort(q[order])]


def width_allowance(peaks: PeakList | None) -> float | None:
    """The allowance a picked list's own widths support, or ``None``.

    :data:`WIDTH_ALLOWANCE_FWHM` × the median of the
    usable lines' fitted FWHM, capped at :data:`DEFAULT_UNKNOWN_SHIFT_DEG`.
    ``None`` for a list whose widths were never measured — a
    :meth:`PeakList.from_positions` list carries one assumed FWHM, and an assumed
    width may no more size a window than an assumed σ may refuse a cell.
    """
    if peaks is None or getattr(peaks, "source", None) == "positions":
        return None
    fwhm = np.array([p.fwhm for p in peaks.usable()], dtype=np.float64)
    fwhm = fwhm[np.isfinite(fwhm) & (fwhm > 0.0)]
    if not len(fwhm):
        return None
    width = WIDTH_ALLOWANCE_FWHM * float(np.median(fwhm))
    return min(width, DEFAULT_UNKNOWN_SHIFT_DEG)


def effective_shift_allowance(spec: SearchSpec, quality=None,
                              peaks: PeakList | None = None,
                              ) -> tuple[float, bool]:
    """The systematic allowance to use, and whether it was **assumed**.

    Four cases, in priority order: the caller declared one; the data-quality
    report measured one, by either of the two roads
    :data:`~rietx.schemas.indexing.TRUSTED_SHIFT_SOURCES` names — against
    supplied references (``"measured"``), or from harmonic reflection pairs with
    no reference at all (``"reflection_pairs"``, WP-1038, which is what made this
    branch reachable on real data); the picked list's own resolution
    (:func:`width_allowance`, indexing C6) when ``peaks`` carry measured widths;
    or none of these, in which case :data:`DEFAULT_UNKNOWN_SHIFT_DEG` is assumed.
    The second return value is True for the last two: a window sized from the
    widths is still not a measured *shift*, and an assumed precision must never
    be reported as a measured one — the same rule ``PeakList.from_positions``
    follows.

    **What it reads from the screen is ``allowance_deg``, not ``sigma_sys_deg``,
    and that was a bug for as long as this branch was unreachable.**  ``sigma_sys``
    is the scatter the winning template *leaves*; the window has to span the shift
    itself, because matching happens against uncorrected positions.  Measured on
    SRM 660c the two are 0.0078° and 0.037°: declaring the smaller finds
    **nothing**, declaring the larger recovers the certificate.  The
    ``lab6_calibrated`` fixture computed the right quantity by hand for exactly
    this reason; the screen now computes it once.  The same collision lived in
    the *declared* field's name until WP-1045 — ``SearchSpec.sigma_sys_deg``
    invited exactly the wrong number — so both this function and that field now
    say "allowance", and the only ``sigma_sys_deg`` left is the screen's scatter.
    """
    if spec.shift_allowance_deg > 0.0:
        return float(spec.shift_allowance_deg), False
    if (quality is not None and quality.shift is not None
            and quality.shift.source in TRUSTED_SHIFT_SOURCES
            and quality.shift.allowance_deg > 0.0):
        return float(quality.shift.allowance_deg), False
    width = width_allowance(peaks)
    if width is not None:
        return width, True
    return DEFAULT_UNKNOWN_SHIFT_DEG, True


#: Search ceiling (Å³) when neither the caller nor a data-quality report
#: supplies one — deliberately generous, because a ceiling with no evidence
#: behind it must only ever exclude the absurd.
DEFAULT_VOLUME_CEILING = 8000.0


def search_volume_ceiling(spec: SearchSpec, quality, system: str) -> float:
    """The volume a *search* prunes at for one system — the one authority.

    A caller's declared ``max_volume`` is returned verbatim: explicit
    narrowing is the caller's own act (the no-silent-caps rule), and it is
    already recorded in ``spec_notes``.  The fallback is the data-quality
    report's Smith envelope **with**
    :data:`~rietx.indexing.quality.VOLUME_ENVELOPE_SLACK`, because the
    envelope is a least-squares *mean line*, not a bound: deviations run 29 %
    low on Smith's own calibration set and low is the ordinary case (missing
    weak lines produce it — with p the fraction of possible lines detected the
    raw line stands at 1.40·p × truth, excluding the true cell below
    p = 0.71).  Until WP-1045 all four engine call sites fed the raw envelope,
    so the slack existed only where consensus *flags* a found candidate — a
    calibrated exclusion of the right answer, invisible to the complete-list
    guard test (blind at p = 1).
    """
    if quality is not None and system in quality.volume_envelope:
        from .quality import VOLUME_ENVELOPE_SLACK

        fallback = VOLUME_ENVELOPE_SLACK * float(quality.volume_envelope[system])
    else:
        fallback = DEFAULT_VOLUME_CEILING
    return spec.volume_limit(system, fallback)


def shift_allowance_diagnostic(allowance_deg: float) -> Diagnostic:
    """``INDEX_SHIFT_ALLOWANCE`` — the search widened its own tolerance, and by how
    much.  Reported because it is the difference between a cell and no cell, and
    because it biases the cell it finds.  An allowance below
    :data:`DEFAULT_UNKNOWN_SHIFT_DEG` came from the list's widths
    (:func:`width_allowance`), and the message says so."""
    sized = ("the picked widths (their median FWHM)"
             if allowance_deg < DEFAULT_UNKNOWN_SHIFT_DEG
             else "an assumed bound")
    return Diagnostic(
        level="info", code="INDEX_SHIFT_ALLOWANCE",
        message=(f"No systematic 2θ shift was measured, so {allowance_deg:.3f}° "
                 f"from {sized} was added in quadrature to every line's "
                 "fitted σ."),
        where=[f"σ_sys = {allowance_deg:.3f}° 2θ (assumed)"],
        suggestion=("Refine a candidate with a shift template "
                    "(refine_candidate(..., shift_template=...), or "
                    "shift_template in the SearchSpec) and quote that cell. "
                    "Pass reference positions to assess_peak_list if you have "
                    "an internal standard."))


def inlier_retry_diagnostic(n_first: int) -> Diagnostic:
    """``INDEX_INLIER_RETRY`` — the default run found no lattice two engines
    agree on under the absolute count, and searched again under :data:`INLIERS`.
    Reported because the answer then rests on the second rule, and because
    each candidate's ``n_search_unindexed`` is the number to read."""
    return Diagnostic(
        level="info", code="INDEX_INLIER_RETRY",
        message=(f"no lattice two engines agree on came back while a cell could "
                 f"leave at most {DEFAULT_N_UNINDEXED} search lines unindexed "
                 f"({n_first} candidate(s) from single engines), so the search "
                 f"ran again accepting a cell that indexes at least "
                 f"{INLIER_FRACTION:.0%} of the search lines and the "
                 f"{ANCHOR_LINES} strongest — the reading of a list carrying "
                 "foreign lines: an impurity, a container halo, unresolved "
                 "shoulders"),
        where=[f"n_unindexed = {INLIERS!r} (retry)"],
        suggestion=("read each candidate's n_search_unindexed and "
                    "unindexed_two_theta: lines left out can be a second "
                    "phase, the picker's junk or a wrong cell's misses; "
                    "declare n_unindexed='inliers' to search "
                    "this way from the start, or an int to forbid the retry"))


def weak_line_floor(peaks: PeakList,
                    fraction: float = WEAK_LINE_RETRY_FLOOR) -> PeakList:
    """``peaks`` without its usable lines under ``fraction`` of the strongest
    usable line's intensity: the list the weak-line retry searches
    (:data:`WEAK_LINE_RETRY_FLOOR`).  Lines already flagged unusable stay, as
    they do on every list, so the quality report still counts them, and so do
    the list's own records (``instrument_undeclared``, ``diagnostics``).  On a
    position-only list, where every line carries one intensity, it removes
    nothing."""
    usable = peaks.usable()
    if not usable:
        return peaks
    top = max(p.intensity for p in usable)
    keep = [p for p in peaks.peaks
            if not p.usable or p.intensity >= fraction * top]
    return peaks.model_copy(update={"peaks": keep})


def weak_line_retry_diagnostic(set_aside: Sequence[float], n_kept: int,
                               adopted: bool, *, stopped: bool = False) -> Diagnostic:
    """``INDEX_WEAK_LINE_RETRY`` — the full list gave no lattice two engines
    agree on, so the lines under :data:`WEAK_LINE_RETRY_FLOOR` of the strongest
    were set aside and the search ran again (WP-2078).  ``adopted`` says whether
    the ranked list is that second search's, scored on the kept lines only, or
    still the full list's because the second search found no agreement either."""
    tt = sorted(float(t) for t in set_aside)
    shown = ", ".join(f"{t:.3f}" for t in tt[:12]) + (
        f" and {len(tt) - 12} more" if len(tt) > 12 else "")
    head = (f"no lattice two engines agree on came back from the full list, so "
            f"its {len(tt)} line(s) under {WEAK_LINE_RETRY_FLOOR * 100:g} % of the "
            f"strongest were set aside and the search ran again on the "
            f"{n_kept} kept")
    if adopted:
        message = (head + "; the candidates are that search's, ranked and "
                   "scored on the kept lines only, and the set-aside lines at "
                   f"2θ {shown} are not part of any candidate's count")
        suggestion = ("check the set-aside lines against the leading "
                      "candidate's predicted positions: lines it does not "
                      "predict are a second phase or the picker's artefacts, "
                      "and a supercell would predict some of them; declare "
                      "n_unindexed to forbid the retry")
    else:
        why = ("which was stopped before it found agreement" if stopped
               else "which found no agreement either")
        message = (head + f", {why}, so the candidates are the full list's "
                   f"(set-aside 2θ {shown})")
        suggestion = ("the list may hold more than one phase in comparable "
                      "amounts, or too few of one phase's lines; declare "
                      "n_unindexed to forbid the retry")
    return Diagnostic(level="info", code="INDEX_WEAK_LINE_RETRY", message=message,
                      where=[f"I < {WEAK_LINE_RETRY_FLOOR:g} × I_max (retry)"],
                      suggestion=suggestion)


def shift_from_pairs_diagnostic(shift) -> Diagnostic:
    """``INDEX_SHIFT_FROM_PAIRS`` — a systematic 2θ shift was **measured** from the
    peak list alone, and this is what it says.

    The counterpart of ``INDEX_SHIFT_ALLOWANCE``: that one fires when the window
    was widened by an assumed number, this one when it was widened by a measured
    one.  Both are reported for the same reason — the window size is the
    difference between a cell and no cell — but the reader's next action differs,
    which is why they are separate codes rather than one code with a flag.
    """
    p = shift.pairs
    counts = p.n_clustered_by_template
    top = max(counts.values(), default=0)
    named = (" The cause is not named. Pairs agreeing under each: "
             + ", ".join(f"{t} {k} ({k / top:.2f} of the most)"
                         for t, k in counts.items()) + "." if top else "")
    return Diagnostic(
        level="info", code="INDEX_SHIFT_FROM_PAIRS",
        message=(f"A systematic shift of {shift.allowance_deg:.4f}° 2θ was "
                 f"measured from {p.n_clustered} harmonic reflection pairs "
                 f"agreeing to {p.scatter_deg:.4f}° (of {p.n_pairs} admitted, "
                 f"z = {p.z:.1f} against {p.null_replicates} structureless "
                 f"replicates, p = {p.p_value:.3f})." + named),
        where=[f"allowance = {shift.allowance_deg:.4f}° 2θ (measured)",
               f"best template = {shift.best}"],
        suggestion=("If the cause matters, pass reference positions from an "
                    "internal standard or a known cell to assess_peak_list."))


def refine_with_shift(fit, spec: SearchSpec, system: str, q_all: np.ndarray,
                      sigma: np.ndarray, two_theta: np.ndarray,
                      wavelength: float, line_index: np.ndarray,
                      hkl: np.ndarray):
    """Re-fit an accepted candidate with a shift column, if one was asked for.

    **This is what stops a widened search from reporting a biased cell.**  The
    search has to open its tolerance to cover an unmeasured systematic
    (:data:`DEFAULT_UNKNOWN_SHIFT_DEG`), and a cell fitted inside that window
    absorbs the shift: measured on the qarr corundum pattern, the trial-and-error
    engine returned a = 4.7659 Å against a certified 4.7593 (+1400 ppm) with the
    shift left in.  Fitting the template *after* the candidate survives is the order
    WP-1020 prescribes — a shift is only identifiable against reference positions,
    and a candidate cell is what supplies them.

    **A declared template is the caller's physics, not a hypothesis for a fit
    statistic to adjudicate**, so the only thing that can refuse it is
    identifiability.  Until WP-1026 this kept the shifted fit only when χ²_red
    improved, and that rule is backwards in a way that is easy to state and was
    measured: the correction always costs a degree of freedom, while a cell that has
    *already absorbed* the shift into its axes cannot gain much χ² from it — so the
    test refused the correction precisely on the candidates that needed it and
    accepted it on the ones that needed it least.  Traced on the corundum run,
    ``refine_with_shift`` was called 17 times and declined 9, the ranked-first
    candidate among them (χ²_red 1.5829 → 1.5945).  It is v0.5's method result and
    WP-1026's own ΔBIC lesson one rank up: a declared correction ships with a record
    of what it changed, never with a fit statistic as its gatekeeper —
    ``Geometry.mu_t`` is the precedent.

    So the fit is returned shifted unless there is no shift to be had: no template
    asked for, the solve failed numerically, or the assigned lines cannot support
    one more parameter.  ``shift_coefficient`` and ``shift_esd`` travel on the
    candidate, so a shift consistent with zero is *reported* as such rather than
    being silently declined.
    """
    if spec.shift_template is None:
        return fit
    # one column more than the metric, and one row spare to fit it with: below
    # that the shift is exactly determined by the lines and means nothing
    if len(line_index) < len(metric_basis(system)) + 2:
        return fit
    try:
        shifted = refine_candidate(
            q_all[line_index], sigma[line_index], hkl, system=system,
            two_theta=two_theta[line_index], wavelength=wavelength,
            shift_template=spec.shift_template)
    except (ValueError, np.linalg.LinAlgError):
        return fit
    if not (np.all(np.isfinite(shifted.cell)) and shifted.volume > 0.0
            and np.isfinite(shifted.shift_coefficient)):
        return fit
    return shifted


def search_anchors(peaks: PeakList, search: np.ndarray,
                   spec: SearchSpec) -> np.ndarray:
    """The driven lines every accepted cell must index (:data:`ANCHOR_LINES`).

    The strongest of ``search``, ties broken by Q exactly as
    :func:`search_line_order` breaks them; empty unless the search accepts
    under :data:`INLIERS` — an absolute count has no anchor.

    **Empty too when the driven lines carry one intensity**, which is what a
    position-only list (:meth:`PeakList.from_positions`) has: "strongest" is
    then not a measurement, and anchoring the lowest-Q lines in its place would
    let an assumed intensity refuse a cell — measured, a tetragonal list with
    one mid-gap impurity at 13.96° lost its truth that way.  Such a list is
    accepted on the inlier count alone.
    """
    if not spec.inliers or not len(search):
        return np.zeros(0, dtype=np.int64)
    q = peaks.q()[search]
    inten = peaks.intensity()[search]
    if not len(inten) or float(np.ptp(inten)) == 0.0:
        return np.zeros(0, dtype=np.int64)
    k = min(ANCHOR_LINES, len(search))
    return np.sort(np.asarray(search)[np.lexsort((q, -inten))[:k]])


def search_acceptance(peaks: PeakList, search: np.ndarray, spec: SearchSpec,
                      system: str | None = None) -> tuple[int, np.ndarray]:
    """``(miss budget, anchor lines)`` for one search — what every engine's
    acceptance and the panel's trim read, so the four cannot disagree."""
    anchors = search_anchors(peaks, search, spec)
    return (spec.miss_budget(len(search), system, anchored=bool(len(anchors))),
            anchors)


def indexes_the_search_lines(line_index: np.ndarray, search: np.ndarray,
                             n_unindexed: int,
                             anchors: np.ndarray | None = None) -> bool:
    """Did this candidate index the lines the search was **driven by**?

    The acceptance bar has to be "all but ``n_unindexed`` of the *search* lines",
    not "at least that many lines somewhere in the pattern".  The two are wildly
    different once a pattern has more lines than the search uses: measured on a
    75-line monoclinic list, the second reading kept **17 607** candidates, because
    a 4-parameter metric indexes 18 of 75 lines by coincidence without difficulty.
    The first reading is also the honest one — those are the lines whose failure
    the tolerated-unindexed count was chosen against.

    ``n_unindexed`` is :meth:`SearchSpec.miss_budget` — the inlier rule's
    leftover by default, a declared count otherwise — and ``anchors``
    (:func:`search_anchors`) must all be among the indexed lines.
    """
    if not len(search):
        return True
    if anchors is not None and len(anchors) and not bool(
            np.all(np.isin(anchors, line_index))):
        return False
    hit = int(np.count_nonzero(np.isin(search, line_index)))
    return hit >= len(search) - n_unindexed


def match_window(peaks: PeakList, spec=None, quality=None) -> np.ndarray:
    """The σ(Q) the *search* matched with — the one authority, three callers.

    ``q_esd`` is what the measurement resolves and this is what a line was
    allowed to move by, and the two differ by the shift allowance
    (:func:`effective_shift_allowance`).  Ranking, or drawing, in the tighter one
    judges candidates by a criterion they were never selected under — the rule
    ``fom.fom_panel`` states for ``q_match``, now stated once here so
    :mod:`~rietx.indexing.consensus` and :mod:`rietx.viz.indexing` cannot
    derive it two ways.
    """
    from .qspace import sigma_effective

    allowance, _assumed = effective_shift_allowance(spec or SearchSpec(),
                                                    quality, peaks)
    return sigma_effective(peaks.q_esd(), peaks.two_theta(), peaks.wavelength,
                           allowance)


def absence_window(peaks: PeakList, spec=None, quality=None) -> np.ndarray:
    """The σ(Q) a test of **absence** reads: :func:`match_window` without the
    widths' window (:func:`width_allowance`).

    A declared or measured allowance is used as the search used it; with
    neither, the assumed :data:`DEFAULT_UNKNOWN_SHIFT_DEG`.  The widths size
    what a search may *accept*, where a narrow window is the conservative
    side.  A test that demotes a cell because its lines are missing
    (``consensus.supercell_checks``) gains power as the window narrows: its
    chance rate p₀ falls, so fewer unseen extras reach a refutation.  The
    shift is still unmeasured, so that power is not the data's.  Measured
    (#951 baseline): a picked synchrotron list at 0.010° FWHM put p₀ at 0.034
    against 0.166, and "0 of 2 extras seen" refuted a true superstructure
    whose two extras a weak-line filter had removed.
    """
    from .qspace import sigma_effective

    allowance, _assumed = effective_shift_allowance(spec or SearchSpec(),
                                                    quality)
    return sigma_effective(peaks.q_esd(), peaks.two_theta(), peaks.wavelength,
                           allowance)


def scored_positions(peaks: PeakList, fit) -> tuple[np.ndarray, np.ndarray]:
    """(Q, 2θ) a candidate is **scored against** — corrected by its own shift.

    A candidate that carries a fitted shift template claims that the lines
    *corrected* by s·t(θ) are the ones its lattice explains, so scoring it against
    the raw positions marks it down for the very correction it declared.  Measured
    on the round-robin corundum pattern: with the shift applied to every candidate
    and the panel left on raw positions, the certified lattice — fitted shift
    −0.0606°, the largest in the list — fell out of the top six while candidates
    whose fitted shift was under 0.03° were untouched, i.e. the panel was ranking
    on *how little a candidate had been corrected*.

    Refining one shift per candidate is the field's practice (DICVOL, ITO and
    TREOR all refine a zero-point per trial cell) and it carries the blind spot
    ``f_n`` already states: a refined shift can manufacture a large F_N.  What it
    must not also do is score two candidates against two different claims.
    """
    tt = peaks.two_theta()
    template = getattr(fit, "shift_template", None)
    coeff = float(getattr(fit, "shift_coefficient", 0.0) or 0.0)
    if template is None or coeff == 0.0:
        return peaks.q(), tt
    from ..schemas.indexing import q_of_two_theta
    from .quality import shift_template_basis
    basis = shift_template_basis(tt)
    if template not in basis:
        return peaks.q(), tt
    corrected = tt - coeff * basis[template]
    if not np.all(np.isfinite(corrected)) or np.any(corrected <= 0.0):
        return peaks.q(), tt
    return q_of_two_theta(corrected, peaks.wavelength), corrected


def _panel_trim(n_unindexed) -> int:
    """The FoM panel's trim from a declared ``n_unindexed``: the int, or 0 for
    ``None`` and :data:`INLIERS` (a caller handing ``spec.n_unindexed`` straight
    through hands those; the trim is then the panel's own business).  Any
    integer type counts, a numpy one included."""
    return int(n_unindexed) if isinstance(n_unindexed, Integral) else 0


def to_cell_candidate(cand: EngineCandidate, peaks: PeakList, *,
                      k_sigma: float = MATCH_SIGMA, n_unindexed: int = 0,
                      diagnostics: Sequence[Diagnostic] = (),
                      q_match: np.ndarray | None = None,
                      search: np.ndarray | None = None,
                      c_asked: bool = False,
                      ) -> CellCandidate:
    """Score a candidate with the whole FoM panel and pack it for reporting.

    The panel — never a member — is what a candidate is ranked on: measured on
    this repo's own data, ``indexed_fraction`` alone put a 390-line wrong phase
    above the truth (``fom.py``'s module docstring).  This function is where an
    engine's internal answer becomes a comparable one, so it is also where the
    reflection ceiling is checked one last time: ``fom_panel`` enumerates.

    ``search`` is the driven set (:func:`search_line_order`); given it and the
    engine's assignment, the candidate carries what the inlier rule leaves —
    ``n_search_unindexed`` and the residue ``unindexed_two_theta``.
    ``c_asked`` says the search asked for C (:meth:`SearchSpec.asks_c`).
    """
    n_unindexed = _panel_trim(n_unindexed)
    engine_fit = cand.fit
    cand, change = conventional_candidate(cand, c_asked=c_asked)
    fit = cand.fit
    tt_esd = peaks.two_theta_esd()
    q_esd = peaks.q_esd()
    q, tt = scored_positions(peaks, fit)
    inten = peaks.intensity()
    tt_max = float(np.max(tt)) if len(tt) else 90.0
    panel = cand.fom
    if not panel and reflection_ceiling_ok(fit.cell, peaks.wavelength, tt_max):
        panel = fom_panel(q, q_esd, inten, tt, tt_esd, fit.cell, cand.system,
                          cand.centring, peaks.wavelength, k_sigma=k_sigma,
                          n_unindexed=n_unindexed, q_match=q_match,
                          fwhm_obs=_peak_fwhm(peaks))
    esd = np.asarray(fit.cell_esd, dtype=np.float64)
    vol_esd = _volume_esd(fit)
    n_left, residue = None, None
    if search is not None and cand.line_index is not None:
        assigned = np.asarray(cand.line_index, dtype=np.int64)
        n_left = int(np.count_nonzero(~np.isin(np.asarray(search), assigned)))
        tt_raw = peaks.two_theta()
        residue = [float(v) for v in np.sort(
            tt_raw[np.setdiff1d(np.arange(len(tt_raw)), assigned)])]
    return CellCandidate(
        cell=tuple(float(v) for v in fit.cell),
        cell_esd=tuple(float(v) for v in esd),
        system=cand.system, centring=cand.centring,
        lattice_group=lattice_group(cand.system, cand.centring),
        volume=float(fit.volume), volume_esd=vol_esd,
        af=tuple(float(v) for v in fit.af),
        engine_cell=tuple(float(v) for v in engine_fit.cell),
        change_of_basis=change or IDENTITY_CHANGE,
        n_indexed=cand.n_indexed, n_lines=cand.n_lines,
        n_search_unindexed=n_left, unindexed_two_theta=residue,
        chi2_red=float(fit.chi2_red),
        shift_template=fit.shift_template,
        shift_coefficient=float(fit.shift_coefficient),
        shift_esd=float(fit.shift_esd),
        fom=panel, found_by=list(cand.found_by) or [cand.engine],
        diagnostics=list(diagnostics))


#: :attr:`CellCandidate.change_of_basis` where nothing was re-set
IDENTITY_CHANGE = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def conventional_fit(fit: CandidateFit, system: str, centring: str, *,
                     c_asked: bool = False
                     ) -> tuple[CandidateFit, tuple[tuple[int, int, int], ...] | None]:
    """The fit re-set to its conventional setting, and the change of basis.

    A..F and its covariance go through one exact map (``reduce.af_map``), and
    the cell and its esds are read off them as the engine's own were, so an
    esd is honest even where the re-set mixes a and c (WP-1923).  Everything
    else is setting-invariant and kept: the residuals, the shift, χ²."""
    from .qspace import cell_esds, cell_from_af
    from .reduce import af_map, conventional_setting
    change = conventional_setting(fit.af, system, centring, c_asked=c_asked)
    if change is None:
        return fit, None
    t = af_map(change)
    af = t @ np.asarray(fit.af, dtype=np.float64)
    cov = t @ np.asarray(fit.cov_af, dtype=np.float64) @ t.T
    return replace(fit, af=af, cov_af=cov, cell=cell_from_af(af),
                   cell_esd=cell_esds(af, cov)), change


def conventional_candidate(cand: EngineCandidate, *, c_asked: bool = False
                           ) -> tuple[EngineCandidate,
                                      tuple[tuple[int, int, int], ...] | None]:
    """The candidate re-set to its conventional setting, and the change of basis.

    The one place a candidate changes setting: the fit
    (:func:`conventional_fit`), the assigned hkl (h' = M·h) and the centring
    letter move together, because axes under another setting's letter are
    another lattice (#2635).  Where the fit has no setting to choose
    (``reduce.conventional_setting`` returns ``None``) the candidate comes back
    as it is, in its own letter.  ``c_asked`` sets a monoclinic I one in C."""
    from .reduce import conventional_centring
    fit, change = conventional_fit(cand.fit, cand.system, cand.centring,
                                   c_asked=c_asked)
    if change is None:
        return cand, None
    hkl = np.asarray(cand.hkl) @ np.asarray(change, dtype=np.int64).T
    return replace(cand, fit=fit, hkl=hkl, centring=conventional_centring(
        cand.system, cand.centring, c_asked=c_asked)), change


def _volume_esd(fit: CandidateFit) -> float:
    """σ(V) by the delta method through ∂V/∂(A..F).

    V = 1/√det G*, so ∂V/∂G* = −(V/2)·(G*)⁻ᵀ by Jacobi's formula — analytic for
    the same reason ``cell_jacobian`` is: the number is used to decide whether two
    candidates are the same lattice, not merely to print.
    """
    from .qspace import gstar_from_af

    gstar = gstar_from_af(fit.af)
    det = float(np.linalg.det(gstar))
    if det <= 0.0:
        return 0.0
    vol = det ** -0.5
    inv = np.linalg.inv(gstar)
    # d(det)/dG*_ij = det·inv_ji; A..F carry a factor 2 on the off-diagonals, so
    # the chain to (A..F) divides by that factor and counts the symmetric pair
    grad = np.array([
        -0.5 * vol * inv[0, 0], -0.5 * vol * inv[1, 1], -0.5 * vol * inv[2, 2],
        -0.5 * vol * inv[1, 2], -0.5 * vol * inv[0, 2], -0.5 * vol * inv[0, 1]])
    return float(np.sqrt(max(grad @ np.asarray(fit.cov_af) @ grad, 0.0)))


#: Relative grid a solved metric is hashed on before it is refined.  A real cell is
#: reached by many different base sets (``trial_error``) and many different random
#: starts (``svd``), and re-fitting each of them is the cost this pre-filter avoids.
SAME_SOLUTION_RTOL = 1e-3


def solution_key(af: np.ndarray, centring: str = "") -> tuple[object, ...]:
    """The **within-engine** dedup key of a solved metric: cheap, and lossless in
    the two ways an engine's ``seen`` set can silently discard a real hypothesis.

    Both are measured defects rather than precautions, and both were found in
    ``svd`` (WP-1040) before being fixed here for ``trial_error`` too (WP-1041) —
    which is why the key lives in this module, the one place engines share.

    *One: it is scale-**dependent**.*  The obvious form ``round(af / (max|af| ·
    rtol))`` is scale invariant, and for a one-dimensional metric that is fatal
    rather than merely lossy: every cubic cell is ``(A, A, A, 0, 0, 0)``, so
    dividing by ``max|af|`` maps all of them to one key and the first candidate
    reached blocks every later one.  Measured on a clean synthetic cubic pattern:
    **0 candidates** from 72 starts that included the truth.  So the quantised
    scale goes into the key too, on a logarithmic grid of the same relative width.

    *Two: it carries the centring.*  A ``seen`` set spanning the centring loop with
    a centring-free key lets the first centring tried claim a metric while every
    later one is silently discarded — and ``P`` is first in ``centrings_for``.
    Measured on 11-BM NAC: the answer came back cubic **P** with 92
    predicted-and-absent reflections in place of the cubic **I** description of
    identical axes, which has none.  It is also what ``dedup_groups`` already says
    one rank up — two centrings of one metric are two lattices, predicting
    different numbers of lines, and the figures of merit exist to choose between
    them.  Passing ``centring=""`` is the deliberate opt-out, for a caller whose
    loop does not span centrings at all.

    This is a *pre-filter*, never the authority on whether two candidates are the
    same lattice: that is ``dedup_groups``' χ² test on the Niggli-reduced metric,
    which knows about settings and covariance and costs accordingly.
    """
    a = np.asarray(af, dtype=np.float64)
    scale = float(np.max(np.abs(a)))
    if not np.isfinite(scale) or scale <= 0.0:
        return (centring, *(0,) * (len(a) + 1))
    decade = int(np.round(np.log(scale) / np.log1p(SAME_SOLUTION_RTOL)))
    return (centring, decade,
            *np.round(a / (scale * SAME_SOLUTION_RTOL)).astype(np.int64))


def merge_engine_units(units: Sequence[EngineResult]) -> EngineResult:
    """Fold one engine's per-system unit results into the single
    :class:`EngineResult` consensus reads (WP-1042's system-major scheduler).

    The scheduler runs (engine × system) units — ``spec.systems`` restricted to
    one system per call — so a binding deadline sacrifices trailing *systems*
    for every engine equally instead of whole engines.  Consensus, and
    everything downstream of it, still wants one answer per engine, and this is
    that fold.  Everything is a union of disjoint per-system facts except the
    engine-level stats: ``candidates.raw`` is **summed** (each unit counted its
    own harvest), while ``shift_allowance_deg`` and ``seed`` are identical across
    units by construction (one spec, one quality report), so last-write-wins is
    exact for them.  Diagnostics dedup on (code, message) — every unit repeats
    the engine-level ones (``INDEX_SHIFT_ALLOWANCE``) in identical words, and N
    copies of one statement would read as N problems (the same rule
    ``consensus`` applies across engines).
    """
    if not units:
        raise ValueError("merge_engine_units needs at least one unit result")
    engines = {u.engine for u in units}
    if len(engines) > 1:
        raise ValueError(
            f"one merge per engine: got units from {sorted(engines)}")
    out = EngineResult(engine=units[0].engine)
    raw = 0.0
    for unit in units:
        out.candidates.extend(unit.candidates)
        out.systems_searched += tuple(s for s in unit.systems_searched
                                      if s not in out.systems_searched)
        out.search_complete.update(unit.search_complete)
        for key, value in unit.stats.items():
            if key == "candidates.raw":
                raw += float(value)
            else:
                out.stats[key] = value
        for diag in unit.diagnostics:
            if not any(d.code == diag.code and d.message == diag.message
                       for d in out.diagnostics):
                out.diagnostics.append(diag)
    out.stats["candidates.raw"] = raw
    return out


def dedup_groups(cands: Sequence[EngineCandidate], *, cancel=None,
                 keep: int = 0) -> list[list[EngineCandidate]]:
    """Group candidates that are the same lattice, best-fitting member first.

    WP-1020's χ² equality on the **Niggli-reduced** A..F, so a setting change is
    equality rather than an ambiguity, with each candidate's covariance carried
    into that frame by its own change of basis (WP-1518, ``reduce.reduction``)
    — but keyed within a centring, because the
    same metric with two different centrings is two different *lattices* (one
    predicts half the lines of the other) and merging them would silently drop a
    hypothesis the figures of merit are there to choose between.  The centring is
    the conventional setting's (``reduce.conventional_centring``): a prior stated
    in an A setting is the lattice an engine found as C (#2635).

    The *groups*, not just the survivors, because WP-1024's consensus needs to
    know **which engines** produced one lattice: agreement is the confidence, so
    the membership is the answer and not a by-product.  :func:`dedup_candidates`
    is this function's first column.

    **Four things a large harvest made expensive, and none changes a group**
    (WP-1509, 1519, 2415; ``fast=False`` is the plain pass, held equal to this by
    test):

    * *A raw harvest is mostly copies, and a copy is answered once.*  Sibling
      leaves refine onto the same cell bit for bit — a bethanechol dichotomy
      unit's 7000 raw candidates held 761 distinct ones and spent 18 s in
      204 634 χ² tests, a 6×6 pseudo-inverse each.  Every input a test reads is
      a function of the candidate's A..F, covariance, system and centring and
      of the group's first member, which never changes, so each (distinct
      candidate, group) verdict is computed once; the reduction likewise, once
      per distinct A..F.
    * *The volume gate is asked of the groups inside the band, not of all of
      them.*  On corundum's tetragonal unit, 5037 candidates of 4942 lattices,
      the plain loop asked it ~12 million times.  Groups are kept per (system,
      centring) sorted by volume, the band's superset is found by bisection,
      and the gate itself is still the one that decides, in creation order; a
      group of infinite volume, which the gate never refuses, is always asked.
    * *A harvest of distinct lattices still asks every band group, so the
      tests are stacked.*  That unit still spent ~29 s on 573 605 χ² tests, a
      6×6 ``pinv`` each.  One ``pinv`` over a stack of a candidate's Σ
      (``_ask_stacked``) costs a tenth of theirs, fills the verdict cache the
      walk then reads, and leaves the pass at ~7 s.  Only where ``reduce.stacked_pinv_exact`` measures
      every stacked χ² equal to the pair's own, bit for bit; elsewhere the
      pass asks one pair at a time, as before.
    * *Nearly every one of those tests is a miss one number settles.*  A
      monoclinic trial-and-error harvest of 10 718 cells asked 570 676 tests
      for 8996 matches, and ``reduce.surely_distinct`` answers all but 16 337
      from the six differences and their variances, before any pair is stacked.

    **A stop ends the walk only where the rest could not reach a shortlist
    of ``keep``** (WP-1924, #780).  The pass costs about n² over distinct
    lattices, 10.7 s at 6 819, and nothing read the token while it ran.  Once
    ``cancel`` is set, the walk ends at the first candidate indexing fewer
    lines than the first ``keep`` groups' leaders all do.  The walk goes most
    lines first and never moves an earlier group's first member, so every
    leader the full pass would add past that point indexes fewer lines than
    ``keep`` leaders already held, and :func:`rank_candidates`' pre-rank
    (most lines, then smallest volume) cannot shortlist it.  Within a line
    count the walk runs on, because the pre-rank breaks that tie on volume.
    So a deadline that fires here leaves the ranked list as it was, and an
    unset token or ``keep = 0`` changes nothing.
    """
    return _dedup_groups(cands, fast=True, cancel=cancel, keep=keep)


def _family(cand: EngineCandidate) -> str:
    """The letter a merge compares: C for every letter that names C's lattices.
    An I candidate meets a C one only where the search asked for both."""
    from .reduce import conventional_centring
    return conventional_centring(cand.system, cand.centring, c_asked=True)


def _dedup_groups(cands: Sequence[EngineCandidate], *, fast: bool,
                  cancel=None, keep: int = 0) -> list[list[EngineCandidate]]:
    """:func:`dedup_groups`, with its caches and volume index switchable."""
    from bisect import bisect_left, bisect_right
    from itertools import islice

    from .reduce import (
        _gate_inputs,
        equal_reduced,
        reduced_covariance,
        reduction,
        stacked_pinv_exact,
        surely_distinct,
    )

    #: reduce **once** per candidate, not once per comparison, and keep the map
    #: that carries the candidate's covariance into the same reduced frame
    #: (WP-1518: ``cov_af`` is in the setting the engine refined in)
    reduced: dict[bytes, tuple[np.ndarray, float, np.ndarray | None] | None] = {}
    prepared: list[tuple[EngineCandidate, np.ndarray, float, tuple,
                         np.ndarray | None]] = []
    for cand in sorted(cands, key=lambda c: (-c.n_indexed, c.fit.chi2_red)):
        af_key = np.asarray(cand.fit.af, dtype=np.float64).tobytes()
        if not fast or af_key not in reduced:
            try:
                red, t = reduction(cand.fit.af)
            except (ValueError, np.linalg.LinAlgError, RuntimeError):
                reduced[af_key] = None
            else:
                reduced[af_key] = (red, _reduced_volume(red), t)
        if reduced[af_key] is None:
            continue
        red, volume, t = reduced[af_key]
        cov = cand.fit.cov_af
        cov_key = (None if cov is None
                   else np.asarray(cov, dtype=np.float64).tobytes())
        red_cov = reduced_covariance(cov, t)
        prepared.append((cand, red, volume,
                         (af_key, cov_key, cand.system, _family(cand)),
                         red_cov,
                         _gate_inputs(red, red_cov) if fast and red_cov is not None
                         else None))

    kept: list[tuple[list[EngineCandidate], np.ndarray, float,
                     np.ndarray | None]] = []
    #: each kept group's Selling gate inputs (WP-1932), held beside ``kept`` so
    #: a stacked solve reads them rather than looking them up per pair
    kept_gates: list[np.ndarray | None] = []
    #: and the rows :func:`~.reduce.surely_distinct` reads, one per group
    screen = _ScreenRows()
    tested: dict[tuple[tuple, int], bool] = {}
    # per (system, centring): finite volumes sorted, their groups beside them,
    # and the groups whose volume is not finite
    by_volume: dict[tuple[str, str], tuple[list[float], list[int], list[int]]] = {}
    rtol = DEDUP_VOLUME_RTOL
    stacked = fast and stacked_pinv_exact()
    for cand, red, volume, key, cov, gate in prepared:
        if (keep and len(kept) >= keep
                and cand.n_indexed < kept[keep - 1][0][0].n_indexed
                and cancel is not None and bool(cancel)):
            break
        if fast:
            vols, ids, unbounded = by_volume.setdefault(
                (cand.system, _family(cand)),
                ([], [], []))
            if np.isfinite(volume) and rtol < 1.0:
                # |v − o| ≤ rtol·max(v, o) ⇔ v(1 − rtol) ≤ o ≤ v/(1 − rtol),
                # widened so rounding at either edge is left to the gate
                lo = bisect_left(vols, volume * (1.0 - rtol) * (1.0 - 1e-9))
                hi = bisect_right(vols, volume / (1.0 - rtol) * (1.0 + 1e-9))
                order = sorted(ids[lo:hi] + unbounded)
            else:
                order = sorted(ids + unbounded)
            mine = screen.row(red, cov, gate, cand.system)
            if order and cov is not None:
                order = np.asarray(order)
                order = order[~surely_distinct(mine, screen.rows[order])].tolist()
        else:
            order = range(len(kept))
        size = DEDUP_STACK_FIRST if stacked and cov is not None else 0
        for at, g in enumerate(order):
            group, other_red, _other_volume, other_cov = kept[g]
            if not _dedup_admits(cand, volume, kept[g]):
                continue
            same = tested.get((key, g)) if fast else None
            if same is None and size and other_cov is not None:
                size = _ask_stacked(cand, red, volume, key, cov,
                                    islice(order, at, None), kept, tested, size,
                                    gate=gate, kept_gates=kept_gates)
                same = tested.get((key, g))
            if same is None:
                try:
                    same, _chi2 = equal_reduced(red, other_red, cov_a=cov,
                                                cov_b=other_cov)
                except (ValueError, np.linalg.LinAlgError):
                    same = False
                if fast:
                    tested[(key, g)] = same
            if same:
                group.append(cand)
                break
        else:
            if fast:
                if np.isfinite(volume):
                    at = bisect_right(vols, volume)
                    vols.insert(at, volume)
                    ids.insert(at, len(kept))
                else:
                    unbounded.append(len(kept))
                screen.append(mine)
            kept.append(([cand], red, volume, cov))
            kept_gates.append(gate)
    return [group for group, _red, _vol, _cov in kept]


class _ScreenRows:
    """The kept groups' rows for :func:`~.reduce.surely_distinct`, one array
    that doubles as it fills, so a band is one fancy index and not a stack."""

    def __init__(self) -> None:
        self.rows = np.empty((64, 26))
        self.n = 0

    @staticmethod
    def row(red: np.ndarray, cov: np.ndarray | None,
            gate: np.ndarray | None, system: str) -> np.ndarray:
        """A..F, their variances, the Selling gate inputs.  NaN where a
        candidate has none of a kind, which the screen reads as unknown.

        A covariance that misses a direction of its system's metric counts as
        none.  Lines that fix only a combination of A..F (l = 2h throughout)
        leave one, at zero variance, and the χ² test weighs nothing there while
        a single axis still sees it (``reduce.surely_distinct``)."""
        from .reduce import spans_metric

        out = np.full(26, np.nan)
        out[:6] = red
        if cov is not None and spans_metric(cov, system):
            out[6:12] = np.diagonal(cov)
        if gate is not None:
            out[12:] = gate
        return out

    def append(self, row: np.ndarray) -> None:
        if self.n == len(self.rows):
            self.rows = np.concatenate([self.rows, np.empty_like(self.rows)])
        self.rows[self.n] = row
        self.n += 1


def _dedup_admits(cand: EngineCandidate, volume: float, entry: tuple) -> bool:
    """Whether dedup's walk asks the χ² test of ``cand`` against a kept group."""
    from .reduce import same_face_centred_lattice

    group, _red, other_volume, _cov = entry
    # volume gate first: two lattices whose reduced volumes differ by more
    # than a per-cent cannot pass a χ² test on their metrics, and this is
    # what keeps the pass from being N² pinv solves as well as N² reductions
    if abs(volume - other_volume) > DEDUP_VOLUME_RTOL * max(volume, other_volume):
        return False
    other = group[0]
    if other.system != cand.system:
        return False
    if other.centring == cand.centring:
        return True
    if _family(other) != _family(cand):
        return False
    # one letter only once both are re-set, and the metrics the χ² test reads
    # do not show which face is centred: A and C on the same axes are two lattices
    try:
        a, b = (conventional_fit(c.fit, c.system, c.centring, c_asked=True)[0]
                for c in (other, cand))
        return same_face_centred_lattice(a.af, b.af, cov_a=a.cov_af, cov_b=b.cov_af)
    except (ValueError, np.linalg.LinAlgError, RuntimeError):
        return False


def _ask_stacked(cand: EngineCandidate, red: np.ndarray, volume: float,
                 key: tuple, cov: np.ndarray, ahead: Iterable[int],
                 kept: list, tested: dict, size: int, *,
                 gate: np.ndarray | None = None,
                 kept_gates: list | None = None) -> int:
    """Cache the verdicts of the next ``size`` tests dedup's walk would ask
    of ``cand``, from one stacked solve (WP-1519).  Returns the next stack's
    size, four times this one, or 0 once a stack has raised.

    ``ahead`` is the walk's order from the group it is at, so the stack takes
    the tests the walk would ask next, one pair at a time, and the walk reads
    them back and stops at the first match in creation order, as it did.
    Tests past that match are wasted work, never changed answers, because the
    walk calls this only where ``reduce.stacked_pinv_exact`` says each stacked
    verdict is the pair's own.  A group without a covariance is not stacked,
    and after a stack raises the walk asks the rest one pair at a time.
    """
    from .reduce import equal_reduced_many

    batch = []
    for g in ahead:
        if len(batch) == size:
            break
        if (kept[g][3] is not None and (key, g) not in tested
                and _dedup_admits(cand, volume, kept[g])):
            batch.append(g)
    gates = None
    if gate is not None and kept_gates is not None:
        theirs = [kept_gates[g] for g in batch]
        if all(t is not None for t in theirs):
            gates = (gate, theirs)
    try:
        answers = equal_reduced_many(red, [kept[g][1] for g in batch], cov_a=cov,
                                     covs_b=[kept[g][3] for g in batch], gates=gates)
    except (ValueError, np.linalg.LinAlgError):
        return 0
    for g, (same, _chi2) in zip(batch, answers):
        tested[(key, g)] = same
    return 4 * size


def dedup_candidates(cands: Sequence[EngineCandidate], *, cancel=None,
                     keep: int = 0) -> list[EngineCandidate]:
    """The best-fitting member of each distinct lattice — :func:`dedup_groups`
    with the membership dropped."""
    return [group[0] for group in dedup_groups(cands, cancel=cancel, keep=keep)]


class UnitSearch(NamedTuple):
    """What one (engine × system) search loop hands back to its engine."""

    found: list[EngineCandidate]
    stats: dict[str, float]
    #: the domain was exhausted; ``False`` for a clock cut and for a size cap
    complete: bool
    #: the budget (or the token it carries) stopped the loop with work left.
    #: Recorded where it happened: a unit a size cap ended may pass its budget
    #: afterwards, and more time changes nothing for it (Mike, #1059)
    cut: bool = False
    #: ``found`` is exactly the last :func:`dedup_harvest` output, so
    #: :func:`rank_candidates` need not walk it again (``deduped``)
    deduped: bool = False


class _BudgetStop:
    """A ``cancel=`` that reads ``budget`` and remembers having answered yes."""

    __slots__ = ("budget", "stopped")

    def __init__(self, budget: Budget) -> None:
        self.budget = budget
        self.stopped = False

    def __bool__(self) -> bool:
        self.stopped = self.stopped or self.budget.expired()
        return self.stopped


def dedup_harvest(found: Sequence[EngineCandidate], spec: SearchSpec,
                  budget: Budget) -> tuple[list[EngineCandidate], bool]:
    """:func:`dedup_candidates` inside a unit's loop, stopped by its budget:
    ``(survivors, cut)``.

    One pass over a large harvest read no clock and took 24.6 CPU seconds on
    12 161 raw candidates (bethanechol set F, monoclinic, manual mode; WP-2383).
    Once ``budget`` has expired the walk ends where :func:`dedup_groups` says a
    stop may, with ``keep`` the shortlist :func:`rank_candidates` takes of a
    unit's pool, so the list a cut unit returns ranks as the full pass's would.

    ``cut`` says whether the walk was stopped.  Reading the budget afterwards
    cannot: a pass that finished late lost nothing, and a unit whose last work
    it was has searched its whole domain (Mike, #1059, 2026-12-22).  A cut list
    is short of lattices, so there the unit returns and reports itself
    incomplete.
    """
    pool = spec.engine_pool()
    # rank_candidates' own default, read off it so the two cannot drift apart
    shortlist = rank_candidates.__kwdefaults__["shortlist"]
    # :func:`dedup_groups` ends its walk on the first yes and asks nothing after
    stop = _BudgetStop(budget)
    return dedup_candidates(found, cancel=stop, keep=shortlist * pool), stop.stopped


def _reduced_volume(red: np.ndarray) -> float:
    from .qspace import gstar_from_af
    det = float(np.linalg.det(gstar_from_af(red)))
    return det ** -0.5 if det > 0.0 else float("inf")


def rank_candidates(cands: Sequence[EngineCandidate], peaks: PeakList, *,
                    k_sigma: float = MATCH_SIGMA,
                    n_unindexed: int = 0,
                    max_candidates: int = DEFAULT_MAX_CANDIDATES,
                    shortlist: int | None = 4,
                    q_match: np.ndarray | None = None,
                    deduped: bool = False,
                    cancel=None) -> list[EngineCandidate]:
    """Dedup, score with the FoM panel, and rank by **agreement, then** Borda.

    **Ranking happens here rather than in each engine, and it is not on a
    member.**  ``indexed_fraction`` alone put a 390-line wrong phase above the
    truth on this repo's own data (``fom.py``); on synthetic data the same shape
    appears as supercells, which index every observed line *exactly* and so tie
    the truth on every forward-looking figure — they lose only on
    ``predicted_seen_fraction``, and only a panel sees that.

    **Whether two engines found a lattice outranks every figure of merit**
    (WP-1046, :func:`corroborated`), and this is the package's own doctrine
    applied to the order rather than only to the verdict: ``grade`` floors a
    candidate below :data:`MIN_AGREEMENT` engines at ``low`` before a single
    caveat is consulted, so a list ranked on the panel alone routinely put
    candidates the gate refuses to promote above the one it could.  Measured:
    on the GSAS-II fluorapatite pattern over all seven systems, the six
    candidates above the truth were ``trial_error``-only while the truth was
    found by all three engines; on bethanechol sets F and Db the candidate
    displacing the truth was ``svd``-only.  It is not a panel member and not a
    weighting — WP-1041 measured and refuted the aggregates, and every one of
    those refutations stands.  Two properties earn it the primary position:
    corroboration does not depend on which *other* candidates exist, so unlike
    Borda it cannot be moved by the size of the pool (the whole subject of
    WP-1046); and it is **inert** inside an engine, where every candidate
    carries the same ``found_by`` and the order is the panel's exactly as
    before.  It is deliberately **binary** — a third finder buys nothing, and
    :func:`corroborated` carries the measurement that says why.

    The panel costs a reflection enumeration per candidate, so a cheap pre-rank
    picks the shortlist: **most indexed lines first, then smallest volume**. That
    order is conservative in the direction that matters — a supercell can tie the
    truth on lines indexed but never beat it, and it is larger by construction,
    so the truth cannot be shortlisted out by its own supercell.

    ``shortlist=None`` scores **every** deduped candidate, and that is what
    :func:`~rietx.indexing.consensus.consensus` passes (WP-1046).  The
    pre-rank exists to bound an engine's *unbounded* harvest — a monoclinic
    trial-and-error unit measured 1890 raw candidates — and consensus has no
    such harvest: what reaches it is already bounded by
    :meth:`SearchSpec.engine_pool` per unit.  Leaving the multiplier in place
    there tied the panel's reach to the number the answer *reports*, which is
    the defect this WP is about, one layer up and in a cheaper disguise: at
    ``max_candidates = 12`` only 48 of a 260-lattice merge were scored at all,
    and on bethanechol set F the published lattice was not among them.  Its
    conservatism does not transfer either — the pre-rank is safe against a
    candidate's *own* supercell, not against a hundred unrelated low-symmetry
    cells that index more lines than the truth does.

    ``q_match`` is the σ(Q) the *search* matched with — pass the same array the
    engine assigned lines with, or the panel judges these candidates by a window
    they were never selected under (:func:`~rietx.indexing.fom.fom_panel`).

    ``cancel`` reaches the dedup only, which once it is set stops where the
    rest could not reach the shortlist (:func:`dedup_groups`), so the list
    returned is the one an unstopped pass returns.  It is not read with no
    shortlist, where every candidate is owed a score, nor when a candidate is
    corroborated, since the dedup's walk does not order on agreement.
    """
    n_unindexed = _panel_trim(n_unindexed)
    # ``deduped``: the caller's list is exactly what :func:`dedup_candidates`
    # just returned, and a second pass over that is the identity — the survivors
    # come back in the same (stable) order, each meets the same first members in
    # the same deterministic tests, and none matched one then.  Measured on
    # corundum's tetragonal unit, the repeat was 53.6 s of a 303 s unit (WP-1509)
    cap = (None if shortlist is None
           else max(shortlist * max_candidates, max_candidates))
    if deduped:
        kept = list(cands)
    else:
        stoppable = cap is not None and not any(corroborated(c) for c in cands)
        kept = dedup_candidates(cands, cancel=cancel if stoppable else None,
                                keep=cap or 0)
    # agreement leads the cheap pre-rank too: a candidate cut here never reaches
    # the panel, so applying the key only to the final sort would leave the same
    # truncation deciding an order it is not entitled to decide
    kept.sort(key=lambda c: (not corroborated(c), -c.n_indexed, c.volume))
    if cap is not None:
        kept = kept[:cap]
    if not kept:
        return []
    for cand in kept:
        cand.fom = _panel_for(cand, peaks, k_sigma, n_unindexed, q_match)
    scored = [c for c in kept if c.fom]
    unscored = [c for c in kept if not c.fom]
    if scored:
        from .fom import borda_scores
        scores = borda_scores([c.fom for c in scored])
        scored = [c for _a, _s, _i, c in sorted(
            ((not corroborated(c), -float(s), i, c)
             for i, (s, c) in enumerate(zip(scores, scored))))]
    return (scored + unscored)[:max_candidates]


def corroborated(cand: EngineCandidate) -> bool:
    """Do at least :data:`MIN_AGREEMENT` engines stand behind this lattice?

    :func:`rank_candidates`'s first key, and **binary on purpose** (WP-1046).
    The count itself is not a comparable quantity across crystal systems: the
    engines' reach differs by system, so three of them meet in a cheap
    orthorhombic domain while only two ever reach an expensive monoclinic one,
    and ranking on the *count* rewards the easy system rather than the better
    answer.  Measured, and it is not subtle — on bethanechol sets Bb, Db, E and
    F in the paper's default mode, an orthorhombic cell found by all three
    engines led every list while the published monoclinic truth, found by two,
    fell to ranks 5, 3, 9 and 8; sets whose truth had been first.

    The one statement that *is* comparable is the one the gate already makes:
    :func:`~rietx.indexing.consensus.grade` floors a candidate below
    :data:`MIN_AGREEMENT` at ``low`` before any caveat is read, everywhere, in
    every system.  So the ranking mirrors exactly that boundary and no more —
    within a tier the panel decides, as it always did.
    """
    return agreement(cand) >= MIN_AGREEMENT


def agreement(cand: EngineCandidate) -> int:
    """Distinct **engines** behind this lattice.

    ``found_by`` is empty until :func:`~rietx.indexing.consensus.consensus`
    merges, and an unmerged candidate stands on its own engine, so this is 1
    everywhere inside a search: the key is **inert** there by construction
    rather than by a caller remembering to switch it off.

    :data:`PRIOR_FINDER` is **excluded**, and that is WP-1045's rule kept
    structural rather than re-argued: a prior steers and never gates, so a
    stated cell an engine also found must not outrank a lattice two engines
    reached — "a wrong prior changes no rank" has to survive the ranking key
    changing under it.
    """
    return _engines_behind(cand.found_by) or 1


def _engines_behind(found_by: Sequence[str]) -> int:
    """Distinct engines in a ``found_by`` list, :data:`PRIOR_FINDER` excluded.

    The one count both agreement readers take: :func:`agreement` (the
    ranking's first key) and :func:`~rietx.indexing.consensus.grade` (the
    gate's ``MIN_AGREEMENT`` floor).  A stated cell is not an independent
    search, so it corroborates a lattice and never lifts it (WP-1003 § E;
    WP-2082, #1308, where it lifted a prior's primitive lattice to
    ``medium`` above the planted F lattice at ``low``).
    """
    return len({f for f in found_by if f != PRIOR_FINDER})


def _peak_fwhm(peaks: PeakList) -> np.ndarray:
    """The usable lines' fitted widths (°2θ): they put the panel's reversed
    member at the resolution (C3), and every route that builds a panel passes
    them, so a candidate is scored on one definition of *seen*."""
    return np.array([p.fwhm for p in peaks.usable()], dtype=np.float64)


def _panel_for(cand: EngineCandidate, peaks: PeakList, k_sigma: float,
               n_unindexed: int = 0, q_match: np.ndarray | None = None):
    tt_esd = peaks.two_theta_esd()
    q, tt = scored_positions(peaks, cand.fit)
    tt_max = float(np.max(tt)) if len(tt) else 90.0
    if not reflection_ceiling_ok(cand.cell, peaks.wavelength, tt_max):
        return []
    try:
        return fom_panel(q, peaks.q_esd(), peaks.intensity(), tt, tt_esd,
                         cand.cell, cand.system, cand.centring, peaks.wavelength,
                         k_sigma=k_sigma, n_unindexed=n_unindexed,
                         q_match=q_match, fwhm_obs=_peak_fwhm(peaks))
    except (ValueError, RuntimeError):
        return []


#: ``INDEX_SEARCH_INCOMPLETE``'s remedy for a unit its own ``budget_seconds``
#: stopped; :func:`shared_unit_advice` replaces it where the unit ran on its
#: share of a ceiling, which a larger ``budget_seconds`` does not raise.
_PER_SYSTEM_ADVICE = ("Raise budget_seconds, or narrow the search with a "
                      "smaller max_volume or a shorter d-axis range.")


def unit_share_seconds(search_seconds: float | None,
                       n_engines: int) -> float | None:
    """The most one (engine × system) unit may spend under a ceiling (#1374).

    ``search_seconds`` is the search's part of the declared
    ``total_budget_seconds``: the whole ceiling, or the ceiling less
    :data:`VALIDATION_RESERVE_FRACTION` when validation is going to run.  Each
    unit runs for at most ``min(budget_seconds, search_seconds / n_engines)``,
    so one unit that does not finish leaves the other engines their time on
    the same system.  Before this, a caller who raised ``budget_seconds`` to
    the ceiling let the first unfinished unit hold all of it: on #780's
    monoclinic list dichotomy's unit held the ceiling and svd and trial_error
    never started, and over all seven systems svd's orthorhombic unit held it
    and the run returned no candidate.  On #1374's 15 synthetic rows (three
    lists, one system or all seven, ceilings of 30, 60 and 120 s of CPU) the
    share was never worse than a unit budget equal to the ceiling; it found the
    cell in 3 of the 5 rows that returned nothing and added a finder in 9 of
    the other 10.  Measured on synthetic lists only, untested beyond them.

    ``None`` with no ceiling, where ``budget_seconds`` alone bounds a unit.
    The default 30 s slice sits under the share of the ``quick`` ceiling
    (120 s less the reserve, over three engines: 34 s), so a default run is
    unchanged.  A caller who wants one engine's exhaustive answer inside one
    ceiling names that engine, and its share is the whole search time.
    Ruled by the maintainer on 2026-11-17 (#1373, #1374).
    """
    if search_seconds is None or n_engines < 1:
        return None
    return float(search_seconds) / n_engines


def shared_unit_advice(diag: Diagnostic, share: float,
                       n_engines: int) -> Diagnostic:
    """``INDEX_SEARCH_INCOMPLETE`` for a unit that ran on its share of a
    ceiling (:func:`unit_share_seconds`): the per-system remedy names the
    ceiling and the engine count, since raising ``budget_seconds`` past the
    share changes nothing.  Any other diagnostic comes back unchanged."""
    if diag.code != "INDEX_SEARCH_INCOMPLETE" or not diag.suggestion \
            or _PER_SYSTEM_ADVICE not in diag.suggestion:
        return diag
    advice = (f"Each unit's {share:.4g} s is the ceiling's search time shared "
              f"over {n_engines} engines, so raise total_budget_seconds or name "
              "fewer engines, or narrow the search with a smaller max_volume "
              "or a shorter d-axis range.")
    return diag.model_copy(update={
        "suggestion": diag.suggestion.replace(_PER_SYSTEM_ADVICE, advice)})


def incomplete_diagnostic(engine: str, systems: Sequence[str],
                          seconds: float,
                          capped: Sequence[str] = (),
                          stopped: Sequence[str] = (), *,
                          unentered: Mapping[str, Sequence[str]] | None = None
                          ) -> Diagnostic:
    """``INDEX_SEARCH_INCOMPLETE`` — a searched domain was not exhausted.

    Its whole content is that a *negative* result from these systems is not
    evidence: an exhaustive engine's silence means "no such cell" only when it
    finished.

    **Three causes, each with its own remedy** (WP-1449).  ``systems`` ran out
    of their own per-system ``budget_seconds``.  ``capped`` outgrew a size cap
    on the grid or the trial set, where more time changes nothing: measured on
    11-BM NAC, the dichotomy explored 0 boxes in 0.26 s and this message said it
    had not finished within 300 s.  ``stopped`` were cut by the cancel token,
    which is the run's ``total_budget_seconds`` ceiling or the caller's own
    stop, so a larger ``budget_seconds`` changes nothing there either.  The
    engines file each unit by what was true when it returned.

    ``unentered`` maps a stopped system to the centrings its unit never
    entered (``trial_error``'s ``reached.<centring>`` stats at 0.0, #1586):
    a unit runs its centrings in order and is cut in the last one it entered,
    so a cell with one of these cannot be among its candidates, whatever the
    cause.  The message names them per system (#2242's follow-up); an engine
    that does not search centrings one at a time passes none.
    """
    parts = []
    if systems:
        parts.append(f"did not finish {', '.join(systems)} within {seconds:g} s "
                     "per system")
    if capped:
        parts.append(f"outgrew a size cap on {', '.join(capped)}")
    if stopped:
        parts.append(f"was stopped on {', '.join(stopped)} by the run's ceiling "
                     "or a cancel")
    # ``where`` keeps the search order it had before the causes were split
    everything = sorted([*systems, *capped, *stopped],
                        key=lambda s: (SYSTEM_ORDER.index(s)
                                       if s in SYSTEM_ORDER else len(SYSTEM_ORDER)))
    dof = ", ".join(f"{s} {METRIC_DOF[s]}" for s in everything if s in METRIC_DOF)
    advice = []
    if systems:
        advice.append(_PER_SYSTEM_ADVICE)
    if capped:
        advice.append(f"Narrow the search on {', '.join(capped)} with a smaller "
                      "max_volume, a shorter d-axis range or a peak list ending "
                      "at a lower angle, since more time changes nothing there.")
    if stopped:
        advice.append(f"Raise total_budget_seconds, or narrow the search on "
                      f"{', '.join(stopped)}. INDEX_BUDGET_EXHAUSTED names what "
                      "the ceiling left.")
    unentered = unentered or {}
    never = "".join(
        f" On {system} it never entered "
        + (f"centring {left[0]}, so a cell with that centring"
           if len(left) == 1 else
           f"centrings {', '.join(left)}, so a cell with one of them")
        + " cannot be among its candidates."
        for system in everything for left in [list(unentered.get(system, ()))]
        if left)
    return Diagnostic(
        level="warning", code="INDEX_SEARCH_INCOMPLETE",
        message=f"The {engine} search {' and '.join(parts)}.{never}",
        where=everything,
        suggestion=(" ".join(advice) + " Cost grows with the metric degrees "
                    f"of freedom ({dof})."))


def candidates_truncated_diagnostic(n_merged: int, n_reported: int,
                                    pool_capped: Sequence[str] = (),
                                    pool: int = 0, *,
                                    unreported_firsts: Sequence[
                                        tuple[str, bool]] = (),
                                    ) -> Diagnostic:
    """``INDEX_CANDIDATES_TRUNCATED`` — what the reported list left out.

    Three clauses.  The **merge**
    truncation is exact: consensus ranked ``n_merged`` distinct lattices and
    reports the first ``n_reported``, so the difference is a count.  The
    **pool** clause is a flag, not a count: a unit that returned a full
    :meth:`SearchSpec.engine_pool` may have had more distinct lattices behind
    it, and how many is not known without deduplicating a harvest the search
    already discarded — so it names the (engine, system) units it happened to
    and claims nothing about the size.  Under the system-major scheduler a unit
    *is* one system, so that label is exact on the path ``index_pattern`` takes;
    a direct multi-system engine call truncates one pooled harvest and names
    every system it searched, because attributing the cut to one of them would
    be a guess.

    The **first-cell** clause (WP-2112) names each ``engine:system`` unit whose
    own rank 1 is not in the reported list, as ``unreported_firsts`` pairs of
    label and "found by that engine alone", one pair a unit.  ``where`` holds
    the union of both clauses' labels, pool-capped units first, each unit once.
    The count
    cannot say this,
    because corroboration sorts every cell one engine found below every cell
    two found (:func:`corroborated`): a list filled by corroborated cells cuts
    a whole tier, and the tier is where an engine's lone first choice sits.  It
    names and does not seat: a seat would outrank the corroboration key, and on
    the indexing acceptance lists and bethanechol none of the 72 cells it would
    have seated was a published lattice (WP-2112's handover).

    Info, not a warning.  A bounded reported list is the design (a whole-pattern
    validation is priced per candidate), and this exists because a cap that
    says nothing reads as "everything was considered" — the no-silent-caps rule
    one rank up.  Since WP-1046 the layer that truncates is also the layer
    whose ranking the design calls authoritative; before it, the units
    truncated first and that was the defect this code now reports rather than
    hides.
    """
    parts = []
    if n_merged > n_reported:
        parts.append(f"{n_merged} distinct lattices were merged and the "
                     f"reported list holds the top {n_reported}, so "
                     f"{n_merged - n_reported} ranked below it.")
    if pool_capped:
        parts.append(f"{', '.join(pool_capped)} returned a full pool of "
                     f"{pool}, so more may have been found there than were "
                     "handed to the merge.")
    alone = [label for label, sole in unreported_firsts if sole]
    shared = [label for label, sole in unreported_firsts if not sole]
    if alone:
        parts.append(
            f"The first cell of {', '.join(alone)} was found by that engine "
            "alone and is not in the list." if len(alone) == 1 else
            f"The first cells of {', '.join(alone)} were each found by their "
            "engine alone and are not in the list.")
    if shared:
        parts.append(
            f"The first cell of {', '.join(shared)}, found by another engine "
            "too, is not in the list." if len(shared) == 1 else
            f"The first cells of {', '.join(shared)}, each found by another "
            "engine too, are not in the list.")
    where = list(pool_capped)
    where += [label for label, _sole in unreported_firsts if label not in where]
    return Diagnostic(
        level="info", code="INDEX_CANDIDATES_TRUNCATED",
        message=" ".join(parts) if parts else "Nothing was truncated.",
        where=where,
        suggestion=("Raise max_candidates to report more of the ranking. It "
                    "also raises the per-unit pool."))


def single_engine_diagnostic(name: str) -> Diagnostic:
    """``INDEX_SINGLE_ENGINE`` — one engine ran, so ``low`` means something else.

    A **diagnostic, not a caveat**, and the distinction is structural (WP-1042):
    ``grade`` returns ``low`` whenever fewer than two engines stand behind a
    candidate, so every candidate of a one-engine run is ``low`` before any
    caveat is consulted — a *capping* caveat could not explain a floor the
    grade produces itself.  This statement is result-level: it tells the reader
    that ``low`` here means "unconfirmed by construction", not "refuted".
    """
    return Diagnostic(
        level="info", code="INDEX_SINGLE_ENGINE",
        message=(f"Only the {name} engine ran, so every candidate grades low "
                 "(fewer than two finders)."),
        where=[f"engines: {name}"],
        suggestion="Run the default engine set for a graded answer.")


def budget_exhausted_diagnostic(total_seconds: float,
                                engines_not_run: Sequence[str],
                                systems_truncated: Sequence[str],
                                systems_not_reached: Sequence[str],
                                candidates_not_validated: int,
                                unit_share: float | None = None,
                                n_engines: int = 0) -> Diagnostic:
    """``INDEX_BUDGET_EXHAUSTED`` — the declared whole-run ceiling bound.

    Written only when the *clock* stopped the run
    (:meth:`Deadline.cancelled_by_user` is false): a user cancellation is not a
    statement about the budget.  Its whole content is the three-state reading of
    ``systems_searched`` — a system searched to completion said something, a
    truncated one said less, and one never reached said nothing at all — plus
    the candidates whose validation never ran (they read ``not_validated``,
    which is the honest cap, never ``validation_failed``).  Until WP-2011 a
    validation fit could also run out of its equal slice with the run's clock
    unspent, and a second message said so; the fits now run on the run's
    clock, so a cancelled fit means the ceiling bound.

    ``unit_share`` is the share each (engine × system) unit ran on
    (:func:`unit_share_seconds`), passed only where it was below the caller's
    ``budget_seconds``; the suggestion then says so in one sentence, because
    there a longer ``budget_seconds`` buys nothing and fewer engines do.
    """
    where = []
    if engines_not_run:
        where.append("engines not run: " + ", ".join(engines_not_run))
    if systems_truncated:
        where.append("truncated: " + ", ".join(systems_truncated))
    if systems_not_reached:
        where.append("not reached: " + ", ".join(systems_not_reached))
    if candidates_not_validated:
        where.append(f"{candidates_not_validated} candidate(s) not validated")
    suggestion = ("Read systems_searched and search_complete before you "
                  "treat an absence as evidence. Raise total_budget_seconds, "
                  "or narrow systems= to where the answer can live.")
    if unit_share is not None:
        suggestion += (f" Each engine's unit on one crystal system ran at most "
                       f"{unit_share:.4g} s, the search's part of the ceiling "
                       f"shared over {n_engines} engines, so naming fewer "
                       "engines gives each one more.")
    return Diagnostic(
        level="warning", code="INDEX_BUDGET_EXHAUSTED",
        message=(f"The run hit its declared ceiling of {total_seconds:g} s, "
                 "so the answer covers what was reached."),
        where=where,
        suggestion=suggestion)


# ----------------------------------------------------------------------
# Search presets (WP-1042)
# ----------------------------------------------------------------------
#: Whole-run ceiling (seconds) the ``quick`` preset fills into
#: ``SearchSpec.total_budget_seconds`` when the caller has not declared one.
#: Chosen from the task-0 re-measure under the system-major scheduler
#: (WP-1042 handover, darwin/arm64 M4, ``[dev,jax,torch]`` venv): graded per-system
#: shortlists stream 0.5-35 s in across the known-cell corpus, so the ceiling
#: is not what makes the default responsive — streaming is — and its job is
#: the other end: bounding the newly searchable short lists (a 15-line list
#: used to hang a GUI click for minutes, and quick-fluorite now finishes
#: whole at ~115 s) and the unbudgeted validation tail.  Measured under this
#: value, the six corpus quick runs land at 115-126 s wall (ceiling +
#: cooperative granularity), the truth's own system completes inside the
#: ceiling on every one, and what a binding ceiling cuts is the trailing
#: low-symmetry systems — loudly (``INDEX_BUDGET_EXHAUSTED``), the documented
#: cost of cheapest-first ordering.  The starvation this used to carry — on
#: the heavier patterns the search consumed the whole ceiling and validation
#: got **no** fits — is why :data:`VALIDATION_RESERVE_FRACTION` exists
#: (WP-1045): the search now stops a reserve early whenever validation is
#: going to run, so the first click's shortlist arrives whole-profile-checked.
QUICK_TOTAL_BUDGET_SECONDS = 120.0
#: The preset ``index_pattern`` resolves when the caller names none.
DEFAULT_SEARCH_PRESET = "quick"

#: Fraction of a whole-run ceiling the *search* may not consume when
#: Pawley validation is going to run — the validation reserve
#: (WP-1045).  Measured before it existed: on three heavy qarr patterns
#: (corundum, zincite, brucite) the search consumed the full 120 s ceiling on
#: every run and validation got **zero** fits, while a validation fit costs
#: 0.3–1.9 s and a trailing search *system* costs 11–60 s.  8 % (9.6 s at the
#: default ceiling) covers the measured worst checked shortlist (3 × 1.9 s)
#: with margin for the equal-slice arithmetic, and costs at most a sixth of
#: one trailing system — and the deferred ambiguity pass runs on whatever the
#: fits leave, because validation is the mandatory check and the enumeration
#: is the one the gate already reads conservatively when unasked.  Scheduling
#: within the ceiling, never a change to it: the run still ends at
#: ``total_budget_seconds``, the search merely stops early enough that
#: "validated by a whole-pattern fit" is part of the first click's answer rather than the
#: rerun's.  No reserve when nothing will validate (``validate=False`` or no
#: pattern): the search keeps every second.
#:
#: **15 % since WP-2011.**  8 % had stopped reaching validation: consensus came
#: to score every merged candidate's figure-of-merit panel (WP-1046), and that
#: scoring, with the same scoring in the last search unit after its clock fired,
#: spent the whole 9.6 s on 11-BM NAC (4 s overrun, 6.5 s consensus), so under
#: Pawley no fit started.  At 15 % (18 s) NAC's true cell validated on both
#: specs measured, cheapest first; at 8, 15 and 20 % the lab patterns (zircon, FAP,
#: corundum, LaB6) validated every checked cell either way, searching the same
#: systems.  What 15 % cost: NAC's default spec no longer reached orthorhombic.
#:
#: **WP-2063 cut what spends it, and left the value.**  The panel scores the
#: same answer 5.3× cheaper in consensus and 3.3-8.8× in a unit (thread CPU,
#: NAC's captured calls replayed on both trees, digests equal), so on NAC's
#: 80-panel merge about 1-2 s of the 18 s goes before the first fit, where
#: 10.5 s did.  Swept at 8, 10 and 15 %, three interleaved ``quick`` runs
#: each (2026-11-02, load 4-9 of 10 cores): NAC's true cell validated on every
#: run at every value, and no value changed the systems searched, the
#: candidates or their ranking on NAC or the four lab sets.  What 8 % lost is
#: NAC's top-ranked candidate's fit, cancelled on every run, and the true
#: cell's fit kept a 2 s margin.  So the value stays (``docs/wp/2063-*.md``).
VALIDATION_RESERVE_FRACTION = 0.15

#: name → the whole-run ceiling it fills in (``None`` = unbounded, today's
#: pre-WP-1042 behaviour).  Held in bijection with :data:`SEARCH_PRESET_INFO`
#: by a meta-test (the ``PLAN_PRESETS``/``PLAN_INFO`` pattern), and quoted live
#: by ``capabilities()`` and the agent schema — never restated.
SEARCH_PRESETS: dict[str, float | None] = {
    "quick": QUICK_TOTAL_BUDGET_SECONDS,
    "full": None,
}


@dataclass(frozen=True)
class SearchPresetInfo:
    """What a search preset is for, in the words a chooser needs.

    The ``PLAN_INFO`` pattern one registry over: beside the registry rather
    than in a UI or a docs page, because every consumer needs the same facts
    and a preset added without a row here is a preset nobody can be told when
    to use.  ``typical_seconds`` is **measured** (the WP-1042 task-0 corpus
    re-measure; dated history in the v1.0 appendix diary) and must be
    re-measured when the default protocol changes; the worst case is stated in
    ``description`` because it is a different *kind* of number per preset — a
    bounded preset's worst case is its own ceiling plus
    :data:`CEILING_GRANULARITY_SECONDS`, an unbounded one's is
    :func:`estimate_ceiling`'s spec arithmetic.
    """

    title: str
    description: str
    when_to_use: str
    typical_seconds: tuple[float, float]


SEARCH_PRESET_INFO: dict[str, SearchPresetInfo] = {
    "quick": SearchPresetInfo(
        title="Quick (default)",
        description=(
            "All registered engines, all requested systems in SYSTEM_ORDER, "
            "with a whole-run ceiling of "
            f"{QUICK_TOTAL_BUDGET_SECONDS:g} s covering search, probe and "
            "validation — the worst case is that ceiling plus one "
            "cooperative-check granularity.  Nothing is narrowed: no engine "
            "dropped, no system dropped, no search box shrunk.  A run that "
            "hits the ceiling reports what was truncated or not reached "
            "(INDEX_BUDGET_EXHAUSTED) rather than having silently searched "
            "less, and what a binding ceiling cuts is the trailing "
            "low-symmetry systems — the documented cost of cheapest-first "
            "ordering."),
        when_to_use=(
            "the default: a first look at anything, and every interactive "
            "call — the graded shortlist for completed systems streams "
            "seconds in, and the ceiling keeps a short or pathological list "
            "from hanging the run"),
        typical_seconds=(1.0, 126.0),
    ),
    "full": SearchPresetInfo(
        title="Full (no ceiling)",
        description=(
            "The same engines and systems with no whole-run ceiling — only "
            "the per-(engine × system) budget_seconds bounds the search, so "
            "the worst case is estimate_ceiling()'s arithmetic on the spec "
            "and validation runs unbudgeted.  This is the pre-1.0 default "
            "behaviour."),
        when_to_use=(
            "when a quick run reported truncated or not-reached systems (or "
            "candidates not validated) and the answer may live there — "
            "typically low-symmetry searches, which are irreducibly slow"),
        typical_seconds=(4.0, 440.0),
    ),
}


# ----------------------------------------------------------------------
# The ceiling a caller can compute before running (WP-1037)
# ----------------------------------------------------------------------
#: Engines whose worst-case cost :func:`estimate_ceiling` models.  All three take
#: ``budget_seconds`` per system as a hard per-system ceiling, and trial_error
#: adds the dominant-zone probe.  A registered engine that is not in this set
#: comes back in ``CeilingEstimate.unmodelled`` rather than silently costing zero.
#:
#: ``svd`` is in here rather than unmodelled because its ladder reads the budget
#: between volume rungs and its trim retry (WP-1040) shares the **same** Budget
#: object as the search — a second one would have made the engine cost
#: 2·``budget_seconds`` per system and quietly falsified this whole arithmetic.
MODELLED_ENGINES: frozenset[str] = frozenset({"dichotomy", "svd", "trial_error"})

#: Measured seconds per validation fit (Le Bail then) on the eight-dataset known-cell
#: corpus (WP-1037 task 0, darwin/arm64 M4): 0.6–8.5 s on single-phase lab and
#: synchrotron patterns, 44 s on the round-robin three-phase mixture.  A
#: **measurement, not arithmetic** — Le Bail cost scales with the pattern's
#: channel count and the candidate's reflection count, and no budget bounds it
#: unless ``total_budget_seconds`` is declared — which is why the estimate
#: carries it as an explicitly uncertain range instead of folding a guess into
#: the worst case.  It is also why the term matters at all: on the FAP tutorial
#: pattern validation was 74 s of an 84 s run — eight fits, none budgeted.
#: **Measured for Le Bail, kept for Pawley** (WP-2011).  The Pawley fit costs
#: about the same on the lab patterns and 3-5× more on 11-BM NAC: 5.4 s
#: for its 837 reflections and 25 s for the 1668 of its primitive
#: description, on a quiet machine.  Under another session's load that last
#: fit took 33-107 s against Le Bail's 4-9 s, so on a shared machine the top
#: of this range is not a bound.  The 44 s fit was cpd-1a's, and that
#: pattern returns no candidate on the WP-2011 tree.
MEASURED_VALIDATION_SECONDS: tuple[float, float] = (0.6, 44.0)

#: Measured wall clock of a whole **unbounded** (``preset="full"``) run on the
#: acceptance-protocol corpus (re-measured WP-1042 task 0, three engines,
#: system-major scheduler, darwin/arm64 M4 ``[dev,jax,torch]``): runs that actually
#: search land in this band — the top of it is corundum, whose dichotomy units
#: alone now cost 77-200 s per system — and the abstaining runs finish under a
#: second.  Quoted beside the arithmetic worst case because the two differ by
#: ~3-100× and a ceiling ten times the typical gets ignored.  The ``quick``
#: default does not live in this band: its ceiling bounds the whole run at
#: ``QUICK_TOTAL_BUDGET_SECONDS`` plus one cooperative granularity.
MEASURED_TYPICAL_SECONDS: tuple[float, float] = (4.0, 440.0)

#: How far past a declared ceiling a run can land: the longest stretch between
#: cooperative reads of the deadline.  In the searches that is one box or one
#: solve (well under a second); the two long poles are **consensus** — ranking,
#: panel scoring and ambiguity enumeration run after the search loop with no
#: token reads, measured ~3.6 s past a binding ceiling on a 30-line synthetic —
#: and the validation fit, whose token is read between residual evaluations but
#: whose per-stage model compile is not interruptible (seconds on a dense lab
#: pattern).  Verified by the acceptance run: ``--total-budget 60`` must finish
#: within 60 s plus one of these.
CEILING_GRANULARITY_SECONDS = 10.0


@dataclass(frozen=True)
class CeilingEstimate:
    """The pre-run answer to "how long can this take" — and what kind of answer
    each field is.

    ``search_seconds`` and ``probe_seconds`` are **arithmetic on the spec, not a
    timing prediction**: per-system budgets are hard ceilings the engines
    enforce, so their sum is a bound that holds by construction, on any
    machine.  The validation term is the weak one and wears no arithmetic
    clothes: ``validation_seconds_each`` is a measured range
    (:data:`MEASURED_VALIDATION_SECONDS`), because a validation fit has no budget
    of its own and its cost is a property of the data.  ``typical_seconds``
    (:data:`MEASURED_TYPICAL_SECONDS`) is why the worst case should not be read
    as an ETA: searches finish their systems early far more often than not.
    """

    search_seconds: float
    probe_seconds: float
    validation_calls: int
    validation_seconds_each: tuple[float, float]
    granularity_seconds: float
    #: engines whose cost the arithmetic covers, and those it does not — a
    #: registered engine outside :data:`MODELLED_ENGINES` costs an unknown
    #: amount, and saying so beats a worst case that silently omits it
    covers: tuple[str, ...]
    unmodelled: tuple[str, ...]
    typical_seconds: tuple[float, float]

    @property
    def worst_case_seconds(self) -> float:
        """Arithmetic search + probe bound, plus the *measured high end* of the
        validation range — the honest total, with the caveat in the field
        docs."""
        return (self.search_seconds + self.probe_seconds
                + self.validation_calls * self.validation_seconds_each[1])


def estimate_ceiling(spec: SearchSpec | None = None, *,
                     engines: Sequence[str] | None = None,
                     validate: bool = True) -> CeilingEstimate:
    """What a run of :func:`~rietx.indexing.workflow.index_pattern` can cost,
    computable **before** starting it.

    See :class:`CeilingEstimate` for which terms are arithmetic and which are
    measured.  The arithmetic: ``budget_seconds`` is per (engine × system)
    (an unbounded three-engine call is 3 × 7 × 30 s = 10.5 min of search
    ceiling — the ``quick`` default's whole-run ceiling cuts across it), the
    dominant-zone probe adds up to ``len(ladder)`` rungs of
    ``min(budget_seconds, probe_seconds)`` for each low-DOF system, and
    validation runs one whole-pattern fit per checked candidate (worst case
    ``max_candidates`` — :func:`~rietx.indexing.consensus.checked_indices`
    is the top few plus every all-engine candidate, which the cap bounds).
    """
    from .trial_error import (
        DOMINANT_ZONE_MAX_DOF,
        DOMINANT_ZONE_PROBE_LADDER,
        DOMINANT_ZONE_PROBE_SECONDS,
    )

    spec = spec or SearchSpec()
    names = tuple(engines) if engines is not None else engine_names()
    covers = tuple(n for n in names if n in MODELLED_ENGINES)
    unmodelled = tuple(n for n in names if n not in MODELLED_ENGINES)
    systems = [s for s in SYSTEM_ORDER if s in spec.systems]

    search = len(covers) * len(systems) * float(spec.budget_seconds)
    probe = 0.0
    if "trial_error" in covers:
        eligible = [s for s in systems
                    if METRIC_DOF.get(s, 6) <= DOMINANT_ZONE_MAX_DOF]
        probe = (len(eligible) * len(DOMINANT_ZONE_PROBE_LADDER)
                 * min(float(spec.budget_seconds), DOMINANT_ZONE_PROBE_SECONDS))
    calls = int(spec.max_candidates) if validate else 0
    return CeilingEstimate(
        search_seconds=search, probe_seconds=probe, validation_calls=calls,
        validation_seconds_each=MEASURED_VALIDATION_SECONDS,
        granularity_seconds=CEILING_GRANULARITY_SECONDS,
        covers=covers, unmodelled=unmodelled,
        typical_seconds=MEASURED_TYPICAL_SECONDS)


__all__ = ["ASKABLE_CENTRINGS", "CEILING_GRANULARITY_SECONDS", "CENTRINGS",
           "ENGINE_POOL_MULTIPLE", "MIN_AGREEMENT", "PRIOR_FINDER",
    "agreement", "candidates_truncated_diagnostic", "corroborated",
           "DEFAULT_BUDGET_SECONDS", "DEFAULT_MAX_CANDIDATES",
           "DEFAULT_MAX_D_AXIS", "DEFAULT_MIN_D_AXIS", "DEFAULT_MIN_VOLUME",
           "DEFAULT_N_UNINDEXED", "DEFAULT_SEARCH_LINES",
           "ANCHOR_LINES", "DRIVEN_MIN_LINES", "INLIERS", "INLIER_DOF_MARGIN",
           "INLIER_FRACTION",
           "SEARCH_POOL_MULTIPLE",
           "MAX_PREDICTED_REFLECTIONS", "MEASURED_TYPICAL_SECONDS",
           "MEASURED_VALIDATION_SECONDS", "MODELLED_ENGINES",
           "PROVISIONAL_STREAM_TOP", "provisional_payload",
           "SAME_SOLUTION_RTOL", "SYSTEM_ORDER",
           "Budget", "CeilingEstimate", "Deadline", "EngineCandidate",
           "EngineResult", "Progress", "SearchSpec", "assign_lines",
           "DEFAULT_UNKNOWN_SHIFT_DEG", "DEFAULT_VOLUME_CEILING",
           "budget_exhausted_diagnostic", "conventional_fit",
           "dedup_candidates", "dedup_groups", "dedup_harvest",
           "WIDTH_ALLOWANCE_FWHM",
           "effective_shift_allowance", "engine_descriptions", "engine_names",
           "estimate_ceiling", "indexes_the_search_lines", "match_window",
           "merge_engine_units", "refine_with_shift",
           "scored_positions", "search_acceptance", "search_anchors",
           "search_line_order", "search_volume_ceiling",
           "shift_allowance_diagnostic",
           "shift_from_pairs_diagnostic", "inlier_retry_diagnostic",
           "width_allowance", "absence_window",
           "get_engine", "incomplete_diagnostic", "predicted_reflection_count",
           "reflection_ceiling_ok", "register_engine", "solution_key",
           "conventional_candidate", "to_cell_candidate", "trial_hkl"]
