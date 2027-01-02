"""Regenerate the skill's API index, ``docs/skill/rietx/references/api.md``.

    .venv/bin/python docs/skill/make_api_index.py
    .venv/bin/rietx skill --install . --copy      # then re-sync the committed copies

The index is **generated and committed**, the way the manual's figures are
(``docs/docs/make_figures.py``): committed so that it ships in the wheel and
in the two committed copies with no build step, generated so that no signature
in it was typed by hand.  WP-1304's brief for this file is the document three
"explore the library" runs (114 calls) wrote from source during the 2026-08
campaign — entry points *with signatures*, the model objects *with their
constructors*, the four answer types and their fields — one of which asserted
that everything public is re-exported from the top level, which was false, and
three later runs paid for it.  The campaign's own errors were signature errors
(``Refinement(pattern=…)``, ``Stage(free=…)``, a positional count), which a list
of names cannot prevent and a rendered signature can.

**What is data here, and what is derived.**  The *selection* — which names, in
which section, under what one-line rule — is the ``SECTIONS`` table below, and
is the only authored thing.  Everything after a name is read from the installed
package: a callable's parameters, annotations and defaults from
``inspect.signature``, a pydantic model's fields from ``model_fields``, a
dataclass's from ``dataclasses.fields``, and the first line of each docstring.
So a rename fails ``tests/test_skill.py`` (the name no longer resolves), a
changed default or a new keyword changes the rendered file (the test compares
bytes and says to regenerate), and nothing can be quoted from memory.

**`api.md` is the everyday index, and a technique gets one of its own.**
A session that is about to call rietx loads this file, so every name in it is
a cost that session pays whether or not it will ever make the call.  A
technique most fits never use — magnetic refinement is the first — therefore
renders to `api-<technique>.md` beside this file rather than into it, and is
loaded only by a session doing that technique.  `tests/test_skill.py`'s
coverage gate reads the union of `api*.md`, so a verb's door is signed
wherever its own sessions are routed; the glob means the PR that creates a
technique index has no list to remember to edit.  This is about the reader's
context rather than the byte cap, and the authored heuristics for the same
technique live in `references/<technique>.md` under the shape rule (root
CLAUDE.md § skill), which is an authored file and not a generated one.

**A task shape the body already routes gets one too, and `api.md` is split by
shape, never by size.**  `api-io.md` holds the readers and writers for another
program's file (TOPAS, FullProf, GSAS, GSAS-II, a PowderLine recipe): a session
reaches them only with such a file in front of it, and the body's routing table
named that situation before the file existed.  It took `api.md` from 39 789 to
33 292 B (WP-1920, issue #808).  The cap history in `tests/skill_caps.py` had
run out of raises.  `api-series.md` is the second cut (WP-2008, 2026-12-23): the
calls that take several patterns, as a chain or as one joint fit, with the types
a chain returns, which §9b's row routes.  It took `api.md` from 38 966 to
34 408 B.  An alphabetical or per-module split was measured and declined: no
session knows which half or module holds a name it has not met, so it loads
them all.  **Where a name lands** is decided once, by whoever adds it to
``SECTIONS`` or to a ``TECHNIQUES`` entry (the coverage gate in
`tests/test_skill.py` refuses a verb placed nowhere, and another refuses one
placed twice); a new keyword or field lands in whichever file already holds
its name, with no decision at all.  A technique's own classes go to its index
beside its verbs, and a reader of another program's file goes to `api-io.md`
whatever technique it serves.  The first pull request that documents a
technique creates its index.  **A merge conflict in an `api*.md` is never
resolved by hand**: merge ``SECTIONS`` and ``TECHNIQUES``, then run the two
commands above.

**Rendering is deliberately its own.**  ``str(inspect.signature(f))`` quotes
every annotation under ``from __future__ import annotations`` and pydantic's
evaluated annotations print differently across Python versions
(``typing.Optional[X]`` against ``X | None``), while the pinning test runs on
3.11-3.14.  ``_ann`` normalises both to the source spelling, ``X | None``.
"""

from __future__ import annotations

import dataclasses
import enum
import inspect
import math
import re
import sys
import types
import typing
from pathlib import Path
from typing import Annotated, Literal, Union, get_args, get_origin

HERE = Path(__file__).resolve().parent
TARGET = HERE / "rietx" / "references" / "api.md"

