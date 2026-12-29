"""One simulated crowded pattern without and with the penalty, over the high-angle end.

python penalty_figure.py ROOT OUT.png [CASE]
"""
import sys

ARGS = sys.argv[1:]
sys.argv = sys.argv[:2]

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import penalty_api as A  # noqa: E402

name = ARGS[2] if len(ARGS) > 2 else "organic crowded"
data, b = A.B.simulate(name, 1)
fig, axes = plt.subplots(2, 1, figsize=(9, 7), sharex=True, sharey=True, layout="constrained")
for ax, w in zip(axes, (None, 0.3), strict=True):
    _, r = A.fit(name, data, A.B.cheb(13, data), w)
    tt = np.asarray(r.two_theta)
    s = tt >= 26
    ax.plot(tt[s], np.asarray(r.y_obs)[s], ".", ms=2, color="0.6")
    ax.plot(tt[s], np.asarray(r.y_calc)[s], lw=0.8, color="tab:orange")
    ax.plot(tt[s], np.asarray(r.y_background)[s], "--", color="tab:brown")
    ax.plot(tt[s], np.interp(tt[s], A.B.TT, b), color="tab:blue", lw=1)
    ax.set_title(f"{name}: {'no penalty' if w is None else f'pawley_intensity_penalty={w}'}, "
                 f"Rwp {100 * r.statistics.rwp:.2f} %", loc="left", fontsize=10)
axes[0].text(26.1, 5, "blue: true background; dashed: fitted", fontsize=9)
axes[1].set_xlabel("2θ (degrees)")
fig.savefig(ARGS[1], dpi=130)
