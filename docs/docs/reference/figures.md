# Figures and structure pictures

This page gives the options of the fit figure `RefinementResult.plot`, and `render_structure`, which draws one phase of a structure to a PNG with the functions that cut part of it out and the numbers the picture reports about itself.

[Exports and derived tables](exports.md) gives the curves and tick positions a figure is drawn from.
[Objects in a notebook or a terminal](result.md#objects-in-a-notebook-or-a-terminal) says how a figure displays in a notebook, and `PatternData.plot` draws a pattern before any model exists ([Plotting a pattern](data.md#plotting-a-pattern)).

## The keywords every figure shares

Every figure function in `rietx.viz` takes these keywords, and each means the same thing on all of them.
`RefinementResult.plot`, `PatternData.plot` and `SeriesResult.plot` pass theirs on to `plot_result`, `plot_pattern` and `plot_trajectory`.

| Keyword | Default | Effect |
|---|---|---|
| `path` | `None` | writes the figure to that file as well, in the format the suffix names |
| `style` | `"light"` | `"dark"` for a figure going onto a dark page |
| `title` | `None` | adds your words above the figure, and removes nothing rietx wrote |
| `figsize` | `None` | the page, `(width, height)` in inches; `None` is 7.6 in wide and as tall as the content needs |
| `font_size` | 11 | the size of all the type, in points |
| `dpi` | 300 | the pixels per inch of a PNG |
| `annotate` | `True` | `False` leaves out the text rietx writes about the result; axis labels, tick labels, legends and colour bars stay |

What `annotate=False` leaves out:

| Function | Goes | Stays |
|---|---|---|
| `plot_result` | the line with the mode, Rwp and GoF | the curve and phase names in the margin |
| `plot_trajectory` | the largest forward-backward gap in a panel's title | the parameter's name, and the marks `mark_diagnostics=` draws |
| `plot_strain_surface` | the sentence under the surface | the axis letters |
| `plot_peak_list` | the line with the count, source, wavelength and median σ | the legend with its counts |
| `plot_candidates` | the line that says how to read the ticks, and each row's counts, M₂₀ and confidence | each row's rank, system, centring, a and V |
| `plot_validation` | the line with Rwp, GoF and the absences | the legend with its counts |
| `plot_for_vlm` | the panel titles and the region labels, so a model has no exact number to read | the legend |
| `plot_pattern`, `render_structure` | nothing | |

`plot_indexing` draws up to three figures, so `path="nac.png"` writes `nac_peaks.png`, `nac_candidates.png` and `nac_validation.png`.
`plot_for_vlm` writes PNG only.

Two figures keep a page of their own.
`plot_strain_surface` is 6.4 in wide, since a surface needs a page as tall as it is wide.
`plot_for_vlm` is 12.8 in wide with four regions, at 140 dpi, because a vision model reads it and scales a larger image down.

A long line wraps to stay on the page, and the rows of `plot_candidates` make room for theirs.
A legend stands above its panel, where it covers no mark.
A file from `plot_result`, `plot_pattern` or `plot_strain_surface` is cropped to its ink, so its width differs from `figsize`: the NAC fit saves 7.1 in wide.
The names in the margin can also run past the page, and that file is wider.

A figure of one panel also takes `ax=`, your own matplotlib axes to draw in:

<!-- api-doc: no-exec — needs a finished fit and its peak list -->
```python
import matplotlib.pyplot as plt
from rietx.viz import plot_peak_list

fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")
result.plot(ax=left)
plot_peak_list(peaks, ax=right)
fig.savefig("both.png")
```

`plot_result`, `plot_pattern`, `plot_peak_list`, `plot_validation` and `plot_strain_surface` take it, the last on axes made with `projection="3d"`.
The page is then yours: `figsize=`, `dpi=` and `path=` raise beside `ax=`, and so does an argument that asks for a second panel, such as `weighted=True` or the `result` of `plot_validation`.
`layout="constrained"` leaves room for the names in the right-hand margin of `plot_result` and `plot_pattern`.
`style="dark"` picks the colours of what is drawn and leaves the ground to you.
A notebook shows your figure as it is, without the dark copy rietx adds to its own.

`render_structure` returns an image, so `size=` in pixels is its page and it takes no `figsize=` or `font_size=`.
The default long side is 2280 px, the 7.6 in page at 300 dpi.
Its `dpi=` only records a printed size in the file.
`style="dark"` draws on the ground the other dark figures have, and `background=` sets another.

## The fit figure

`RefinementResult.plot` draws the standard panel: the observed points, the calculated line, the `obs − calc` difference on the same axis at the same scale, and one row of reflection ticks per phase.
It draws with matplotlib and returns the figure, so `path=` is optional.
It forwards to `rietx.viz.plots.plot_result`.

| Keyword | Default | Effect |
|---|---|---|
| `path` | `None` | writes the figure to that file as well |
| `two_theta_limits`, `tof_limits` | the whole pattern | a window, whatever the x axis: degrees 2θ on a scan, or µs on a time-of-flight bank |
| `show_background` | `True` | draws the background curve |
| `weighted` | `False` | draws Δ/σ in a panel of its own, with a ±3σ band |
| `x_axis` | the result's own axis: `"two_theta"`, or `"tof"` on a time-of-flight bank | `"q"` or `"d"` redraws a scan against Q or d-spacing |
| `wavelength` | `None` | the λ in Å written on the 2θ axis in place of the recorded one, and the one Q and d are derived through |
| `y_scale` | `"linear"` | `"sqrt"`, `"log"` or `"asinh"` |
| `label_align` | `"bottom"` | `"curve"` puts each curve's name level with the end of its curve |
| `style` | `"light"` | `"dark"` for a figure going onto a dark page |
| `figsize`, `font_size` | 7.6 in wide, 11 pt | the size the figure is built at |
| `dpi` | 300 | the raster resolution of a PNG |
| `title` | `None` | words drawn above the data panel ([Printing a result](result.md#printing-a-result)) |
| `annotate` | `True` | `False` leaves out the line with Rwp and GoF |

The window selects channels rather than cropping a whole-range figure.
The intensity scale, the difference offset and the tick rows are built from what the window contains, so a zoom into a weak region is a figure of its own data.
An argument that requests a window is named `two_theta_limits`, and a field that describes the span something covers is named `two_theta_range`, as `DataRef.two_theta_range` is.
A window holding no points raises `ValueError`, and so does the other axis's keyword. Where the window lies outside the fitted channels, the message gives their range.

`weighted=True` puts the residual on an absolute statistical scale.
A raw difference shares the intensity axis, so the eye reads a small deviation on a strong peak as a large error.
Δ/σ has expectation 1 under a correct model, and the ±3σ band is a fixed scale.
It is not the default because its panel separates the residual from the peak that caused it, which the classic layout shows in one glance.

The 2θ axis label names the radiation the fit used, which `RefinementResult.radiation` records as a `Radiation`.
`Radiation.kind` is the source's `kind`, `"xray_cw"` or `"neutron_cw"`.
`Radiation.wavelengths` holds each emission line's λ in Å at the answer, primary first, so a refined wavelength is recorded as refined.
`Radiation.dispersion` holds the f′ and f″ each phase was computed with: one entry per phase, holding one per emission line, holding a pair per species.
The label reads `2θ (degrees), Cu Kα, λ = 1.54059 Å`, by the rule `PatternData.plot` uses ([Plotting a pattern](data.md#plotting-a-pattern)).
A refined wavelength, a synchrotron or a neutron source shows λ alone.
A joint fit records each pattern's own in `PatternResult.radiation`, so `result.for_pattern(h).plot()` names pattern `h`'s.
`plot` on the joint result itself raises, because it would draw one pattern under the pooled Rwp.
A result saved by a version without the record has `radiation=None` and shows `2θ (degrees)`.
`wavelength=` replaces the recorded λ.
`x_axis="q"` and `x_axis="d"` raise without it, because the label converts nothing.
A d axis is drawn ascending, so the pattern is mirrored rather than the axis reversed.

`y_scale="sqrt"` gives equal display distance to equal counting σ.
`"log"` compresses hardest, and `"asinh"` keeps channels at or below zero.
Each of the three moves the difference into a linear panel of its own, because an offset raw difference is negative by construction and a nonlinear intensity axis cannot draw it.

Build the figure at the width it will be read at with `figsize=` and `font_size=`, and do not scale it in the document afterwards.
The default is 7.6 by 4.4 in, or 7.6 by 5.6 in when the difference has its own panel.
A `.svg` or `.pdf` `path` is vector output, where `dpi` does not apply.

### Figures in a dark notebook

A notebook needs no `style="dark"`.
A pattern, fit, series or indexing figure drawn light carries a dark copy in its output, and a frontend in a dark theme shows that copy.
JupyterLab 4, Notebook 7 and JupyterLite switch it live, and this manual switches it with its own theme.
VS Code and Colab carry the same switch, read from their source and not yet seen running.
A frontend that strips the switch shows the light figure: GitHub's notebook viewer, and JupyterLab on a notebook opened with its outputs until the cell runs again.
What you add to the returned figure, such as an annotation, appears in both copies.
A structure figure on a white ground works the same way.

## Structure pictures

`rietx.viz.render_structure` draws one phase as the GUI's structure viewer draws it, to an RGBA array or a PNG.
It needs no browser, no display and nothing beyond the base install.
The geometry, the scene rules and the lighting are the viewer's own, so a picture drawn from a script matches one exported from the GUI.
This example draws the NAC cell (COD 1000236) four ways:

```{literalinclude} ../../../examples/structure_figure.py
:language: python
:start-at: structure = rx.Structure
:end-before: what the figure says about itself
```

<!-- output of examples/structure_figure.py -->
```text
wrote nac_structure.png: 1000 x 963 px, 173 atoms, 46.7 px/Å
wrote nac_ellipsoids.png: rotation drawn [[-0.707, 0.707, 0.0], [-0.408, -0.408, 0.816], [0.577, 0.577, 0.577]]
a round trip through the rotation draws the same picture: True
  letter a at (1745, 1619) px
  letter b at (389, 263) px
  letter c at (389, 1619) px
wrote nac_print.png
```

The call returns a `StructureFigure`.
`np.asarray(fig)` and `plt.imshow(fig)` both take the figure itself, and a notebook cell holding one shows the picture.

| Field | Holds |
|---|---|
| `image` | the picture, height × width × 4 bytes, straight alpha |
| `rotation` | the view drawn, as three rows: the screen's right, up and the direction toward the viewer, in the structure's Cartesian frame |
| `pixels_per_angstrom` | the scale of the picture |
| `origin` | the view-plane position of pixel (0, 0), the top-left corner, in Å |
| `atoms` | one entry per atom drawn: its index into the geometry, its site, label and species, whether it is an image outside the cell, its x and y in pixels from the top-left corner, and its depth |
| `letters` | the a, b and c on the cell's edges, each with its x and y in pixels |
| `path` | the file written, or `None` |
| `palette` | each site label drawn and its colour as `#rrggbb`, for a legend beside the figure |
| `polyhedron_palette` | each polyhedron formula drawn, such as `"CuO₅"`, and its centre's colour as `#rrggbb` |
| `report` | the numbers a look at the picture would give ([What the figure reports](#what-the-figure-reports)) |
| `candidates` | with `view="auto"`, the best five views the search ranked |
| `recipe` | the arguments that draw the picture again |

`StructureFigure.to_px` takes Cartesian points in Å, one or an `(N, 3)` array, and returns where they land in the image, x right and y down.
It is the map that placed `atoms`, and `rotation`, `pixels_per_angstrom` and `StructureFigure.origin` make it.
Depth is dropped, because the projection is parallel.
A site recoloured in part appears in `StructureFigure.palette` a second time, as `"<label> (recoloured)"`.
`polyhedron_palette` gives the colour before any dimming of a centre outside the cell.
A polyhedron's faces are drawn in that colour at 55 % opacity, and its edges in a darker shade of it.
A formula drawn in two colours appears in `StructureFigure.polyhedron_palette` a second time in the same way.

### Views

`view=` takes these forms:

- `"opening"`, the GUI's first picture, and the default;
- `"a"`, `"b"` or `"c"`, the GUI's buttons;
- a lattice direction `[u, v, w]`;
- a plane normal `{"hkl": (h, k, l)}`;
- a rotation, such as a figure's own `rotation`;
- `"auto"`, which picks the view that hides the fewest atoms ([What the figure reports](#what-the-figure-reports)).

The named direction points toward you.
`up=` takes the same forms.
By default c is up, or b when you look down c, as in VESTA's standard orientation.
`turn=` is ASE's rotation string (`"30y,-15x"`), turning about the screen's axes in the order written.
Every view is fitted to the frame, and the projection is parallel.

### Size and resolution

`size=` is the long side in pixels, 2280 by default, or a `(width, height)` pair.
Line widths and letters grow with it, as they do in the GUI's export, so a larger picture is the same figure at a higher resolution.
`dpi=` goes into the PNG's `pHYs` chunk, or sets the SVG's printed size.
It is 300 by default, so a 17 cm figure is `size=2008`.
`supersample=` sets how many samples are taken along each side of a pixel, from 1 to 4, and 2 by default.
More samples draw smoother edges.
`path=` writes the file its suffix names: `.png` the picture, `.svg` the same picture as vector shapes (see Vector output below), or `.pov` and `.glb` the scene for a ray tracer ([A scene for a ray tracer](#a-scene-for-a-ray-tracer)).
It refuses any other suffix.
`pad=` is the share of the frame's width and height left empty on each side, 0.05 by default as in ChimeraX's `view`.
`pad=0` crops the picture to its ink, keeping only the room a line's half-width, the a, b and c, and any atom labels need.
YBa₂Cu₃O₇ without its cell, at 1000 px, keeps 35 to 53 px of margin at the default and 3 px at `pad=0`, and fluorapatite with its cell keeps 15 px.
The crop is part of the fit, so `atoms`, `letters`, `to_px` and `recipe` stay right, as they would not for an image cut afterwards.

### Drawing options

| Keyword | Default | Effect |
|---|---|---|
| `phase` | 0 | which phase of the structure to draw |
| `mode` | `"ball"` | `"ball"` or `"ellipsoid"` |
| `probability` | 50 % | the ellipsoids' probability level |
| `exaggeration` | 1.0 | a drawing scale on the ellipsoids, on top of `probability` |
| `stick` | 1.0 | a multiple of the bond sticks' radius |
| `hidden` | none | species or elements to leave out, with their bond halves |
| `boundary` | `True` | `False` leaves out the images outside the cell |
| `cell` | `True` | `False` leaves out the cell's frame and its a, b and c |
| `polyhedra` | on for balls, off for ellipsoids | `True`, `False`, or a switch per formula such as `{"AlF₆": False}` |
| `axis_labels` | `True` | the a, b and c on the cell's edges |
| `atom_labels` | `False` | each site's label beside its atom |
| `outline` | `False` | inks the silhouettes, which the GUI does not |
| `depth_cue` | `False` | fades each surface toward the background with its depth, as the GUI's toggle does; needs an opaque `background` |
| `ambient_occlusion` | `False` | darkens each atom and stick by the share of ambient light its neighbours keep from it, so a crevice reads as deep, as the GUI's toggle does; darkest in the middle of a block of cells, where an atom can come out as dark as the dimmed images outside; tens of times slower than the plain figure (0.36-2.51 s against 0.01-0.15 s at 1000 px on 21 inorganic phases, one cell each), so it is off by default; refused with `.svg`, `.pov` and `.glb` |
| `planar_rings` | `False` | `True` fills each flat ring of five or six bonded atoms in grey, as the GUI's "fill planar rings" does; a `"#rrggbb"` fills them in that colour |
| `faces` | none | atom sets to fill, each a mask from `rietx.viz.select` or `rietx.viz.figure3d.cut`'s `plane`, `sphere` or `component`, or a `(mask, "#rrggbb")` pair |
| `style` | `"light"` | `"dark"` draws the cell, the letters and carbon in the colours of a dark page |
| `background` | `"auto"` | the ground: `"auto"` is `style`'s own, else `"white"`, `"black"`, `"#rrggbb"`, three channels from 0 to 1, or `None` for transparent |
| `title` | `None` | your words above the structure, inside `size` |
| `bond_tolerance` | 1.15 | the bond threshold, as a multiple of the sum of the two atoms' radii |
| `max_atoms` | 400 | the most atoms the cell may draw, its face copies included |

A stick's radius is 0.08 Å in ball mode.
In ellipsoid mode it is half the smallest drawn semi-axis, from 0.02 Å to 0.08 Å, and the 0.02 Å floor does not scale with `stick`.
For paracetamol at 100 K (COD 2104364) that radius is 0.072 Å, and `stick=0.5` draws 0.036 Å.
Up to `stick=1` a stick stays inside every ellipsoid it ends in, and above it a stick may show through the side of a small ellipsoid.

Given both `style` and `background`, the ground is `background`'s and the colours are `style`'s, so `style="dark", background=None` is a transparent picture for a dark slide.
A dark `background` alone takes the dark colours too.

A title is drawn in the same strokes as the a, b and c, and a long one breaks at its spaces.
They hold ASCII, °, Å, and digits, + and − as subscripts and superscripts, so `title="Na₂Ca₃Al₂F₁₄ at 250 °C"` works and a Greek letter raises.

A name in `hidden` the phase does not have raises and lists the species it has.
The other half of each bond to a hidden atom stays, as a stub.
One site is left out by a mask instead ([Drawing part of the structure](#drawing-part-of-the-structure)).
`hidden` does not take a site label, and its error says to use `keep(g, ~select(g, label=...))`.

`cell=False` fits the view to the atoms alone.
A 22 Å sphere cut from HKUST-1's 26 Å cell draws at 8.5 px/Å with the frame and at 16.4 px/Å without it, at `size=400`.

`depth_cue=True` blends each surface toward the background, from none half-way back through the drawn atoms to 0.7 of the way at the rearmost.
The ramp follows the view as it turns.
On a transparent background there is no colour to blend toward, so the call raises.

`planar_rings=True` fills a ring only where it is flat.
A ring is a cycle of five or six drawn bonds whose atoms lie within 0.1 Å of their mean plane.
Benzene and pyridine rings on disk sit within 0.025 Å, and cyclohexane chairs at 0.226 Å or more.
The test is geometric and says nothing about aromaticity, which a CIF without bond orders cannot tell.
A ring that a cell edge cuts closes only in a block, so draw `build(structure, extent=((0, 2), (0, 2), (0, 2)), max_atoms=2000)`.
An atom with more than four drawn bonds joins no ring, which keeps the search fast on close-packed metals and leaves out a chelate ring through its metal.
`faces=[mask]` fills the atoms a mask selects.
A set within 0.1 Å of one plane is drawn as the convex polygon around it, and any other set as its convex hull.
An atom the picture does not draw is left out of the face, and the report's `warnings` says how many were.

A phase that states a cell and no atoms, as `rietx.schemas.structure.lebail_scaffold` builds, is drawn as its bare cell.
The figure's `report.note` says so.

From a structure, the cell is drawn whole or the call raises.
`max_atoms` bounds the cell's own atoms with their copies on its faces, and a cell past it raises and names its count.
HKUST-1's cell holds 648, so it needs `max_atoms=648` or more.
The bonded neighbours and polyhedron vertices drawn outside the cell do not count against the cap.

For a site's colour or radius, edit the dict `rietx.gui.structure3d.build` returns and pass the dict in place of the structure.
On a background darker than mid-grey, and in the GUI's dark theme, carbon is drawn `#666666` in place of its `#383838`.
That reads at 3.18:1 against the GUI's dark `#151515`, where `#383838` read at 1.56:1.
A light background keeps `#383838`, and a site given a colour of its own keeps that colour.
`build` trims the cell to its own `max_atoms` instead of raising, because that default serves the GUI's viewer.
The dict's `cut` counts what the trim left out, and so does the figure's report.
A dict says what was built, so `probability`, `bond_tolerance` and `max_atoms` are refused beside one.
A site's `color` is `#rrggbb`, `"white"` or `"black"`.
`render_structure` raises on any other spelling, because the scene would draw it grey without a message.

On an Apple M4 in October 2026, a render of the NAC cell took 35-41 ms at 1000 px and 89-117 ms at 3000 px.

### How bonds and polyhedra are chosen

The GUI's viewer and `render_structure` choose bonds and polyhedra by one rule.

A centre is a metal, or a non-metal bonded to a more electronegative one, as P
is in PO₄. A ligand is any other non-metal except hydrogen. A non-metal bonded
to a metal and to one more electronegative atom is a ligand too, as the C of a
cyanide or a carbonyl is. The ligands are searched out to three times the
nearest one's distance. An atom bonded to one of the centre's own ligands, and
lying behind it, is part of that ligand and is left out, as a cyanide's N is.
The shell ends at the largest jump in the sorted distances. It is drawn only
when that jump is at least 1.15 times, every ligand is a corner, and the centre
is inside. On 21 test phases, from spinel to gypsum, this draws the picture a
chemist would, and Prussian blue's C-bonded iron draws FeC₆. It does not cover
three cases:

- An intermetallic has no anions, so it draws no polyhedra.
- A split site draws none. That is a shell holding two partly occupied ligands
  closer to each other than to the centre.
- A split pair can still get a stick. Two non-metals closer than 0.7 times
  their radius sum are read as one atom over two positions: no stick joins
  them, and neither makes the other a cation. With a metal in the pair, the
  bound is 0.5, since uranyl's U=O sits at 0.67. Two partly occupied non-metals
  further apart lose their stick when they sit closer to each other than to an
  atom both are bonded to, as a disordered nitrate's O do round Na. A pair that
  meets no test keeps its stick, as Prussian blue's C and a vacancy's water O
  do, and Ag β-alumina's Ag and O4 do at 0.6 to 0.7 of their radius sum. A
  file's disorder groups settle those, where it has them.

### Vector output

A `path` ending `.svg` writes the same picture as vector shapes.
Each atom is an ellipse, each stick an outline, each polyhedron face a polygon at the viewer's translucency, and the letters are text.
Every element carries a class naming its kind and its site (`atom Ca1`, `stick Ca1`, `cell`, and `face` with the polyhedron's formula), so a CSS rule such as `.Ca1` or a search by class finds every element of one site.
User units are the PNG's pixels, so `.atoms` and `.letters` hold for both files, and `dpi=` sets the printed size.
The returned figure's `.image` and `.report` are the PNG's either way.

The shapes are sorted back to front rather than depth-tested.
A stick is one shape unless something passes between its ends or `depth_cue=True` fades it along its length, and then it is cut into pieces.
A bond passing behind an atom is hidden where it passes, a line of the cell frame running through an atom is hidden inside it, and a face starts where it leaves the atoms at its corners.
Two large ellipsoids that overlap are each drawn whole, the nearer centre in front.
Shading and the depth cue are gradients within each shape.
The letters are set in the reader's own sans-serif font, and the PNG's are drawn strokes, so letters are where the two files differ most.

### Limits

There is no PDF writer.
`rsvg-convert -f pdf -o figure.pdf figure.svg` turns the SVG into a PDF that keeps the shapes and gradients as vectors and embeds the letters' font.
Perspective and cast shadows are not drawn either; a ray tracer draws shadows from the scene `render_structure` writes for it. Ambient occlusion is drawn in the PNG only (`ambient_occlusion=True`): the SVG has no per-pixel darkening, and a scene file leaves it to the ray tracer, which draws it only when asked: `RIETX_RADIOSITY` in the `.pov`, Blender's ambient occlusion for the `.glb`.
The function follows the GUI's viewer, and the viewer is still changing, so its look and its keywords are {ref}`provisional <provisional-by-declaration>`.
For a picture in another program's style, `Structure.to_cif` writes each phase with its anisotropic displacement loop, which VESTA and Jmol both read.

### A scene for a ray tracer

`path="figure.pov"` writes a POV-Ray 3.7 scene and `path="figure.glb"` a glTF 2.0 binary, in place of the PNG.
Both carry the figure's atoms, sticks, rings, polyhedra, cell, letters, camera and key light, so the file opens framed as the picture is.
The returned figure is the same `StructureFigure`, and its `path` names the file written.
`outline=`, `depth_cue=`, `ambient_occlusion=`, `supersample=`, `title=` and `dpi=` set how the picture is drawn, which a scene does not carry, so either scene suffix refuses them away from their defaults.
A scene with nothing in it, every species hidden and `cell=False`, is refused too: as a `.glb` it would not be valid glTF.

<!-- api-doc: no-exec — it takes the reader's own structure and writes two scene files into the working directory -->

```python
from rietx.viz import render_structure

fig = render_structure(structure, mode="ellipsoid", path="nac.pov")
render_structure(structure, mode="ellipsoid", path="nac.glb")
```

The POV-Ray scene is drawn at the figure's size, which its second line gives:

```sh
povray +W1000 +H963 +A nac.pov
```

Add `+UA` for a transparent background.
The light, the finish and `RIETX_RADIOSITY`, POV-Ray's global illumination, are `#declare` lines at the top of the file, so turning global illumination on is one edit.
The atoms are in Cartesian ångström and drawn through `RIETX_VIEW`, the figure's rotation followed by a mirror.
POV-Ray's frame is left-handed and rietx's is right-handed, and without the mirror the picture would show the mirror image of a chiral structure.

Blender reads the `.glb` through File > Import > glTF 2.0.
The import brings an orthographic camera with the figure's framing, one sun lamp pointed as the figure's light is, and a material for each colour.
Set the render engine to Cycles, make the imported camera the scene's camera, and set the output size to the figure's pixels.
One glTF unit is one ångström: glTF's unit is the metre, so the cell arrives a few metres wide, which changes nothing in an orthographic view.
glTF has no background, so the world colour in Blender is the background.
The key light's intensity is written in lux, `diffuse·π·683`, for Blender's default "Standard" import, which divides by 683 and gets the intended 0.6·π W/m².
A viewer that takes the lux at face value, such as three.js's `GLTFLoader`, the `Khronos` sample viewer or Blender's `Unitless` mode, draws the scene about 400 times too bright and mostly white.
The PNG's ambient term has no counterpart in the `.glb`, so the world colour stands in for it, and unlit sides are darker than in the PNG under Blender's default world.

The PNG shades its sRGB colours directly, as the GUI does, and a ray tracer shades in linear light.
POV-Ray is given the sRGB values and glTF their linear equivalents, so a line or a letter keeps the PNG's colour exactly and the shading of a lit surface differs.

## Legend, axis triad and scale bar

`render_structure` draws none of the three.
Their size, type and placement differ from figure to figure, so a drawing helper would fix a style each caller then works against.
The figure carries the data each needs instead:

- `palette` gives each site's colour, and `polyhedron_palette` each polyhedron's, for a legend;
- `to_px` maps a direction into the picture, for an axis triad;
- `pixels_per_angstrom` gives the scale, for a scale bar.

A direction in the picture is `fig.to_px(v) - fig.to_px([0, 0, 0])`.
A direction typed in by hand from `view=` is wrong for any view that is not down an axis.

The example below draws all three under a picture of YBa₂Cu₃O₇ (COD 9007744).
Each arm of the triad is 1 Å of its axis carried into pixels, so an axis tilted out of the page draws short.
An axis within about 17° of the line of sight is drawn as a dot when it points toward the viewer and as a cross when it points away.
The third row of `rotation` is the direction toward the viewer.

```{literalinclude} ../../../examples/structure_furniture.py
:language: python
:start-at: geometry = build
```

<!-- output of examples/structure_furniture.py -->
```text
wrote ybco_furniture.png: legend ['Y', 'Ba', 'Cu', 'O'], bar 202 px for 5 Å
```

## Drawing part of the structure

The dict `build` returns holds its bonds and polyhedra by index into its `atoms`.
Deleting an atom from it renumbers nothing, and the draw raises at the first later index.
`rietx.viz.keep` renumbers.
It takes the dict and a boolean mask over `atoms`, and returns a new dict with only the atoms the mask keeps.
A bond survives when both its ends do, and a polyhedron when its centre and every vertex do.
What it cut from a surviving atom is counted in the dict's `note` and added to its `cut`.
Four functions build a mask, and masks combine with `&`, `|` and `~`.
These examples are from `examples/structure_cut.py`, on the NAC cell:

```{literalinclude} ../../../examples/structure_cut.py
:language: python
:start-at: geometry = build(structure)
:end-before: a block of cells
```

<!-- output of examples/structure_cut.py -->
```text
built: 185 atoms, 255 bonds, 34 polyhedra
without F2: 113 atoms drawn; 26 polyhedra cut · 108 bonds cut
completed: 173 atoms drawn; note ''
(110) slab: 104 atoms kept
4 Å round atom 18: 15 atoms kept
corner-sharing piece of atom 18: 168 atoms
palette: {'Ca1': '#00c4b8', 'Al1': '#bc5c70', 'Na1': '#8040e0', 'F1': '#48d860', 'F2': '#48d860', 'F3': '#48d860', 'Al1 (recoloured)': '#ff0000'}
```

- `select(g, species=, element=, label=, site=, boundary=)` picks the atoms of the named sites. `F1` and `F2` share the species `F1-`, so a label or a site index tells them apart. `boundary=True` keeps only the images outside the cell, and `False` only those inside. A name the phase lacks raises and lists what it has.
- `plane(g, hkl, distance, width=None, inverse=False, units="d")` keeps the origin side of the plane (hkl) at `distance` d-spacings, so `distance=1` is the first plane beyond the origin. `units="angstrom"` reads Å along the plane's normal. `width` keeps the slab from `distance` to `distance + width` instead, and `inverse=True` keeps what the plane would have cut.
- `sphere(g, centre, radius)` keeps the atoms within `radius` Å of an atom index or a Cartesian point.
- `component(g, atom, via="bonds")` keeps the connected piece holding `atom`. `via="corners"`, `"edges"` or `"faces"` joins polyhedra sharing at least one, two or three vertices. `"edges"` and `"faces"` start from a polyhedron's centre, since the polyhedra round a shared vertex need not touch each other. Use them where bonds reach everything: by bonds every atom of NAC's cell is one piece.
- `recolour(g, mask, colour)` returns a dict in which the masked atoms, and the polyhedra centred on them, are in a new colour. The rest of the site keeps its own.
- `keep(g, mask, complete=True)` first adds back the far ends of the bonds cut from a kept atom, and the vertices of the polyhedra whose centre is kept, as VESTA's boundary search does. `complete="polyhedra"` adds back the vertices alone, so a window of whole polyhedra has nothing hanging off its edge, and `complete="bonds"` the far ends alone. On a window of YBa₂Cu₃O₇ holding 44 atoms, `complete=True` adds 80 and `complete="polyhedra"` adds 30. It completes only within the atoms `build` produced: the extent it was asked for and the images its bonds and polyhedra reach. The default is `complete=False`.
- `periodicity(g, mask)` says in how many lattice directions the masked atoms repeat, from 0 to 3. A molecule is 0, a chain 1, a layer 2 and a framework 3 (Larsen et al. 2019). It needs the image a piece reaches to be drawn, so it reads a mask of a motif and its bonded neighbours, as `component` returns one.

A bond's `j` is an image of its far end and not always the atom at that end, so `keep` and `component` find the far end by image.
`sites` is untouched by `keep`, so `atoms[k]["site"]` keeps its meaning.
None of the functions modifies its input.

`render_structure(ref.structure)` draws the live model.
To change the chemistry a figure shows, edit a `model_copy(deep=True)` of it: an edit in place changes the next fit, and no history node records it.
A cut changes only the picture.

### A block of cells

`build(structure, extent=((0, 2), (0, 2), (0, 1)))` draws a block of whole cells as a half-open box in cell units.
`extent=None` is the one cell.
The cell is built once and the block is that result translated, so the cost grows with the atoms drawn.
Each atom is drawn once, and the atoms on the block's lower faces are drawn again on the opposite faces, as the cell's own rule does.
Every bond of a drawn atom is kept, and every polyhedron whose centre is drawn is kept whole.
A block that draws more than `max_atoms` raises, and the GUI's 400 is that default, so pass a larger one.
`note` gives the atom count and the build time.

Every atom carries `image`, `[orbit index, [n1, n2, n3]]`: which atom of the cell it is, and the whole cells it has been moved by.
It tells two images of one atom from two atoms, and `periodicity` reads it.
`n_cell` is how many of the first `atoms` are the block's own atoms and their face copies, the only atoms a polyhedron is centred on.
`corners` and `edges` frame the block.

```{literalinclude} ../../../examples/structure_cut.py
:language: python
:start-at: a block of cells
```

<!-- output of examples/structure_cut.py -->
```text
2x2x1 block: 599 atoms, 919 bonds, 128 polyhedra
atom 0 is [0, [0, 0, 0]], atom 351 is [11, [2, 1, 0]]
periodicity: framework 3, one octahedron 0
```

## What the figure reports

An image costs a model reading it about width × height / 750 tokens: 213 at 400 px and 1333 at 1000 px, so give a picture that a model reads its own `size=`.
`StructureFigure.report` holds the numbers a look would give, so a program can judge a picture without looking at it.
There is no quality score: the report is evidence, and the judgement is the reader's.

| Field | Holds |
|---|---|
| `hidden` | the share of the atoms inside the cell covered over more than 80 % by an atom or a bond in front |
| `hidden_atoms` | those atoms, by their index in the dict's `atoms`, which is the `index` each entry of the figure's `atoms` carries |
| `stacked` | the part of `hidden` behind an atom of the same site, within a quarter of the hidden atom's drawn radius |
| `dangling_bonds` | the bond halves whose far atom is not drawn |
| `label_overlaps` | the pairs of strings whose boxes intersect |
| `label_atom_overlaps` | the pairs of a string and an atom that meet |
| `label_bond_overlaps` | the pairs of a string and a bond that meet |
| `empty` | the share of the picture's pixels with nothing drawn |
| `cut` | what the figure lost before it was drawn |
| `note` | the dict's own note, the same losses in words |
| `warnings` | sentences about the drawing |

`hidden` is read from a 256 px pass that records which atom or bond is in front at each pixel, so a stick that hides an atom counts and a translucent face does not.
An atom smaller than one sample at that size is left out of the count, and a warning says how many were.
A view down a symmetry or lattice direction stacks a site's copies by construction, and the one in front draws what the ones behind hold, so `hidden - stacked` is what the view occludes.
One cell down a cell axis reads:

| Structure | View | `hidden` | `stacked` |
|---|---|---|---|
| HKUST-1 | a | 0.53 | 0.53 |
| ZSM-5 | b | 0.52 | 0.50 |
| YBa₂Cu₃O₇ | b | 1.00 | 1.00 |

NAC's opening view hides 0.18 and stacks none of it.

`dangling_bonds` counts the stubs a `hidden=` species leaves on its neighbours, and the bonds of a cell `build` trimmed, where the far atom was left out of the dict.
HKUST-1 trimmed to 400 atoms has 96.
A mask on `element=` through `keep` removes the species with its bonds whole.
On NAC it is 0 for the cell, for a block of cells and after a `keep`, since `keep` drops a bond it cuts and counts it in `cut`.
It is 158 with `boundary=False`, which leaves out the images at the cell faces that the bonds there reach.

A string's box is its width and the font's height.
An atom is the ellipse it projects to, and a site label is not counted against its own atom.
A bond is its drawn halves, widened by the stick radius.
All three label counts include a, b and c.
`atom_labels=True` tries eight places around each atom, up and to the right first.
Each label takes the first place clear of atoms, bonds and the labels placed before it, or else the place that meets fewest.
On a paracetamol molecule at 800 px the three counts read 0, 0 and 0 with balls, and 0, 0 and 1 with ellipsoids.
The one left is C9's label, since each place around C9 meets one of its four bonds.
With every label up and to the right, the counts read 1, 2 and 15, and 0, 3 and 14.

`cut` has five counts.
Its `atoms` is the cell's atoms that `build`'s atom cap left out, 248 on HKUST-1.
Its `neighbours` is the bonded neighbours outside the cell that the cap left out, and `segments` the bond segments past the bond cap of 4000.
Its `bonds` and `polyhedra` are what `keep` dropped from an atom it kept, summed over successive cuts, and `polyhedra` also counts the polyhedra the atom cap left out.
One warning says when a cap trimmed the cell, and another when an ellipsoid is drawn flat because its tensor is not positive definite.

### The automatic view

`view="auto"` tries every primitive direction `[u, v, w]` with indices up to 2, and the opening view, each with your `up=` and `turn=`.
It ranks them by `hidden`, then `empty`, then by smaller indices and fewer minus signs, so the search is deterministic.
It never draws a view that hides more than the opening view does.
`StructureFigure.candidates` holds the best five as dictionaries of `view`, `hidden` and `empty`, the first being the picture drawn, so the second choice is a lookup.
Pass a candidate's `view` back with the same `up=` and `turn=`, since the search applied both.
Its numbers are the search's, from atoms and bonds alone at 256 px, and can differ slightly from the report's `empty`, which reads the image.
The ranking reads `hidden` with stacking included, so `auto` prefers an oblique view to an axis projection that stacks every site behind itself.
`turn=` works on what stays hidden.

### The recipe

`StructureFigure.recipe` is the call that draws the picture again.
`render_structure(structure, **fig.recipe)` with the same first argument, a structure or a dict, gives `image` bit for bit, through JSON.
It holds every other argument as passed except `path`, with `view` the rotation drawn and `up` and `turn` folded into it.
`phase`, `probability` and `bond_tolerance` are among them, because they choose and build the geometry from a structure.
The first argument is yours to keep, and a geometry of 5000 atoms is megabytes of JSON, so save it with `json.dump`.
To look small and keep large, draw at `size=400` while working and once at the size to keep: `render_structure(geometry, **{**fig.recipe, "size": 1000})`.

```{literalinclude} ../../../examples/structure_figure.py
:language: python
:start-at: what the figure says about itself
```

<!-- output of examples/structure_figure.py -->
```text
opening view: 18% of atoms hidden, 0 bonds dangling, 70% of the frame empty
auto view: 7% hidden, chose [0, 1, 2], then [[1, 2, 0], [2, 0, 1]]
redrawn from the recipe with a long side of 1000 px, same view: True
```

On an Apple M4 in October 2026, at `size=400`, the report's 256 px pass added 0.65-0.76 ms to a render of the NAC cell, and `view="auto"` took 90-107 ms against a render of 27-34 ms.
At 3143 atoms the search took 530-548 ms against a render of 175-209 ms.