#: (section title, one paragraph of rule or orientation, dotted names).  The
#: paragraph is the authored part; every name is rendered from the package.
SECTIONS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "Reading data",
        "Readers and constructors. `rx.read_pattern` opens every format "
        "`rx.capabilities()` lists and takes the file's esd column when it has "
        "one; a wavelength comes from the instrument preset or the file, never "
        "from memory (§1). **A file extension does not name a format here**: "
        "dispatch is on content, and a declined `.raw` names the six vendors "
        "who write one and picks none, so read the refusal rather than the "
        "suffix (Measured: WP-1407). **Handed another program's file** — a "
        "TOPAS `.inp`, a FullProf `.pcr`, a GSAS `.EXP` or `.prm`, a GSAS-II "
        "`.gpx` or `.instprm`, a PowderLine recipe — or writing one for it: "
        "the readers and writers are in `api-io.md`.",
        ("rx.read_pattern", "rx.read_pdcif",
         "rx.Structure.from_cif",
         "rx.Structure.from_standard",
         "rx.Instrument.bragg_brentano", "rx.Instrument.debye_scherrer",
         "rx.estimate_mu_r", "rx.auto_background", "rx.diagnose",
         "rx.load_instrument_profile", "rx.save_instrument_profile",
         "rx.capabilities", "rx.help_for"),
    ),
    (
        "Model objects",
        "Every refinable quantity is a `rx.Parameter` (`value`, `vary`, "
        "bounds), addressed by a dot-path such as `phases.0.cell.a` or "
        "`instrument.profile.w`; `rx.help_for(path)` says what any of them is. "
        "Each class below is its own constructor — the fields are the keyword "
        "arguments, a field with no default is required.",
        ("rx.Parameter", "rx.Structure", "rx.Phase", "rx.Atom", "rx.Cell",
         "rx.AnisoU", "rx.PreferredOrientation", "rx.StephensStrain",
         "rx.Instrument", "rx.Source", "rx.NeutronSource", "rx.Geometry",
         "rx.ProfileTCHZ", "rx.BackgroundChebyshev", "rx.BackgroundPSpline",
         "rx.BackgroundFixedPlusChebyshev", "rx.BackgroundManual", "rx.Dispersion",
         "rx.PatternData"),
    ),
    (
        "Refinement",
        "`rx.Refinement` is stateful, `rx.refine` one-shot. "
        "Plans are named in `rx.PLAN_INFO` or built as "
        "a `rx.RefinementPlan` of `rx.Stage`s; `ref.parameters()` lists every "
        "entry, and each editing verb "
        "commits a history node. **`fit(data)` refines the rows whose "
        "`vary` is `True`** and refuses when none is: "
        "`ref.use_preset`, `ref.set_vary`; `False` fixes a row in every fit "
        "(§8.25). `plan=` lets a plan choose (§7 `HOLD_BLOCKED_PLAN`). Before "
        "any fit, `ref.evaluate(data)`, `ref.reflection_table(data)` and "
        "`ref.background(data)` only read the model; "
        "a stage takes `max_iter` ≥ 1.",
        ("rx.Refinement", "rx.Refinement.fit", "rx.Refinement.report",
         "rx.Refinement.summary", "rx.Refinement.suggest",
         "rx.Refinement.predict", "rx.Refinement.evaluate",
         "rx.Refinement.reflection_table", "rx.Refinement.background",
         "rx.Refinement.run_stage",
         "rx.Refinement.parameters", "rx.Refinement.set_vary",
         "rx.Refinement.use_preset",
         "rx.Refinement.set_values", "rx.Refinement.tie",
         "rx.Refinement.tie_equal", "rx.Refinement.untie",
         "rx.Refinement.add_variable", "rx.Refinement.remove_variable",
         "rx.Refinement.hold", "rx.Refinement.unhold",
         "rx.Refinement.edit",
         "rx.refine", "rx.RefinementPlan", "rx.Stage", "rx.PLAN_INFO",
         "rx.ParameterRow"),
    ),
    (
        "Results",
        "None nests inside another. An `rx.IndexingResult` "
        "carries no `cell` key by design: `best_or_none()` is the only way to "
        "one cell, and it returns `None` more often than not (§6). "
        "`RefinedParameter.at_bound` is three-valued — test `is True`. "
        "`rx.geometry_table` is `result.geometry`'s table for any "
        "coordinates, with no fit.",
        ("rx.RefinementResult", "rx.StageResult", "rx.Statistics",
         "rx.RefinedParameter", "rx.Diagnostic", "rx.geometry_table",
         "rx.IndexingResult", "rx.IndexingResult.best_or_none",
         "rx.IndexingResult.evidence", "rx.SuggestionResult",
         "rx.CandidateGroup"),
    ),
    (
        "Fit report",
        "`ref.report()` or `rx.build_report` gives the three-layer "
        "`rx.FitReport` §5 reads. `compare_rivals` and `predict_then_verify` "
        "are the two experiments §4 step 13 and §4b call for, and "
        "`compare_freed` prices a parameter you freed (§4).",
        ("rx.build_report", "rx.FitReport", "rx.report.compare_rivals",
         "rx.report.predict_then_verify", "rx.report.compare_freed",
         "rx.report.FreedComparison", "rx.report.FreedParameter"),
    ),
    (
        "History, projects",
        "The history verbs work the DAG every fit commits to "
        "(§9); a `Project` owns a `.rex` directory; a `CancelToken` cancels "
        "cooperatively, between residual evaluations. Several patterns, as a "
        "chain or in one joint fit (§9b), are in `api-series.md`.",
        ("rx.Refinement.checkout",
         "rx.Refinement.branch", "rx.Refinement.merge",
         "rx.Refinement.cherry_pick", "rx.replay", "rx.Project",
         "rx.Project.create", "rx.Project.open", "rx.Project.save",
         "rx.CancelToken"),
    ),
    (
        "Peaks and indexing",
        "Peaks, then a cell, then the extinction symbol — the closed loop of "
        "§7b-7f, each step returning a ranked list and never a singleton. "
        "`rx.fit_peaks` leaves that loop: it fits the positions *you* name, for "
        "a width analysis or a d-spacing, with no cell in the question.",
        ("rx.pick_peaks", "rx.fit_peaks", "rx.index_pattern",
         "rx.determine_extinction_symbol"),
    ),
    (
        "Export and plots",
        "Files and figures. Every `plot_*` takes `path`, `style`, `title`, `figsize`, "
        "`font_size`, `dpi` and `annotate=False` (no text about the result); one of a "
        "single panel takes `ax=`. `rx.format_su` renders a value with its esd as "
        "`1.2345(12)`; `plot_for_vlm` is the montage §5 allows as a check on a "
        "conclusion already reached from numbers. A file for another program "
        "is written by `api-io.md`'s writers. A picture of the structure is `rx.viz.render_structure`, and of a "
        "pattern before any model `rx.viz.plot_pattern`, both in "
        "`api-figure.md`.",
        ("rx.write_refinement_cif", "rx.write_qpa_table",
         "rx.write_reflection_table", "rx.reflection_table",
         "rx.format_su",
         "rx.viz.plot_result", "rx.viz.plot_for_vlm",
         "rietx.viz.html.write_html"),
    ),
)

