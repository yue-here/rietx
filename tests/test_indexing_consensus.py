"""WP-1024 — consensus, the confidence gate, and the shape of the answer.

Four kinds of claim, and they are not interchangeable:

* **the API shape** — that a confident wrong singleton is *unspellable*.  This is
  the milestone's founding rule and it is tested against the type rather than
  against a message: no ``.cell``, no ``.best``, and ``best_or_none()`` returning
  ``None`` under every gate failure.  A docstring asking for the rule would not be
  a test of it;
* **the gate** — each caveat's effect on the verdict, exercised on hand-built
  candidates so every branch is covered without a search;
* **the detectors** — that the whole-profile Le Bail fit separates a correct cell
  from an oversized one, with the measured numbers pinned, because the module's
  reasoning rests on them;
* **the restriction** — that a search over three systems cannot be read as a
  statement about the specimen.  Measured on this repo's own data, a restricted
  engine's coverage bands overlap between single-phase low-symmetry patterns and a
  genuine mixture, and a multiphase claim built on that ambiguity was withdrawn;
  this test is that retraction made permanent.

Every search here declares ``shift_allowance_deg`` explicitly.  The peak lists carry
*exact* positions, so the systematic allowance the engines assume for real data
(``DEFAULT_UNKNOWN_SHIFT_DEG``) is pure looseness — and it would also change what
is being measured, since it caps confidence on its own.  Declaring the physics
rather than inheriting a default is the rule (DESIGN.md §Testing & validation
policy).
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx import IndexingResult, index_pattern
from rietx.crystallography.symmetry import generate_reflections
from rietx.indexing.consensus import (
    CONSENSUS_CHECK_TOP,
    above_supported_parents,
    below_refuting_parents,
    caveats_for,
    checked_indices,
    consensus,
    grade,
    supercell_checks,
)
from rietx.indexing.engines import (
    EngineResult,
    SearchSpec,
    agreement,
    corroborated,
    engine_names,
    rank_candidates,
)
from rietx.indexing.workflow import (
    _restrict_to_supported,
    absent_reflections,
    structure_from_candidate,
    validate_by_pawley,
)
from rietx.schemas.indexing import (
    INDEX_REFUTING_CAVEATS,
    PEAK_MIN_USABLE_LINES,
    AmbiguityPartner,
    BravaisOpinion,
    CellCandidate,
    FigureOfMerit,
    IndexCaveat,
    PawleyValidation,
    PeakList,
    SupercellCheck,
)

pytestmark = pytest.mark.xdist_group("indexing-consensus")

LAM = 1.5405929
TRUE_A = 4.1566
#: 2θ range of the synthetic pattern every measured number here is quoted at.
#: 145° rather than 100° for a reason the data-quality gate enforces: a cubic cell
#: shows 15 lines to 100° and 23 to 145°, and below
#: ``PEAK_MIN_USABLE_LINES = 20`` the list cannot be *scored* — the classical
#: figures leave the panel and the ``fom_panel_reduced`` caveat caps confidence
#: (WP-1043) — so a shorter pattern tests the reduced-panel path rather than
#: the scored one this module's numbers are quoted on.
TT_MAX = 145.0


# ----------------------------------------------------------------------
# fixtures
# ----------------------------------------------------------------------
def _peak_list(cell, group="P m -3 m", *, esd_deg=0.005, two_theta_max=TT_MAX):
    refl = generate_reflections(group, cell, LAM, two_theta_max)
    tt = np.degrees(2.0 * np.arcsin(LAM / (2.0 * np.asarray(refl.d))))
    return PeakList.from_positions(np.sort(tt), LAM, two_theta_esd=esd_deg)


@pytest.fixture(scope="module")
def cubic_peaks():
    return _peak_list((TRUE_A,) * 3 + (90.0,) * 3)


@pytest.fixture(scope="module")
def lab6_pattern():
    """A noisy LaB₆ powder pattern from the true model — the shared protocol.

    Module-scoped and pinned to one xdist worker (see ``pytestmark``) because the
    Le Bail validations below each cost a refinement: a second worker rebuilding
    this would cost more than the sharing saved (CLAUDE.md, the ``--durations``
    rule).
    """
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable
    from rietx.schemas.pattern import PatternData

    structure, instrument = _true_models()
    tt = np.arange(15.0, TT_MAX, 0.02)
    blank = PatternData(two_theta=tt.tolist(),
                        intensity=np.zeros_like(tt).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0()))
    y = np.random.default_rng(11).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())


def _true_models():
    from rietx.schemas.instrument import BackgroundChebyshev, Instrument
    from rietx.schemas.structure import (
        Atom,
        Cell,
        Parameter,
        Phase,
        Structure,
    )

    structure = Structure(phases=[Phase(
        name="LaB6", space_group="P m -3 m", cell=Cell.cubic(TRUE_A),
        scale=Parameter(value=5e-4, min=0.0, transform="softplus"),
        atoms=[
            Atom(label="La", species="La", x=Parameter(value=0.0),
                 y=Parameter(value=0.0), z=Parameter(value=0.0)),
            Atom(label="B", species="B", x=Parameter(value=0.1993),
                 y=Parameter(value=0.5), z=Parameter(value=0.5))])])
    instrument = Instrument.debye_scherrer(wavelength=LAM)
    instrument.profile.w.value = 5e-3
    instrument.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (30.0, -4.0, 1.0)])
    return structure, instrument


def _instrument():
    return _true_models()[1]


def _candidate(a: float, **over) -> CellCandidate:
    """A hand-built candidate that passes the gate unless ``over`` breaks it."""
    fields = dict(
        cell=(a, a, a, 90.0, 90.0, 90.0), cell_esd=(1e-5,) * 6, system="cubic",
        centring="P", lattice_group="P m -3 m", volume=a ** 3,
        n_indexed=23, n_lines=23,
        fom=[FigureOfMerit(name="indexed_fraction", value=1.0, n_lines=23,
                           n_possible=28, k_sigma=3.0)],
        found_by=sorted(engine_names()),
        bravais=BravaisOpinion(system="cubic", system_loosest="cubic",
                               system_gemmi="cubic", system_spglib="cubic"),
        pawley=PawleyValidation(rwp=0.2, gof=1.3, space_group="P m -3 m",
                                n_reflections=28))
    fields.update(over)
    return CellCandidate(**fields)


def _gate(cand, **over):
    kw = dict(engines_run=sorted(engine_names()), panel_disagrees=False,
              validated=True, search_complete={"cubic": True},
              shift_allowance_assumed=False, checked=True)
    kw.update(over)
    caveats = caveats_for(cand, **kw)
    return caveats, grade(caveats, cand.found_by, kw["engines_run"])


# ----------------------------------------------------------------------
# the API shape — the milestone's founding rule
# ----------------------------------------------------------------------
def test_the_result_type_has_no_singleton_accessor():
    """No ``.cell``, no ``.best``, no ``.solution`` — on the *class*.

    Asserted against the type because that is where the rule lives: the same
    species of guard as ``Geometry.mu_r`` being a plain float so refining it is
    unspellable.  A caller's discipline is not what holds here.
    """
    for forbidden in ("cell", "best", "solution", "unit_cell"):
        assert forbidden not in IndexingResult.model_fields
        assert not hasattr(IndexingResult, forbidden)
    assert "candidates" in IndexingResult.model_fields
    assert callable(IndexingResult.best_or_none)


@pytest.mark.parametrize("break_it,expect", [
    ({}, "high"),
    ({"found_by": ["dichotomy"]}, "low"),
    ({"pawley": None}, "medium"),
    # capping since thresholds 1.12 (C3): a count a truth's undetected weak
    # lines can raise keeps ``high`` out of reach; the pairwise check refutes
    ({"pawley": PawleyValidation(rwp=0.4, gof=2.4, space_group="P m -3 m",
                                 n_reflections=153, predicted_but_absent=117)},
     "medium"),
    ({"pawley": PawleyValidation(rwp=float("inf"), gof=float("inf"),
                                 space_group="P m -3 m", n_reflections=0,
                                 status="diverged")}, "low"),
    # a fit that raised measured nothing, so it caps (Mike, #1059 answer 2)
    ({"pawley": PawleyValidation(rwp=float("inf"), gof=float("inf"),
                                 space_group="P m -3 m", n_reflections=0,
                                 status="failed")}, "medium"),
    ({"fom": [FigureOfMerit(name="indexed_fraction", value=0.5, n_lines=23,
                            n_possible=28, k_sigma=3.0)]}, "low"),
    # capping since Yue's ruling B of 2026-12-03 (WP-2249): a fixed volume
    # bound cannot call a true cell wrong
    ({"volume": 1.0}, "medium"),
    ({"bravais": BravaisOpinion(system="tetragonal", system_loosest="cubic",
                                system_gemmi="tetragonal",
                                system_spglib="tetragonal", ambiguous=True)},
     "medium"),
])
def test_best_or_none_is_none_under_every_gate_failure(break_it, expect):
    """One candidate, one broken precondition, and the singleton disappears.

    The parametrisation is the gate's specification read as a table: ``high``
    needs *everything*, a refuting caveat means ``low``, a capping one means
    ``medium`` — and only ``high`` reaches ``best_or_none()``.
    """
    cand = _candidate(TRUE_A, **break_it)
    caveats, verdict = _gate(cand)
    assert verdict == expect, caveats
    cand.confidence, cand.confidence_caveats = verdict, caveats
    result = _result([cand])
    assert (result.best_or_none() is not None) is (expect == "high")


@pytest.mark.parametrize("found_by,engines_run,expect", [
    # #1308: one engine plus the caller's statement is one engine
    (["prior", "svd"], ["svd"], "low"),
    (["dichotomy", "prior"], sorted(engine_names()), "low"),
    # two engines are agreement with or without the prior; the third's
    # absence caps (``engines_disagree``)
    (["dichotomy", "prior", "svd"], sorted(engine_names()), "medium"),
    (["dichotomy", "svd"], sorted(engine_names()), "medium"),
    # the prior adds nothing to ``high`` either way
    (sorted([*engine_names(), "prior"]), sorted(engine_names()), "high"),
])
def test_a_prior_corroborates_and_never_counts_as_an_engine(
        found_by, engines_run, expect):
    """WP-1003 § E's rule, ruled and deferred until WP-2082: the gate's
    two-engine floor counts independent searches, and a stated cell is not
    one.  Every other row of this table is an otherwise clean candidate."""
    cand = _candidate(TRUE_A, found_by=found_by)
    caveats, verdict = _gate(cand, engines_run=engines_run)
    assert verdict == expect, caveats


def _fractions(by_line: float, by_intensity: float) -> list[FigureOfMerit]:
    return [FigureOfMerit(name="indexed_fraction", value=by_line, n_lines=53,
                          n_possible=40, k_sigma=3.0),
            FigureOfMerit(name="indexed_intensity_fraction", value=by_intensity,
                          n_lines=53, n_possible=40, k_sigma=3.0)]


@pytest.mark.parametrize("by_line,by_intensity,caveat,grade", [
    # #933's shape: weak foreign lines take the line count under the bar and
    # leave the intensity the cell explains above it — not refuted, but the
    # count under the bar caps the grade (yue-here's ruling on #1042)
    (0.68, 0.95, "indexed_lines_low", "medium"),
    # the reverse: every line but a strong one indexed — refuted, where the
    # line count alone would have passed it
    (0.95, 0.80, "indexed_fraction_low", "low"),
    (0.95, 0.95, None, "high"),
    # both under the bar: the refuting caveat says it, the cap is not stacked
    (0.68, 0.80, "indexed_fraction_low", "low"),
])
def test_indexed_fraction_low_reads_the_intensity_the_cell_explains(
        by_line, by_intensity, caveat, grade):
    """``indexed_fraction_low`` is read on the intensity-weighted fraction
    (WP-1969, issue #933), so a cell's own impurities do not refute it by
    their count, and a missed strong line refutes it whatever the count.  A
    line count under the same bar caps the grade at ``medium`` through
    ``indexed_lines_low``, which names the shortfall the panel holds."""
    caveats, verdict = _gate(_candidate(TRUE_A,
                                        fom=_fractions(by_line, by_intensity)))
    assert [c for c in caveats if c.startswith("indexed_")] == (
        [caveat] if caveat else []), caveats
    assert verdict == grade, caveats


def test_indexed_lines_low_caps_and_does_not_refute():
    from typing import get_args

    from rietx.schemas.indexing import INDEX_REFUTING_CAVEATS, IndexCaveat

    assert "indexed_lines_low" in get_args(IndexCaveat)
    assert "indexed_lines_low" not in INDEX_REFUTING_CAVEATS


def test_indexed_fraction_low_falls_back_to_the_line_fraction():
    """A panel without the weighted member (a hand-built candidate) is read on
    the line fraction, and a candidate with no panel at all is still refuted:
    the reflection ceiling it hit is what the caveat reports."""
    one = [FigureOfMerit(name="indexed_fraction", value=0.85, n_lines=23,
                         n_possible=28, k_sigma=3.0)]
    assert "indexed_fraction_low" in _gate(_candidate(TRUE_A, fom=one))[0]
    assert "indexed_fraction_low" in _gate(_candidate(TRUE_A, fom=[]))[0]


def _result(candidates) -> IndexingResult:
    from rietx.schemas.common import Provenance

    return IndexingResult(candidates=candidates, engines_run=sorted(engine_names()),
                          systems_searched=["cubic"], search_complete={"cubic": True},
                          validated=True, provenance=Provenance(package_version="t"))


def test_two_high_candidates_are_not_a_singleton():
    """Two cells that both pass everything is exactly when a lesser API would
    return the first one."""
    a, b = _candidate(TRUE_A), _candidate(2 * TRUE_A)
    for cand in (a, b):
        cand.confidence = "high"
    result = _result([a, b])
    assert result.best_or_none() is None
    from rietx.indexing.diagnostics import index_diagnostics

    codes = {d.code for d in index_diagnostics(result)}
    assert "INDEX_MULTIPLE_SOLUTIONS" in codes


def test_only_an_empty_list_is_reported_as_no_cell():
    """A listed candidate prints its own grade and caveats, so no diagnostic
    judges the list; an empty one is an error (WP-2007)."""
    from rietx.indexing.diagnostics import index_diagnostics

    listed = {d.code for d in index_diagnostics(_result([_candidate(TRUE_A)]))}
    assert "INDEX_ABSTAINED" not in listed
    (empty,) = [d for d in index_diagnostics(_result([]))
                if d.code == "INDEX_ABSTAINED"]
    assert empty.level == "error" and "search_complete" in empty.suggestion


def test_an_ambiguous_winner_is_not_a_singleton():
    """``best_or_none`` re-checks the ambiguity the gate already checked.

    Deliberate redundancy: this method is the single place the rule is
    *guaranteed*, so it does not delegate the guarantee to whoever filled the
    field.
    """
    from rietx.schemas.indexing import AmbiguityPartner

    cand = _candidate(TRUE_A)
    cand.confidence = "high"
    assert _result([cand]).best_or_none() is not None
    cand.ambiguity = [AmbiguityPartner(
        cell=(2 * TRUE_A,) * 3 + (90.0,) * 3,
        transformation=[[2, 0, 0], [0, 1, 0], [0, 0, 1]], index=2,
        system="triclinic", volume=8 * TRUE_A ** 3)]
    assert _result([cand]).best_or_none() is None


# ----------------------------------------------------------------------
# the gate
# ----------------------------------------------------------------------
def test_the_caveat_vocabulary_is_closed_and_the_split_is_a_subset():
    """``INDEX_REFUTING_CAVEATS`` must name only real caveats.

    A refuting set that drifted from the vocabulary would silently stop refuting:
    a typo'd member is never in a candidate's caveat list, so nothing would ever
    be demoted by it and no test of the *gate* would notice.
    """
    from typing import get_args

    members = set(get_args(IndexCaveat))
    assert INDEX_REFUTING_CAVEATS <= members
    assert members - INDEX_REFUTING_CAVEATS, "some caveats must merely cap"


@pytest.mark.parametrize("volume, volume_max, caveat, code", [
    # under the floor a search keeps by default
    (10.0, None, "volume_too_small", "INDEX_VOLUME_TOO_SMALL"),
    # over 1.5 times Smith's estimate: many more lines than the pattern shows
    (TRUE_A ** 3, TRUE_A ** 3 / 2, "volume_too_large", "INDEX_VOLUME_TOO_LARGE"),
])
def test_each_volume_caveat_names_its_own_cause(volume, volume_max, caveat, code):
    """One caveat per cause (Yue's ruling of 2026-12-03, WP-2249): each caps
    the grade on its own (his ruling B, the same day), raises its own code, and
    leaves the other side unwritten."""
    from rietx.indexing.diagnostics import candidate_diagnostics

    cand = _candidate(TRUE_A, volume=volume)
    caveats, verdict = _gate(cand, volume_max=volume_max)
    assert [c for c in caveats if c.startswith("volume_")] == [caveat], caveats
    assert caveat not in INDEX_REFUTING_CAVEATS
    assert verdict == "medium", caveats
    cand.confidence_caveats = caveats
    codes = [d.code for d in candidate_diagnostics(cand)
             if d.code.startswith("INDEX_VOLUME_")]
    assert codes == [code]
    # on the floor, and inside the envelope's slack: neither side fires
    inside = _candidate(TRUE_A, volume=15.0)
    assert not [c for c in _gate(inside, volume_max=15.0 / 1.4)[0]
                if c.startswith("volume_")]


@pytest.mark.parametrize("volume, side", [(10.0, "volume_too_small"),
                                          (900.0, "volume_too_large")])
def test_a_record_written_before_the_split_reads_its_side(volume, side):
    """A stored candidate or evidence row carrying the pre-1.13
    ``volume_unphysical`` still loads, as the side its own volume names."""
    from rietx.schemas.indexing import CandidateEvidence, candidate_evidence

    old = _candidate(TRUE_A, volume=volume).model_dump(mode="json")
    old["confidence_caveats"] = ["not_validated", "volume_unphysical"]
    assert CellCandidate.model_validate(old).confidence_caveats == [
        "not_validated", side]
    row = candidate_evidence(0, _candidate(TRUE_A, volume=volume)).model_dump(
        mode="json")
    row["caveats"] = [{"name": "volume_unphysical", "kind": "refuting"}]
    back = CandidateEvidence.model_validate(row)
    assert [(c.name, c.kind) for c in back.caveats] == [(side, "refuting")]


def test_an_assumed_tolerance_caps_confidence_on_its_own():
    """The measured reason: a cell found inside a widened window absorbs the
    shift (+1400 ppm on a certified pattern), so an *assumed* allowance is not a
    neutral setting — and the way to clear it is evidence, not a constant."""
    cand = _candidate(TRUE_A)
    caveats, verdict = _gate(cand, shift_allowance_assumed=True)
    assert caveats == ["shift_allowance_assumed"]
    assert verdict == "medium"
    assert _gate(cand)[1] == "high"


def test_a_reduced_panel_caps_confidence_on_its_own():
    """WP-1043: below the scoring bar the ranking stands and ``high`` does not —
    the same reachability the old abstention gave unattended use, kept without
    refusing the search.  Capping rather than refuting, because a short list is
    not evidence *against* a cell."""
    cand = _candidate(TRUE_A)
    caveats, verdict = _gate(cand, panel_reduced=True)
    assert caveats == ["fom_panel_reduced"]
    assert verdict == "medium"
    assert "fom_panel_reduced" not in INDEX_REFUTING_CAVEATS


def test_coarse_positions_cap_confidence_on_their_own():
    """Mike's answer 4 on #1059: imprecise lines are a limit of the list, so
    they cap the grade and refute no cell."""
    caveats, verdict = _gate(_candidate(TRUE_A), precision_low=True)
    assert caveats == ["position_precision_low"]
    assert verdict == "medium"
    assert "position_precision_low" not in INDEX_REFUTING_CAVEATS


def test_an_unchecked_candidate_cannot_reach_high():
    """Not enumerating the ambiguity is not the same as finding none.

    The expensive checks run on a subset, so a candidate outside it has an
    unasked question, and an unasked question must not read as a clean answer.
    Nor is it evidence against the cell, so it caps under its own name (Mike,
    #1059 answer 1); a partner that was found still refutes.
    """
    from rietx.schemas.indexing import AmbiguityPartner

    cand = _candidate(TRUE_A)
    caveats, verdict = _gate(cand, checked=False)
    assert caveats == ["ambiguity_unchecked"]
    assert verdict == "medium"

    partner = AmbiguityPartner(cell=cand.cell, index=2, system="tetragonal",
                               transformation=[[1, 0, 0], [0, 1, 0], [0, 0, 2]],
                               volume=cand.volume)
    caveats, verdict = _gate(_candidate(TRUE_A, ambiguity=[partner]))
    assert caveats == ["geometric_ambiguity"]
    assert verdict == "low"


def test_a_split_panel_caps_and_refutes_nothing():
    """One flag for the whole list, seen about as often on true cells as on
    wrong ones, so it is no evidence against any one of them (Mike, #1059
    answer 3)."""
    caveats, verdict = _gate(_candidate(TRUE_A), panel_disagrees=True)
    assert caveats == ["fom_panel_disagrees"]
    assert verdict == "medium"


def test_three_capping_questions_together_still_only_cap():
    """The three caps of #1059 on one candidate: the *count* of caveats
    decides nothing, and one engine still means ``low``."""
    raised = PawleyValidation(rwp=float("inf"), gof=float("inf"),
                              space_group="P m -3 m", n_reflections=0,
                              status="failed")
    kw = dict(checked=False, panel_disagrees=True, validated=False)
    caveats, verdict = _gate(_candidate(TRUE_A, pawley=raised), **kw)
    assert set(caveats) == {"ambiguity_unchecked", "fom_panel_disagrees",
                            "validation_raised"}
    assert verdict == "medium"
    caveats, verdict = _gate(
        _candidate(TRUE_A, pawley=raised, found_by=["dichotomy"]), **kw)
    assert not set(caveats) & INDEX_REFUTING_CAVEATS
    assert verdict == "low"


@pytest.mark.parametrize("found_by, says", [
    (["dichotomy"], "found by dichotomy (one engine found it, so it grades low);"),
    (["dichotomy", "prior"],
     "found by dichotomy, prior (one engine found it, so it grades low);"),
    (["prior"], "found by prior (no engine found it, so it grades low);"),
    (["dichotomy", "svd"], "found by dichotomy, svd;"),
])
def test_a_row_says_when_the_engine_floor_set_its_grade(found_by, says):
    """The floor is a label on a listed cell, and no caveat names it, so the
    row does (Mike, #1059 answer 6)."""
    assert says in str(_result([_candidate(TRUE_A, found_by=found_by)]))


def test_an_incomplete_search_caps_the_systems_it_did_not_finish():
    cand = _candidate(TRUE_A)
    caveats, verdict = _gate(cand, search_complete={"cubic": False})
    assert caveats == ["search_incomplete"] and verdict == "medium"


def test_a_single_engine_is_never_agreement():
    """Even with nothing to qualify: one search is one opinion."""
    cand = _candidate(TRUE_A, found_by=["dichotomy"])
    caveats, verdict = _gate(cand)
    assert caveats == ["engines_disagree"] and verdict == "low"


def _cubic_search(peaks, **overrides):
    """One dichotomy pass over the synthetic cubic list — several lattices, one
    engine, cheap enough to run inside a fast test."""
    from rietx.indexing.dichotomy import search_dichotomy

    spec = SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=12.0,
                      max_volume=1500.0, shift_allowance_deg=1e-9,
                      budget_seconds=120.0, **overrides)
    return spec, search_dichotomy(peaks, spec=spec)


def test_agreement_outranks_the_panel_and_is_inert_until_the_merge(cubic_peaks):
    """WP-1046 — the first ranking key is whether two engines found the lattice.

    The package's own doctrine, applied to the order rather than only to the
    verdict: ``grade`` floors a candidate with fewer than two finders at
    ``low`` before any caveat is read, so a list ranked on the panel alone puts
    candidates the gate refuses to promote above the one it could (measured, on
    fluorapatite over seven systems the six above the truth were one engine's
    and the truth was all three's).  Asserted as a *promotion*: whatever the
    panel ranks second overtakes the panel's own winner on agreement alone, and
    with the finder counts equal the panel's order comes back untouched — which
    is why nothing changes inside an engine, where ``found_by`` is empty.
    """
    _spec, result = _cubic_search(cubic_peaks)
    cands = result.candidates
    assert len(cands) >= 2
    # inside a search nothing is merged, so every candidate stands on one engine
    assert {agreement(c) for c in cands} == {1}
    order = rank_candidates(cands, cubic_peaks)
    winner, runner_up = order[0], order[1]

    winner.found_by = ["dichotomy"]
    runner_up.found_by = ["dichotomy", "svd"]
    assert rank_candidates(cands, cubic_peaks)[0] is runner_up

    # equal agreement returns the panel's own order, unchanged
    winner.found_by = ["dichotomy", "svd"]
    assert rank_candidates(cands, cubic_peaks)[:2] == [winner, runner_up]

    # and a THIRD finder buys nothing: the key is the gate's boundary, not a
    # count.  Measured, this is what a count costs (WP-1046): the engines'
    # reach differs by system, so three of them meet in a cheap orthorhombic
    # domain while only two reach an expensive monoclinic one, and on
    # bethanechol's default mode a count sent four published truths from rank 1
    # to ranks 5, 3, 9 and 8 behind orthorhombic cells all three engines found.
    runner_up.found_by = ["dichotomy", "svd", "trial_error"]
    assert agreement(runner_up) == 3 and corroborated(runner_up)
    assert rank_candidates(cands, cubic_peaks)[:2] == [winner, runner_up]


def test_a_prior_is_not_a_finder_for_the_ranking_key():
    """WP-1045's "a wrong prior changes no rank", kept structural under
    WP-1046's key: a stated cell an engine also found must not outrank a
    lattice two engines reached, so :func:`agreement` counts **engines**."""
    from types import SimpleNamespace

    from rietx.indexing.priors import PRIOR_FINDER

    assert agreement(SimpleNamespace(found_by=["svd", PRIOR_FINDER])) == 1
    assert agreement(SimpleNamespace(found_by=["svd", "trial_error"])) == 2
    # and a prior-only candidate is still a candidate, never a zero
    assert agreement(SimpleNamespace(found_by=[PRIOR_FINDER])) == 1
    assert agreement(SimpleNamespace(found_by=[])) == 1


def test_the_reported_cap_is_applied_after_the_merge_and_says_what_it_dropped(
        cubic_peaks):
    """WP-1046 — ``max_candidates`` bounds the **reported** list, and the units
    hand the merge five times as many.

    Both halves in one search.  The unit keeps up to ``engine_pool()`` rather
    than the reported cap, so consensus ranks more than it reports; and the
    truncation is stated (``INDEX_CANDIDATES_TRUNCATED``) rather than silent,
    because a cap that says nothing reads as "everything was considered".
    """
    spec, result = _cubic_search(cubic_peaks, max_candidates=2)
    assert spec.engine_pool() == 10
    assert len(result.candidates) > spec.max_candidates

    outcome = consensus([result], cubic_peaks, spec=spec, ambiguity=False)
    assert len(outcome.candidates) == spec.max_candidates
    truncated = [d for d in outcome.diagnostics
                 if d.code == "INDEX_CANDIDATES_TRUNCATED"]
    assert len(truncated) == 1
    assert "ranked below it" in truncated[0].message
    assert truncated[0].level == "info"


def test_an_engines_first_cell_is_reported_or_named_when_the_cap_fills(
        cubic_peaks):
    """WP-2112 — the reported cap, filled by corroborated cells, against one
    engine's rank 1 that no other engine found.

    Devitrite (#1375) never filled the cap: the most any re-run merged was four
    lattices.  This list fills it on purpose.  A wide cubic dichotomy pass gives
    nineteen distinct lattices.  The true cell is handed to ``svd`` alone, as its
    rank 1; the other eighteen are handed to ``dichotomy`` and ``trial_error``
    both, so every one of them is corroborated.  The positive arms come first:
    with equal agreement the panel ranks the truth first, so whatever drops it
    is the corroboration key, not its figures of merit; and a cap with room
    reports it.

    The WP's close condition is either branch: the cell is in the reported
    list, or the truncation diagnostic names the unit whose first choice went.
    The ranking keeps corroboration first (WP-1046), so it is the second:
    ``INDEX_CANDIDATES_TRUNCATED`` names ``svd:cubic`` and says no other engine
    found that cell, while the two units whose first cell was reported go
    unnamed.  On ``main`` before WP-2112 it was neither, and this row was a
    strict xfail.
    """
    from dataclasses import replace

    from rietx.indexing.dichotomy import search_dichotomy

    spec = SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=16.0,
                      max_volume=4000.0, shift_allowance_deg=1e-9,
                      budget_seconds=120.0)
    found = search_dichotomy(cubic_peaks, spec=spec).candidates
    truth = [c for c in found if c.centring == "P"
             and abs(c.cell[0] - TRUE_A) < 1e-3]
    assert len(truth) == 1
    others = [c for c in found if c is not truth[0]]
    assert len(others) > spec.max_candidates, "the list must fill the cap"

    # the positive arm: one finder each, so the panel alone orders them
    panel = rank_candidates([replace(c, fom=[], found_by=[]) for c in found],
                            cubic_peaks, max_candidates=len(found),
                            shortlist=None)
    assert panel[0].cell == truth[0].cell

    def engine(name, cands):
        return EngineResult(
            engine=name, systems_searched=("cubic",),
            search_complete={"cubic": True},
            candidates=[replace(c, engine=name, fom=[], found_by=[])
                        for c in cands])

    # a cell whose reduction fails joins no merge group, so it is no unit's
    # first cell: listed first under its own system, it is passed over and
    # not named (and, unplaced, it once raised a KeyError here)
    unreducible = replace(truth[0], system="tetragonal",
                          fit=replace(truth[0].fit, af=np.zeros(6)))

    def results():
        return [engine("dichotomy", others), engine("trial_error", others),
                engine("svd", [unreducible, *truth])]

    # a cap with room reports the lone cell, so ``reported`` below can fire
    roomy = consensus(results(), cubic_peaks, ambiguity=False,
                      spec=replace(spec, max_candidates=len(found)))
    assert sum(c.found_by == ["svd"] for c in roomy.candidates) == 1
    assert not any(d.code == "INDEX_CANDIDATES_TRUNCATED"
                   for d in roomy.diagnostics)

    outcome = consensus(results(), cubic_peaks, spec=spec, ambiguity=False)
    assert len(outcome.candidates) == spec.max_candidates
    assert all(c.found_by == ["dichotomy", "trial_error"]
               for c in outcome.candidates)
    assert not any(c.found_by == ["svd"] for c in outcome.candidates)

    truncated = [d for d in outcome.diagnostics
                 if d.code == "INDEX_CANDIDATES_TRUNCATED"]
    assert len(truncated) == 1
    assert truncated[0].where == ["svd:cubic"]
    assert ("The first cell of svd:cubic was found by that engine alone and "
            "is not in the list.") in truncated[0].message
    assert f"{len(found)} distinct lattices" in truncated[0].message


def test_the_inlier_retrys_first_cell_is_named_too(cubic_peaks, monkeypatch):
    """The inlier retry puts the first pass's cells ahead of its own, so a unit
    then has two first cells, one per pass, and the second sat mid-list where
    the clause did not look.  Here svd's first pass returns a cell the retry
    corroborates, which is reported, and its retry ranks the truth first and
    alone, which the cap cuts.
    """
    from dataclasses import replace

    from rietx.indexing import engines
    from rietx.indexing.dichotomy import search_dichotomy

    peaks = cubic_peaks.model_copy(deep=True)
    # a list of one intensity has no anchor lines, and then no retry runs
    for i, peak in enumerate(peaks.peaks):
        peak.intensity = 1000.0 if i % 3 == 0 else 150.0
    spec = SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=16.0,
                      max_volume=4000.0, shift_allowance_deg=1e-9,
                      budget_seconds=120.0)
    found = search_dichotomy(cubic_peaks, spec=spec).candidates
    truth = [c for c in found if c.centring == "P"
             and abs(c.cell[0] - TRUE_A) < 1e-3]
    others = [c for c in found if c is not truth[0]]

    def stub(name, first, retry):
        def search(_peaks, *, spec, **_kw):
            cands = first if spec.n_unindexed is None else retry
            return EngineResult(
                engine=name, systems_searched=("cubic",),
                search_complete={"cubic": True},
                candidates=[replace(c, engine=name, fom=[], found_by=[])
                            for c in cands])
        monkeypatch.setitem(engines._REGISTRY, name, search)

    stub("dichotomy", [], others)
    stub("trial_error", [], others)
    stub("svd", others[:1], truth)
    result = index_pattern(peaks, spec=spec, validate=False,
                           engines=("dichotomy", "trial_error", "svd"))
    assert any(d.code == "INDEX_INLIER_RETRY" for d in result.diagnostics)
    assert not any(c.found_by == ["svd"] for c in result.candidates)
    truncated = [d for d in result.diagnostics
                 if d.code == "INDEX_CANDIDATES_TRUNCATED"]
    assert [d.where for d in truncated] == [["svd:cubic"]]
    assert "found by that engine alone" in truncated[0].message


def test_the_expensive_checks_cover_every_promotable_candidate():
    """The cap on cost must not become a cap on the answer.

    ``checked_indices`` is the top few *plus* every candidate the engines agree
    on — because that second set is the only kind the gate can promote, so
    skipping one would quietly make ``high`` unreachable for it.
    """
    cands = [_candidate(4.0 + 0.1 * i, found_by=["dichotomy"])
             for i in range(8)]
    cands[6].found_by = sorted(engine_names())
    idx = checked_indices(cands, sorted(engine_names()), top=CONSENSUS_CHECK_TOP)
    assert idx[:CONSENSUS_CHECK_TOP] == list(range(CONSENSUS_CHECK_TOP))
    assert 6 in idx, "a candidate both engines found must always be checked"
    assert 7 not in idx


# ----------------------------------------------------------------------
# a stop inside one candidate's ambiguity sweep (#895, WP-1924)
# ----------------------------------------------------------------------
class _StopsAfter:
    """A cancel token that reads unset ``n`` times and set from then on."""

    def __init__(self, n: int):
        self.n, self.reads = n, 0

    def __bool__(self) -> bool:
        self.reads += 1
        return self.reads > self.n


def _sweep_args(peaks, a=TRUE_A):
    return ((a,) * 3 + (90.0,) * 3, "cubic", "P", peaks.q(), peaks.q_esd(),
            LAM, float(peaks.two_theta_max))


def test_a_stop_inside_an_ambiguity_sweep_waits_one_child_and_answers_nothing(
        cubic_peaks, monkeypatch):
    """The token is read before each derivative cell, so a stop waits one
    child's work, and a stopped sweep returns ``None`` rather than the
    partners found so far, which would read as a complete answer.  One
    monoclinic sweep takes 0.9 s of CPU on #780's cell, its slowest child 47 ms.
    """
    from rietx.indexing import ambiguity

    calls: list[int] = []
    real = ambiguity.predicted_lines

    def counted(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(ambiguity, "predicted_lines", counted)
    whole = ambiguity.ambiguity_partners(*_sweep_args(cubic_peaks))
    n_children = len(calls) - 1
    assert n_children > 3
    calls.clear()
    never = _StopsAfter(10 ** 9)
    assert ambiguity.ambiguity_partners(*_sweep_args(cubic_peaks),
                                        cancel=never) == whole
    assert never.reads == n_children
    calls.clear()
    assert ambiguity.ambiguity_partners(*_sweep_args(cubic_peaks),
                                        cancel=_StopsAfter(2)) is None
    assert len(calls) == 1 + 2, "the parent's lines and the two children begun"


def test_a_candidate_whose_sweep_is_stopped_stays_unasked(cubic_peaks):
    """``enumerate_ambiguity`` leaves a stopped candidate out of
    ``ambiguity_checked`` with its ``ambiguity`` untouched, and a candidate
    finished before the stop keeps its whole answer."""
    from rietx.indexing.ambiguity import derivative_cells
    from rietx.indexing.consensus import ConsensusOutcome, enumerate_ambiguity

    n_children = len(derivative_cells(_sweep_args(cubic_peaks)[0]))

    def outcome():
        cands = [_candidate(TRUE_A), _candidate(TRUE_A * 1.5)]
        return ConsensusOutcome(candidates=cands,
                                engines_run=sorted(engine_names()))

    full = outcome()
    enumerate_ambiguity(full, cubic_peaks)
    assert full.ambiguity_checked == [0, 1]

    # stopped inside the first candidate's sweep: its loop read, two children
    first = outcome()
    sentinel = [AmbiguityPartner(cell=(1.0,) * 3 + (90.0,) * 3,
                                 transformation=[[1, 0, 0], [0, 1, 0], [0, 0, 2]],
                                 index=2, system="triclinic", volume=1.0)]
    first.candidates[0].ambiguity = sentinel
    enumerate_ambiguity(first, cubic_peaks, cancel=_StopsAfter(1 + 2))
    assert first.ambiguity_checked == [] and first.ambiguity_cut == [0, 1]
    assert first.candidates[0].ambiguity == sentinel

    # stopped inside the second: the first is answered whole
    second = outcome()
    second.candidates[1].ambiguity = sentinel
    enumerate_ambiguity(second, cubic_peaks,
                        cancel=_StopsAfter(1 + n_children + 1 + 2))
    assert second.ambiguity_checked == [0] and second.ambiguity_cut == [1]
    assert second.candidates[0].ambiguity == full.candidates[0].ambiguity
    assert second.candidates[1].ambiguity == sentinel


def test_a_candidate_whose_sweep_refuses_stays_unasked(cubic_peaks,
                                                       monkeypatch):
    """A sweep that raises has not asked the question, so its candidate stays
    out of ``ambiguity_checked`` and the gate caps it.  Before WP-1924 the
    refusal came back as ``[]``, which reads as "asked, no partners", and the
    next candidate is still asked."""
    from rietx.indexing import ambiguity
    from rietx.indexing.consensus import ConsensusOutcome, enumerate_ambiguity

    real = ambiguity.predicted_lines

    def refusing(cell, system, *args, **kwargs):
        if system == "cubic" and cell[0] == TRUE_A:
            raise ValueError("the parent's lines cannot be predicted")
        return real(cell, system, *args, **kwargs)

    monkeypatch.setattr(ambiguity, "predicted_lines", refusing)
    outcome = ConsensusOutcome(
        candidates=[_candidate(TRUE_A), _candidate(TRUE_A * 1.5)],
        engines_run=sorted(engine_names()))
    enumerate_ambiguity(outcome, cubic_peaks)
    assert outcome.ambiguity_checked == [1]
    # refused, not cut: more time would not answer it
    assert outcome.ambiguity_cut == []
    caveats, grade_ = _gate(outcome.candidates[0],
                            checked=0 in outcome.ambiguity_checked)
    assert caveats == ["ambiguity_unchecked"] and grade_ == "medium"


# ----------------------------------------------------------------------
# the supercell re-rank (WP-1449)
# ----------------------------------------------------------------------
def _check(parent: CellCandidate, verdict: str) -> SupercellCheck:
    return SupercellCheck(parent_cell=parent.cell, parent_system=parent.system,
                          parent_centring=parent.centring, index=2, n_extra=10,
                          n_seen=0, p0=0.1, p_value=1.0, verdict=verdict)


def test_a_refuted_supercell_sits_directly_below_its_parent_and_nothing_else_moves():
    """The whole ordering rule, on hand-built checks.

    A refuted child waits for every parent that refutes it, so it lands below
    the lowest-ranked of them; candidates between the two keep their places
    above it; a child already below its parent stays put; and a supported or
    undecided check moves nothing here.  An undecided one is no evidence at
    all, and a supported one is :func:`above_supported_parents`'s to act on.
    """
    a, b, c, d, e, f = (_candidate(4.0 + 0.1 * i) for i in range(6))
    a.supercell_checks = [_check(c, "refuted"), _check(e, "refuted")]
    b.supercell_checks = [_check(f, "supported")]
    d.supercell_checks = [_check(c, "refuted")]
    f.supercell_checks = []
    e.supercell_checks = [_check(f, "undecided")]
    assert below_refuting_parents([a, b, c, d, e, f]) == [b, c, d, e, a, f]
    assert below_refuting_parents([b, c, d, e, f]) == [b, c, d, e, f]


def test_a_supported_supercell_sits_directly_above_its_parent_and_a_refuted_one_never_rises():
    """The mirror rule (WP-1510), on hand-built checks.

    A supported child moves up to directly above the highest-ranked parent
    supporting it, and the candidates between keep their order below it.  Two
    children of one parent keep their own order above it.  A child already
    above its parent stays put.  A child refuted against any parent is never
    moved up, even where another check supports it, so the two halves never
    pull one candidate both ways.  An undecided check moves nothing.
    """
    a, b, c, d, e, f, g = (_candidate(4.0 + 0.1 * i) for i in range(7))
    a.supercell_checks = [_check(c, "supported")]      # already above c
    d.supercell_checks = [_check(b, "supported")]
    f.supercell_checks = [_check(b, "supported"), _check(c, "supported")]
    e.supercell_checks = [_check(b, "supported"), _check(c, "refuted")]
    g.supercell_checks = [_check(b, "undecided")]
    ranked = [a, b, c, d, e, f, g]
    assert above_supported_parents(ranked) == [a, d, f, b, c, e, g]
    # composed as consensus composes them, e stays under the c that refutes it
    both = above_supported_parents(below_refuting_parents(ranked))
    assert both == [a, d, f, b, c, e, g]
    assert both.index(e) > both.index(c)


def test_a_supercell_the_pattern_shows_rises_above_its_parent_and_a_phantom_does_not(
        cubic_peaks):
    """The pair through the check, both ways, on synthetic lists.

    The same two cells, the cubic truth and a c × 2 cell, ranked parent first
    as corroboration would put a cell more engines found.  When the pattern
    carries the doubled cell's lines, its extras are seen on lines the cubic
    cell cannot index, the check reads supported, and the larger cell moves
    above.  When only the cubic cell's lines exist, the same pair reads refuted
    and the larger cell stays below.
    """
    double = (TRUE_A, TRUE_A, 2 * TRUE_A, 90.0, 90.0, 90.0)

    def pair():
        parent = _candidate(TRUE_A)
        child = _candidate(TRUE_A, cell=double, system="tetragonal",
                           lattice_group="P 4/m m m", volume=2 * TRUE_A ** 3)
        return parent, child

    for peaks, verdict, first in (
            (_peak_list(double, "P 4/m m m"), "supported", "child"),
            (cubic_peaks, "refuted", "parent")):
        parent, child = pair()
        ranked = [parent, child]
        supercell_checks(ranked, peaks, q_match=peaks.q_esd(), k_sigma=3.0)
        (check,) = child.supercell_checks
        assert check.verdict == verdict
        if verdict == "supported":
            assert check.n_seen_unexplained == check.n_seen == check.n_extra
        else:
            assert check.n_seen_unexplained == check.n_seen == 0
        ordered = above_supported_parents(below_refuting_parents(ranked))
        assert ordered[0] is (child if first == "child" else parent)


def test_the_check_screens_each_cell_on_its_own_corrected_lines(cubic_peaks,
                                                                monkeypatch):
    """WP-2030, on #941's containment check: which lines a parent indexes is
    read on the parent's own shift correction, never the child's.

    ``screen_for`` hands each candidate its own ``scored_positions``; a parent
    read on the child's lines indexes none of them and every extra the child
    sees reads unexplained, which is "supported" for the wrong reason.
    """
    from rietx.indexing import screen
    from rietx.indexing.engines import scored_positions

    double = (TRUE_A, TRUE_A, 2 * TRUE_A, 90.0, 90.0, 90.0)
    parent = _candidate(TRUE_A).model_copy(update={
        "shift_template": "constant", "shift_coefficient": 0.03})
    child = _candidate(TRUE_A, cell=double, system="tetragonal",
                       lattice_group="P 4/m m m", volume=2 * TRUE_A ** 3)
    seen = []
    real = screen.screen_candidate

    def spy(pattern, cell, system, centring, **kwargs):
        seen.append((tuple(cell), kwargs["q_obs"]))
        return real(pattern, cell, system, centring, **kwargs)

    monkeypatch.setattr(screen, "screen_candidate", spy)
    supercell_checks([parent, child], cubic_peaks, q_match=cubic_peaks.q_esd(),
                     k_sigma=3.0)
    by_cell = dict(seen)
    assert np.array_equal(by_cell[tuple(float(v) for v in parent.cell)],
                          scored_positions(cubic_peaks, parent)[0])
    assert np.array_equal(by_cell[tuple(float(v) for v in child.cell)],
                          scored_positions(cubic_peaks, child)[0])
    assert not np.array_equal(*by_cell.values())


def test_a_phantom_supercell_is_refuted_graded_down_and_told_where_to_look(
        cubic_peaks):
    """The check on a list, the caveat it raises, and the message that names it.

    The doubled cell indexes every observed line and adds lines nobody saw, so
    it moves below the true cell, is refuted rather than capped, and says which
    parent, how many extras, how many seen, and where the first missing one is.
    The parent is asked too, and has no parent of its own: ``[]``, not ``None``.
    """
    from rietx.indexing.diagnostics import candidate_diagnostics

    truth = _candidate(TRUE_A)
    doubled = _candidate(TRUE_A, cell=(TRUE_A, TRUE_A, 2 * TRUE_A, 90.0, 90.0,
                                       90.0),
                         system="tetragonal", lattice_group="P 4/m m m",
                         volume=2 * TRUE_A ** 3)
    ranked = [doubled, truth]
    supercell_checks(ranked, cubic_peaks, q_match=cubic_peaks.q_esd(),
                     k_sigma=3.0)
    assert truth.supercell_checks == []
    (check,) = doubled.supercell_checks
    assert check.verdict == "refuted" and check.index == 2
    assert check.parent_cell == truth.cell and check.n_seen == 0
    assert check.absent_two_theta == sorted(check.absent_two_theta)
    assert below_refuting_parents(ranked) == [truth, doubled]
    assert above_supported_parents([truth, doubled]) == [truth, doubled]

    caveats, verdict = _gate(doubled)
    assert caveats == ["supercell_refuted"] and verdict == "low"
    assert "supercell_refuted" in INDEX_REFUTING_CAVEATS
    (diag,) = [d for d in candidate_diagnostics(doubled)
               if d.code == "INDEX_SUPERCELL_REFUTED"]
    assert f"{check.n_extra} extra line(s)" in diag.message
    assert f"{check.absent_two_theta[0]:.3f}°" in diag.where[-1]


def test_consensus_asks_every_engine_candidate_and_orders_by_the_answer(
        cubic_peaks):
    """Wired where the order is made, so a streamed list agrees with the final.

    Every engine candidate comes out of consensus asked (``[]`` or a list,
    never ``None``), and no candidate the check refutes sits above a parent
    that refutes it.
    """
    spec, result = _cubic_search(cubic_peaks)
    outcome = consensus([result], cubic_peaks, spec=spec, ambiguity=False)
    assert outcome.candidates
    assert all(c.supercell_checks is not None for c in outcome.candidates)
    keys = [(c.cell, c.system, c.centring) for c in outcome.candidates]
    for rank, cand in enumerate(outcome.candidates):
        for check in cand.supercell_checks:
            if check.verdict == "refuted":
                parent = (check.parent_cell, check.parent_system,
                          check.parent_centring)
                assert keys.index(parent) < rank


# ----------------------------------------------------------------------
# the detectors
# ----------------------------------------------------------------------
def test_structure_from_candidate_carries_a_dummy_atom_and_no_absences():
    """Both footguns, asserted rather than only documented.

    The absence-free default is the load-bearing half: a group with reflection
    conditions would excuse an oversized cell's phantom reflections as
    extinctions, which is precisely how such a cell passes validation.
    """
    structure = structure_from_candidate(_candidate(TRUE_A))
    phase = structure.phases[0]
    assert phase.space_group == "P m -3 m"          # holohedry, no conditions
    assert len(phase.atoms) == 1                    # Phase._nonempty needs one
    assert phase.cell.a.value == pytest.approx(TRUE_A)

    centred = _candidate(TRUE_A, centring="F", lattice_group="")
    assert structure_from_candidate(centred).phases[0].space_group == "F m -3 m"


def test_absent_reflections_reads_the_fitted_background():
    """The detector on hand-made arrays: one position with a peak, one without."""
    tt = np.arange(20.0, 25.0, 0.01)
    bkg = np.full_like(tt, 100.0)
    y = bkg + 500.0 * np.exp(-0.5 * ((tt - 21.0) / 0.05) ** 2)
    sigma = np.sqrt(y)
    absent, ratio = absent_reflections(tt, y, bkg, sigma,
                                       np.array([21.0, 23.0]),
                                       np.array([0.12, 0.12]))
    assert absent == [23.0]
    assert ratio[0] < 3.0
    # a position outside the fitted range is *not* evidence of absence
    assert absent_reflections(tt, y, bkg, sigma, np.array([40.0]),
                              np.array([0.12]))[0] == []


@pytest.mark.parametrize("factor,expect_absent,expect_unmatched", [
    (1.0, 0, 0),                     # the truth
    (2.0, "most", 0),                # doubled cell: the oversized signature
    (1.01, "some", "many"),          # wrong metric: caught from both sides
])
def test_le_bail_validation_separates_the_failure_modes(lab6_pattern, factor,
                                                        expect_absent,
                                                        expect_unmatched):
    """The measurement the module's reasoning rests on, pinned.

    Read it by column rather than by row: Rwp is decisive on a wrong *metric* and
    silent on an *oversized* cell, where only ``predicted_but_absent`` sees it;
    the wrong metric is caught instead by ``unmatched_observed``.  That is why
    all three travel together and why none of them is the score.  Under the
    Pawley fit (WP-2011) the wrong metric's background stays near the truth, so
    the fitted-background count sees its displaced lines too (14 of its 30); the Le
    Bail fit's sank, and that count read 0.

    The bars are qualitative on purpose (``most``, ``some``, ``many``) — the
    exact counts are noise-seed-dependent and quoted in the module docstring,
    whereas what must not regress is the *separation*.
    """
    validation = validate_by_pawley(_candidate(TRUE_A * factor), lab6_pattern,
                                   _instrument())
    assert validation.status == "converged"
    assert validation.mode == "pawley"
    if expect_absent == 0:
        assert validation.predicted_but_absent == 0
    elif expect_absent == "some":
        assert validation.predicted_but_absent > 0
    else:
        assert validation.predicted_but_absent > 0.5 * validation.n_reflections
    if expect_unmatched == 0:
        assert validation.unmatched_observed == 0
    else:
        assert validation.unmatched_observed > 20
    assert len(validation.predicted_but_absent_two_theta) == \
        validation.predicted_but_absent


def test_the_validation_counts_unmatched_peaks_by_its_own_rule(monkeypatch):
    """The count is a peak's height alone and no tick within 0.08° (at Cu Kα), on
    every tick a declared extra peak's included.  The report's list asks a peak
    to stand clear of the residual beside it too, and matches nothing (WP-2004)."""
    from types import SimpleNamespace

    from rietx.indexing.workflow import _unmatched_observed

    tt = np.arange(20.0, 30.0, 0.01)
    resid = np.zeros(tt.size)
    for at, height in ((22.00, 9.0), (22.08, 9.0), (24.05, 20.0), (26.1, 4.9),
                       (28.0, -30.0), (29.0, 12.0)):
        resid[int(np.argmin(np.abs(tt - at)))] = height
    # the pair at 22° shares a 4.5σ saddle: two peaks by height, one standing clear
    resid[(tt > 22.005) & (tt < 22.075)] = 4.5
    result = SimpleNamespace(
        two_theta=tt.tolist(), y_obs=(100.0 + resid).tolist(),
        y_calc=[100.0] * tt.size, ticks={"a": [24.0], "(extra)": [29.0]},
        sig=lambda: np.ones(tt.size))
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    np.testing.assert_allclose(_unmatched_observed(result, ins), [22.00, 22.08])
    # and the window is Layer 0's name, not a second number
    from rietx.report import layer0
    monkeypatch.setattr(layer0, "LAYER0_MATCH_TOL_DEG", 0.03)
    ins.profile.w.value = 1e-4
    np.testing.assert_allclose(_unmatched_observed(result, ins), [22.00, 22.08, 24.05])


@pytest.mark.parametrize("wavelength, fwhm, tolerance", [
    (1.5405929, 0.01, 0.08),    # copper keeps the whole of it at every width
    (1.5405929, 0.40, 0.08),
    (2.4, 0.01, 0.08),          # and nothing longer goes past it
    (0.41, 0.005, 0.0213),      # 0.08·0.41/1.5405: a sharp synchrotron line
    (0.5594, 0.10, 0.05),       # half a width, where that is the larger
    (0.5594, 0.40, 0.08),       # half a width is 0.2°, over the upper limit
])
def test_the_unmatched_count_scales_with_wavelength(wavelength, fwhm, tolerance):
    """min(0.08°, max(0.08°·λ/1.5405 Å, FWHM/2)), FWHM the nearest line's
    fitted width (settled on #1059, 2026-12-25)."""
    from types import SimpleNamespace

    from rietx.indexing.workflow import _unmatched_observed

    ins = rx.Instrument.debye_scherrer(wavelength=wavelength)
    for name in "uvxy":
        getattr(ins.profile, name).value = 0.0
    ins.profile.w.value = fwhm ** 2
    tt = np.arange(20.0, 30.0, 0.0005)

    def counted(offset):
        resid = np.zeros(tt.size)
        resid[int(np.argmin(np.abs(tt - 25.0 - offset)))] = 9.0
        return len(_unmatched_observed(SimpleNamespace(
            two_theta=tt.tolist(), y_obs=(100.0 + resid).tolist(),
            y_calc=[100.0] * tt.size, ticks={"a": [21.0, 25.0]},
            sig=lambda: np.ones(tt.size)), ins))

    assert (counted(tolerance - 0.001), counted(tolerance + 0.001)) == (0, 1)


def test_the_validation_fits_a_supercell_as_well_as_its_parent(lab6_pattern):
    """Why ``rwp`` is silent on an oversized cell, pinned (WP-2011).

    The doubled cell predicts a line at every position the truth does, so a
    converged decomposition gives it the truth's fit and more freedom besides.
    One Le Bail pass read 0.354 against 0.234 here: a gap its stall made, which
    the diagnostics quoted as if the lattice had.
    """
    truth = validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument())
    doubled = validate_by_pawley(_candidate(2.0 * TRUE_A), lab6_pattern,
                                 _instrument())
    assert doubled.rwp == pytest.approx(truth.rwp, rel=0.01), (
        doubled.rwp, truth.rwp)


def test_the_validation_record_names_its_fit_on_every_path(lab6_pattern,
                                                            monkeypatch):
    """``PawleyValidation.mode``'s two writers and its default (WP-2011).

    A record from before schema 0.60 has no key and was a Le Bail fit, so the
    default reads ``"lebail"``; both writers in ``validate_by_pawley`` name
    the fit that ran, the failed path included.
    """
    from rietx.refine import Refinement
    from rietx.schemas.indexing import PawleyValidation

    old = PawleyValidation.model_validate(
        {"rwp": 0.2, "gof": 1.5, "space_group": "P m -3 m", "n_reflections": 28})
    assert old.mode == "lebail"

    def raises(self, *a, **kw):
        raise ValueError("a fit the physics refuses")

    monkeypatch.setattr(Refinement, "fit", raises)
    failed = validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument())
    assert failed.status == "failed" and failed.mode == "pawley"


