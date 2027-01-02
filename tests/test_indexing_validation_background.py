"""``size_background=True`` sizes the validation fit's background, and only then (WP-2113).

Issue #1382: on forward-modelled silicon under a background falling from ~2300
to ~800 counts over 11-22°, the true cubic F cell's whole-pattern validation
left 72 ``unmatched_observed`` lines under the instrument's four Chebyshev
terms, 56 of them below silicon's first line at 28.4°: Layer 0 reads every
local maximum of a Δ/σ ≥ 5 band as a peak.  A caller may have the background
sized from the data (ruled on PR #1472).  These tests hold the default at the
declared background, whatever the route; the band at zero when sized; six
planted impurity lines, two on the band, still counted; and what the option can
hide, a broad hump.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.background.select import CHEBYSHEV_MAX_ORDER
from rietx.indexing import workflow
from rietx.indexing.workflow import _size_validation_background, validate_by_pawley
from rietx.schemas.indexing import CellCandidate
from rietx.schemas.instrument import BackgroundChebyshev, BackgroundPSpline
from tests._synthetic_silicon import A_SI, silicon_pattern

OUT = Path(__file__).parent / "output"
FIRST_SI_LINE = 28.0      # Si 111 is at 28.44°; nothing real lies below this
LIMITS = (10.0, 110.0)
INSTRUMENT = rx.Instrument.bragg_brentano(radiation="CuKa")
#: (2θ, peak counts) of the planted impurity: FWHM 0.06°, two on the band
PLANTED = ((20.0, 1500.0), (24.0, 1000.0), (35.0, 1500.0), (41.0, 800.0),
           (52.0, 600.0), (63.0, 400.0))

# the module fixtures are shared by every test here: pin the module
pytestmark = pytest.mark.xdist_group("indexing-validation-background")


def _planted(data: rx.PatternData) -> rx.PatternData:
    tt = np.asarray(data.two_theta)
    add = np.zeros_like(tt)
    for t0, height in PLANTED:
        u = (tt - t0) ** 2 / 0.06 ** 2
        add += height * (0.4 / (1 + 4 * u) + 0.6 * np.exp(-4 * np.log(2) * u))
    return _with(data, add)


def _with(data: rx.PatternData, add: np.ndarray) -> rx.PatternData:
    tt = np.asarray(data.two_theta)
    y = np.asarray(data.intensity) + np.random.default_rng(2).poisson(add)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist(),
                          sigma=np.sqrt(np.maximum(y, 1.0)).tolist())


@pytest.fixture(scope="module")
def steep():
    return silicon_pattern("steep")


@pytest.fixture(scope="module")
def candidate():
    af = 1.0 / A_SI ** 2
    return CellCandidate(cell=(A_SI,) * 3 + (90.0,) * 3, cell_esd=(1e-4,) * 6,
                         system="cubic", centring="F", lattice_group="F m -3 m",
                         volume=A_SI ** 3, volume_esd=1e-3,
                         af=(af,) * 3 + (0.0,) * 3, n_indexed=8, n_lines=8,
                         chi2_red=1.0)


def _validate(candidate, data, **kw):
    peaks = rx.pick_peaks(data, INSTRUMENT, two_theta_limits=LIMITS)
    return validate_by_pawley(candidate, data, INSTRUMENT, peaks=peaks,
                              two_theta_limits=LIMITS, with_result=True, **kw)


def _codes(diagnostics):
    return [d.code for d in diagnostics]


def test_the_steep_band_is_not_read_as_unmatched_lines(steep, candidate):
    validation, result = _validate(candidate, steep, size_background=True)
    below = [t for t in validation.unmatched_observed_two_theta if t < FIRST_SI_LINE]
    assert below == [], below
    # the band takes the scan to its cap, and the record says so
    # (CHEBYSHEV_MAX_ORDER's audit grounds: a scan ending at the cap says so)
    assert validation.background_terms == CHEBYSHEV_MAX_ORDER
    [note] = [d for d in validation.diagnostics if d.code == "BACKGROUND_ORDER_AT_CAP"]
    assert note.level == "info" and "without size_background" in note.suggestion
    _assert_scan(validation.background_selection)
    again = type(validation).model_validate_json(validation.model_dump_json())
    assert again.background_selection == validation.background_selection
    from rietx.viz import plot_validation

    OUT.mkdir(exist_ok=True)
    plot_validation(validation, result,
                    path=str(OUT / "indexing_silicon_steep_validation_sized.png"))


def test_the_default_fits_the_declared_background(steep, candidate, monkeypatch):
    """A call that says nothing never scans, and leaves the issue's count: the
    positive arm of the test above."""
    monkeypatch.setattr(workflow, "_size_validation_background", _never)
    validation, result = _validate(candidate, steep)
    below = [t for t in validation.unmatched_observed_two_theta if t < FIRST_SI_LINE]
    assert len(below) >= 40, len(below)
    assert validation.background_terms is None and validation.diagnostics == []
    assert validation.background_selection is None
    fitted = [p for p in result.parameters
              if p.path.startswith("instrument.background.c")]
    assert len(fitted) == len(INSTRUMENT.background.coefficients) == 4
    from rietx.viz import plot_validation

    OUT.mkdir(exist_ok=True)
    plot_validation(validation, result,
                    path=str(OUT / "indexing_silicon_steep_validation_declared.png"))


def _assert_scan(selection):
    """Every order the scan scored, and the one it chose: the ranking travels
    with the pick."""
    assert selection.method == "chebyshev_order"
    assert selection.selected == CHEBYSHEV_MAX_ORDER
    orders = [s.complexity for s in selection.scores]
    assert len(orders) > 1 and orders == sorted(set(orders))
    best = min(selection.scores, key=lambda s: s.bic)
    assert best.complexity == selection.selected
    assert not selection.stopped_by_whiteness


def _never(*args, **kwargs):
    raise AssertionError("the order scan ran without being asked for")


def test_a_planted_impurity_line_stays_reported(steep, candidate):
    validation, result = _validate(candidate, _planted(steep), size_background=True)
    found = validation.unmatched_observed_two_theta
    missed = [t0 for t0, _ in PLANTED if not any(abs(t - t0) < 0.1 for t in found)]
    assert missed == [], (missed, found)
    from rietx.viz import plot_validation

    OUT.mkdir(exist_ok=True)
    plot_validation(validation, result,
                    path=str(OUT / "indexing_silicon_steep_planted_validation.png"))


def test_a_broad_hump_can_leave_the_count(candidate):
    """What the option costs, and why it is the caller's: a hump 10° wide is
    counted under the declared background and gone under the sized one."""
    from rietx.viz import plot_validation

    OUT.mkdir(exist_ok=True)
    flat = silicon_pattern("flat")
    tt = np.asarray(flat.two_theta)
    data = _with(flat, 300.0 * np.exp(-4 * np.log(2) * ((tt - 40.0) / 10.0) ** 2))

    def in_hump(**kw):
        validation, result = _validate(candidate, data, **kw)
        name = "sized" if kw else "declared"
        plot_validation(validation, result,
                        path=str(OUT / f"indexing_silicon_hump_{name}.png"))
        return sum(35.0 < t < 45.0 for t in validation.unmatched_observed_two_theta)

    assert in_hump() >= 20
    assert in_hump(size_background=True) == 0


def test_index_pattern_sizes_only_when_asked(steep, monkeypatch):
    """The run's own route.  Silent, it scans nothing and records nothing new;
    asked, it scans once, records the count on every validated candidate, and
    says once, on the run, that the scan stopped at its cap."""
    from rietx.indexing import SearchSpec

    spec = SearchSpec(systems=("cubic",))
    peaks = rx.pick_peaks(steep, INSTRUMENT, two_theta_limits=LIMITS)
    scans = []
    real = _size_validation_background

    def counted(*args, **kwargs):
        scans.append(args)
        return real(*args, **kwargs)

    monkeypatch.setattr(workflow, "_size_validation_background", counted)

    def run(**kw):
        result = rx.index_pattern(peaks, data=steep, instrument=INSTRUMENT, spec=spec,
                                  preset="full", two_theta_limits=LIMITS, **kw)
        return result, [c.pawley for c in result.candidates if c.pawley is not None]

    silent, fits = run()
    assert fits and scans == []
    assert all(v.background_terms is None for v in fits)
    assert "BACKGROUND_ORDER_AT_CAP" not in _codes(silent.diagnostics)
    assert "size_background" not in silent.provenance.notes
    assert fits[0].unmatched_observed >= 40
    # each stored fit is the declared background's, to the last digit
    direct = validate_by_pawley(silent.candidates[0], steep, INSTRUMENT, peaks=peaks,
                                two_theta_limits=LIMITS)
    assert (direct.rwp, direct.gof, direct.unmatched_observed_two_theta) == (
        fits[0].rwp, fits[0].gof, fits[0].unmatched_observed_two_theta)

    assert silent.background_selection is None

    asked, fits = run(size_background=True)
    assert len(scans) == 1
    assert fits and all(v.background_terms == CHEBYSHEV_MAX_ORDER for v in fits)
    assert _codes(asked.diagnostics).count("BACKGROUND_ORDER_AT_CAP") == 1
    assert asked.provenance.notes["size_background"] == "True"
    assert fits[0].unmatched_observed == 0
    # the candidates share one scan, so its scores are on the run, once
    _assert_scan(asked.background_selection)
    assert all(v.background_selection is None for v in fits)
    again = type(asked).model_validate_json(asked.model_dump_json())
    assert again.background_selection == asked.background_selection


def test_the_figure_refits_the_background_the_run_fitted(steep, candidate, monkeypatch):
    """``plot_indexing`` with a pattern runs the validation again: with the
    number of terms on the record, and no second scan, which over the whole
    pattern would choose 16 here."""
    from rietx.viz import indexing as viz

    carried = []

    def spy(cand, data, instrument, **kwargs):
        carried.append(getattr(instrument.background, "coefficients", None))
        return validate_by_pawley(cand, data, instrument, **kwargs)

    peaks = rx.pick_peaks(steep, INSTRUMENT, two_theta_limits=LIMITS)
    pawley = validate_by_pawley(candidate, steep, INSTRUMENT, peaks=peaks,
                                two_theta_limits=LIMITS)
    monkeypatch.setattr(workflow, "validate_by_pawley", spy)
    monkeypatch.setattr(workflow, "_size_validation_background", _never)
    spline = INSTRUMENT.model_copy(deep=True)
    spline.background = BackgroundPSpline.for_range(*LIMITS, knot_step_deg=8.0)
    for terms, instrument in ((None, INSTRUMENT), (7, INSTRUMENT), (7, spline)):
        cand = candidate.model_copy(deep=True)
        cand.pawley = pawley.model_copy(update=dict(background_terms=terms))
        viz._compose_indexing(_Result([cand]), peaks, data=steep, instrument=instrument,
                              candidate=0, n=1, validation=None)
    assert [len(c) for c in carried[:2]] == [4, 7]
    assert carried[2] == spline.background.coefficients


def test_a_held_term_does_not_hold_the_added_ones(steep, candidate):
    """``vary=False`` is the caller's hold and stays; the terms the option adds
    refine, and a background held whole is refused, since nothing would."""
    part = INSTRUMENT.model_copy(deep=True)
    part.background.coefficients[-1].vary = False
    validation, result = validate_by_pawley(
        candidate, steep, part, two_theta_limits=LIMITS, with_result=True,
        size_background=True)
    refined = [p for p in result.parameters
               if p.path.startswith("instrument.background.c")]
    assert validation.background_terms == CHEBYSHEV_MAX_ORDER
    assert len(refined) == CHEBYSHEV_MAX_ORDER - 1
    from rietx.viz import plot_validation

    OUT.mkdir(exist_ok=True)
    plot_validation(validation, result,
                    path=str(OUT / "indexing_silicon_steep_validation_held_term.png"))

    held = INSTRUMENT.model_copy(deep=True)
    for p in held.background.coefficients:
        p.vary = False
    with pytest.raises(ValueError, match="every declared term is held"):
        validate_by_pawley(candidate, steep, held, size_background=True)


def test_a_cancel_in_the_scan_leaves_no_note_about_a_fit(steep, monkeypatch):
    from rietx.indexing import SearchSpec
    from rietx.optimize.cancel import CancelToken

    token = CancelToken()
    real = _size_validation_background

    def cancelled(*args, **kwargs):
        out = real(*args, **kwargs)
        token.cancel()
        return out

    monkeypatch.setattr(workflow, "_size_validation_background", cancelled)
    result = rx.index_pattern(data=steep, instrument=INSTRUMENT, preset="full",
                              spec=SearchSpec(systems=("cubic",)), cancel=token,
                              two_theta_limits=LIMITS, size_background=True)
    assert token and result.candidates
    assert all(c.pawley is None for c in result.candidates)
    assert "BACKGROUND_ORDER_AT_CAP" not in _codes(result.diagnostics)
    assert result.background_selection is None


class _Result:
    def __init__(self, candidates):
        self.candidates = candidates


def test_sizing_with_nothing_to_size_is_refused(steep, candidate):
    """Each refusal comes before any work, and names what to change."""
    spline = INSTRUMENT.model_copy(deep=True)
    spline.background = BackgroundPSpline.for_range(*LIMITS, knot_step_deg=8.0)
    with pytest.raises(ValueError, match="BackgroundPSpline.*BackgroundChebyshev"):
        validate_by_pawley(candidate, steep, spline, size_background=True)
    with pytest.raises(ValueError, match="index_pattern: .*BackgroundPSpline"):
        rx.index_pattern(data=steep, instrument=spline, size_background=True)
    peaks = rx.pick_peaks(steep, INSTRUMENT, two_theta_limits=LIMITS)
    for call in (dict(peaks=peaks), dict(data=steep, instrument=INSTRUMENT, validate=False)):
        with pytest.raises(ValueError, match="this call runs none"):
            rx.index_pattern(**call, size_background=True)


def test_the_command_line_asks_for_it(steep, tmp_path, monkeypatch, capsys):
    from rietx import cli

    seen = {}

    def stub(**kwargs):
        seen.update(kwargs)
        return SimpleNamespace(candidates=[])

    monkeypatch.setattr("rietx.indexing.index_pattern", stub)
    path = tmp_path / "si.xy"
    path.write_text("\n".join(f"{t:.4f} {y:.1f}" for t, y in
                              zip(steep.two_theta, steep.intensity)), encoding="utf-8")
    base = ["index", str(path), "--wavelength", "1.5406"]
    cli.main(base)
    assert seen["size_background"] is False
    cli.main([*base, "--size-background"])
    assert seen["size_background"] is True
    with pytest.raises(SystemExit) as exit_:
        cli.main([*base, "--size-background", "--no-validate"])
    assert exit_.value.code == 2 and "pass one of the two" in capsys.readouterr().err


def test_sizing_never_takes_fewer_terms_than_declared(steep):
    """The declared starts are kept, and the input is never mutated."""
    wide = INSTRUMENT.model_copy(deep=True)
    wide.background = BackgroundChebyshev.with_terms(20)
    wide.background.coefficients[0].value = 1234.0
    kept, terms, notes, scan = _size_validation_background(wide, steep, LIMITS)
    assert kept is wide and terms == 20
    assert scan.selected == CHEBYSHEV_MAX_ORDER     # what it chose, not what was fitted
    # the scan still stopped at its cap, and says so
    # and without the option this is the same fit, so the note does not send the
    # reader to compare the two.  Fewer terms with the option still on are the
    # scan's 16 again, so the note asks for both changes
    assert _codes(notes) == ["BACKGROUND_ORDER_AT_CAP"]
    assert "declared 20 terms were fitted" in notes[0].message
    assert "declare fewer and leave size_background out" in notes[0].suggestion
    fewer = INSTRUMENT.model_copy(deep=True)
    fewer.background = BackgroundChebyshev.with_terms(6)
    assert _size_validation_background(fewer, steep, LIMITS)[1] == CHEBYSHEV_MAX_ORDER

    sized, terms, notes, scan = _size_validation_background(INSTRUMENT, steep, LIMITS)
    assert _codes(notes) == ["BACKGROUND_ORDER_AT_CAP"]
    assert terms == len(sized.background.coefficients)
    assert terms > len(INSTRUMENT.background.coefficients) == 4
    with warnings.catch_warnings():
        # the steep band takes the scan to its cap (BACKGROUND_ORDER_AT_CAP)
        warnings.simplefilter("ignore", UserWarning)
        chosen = rx.auto_background(steep, kind="chebyshev", two_theta_limits=LIMITS)
    assert terms == len(chosen.background.coefficients)
    assert scan == chosen.selection


def test_a_failed_scan_is_said_not_silent(steep, monkeypatch):
    """A scan that raises falls back to the declared background, and the note
    says so."""
    import rietx.background.select as select

    def boom(*a, **k):
        raise RuntimeError("scan broke")

    monkeypatch.setattr(select, "select_chebyshev_order", boom)
    kept, terms, notes, scan = _size_validation_background(INSTRUMENT, steep, LIMITS)
    assert kept is INSTRUMENT and terms is None and scan is None
    [note] = notes
    assert note.code == "INDEX_VALIDATION_BACKGROUND_UNSIZED" and note.level == "info"
    assert "RuntimeError: scan broke" in note.message
    # what was fitted comes before why
    assert note.message.startswith(
        "The indexing validation fitted the declared 4-term Chebyshev background")


def test_a_range_too_short_to_scan_keeps_the_declared_background(steep):
    """The scan's own refusal, with nothing patched: too few channels."""
    kept, terms, notes, scan = _size_validation_background(INSTRUMENT, steep, (20.0, 20.5))
    assert kept is INSTRUMENT and terms is None and scan is None
    assert _codes(notes) == ["INDEX_VALIDATION_BACKGROUND_UNSIZED"]
    assert "background channels" in notes[0].message
    assert "widen two_theta_limits" in notes[0].suggestion