#: A technique's own index, ``api-<name>.md``: its title, the load
#: condition the body's routing row names, and its sections, as above.
TECHNIQUES: dict[str, tuple[str, str, tuple[tuple[str, str, tuple[str, ...]], ...]]] = {
    "series": (
        "The series index",
        "Load it when you have several patterns to fit together: a ramp or a "
        "sweep as a chain, several patterns in one joint fit, or an equation "
        "fitted to one parameter's trajectory across a chain. How to run and "
        "read them is `references/series.md` (§9b).",
        (
            (
                "Several patterns",
                "`rx.refine_sequential` chains N patterns by warm start and "
                "returns a `rx.SeriesResult`, one `rx.SeriesEntry` a pattern; "
                "`rx.refine_joint` stacks them into one joint residual and "
                "returns a `rx.RefinementResult`. `rx.SequentialRefinement` "
                "and `rx.JointRefinement` are the same two, stateful.",
                ("rx.refine_sequential", "rx.SequentialRefinement",
                 "rx.SeriesResult", "rx.SeriesResult.trajectory",
                 "rx.SeriesResult.to_table", "rx.SeriesResult.write_csv",
                 "rx.SeriesResult.summary", "rx.SeriesEntry",
                 "rx.refine_joint", "rx.JointRefinement",
                 "rx.JointRefinement.report"),
            ),
            (
                "An equation fitted to a trajectory",
                "`rx.fit_trajectory(series, path, expression, variables)` fits "
                "`expression` to the values of `path` along a `SeriesResult`, "
                "weighted by their esds. The answer is a `TrajectoryFit`: each "
                "variable with its esd, and the points it left out, with the "
                "reason, in `skipped`.",
                ("rx.fit_trajectory", "rx.TrajectoryFit",
                 "rx.TrajectoryVariable", "rx.TrajectorySkip"),
            ),
        ),
    ),
    "batch": (
        "The batch index",
        "Load it when you hold many results fitted as separate jobs and want "
        "their diagnostics read as one table rather than one fit at a time.",
        (
            (
                "Diagnostics over a batch",
                "`rx.diagnostics_summary(results)` counts a batch's "
                "diagnostics: each code's count of results fired on, the "
                "warning rows a result carries per purpose, and the codes "
                "ranked by their share of the warnings. Every level is taken "
                "from the view `summary()` prints, so `deliverable=` and "
                "`levels=` mean what they mean there. A code that fires on "
                "most of a batch is a statement about the model or plan the "
                "batch shares (`references/batch.md`, 9c.18).",
                ("rx.diagnostics_summary", "rx.DiagnosticsSummary",
                 "rietx.report.batch.CodeTally", "rietx.report.batch.ParetoRow"),
            ),
        ),
    ),
    "tof": (
        "The time-of-flight index",
        "Load it when the pattern is a neutron time-of-flight bank: a flight "
        "time on `pattern.tof`, a GSAS `.iparm`/`.prm` or a GSAS-II `.instprm` "
        "`Type: PNT` calibration beside it. Its heuristics and codes are "
        "`references/tof.md`.",
        (
            (
                "The bank",
                "`rx.read_pattern` puts a declared flight time on `pattern.tof` "
                "in µs. The calibration is never in the data file: "
                "`rx.read_gsas_tof_iparm` returns one frozen `Instrument` per "
                "bank and `rx.read_gsas2_instprm` one from a `Type: PNT` file "
                "(both readers are in `api-io.md`), and "
                "`rx.Instrument.tof_neutron_bank` builds one by hand. "
                "`Refinement.fit` refines one bank like a scan; the result "
                "carries `tof`, not `two_theta`, and `result.axis` says which. "
                "Several banks are one joint fit, `rx.refine_joint` in "
                "`api-series.md`.",
                ("rx.Instrument.tof_neutron_bank", "rx.TOFSource",
                 "rx.ProfileTOF", "rx.IncidentSpectrum"),
            ),
        ),
    ),
    "figure": (
        "The figure index",
        "Load it when you want a picture of a structure: a refined model to "
        "look at, a figure for a report, or a view down a zone axis; or a "
        "pattern drawn before any model exists, or a fit drawn while it runs.",
        (
            (
                "Drawing a structure",
                "`rx.viz.render_structure(ref.structure)` draws one phase as the "
                "GUI's structure viewer draws it, with no browser: an RGBA array "
                "in `.image`, a PNG when `path=` is given, with `path=\"x.svg\"` "
                "the same picture as vector shapes classed by site (Measured: "
                "WP-1536, within 2.3 levels of 255 of the `supersample=4` PNG on "
                "21 phases), and with "
                "`path=\"fig.pov\"` or `\"fig.glb\"` the scene for POV-Ray or "
                "Blender, with the figure's camera and light (Hypothesis: WP-1537, "
                "checked by projecting the written camera onto the PNG; not yet "
                "rendered in either program). Look at the picture "
                "you drew. `view=` takes `\"a\"`, `\"b\"`, `\"c\"`, `[u, v, "
                "w]`, `{\"hkl\": (h, k, l)}`, `\"auto\"` or a rotation; `.rotation` is the "
                "view drawn, and passing it back redraws the same picture. "
                "`.atoms` and `.letters` give pixel positions for labels you add "
                "yourself. `fig.to_px(points)` carries Cartesian Å into the "
                "image's pixels, so a legend from `.palette`, an axis triad and a "
                "scale bar from `.pixels_per_angstrom` are drawn in matplotlib as "
                "`examples/structure_furniture.py` draws them; a polyhedron's "
                "swatch takes `.polyhedron_palette[formula]`. `pad=0` crops the "
                "picture to its ink with every map kept; never cut `.image` "
                "yourself (Measured: WP-1468, YBa₂Cu₃O₇ at 1000 px 3 px of "
                "margin against 35-53). For a site's colour (`#rrggbb`, `white` or `black`; "
                "anything else raises) or radius, edit the dict "
                "`rietx.gui.structure3d.build` returns and pass that. "
                "Another program's picture: `Structure.to_cif` writes the "
                "anisotropic loop, and VESTA or JmolData draws it (Hypothesis: "
                "WP-1470, from each program's manual; neither was run).",
                ("rx.viz.render_structure", "rietx.viz.figure3d.StructureFigure"),
            ),
            (
                "Figure report",
                "`fig.report` holds the numbers a look would give, so read it "
                "first. `hidden` is the share of atoms covered over 80 % by one "
                "in front, and `hidden_atoms` names them. `dangling_bonds` "
                "counts bond halves that end in mid-air, a trimmed cell's "
                "included. `label_overlaps` "
                "counts pairs of letters that collide. `label_atom_overlaps` "
                "and `label_bond_overlaps` count letters lying on an atom or a "
                "bond. `empty` is the share of "
                "the frame with nothing drawn. `cut` counts what `keep` and "
                "`build`'s atom cap dropped, `atoms` the cell's images the cap "
                "left out, and `warnings` says when the cap trimmed the cell, "
                "a tensor was drawn flat, or `mode=\"ellipsoid\"` drew sites "
                "as spheres, counted. A CIF read with the default `aniso=False` "
                "has none anisotropic and its reader says "
                "`CIF_ANISO_COLLAPSED`; pass `aniso=True` (Measured: #1056, "
                "COD 2104364 paracetamol, 0 of 20 sites, 11 with `aniso=True`, "
                "the nine hydrogens staying spheres). A cell past `max_atoms` (400) "
                "raises from a structure, so pass the count it names "
                "(Measured: #665, HKUST-1 648). "
                "There is no quality score, so the judgement is yours. Iterate "
                "at `size=400` and render the final size once. A look costs "
                "about width × height / 750 tokens, 213 at 400 px and 1333 at "
                "1000 px, and a turn besides (Hypothesis: WP-1503, the usual "
                "image-token rule; WP-1504 logged each look's size but priced none). "
                "`stacked` is the part of `hidden` behind a copy of the same "
                "site, which a view down an axis does by construction; "
                "`hidden - stacked` is what the view occludes. Keep a view the "
                "task named. When `hidden - stacked` is high, draw "
                "`view=\"auto\"` or take another of "
                "`.candidates` with the same `up=` and `turn=`, then add "
                "`turn=` for what stays hidden (Measured: WP-1533, HKUST-1 "
                "down a 0.53 hidden and 0.53 stacked, YBa₂Cu₃O₇ down b 1.00 "
                "and 1.00). A bond dangles when "
                "`boundary=False` leaves out the images it reaches, or when "
                "`hidden=` takes the atom at its far end; `keep` "
                "counts what it cuts in `cut` instead (Measured: WP-1503, NAC "
                "cell 158 dangling with `boundary=False`, 0 after a `keep`). "
                "`outline=True` for print. `depth_cue=True` fades the far "
                "side toward an opaque background and raises on `None` "
                "(Measured: WP-1548, viewer parity 0.81 levels). "
                "`planar_rings=True` fills five- and six-rings within 0.1 Å "
                "of a plane, never a claim of aromaticity, and needs a block "
                "to close a ring a cell edge cuts (Measured: WP-1548, flat "
                "rings ≤ 0.025 Å, chairs ≥ 0.226 Å, paracetamol 0 rings in "
                "one cell, 16 in 2×2×2). `ambient_occlusion=True` darkens "
                "each atom and stick by the ambient light its neighbours "
                "block, as the GUI's toggle does, and most in the middle of "
                "a block, where an atom can look like a dimmed one outside "
                "the cell. `.svg`, `.pov` and `.glb` refuse it. It takes "
                "2-16 s at 3000 px against 0.05-0.31 s without (Measured: WP-1538, 21 phases), so "
                "iterate without it. `faces=[mask]` fills the masked "
                "atoms, its `warnings` naming any not drawn (Hypothesis: "
                "WP-1548). `cell=False` drops the frame and "
                "its a, b, c, and the view then fits the atoms; never clear "
                "`g[\"edges\"]` by hand (Measured: WP-1533, a 22 Å sphere of "
                "HKUST-1 8.5 px/Å framed, 16.4 bare). `stick=0.5` halves the "
                "sticks, which ellipsoids at 100 K need; never patch "
                "`scene.STICK_OF_SEMI_AXIS`, which `.recipe` cannot replay. "
                "`.recipe` is the call that draws the "
                "picture again, given the same first argument: "
                "`render_structure(g, **fig.recipe)`. Save the geometry "
                "yourself with `json.dump`, since 5000 atoms is megabytes. The "
                "search runs about a hundred id passes "
                "(Measured: WP-1940, NAC cell 90-107 ms and 3143 atoms "
                "530-548 ms, against renders of 27-34 ms and 175-209 ms).",
                ("rietx.viz.figure3d.FigureReport",),
            ),
            (
                "Selecting part of a structure",
                "A site is left out, or a slab or a motif kept, by a mask over "
                "the dict's `atoms`: `g = build(structure)`, then "
                "`rx.viz.keep(g, ~rx.viz.select(g, label=\"F2\"))`. `hidden=` "
                "takes species and elements, never a site label, and leaves "
                "each neighbour's half of a bond as a stub; a mask on "
                "`element=` takes the bonds whole (Measured: WP-1529, calcite "
                "112 stubs under `hidden=(\"Ca\",)`, 0 after a `keep`). A "
                "polyhedron centre outside the cell is drawn only while its "
                "site's polyhedra are hidden, as in VESTA. Never delete "
                "from `atoms` by hand: bonds and polyhedra hold atoms by index, "
                "and `keep` is the one place that renumbers. Masks combine with "
                "`&`, `|` and `~`. `keep(..., complete=True)` brings back the "
                "far ends of cut bonds and the vertices of cut polyhedra, from "
                "the atoms `build` made; `complete=\"polyhedra\"` brings back "
                "the vertices alone, so nothing hangs off a window's edge. "
                "Its `note` counts what a cut lost. "
                "`component(via=\"edges\")` where bonds reach everything. "
                "`build(structure, extent=((0, 2), (0, 2), (0, 1)), "
                "max_atoms=2000)` draws a block of cells, raising past "
                "`max_atoms`; each atom's `image` says which atom of the cell it "
                "is, and `periodicity(g, mask)` reads 0 to 3 for a motif "
                "(Measured: WP-1502, NAC 3x3x3 in 44-62 ms). On a dark "
                "`background` C draws #666666, 3.18:1 against #151515, and a "
                "light one keeps #383838; a `recolour` stays yours (Measured: "
                "WP-1468).",
                ("rx.viz.keep", "rx.viz.select", "rx.viz.plane", "rx.viz.sphere",
                 "rx.viz.component", "rx.viz.periodicity", "rx.viz.recolour"),
            ),
            (
                "Plotting a pattern",
                "`data.plot()` on a `PatternData` just read draws it in the "
                "result panel's style, keywords shared with `result.plot()`. "
                "It shows the file, not a fit: judge a fit from the result's "
                "figure and its numbers. `title=` names either figure; the "
                "default draws none.",
                ("rx.viz.plot_pattern",),
            ),
            (
                "Drawing a fit while it runs",
                "To draw a fit live, ask the stream for a preview. "
                "`EventStream(callback=cb, preview=True)`, passed as `events=`, "
                "hands `cb` each accepted `eval` with a `preview` key beside "
                "`data`: `two_theta` (`tof` on a bank), `y_calc` and `values` "
                "(each moving path's value). Magnetic moment components are not "
                "in `values` (#1626). A joint fit raises; in Le Bail mode the "
                "curve steps at a stage's end. (Measured: WP-1949, it costs "
                "0.02 ms an accepted `eval`; `predict()` on a fresh grid took "
                "548 ms. The last preview lies within 4.4e-6 of `predict()` in "
                "Rietveld mode, 5e-20 in Pawley, 2.6e-4 in Le Bail.)",
                ("rietx.history.EventStream",),
            ),
        ),
    ),
    "io": (
        "The other programs' files index",
        "Load it when another program's file is in front of you — a TOPAS "
        "`.inp`, a FullProf `.pcr`, a GSAS `.EXP` or `.prm`, a GSAS-II `.gpx` "
        "or `.instprm`, a PowderLine recipe — or when you are to write one "
        "for that program. A pattern file is `rx.read_pattern`'s, in `api.md`.",
        (
            (
                "Recipes and instrument files",
                "**Handed another program's input "
                "file** — a "
                "PowderLine `GSASII_Rietveld` recipe — read it with `rx.read_recipe` "
                "rather than parsing it yourself: it returns the model, the instrument "
                "and a plan together, and a unit it could not carry says so as a "
                "`RECIPE_*` diagnostic. `rx.write_recipe_tables` is "
                "the return leg of `rx.read_recipe` — a finished refinement as "
                "PowderLine's four tables, for a pipeline that dispatched the job here. "
                "`rx.read_gsas_prm` reads a GSAS-I `.prm` instrument-parameter file "
                "(one constant-wavelength bank, profile type 3, `profile_set=` "
                "choosing among several; time-of-flight is refused by name: a "
                "time-of-flight `.iparm` is `rx.read_gsas_tof_iparm`'s, one frozen "
                "`Instrument` per bank, and a GSAS-II `Type: PNT` file reads the same "
                "way. One bank refines through `Refinement.fit`; a joint fit over "
                "several refuses them by name, and `api-tof.md` is the bank's index). A "
                "Kα1/Kα2 doublet there comes back as two "
                "emission lines, the second weighted by the file's own `KRATIO`, so "
                "do not add a Kα2 line yourself after reading one "
                "(Measured: WP-1118). `rx.write_gsas_prm` is its inverse, and the one "
                "writer here whose payload is *not* the refine flags: an "
                "instrument-parameter file is a calibration, so it goes out frozen. It "
                "refuses a non-zero `zero_shift` — `ICONS`' `ZERO` has no established "
                "unit here and a guess is wrong by 100× — so zero it and let the "
                "receiving program refine it. "
                "`rx.read_gsas2_instprm`/`rx.write_gsas2_instprm` are that pair one "
                "program over, for GSAS-II's text calibration: `PXC` and `PNC` banks, "
                "and a **negative** width "
                "coefficient refused rather than clamped, which 2 of the 4 "
                "constant-wavelength files in GSAS-II's own tutorial corpus trip "
                "(Measured: WP-1118). A TOPAS `.inp` stating its profile as "
                "`TCHZ_Peak_Type(…)` reads with `topas.to_instrument(model, "
                "instrument)` on `rx.read_topas_inp`'s model, the radius `Rs`, the "
                "`la`/`lo` lines and `LP_Factor` included, so do not translate the letters by hand: the six values "
                "map by position, the fourth (Z/cos²θ) folds into U and W, and the "
                "TOPAS formula's X and Y are this package's Y and X "
                "(Measured: WP-1455, the six values against TOPAS 6's own output; WP-2326, the radius against its peak shifts, the second value of `Radius(rp, rs)`). "
                "A FullProf `.pcr` with `Npr` 7 reads the same way through "
                "`fullprof.to_instrument`, its X and Y already swapped; the "
                "widths are instrument plus sample, so a size refined from there "
                "is not a crystallite size. `gsas2.to_instrument` reads a GSAS-II "
                "`.gpx` histogram's, and there the sample's widths stay on the "
                "phase. `fullprof.to_joint_refinement` builds a "
                "multi-pattern (`NPATT`) file for `rx.refine_joint`.",
                ("rx.read_recipe", "rx.write_recipe_tables",
                 "rx.read_gsas_prm", "rx.write_gsas_prm", "rx.read_gsas_tof_iparm",
                 "rx.read_gsas2_instprm", "rx.write_gsas2_instprm",
                 "rietx.io.projects.topas.to_instrument",
                 "rietx.io.projects.fullprof.to_instrument",
                 "rietx.io.projects.gsas2.to_instrument",
                 "rietx.io.projects.fullprof.to_joint_refinement"),
            ),
            (
                "Other programs' projects",
                "**Handed another program's whole refinement** — a "
                "TOPAS `.inp`, a FullProf `.pcr`, a GSAS `.EXP` — call "
                "`rx.read_project_model`, which "
                "dispatches on content and returns what the file stated plus a "
                "`.to_structure()` carrying the file's **own refine flags**, the half "
                "nobody can rebuild from a CIF plus a pattern (Measured: WP-1118 — six "
                "agents handed a hand-transcribed series all named the transcription as "
                "the hardest part of the work). **A parametric TOPAS input often "
                "raises** `TopasInpError` (a `ValueError`) at the first construct it "
                "cannot place, and lists nothing past it, so port it from the text: "
                "expand `#list`, `#define`, `macro` and `for xdds` (TOPAS writes the "
                "expansion to `TOPAS.LOG`), translate each line with the table in the "
                "manual's Coming from TOPAS page (https://rietx.org/docs/stable/"
                "switching/topas.html), check `preview_equations` against the input's "
                "stated cells, and compare a refined cell in ppm with both esds beside it, never Rwp alone "
                "(Measured: WP-2101, three Durham tutorial inputs). "
                "Read `.format.reports_at` to know which "
                "call takes your `diagnostics=` list: a `.pcr` reports at `to_structure`, "
                "a `.inp`, `.EXP` and `.gpx` at both. A GSAS `.EXP` carries the whole "
                "experiment rather than one phase, so read the wavelengths, excluded "
                "regions and refined profile terms off `model.stated` — a `Structure` "
                "cannot hold them. **A blank field there "
                "is not a zero**: `ka2_ratio` is `None` where the file states no "
                "Ka2/Ka1 ratio, and the 0.5 one field earlier is the polarization — "
                "both are conventionally 0.5 (Measured: WP-1118). A GSAS-II `.gpx` reads through the same door and "
                "carries two things the older formats cannot: the constraints, and the "
                "`vary_list` naming every variable the run refined. It is a **pickle**, so "
                "the reader resolves an allow-list and refuses any other global by name "
                "without reading the file (Measured: WP-1118). "
                "`to_structure` refuses a phase with no sites and keeps a negative "
                "`Uiso`, both of which real projects contain. **Two codes, two goodness-of-fit "
                "conventions**: a `.gpx`’s `gof` is the square root of reduced χ² and a "
                "`.EXP`’s `reduced_chi2` is not a root at all, so comparing your fit with "
                "either file’s figure means knowing which one it quoted (Measured: "
                "WP-1118). "
                "**All four formats write back**: `rx.write_topas_inp`, "
                "`rx.write_fullprof_pcr` and `rx.write_gsas_exp` are each format's "
                "`to_structure` inverse, a file "
                "whose refine flags reproduce the `Structure`'s `vary` exactly and "
                "whose space group is `get_spacegroup(...).xhm()`, never the phase's "
                "stored spelling. FullProf's grammar has no origin/axis suffix at all, so "
                "`write_fullprof_pcr` refuses a phase whose resolved setting a bare "
                "symbol cannot reach — most often origin choice 1 (Measured: WP-1118). "
                "A `.EXP` is the one written by **column**, so it reports what narrowed "
                "to fit a field and which merged refine flags it freed; pass "
                "`diagnostics=[]` for both (a `Biso` always narrows, the file storing "
                "`Uiso`). GSAS-II has no project file to write, so it takes the pair it "
                "imports: `rx.write_gsas2_phase_cif` for the phases and "
                "`rx.write_gsas2_instprm` for the machine. That CIF states the setting "
                "in its operations, because GSAS-II reads a bare `F d -3 m` as origin choice 2 "
                "where gemmi reads choice 1 (Measured: WP-1118).",
                ("rx.read_project_model", "rx.identify_project_format",
                 "rx.read_topas_inp", "rx.write_topas_inp",
                 "rx.read_fullprof_pcr", "rx.write_fullprof_pcr",
                 "rx.read_gsas_exp", "rx.write_gsas_exp", "rx.read_gsas2_gpx",
                 "rx.write_gsas2_phase_cif"),
            ),
        ),
    ),
    "magnetic": (
        "The magnetic structure index",
        "Load it when you are about to determine a magnetic structure: a "
        "converged neutron fit leaves intensity unexplained and you want the "
        "candidate models ranked rather than one stated by hand.",
        (
            (
                "Determining a magnetic structure",
                "`rx.solve_magnetic(ref, data, sites=[...], ion=...)` takes a "
                "converged **neutron** fit and proposes a propagation vector, "
                "candidate models per k, one trial refinement per class the "
                "powder cannot separate, and a ranked list with a stated "
                "criterion: ΔBIC against a nuclear reference, which charges "
                "each extra amplitude, and never Rwp, since more "
                "amplitudes always fit better. Classes inside the tie width "
                "abstain together rather than name a winner, listed fewest "
                "moment parameters first, and a class with no "
                "supported moment cannot win. A non-neutron pattern, and a "
                "`plan=` that fits no moment in some class, are refused by "
                "name; everything else, \"nothing to solve\" included, is "
                "reported. Read `MagneticSolution.verdict` before `.best`, and "
                "`references/magnetic.md` for what each reading must not be "
                "taken to mean. Provisional: the criterion may still move.",
                ("rx.solve_magnetic", "rx.MagneticSolution", "rx.MagneticTrial",
                 "rx.MomentMinimum", "rx.MomentRow", "rx.RivalDifference",
                 "rx.ReflectionDifference"),
            ),
            (
                "Displacive mode amplitudes",
                "`mode_amplitudes(parent, child, (P, p))` from "
                "`rietx.crystallography.representation.distortion` decomposes a "
                "distorted child `Phase` (r_parent = P·r_child + p) into its "
                "parent's irreps, in Å: AMPLIMODES's unit, Σ mult·|ε|² = 1 over "
                "the child's primitive cell, in the unstrained reference metric "
                "Pᵀ·G_parent·P: by default (`reference=\"parent\"`) the parent "
                "phase's stated cell, AMPLIMODES's reference; `\"average\"` "
                "takes the parent-symmetric part of the child's cell, for a "
                "parent with no measured cell. Trap: A_τ matches AMPLIMODES only "
                "under the stated parent cell; a guessed parent cell rescales "
                "every A_τ, and the printed strain "
                "(`ModeDecomposition.reference_strain`, per parent axis) shows "
                "by how much. Every irrep the child admits is returned, "
                "secondary and Γ-point ones included, with the uniform "
                "translation removed, so Σ A_τ² is the field's squared norm and "
                "Σ `n_modes` its free coordinates. `irrep` is this package's "
                "small-irrep label: compare a published table on "
                "`isotropy_group`. `distortion_basis` returns the modes alone, "
                "per irrep. To **refine** on them, `displacive_statement(parent, "
                "child, (P, p))`, or `(parent, candidate=c)` for a "
                "`distortion_candidates` entry (seeded in its driving irrep), "
                "returns the child with its cell through `Phase.parent_cell` "
                "(strains held; a parent stated by an operator list keeps the "
                "child's own cell) and `Phase.distortion_modes`: "
                "one absolute amplitude per mode (Å, "
                "`phases.*.distortion_modes.modes.*.amplitude`), its atoms' "
                "coordinates derived as base + Σ A·v, freed by "
                "`mccusker_structural`'s coordinates stage. A child at its parent "
                "is seeded (`DISTORTION_SEED`), since the gradient there is "
                "exactly zero; the driving mode's sign is a domain label. Apply "
                "its `biso_ties` with `Refinement.tie`. Provisional: the record "
                "and the reported A_τ may still move.",
                ("rietx.crystallography.representation.distortion.mode_amplitudes",
                 "rietx.crystallography.representation.distortion.ModeDecomposition",
                 "rietx.crystallography.representation.distortion.ModeAmplitude",
                 "rietx.crystallography.representation.distortion.distortion_basis",
                 "rietx.crystallography.representation.distortion.displacive_statement",
                 "rietx.crystallography.representation.distortion.DisplaciveStatement"),
            ),
            (
                "What a fit on mode amplitudes reports",
                "A fit of a phase carrying `Phase.distortion_modes` returns "
                "`RefinementResult.distortion_totals`: one `DistortionTotal` per "
                "irrep block (every mode of one irrep, k and isotropy group), "
                "with A_τ in Å, its esd from the block's covariance (linearised; "
                "undefined at A_τ = 0, Rice-biased below about 2 esd) and "
                "Hotelling's T² with m and no p, beside the Γ1 strain between "
                "the refined parent cell and the record's fixed reference "
                "(`reference_strain`, per parent axis, with esds): A_τ is never "
                "re-decomposed against the refined cell. "
                "`ref.distortion_block_tests(data, hold=None, "
                "detectability_bar=None, detectability_probe=None)` refits with each named block, or set of "
                "blocks, held at 0 and returns ΔBIC at N/f², Λ and its p, both χ² "
                "and, with a bar and your probe amplitude, A_det; a restricted fit below the full one "
                "restarts the full fit and is recorded. Numbers only, no verdict; "
                "readings in `references/magnetic.md`.",
                ("rietx.schemas.results.DistortionTotal",
                 "rietx.report.DistortionBlockTests",
                 "rietx.report.DistortionBlockTest",
                 "rietx.report.block_comparison",
                 "rietx.report.detectability_amplitude"),
            ),
            (
                "Displacive candidates of a parent",
                "`distortion_candidates(parent, k, sites=None)` from "
                "`rietx.crystallography.magnetic.isotropy` lists every child a "
                "displacement at `k` can give: one per (irrep, direction) of "
                "`candidates(kind=\"displacive\")` over the named sites (all "
                "by default), the child `Phase` in a standard setting with "
                "(P, p), and its `distortion_basis`, every irrep the child "
                "admits, in Å. `driving` is the candidate's own irrep, "
                "`rest` the others. The k fence (2k in the reciprocal "
                "lattice) is `candidates`'. A candidate whose child the probe "
                "refuses still comes back, with `child` `None` and `refusal` "
                "set (its `code`, `message` and each draw's operation count): "
                "`DISTORTION_CHILD_LARGER` (the atoms cannot realise the "
                "group), `_SMALLER` (a tolerance miss) or `_UNIDENTIFIED`.",
                ("rietx.crystallography.magnetic.isotropy.distortion_candidates",
                 "rietx.crystallography.magnetic.isotropy.DistortionCandidate"),
            ),
            (
                "The cell of a child, through its parent's",
                "A child phase with `parent_cell` set (`rx.ParentCell`: the "
                "parent's `space_group`, the parent → child `transform`, the "
                "parent's `cell`, one `strain` per Γ strain the child's group "
                "allows) refines the parent's cell under the parent's "
                "constraints, and its own a, b, c, α, β, γ are derived and "
                "locked: G′ = Pᵀ·(G_parent + 2·L·E·L)·P, E the dimensionless "
                "Green–Lagrange strain in the parent's axes. "
                "`magnetic_supercell` states a child this way wherever its "
                "group names no tabulated type in the child's axes (a C-centred "
                "type in a primitive doubled cell, refused before), and for "
                "every child with `parent_cell=True`; `False` keeps the old "
                "refusal. `phases.*.cell.*` frees the parent's edges, never a "
                "strain (`phases.0.cell.*` reaches only the locked six): free "
                "`phases.*.parent_cell.strain.*` by name, and seed it off zero "
                "first with `set_values`, or seed the modes, since zero is a "
                "stationary point while the child's atoms and moments keep "
                "the parent's symmetry (a distortion gives the strain a small "
                "gradient there). The sign of a strain the "
                "parent's symmetry reverses is a domain; the sign of one it "
                "does not (a tetragonal strain of a cubic parent) is physical.",
                ("rietx.crystallography.magnetic.supercell.magnetic_supercell",
                 "rx.ParentCell"),
            ),
            (
                "A moment with the magnetic widths held and free",
                "A plan that refines a moment with every magnetic width held, "
                "then frees a width (`plan=\"magnetic_width\"`), returns "
                "`RefinementResult.magnetic_width_rungs`: one "
                "`MagneticWidthRungs` per moment (tied moments share one), both "
                "stages' |m| and esds, Δ|m|, the widths and any other path free "
                "since the held stage and not in it. "
                "Numbers only, no verdict; `None` if no stage fitted the "
                "moment with every width held.",
                ("rx.MagneticWidthRungs",),
            ),
        ),
    ),
    "fourier": (
        "The Fourier map index",
        "Load it when a converged Rietveld fit leaves misfit you suspect is "
        "an atom missing from or misplaced in the model, and you want to see "
        "where the data put the density.",
        (
            (
                "Observed and difference Fourier maps",
                "`rx.fourier_maps(ref, phase)` takes a refinement whose last "
                "fit was Rietveld and returns the observed and difference "
                "maps of one phase with the model's structure-factor phases. Peaks are "
                "listed highest first and holes deepest first, each with its "
                "`height`, its `significance` (height over the map's rms) and its "
                "nearest model atom; `print(maps)` shows the first few. A Le Bail or Pawley fit, an unfitted refinement "
                "and a fit with several phases and no `phase` all raise. A "
                "difference peak is a place to look, never evidence for the "
                "fit that made the map: refit with an atom there and judge "
                "that fit. Provisional: the fields may still change.",
                ("rx.fourier_maps", "rx.FourierMaps", "rx.FourierMap",
                 "rx.MapPeak"),
            ),
        ),
    ),
}