def test_the_cell_check_runs_le_bail_when_asked_and_refuses_any_other_mode(
        lab6_pattern, monkeypatch):
    """``validate_by_pawley(mode="lebail")`` runs Le Bail and says so (WP-2062).

    Yue's ruling of 2026-12-04 kept the option of Le Bail.  The likeliest
    misuse is ``mode="rietveld"``, which a candidate cannot honour, having no
    structure; it is refused before any fit, naming both modes.
    """
    from rietx.refine import Refinement

    lebail = validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument(),
                                mode="lebail")
    assert lebail.mode == "lebail" and lebail.status != "failed"
    assert np.isfinite(lebail.rwp) and lebail.n_reflections > 0

    def reached(self, *a, **kw):
        raise AssertionError("the fit ran before the refusal")

    monkeypatch.setattr(Refinement, "fit", reached)
    with pytest.raises(ValueError, match="mode takes 'lebail' or 'pawley'"):
        validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument(),
                           mode="rietveld")
    with pytest.raises(ValueError, match="did you mean 'lebail'"):
        validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument(),
                           mode="lebial")


def test_each_old_name_of_the_cell_check_names_its_replacement():
    """The ``lebail`` names WP-2062 renamed raise naming the new one, and a
    record written under the old keys still reads."""
    import rietx
    import rietx.indexing
    from rietx.schemas.indexing import CandidateEvidence, candidate_evidence

    with pytest.raises(AttributeError, match=r"use rietx\.PawleyValidation"):
        rietx.LeBailValidation  # noqa: B018
    with pytest.raises(AttributeError, match=r"call rietx\.indexing\.validate_by_pawley"):
        rietx.indexing.validate_by_lebail  # noqa: B018
    cand = _candidate(TRUE_A)
    with pytest.raises(AttributeError, match="did you mean 'pawley'"):
        cand.lebail  # noqa: B018
    row = candidate_evidence(0, cand)
    for old, new in (("lebail_status", "pawley_status"), ("lebail_rwp", "pawley_rwp")):
        with pytest.raises(AttributeError, match=f"did you mean '{new}'"):
            getattr(row, old)

    stored = cand.model_dump(mode="json")
    stored["lebail"] = stored.pop("pawley")
    assert CellCandidate.model_validate(stored).pawley == cand.pawley
    stored_row = row.model_dump(mode="json")
    stored_row["lebail_status"] = stored_row.pop("pawley_status")
    stored_row["lebail_rwp"] = stored_row.pop("pawley_rwp")
    assert CandidateEvidence.model_validate(stored_row) == row
    # an explicit new-name value wins, as in every renamed field's migration,
    # and a second field arriving under its old key alone still moves
    both = CandidateEvidence.model_validate({**stored_row, "pawley_rwp": 0.1})
    assert both.pawley_rwp == 0.1
    assert both.pawley_status == row.pawley_status


