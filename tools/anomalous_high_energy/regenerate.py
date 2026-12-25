"""Write ``src/rietx/data/f1f2_EPDL2025_high.dat``: f′ and f″ at 70-200 keV (WP-1925).

Input: ``EPDL2025.ALL`` in ENDL format from https://nuclear.llnl.gov/EPICS/
(CC BY 4.0) and the Cromer-Liberman table rietx bundles.  See the README beside
this file for the method, the checks and the input's SHA-256.

    python -I tools/anomalous_high_energy/regenerate.py EPDL2025.ALL OUT.dat
"""

from __future__ import annotations

import pathlib
import sys

import numpy as np

HC_EV_ANGSTROM = 12398.419843320026
R_E_ANGSTROM = 2.8179403262e-5          # classical electron radius
JOIN_EV = 70000.0
TOP_EV = 200000.0
STEP = 0.02                             # grid spacing in ln E
EDGE_GAP = 0.002                        # nearest node to a K edge, in ln E
EDGE_RATIO = 1.2                        # growth of the spacing away from it
CROMER_LIBERMAN = (pathlib.Path(__file__).resolve().parents[2]
                   / "src/rietx/data/f1f2_CromerLiberman.dat")


def read_photoelectric(path):
    """{Z: (n, 2) [E_eV, barn]}: the total photoelectric cross section, ENDL C = 73, I = 0, no subshell."""
    lines = pathlib.Path(path).read_text(encoding="ascii").split("\n")
    out, i = {}, 0
    while i < len(lines) - 1:
        head = lines[i]
        if len(head) > 32 and head[:6].strip():
            second = lines[i + 1]
            z = int(head[:6]) // 1000
            wanted = (int(second[0:2]), int(second[2:5]), int(second[5:8])) == (73, 0, 0)
            i += 2
            rows = []
            while len(lines[i].rstrip()) <= 32 and lines[i].strip() != "1":
                if wanted:
                    rows.append((float(lines[i][:16]) * 1e6, float(lines[i][16:32])))
                i += 1
            if wanted:
                out[z] = np.array(rows)
        i += 1
    return out


def read_cromer_liberman():
    """{Z: (symbol, f′, f″)} at 70 keV, the last row of each element's block."""
    out, z, symbol, last = {}, None, None, None
    for line in CROMER_LIBERMAN.read_text(encoding="utf-8").splitlines() + ["#S 0 end"]:
        if line.startswith("#S"):
            if last is not None:
                assert last[0] == JOIN_EV
                out[z] = (symbol, last[1], last[2])
            _, z, symbol = line.split()[:3]
            z, last = int(z), None
        elif line and not line.startswith("#"):
            last = [float(v) for v in line.split()]
    return out


def densify(e, f2, step=0.002):
    """Fill between the source's nodes on a log-log line; a doubled node (an edge) stays a jump."""
    grid, val = [e[:1]], [f2[:1]]
    for a, b, fa, fb in zip(e[:-1], e[1:], f2[:-1], f2[1:]):
        if b > a and fa > 0 and fb > 0:
            t = np.arange(1, max(1, int(np.ceil(np.log(b / a) / step))) + 1)
            t = t / t[-1]
            x = np.exp(np.log(a) * (1 - t) + np.log(b) * t)
            y = np.exp(np.log(fa) * (1 - t) + np.log(fb) * t)
            x[-1], y[-1] = b, fb
        else:
            x, y = np.array([b]), np.array([fb])
        grid.append(x)
        val.append(y)
    return np.concatenate(grid), np.concatenate(val)


def kramers_kronig(energy, e, f2):
    """(2/π) P∫ ω f″(ω) / (E² − ω²) dω, exact for ω f″ piecewise linear on ``e``."""
    g = e * f2
    keep = np.diff(e) > 0
    lo, hi = e[:-1][keep], e[1:][keep]
    slope = (g[1:][keep] - g[:-1][keep]) / (hi - lo)
    icpt = g[:-1][keep] - slope * lo
    x = energy * (1 + 1e-9)             # off any node, where the two sides' logs cancel

    def primitive(w):
        return (icpt / (2 * x) * np.log(np.abs((x + w) / (x - w)))
                - slope / 2 * np.log(np.abs(x * x - w * w)))

    return 2 / np.pi * float(np.sum(primitive(hi) - primitive(lo)))