#: Fields a technique owns, kept out of ``api.md``'s field lists.  A field
#: renders automatically wherever its model does, so a technique's field on an
#: everyday type (``rx.Phase``) would land in the everyday index by the back
#: door that the technique-index rule above closes for its verbs.  Each one
#: belongs in the technique's own ``api-<technique>.md``; rigid bodies get that
#: index from the first pull request that documents them (WP-1920's rule;
#: WP-1812 plans it), and until then their fields are deferred here exactly as
#: ``tests/api_surface_deferred.txt`` defers them from the manual (WP-1805: no
#: raised cap).  ``tests/test_skill.py`` holds every name here to a real field.
TECHNIQUE_FIELDS: dict[str, frozenset[str]] = {
    "rx.Phase": frozenset({"rigid_bodies", "distortion_modes", "parent_cell"}),
    "rx.RefinementResult": frozenset({"distortion_totals", "magnetic_width_rungs"}),
    "rx.ParameterRow": frozenset({"body"}),
}

#: Union members a technique owns, elided from a field's rendered annotation
#: for the same reason: ``Phase.restraints`` is an everyday field, but the
#: tether, anti-bump, planarity and torsion kinds are the rigid-body track's,
#: and their verbs get their own index in WP-1812 (WP-1809, WP-1815: no raised
#: cap).  The manual documents them in the restraints guide.
TECHNIQUE_MEMBERS: frozenset[str] = frozenset({"TetherRestraint", "AntiBumpRestraint",
                                               "PlanarityRestraint",
                                               "TorsionRestraint"})