def test_a_failed_check_reports_nothing_measured(lab6_pattern, monkeypatch):
    """A check whose fit raised counts nothing, so it says ``None`` (WP-2329).

    Before, it wrote 0 and ``[]``, which every reader took as "checked, none
    absent".  Each reader of the four fields is asked here: the evidence row,
    the result's summary line, the plot title and legend, and the
    candidate's diagnostics.
    """
    import matplotlib

    from rietx.indexing.diagnostics import candidate_diagnostics
    from rietx.refine import Refinement
    from rietx.schemas.common import Provenance
    from rietx.schemas.indexing import candidate_evidence
    from rietx.viz.indexing import plot_validation

    def raises(self, *a, **kw):
        raise ValueError("a fit the physics refuses")

    monkeypatch.setattr(Refinement, "fit", raises)
    failed = validate_by_pawley(_candidate(TRUE_A), lab6_pattern, _instrument())
    assert failed.status == "failed"
    assert (failed.predicted_but_absent, failed.unmatched_observed,
            failed.predicted_but_absent_two_theta,
            failed.unmatched_observed_two_theta,
            failed.predicted_but_absent_hkl) == (None,) * 5

    cand = _candidate(TRUE_A, pawley=failed)
    row = candidate_evidence(0, cand)
    assert (row.predicted_but_absent, row.unmatched_observed) == (None, None)
    text = str(IndexingResult(candidates=[cand], engines_run=sorted(engine_names()),
                              validated=True, provenance=Provenance(package_version="t")))
    assert "Pawley check failed" in text and "reflections absent" not in text
    codes = {d.code for d in candidate_diagnostics(cand)}
    assert "INDEX_PREDICTED_BUT_ABSENT" not in codes

    matplotlib.use("Agg")
    fig = plot_validation(failed)
    ax = fig.axes[0]
    title = " ".join(ax.get_title().split())       # the line wraps to its page
    assert "absences not checked" in title and "Rwp" not in title
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [
        "predicted but absent (not checked)", "unmatched observed (not checked)"]

    # a record written before 0.63 carries 0 and [] on its failed check; the
    # readers go by its status, so it does not read as "none absent" either
    legacy = failed.model_copy(update={
        "predicted_but_absent": 0, "unmatched_observed": 0,
        "predicted_but_absent_two_theta": [], "unmatched_observed_two_theta": []})
    text = str(IndexingResult(candidates=[_candidate(TRUE_A, pawley=legacy)],
                              engines_run=sorted(engine_names()), validated=True,
                              provenance=Provenance(package_version="t")))
    assert "Pawley check failed" in text and "reflections absent" not in text
    ax = plot_validation(legacy).axes[0]
    assert "absences not checked" in " ".join(ax.get_title().split())
    assert [t.get_text() for t in ax.get_legend().get_texts()] == [
        "predicted but absent (not checked)", "unmatched observed (not checked)"]

    # a check that ran and found nothing keeps 0 and [], which now mean that
    ran = PawleyValidation(rwp=0.2, gof=1.3, space_group="P m -3 m",
                           n_reflections=28, predicted_but_absent=0,
                           unmatched_observed=0, predicted_but_absent_two_theta=[],
                           predicted_but_absent_hkl=[])
    assert ran.predicted_but_absent_two_theta == []
    with pytest.raises(ValueError, match="paired by index"):
        PawleyValidation(rwp=0.2, gof=1.3, space_group="P m -3 m",
                         n_reflections=28, predicted_but_absent_hkl=[(1, 0, 0)])


