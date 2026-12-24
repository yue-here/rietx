# WP-1536 — the structure figure as an SVG

Milestone: rietview · Status: 🔄 2026-12-23 — the SVG matches the PNG on 21 phases (#1614); checks in Inkscape, POV-Ray and Blender and the glTF validator are left
Depends on: —
Priority: P3 2026-10-02 — a workaround covers it: a 3000 px PNG, or a CIF exported to VESTA's own vector output

## Goal

`render_structure(..., path="figure.svg")` writes the picture the PNG draws as
vector shapes. Each atom is an ellipse, each bond half a cylinder outline, each
polyhedron face a polygon, and the letters are text. Inkscape and Illustrator
open it with every atom a separate element, and `rsvg-convert -f pdf` turns it
into the PDF a journal asks for.

## Context

### Why now

WP-1462 D1 and WP-1470's Non-goals declined vector output. 1470's handover
left it "until a picture shows the need". The maintainer asked for it on
2026-10-02, together with ray-tracer input (WP-1537) and ambient occlusion
(WP-1538). No open WP owned it: 1468 is polyhedra rules, 1504 measures the
existing surface, and 1505 moves the code without adding to it.
1504's task 6 (`docs/wp/1504-eval/`, fluorapatite for print) is the agent
task an SVG answers; a later round that re-runs it measures this WP's
surface (folded from 1504's inherited note, 2026-11-16).

### Prior art

- VESTA exports EPS, PDF, PS and SVG. 1462's survey named it as the only
  viewer with a vector export. A web search summary says users on its
  mailing list report that export as poorly implemented. Nobody here has
  read the thread (References), so read it before quoting it.
- matplotlib's `savefig` picks the format from the suffix. That is the API
  precedent for D1.
- `docs/wp/1470-spike/mpl_baseline.py` drew the structure with matplotlib,
  back to front. It draws bonds over balls they pass behind. 1470 called this
  the crossing fault, and D2 below is its repair.
- ASE writes EPS and SVG by drawing atoms as circles back to front. ASE is
  LGPL, so concepts only. Read its writer before D2 is built, and record
  what it does about bonds.

### What the writer reads

`scene.build_scene` returns plain lists (`src/rietx/viz/figure3d/scene.py`):

- `atoms`: `pos` (Å), `shape` (3×3 row-major M, so a surface point is
  `pos + M·u` with |u| = 1), `inverse` (M⁻¹), `color`, `rings`.
- `halves`: `from`, `to`, `radius` (Å), `color`. A half is an open cylinder
  from the bond's midpoint to its atom's centre.
- `lines`: `a`, `b`, `color`, `width` in CSS px (cell frame 2, polyhedron
  edges 1.25).
- `faces`: one entry per polyhedron, with `triangles`, `normals`, `color`
  and `centroid`. Faces draw at `POLY_ALPHA` = 0.55.
- `labels`: the a, b, c letters and their positions.

`render.py` fits a `raster.Frame` to the scene and owns the letters, the
background, `outline=` and `dpi=`. `raster.py` draws the PNG. Its module
docstring states the draw order: opaque solids depth-tested, then faces back
to front writing no depth, then letters.

Two projections are exact under the parallel projection the figure uses.
With P the top two rows of the view rotation, an ellipsoid projects to the
ellipse whose shape matrix is (PM)(PM)ᵀ. An open cylinder projects to a
rectangle closed by two half-ellipses.

### Decisions to carry

- **D1. The suffix picks the format.** `path` ending `.svg` writes SVG. The
  raster still runs, so `image`, `report`, `atoms` and `letters` are the
  PNG's. SVG user units are the PNG's pixels at `size`, so every position in
  `atoms` and `letters` holds for the SVG too. `dpi` sets the physical width
  as it sets the PNG's `pHYs`. The refusal in `render_structure` (at
  `render.py:815` on 2026-11-16, superseding the filed `:670`) names every
  suffix it takes. JPEG stays refused.
- **D2. Painter's algorithm, with the crossing fault repaired.** Every
  primitive gets a depth key, and the writer emits them far to near. Three
  repairs come first. A bond half is trimmed where its axis leaves its own
  atom's surface, found by solving |M⁻¹(p − pos)| = 1 along the axis. A
  trimmed half is cut into pieces no longer than the smallest drawn radius,
  so a bond passing behind a third atom sorts piece by piece. Each piece
  needs its own gradient, so count the elements on the largest corpus
  scene. If Inkscape slows, cut only the halves whose screen box overlaps
  an atom they do not belong to. Faces keep
  1470 D6's centroid order, back faces first. Interpenetration is what is
  left: a translucent face cuts a vertex atom, and large ellipsoids overlap.
  Measure that residue on the corpus before choosing whether to repair it.
- **D3. Shading is gradients computed from `LOOK`.** The raster shades
  `base·(ambient + diffuse·d) + specular·s^shininess` with a light fixed to
  the camera. A sphere takes a `radialGradient` whose focus is the
  highlight, with stops sampled from that formula along the radius. An
  ellipsoid takes the same gradient through a `gradientTransform` built
  from its projected 2×2 matrix. That is approximate, because normals
  transform by M⁻ᵀ, and the parity row measures it. A stick takes a
  `linearGradient` across its width, sampled the same way. A principal ring
  is the visible half of a projected ellipse.
- **D4. The letters are `<text>`.** The PNG draws them as Hershey strokes
  (`glyphs.py`). The GUI draws them as DOM text, and an editable label is why
  someone asks for a vector figure. Their positions are the PNG's.
- **D5. Elements carry their site.** Painter's order interleaves atoms,
  sticks and faces, so they cannot be grouped by kind. Each element carries
  a class instead (`atom Ca1`, `stick Ca1`, `face CaO6`, `cell`), so
  Inkscape's select-same selects every Ca1.
- **D6. No PDF writer.** `rsvg-convert` and Inkscape both convert SVG to
  PDF. Check once that the gradients survive, and put the command in the
  manual. (Superseded in part 2026-11-16: neither `rsvg-convert` nor
  Inkscape is installed on the runner's Mac any longer, so the check needs
  a machine that has one. 2026-12-23: `rsvg-convert` 2.63.4 is on the maintainer's Mac and
  its half is done. Inkscape is still not.)

### The tier of each rule this WP adds

None adds a judgement. The suffix is the caller's word for the format, and
the stick-piece length and gradient stop count are drawing constants that
change no reported number.

### Seams

- `src/rietx/viz/figure3d/render.py`: the suffix dispatch. WP-1537 adds
  `.pov` and `.glb` to the same dispatch, so whichever WP lands second
  extends it.
- A new `src/rietx/viz/figure3d/vector.py`: scene and frame to a display
  list, then the display list to SVG text. Standard library only.
- `docs/docs/reference/figures.md:217` says "There is no SVG or PDF output"
  (the manual moved from `docs/manual/using/exports.md:219`; checked
  2026-11-16).
- `docs/skill/rietx/references/api-figure.md`: the paragraph naming what
  `path=` writes.

### Inherited

- **From issue #1667, still open here: two outside checks of WP-1537's scene files.** Its
  writers merged in PR #1666 on 2026-12-09, so both can run.
  (a) Render fluorapatite and NAC once in POV-Ray 3.7 and once in Blender (Cycles, the
  imported camera), and compare each with its PNG. NAC (I2₁3) is chiral, so its render shows
  whether the hand survives. The merged tests check the hand by projection alone. Neither
  program was installed on 2026-12-23. The pictures are looked at and not committed (ruled
  2026-12-16), which replaces the issue's `docs/wp/1537-renders/`.
  (b) Run the Khronos validator on `tests/output/figure3d/nac_ball.glb` and
  `nac_ellipsoid.glb` and fix what it reports. The npm package `gltf-validator`
  (2.0.0-dev.3.10) declares no `bin`, so call its `validateBytes` from a short Node script.
  It is a download from npm, so ask the maintainer first.
  The issue's third task, the GUI export menu, stays with the issue.

## Non-goals

- Ray-tracer and 3D formats: WP-1537.
- Ambient occlusion: WP-1538. Per-pixel darkening has no vector form.
- Order-independent transparency, or splitting faces where they cut atoms,
  until D2's measurement shows a picture that needs it. (Met in one case, 2026-12-23: a
  face tinted the atoms at its own corners on garnet, NAC and acridine's filled rings, so a
  face is cut back at its own corners and edges. General splitting stays out.)
