# WP-2423 — the Fourier maps are drawn on the structure

Milestone: unscheduled · Status: ⬜
Track: Render what the fit already knows
Depends on: 1901 (shipped, the maps)
Priority: P3 2026-12-24 — a view over what the fit already knows; the peak list is the workaround

## Goal

A person who has fitted a structure sees its difference map in the structure viewer, over the atoms it
was computed from. `render_structure` draws the same map in a figure without a window.

## Context

From issue #653 (mustachefeeling, 2026-10-02). Its text holds the full proposal. WP-1901 left this
panel out and said to file it when it closed.

**What a drawing adds to the peak list.** A stretched peak can be a wrong ADP. Density between two sites can
be disorder. A hole on a site can be a wrong occupancy or species.

**What exists** (`main` at `2b8bb31a3`). `rx.fourier_maps(refinement, phase)` returns `FourierMaps`:
the observed and the difference map, each a `FourierMap` with its `grid`, `sigma`, `peaks` and
`holes`, and beside them `d_min`, `units` and `caveats`. Nothing in `gui/` or `viz/` reads it. It is
provisional. It has no field for the completeness #653 asks to show, only the counts
`n_reflections`, `n_unobserved` and `n_off_data`.

**What to draw**, from the issue:
1. Isosurfaces of the difference map at ±n σ, in two colours, with n on a slider.
2. The peak list as markers. A click on a marker shows its row.
3. A slice plane, as contours or a heat map.
4. The atoms' own extent and cut (WP-1501, WP-1502).
5. The map's limits on screen: the model's bias, d_min, and that negative nuclear density is real for
   a species with a negative scattering length.

**Rules that bind it.** The package computes and the browser draws (WP-1015, `gui/structure3d.py`), so
the triangles come from Python. `tests/data/gui/scene_cases.json` holds the Python and TypeScript
copies of the scene equal, and gains map cases. The colours and the controls are visual questions, so
they go to Yue (`docs/rulings.md`). The mesh code is our own or from a permissive source.

**To measure first.** A mesh for one level, against one grid sent whole. #653 puts a 64³ grid at about
1 MB. The grid lets the slider run without a request to the server, and it moves the
meshing into the browser, against WP-1015's rule.

**The acceptance case is close to its bar.** On the complete 11-BM NAC model the top difference peak is
2.7σ (WP-1901, 2026-12-22). #653 asks for no surface at 3σ there. Measure it on the grid drawn.

**Tiers.** The level the slider starts at is ours (tier 3), and it sets a view and no result. The mesh
is arithmetic.

## Non-goals

- Computing the maps, and maximum-entropy maps, which stay fenced.
- A magnetic difference map, which is a vector density.
- Adding an atom by a click on a peak.
- A map on a time-of-flight bank, which `fourier_maps` refuses.

## Tasks

- [ ] Measure mesh against grid on NAC and on one large cell: bytes, and the time of one slider step
- [ ] The mesh, the slice and the markers, computed next to `structure3d.build`
- [ ] `render_structure` draws them, with a golden image
- [ ] The viewer draws them. Its look goes to Yue first
- [ ] The scene cases, the GUI chapter and the Reference page
- [ ] Skill: one clause on the `api-fourier.md` row, if `render_structure` gains an argument

## Acceptance

NAC with one atom removed: the +3σ surface encloses the removed site. The complete model draws no
surface at that level.

```sh
.venv/bin/python -m pytest tests/test_fourier_map.py tests/test_structure3d.py -q
npm --prefix gui test && npm --prefix gui run check
```

## References

- Issue #653; WP-1901, 1015, 1402, 1462, 1501, 1502.

## Handover log

- **2026-12-24** — created at WP-1901's close, from issue #653. Nothing is built. No open WP owns this:
  1536 and 1537 write the structure figure to other formats, and 2419 sets the options the figure
  functions share. *Next:* the first task.