HEADER = """# The API index

Load it when you are about to call rietx and want the name, the signature or
the constructor rather than a guess.

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md). Generated by `docs/skill/make_api_index.py` from the
installed package — every signature, field and default below is rendered, not
typed, and a test fails when this file is older than the code. Do not edit it;
edit the generator's selection.*

**There is one integration surface and it is the Python API.** A caller runs a
verb, reads the typed answer, and dumps it with `model_dump(mode="json")` when a
file is wanted. A failure **raises**: there is no envelope and no error code.

Everything in `rx.` is `import rietx as rx`; `rx.report` and `rx.viz` are
submodules the package imports for you. `inspect.signature(obj)` or `help(obj)`
gives any call's full docstring; `A -> B` is a return annotation; a
`rx.Parameter(…)` default names the parameter's starting value and whether it
is free.
"""


def _resolve(dotted: str):
    """`rx.X.y` through the top-level package; `rietx.a.b.c` through the
    longest importable module prefix, so a submodule the package does not
    import for you (``rietx.viz.html``) is reachable by its full name."""
    import importlib

    import rietx as rx

    parts = dotted.split(".")
    obj, rest = rx, parts[1:]
    if parts[0] == "rietx":
        for n in range(len(parts), 0, -1):
            try:
                obj = importlib.import_module(".".join(parts[:n]))
            except ModuleNotFoundError:
                continue
            rest = parts[n:]
            break
    for step in rest:
        try:
            obj = getattr(obj, step)
        except AttributeError as exc:
            raise SystemExit(f"{dotted}: {step!r} does not exist — fix SECTIONS") from exc
    return obj


