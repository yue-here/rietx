"""Which partners does the sweep for lattices with the same lines report, in which window?

    .venv/bin/python docs/wp/2007-batch/ambiguity_window.py      (about 5 minutes)

Two questions, each asked at the bare σ(Q) and in ``engines.absence_window`` (#2526).
A true partner: 14 cubic P cells, three lists each, are asked from the half-volume
tetragonal cell, exact and with its c short by three amounts. A false one: 68 true cells
of all seven systems are asked for any partner. README.md § The ambiguity window holds
the run's counts. 0.005° of noise, about 12 % of the lines lost, no shift.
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


def lines(cell, system, centring, rng, n=34):
    """``n`` lines of a cell, less the overlapped and the lost, with noise."""
    for top in np.arange(15.0, 160.0, 3.0):
        _, q = predicted_lines(cell, system, centring, g.LAM, two_theta_max=float(top))
        q = np.unique(np.round(q, 9))
        if len(q) >= n:
            break
    tt = np.degrees(2 * np.arcsin(g.LAM * np.sqrt(q[:n]) / 2))
    tt = tt[np.concatenate([[True], np.diff(tt) > 0.06])]
    seen = rng.random(len(tt)) > 0.12
    seen[:2] = True
    tt = np.sort(tt[seen] + rng.normal(0, 0.005, int(seen.sum())))
    return PeakList.from_positions(tt, g.LAM, two_theta_esd=0.005)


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

    false: Counter = Counter()
    for system in [*g.HIGH, "orthorhombic", "monoclinic", "triclinic"]:
        for seed in range({"monoclinic": 16, "triclinic": 12}.get(system, 8)):
            if system in ("monoclinic", "triclinic"):
                rng = np.random.default_rng([seed, len(system)])
                axes = np.sort(np.exp(rng.uniform(np.log(5.0), np.log(13.0), 3)))
                angles = ((90.0, float(rng.uniform(93, 118)), 90.0)
                          if system == "monoclinic" else tuple(rng.uniform(78, 102, 3)))
                cell, centring = (*axes, *angles), "PC"[seed % 2 if system == "monoclinic" else 0]
                peaks = lines(cell, system, centring, rng)
            else:
                peaks, cell, centring = g.case(system, seed)
            false[system, "lists"] += 1
            for window in (False, True):
                false[system, "window" if window else "sigma"] += bool(
                    partners(peaks, cell, system, centring, window))
    print("true cells given any partner")
    for system in [*g.HIGH, "orthorhombic", "monoclinic", "triclinic"]:
        print(f"  {system}: {false[system, 'sigma']} at sigma, {false[system, 'window']} "
              f"in the window, of {false[system, 'lists']}")


if __name__ == "__main__":
    main()
