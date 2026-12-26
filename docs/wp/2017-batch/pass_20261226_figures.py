"""WP-2017, 2026-12-26: the four Kapton patterns under a measured blank, 3 and 8 deg knots.

Draws ``tests/output/wp2017_knots_<pattern>.png``: the pattern near its background with the three
background curves, and each spline less the blank fit's.

    .venv/bin/python docs/wp/2017-batch/pass_20261226_figures.py      # about a minute
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


def main() -> None:
    import pass_20261226_knots as k

    k._quiet()
    import matplotlib.pyplot as plt
    import numpy as np

    out = HERE.parents[2] / "tests" / "output"
    out.mkdir(exist_ok=True)
    for family in k.FAMILIES:
        res = {step: k.blank((family, step), keep=True)["result"] for step in (None, 3.0, 8.0)}
        tt = np.asarray(res[None].two_theta)
        ref = np.asarray(res[None].y_background)
        fig, (a, b) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
        a.plot(tt, res[None].y_obs, ".", ms=1, color="0.6", label="observed")
        for step, colour, name in ((None, "k", "measured blank"), (3.0, "C0", "3 deg knots"),
                                   (8.0, "C3", "8 deg knots")):
            y = np.asarray(res[step].y_background)
            a.plot(tt, y, color=colour, lw=1, label=name)
            if step is not None:
                b.plot(tt, (y - ref) / np.asarray(res[None].sigma), color=colour, lw=1)
        a.set_ylim(0.8 * ref.min(), 1.6 * ref.max())
        a.set_ylabel("counts")
        a.legend()
        b.axhline(0, color="k", lw=0.5)
        b.set_ylabel("background - blank fit's, in sigma")
        b.set_xlabel("2theta, deg")
        a.set_title(family)
        fig.savefig(out / f"wp2017_knots_{family}.png", dpi=80)
        plt.close(fig)
        print(family, flush=True)


if __name__ == "__main__":
    main()
