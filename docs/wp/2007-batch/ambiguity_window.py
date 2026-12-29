"""Which partners does the sweep for lattices with the same lines report, in which window?

    .venv/bin/python docs/wp/2007-batch/ambiguity_window.py      (about 5 minutes)

Two questions, each asked at the bare σ(Q) and in ``engines.absence_window`` (#2526).
A true partner: 14 cubic P cells, three lists each, are asked from the half-volume
tetragonal cell, exact and with its c short by three amounts. A false one: 68 true cells
of all seven systems are asked for any partner, at Cu Kα with 0.005° of noise and at
0.4139 Å with 0.001°. README.md § The ambiguity window holds the run's counts. About
12 % of the lines are lost and there is no shift.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent)]
import guard_sweep as g  # noqa: E402

from rietx.indexing import ambiguity  # noqa: E402
from rietx.indexing.engines import absence_window  # noqa: E402
from rietx.indexing.fom import predicted_lines  # noqa: E402
from rietx.schemas.indexing import PeakList  # noqa: E402

SHORT = (0.0, 2e-4, 4.6e-4, 1e-3)
SLACKS = (1.2, 1.5, 3.0)


def lines(cell, system, centring, rng, n=34, lam=g.LAM, noise=0.005):
    """``n`` lines of a cell, less the overlapped and the lost, with noise."""
    for top in np.arange(15.0, 160.0, 3.0) * lam / g.LAM:
        _, q = predicted_lines(cell, system, centring, lam, two_theta_max=float(top))
        q = np.unique(np.round(q, 9))
        if len(q) >= n:
            break
    tt = np.degrees(2 * np.arcsin(lam * np.sqrt(q[:n]) / 2))
    tt = tt[np.concatenate([[True], np.diff(tt) > 12 * noise])]
    seen = rng.random(len(tt)) > 0.12
    seen[:2] = True
    tt = np.sort(tt[seen] + rng.normal(0, noise, int(seen.sum())))
    return PeakList.from_positions(tt, lam, two_theta_esd=noise)


def partners(peaks, cell, system, centring, window):
    esd = absence_window(peaks) if window else peaks.q_esd()
    return ambiguity.ambiguity_partners(
        cell, system, centring, peaks.q(), esd, peaks.wavelength,
        float(peaks.two_theta_max), two_theta_min=float(peaks.two_theta_min))


def main() -> None:
    found: Counter = Counter()
    for a in np.linspace(3.6, 6.2, 14):
        for seed in range(3):
            peaks = lines((a,) * 3 + (90.0,) * 3, "cubic", "P",
                          np.random.default_rng([int(a * 1000), seed]))
            for short in SHORT:
                half = (a / 2**0.5, a / 2**0.5, a * (1 - short), 90.0, 90.0, 90.0)
                for window in (False, True):
                    for slack in SLACKS:
                        ambiguity.AMBIGUITY_DISCREPANCY_SLACK = slack
                        got = partners(peaks, half, "tetragonal", "P", window)
                        found[short, window, slack] += any(
                            abs(p.volume / a**3 - 1) < 3e-3 for p in got)
    ambiguity.AMBIGUITY_DISCREPANCY_SLACK = 1.5
    print("true partner found, of 42 lists")
    for (short, window, slack), k in sorted(found.items()):
        print(f"  c short by {short:.1e}  {'window' if window else 'sigma ':6}  slack {slack}: {k}")

    systems = [*g.HIGH, "orthorhombic", "monoclinic", "triclinic"]
    for lam, noise in ((g.LAM, 0.005), (0.4139, 0.001)):
        false: Counter = Counter()
        for system in systems:
            for seed in range({"monoclinic": 16, "triclinic": 12}.get(system, 8)):
                rng = np.random.default_rng([seed, len(system)])
                if system in ("monoclinic", "triclinic"):
                    axes = np.sort(np.exp(rng.uniform(np.log(5.0), np.log(13.0), 3)))
                    angles = ((90.0, float(rng.uniform(93, 118)), 90.0)
                              if system == "monoclinic" else tuple(rng.uniform(78, 102, 3)))
                    cell = (*axes, *angles)
                    centring = "PC"[seed % 2 if system == "monoclinic" else 0]
                else:
                    _, cell, centring = g.case(system, seed)
                peaks = lines(cell, system, centring, rng, lam=lam, noise=noise)
                false[system, "lists"] += 1
                for window in (False, True):
                    false[system, "window" if window else "sigma"] += bool(
                        partners(peaks, cell, system, centring, window))
        print(f"true cells given any partner, {lam} A")
        for system in systems:
            print(f"  {system}: {false[system, 'sigma']} at sigma, "
                  f"{false[system, 'window']} in the window, of {false[system, 'lists']}")


if __name__ == "__main__":
    main()