def k_edge(e, sigma):
    """The K edge where it lies between 65 and 200 keV, or None (Ta's and W's sit just below the join)."""
    for i in range(len(e) - 1):
        if 65000.0 < e[i] < TOP_EV and e[i + 1] - e[i] < 1e-3 * e[i] and sigma[i + 1] > 2 * sigma[i]:
            return float(np.sqrt(e[i] * e[i + 1]))
    return None


def nodes(edge):
    """Energies above 70 keV: an even ln E grid, refined geometrically about a K edge."""
    n = int(round(np.log(TOP_EV / JOIN_EV) / STEP))
    even = JOIN_EV * (TOP_EV / JOIN_EV) ** (np.arange(1, n + 1) / n)
    if edge is None:
        return even
    away, d = [], EDGE_GAP
    while d * (EDGE_RATIO - 1) < STEP:
        away.append(d)
        d *= EDGE_RATIO
    near = np.array(away)
    around = edge * np.exp(np.concatenate([-near[::-1], near]))
    around = around[(around > JOIN_EV * 1.001) & (around < TOP_EV)]
    reach = near[-1] + STEP / 4
    return np.sort(np.concatenate([even[np.abs(np.log(even / edge)) > reach], around]))


HEADER = """\
#F f1f2_EPDL2025_high.dat
#UT Anomalous scattering factors f', f'' at 70-200 keV
#C  STATUS: COMPUTED FOR RIETX (WP-1925) from data licensed CC BY 4.0.
#C  Source: the photoelectric cross sections of EPDL2025, the Evaluated
#C  Photon Data Library (D. E. Cullen, Lawrence Livermore National
#C  Laboratory), part of EPICS2025, https://nuclear.llnl.gov/EPICS/ ,
#C  whose page states "The EPICS library is provided under the terms of
#C  the Creative Commons license", Attribution 4.0 International,
#C  https://creativecommons.org/licenses/by/4.0/ . LLNL gives no warranty
#C  and does not endorse this file.
#C  CHANGES made for rietx: the cross sections were converted to f'' by the
#C  optical theorem, f'' = sigma / (2 r_e lambda), and to f' by a
#C  Kramers-Kronig integral subtracted once at 70 keV:
#C    f'(E) = f'_CL(70 keV) + K(E) - K(70 keV),
#C    K(E) = (2/pi) P int w f''(w) / (E^2 - w^2) dw.
#C  f'_CL(70 keV) is the last row of f1f2_CromerLiberman.dat, so f' keeps
#C  that table's high-energy limit (Kissel & Pratt 1990, Acta Cryst. A46,
#C  170) and has no step at 70 keV. EPDL2025's own anomalous factors are NOT
#C  used: they miss its own cross section, La f'' by 50 %.
#C  The script is tools/anomalous_high_energy/ in the rietx repository.
#C  f'' is positive in the f = f0 + f' + i f'' convention.
#UD Column description:
#UD   1: PhotonEnergy[eV]  2: f'[e/atom]  3: f''[e/atom]
"""


def main(source, target):
    sigma = read_photoelectric(source)
    out = [HEADER]
    for z, (symbol, f1_join, f2_join) in sorted(read_cromer_liberman().items()):
        e, barn = sigma[z].T
        f2 = barn * e / (2 * R_E_ANGSTROM * HC_EV_ANGSTROM * 1e8)
        fine_e, fine_f2 = densify(e, f2)
        shift = f1_join - kramers_kronig(JOIN_EV, fine_e, fine_f2)
        out.append(f"#S  {z} {symbol}\n")
        grid = np.array([float(f"{x:.6g}") for x in nodes(k_edge(e, barn))])
        # f'' here is up to 2 % above Cromer-Liberman's. A first node close to
        # 70 keV would rise from it, and a rise is how the reader finds an edge.
        grid = grid[np.argmax(np.interp(grid, fine_e, fine_f2) < f2_join):]
        for x in grid:
            f1 = kramers_kronig(x, fine_e, fine_f2) + shift
            out.append(f"{x:.6g} {f1:.4g} {np.interp(x, fine_e, fine_f2):.4g}\n"
                       if abs(f1) < 1 else
                       f"{x:.6g} {f1:.5g} {np.interp(x, fine_e, fine_f2):.4g}\n")
    pathlib.Path(target).write_bytes("".join(out).encode("ascii"))


if __name__ == "__main__":
    main(*sys.argv[1:])