def test_negative_residual_peaks_cannot_serve_as_the_absent_detector(lab6_pattern):
    """The plan's own mechanism, measured false and pinned so it is not retried.

    Le Bail extraction takes each intensity from the counts under its profile, so
    a reflection predicted where there is nothing gets nothing and leaves **no
    negative residual to detect**.  A cell twice too long, seven in eight of whose
    reflections are absent, shows one of 151 reflections 5σ under the curve, and the
    certified cell none of 28.  Until #1552 the extraction dropped the counts
    below the background, and 23 of the certified cell's 28 read under −5σ: that was
    the extraction's bias, and no more a detector.
    """
    from rietx.indexing.workflow import validation_plan
    from rietx.refine import Refinement
    from rietx.report.layer0 import LAYER0_MATCH_TOL_DEG

    def negative(a):
        """Reflections 5σ under the curve of the Le Bail fit of a cubic cell a."""
        cand = _candidate(a)
        ref = Refinement(structure_from_candidate(cand), _instrument(), history=False)
        result = ref.fit(lab6_pattern, mode="lebail",
                         plan=validation_plan(cand, _instrument(),
                                              two_theta_max=float(
                                                  max(lab6_pattern.two_theta))))
        tt = np.asarray(result.two_theta)
        resid = (np.asarray(result.y_obs) - np.asarray(result.y_calc)) / result.sig()
        near = [np.abs(tt - t) <= LAYER0_MATCH_TOL_DEG
                for ticks in result.ticks.values() for t in ticks]
        return sum(np.min(resid[m]) <= -5.0 for m in near if m.any()), len(near)

    (true_cell, _), (doubled, n_refl) = negative(TRUE_A), negative(2 * TRUE_A)
    assert true_cell == 0
    assert doubled < 0.05 * n_refl, (
        "if this ever separates a correct cell from an oversized one, "
        "re-measure before reaching for it — it did not in WP-1024")
    assert validate_by_pawley(_candidate(TRUE_A), lab6_pattern,
                              _instrument()).predicted_but_absent == 0


