"""Figures for WP-2368 decision 5 from fits.pkl (2026-12-11).  python decision5_plot.py fits.pkl OUTDIR"""
import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

D = pickle.loads(Path(sys.argv[1]).read_bytes())
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
INK, INK2, GRID, OBS = "#191919", "#666666", "#e6e6e6", "#b3b3b3"
COL = ["#257de0", "#f47230", "#00b894"]
STY = ["-", "--", "-."]
CASES = ["crowded", "very crowded", "few peaks", "pbso4 xray", "pbso4 neutron", "ba2fesbse5 200K",
         "garnet neutron"]
TITLE = {"crowded": "Simulated, crowded (Nb₁₈W₁₆O₉₃, 0.7 Å)",
         "very crowded": "Simulated, very crowded (same, 3× strain width)",
         "few peaks": "Simulated, few peaks (LaB₆, 0.7 Å) — healthy control",
         "pbso4 xray": "PbSO₄, lab Cu Kα (GSAS-II tutorial)",
         "pbso4 neutron": "PbSO₄, neutron 1.909 Å (GSAS-II tutorial)",
         "ba2fesbse5 200K": "Ba₂FeSbSe₅ 200 K, neutron 2.426 Å (LLB G4.1)",
         "garnet neutron": "Y₃Fe₂(AlO₄)₃ garnet, neutron 1.909 Å (GSAS-II tutorial, new)"}
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6})


def ref_on(ref, tt):
    return np.interp(tt, ref["tt"], ref["ref"])


rows = []
for case in CASES:
    ref = D["refs"].get(case, {})
    arms = [(a, v) for (c, a), v in D["fits"].items() if c == case]
    if "error" in ref or not arms:
        print("skip", case, ref.get("error"))
        continue
    fig, (top, bot) = plt.subplots(2, 1, figsize=(10, 7.2), gridspec_kw={"height_ratios": [1, 1.25]})
    tt0 = arms[0][1]["tt"]
    y0 = arms[0][1]["y"]
    top.plot(tt0, y0, color=OBS, lw=0.8, label="observed")
    top.plot(tt0, ref_on(ref, tt0), color=INK, lw=1.6, ls=":", label=f"reference background ({ref['kind']})")
    lo = tt0[-1] - 0.10 * (tt0[-1] - tt0[0])
    end = tt0 >= lo
    bot.plot(tt0[end], y0[end], color=OBS, lw=0.8)
    r_end = ref_on(ref, tt0)
    bot.plot(tt0[end], r_end[end], color=INK, lw=1.8, ls=":")
    table = []
    for i, (arm, v) in enumerate(arms):
        if "error" in v:
            table.append([arm, "failed", "", "", "", ""])
            continue
        tt, yb, esd = v["tt"], v["yb"], v["esd"]
        rr = ref_on(ref, tt)
        e = tt >= lo
        err = 100 * (yb / rr - 1)[e].mean()
        esd_ref = 100 * (esd / rr)[e].mean()
        esd_obs = 100 * (esd[e] / np.maximum(v["y"][e], 1)).mean()
        shift = 100 * ((v["yb_ridge"] - yb) / rr)[e].mean()
        top.plot(tt, yb, color=COL[i], lw=1.4, ls=STY[i], label=f"Pawley, {arm}")
        bot.fill_between(tt[e], (yb - esd)[e], (yb + esd)[e], color=COL[i], alpha=0.18, lw=0)
        bot.plot(tt[e], yb[e], color=COL[i], lw=1.8, ls=STY[i])
        table.append([arm, f"{v['rwp']:.2f}", f"{err:+.1f}", f"{esd_ref:.1f}", f"{esd_obs:.1f}", f"{shift:+.1f}"])
        rows.append(dict(case=case, arm=arm, err=err, esd=esd_ref, esd_obs=esd_obs, shift=shift))
    ymax = np.percentile(y0, 99.5)
    top.set_ylim(0, ymax * 1.05)
    top.set_xlim(tt0[0], tt0[-1])
    top.axvspan(lo, tt0[-1], color=GRID, alpha=0.5, lw=0)
    top.set_ylabel("counts")
    top.legend(loc="upper right", frameon=False, fontsize=8)
    crowd = ref.get("crowd")
    top.set_title(f"{TITLE[case]}   ·   crowding at the end: {crowd:.0f} other reflections within ±2 FWHM",
                  loc="left", color=INK, fontsize=10)
    yl = np.concatenate([r_end[end]] + [v["yb"][v["tt"] >= lo] for _, v in arms if "yb" in v])
    pad = 0.35 * (yl.max() - yl.min() + 1)
    bot.set_ylim(max(0, yl.min() - pad), max(np.percentile(y0[end], 60), yl.max() + pad))
    bot.set_xlim(lo, tt0[-1])
    bot.set_xlabel("2θ (°)")
    bot.set_ylabel("counts (last 10 % of range)")
    bot.set_title("Shaded: ± the data-only esd of each Pawley background (the candidate number)",
                  loc="left", color=INK2, fontsize=9)
    t = bot.table(cellText=table, colLabels=["background", "Pawley Rwp %", "background error %\n(vs reference)",
                                              "data-only esd\n% of reference", "data-only esd\n% of observed",
                                              "shift (dropped)\n% of reference"],
                  loc="lower center", bbox=[0.0, -0.78, 1.0, 0.5], cellLoc="center")
    t.auto_set_font_size(False)
    t.set_fontsize(8)
    for (r, c), cell in t.get_celld().items():
        cell.set_edgecolor(GRID)
        if r > 0 and c == 0:
            cell.get_text().set_color(COL[r - 1])
            cell.get_text().set_fontweight("bold")
    fig.subplots_adjust(bottom=0.27, hspace=0.32, left=0.08, right=0.98, top=0.95)
    fig.savefig(OUT / f"{case.replace(' ', '_')}.png", dpi=150)
    plt.close(fig)

