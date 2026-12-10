"""WP-1926: read `rietx compare`'s ``voigt`` variant against ``baseline``.

``.venv/bin/python docs/wp/1926-batch/voigt_compare_reading.py [standard ...]``,
from the repository root, refines each standard twice under :mod:`rietx.viz.compare`'s own protocol (``build``, the variant's
``apply``, ``fit``), once per variant, and prints where the Δχ² between the two
lands. It keeps both whole results, which :func:`rietx.viz.compare.run` reduces
away, so the localisation is :func:`rietx.report.cumulative_delta_chi2` itself.

Channels are split three ways by the baseline's Bragg signal over σ: *between*
peaks (under 3), a peak's *core* (over half the largest signal within 15
channels) and its *flank* (the rest). A shape change should act on the cores
and flanks and leave the channels between peaks alone. Parameters are compared
in the baseline fit's esd. Each fit's obs/calc/diff PNG goes to
``tests/output/``. A reading for the WP's record, asserting nothing; the
numbers it printed on 2026-12-10 are in the WP's handover entry of that date.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

from rietx.refine import Refinement
from rietx.report.localisation import cumulative_delta_chi2
from rietx.viz import compare
from rietx.viz.plots import plot_result

OUT = Path(__file__).resolve().parents[3] / "tests" / "output"
#: The WP's four: SRM 660c, the IUCr CPD round-robin corundum (the
#: ``corundum`` standard), the 11-BM LaB6 capillary and NAC.
STANDARDS = ("srm660c", "corundum", "lab6_capillary", "nac")


def reading(key: str) -> dict:
    """Both fits of one standard, reduced to the numbers the WP records."""
    std = compare.STANDARD_BY_KEY[key]
    results, seconds = {}, {}
    for variant in ("baseline", "voigt"):
        inputs = std.build(compare.default_data_dir())
        compare.VARIANT_BY_KEY[variant].apply(inputs)
        ref = Refinement(inputs.structure, inputs.instrument, history=False)
        started = time.perf_counter()
        results[variant] = ref.fit(inputs.data, plan=inputs.plan,
                                   two_theta_limits=inputs.two_theta_limits)
        seconds[variant] = time.perf_counter() - started
        OUT.mkdir(exist_ok=True)
        plot_result(results[variant], path=str(OUT / f"voigt_compare_{key}_{variant}.png"))

    a, b = results["baseline"], results["voigt"]
    profile = cumulative_delta_chi2(a, b, n_quantiles=10)
    y_obs = np.asarray(a.y_obs)
    delta_a = (y_obs - np.asarray(a.y_calc)) / a.sig()
    delta_b = (y_obs - np.asarray(b.y_calc)) / b.sig()
    per_channel = delta_b**2 - delta_a**2
    signal = (np.asarray(a.y_calc) - np.asarray(a.y_background)) / a.sig()
    on_peak = signal > 3.0
    core = np.zeros_like(on_peak)
    for i in np.flatnonzero(on_peak):
        core[i] = signal[i] > 0.5 * signal[max(i - 15, 0):i + 16].max()
    flank = on_peak & ~core

    rows_b = {p.path: p for p in b.parameters}
    shifts = sorted(
        ((p.path, p.value, rows_b[p.path].value, (rows_b[p.path].value - p.value) / p.stderr)
         for p in a.parameters if p.path in rows_b and p.stderr),
        key=lambda row: -abs(row[3]))
    return {
        "standard": key,
        "status": [a.status, b.status],
        "seconds": seconds,
        "chi2": [float(delta_a @ delta_a), float(delta_b @ delta_b)],
        "delta_chi2": profile.total,
        "delta_chi2_relative": profile.total / float(delta_a @ delta_a),
        "share": {"core": float(per_channel[core].sum() / profile.total),
                  "flank": float(per_channel[flank].sum() / profile.total),
                  "between": float(per_channel[~on_peak].sum() / profile.total)},
        "quantiles": [[q.two_theta_min, q.two_theta_max, q.delta_chi2, q.share]
                      for q in profile.quantiles],
        "largest_shifts_in_esd": shifts[:8],
    }


if __name__ == "__main__":
    for key in sys.argv[1:] or STANDARDS:
        print(json.dumps(reading(key), indent=1))