def test_a_failed_fit_carries_no_note_about_its_background(steep, candidate, monkeypatch):
    """Both notes say what was fitted, so a fit that raised has neither: one
    refused by a range outside the data, one raising after a scan that worked."""
    from rietx.indexing import SearchSpec

    def run(limits):
        direct = validate_by_pawley(candidate, steep, INSTRUMENT, two_theta_limits=limits,
                                    size_background=True)
        assert direct.status == "failed"
        assert _codes(direct.diagnostics) == ["INDEX_VALIDATION_FAILED"]
        result = rx.index_pattern(peaks, data=steep, instrument=INSTRUMENT, preset="full",
                                  spec=SearchSpec(systems=("cubic",)),
                                  two_theta_limits=limits, size_background=True)
        assert not result.validated and result.candidates[0].pawley.status == "failed"
        assert not set(_codes(result.diagnostics)) & {
            "BACKGROUND_ORDER_AT_CAP", "INDEX_VALIDATION_BACKGROUND_UNSIZED"}

    def boom(*args, **kwargs):
        raise RuntimeError("fit broke")

    peaks = rx.pick_peaks(steep, INSTRUMENT, two_theta_limits=LIMITS)
    run((120.0, 130.0))
    monkeypatch.setattr(rx.Refinement, "fit", boom)
    run(LIMITS)
