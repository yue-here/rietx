# WP-2340 — the strain-surface figure's depth reads, drawn without a browser

Milestone: unscheduled · Status: ⬜
Track: Render what the fit already knows
Depends on: 1318 (the figure, PR #1620)
Priority: P4 2026-12-07 — was P3 (a view over what the fit already knows): down a rung while WP-1318's PR #1620 is unmerged; lifts when it merges

## Goal

`rx.viz.plot_strain_surface` draws the Stephens strain surface so a reader can tell which lobe
is in front and where one surface hides another, in a still PNG made without a browser. The
renderer that draws it is the one Yue picked from this WP's survey.

## Context

**The ruling.** Yue, 2026-12-07 (about 01:00Z), reviewing Mike's PR #1620 (WP-1318, the strain
surface): "Let's keep matplotlib's renderer for now. But I would like to improve it at some
point." #1620 merges with matplotlib, and this WP is the "at some point". The choice of renderer
is a visual question, so it goes to Yue (the visual-questions rule). This WP surveys, measures
and draws the candidates side by side. It does not pick.

**What draws it today** (PR #1620's head, `src/rietx/viz/strain.py`). The surface is a
`Poly3DCollection` on a matplotlib `projection="3d"` axes (mplot3d). Each facet is flat-shaded
through a `LightSource(azdeg=225, altdeg=35)`. The facets come from WP-1960's `sphere_points`.
Colour is the FWHM of ΔM/M on viridis, and a direction outside the physical cone is drawn in the
`--bad` colour at √|σ²|. The a\*, b\*, c\* axes are `ax.plot` lines from the origin to 1.2 times
the largest radius, so they start inside the surface. Matplotlib also draws the colour bar and
one line of text, which at the PR's present head gives the share of directions outside the cone.
*2026-12-23: PR #1620 is still open. How the figure draws its axes and labels its colour bar is
with Yue.*

**Why depth can read wrong there.** mplot3d has no per-pixel depth test. It sorts each polygon by
one depth (`zsort`: average, min or max of its corners) and paints back to front, and it orders
whole artists by their mean depth (`Axes3D(computed_zorder=True)`, installed matplotlib 3.11.2
docstrings). A strain surface is star-shaped and often far from convex: brucite's c\* lobes reach
about 2000 ppm over a basal band outside the cone (WP-1318). Where two lobes overlap on screen,
facet-level sorting can put a far facet over a near one. An axis line is one artist, so it is
drawn wholly in front of the surface or wholly behind it. Whether either happens on the manual's
brucite figure has not been checked; the first task looks.

**What rietx already has.** `render_structure` does not use matplotlib. It draws with its own CPU
rasteriser (`viz/figure3d/raster.py`), the GUI's WebGL renderer (`gui/src/lib/gl3d.ts`) solved
per sample, with a z-buffer, Phong lighting, supersampled edges, a depth cue (WP-1548) and
optional ambient occlusion (WP-1538, PR #1641). Its primitives are ellipsoid atoms, cylinder
bonds, width-in-pixels segments, and flat translucent polyhedron faces that write no depth. It
has no opaque smooth-shaded mesh. Its kernels live in the `rietx-kernels` wheel, with the numpy
path as the oracle (root CLAUDE.md, compiled tier rules 1-4).

**Ambient occlusion, a sibling ruling.** On #1641, Yue ruled occlusion stays off by default
until a compiled kernel brings its cost near the plain figure's (his option C). The shift lead
relays that he saw little difference with it on in that PR's pairs. A candidate here that offers
occlusion shows its pairs on the strain surface, where lobes shade each other, before anyone
claims it helps depth read.

**Candidates.** Each names its cost and what it reaches. The survey may add one.

| | Candidate | What it buys | What it costs |
|---|---|---|---|
| A | Keep mplot3d, improve inside it: finer sampling, per-vertex normals averaged for smooth shading, a depth fade computed in our own colours, axes split at the surface | No new code path, no dependency, every backend matplotlib has (PNG, SVG, PDF, notebook) | Facet sorting stays; overlap errors shrink with facet size but do not vanish |
| B | rietx's CPU rasteriser: add an opaque, depth-tested, smooth-shaded triangle mesh to `raster.py`; matplotlib keeps the colour bar and text around the image | A real z-buffer, the structure figure's lighting, depth cue and occlusion; the GUI's strain view (WP-2234) could draw the same mesh in `gl3d.ts`, held equal by the scene corpus | A new primitive in numpy, then in the Rust kernel (a minor `rietx-kernels` release, compiled rule 2), and in `gl3d.ts` if the GUI matches; a raster figure loses SVG and PDF vector output unless WP-1536's writer learns the mesh |
| C | A third-party offscreen renderer as an optional extra: PyVista over VTK (BSD-3), vispy (BSD-3) or pyrender (MIT) | A mature GPU renderer with depth, lighting and shadows | A large dependency (VTK wheels run to about 100 MB, recall); a GL context headless on Linux CI needs OSMesa or EGL; none of them runs in Pyodide, which rietx supports (WP-1966); its look differs from the structure figure's |
| — | Do nothing | The merged figure stays | Depth errors, if the first task finds any, stay |

Dropped: plotly `Mesh3d`, because a static PNG needs kaleido, which drives a headless Chrome
since kaleido 1.0 (recall, not checked against its docs). That is a browser.

**Practice.** GSAS-II 5.8.4 draws its mustrain surface with mplot3d's `plot_surface`
(`GSASIIplot.py`, `PlotSizeStrainPO`, read from the source in `rietx-bench/tools/gsas2`), so
candidate A is where GSAS-II stands. Its structure drawing uses PyOpenGL inside wx, which a
headless figure cannot use. FullProf, TOPAS and VESTA: not checked; the first task surveys them
and adds the result to `docs/practice.md` (save-every-survey rule).

**Licensing.** ChimeraX is prior art for occlusion and lighting through its user documentation
only. Its source is never opened (root CLAUDE.md § Licensing). VTK, vispy and pyrender are
permissive, so candidate C is a dependency question, not a licence one. Port no code from a GPL
viewer.

**Tier.** No rule and no default changes. The figure draws values the fit already holds, and
the renderer's look is Yue's call.

### Inherited

## Non-goals

- `render_structure`'s own renderer and its occlusion default. WP-1538 and Yue's option C own
  those.
- The GUI's strain view (WP-2234). Candidate B shares its seam, so a session on either reads the
  other's Goal before drawing.
- A confidence band on the surface (WP-1990) and any change to the Stephens model or its guard
  (WP-1946).

## Tasks

- [ ] Look first: render the manual's brucite figure (`make_figures.strain_surface`) at three
      views, and say where mplot3d draws a far facet or an axis line in front of a near surface.
      Pin each finding to a crop.
- [ ] Survey: FullProf, TOPAS and VESTA's strain or size surfaces and how each draws depth, into
      `docs/practice.md`.
- [ ] Prototype A and B on the brucite block and one cubic block (a single-lobe surface). If C is
      still in the running after the survey, prototype it under a scratch venv, outside the
      package's dependencies.
- [ ] Measure each: render time at the default size on numpy and compiled tiers (as a range),
      added install size, whether it runs on Linux CI headless, macOS and Pyodide, and which
      output formats survive (PNG, SVG, PDF, a notebook's inline figure).
- [ ] Bring the pick to Yue as a review page in `yue-here/rietx-review`
      (`docs/wp/TEMPLATE-screenshots.md`), pinned to the commit sha: `## What to decide` first, then A/B(/C) pairs at three views, light and dark,
      with the measurements in one table. Commit, push, and stop at the question.
- [ ] Build the picked renderer, with tests: the surface's radius along each hkl unchanged
      against `directional_sigma2` (WP-1318's pin), the out-of-cone colour unchanged, and the
      committed manual pair redrawn by `make_figures.py`.
- [ ] Skill: none expected. The call's signature does not change; say so at the handover, or add
      a row if a new argument lands.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_strain_surface.py tests/test_manual.py
.venv/bin/python -m ruff check src tests examples
```

Plus Yue's recorded pick in this file's handover, quoted with its date.

## References

- Stephens, P. W. (1999). J. Appl. Cryst. 32, 281-289.
- Matplotlib 3.11 `mpl_toolkits.mplot3d.art3d.Poly3DCollection` (`zsort`) and `Axes3D`
  (`computed_zorder`) docstrings.
- GSAS-II 5.8.4, `GSASIIplot.PlotSizeStrainPO`.
- PR #1620 (WP-1318), PR #1641 (WP-1538), WP-2234, WP-1536.

## Handover log

- **2026-12-13** — a correction to this file's record, by a bookkeeping PR (#2217). Three
  commits prefixed `WP-2340:` are not this WP's work: `38e299ba6`, `ec4f59678` and
  `7d91f6d02` (2026-12-07 and 12-08) record Yue's rulings on the three-valued refine setting
  in `docs/wp/2340-a-parameter-is-refined-fixed-or-left-to-the-plan.md`. That plan was filed
  under 2340 on a branch while #2062 gave the number to this WP, and `d884a4fa0` renumbered
  it to WP-2341 after those commits. Their work belongs to WP-2341's record. Nothing here
  changed: WP-1318's PR #1620 is still the first task's gate.

- **2026-12-07** — PR #2062 merged from outside (a ghostshift runner, close-only PR
  #2068). It filed this WP with its survey plan and changed no code. Merged on 2026-12-07
  as `12308fa96`. No task box changed. Not run here.
  *Next.* Unchanged: WP-1318's PR #1620 is still open, so the first task waits on its
  merge.

- **2026-12-07** — created, from Yue's ruling on PR #1620 (quoted in Context). No open WP owns
  the strain figure's renderer: WP-1318 closes with #1620, which Yue told to merge on
  matplotlib; WP-2234 is the GUI view, a different surface; WP-1538 is `render_structure`'s
  occlusion. The ruling is about mplot3d, which draws only the strain surface;
  `render_structure` has its own rasteriser. Next: wait for #1620 to merge, then the first task.