def _ann(t) -> str:
    """The source spelling of an annotation, the same on every Python."""
    if t is inspect.Parameter.empty:
        return ""
    if isinstance(t, str):
        return t.strip("'\"")
    if t is None or t is type(None):
        return "None"
    origin, args = get_origin(t), get_args(t)
    if origin is Union or origin is types.UnionType:
        return " | ".join(_ann(a) for a in args)
    if origin is Literal:
        return "Literal[" + ", ".join(repr(a) for a in args) + "]"
    if origin is Annotated:
        return _ann(args[0])
    if origin is not None:
        name = getattr(origin, "__name__", str(origin))
        return f"{name}[{', '.join(_ann(a) for a in args)}]" if args else name
    if isinstance(t, typing.TypeVar):
        return t.__name__
    if isinstance(t, typing.ForwardRef):
        return t.__forward_arg__
    if isinstance(t, type):
        return t.__name__
    return str(t).replace("typing.", "")


def _default(value) -> str:
    """A default's spelling: short, stable, and never an address."""
    from pydantic import BaseModel

    if isinstance(value, enum.Enum):
        return repr(value.value)
    if isinstance(value, BaseModel):
        if type(value).__name__ == "Parameter":
            bits = [repr(value.value)]
            if value.vary:
                bits.append("vary=True")
            if value.min is not None and math.isfinite(value.min):
                bits.append(f"min={value.min!r}")
            if value.max is not None and math.isfinite(value.max):
                bits.append(f"max={value.max!r}")
            return f"Parameter({', '.join(bits)})"
        return f"{type(value).__name__}(…)"
    if isinstance(value, Path):
        return f"Path({str(value)!r})"
    if isinstance(value, (list, tuple)):
        items = [_default(v) for v in value]
        open_, close = ("[", "]") if isinstance(value, list) else ("(", ")")
        if not items:
            return open_ + close
        if len(items) > 1 and len(set(items)) == 1:
            return f"{open_}{items[0]} × {len(items)}{close}"
        if len(items) > 6:
            items = items[:6] + ["…"]
        sep = ", " if len(items) > 1 or isinstance(value, list) else ","
        return open_ + sep.join(items) + close
    if isinstance(value, float) and not math.isfinite(value):
        return "inf" if value > 0 else "-inf" if value < 0 else "nan"
    text = repr(value)
    if " at 0x" in text or text.startswith("<"):
        return "…"
    return text


