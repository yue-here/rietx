"""WP-2334: a pattern whose fitted channels hold no counts is refused by name.

Rwp, Rp and the expected R all divide by the observed counts.  Before WP-2334
a fit on an all-zero pattern solved a whole stage and then raised a bare
``ZeroDivisionError`` from ``compute_statistics``.  The doors that fit against
data now refuse it first, through ``schemas.pattern.require_counts``, and the
message says which channels were asked about and where the counts are.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import Instrument, JointRefinement, Refinement
from rietx.optimize.statistics import compute_statistics
from rietx.schemas.pattern import PatternData, require_counts
from tests.test_schemas import make_lab6

TT = np.arange(3.0, 24.0, 0.01)


def _pattern(y, **kw) -> PatternData:
    return PatternData(two_theta=TT.tolist(), intensity=list(map(float, y)), **kw)


def _refinement() -> Refinement:
    return Refinement(make_lab6(), Instrument.debye_scherrer(wavelength=0.4),
                      history=False)


def test_fitting_an_all_zero_pattern_raises_by_name_before_any_work():
    """The likeliest misuse: a blank export handed straight to ``fit``."""
    events = []
    with pytest.raises(ValueError,
                       match=r"Refinement\.fit\(\): every one of this "
                             r"pattern's 2100 counts is zero"):
        _refinement().fit(_pattern(np.zeros_like(TT)), events=events.append,
                          plan="mccusker_default")
    assert events == [], "refused after the run had started"


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_the_structure_free_modes_refuse_it_too(mode):
    with pytest.raises(ValueError, match="counts is zero"):
        _refinement().fit(_pattern(np.zeros_like(TT)), mode=mode, plan="mccusker_default")


def test_run_stage_and_suggest_refuse_it():
    from rietx.strategy.staged import Stage

    zero = _pattern(np.zeros_like(TT))
    with pytest.raises(ValueError, match=r"Refinement\.run_stage\(\)"):
        _refinement().run_stage(zero, Stage("s", ["phases.*.scale"]))
    # suggest used to return gains of ~1e17 here rather than raising
    with pytest.raises(ValueError, match=r"Refinement\.suggest\(\)"):
        _refinement().suggest(zero)


def test_a_window_that_leaves_only_zeros_names_where_the_counts_are():
    y = np.where(TT > 20.0, 100.0, 0.0)
    with pytest.raises(ValueError) as info:
        _refinement().fit(_pattern(y), two_theta_limits=(3.0, 19.0), plan="mccusker_default")
    msg = str(info.value)
    assert "the 1601 channels this fit would take, from 3° to 19°" in msg
    assert "counts lie between 20.01° and 23.99°" in msg
    assert "widen two_theta_limits=(3.0, 19.0)" in msg
    assert "excluded regions" not in msg


def test_each_way_a_channel_leaves_the_fit_is_named_only_when_it_did():
    y = np.where(TT > 20.0, 100.0, 0.0)
    with pytest.raises(ValueError, match=r"To reach them, narrow the excluded regions\.$"):
        require_counts(_pattern(y, excluded_regions=[(20.0, 24.0)]), "here")
    sigma = np.where(TT > 20.0, 0.0, 1.0)
    with pytest.raises(ValueError, match=r"nonpositive_sigma='poisson'\)\.$"):
        require_counts(_pattern(y, sigma=sigma.tolist()), "here")
    # counts both outside the limits and inside an excluded region: neither
    # lever alone reaches one, so the message asks for both
    with pytest.raises(ValueError,
                       match=r"widen two_theta_limits=\(3\.0, 19\.0\) and "
                             r"narrow the excluded regions\.$"):
        require_counts(_pattern(y, excluded_regions=[(19.5, 24.0)]), "here",
                       two_theta_limits=(3.0, 19.0))


def test_a_refused_fit_keeps_the_refit_state():
    """Refused before ``fit`` drops the converged-refit key, so a slip onto a
    blank pattern does not cost the next re-fit its single-stage path."""
    ref = _refinement()
    ref._refit_key, ref._refit_frees = "sentinel", frozenset()
    with pytest.raises(ValueError, match="counts is zero"):
        ref.fit(_pattern(np.zeros_like(TT)), plan="mccusker_default")
    assert ref._refit_key == "sentinel"


def test_a_pattern_with_counts_in_range_passes():
    y = np.where(TT > 20.0, 100.0, 0.0)
    require_counts(_pattern(y), "here")
    require_counts(_pattern(y), "here", two_theta_limits=(19.0, 24.0))
    # a negative count is a count: a background-subtracted file can hold one
    require_counts(_pattern(np.where(TT > 20.0, -1.0, 0.0)), "here")


def test_a_joint_fit_names_the_histogram():
    good = _pattern(np.full_like(TT, 10.0))
    ins = Instrument.debye_scherrer(wavelength=0.4)
    joint = JointRefinement(make_lab6(), [ins, ins.model_copy(deep=True)])
    with pytest.raises(ValueError,
                       match=r"JointRefinement\.fit\(\), pattern 1 of 2"):
        joint.fit([good, _pattern(np.zeros_like(TT))], plan="mccusker_default")


def test_predict_still_evaluates_on_a_grid_of_zeros():
    """``predict`` compiles on zeros by design, so the refusal is not the
    compiler's."""
    y = _refinement().predict(_pattern(np.zeros_like(TT)))
    assert np.all(np.isfinite(y)) and y.max() > 0


def test_compute_statistics_raises_a_value_error_not_a_zero_division():
    n = 20
    with pytest.raises(ValueError, match="no denominator"):
        compute_statistics(np.zeros(n), np.ones(n), np.ones(n), n_free=1)


def test_the_gui_preview_refuses_it_in_the_fits_words(tmp_path):
    from rietx import Project
    from rietx.gui import preview
    from rietx.gui.session import GuiError

    path = tmp_path / "blank.xy"
    np.savetxt(path, np.column_stack([TT, np.zeros_like(TT)]))
    project = Project.create(tmp_path / "blank.rex", pattern=path,
                             structure=make_lab6(),
                             instrument=Instrument.debye_scherrer(wavelength=0.4))
    with pytest.raises(GuiError, match="blank.xy: every one of this pattern's"):
        preview.evaluate(project, {"values": {}})