# ----------------------------------------------------------------------
# end to end
# ----------------------------------------------------------------------
def test_index_pattern_recovers_the_cell_and_refutes_its_supercells(lab6_pattern):
    """The closed loop, picking its own peaks: pattern in, gated cell out."""
    result = index_pattern(
        data=lab6_pattern, instrument=_instrument(),
        spec=SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=12.0,
                        max_volume=1500.0, budget_seconds=120.0,
                        shift_allowance_deg=1e-9))
    best = result.best_or_none()
    assert best is not None, [c.confidence_caveats for c in result.candidates]
    assert best.cell[0] == pytest.approx(TRUE_A, abs=2e-4)
    assert best.confidence == "high"
    assert sorted(best.found_by) == sorted(engine_names())
    assert best.pawley is not None and best.pawley.predicted_but_absent == 0
    assert result.validated and result.search_complete == {"cubic": True}
    assert result.provenance.notes["engines"] == ", ".join(engine_names())

    # the supercells that index every observed line are refuted by the
    # pattern, not by the panel — this is the blind spot validation exists to
    # close.  Since C3 (thresholds 1.12) the refutation is the pairwise check
    # (``supercell_refuted``: the lines a superlattice adds over the truth,
    # that no extinction could remove, are seen no more often than chance)
    # and the line screen's absent count **caps**.  Only the checked subset
    # carries a verdict: validation costs a refinement each, so the rest must
    # say **not_validated** rather than look clean, and that half of the
    # claim is the one a widening candidate list can break.
    supercells = [c for c in result.candidates if c.volume > 2 * best.volume]
    assert supercells, "the F/I supercells should be proposed and then refuted"
    tested = [c for c in supercells if c.pawley is not None]
    assert tested, "no supercell reached validation at all"
    for cand in supercells:
        assert cand.confidence != "high"
        if cand.pawley is None:
            assert "not_validated" in cand.confidence_caveats
            continue
        assert cand.pawley.absent_source == "line_screen"
        assert "predicted_but_absent" in cand.confidence_caveats
        assert any(d.code == "INDEX_PREDICTED_BUT_ABSENT"
                   for d in cand.diagnostics)
    # the true superlattices — the 2a cells and the P description of the
    # a√2 I lattice — are refuted against their parents and grade low
    doubled = [c for c in supercells if c.cell[0] == pytest.approx(2 * TRUE_A, rel=1e-3)]
    assert len(doubled) >= 2
    for cand in doubled + [c for c in supercells if c.centring == "P"
                           and c.cell[0] == pytest.approx(np.sqrt(2) * TRUE_A, rel=1e-3)]:
        assert cand.confidence == "low"
        assert any(k.verdict == "refuted" for k in cand.supercell_checks or []), cand.cell
        assert "supercell_refuted" in cand.confidence_caveats
    # the a√2 I cell is no superlattice (primitive volume 2.83× the truth's):
    # it misses the 321 line and predicts three lines P has none at (M = 7,
    # 15, 23), so neither direction of the containment check is asked and
    # the screen's two windowed absences cap it at medium — what a true
    # cell reads on lab data (C3: magnetite 2) and so never a
    # refutation.  It ranks below the truth and cannot reach ``high``.
    (root2,) = [c for c in supercells if c.centring == "I"
                and c.cell[0] == pytest.approx(np.sqrt(2) * TRUE_A, rel=1e-3)]
    assert root2.confidence == "medium"
    assert root2.confidence_caveats == ["predicted_but_absent"]
    assert root2.pawley.predicted_but_absent_uncancellable_in_window >= 1
    assert result.candidates.index(root2) > result.candidates.index(best)
    # the density compared across candidates (#941's follow-up), written by
    # the run: the truth is the cleanest (excess 0), the a√2 I cell carries
    # its windowed absences over and above it, which the raw count shares
    # with magnetite's and PbSO₄'s true cells
    assert best.pawley.predicted_but_absent_excess_in_window == 0.0
    assert root2.pawley.predicted_but_absent_excess_in_window == pytest.approx(
        root2.pawley.predicted_but_absent_uncancellable_in_window)