# summary: does the number see the error?
MK = {"crowded": "s", "very crowded": "D", "few peaks": "o", "pbso4 xray": "^", "pbso4 neutron": "v",
      "ba2fesbse5 200K": "P", "garnet neutron": "X"}
fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
for ax, key, lab in ((axes[0], "esd", "data-only esd at the end, % of reference (log)"),
                     (axes[1], "shift", "|shift| at the end, % of reference (log) — dropped candidate")):
    for r in rows:
        arms = [a for (c, a) in D["fits"] if c == r["case"]]
        i = arms.index(r["arm"])
        ax.scatter(max(abs(r[key]), 0.05), max(abs(r["err"]), 0.05), marker=MK[r["case"]], s=60,
                   color=COL[i], edgecolor="white", linewidth=1.5, zorder=3)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(lab)
    ax.set_ylabel("|background error| at the end, % of reference (log)")
    ax.axhline(10, color=INK2, lw=0.8, ls=":")
    ax.text(0.98, 10, "10 % error ", color=INK2, fontsize=8, ha="right", va="bottom",
            transform=ax.get_yaxis_transform())
SHORT = {"crowded": "simulated, crowded", "very crowded": "simulated, very crowded",
         "few peaks": "simulated, few peaks (LaB₆)", "pbso4 xray": "PbSO₄ X-ray",
         "pbso4 neutron": "PbSO₄ neutron", "ba2fesbse5 200K": "Ba₂FeSbSe₅ neutron",
         "garnet neutron": "garnet neutron (new)"}
h = [plt.Line2D([], [], marker=MK[c], ls="", color=INK2, label=SHORT[c]) for c in CASES]
h += [plt.Line2D([], [], color=COL[i], lw=3, label=name) for i, name in
      enumerate(["Chebyshev, few terms (4 sim / 6 real)", "Chebyshev 13", "auto P-spline"])]
fig.legend(handles=h, loc="lower center", ncol=5, frameon=False, fontsize=8)
fig.suptitle("Each point is one Pawley fit. A useful number puts the big errors on the right.",
             x=0.01, ha="left", color=INK, fontsize=10)
fig.subplots_adjust(bottom=0.27, wspace=0.28, left=0.07, right=0.98, top=0.9)
fig.savefig(OUT / "summary.png", dpi=150)
for r in rows:
    print(f"{r['case']:16s} {r['arm']:14s} err {r['err']:+8.1f}  esd {r['esd']:8.1f}  esd/obs {r['esd_obs']:7.1f}  shift {r['shift']:+6.1f}")