def _signature(obj, *, drop_self: bool) -> str:
    sig = inspect.signature(obj)
    params, seen_kw_only, pos_only_open = [], False, False
    for i, p in enumerate(sig.parameters.values()):
        if i == 0 and drop_self and p.name in ("self", "cls"):
            continue
        if p.kind is p.VAR_KEYWORD and p.name == "retired":
            continue  # takes a retired keyword only to name its replacement
        if p.kind is p.POSITIONAL_ONLY:
            pos_only_open = True
        elif pos_only_open:
            params.append("/")
            pos_only_open = False
        if p.kind is p.KEYWORD_ONLY and not seen_kw_only:
            params.append("*")
            seen_kw_only = True
        if p.kind is p.VAR_POSITIONAL:
            seen_kw_only = True
            text = f"*{p.name}"
        elif p.kind is p.VAR_KEYWORD:
            text = f"**{p.name}"
        else:
            text = p.name
        ann = _ann(p.annotation)
        if ann:
            text += f": {ann}"
        if p.default is not p.empty:
            text += f" = {_default(p.default)}" if ann else f"={_default(p.default)}"
        params.append(text)
    if pos_only_open:
        params.append("/")
    out = f"({', '.join(params)})"
    ret = _ann(sig.return_annotation)
    if ret and ret != "None":
        out += f" -> {ret}"
    return out


