# WP-1538 — ambient occlusion in the structure figure, plain against occluded

Each sheet is one of the 21 phases of WP-1466's corpus. Ball mode is the top row and
ellipsoid mode the bottom, plain on the left and occluded on the right, 320 px per picture, the opening view,
light theme. They are written by `docs/wp/1538-measure/measure.py --pairs`, and the build is PR #1641's head.

## What to decide

1. **D2: the three constants** (64 directions, 512-texel maps, a bias of 0.01 of the map's width). Keep them, or
   take ChimeraX's 1024-texel maps. Map size 256, 512 and 1024 moves the ball mean by at most 0.1 %, and the
   bias 0.005 to 0.02 by at most 1.6 % (`results.txt`), so the ball sheets differ only in cost. Lean: keep the
   directions and the map size, because 512 costs a quarter of the memory of 1024 for no visible change.
   The bias matters more in ellipsoid mode, where it is wider than the sticks (0.18 to 0.28 Å against radii of
   0.05 to 0.07 Å for LaB6, NAC and fluorapatite): on 16 of the 21 phases, 0.005 to 0.02 moves the mean by up to 2.5 points, and 0.0025 takes
   rutile from 3.2 to 9.1 % (measured 2026-12-23). It also grows with what is drawn, being a share of the map.

| | |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/CsCl.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/quartz_SiO2.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/garnet_grossular.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/NAC.png" width="420"> |

   Captions, left to right and top to bottom: `CsCl`, `quartz_SiO2`, `garnet_grossular`, `NAC`.

2. **D4: the translucent faces neither cast nor receive.** Keep that. Or let a face cast and receive at its
   opacity (`POLY_ALPHA` = 0.55), which darkens the atom at its own centre. The sheets with a green polyhedron
   (`zircon_ZrSiO4` is one) show the shipped choice, where the faces add no shade of their own. Lean: keep it, because a
   face that shades its own centre atom makes the figure read as a stain, not as depth.

| | |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/LaB6.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/andalusite_Al2SiO5.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/baryte_BaSO4.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/calcite_CaCO3.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/corundum_Al2O3.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/fluorapatite.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/fluorite_CaF2.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/gypsum_CaSO4_2H2O.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/high_cristobalite_SiO2.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/olivine_Mg0_9Fe0_1_2SiO4.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/olivine_forsterite.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/perovskite_SrTiO3.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/pyrite_FeS2.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/rutile_TiO2.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/spinel_MgAl2O4.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/wurtzite_ZnO.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/9c19229d6d796ab85e2c32346da301a08f3eb4a2/docs/wp/1538-screenshots/zircon_ZrSiO4.png" width="420"> |  |

   Captions, left to right and top to bottom: `LaB6`, `andalusite_Al2SiO5`, `baryte_BaSO4`, `calcite_CaCO3`, `corundum_Al2O3`, `fluorapatite`, `fluorite_CaF2`, `gypsum_CaSO4_2H2O`, `high_cristobalite_SiO2`, `olivine_Mg0_9Fe0_1_2SiO4`, `olivine_forsterite`, `perovskite_SrTiO3`, `pyrite_FeS2`, `rutile_TiO2`, `spinel_MgAl2O4`, `wurtzite_ZnO`, `zircon_ZrSiO4`.

3. **D5: the cell frame neither casts nor receives.** Keep that. Or let it cast at a fixed width in Å, which
   ties the maps to the framing. A 2 CSS px line is under one texel of a 512-texel map at every framing
   measured, so casting it would change nothing in the sheets above. Lean: keep it, because the maps then belong
   to the scene alone and a GUI rotation reuses them.

4. **The label `ambient occlusion` under `drawing`** in the GUI viewer. Keep it, or call it `soft shadows`,
   which is ChimeraX's word for the lighting preset. Lean: keep it, because the toggle darkens crevices and
   nothing casts a shadow from the key light.

5. **How far a neighbour may shade.** Nothing limits it, so the more is drawn the darker its middle, and in a
   block that competes with the dimming that marks an image outside the cell (0.62 of its colour). For LaB6
   drawn 3×3×3 in ball mode, 95 % of the La atoms inside the block come out no brighter than the brightest dimmed
   one, against none without occlusion; for NAC 3×3×3, 33 % of the Ca and 31 % of the F. One cell of NAC keeps the
   two apart. The 20 atoms nearest NAC's centre lose 33 % of their ambient light in one cell, 74 % in 3×3×3 and
   90 % in 5×5×5. Keep it and say so, as the manual now does, or stop counting an occluder past a set distance,
   or shade a block less. Lean: keep it for now, because the option is off by default and one cell is what the
   viewer draws; a distance limit is a new constant, and belongs with the kernel (#1647).
