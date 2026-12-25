# f′ and f″ from 70 to 200 keV

`regenerate.py` writes `src/rietx/data/f1f2_EPDL2025_high.dat` (WP-1925). This folder is not part of the wheel.

```sh
python -I tools/anomalous_high_energy/regenerate.py EPDL2025.ALL src/rietx/data/f1f2_EPDL2025_high.dat
```

## Input

`EPDL2025.ALL` in ENDL format, <https://nuclear.llnl.gov/EPICS/ENDL2025/EPDL2025.ALL>, 79 660 688 bytes, SHA-256
`45ed5b9499fdae04e4f582b1c1e8b7a608f6ae71d3cd3b44f28d80298461bfd0`, fetched 2026-12-25. The page
<https://nuclear.llnl.gov/EPICS/> states "The EPICS library is provided under the terms of the Creative Commons
license" and links the text of CC BY 4.0. Only the total photoelectric cross section is read (C = 73, I = 0).

## Method

f″ is the optical theorem on the cross section. f′ is its Kramers-Kronig integral, subtracted once at 70 keV, where the
constant is the bundled Cromer-Liberman value. The integral is exact for ω f″ linear between nodes 0.2 % apart. The grid
is 2 % apart in energy and closes up to 0.2 % on each side of a K edge. The 0.4 % interval left there is refused at read,
and its width is the Cromer-Liberman table's own. The file stops at 200 keV, above the energies high-energy powder
beamlines use; the cross sections would carry it further. A first node whose f″ is above
Cromer-Liberman's at 70 keV is left out, because the reader finds an edge by a rise in f″.

## Checks, Z = 3-98

`python -I tools/anomalous_high_energy/check.py EPDL2025.ALL` repeats the second and the last row.

| check | result |
|---|---|
| the same integral against the Cromer-Liberman table at 60 and 65 keV | ≤ 0.011 e in f′; 0.06 e for Hf at 65 keV, on its K edge |
| f″ of the two sources at 70 keV | EPDL2025 higher by 0.0006 e (Fe), 0.005 (La), 0.019 (Pb), 0.032 (U), 0.050 (Cf) |
| f″ against Kissel's S-matrix factors, 74-200 keV | ≤ 1.1 % |
| f′ against the same, over 5 % in energy from a K edge | ≤ 0.17 e to U, 0.21 e to Cf |
| interpolation on the written grid | ≤ 0.005 e in f′, ≤ 0.1 % of f″ |

About 0.07 e of the f′ difference at Pb and U is already there at 70 keV, between Cromer-Liberman and Kissel. EPDL2025
also tabulates f′ and f″ itself. They are not used: La's f″ is 50 % above what the library's own cross section gives.
