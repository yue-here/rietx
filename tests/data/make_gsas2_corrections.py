"""Generate `gsas2_corrections.json`, GSAS-II's own intensity and strain corrections.

Run under an interpreter that can import GSAS-II, never this package's, from the
folder that holds the `GSASII` package:

    <python with numpy and scipy> -I tests/data/make_gsas2_corrections.py <folder> OUT.json

It calls GSAS-II and ports none of it (ATTRIBUTION.md: GSAS-II is a behavioural
reference).  Every function called here is plain Python, so GSAS-II's compiled
modules are not needed.  The committed file is from commit 6cce057094 (v5.12.0).

For each case, a Laue class in one setting with a generic cell, over every hkl
with |h|, |k|, |l| <= 2 taken once per Friedel pair:

- `march`: `GSASIIstrMath.GetPrefOri`, handed the equivalents its caller makes
  (`np.inner(hkl, SGMT)`), for each axis and ratio of `MARCH`;
- `names` and `rows`: `GSASIIspc.MustrainNames` and `MustrainCoeff`, one row of
  the generalized (Stephens) model's terms per coefficient;
- `orbit`: an index shared by the reflections that model must treat alike;
- `noninvariant`: each coefficient whose term takes two values on one orbit;
- `gamma`: `GSASIIstrMath.GetSampleSigGam`'s Lorentzian FWHM (centidegrees) at
  seeded coefficients, with an infinite crystallite and LG mix 1; `gamma_tof`
  is the same on a time-of-flight bank of difC = 1, so it is the width in d.

Then, per radiation, `GetPwdrExt` over structure factors and coefficients, and
`GSASIIpwd.Absorb('Cylinder')` and `SurfaceRough` over 2-theta.  `neutron_f2` is
`StructureFactor2`'s F**2 for the neutron (111) of one Al on an F lattice, which
says what unit the neutron extinction reads.
"""

import itertools
import json
import sys

import numpy as np

sys.path.insert(0, sys.argv[1])

from GSASII import GSASIIlattice as G2lat  # noqa: E402
from GSASII import GSASIIpwd as G2pwd  # noqa: E402
from GSASII import GSASIIspc as G2spc  # noqa: E402
from GSASII import GSASIIstrMath as G2stM  # noqa: E402
from GSASII import atmdata, git_verinfo  # noqa: E402

WAVELENGTH = 1.5406
SEED = 1911

#: One generic cell per case: every free metric parameter away from a special value.
CASES = [
    ("-1", "P -1", (5.1, 6.3, 7.4, 82.0, 97.0, 104.0)),
    ("2/m unique a", "P 2/m 1 1", (5.1, 6.3, 7.4, 103.0, 90.0, 90.0)),
    ("2/m unique b", "P 1 2/m 1", (5.1, 6.3, 7.4, 90.0, 103.0, 90.0)),
    ("2/m unique c", "P 1 1 2/m", (5.1, 6.3, 7.4, 90.0, 90.0, 103.0)),
    ("mmm", "P m m m", (5.1, 6.3, 7.4, 90.0, 90.0, 90.0)),
    ("4/m", "P 4/m", (5.1, 5.1, 7.4, 90.0, 90.0, 90.0)),
    ("4/mmm", "P 4/m m m", (5.1, 5.1, 7.4, 90.0, 90.0, 90.0)),
    ("-3 hexagonal axes", "P -3", (5.1, 5.1, 7.4, 90.0, 90.0, 120.0)),
    ("-3 rhombohedral axes", "R -3 R", (5.5, 5.5, 5.5, 55.0, 55.0, 55.0)),
    ("-3m1", "P -3 m 1", (5.1, 5.1, 7.4, 90.0, 90.0, 120.0)),
    ("-31m", "P -3 1 m", (5.1, 5.1, 7.4, 90.0, 90.0, 120.0)),
    ("-3m rhombohedral axes", "R -3 m R", (5.5, 5.5, 5.5, 55.0, 55.0, 55.0)),
    ("6/m", "P 6/m", (5.1, 5.1, 7.4, 90.0, 90.0, 120.0)),
    ("6/mmm", "P 6/m m m", (5.1, 5.1, 7.4, 90.0, 90.0, 120.0)),
    ("m-3", "P m -3", (5.1, 5.1, 5.1, 90.0, 90.0, 90.0)),
    ("m-3m", "P m -3 m", (5.1, 5.1, 5.1, 90.0, 90.0, 90.0)),
]
MARCH = [((0, 0, 1), 0.4), ((1, 1, 0), 0.4), ((1, 0, 2), 2.5)]
TWO_THETA = [5.0, 20.0, 45.0, 90.0, 135.0, 170.0]


def orbit(hkl, rotations):
    """Every index triple the point group and Friedel's law make of ``hkl``."""
    images = [tuple(int(round(v)) for v in np.inner(hkl, r)) for r in rotations]
    return {*images, *(tuple(-v for v in m) for m in images)}