- A GUI button for SVG. WP-1537's GUI task adds one menu for every format.

## Tasks

- [x] ~~Read ASE's EPS/SVG writer and VESTA's vector-export thread. Record
  what each does about bonds and overlap in Context.~~ Superseded 2026-11-16:
  D2 is built and tested by its own crossing case (decisions walk, settled).
- [x] D1: the suffix dispatch, with the refusal naming each suffix.
- [x] The display list (`vector.py`): projected ellipses, trimmed and cut
  stick pieces, faces, lines, ring arcs and letters, each with a depth key.
  Unit tests: sample points on a projected ellipse lie on the raster's
  silhouette within half a pixel, and a trimmed end lies on its atom's
  surface.
- [x] The SVG writer: D3's gradients, background or transparent,
  `outline=`, `dpi=`, D5's classes.
- [x] The crossing fault: 1470's baseline case drawn correctly. Rasterise the
  SVG and test the pixels where the bond passes behind the ball.
- [x] Parity: rasterise the SVG in chromium at the PNG's size, beside
  `test_structure3d_browser.py`'s parity row, and compare mean |Δ| in 8-bit
  levels against `render_structure`'s PNG. Run the 21 phases of
  `tests/data/polyhedra_phases.json` in ball, ball with polyhedra, and
  ellipsoid mode. Record each number, set the bar from the measurement as
  `PARITY_LEVELS` was set, and commit the worst three pictures. (The pictures are written
  to `tests/output/figure3d/` and not committed: ruled 2026-12-16.)
