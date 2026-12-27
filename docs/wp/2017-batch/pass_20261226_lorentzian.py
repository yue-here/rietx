"""WP-2017, 2026-12-26: ``RESOLUTION_LORENTZIAN_MAJORITY`` at 0.25, 0.5 and 0.75.

One warning says U, V and W were refined on a predominantly Lorentzian pattern.  It fires where
the instrument's Lorentzian width passes its Gaussian width at more than this share of the
fitted points.  The share is read at the answer of the eight ``rietx compare`` standards
(development data).

    .venv/bin/python docs/wp/2017-batch/pass_20261226_lorentzian.py      # about a minute
"""

from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2])]
os.environ.update(RIETX_TELEMETRY="0", RIETX_COMPILED_THREADS="1", OPENBLAS_NUM_THREADS="1")


def main() -> None:
    import numpy as np

    import rietx as rx
    from rietx.model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
    from rietx.viz import compare as c

    warnings.simplefilter("ignore")
    lines = ["# WP-2017, 2026-12-26: how Lorentzian each standard's instrument is", "",
             "Written by `pass_20261226_lorentzian.py`.  The share of fitted points where the",
             "Lorentzian width is the larger, and the shipped fit's own warning.", "",
             "| Standard | U, V or W refined | Share | Warns at 0.25 | 0.5 | 0.75 "
             "| The fit warned |", "|---|---|---|---|---|---|---|"]
    for standard in c.STANDARDS:
        inp = standard.build(c.default_data_dir())
        kw = {"two_theta_limits": inp.two_theta_limits} if inp.two_theta_limits else {}
        ref = rx.Refinement(inp.structure, inp.instrument, history=False)
        res = ref.fit(inp.data, plan=inp.plan, **kw)
        prof = ref.fitted_instrument.profile
        theta = 0.5 * np.asarray(res.two_theta)
        g = gaussian_fwhm(theta, prof.u.value, prof.v.value, prof.w.value)
        lo = lorentzian_fwhm(theta, prof.x.value, prof.y.value)
        share = float(np.mean(np.asarray(lo) > np.asarray(g)))
        freed = any(p.path in {f"instrument.profile.{n}" for n in "uvw"} for p in res.parameters)
        said = any(d.code == "RESOLUTION_UNCONSTRAINED" for d in res.diagnostics)
        cells = ["yes" if freed and share > t else "no" for t in (0.25, 0.5, 0.75)]
        lines.append(f"| {standard.key} | {'yes' if freed else 'no'} | {share:.3f} | "
                     + " | ".join(cells) + f" | {'yes' if said else 'no'} |")
        print(lines[-1], flush=True)
    (HERE / "pass_20261226_lorentzian_summary.md").write_bytes(("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    main()