def case(label, symbol, cell):
    error, sgdata = G2spc.SpcGroup(symbol)
    assert not error, symbol
    big_g, _ = G2lat.cell2Gmat(cell)
    transposed = np.array([op[0].T for op in sgdata["SGOps"]])
    hkls = [h for h in itertools.product(range(-2, 3), repeat=3)
            if any(h) and next(x for x in h if x) > 0]
    d = np.array([1.0 / np.sqrt(np.inner(h, np.inner(big_g, h))) for h in hkls])
    two_theta = 2.0 * np.degrees(np.arcsin(np.clip(WAVELENGTH / (2.0 * d), 0.0, 0.95)))

    march = []
    for axis, ratio in MARCH:
        march.append({"axis": axis, "ratio": ratio, "p": [float(G2stM.GetPrefOri(
            np.inner(h, transposed), big_g, None, "0:0:", ":0:", sgdata,
            {"0:0:MDAxis": list(axis)}, {"0:0:MD": ratio})) for h in hkls]})

    names = G2spc.MustrainNames(sgdata)
    rows = np.array([G2spc.MustrainCoeff(h, sgdata) for h in hkls], dtype=float).T
    members = [orbit(h, transposed) for h in hkls]
    seen: list[set] = []
    index = []
    for m in members:
        if m not in seen:
            seen.append(m)
        index.append(seen.index(m))
    spread = {}
    for m in seen:
        values = np.array([G2spc.MustrainCoeff(h, sgdata) for h in sorted(m)], dtype=float)
        for name, s in zip(names, np.ptp(values, axis=0), strict=True):
            if s:
                spread[name] = max(spread.get(name, 0.0), float(s))

    rng = np.random.default_rng(SEED)
    coefficients = [float(v) for v in np.round(
        [rng.uniform(300, 900) if name.count("0") == 2 else rng.uniform(-40, 40)
         for name in names], 3)]
    controls = {":0:histType": "PXC", "0:0:SizeType": "isotropic",
                "0:0:MustrainType": "generalized"}
    values = {"0:0:Size;i": np.inf, "0:0:Size;mx": 1.0, "0:0:Mustrain;mx": 1.0,
              **{f"0:0:Mustrain;{i}": c for i, c in enumerate(coefficients)}}
    gamma, gamma_tof = [], []
    for h, spacing, tt in zip(hkls, d, two_theta, strict=True):
        refl = np.array([*h, 1.0, spacing, tt, 0, 0, 0, 0, 0, 0], dtype=float)
        _, g = G2stM.GetSampleSigGam(refl, 0, WAVELENGTH, big_g, None, sgdata,
                                     ":0:", "0:0:", controls, values)
        gamma.append(float(g))
        _, g = G2stM.GetSampleSigGam(refl, 0, WAVELENGTH, big_g, None, sgdata,
                                     ":0:", "0:0:", {**controls, ":0:histType": "PNT"},
                                     {**values, ":0:difC": 1.0})
        gamma_tof.append(float(g))
    return {"label": label, "symbol": symbol, "cell": cell, "laue": sgdata["SGLaue"],
            "hkl": hkls, "two_theta": two_theta.tolist(), "march": march,
            "names": names, "rows": rows.tolist(), "orbit": index,
            "noninvariant": spread, "coefficients": coefficients, "gamma": gamma,
            "gamma_tof": gamma_tof}


def neutron_f2():
    """F**2 of (111), one Al at the origin of F m -3 m (four in the cell)."""
    _, sgdata = G2spc.SpcGroup("F m -3 m")
    big_g, _ = G2lat.cell2Gmat((4.05, 4.05, 4.05, 90.0, 90.0, 90.0))
    refl = np.zeros((1, 15))
    refl[0, :5] = 1, 1, 1, 8, 4.05 / np.sqrt(3.0)
    held = {"RefList": refl, "FF": {}}
    G2stM.StructureFactor2(held, big_g, ":0:", "0::", sgdata, {
        ":0:histType": "PNC", "FFtables": {}, "EFtables": {}, "ORBtables": {},
        "BLtables": {"Al": ["Nat. Abund.", atmdata.AtmBlens["Al_"]]},
        "Natoms": {"0::": 1}}, {
        "0::Atype:0": "Al", "0::Amul:0": 4, "0::Afrac:0": 1.0, "0::AI/A:0": "I",
        "0::AUiso:0": 0.0, ":0:Lam": WAVELENGTH, "0:0:BabA": 0.0, "0:0:BabU": 0.0})
    return float(held["RefList"][0, 9])


def extinction():
    out = []
    for kind, f2s in (("PXC", (40.0, 900.0, 2.5e4)), ("PNC", (0.4, 9.0, 250.0))):
        for f2, coefficient, tt in itertools.product(f2s, (0.2, 5.0, 80.0), TWO_THETA):
            refl = np.zeros(12)
            refl[5], refl[9] = tt, f2
            e = G2stM.GetPwdrExt(refl, 0, "0::", "0:0:", ":0:", {":0:histType": kind},
                                 {":0:Lam": WAVELENGTH, "0::Vol": 160.0,
                                  "0:0:Extinction": coefficient})
            out.append([kind, f2, coefficient, tt, float(e)])
    return out


def main():
    golden = {
        "source": f"GSAS-II {git_verinfo.git_versiontag}, tag {git_verinfo.git_tags[0]}",
        "wavelength": WAVELENGTH, "volume": 160.0,
        "cases": [case(*c) for c in CASES],
        "extinction": extinction(), "neutron_f2": neutron_f2(),
        "cylinder": [[mu, tt, float(G2pwd.Absorb("Cylinder", mu, tt))]
                     for mu in (0.1, 0.5, 1.0) for tt in TWO_THETA],
        "roughness": [[a, b, tt, float(G2pwd.SurfaceRough(a, b, tt))]
                      for a, b in ((0.3, 0.2), (0.7, 1.5)) for tt in TWO_THETA],
    }
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
        json.dump(golden, fh, separators=(",", ":"))
        fh.write("\n")


if __name__ == "__main__":
    main()