- [x] Convert one figure with `rsvg-convert -f pdf` and record it in the handover.
- [ ] Open the SVG in Inkscape and record what one atom selects.
- [x] Docs: `exports.md` loses its "no SVG" line and gains the PDF command;
  the `render_structure` docstring.
- [x] Tests + figure pairs (PNG, rasterised SVG) to `tests/output/figure3d/`.
- [x] Skill: one clause in `api-figure.md` saying `path="x.svg"` writes a
  vector figure, tagged with the parity measurement.
- [ ] The two outside checks under § Inherited.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_render_structure.py tests/test_structure3d_browser.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
rsvg-convert -f pdf -o /tmp/figure.pdf tests/output/figure3d/<case>.svg
```

The crossing case passes. The corpus parity stays under the bar the
measurement set. Inkscape opens the file with one element per atom.

## References

- VESTA's mailing list on its vector export:
  <https://groups.google.com/g/vesta-discuss/c/XDDrEpNhW10/m/bValumpLA-gJ>
- WP-1462 § D1 and WP-1470 § Non-goals, for the decline this reverses.
- `docs/wp/1470-spike/mpl_baseline.py`, for the crossing fault.

## Handover log

### 2026-12-23 — the SVG draws the PNG's picture (ghostshift runner), draft PR #2538

The vector figure now looks like the PNG. Atoms are lit the same way, outlines sit inside
the shapes, distant parts fade smoothly, and a cell edge or a polyhedron face no longer shows
over an atom that should hide it. On the 21 test phases the two files differ by about one grey
level in 255 on average, most of it at antialiased edges. One command turns the SVG into a PDF
that stays vector. Nobody has yet opened the file in Inkscape, which is not installed here.

- **Done, issue #1614 item by item.** (1) The outline is inked inside the silhouette, as wide
  as the band the raster's depth step inks, and fades with depth cueing. (2) A ring fill was
  already one polygon. (3) One gradient per atom, its circles drifting toward the light and
  its stops fitted to the raster's shade, removes the dark rim. (4) Faces keep their own
  centroids; no order difference was visible on garnet. A face is cut back where its corner
  atoms and the sticks along its edges hide it. (5) Letters use `dy="0.3em"`, the stroke
  font's own baseline. At 20 px it lands at 56.4 px in chromium and rsvg-convert, against the
  PNG's 56.0; `dominant-baseline` gave 57.3 and 55.8. (6) No code change: the manual already says
  to select by class.
- **Also fixed.** A stick or line is drawn only where it is outside every atom, which also
  hides the part of a cell edge inside an atom it passes through. Pieces that nothing crosses are written as one shape.
- **Measured** (mean difference in 8-bit levels, 500 px, 21 phases, macOS 26 arm64).
  Against the PNG at `supersample=4`, in chromium, worst phase before and after: balls
  4.05 and 1.64, with polyhedra 3.84 and 1.30, ellipsoids 2.61 and 2.28. Medians are 0.86, 0.80
  and 0.98. The PNG's own default sampling scores 1.48, 1.02 and 2.06 at worst. Against the
  default PNG, `outline=True` went from 6.71 to 1.66 in the median and `depth_cue=True` from
  2.39 to 1.08. rsvg-convert agrees with chromium except on outlines (median 2.05). Over all
  the cases drawn, the files total 35.9 MB against 56.7 MB.
- **PDF.** `rsvg-convert -f pdf` keeps every gradient as a shading, embeds the font and writes
  no image. Drawn by Quartz (Preview's engine), poppler and Ghostscript, it is the SVG's
  picture. Quartz first drew the depth-cued polyhedra blank or solid, because it mishandles a
  gradient under `fill-opacity`. Faces now carry `opacity`, which all three draw correctly. A
  depth-cued calcite is 1.3 levels from the PNG in poppler, 1.4 in Ghostscript and 3.3 in
  Quartz, which draws the colours slightly paler throughout.
- **What still differs.** The letters are a font's in the SVG and strokes in the PNG (D4), the
  largest difference on a labelled figure. With `outline=True` the PNG inks a steeply tilted
  stick solid black and the SVG inks its sides. Two overlapping large ellipsoids are drawn
  whole. A line crossing a translucent face changes side at a piece's end.
- **Settled by Claude, checked by a `decision-check` agent** (not fully blind, since the
  branch shows what was built): rejoining the stick pieces (against one element a piece); cutting
  faces at their own corners, whose Non-goal condition was met (against whole polygons);
  the letters' `dy` (against `dominant-baseline`); the PNG at 4 × 4 samples as the reference (against the
  default). It changed one: the ellipsoid bar was 2.8, which the old writer's 2.61 passed.
  It is 2.5 now, so each bar fails the writer it replaced.
- **Review.** `/code-review high --fix` found two defects, both fixed with a test. One bond
  half in ten stopped at the bond's middle and could leave a hairline seam. A puckered face
  seen face on with depth cueing wrote `nan` into the file.
- **Tests.** `[dev]` venv, macOS 26.7 arm64, Python 3.12, `origin/main` at `b8232a77a` merged
  in. The fast selection gave 19765 passed, 592 skipped, 31 xfailed and 0 failed in 1223 s.
  The figure, viz, GUI server, manual and docs files with their slow rows gave 1421 passed, 3 skipped. 50
  cases were added there (nine tests) and cost 28 s of that loaded run, 8 s alone. All but
  1 s is the order check on 21 phases in two modes. Five browser cases were added. They passed
  before the merge, with playwright installed, on the same drawing code. The nightly's slow suite did not run (WP-2413).
- **The browser rows run only where playwright is installed**, so CI skips them. The painter's
  order is also held without a browser: on the 21 phases, which atom or bond half is in front
  matches the raster's depth test on all but 1.6 % (balls) and 2.8 % (ellipsoids) of drawn
  pixels at worst. That row fails when sticks are not cut at the atoms' surfaces. It passes
  when they are not cut into pieces, which only the crossing tests catch.
- **Next.** Someone with Inkscape opens a figure and clicks an atom. Then the two checks under
  § Inherited, which need POV-Ray, Blender and an npm download. After those the WP closes.

### 2026-11-28 — repair, close-only bookkeeping (ghostshift runner), PR #1886

PR #1606 merged on 2026-11-24, and two of its commits from 2026-11-17 had no entry, so the
session-start scan flagged this WP. This repair adds the reconstructed 2026-11-17 entry below.
It also corrects the Status line, which still called the PR open and the ASE reading open. The
WP stays open. The crossing pixels, parity, the PDF check, the manual's PDF command, the
rasterised figure pairs and the skill's measured tag are not done, and issue #1614 is open.

- **Checked on `origin/main` at `300853e90`.** PR #1606 merged at 2026-11-24 13:17 UTC. PR
  #1666 (WP-1537's writers) is still open, so the two inherited external checks still wait on
  it.
- **Next.** Unchanged from the 2026-11-16 entry, less task 1. First the parity row on a
  machine with playwright's chromium, which also measures #1614's items 1 to 4. Then the
  rasterised crossing test, then `rsvg-convert -f pdf` and Inkscape once.

### 2026-11-17 — review round 1 answered (reconstructed post hoc)

Two commits answered the first review of PR #1606, posted on 2026-11-17. Commit `e9a6a4b2e`
ticks task 1, reading ASE's writer, as superseded. Its reason is that D2 is built and tested
by its own crossing case, as settled in the decisions walk. Commit `b34ec862e` changed two
files. `figure3d/vector.py` takes the SVG title's package name from `DIST_NAME`, and
`reference/figures.md` no longer calls the figure PNG-only. The 2026-11-24 review of round 2
records that Yue accepted the WP-file edits on 2026-11-17. The diffs do not say more.

### 2026-11-16 — first slice (ghostshift runner), PR #1606

`render_structure(..., path="figure.svg")` now writes the picture as vector
shapes: every atom an ellipse with a shaded gradient, every bond a run of short
stick pieces, every polyhedron face a translucent polygon, the letters as text,
each element classed by its site. Looked at side by side with the PNG on
rutile (balls with octahedra, and ellipsoids) and on the largest corpus phase,
the two read as the same figure. What is not yet known is how close they are
in numbers: no rasteriser for SVG is installed where this ran, so the parity
row, the pixel test of the crossing case and the PDF check are all still open.

- **Done.** D1: `render.WRITERS` is `(".png", ".svg")`, the refusal quotes it,
  and the raster runs either way, so `image`, `atoms`, `letters` and `report`
  are the PNG's. The display list and writer are `figure3d/vector.py` (numpy
  and the standard library). D2 as filed, with three choices of this session:
  a stick is trimmed where the **first rim point** leaves its atom (the least
  `t` over 16 rim directions, √(R² − r²) on a sphere), not where the axis
  leaves it, since the axis trim left a background notch; **lines are trimmed
  the same way** at any atom they end in (cell corners, polyhedron vertices),
  or their near pieces sorted in front of the ball they start in; and a half's
  atom is found **by position**, because a bond's far end is often an image
  of atom `j`, not atom `j`. Pieces are no longer than the smallest drawn
  semi-axis, floored at `PIECE_FLOOR` = 0.15 Å, and overlap by half a pixel
  so no seam shows. Atoms tie-break on how far they reach toward the viewer,
  so of two sites sharing a position the one the raster shows is drawn last
  (the corpus's mixed Fe/Mg sites showed it). Each face keys on its own
  centroid (one polygon per plane), which puts a centre atom between its
  polyhedron's back and front faces; D2's per-polyhedron order is not kept,
  issue #1614 item 4. D3 as filed (radial focus at the half vector, stops
  along the ray from it; linear gradient across a stick, exact). D4, D5 as
  filed; D5's open question is answered by the formula with its subscripts,
  so `face TiO₆` selects every TiO₆.
- **Review.** `/code-review` edits the main checkout, so a read-only review
  agent read the diff instead. Fixed from it: the two trims above, quotes in a
  site label breaking the document, one fog value for a whole half, round
  line caps where the raster's are square, and a crossing test whose
  assertion could not fail (the bond now tilts so a whole half would sort
  wrong, and the test asserts per piece). Not fixed, filed as #1614: the
  outline drawn as a centred stroke and never fogged, ring and named-face
  fills that may seam per triangle, the radial gradient's dark rim on the
  highlight side (a limit of D3), face order, `dominant-baseline` in librsvg,
  and the class-token details.
- **Measured.** Element counts at 600 px: rutile with octahedra 49 ellipses,
  72 face polygons, 1380 line pieces, 187 kB; rutile ellipsoids 51 ellipses,
  696 stick paths, 116 linear gradients, 33 ring arcs, 255 kB; the largest
  `polyhedra_phases.json` phase 116 ellipses, 168 faces, 3214 line pieces,
  436 kB. Lines dominate; if an editor slows, cut only pieces whose screen box
  meets an atom (D2's fallback). Writing an SVG adds well under 0.1 s.
  reader_output: exit 0, unchanged.
- **Tests** (`[dev]` venv, macOS 26 arm64 for the targeted runs; a Linux
  workstation for the suites): the canary selection (this file's tests,
  `test_structure3d_browser.py`, audit_table, help, docs_consistency, skill;
  `-n 4`) gave 401 passed, 1 skipped on 07f6ff48d. The fast selection
  (`-m "not slow" -n 8 --dist loadgroup`, 2176fd57b, beside other
  jobs at load 25-32) gave 14859 passed, 280 skipped, 32 xfailed, 0 failed
  in 1005 s. Nine cases were added (seven tests), costing 1.11 s together
  in that run's junit, the slowest the end-to-end SVG test at 0.54 s; the
  browser module skips here as everywhere without playwright. Main's own
  count on the same day was not run, so the +9 is the added cases, not a
  measured delta. ruff clean; Vale 0 errors.
- **Not done.** Task 1: reading ASE's writer is a question for the user (see
  Next). The crossing task is half done: the order-level repair is tested, the
  rasterised pixels are not. Parity, the PDF check and the manual's PDF
  command need chromium (playwright) or `rsvg-convert`/Inkscape, none of
  which is installed on the runner's Mac. The docs and skill tasks are done
  except the PDF command and the measured tag (the skill clause is tagged a
  hypothesis). Figure pairs: the SVG and PNG are written to
  `tests/output/figure3d/`, the rasterised SVG is not.
- **Next.** First, on a machine with playwright's chromium: the parity row
  (21 phases × ball, ball with polyhedra, ellipsoid), which also measures
  #1614's items 1-4 and decides which to repair; then the rasterised crossing
  test from the same harness. Then `rsvg-convert -f pdf` and Inkscape once,
  the PDF command into `figures.md`, and the measured tag on the skill clause.
  Task 1 waits on the user's answer: the house clean-room rule says an
  agent never opens a reference implementation's source, while this task
  asks to read ASE's LGPL writer for concepts.

### 2026-10-02 — filed

The maintainer asked whether the structure figure could go to Blender, then
asked for vector output, ray-tracer input and ambient occlusion. This WP is
the vector part. The scene `build_scene` returns is already plain geometry
in Å, so an SVG is a projection of it, and the open question is the
painter's-algorithm fault 1470 found. Nothing is built.

- **Filed** because no open WP owns vector output (1468 is polyhedra rules,
  1504 measures the existing surface, 1505 moves code without adding to it).
- **Read**: `render.py`, `raster.py`'s docstring and `draw`, `scene.py`'s
  `LOOK` and `build_scene` output, 1462 § D1, 1470 § D6, D9 and Non-goals.
- **Reviewed** (`/code-review high --fix`): two stale line citations fixed.
  One point left as written: D5 keys a face's class by formula (`face CaO6`),
  so polyhedra round two Ca sites share a class. That selects every CaO6 at
  once, which may be what a person editing wants. Decide when D5 is built.
- **Tests**: none added, no source changed. The fast selection on this
  branch (`[dev]` venv, macOS 26.6 on Apple silicon) gave 7918 passed, 160
  skipped and 1 failed. The failure is
  `test_numpy_path_bit_identical_to_golden[toy_anomalous]` at 1.6e-11, which
  WP-1531 recorded: #669 re-baselined that golden on macOS 27.0.1. Main's CI
  is green at this branch's base, 94626aac.
- **Next**: the first task. Read ASE's writer before building D2.