def test_a_peaks_only_run_abstains_by_declaration(cubic_peaks):
    """No pattern ⇒ no whole-profile test ⇒ nothing reaches ``high``.

    The *result* abstains rather than one field being quietly downgraded, which is
    why ``INDEX_NOT_VALIDATED`` is a result-level diagnostic and not a note on a
    candidate.
    """
    result = index_pattern(
        cubic_peaks,
        spec=SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=12.0,
                        max_volume=1500.0, budget_seconds=120.0,
                        shift_allowance_deg=1e-9))
    assert result.candidates and result.best_or_none() is None
    assert not result.validated
    top = result.candidates[0]
    assert top.cell[0] == pytest.approx(TRUE_A, abs=2e-3)
    assert top.confidence == "medium"
    assert top.confidence_caveats == ["not_validated"]
    codes = {d.code for d in result.diagnostics}
    assert "INDEX_NOT_VALIDATED" in codes and "INDEX_ABSTAINED" not in codes


def test_a_short_clean_list_is_searched_ranked_and_capped():
    """The fluorite defect in miniature (WP-1043): fifteen clean cubic lines
    are fifteen-fold over-determined for a one-parameter metric, and the
    pre-1043 gate refused to search them because twenty is where the classical
    figures are *scored*.  Now the search runs — restricted to the systems
    ``MIN_LINES_PER_DOF`` supports — the reduced panel ranks, each absent
    figure carries its reason, and the ``fom_panel_reduced`` caveat caps the
    grade instead of a refusal standing in front of the answer."""
    peaks = _peak_list((TRUE_A,) * 3 + (90.0,) * 3, two_theta_max=100.0)
    assert len(peaks.usable()) < PEAK_MIN_USABLE_LINES
    result = index_pattern(
        peaks, spec=SearchSpec(systems=("cubic", "monoclinic"), min_d_axis=2.0,
                               max_d_axis=12.0, max_volume=1500.0,
                               budget_seconds=120.0, shift_allowance_deg=1e-9))
    # searched, not abstained — and only where the line count supports it:
    # monoclinic needs 20 lines at 5 per DOF, so the request is narrowed
    assert result.quality.supports_indexing
    assert result.systems_searched == ["cubic"]
    codes = {d.code for d in result.diagnostics}
    assert "INDEX_DATA_INSUFFICIENT" not in codes
    assert "PEAK_LIST_TOO_SHORT" in codes
    # the narrowing is said by the run-level message, and its suggestion asks
    # for no search the list cannot support (WP-2149): monoclinic is named
    # with the lines it needs, never as a system to search
    not_covered = next(d for d in result.diagnostics
                       if d.code == "INDEX_SYSTEMS_NOT_COVERED")
    assert "monoclinic" in not_covered.message
    asked = not_covered.suggestion.split(" before ")[0]
    assert asked.startswith("Search ") and "monoclinic" not in asked
    # ranked by the reduced panel, the truth first, reasons on the report
    assert result.candidates
    top = result.candidates[0]
    assert top.cell[0] == pytest.approx(TRUE_A, abs=2e-3)
    names = [f.name for f in top.fom]
    assert "m20" not in names and "f_n" not in names
    assert "indexed_fraction" in names
    assert set(result.quality.fom_undefined) == {"m20", "f_n"}
    # capped, uniformly: the grade is a field on the answer, not a gate in
    # front of it — and ``high`` stays exactly as unreachable as before
    for cand in result.candidates:
        assert "fom_panel_reduced" in cand.confidence_caveats
    assert result.best_or_none() is None

    # the evidence view agrees with the result it projects, by construction
    ev = result.evidence()
    assert ev.fom_undefined == result.quality.fom_undefined
    assert set(ev.fom_ranked) == set(names)
    assert set(ev.candidates[0].fom) == set(ev.fom_ranked)
    assert all(any(c.name == "fom_panel_reduced" and c.kind == "capping"
                   for c in cand.caveats)
               for cand in ev.candidates)