_RST_ROLE = re.compile(r":\w+:`~?([^`]+)`")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s")


def _doc_line(obj) -> str:
    """The first sentence of the object's *own* docstring.

    ``inspect.getdoc`` inherits, which would give every schema class its base
    class's line; a dataclass with no docstring carries an auto-generated
    signature, which is not documentation; and a first *line* can end
    mid-sentence, so the first paragraph is joined and cut at its first
    sentence.
    """
    doc = obj.__doc__ if inspect.isclass(obj) else inspect.getdoc(obj)
    if not doc:
        return ""
    paragraph = inspect.cleandoc(doc).split("\n\n", 1)[0]
    text = " ".join(paragraph.split())
    if inspect.isclass(obj) and text.startswith(obj.__name__ + "("):
        return ""
    text = _SENTENCE_END.split(text, 1)[0]
    text = _RST_ROLE.sub(lambda m: f"`{m.group(1)}`", text).replace("``", "`")
    if len(text) > 200:
        text = text[:199].rstrip() + "…"
    return text


def model_field_parts(cls, skip: frozenset[str] = frozenset()) -> list[tuple[str, str, str | None]]:
    """(name, annotation, default or None) per field: what `_model_fields`
    prints, and what the manual's API reference renders as attributes."""
    from pydantic_core import PydanticUndefined

    out = []
    # a factory a caller cannot reach (HumpComponent.position) prints as required
    required = set(getattr(cls, "_required_of_a_caller", ()))
    for name, info in cls.model_fields.items():
        if name in skip:
            continue
        ann = _ann(info.annotation)
        for member in TECHNIQUE_MEMBERS:
            ann = ann.replace(f" | {member}", "")
        if name in required:
            default = None
        elif info.default_factory is not None:
            default = _default(info.default_factory())
        elif info.default is not PydanticUndefined:
            default = _default(info.default)
        else:
            default = None
        out.append((name, ann, default))
    return out


def dataclass_field_parts(cls) -> list[tuple[str, str, str | None]]:
    """`model_field_parts` for a dataclass."""
    out = []
    for f in dataclasses.fields(cls):
        if f.name.startswith("_"):
            # private, as a pydantic private attribute is, which model_fields omits
            continue
        if f.default_factory is not dataclasses.MISSING:
            default = _default(f.default_factory())
        elif f.default is not dataclasses.MISSING:
            default = _default(f.default)
        else:
            default = None
        out.append((f.name, _ann(f.type), default))
    return out


def _field_spans(parts) -> list[str]:
    return [f"`{name}: {ann}" + (f" = {default}`" if default is not None else "`")
            for name, ann, default in parts]


def _model_fields(cls, skip: frozenset[str] = frozenset()) -> list[str]:
    return _field_spans(model_field_parts(cls, skip))


def _dataclass_fields(cls) -> list[str]:
    return _field_spans(dataclass_field_parts(cls))


def _entry(dotted: str, technique: str | None = None) -> str:
    from pydantic import BaseModel

    obj = _resolve(dotted)
    doc = _doc_line(obj)
    tail = f" — {doc}" if doc else ""
    if isinstance(obj, dict):
        keys = ", ".join(f"`{k}`" for k in obj)
        return f"- `{dotted}` — keys: {keys}"
    if inspect.isclass(obj) and issubclass(obj, BaseModel):
        skip = TECHNIQUE_FIELDS.get(dotted, frozenset()) if technique is None else frozenset()
        fields = ", ".join(_model_fields(obj, skip))
        return f"- `{dotted}`{tail}\n  Fields: {fields}"
    if inspect.isclass(obj) and dataclasses.is_dataclass(obj):
        fields = ", ".join(_dataclass_fields(obj))
        return f"- `{dotted}`{tail}\n  Fields: {fields}"
    if inspect.isclass(obj):
        return f"- `{dotted}{_signature(obj, drop_self=False)}`{tail}"
    if callable(obj):
        is_method = "." in dotted[3:] and inspect.isclass(_resolve(dotted.rsplit(".", 1)[0]))
        return f"- `{dotted}{_signature(obj, drop_self=is_method)}`{tail}"
    raise SystemExit(f"{dotted}: not a class, callable or dict — fix SECTIONS")


def _technique_header(title: str, load: str) -> str:
    return f"""# {title}

{load}

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md). Generated by `docs/skill/make_api_index.py` from the
installed package, like [`api.md`](api.md), and loaded only by a session doing
this; everything in `rx.` is `import rietx as rx`.*
"""


def render(technique: str | None = None) -> str:
    """``api.md``, or ``api-<technique>.md`` for a name in :data:`TECHNIQUES`."""
    if technique is None:
        parts, sections = [HEADER], SECTIONS
    else:
        title, load, sections = TECHNIQUES[technique]
        parts = [_technique_header(title, load)]
    for title, prose, names in sections:
        parts += [f"## {title}", "", prose, ""]
        parts += [_entry(n, technique) for n in names]
        parts.append("")
    text = "\n".join(parts)
    assert " at 0x" not in text and "PydanticUndefined" not in text, text
    return text


def targets() -> dict[Path, str]:
    """Every index this script writes, and what it renders into each."""
    out = {TARGET: render()}
    for name in TECHNIQUES:
        out[TARGET.with_name(f"api-{name}.md")] = render(name)
    return out


def main(argv: list[str]) -> int:
    stale = 0
    for path, text in targets().items():
        if "--check" in argv:
            current = path.read_text(encoding="utf-8") if path.exists() else ""
            if current != text:
                print(f"{path} is stale; run {Path(__file__).name}", file=sys.stderr)
                stale = 1
            continue
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {path} ({len(text.encode('utf-8'))} B)")
    return stale


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
