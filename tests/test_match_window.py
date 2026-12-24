"""Layer 0's match window, measured with planted foreign lines (WP-2004).

A line of the local width is drawn at random places on the calculated curve of
a fitted standard, with that pattern's esds, and Layer 0 is asked whether it
lists it.  The places are the reference
values, so these rows verify; the standards are development data.  The window
was 0.08° on every pattern.  An 11-BM line is 0.006° wide, so a third of such
lines were taken for the reflection beside them.
"""

import numpy as np
import pytest

from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report.layer0 import (
    LAYER0_MATCH_FWHM,
    LAYER0_MATCH_TOL_DEG,
    build_layer0,
    scan_lines,
)
from tests.test_fitreport_layers import _result_for
from tests.test_strain_arm_planted import _standard


def _hidden(key: str, n: int) -> tuple[float, float, float]:
    """(share hidden in line widths, share at 0.08°, lines per FWHM)."""
    structure, instrument, data = _standard(key)
    result, model, values = _result_for(structure, instrument, data)
    tt = np.asarray(result.two_theta)
    y_calc = np.asarray(result.y_calc)
    pos, fwhm = scan_lines(model, values)
    lo, hi = pos.min() + 1.0, min(tt[-1], pos.max()) - 1.0
    hidden = np.zeros(2)
    for at in np.random.default_rng(2).uniform(lo, hi, n):
        width = fwhm[np.argmin(np.abs(pos - at))]
        line = np.exp(-4 * np.log(2) * ((tt - at) / width) ** 2)
        result.y_obs = (y_calc + 30 * np.interp(at, tt, result.sig()) * line).tolist()
        for k, tol in enumerate((None, LAYER0_MATCH_TOL_DEG)):
            rows = build_layer0(result, model=model, values=values,
                                match_tol_deg=tol).unmatched
            hidden[k] += not any(u.kind == "unmatched_obs"
                                 and abs(u.two_theta - at) < width for u in rows)
    inside = (pos > lo) & (pos < hi)
    density = len(np.unique(np.round(pos[inside], 4))) / (hi - lo)
    return (*(hidden / n), density * float(np.median(fwhm)))


@pytest.mark.parametrize("key", ["corundum", "nac"])
def test_a_foreign_line_is_hidden_at_the_rate_chance_gives(key):
    """The share hidden follows 1 − exp(−2wn), w the window and n the lines
    per FWHM, on a crowded laboratory pattern and on 11-BM alike."""
    n = 60
    ours, fixed, crowding = _hidden(key, n)
    chance = 1 - np.exp(-2 * LAYER0_MATCH_FWHM * crowding)
    assert abs(ours - chance) < 3 * np.sqrt(chance * (1 - chance) / n) + 0.02, (
        ours, chance)
    if key == "nac":
        assert ours < 0.1 and fixed > 0.25, (ours, fixed)


def test_each_row_carries_the_window_it_was_judged_by():
    """``match_tol_deg`` is 0.85 of the drawn width and never under half a
    channel; a caller's number and a report with no model are fixed windows."""
    structure, instrument, data = _standard("corundum")
    result, model, values = _result_for(structure, instrument, data)
    pos, fwhm = scan_lines(model, values)
    half = 0.5 * float(np.median(np.diff(result.two_theta)))
    rows = build_layer0(result, model=model, values=values).unmatched
    assert {u.kind for u in rows} == {"unmatched_obs", "unmatched_calc"}
    for u in rows:
        allowed = np.maximum(LAYER0_MATCH_FWHM * fwhm, half)
        assert np.min(np.abs(allowed - u.match_tol_deg)) < 1e-9, u
        near = np.any(np.abs(pos - u.two_theta) <= allowed)
        assert near is np.bool_(u.kind == "unmatched_calc"), u
    for rows, tol in ((build_layer0(result).unmatched, LAYER0_MATCH_TOL_DEG),
                      (build_layer0(result, model=model, values=values,
                                    match_tol_deg=0.2).unmatched, 0.2)):
        assert rows and {u.match_tol_deg for u in rows} == {tol}


def test_a_declared_peak_is_a_line_with_its_own_width():
    """A residual peak on a declared line matches it, and its Kα2 image, within
    the declared width."""
    from tests.test_extra_components import make_peak

    structure, instrument, data = _standard("corundum")
    instrument = instrument.model_copy(deep=True)
    instrument.extra_components = [make_peak(center=40.0, area=30.0)]
    table = ParameterTable(structure, instrument)
    values = table.decode(table.x0())
    model = compile_model(structure, instrument, data, mode="rietveld")
    pos, fwhm = scan_lines(model, values)
    images = model.extra_peak_tick_positions(values)
    assert len(images) >= 1
    np.testing.assert_allclose(pos[-len(images):], images)
    assert set(fwhm[-len(images):]) == {values["instrument.extra_components.0.fwhm"]}