def test_a_lowered_min_volume_does_not_silence_the_small_cell_caveat():
    """Mike's answer 9 on #1059: the caveat tests 15 Å³ whatever floor the
    caller set, since a lower floor is what lets a small wrong cell in, and its
    text calls no small cell a fraction of the true one."""
    a = 2.35                                      # 13.0 Å³, a real answer here
    result = index_pattern(
        _peak_list((a,) * 3 + (90.0,) * 3),
        spec=SearchSpec(systems=("cubic",), min_volume=5.0,
                        shift_allowance_deg=1e-9))
    small = [c for c in result.candidates if c.volume < 15.0]
    assert any(c.cell[0] == pytest.approx(a, abs=1e-3) for c in small)
    for cand in small:
        assert "volume_too_small" in cand.confidence_caveats
        said = next(d for d in cand.diagnostics
                    if d.code == "INDEX_VOLUME_TOO_SMALL")
        assert "min_volume" in said.suggestion
        for text in (said.message, said.suggestion):
            assert "fraction of" not in text and "sub-cell" not in text


def test_a_coarse_list_is_searched_and_every_cell_says_so():
    """Mike's answer 4 on #1059.  A fitted list whose median σ(Q)/Q is over the
    bar was refused before any engine ran; it is searched, the true cell is
    listed, and every candidate carries the capping caveat."""
    exact = _peak_list((TRUE_A,) * 3 + (90.0,) * 3)
    tt = exact.two_theta()
    tt = tt + np.random.default_rng(3).normal(0.0, 0.05, tt.size)
    coarse = PeakList.from_positions(np.sort(tt), LAM, two_theta_esd=0.08)
    coarse = coarse.model_copy(update={"source": "fitted"})
    spec = SearchSpec(systems=("cubic",), min_d_axis=2.0, max_d_axis=12.0,
                      max_volume=1500.0, shift_allowance_deg=1e-9)
    result = index_pattern(coarse, spec=spec)
    assert result.engines_run and result.systems_searched == ["cubic"]
    codes = {d.code: d for d in result.diagnostics}
    assert "INDEX_DATA_INSUFFICIENT" not in codes
    assert (f"{result.quality.relative_sigma_q_median:.2e}"
            in codes["PEAK_POSITION_PRECISION"].message)
    assert any(c.centring == "P" and c.cell[0] == pytest.approx(TRUE_A, abs=0.01)
               for c in result.candidates)
    for cand in result.candidates:
        assert "position_precision_low" in cand.confidence_caveats
        assert cand.confidence != "high"


def _four_lines(shift_third_by: float = 0.0) -> PeakList:
    tt = _peak_list((TRUE_A,) * 3 + (90.0,) * 3).two_theta()[:4].copy()
    tt[2] += shift_third_by
    return PeakList.from_positions(tt, LAM, two_theta_esd=0.005)


def test_four_lines_are_searched_in_cubic_and_all_four_must_fit():
    """Mike's answer 4 on #1059, the short arm.  The default request is all
    seven systems; four lines search cubic alone, the true cell is listed and
    capped, and a declared count of two misses does not loosen the rule."""
    result = index_pattern(_four_lines())
    assert result.systems_searched == ["cubic"]
    assert any(c.centring == "P" and c.cell[0] == pytest.approx(TRUE_A, abs=2e-3)
               for c in result.candidates)
    for cand in result.candidates:
        assert cand.n_search_unindexed == 0
        assert "fom_panel_reduced" in cand.confidence_caveats
        assert cand.confidence != "high"

    # one line moved off the lattice: a cell that leaves it out is not listed
    moved = index_pattern(_four_lines(1.3), spec=SearchSpec(n_unindexed=2))
    assert not any(c.volume == pytest.approx(TRUE_A ** 3, rel=0.01)
                   for c in moved.candidates)
    assert all(c.n_search_unindexed == 0 for c in moved.candidates)


def test_four_lines_search_no_system_but_cubic():
    """A request without cubic is not honoured on four lines, where one of five
    to nineteen lines is: nothing is searched and the missing systems are
    named."""
    result = index_pattern(_four_lines(), spec=SearchSpec(systems=("tetragonal",)))
    assert result.systems_searched == [] and result.candidates == []
    missing = next(d for d in result.diagnostics
                   if d.code == "INDEX_SYSTEMS_NOT_COVERED")
    assert missing.suggestion.startswith("Search cubic before")


def test_three_lines_are_refused():
    peaks = _four_lines()
    peaks = peaks.model_copy(update={"peaks": peaks.peaks[:3]})
    result = index_pattern(peaks)
    assert result.engines_run == []
    assert "INDEX_DATA_INSUFFICIENT" in {d.code for d in result.diagnostics}


def test_the_weak_line_retry_never_runs_on_four_lines(monkeypatch):
    """The four-line rule is for a list that has four lines.  The weak-line
    retry leaving four of a longer list would search them with every line
    fitting by construction and replace the full list's answer, so it still
    asks for the five lines it asked for before the rule."""
    from tests.test_indexing_scheduler import _patch_registry, _stub

    log: list = []
    _patch_registry(monkeypatch, {"e1": _stub("e1", log), "e2": _stub("e2", log)})
    tt = _peak_list((TRUE_A,) * 3 + (90.0,) * 3).two_theta()[:12]

    def codes(n_strong):
        inten = np.where(np.arange(12) < n_strong, 100.0, 1.0)
        peaks = PeakList.from_positions(tt, LAM, two_theta_esd=0.005,
                                        intensity=inten)
        return {d.code for d in index_pattern(
            peaks, spec=SearchSpec(systems=("cubic",))).diagnostics}

    assert "INDEX_WEAK_LINE_RETRY" in codes(5)
    assert "INDEX_WEAK_LINE_RETRY" not in codes(4)


def test_restriction_honors_an_explicit_unsupported_request():
    """Two edges of :func:`_restrict_to_supported`, asserted on the function.

    A caller whose declared systems share *nothing* with the supported set is
    not silently handed an empty search — the same never-overridden rule as
    ``_adopt_measured_shift`` — and at or above the scoring bar the spec is
    untouched even when a declared system is under-determined, because that is
    the measured pre-1043 behaviour every acceptance row was quoted on."""
    from types import SimpleNamespace

    below_bar = SimpleNamespace(fom_undefined={"m20": "…", "f_n": "…"},
                                supports_indexing=True, n_usable=12,
                                systems_supported=["cubic", "tetragonal"])
    no_overlap = SearchSpec(systems=("monoclinic",))
    assert _restrict_to_supported(no_overlap, below_bar) is no_overlap

    at_bar = SimpleNamespace(fom_undefined={},
                             systems_supported=["cubic"])
    unrestricted = SearchSpec()
    assert _restrict_to_supported(unrestricted, at_bar) is unrestricted

    overlap = SearchSpec(systems=("cubic", "monoclinic"))
    assert _restrict_to_supported(overlap, below_bar).systems == ("cubic",)


def test_the_evidence_view_is_a_projection_with_caveat_kinds():
    """WP-1043: the gate's inputs, serialized — not a second copy of them.

    The refuting/capping split lived only in ``INDEX_REFUTING_CAVEATS``, a
    package constant no JSON consumer can see, so the serialized answer could
    name ``supercell_refuted`` and ``not_validated`` in the same list
    without saying that one argues against the cell and the other only says a
    question was never asked (``predicted_but_absent`` was the refuting
    example until thresholds 1.12 made it capping).  ``evidence()`` computes the view from the live
    fields on each call, so the two representations cannot disagree."""
    from typing import get_args

    from rietx.refine import _VERSION
    from rietx.schemas.common import Provenance
    from rietx.schemas.indexing import IndexingEvidence

    refuted = _candidate(
        TRUE_A, confidence="medium",
        confidence_caveats=["predicted_but_absent", "not_validated"],
        pawley=PawleyValidation(rwp=0.379, gof=2.1, space_group="P m -3 m",
                                n_reflections=153, predicted_but_absent=117,
                                unmatched_observed=0))
    unreached = _candidate(
        4.9, confidence="medium", confidence_caveats=["fom_panel_reduced"],
        pawley=None, fom=[])
    result = IndexingResult(
        candidates=[refuted, unreached], engines_run=sorted(engine_names()),
        systems_searched=["cubic"], search_complete={"cubic": True},
        validated=True, wavelength=LAM, n_usable_lines=17,
        provenance=Provenance(package_version=_VERSION,
                              created_utc="2026-08-07T00:00:00Z"))

    ev = result.evidence()
    assert [c.index for c in ev.candidates] == [0, 1]
    kinds = {c.name: c.kind for c in ev.candidates[0].caveats}
    assert kinds == {"predicted_but_absent": "capping",     # 1.12: caps (C3)
                     "not_validated": "capping"}
    assert ev.candidates[1].caveats[0].kind == "capping"

    # the three whole-profile figures travel together, and an unreached
    # validation is None — absent for cause, never zero
    first = ev.candidates[0]
    assert (first.validated, first.pawley_rwp, first.predicted_but_absent,
            first.unmatched_observed) == (True, 0.379, 117, 0)
    second = ev.candidates[1]
    assert (second.validated, second.pawley_rwp, second.predicted_but_absent,
            second.unmatched_observed) == (False, None, None, None)

    # panel membership comes from the first candidate that carries one
    assert ev.fom_ranked == [f.name for f in refuted.fom]
    assert ev.candidates[0].fom == {f.name: f.value for f in refuted.fom}
    assert ev.systems_searched == ["cubic"]

    # every member of the closed vocabulary gets a kind, and the partition is
    # exactly the refuting constant — so a new caveat cannot arrive unkinded
    all_caveats = _candidate(TRUE_A,
                             confidence_caveats=sorted(get_args(IndexCaveat)))
    every = {c.name: c.kind
             for c in IndexingResult(
                 candidates=[all_caveats], provenance=result.provenance,
             ).evidence().candidates[0].caveats}
    assert {n for n, k in every.items() if k == "refuting"} \
        == set(INDEX_REFUTING_CAVEATS)

    # the view is a schema: it survives the JSON round trip intact
    assert IndexingEvidence.model_validate_json(ev.model_dump_json()) == ev


@pytest.mark.slow
def test_a_restricted_search_is_not_a_verdict_about_the_specimen():
    """A search over three systems says nothing about the other four.

    This is the withdrawn multiphase claim made permanent.  Measured (tag
    ``guillemot-study``, check C): a two-parameter engine scores 47-60 % on
    single-phase orthorhombic/monoclinic patterns, 82-100 % on genuinely
    tetragonal or hexagonal ones and 69 % on a real mixture — **the bands
    overlap**, so a coverage score cannot tell a multiphase pattern from a
    single-phase one of lower symmetry than the engine reaches.  So the report
    names what it did not search, and nothing anywhere claims a second phase.
    """
    peaks = _peak_list((7.0, 8.0, 9.0, 90.0, 90.0, 90.0), "P m m m",
                       two_theta_max=45.0)
    # 900 s is a runaway guard, not a timer, sized the way
    # test_indexing_engines.BUDGET_SECONDS was on 2026-07-30 and for the same
    # reason.  The row below needs the orthorhombic search to *find* the cell,
    # so a budget the machine can miss turns that into an assertion about load:
    # 60 s serial against the old 180 s is a 3x margin, and under -n auto this
    # row was measured at 129-169 s, up to 94 % of its own guard.
    common = dict(min_d_axis=2.0, max_d_axis=12.0, max_volume=1500.0,
                  budget_seconds=900.0, shift_allowance_deg=1e-9)

    restricted = index_pattern(
        peaks, spec=SearchSpec(systems=("cubic", "tetragonal", "hexagonal"),
                               **common))
    assert "orthorhombic" not in restricted.systems_searched
    assert set(restricted.systems_searched) == {"cubic", "tetragonal",
                                               "hexagonal"}
    not_covered = next(d for d in restricted.diagnostics
                       if d.code == "INDEX_SYSTEMS_NOT_COVERED")
    assert "orthorhombic" in not_covered.where

    # **No code means "multiphase", and codes are what an agent branches on.**
    # Asserted on the vocabulary rather than by scanning the prose, because the
    # prose deliberately *contains* the word — INDEX_SYSTEMS_NOT_COVERED's own
    # suggestion warns against exactly this reading, and a text scan cannot tell a
    # warning from a claim.
    codes = ({d.code for d in restricted.diagnostics}
             | {d.code for c in restricted.candidates for d in c.diagnostics})
    assert codes, "a restricted search must say what it did not cover"
    assert not any("PHASE" in code for code in codes), codes
    assert restricted.best_or_none() is None

    # the same list, with the right system in scope: the cell is there all along
    found = index_pattern(peaks, spec=SearchSpec(systems=("orthorhombic",),
                                                 **common))
    assert found.candidates, "the orthorhombic truth must be reachable"
    axes = sorted(found.candidates[0].cell[:3])
    assert axes == pytest.approx([7.0, 8.0, 9.0], abs=2e-3)


def _monoclinic_engine_candidate(engine_cell, centring="P"):
    """A candidate fitted, as an engine would, in the setting it arrived at."""
    from rietx.indexing.engines import EngineCandidate
    from rietx.indexing.qspace import refine_candidate

    group = f"{centring} 1 2/m 1"
    refl = generate_reflections(group, engine_cell, LAM, 100.0)
    order = np.argsort(np.asarray(refl.d))[::-1]
    tt = np.degrees(2.0 * np.arcsin(LAM / (2.0 * np.asarray(refl.d)[order])))
    peaks = PeakList.from_positions(tt, LAM, two_theta_esd=0.005)
    hkl = np.asarray(refl.hkl, dtype=np.float64)[order]
    fit = refine_candidate(peaks.q(), peaks.q_esd(), hkl, system="monoclinic")
    cand = EngineCandidate(fit=fit, system="monoclinic", centring=centring,
                           engine="svd", hkl=hkl, line_index=np.arange(len(tt)),
                           n_lines=len(tt))
    return cand, peaks


def test_a_monoclinic_candidate_is_reported_in_its_conventional_setting():
    """WP-1923 (issue #779): the engine's β = 81.78° is reported as the
    conventional 98.22°, af and the esds re-set with it, and the engine's own
    cell and the change of basis kept beside it."""
    from rietx.indexing.engines import provisional_payload, to_cell_candidate
    from rietx.indexing.qspace import cell_esds
    from rietx.indexing.reduce import af_map

    cand, peaks = _monoclinic_engine_candidate(
        (4.541, 4.884, 10.198, 90.0, 81.78, 90.0))
    out = to_cell_candidate(cand, peaks)
    assert out.cell == pytest.approx((4.541, 4.884, 10.198, 90.0, 98.22, 90.0),
                                     abs=1e-6)
    assert out.engine_cell == pytest.approx(tuple(cand.fit.cell), rel=1e-12)
    assert out.change_of_basis == ((-1, 0, 0), (0, -1, 0), (0, 0, 1))
    assert np.allclose(out.af, af_map(out.change_of_basis) @ cand.fit.af,
                       rtol=1e-12)
    # a sign flip of a and b moves no esd
    assert np.allclose(out.cell_esd, cand.fit.cell_esd, rtol=1e-9)
    assert out.lattice_group == "P 1 2/m 1"
    assert out.volume == pytest.approx(cand.fit.volume, rel=1e-12)
    assert provisional_payload([cand])[0]["cell"] == pytest.approx(
        list(out.cell), abs=1e-6)

    # a C cell keeps its centring, and a mixing step re-derives the esds
    cand, peaks = _monoclinic_engine_candidate(
        (9.0, 5.0, 12.0, 90.0, 140.0, 90.0), centring="C")
    out = to_cell_candidate(cand, peaks)
    assert out.centring == "C" and out.lattice_group == "C 1 2/m 1"
    assert out.cell == pytest.approx((9.0, 5.0, 7.7159, 90.0, 91.4298, 90.0),
                                     abs=1e-4)
    assert out.change_of_basis == ((1, 0, 0), (0, 1, 0), (1, 0, 1))
    t = af_map(out.change_of_basis)
    assert np.allclose(out.cell_esd, cell_esds(t @ cand.fit.af,
                                               t @ cand.fit.cov_af @ t.T))

    # already conventional: the identity, recorded rather than left unasked
    cand, peaks = _monoclinic_engine_candidate(
        (4.541, 4.884, 10.198, 90.0, 98.22, 90.0))
    out = to_cell_candidate(cand, peaks)
    assert out.change_of_basis == ((1, 0, 0), (0, 1, 0), (0, 0, 1))
    assert out.engine_cell == out.cell


def test_the_fallback_panel_is_scored_at_the_resolution_like_the_search_panel(
        monkeypatch):
    """``to_cell_candidate`` builds its own panel when the engine brought none
    (a prior, or a ``_panel_for`` that raised); it must ask the reversed member
    the way ``_panel_for`` does, with the peak list's widths.  Spied, because on
    a clean list the two members' values can coincide."""
    from rietx.indexing import engines

    cand, peaks = _monoclinic_engine_candidate(
        (4.541, 4.884, 10.198, 90.0, 98.22, 90.0))
    assert not cand.fom
    calls = []
    real = engines.fom_panel
    monkeypatch.setattr(engines, "fom_panel",
                        lambda *a, **kw: calls.append(kw.get("fwhm_obs")) or real(*a, **kw))
    engines.to_cell_candidate(cand, peaks)
    engines._panel_for(cand, peaks, 3.0)
    assert len(calls) == 2 and all(w is not None for w in calls)
    assert np.array_equal(calls[0], calls[1])


@pytest.mark.parametrize("two_theta_max, slack", [(24.0, 0.2436), (140.0, 3.148),
                                                  (160.0, 6.499)])
def test_the_capture_window_follows_the_range_unclipped(two_theta_max, slack):
    """2·tan θ × 1 % at the top angle, with no floor and no cap (#1059): a
    synchrotron range gets under the old 0.3° and a far one over the old 6°."""
    from rietx.indexing.workflow import validation_plan, validation_window_slack_deg

    assert validation_window_slack_deg(two_theta_max) == pytest.approx(slack, abs=1e-3)
    plan = validation_plan(_candidate(TRUE_A), _instrument(), two_theta_max)
    assert {s.window_slack_deg for s in plan.stages} == {
        validation_window_slack_deg(two_theta_max)}
