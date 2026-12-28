# Compatibility

This page states what 1.x promises: what a version string tells you, which parts move most, and how to build on a package that is still being reshaped.

It is for anything that outlives one interactive session, such as a stored result or a
pipeline pinned to a version.

## The preview position

1.x is a preview, and anything may change in any release: a name, a shape, a
threshold, an answer, a patch release included. The package is young and its
users are few and close to its development, so it trades stability for speed on
purpose. Holding every surface still would protect almost nothing and slow
everything. Three rules make it possible to build on the preview:

- Pin an exact version. `rietx==1.9.0` in a lock file is the stability promise.
  An upgrade is a decision, taken after reading what moved. What the preview
  does not offer is an upgrade that is safe unread.
- Any observable change moves a version string. Each data contract below carries
  one, and the rule, stated beside each constant in the source, is one sentence:
  any change a consumer could observe bumps the last component by one, and a
  note in the contract's history file says what changed. No safe/minor/breaking
  classification survives, and the only question left is whether you could have
  noticed.
- A change to what an existing value means is always a documented event, even
  when no shape changes. A field that keeps its name and type but answers a
  different question is the least visible break there is, so it is never silent.

The position expires by its own terms. It tightens when the first persistent
archive of `.rex` projects exists, which is a condition rather than a date.
From that point a format change destroys accumulated work instead of a test
fixture. The version strings, their bump records and the documented-surface
partition below are kept current, so tightening is a decision and not a
rebuild.

## The seven version strings

A moved version string means something you could observe changed, and a note
says what. Four contracts keep their bump history (what moved, in which change,
and why) in one file each, in the repository's
[`docs/contracts/`](https://github.com/yue-here/rietx/tree/main/docs/contracts)
directory: the schema, the report thresholds, the indexing thresholds and the
project format. A test fails when a contract's number moves without a note.
The other three histories are a few lines each and stay in the comment beside
the constant.
Promoting that record to a hosted page
is part of tightening the promise, when there are users to face it. The strings
are the seven contracts `capabilities()` reports ([API: everyday calls](api.md));
`Capabilities.report_thresholds_version` and
`Capabilities.indexing_thresholds_version` share a bullet below because they
answer the same kind of question:

- The data models (`Capabilities.schema_version`), the pydantic models everything
  else rides on: structure, pattern, instrument, plan, result, history node,
  project document. Version 0.12 is the first entry on that ladder to remove
  something rather than add. The JSON envelope and its request union went with
  the `agent` module in 1.3, and the answer types it wrapped are unchanged.
- The `.rex` project directory (`Capabilities.project_format_version`).
- The `.rxt` text document (`Capabilities.textdoc_format_version`), which is
  provisional for a different reason; see below.
- The streaming event ladder (`Capabilities.event_schema_version`). An event's
  `data` dict is declared open on both sides, so a new key in it is the contract
  working rather than a change to it. A new event kind bumps, and so did the run
  header line (version 3), which a reader validating every line as an event
  would refuse. Version 4 added the `solve_start`, `solve_step` and `solve_end`
  kinds, and a line's `v` is now checked against its kind: a kind is refused
  on a line claiming a version older than the one that introduced it, and a
  newer `v` with a known kind is read.
- The report gates and thresholds (`Capabilities.report_thresholds_version`) and
  the indexing gates (`Capabilities.indexing_thresholds_version`).
- The expression grammar (`Capabilities.expression_grammar_version`), the
  language a parametric equation is written in. A change to what an expression
  means, or to what it accepts, moves it ([Expressions](expressions.md)).

Two vocabularies carry no version string because they are open by design: the
diagnostic and guard codes. A new code may appear in any release, and an
existing code keeps its meaning. Branch on the codes you know, and pass through
the ones you do not.

## The Python surface

Every public name is documented, and none is frozen. The public call surface
(every function, class, method and field your code can reach) is derived from the
live package rather than hand-listed, so a new public name cannot slip past it.
It fails the build until its chapter documents it, it is deferred with the
chapter still to come, or it is excluded with a written reason. That partition
gates coverage and says nothing about stability. "Documented" means the manual
describes the name as it works in this release, and a documented name may still
change in the next one, with the release notes saying so.

Everything else is internal. Anything importable outside the derived surface is
internal and may change without notice. A chapter that spells an internal helper
fully qualified (`rietx.viz.compare.run` and `rietx.viz.html.write_html` are the
standing examples) is pointing you at something that works, and promoting
nothing.

(provisional-by-declaration)=

## Provisional by declaration

Even in a preview, some parts move more than others, and the ones expected
to move are declared rather than left to be inferred:

- The GUI's HTTP routes. The application itself is documented in
  [](../start/gui-quickstart.md), [](gui-guide.md), [](gui-menus.md),
  [](gui-workflows.md), [](gui-agent.md) and [](gui-power.md), and stopped
  being a beta feature when those landed; its wire surface did not. A route may
  be added, renamed or split in any release, and the route table in
  [](gui-power.md) describes the one this release serves. Two things about the
  wire are nevertheless promised below: the JSON dialect, and that
  the upload routes carry raw bytes. The `.rxt` document is the part of that
  surface that does carry a version, and it is the next entry.
- The `.rxt` text document. It is rendered in-session and never persisted, so
  nothing accumulates in it. If it ever becomes a saved
  file, its `Capabilities.textdoc_format_version` starts moving.
- A series saved by the GUI. It lives in the project's `series/` folder,
  and its document `series.json` carries its own `format_version`, starting at
  `"1"`, beside the project format, which it does not move. A build meeting a
  series of another major version opens the project, shows no series, and
  writes nothing over it. An older rietx, which knows no such folder, opens the
  project and ignores it. In Python, `refine_sequential` returns its result and
  writes one history tree per pattern, and the series itself is not a saved
  document.
- Indexing is provisional as a subsystem. It covers `pick_peaks`, `index_pattern`
  and `determine_extinction_symbol` ([API: indexing and export](api-indexing-export.md)),
  the answer types they return (`rietx.schemas.indexing`), and the helpers under
  `rietx.indexing` that the agent protocol's worked loop calls. The method is in
  [](../theory/indexing.md). They are the names in the package most likely to change: the engines, the gates
  and the figures of merit are still being measured against real data. 1.0.2 is
  what that looks like: `determine_extinction_symbol` stopped refuting an
  extinction class on a neighbouring peak's tail, so its answer moved in a patch
  release. Every such change is announced in the release notes, and the
  data contracts keep their own version strings
  (`Capabilities.indexing_thresholds_version`, and the engine and search-preset
  capability types), so a consumer that parses an answer sees a bump when the
  answer's shape or meaning moves.
- `rietx.viz.render_structure` ([API: series, time of flight and figures](api-techniques.md)). It draws what the GUI's
  structure viewer draws, so its look and its keywords move when the viewer's
  do.
- The run directory and the watcher's routes. Every fit writes a run directory,
  and `rietx watch` serves it over seven HTTP routes ([](../guides/watch.md)). Neither carries a version string, and the omission is a decision
  rather than an oversight. A run directory is a contract between two processes,
  which is the argument for versioning it. Against it: nothing negotiates over
  the layout yet, and a contract nothing has exercised is an untested guess, so
  a version string on it would promise more than has been checked. It gets one
  when the layout has survived a release. Until then a file may be added,
  renamed or dropped from a run, and a route may be added, renamed or split, in
  any release. What is stable in the meantime is the reader's side: a directory
  holding an `events.jsonl` is a run, a run that predates a field is read rather
  than refused, and an unknown key in one of the JSON sidecars is ignored.
- The stored form of a modulation vector is provisional: `Phase.modulation`'s types
  (`rietx.schemas.modulation`: `Modulation`, `ModulationVector`), documented in
  [Modulated phases](modulation.md). They serve a profile fit. How to store what is
  modulated is not decided, and adding it may change their shape.
- Magnetic structure *determination* is provisional as a subsystem.
  `solve_magnetic` and the answer it returns (`rietx.strategy.magnetic`:
  `MagneticSolution`, `MagneticTrial`, `MomentMinimum`, `MomentRow`; `rietx.strategy.left_out`:
  `RivalDifference`, `ReflectionDifference`) are listed in
  [API: other programs' files and magnetic structures](api-files-magnetic.md). The *chain* is settled (a propagation vector, candidate
  models per k, one trial refinement per powder-equivalence class, a ranked
  list with an abstention) and the criterion is not: it is a ΔBIC
  ordering at N/f² observations, a tie abstains, and the rungs still
  to come change what a trial refines (mode amplitudes) and add a branch this
  release abstains on (an incommensurate k). Expect the fields to grow and the
  ranking to be restated; the operator list, the moments and the magCIF a
  solution writes are the stable part and carry the promises their own
  chapters make.
- The Fourier maps of a fit are provisional, as the first exported part of
  structure solution (`rietx.solve`). `fourier_maps` and the answer it
  returns (`FourierMaps`, `FourierMap`, `MapPeak`) are listed in
  [](fourier-maps.md). The default grid was measured on one real dataset
  and the radius that merges a peak's symmetry copies on calculated patterns, and the structure viewer and
  the direct-space solver still to come read these fields, so expect them to
  grow.
- The satellite test and the moment along a series are provisional too, and
  are named here because their modules also hold stable types.
  `SatelliteEvidence` and the `SatelliteCandidate` rows it ranks
  (`FitReport.satellites`) answer from a fixed set of zone-boundary vectors.
  The generator still to come changes what is ranked and what a candidate
  carries. `MagneticTrajectory` and the `MagneticOnset` it carries were
  measured on a synthetic ramp and one two-pattern pair, and the rule that
  folds two chains' brackets has already changed once. The builder for a
  k ≠ 0 supercell, `magnetic_supercell`, and the P1 restatement of a magnetic
  phase or structure, `restate_phase_in_p1` and `restate_in_p1`, are not
  exported at the top level and may change in any release.
- Rigid bodies are provisional, and are named here because their types live in
  `rietx.schemas.structure` beside stable ones. `RigidBody`, `BodyOrigin`,
  the phase field that holds them, the parameter row's field that names a
  row's body, and the builders in
  `rietx.crystallography.bodies` were released in 1.7.0 as the first piece of a
  milestone that is still open. Torsions inside a body and
  `Refinement.check_rigid_bodies` joined them in 1.8.0. Riding hydrogens and a fragment library are still to come, and each
  may add fields or change what a body refines. A document that carries a body
  needs schema 0.45, and a build older than 1.8.0 refuses it, even for a body
  with no torsions.
- The foreign-refinement readers are provisional as a subsystem.
  `read_project_model`, `identify_project_format`, `read_topas_inp`,
  `read_fullprof_pcr`, `read_gsas_exp`, `read_gsas2_gpx`, their four writers and
  the per-format models they answer with (`rietx.io.projects`) are shown in
  [](../guides/foreign.md) and are expected to move: the registry over them has
  four formats and one more queued, each of which is evidence about the shape it
  should have. The third format is already why `ProjectFormat.reports_at`
  has a `"both"` value it did not have when it was released. A format's own model mirrors that format, so
  its fields move when the reader's coverage does. What a reader refuses is the
  stable part: a construct this package cannot represent raises naming the file,
  in this release and in the next.

## The data the package writes

Two facts about the wire are normative even where the routes above are not:

- Non-finite floats serialise as the strings `"Infinity"`, `"-Infinity"` and
  `"NaN"`, everywhere the package writes JSON. A parameter bound of ±inf
  survives a round-trip, and a consumer's JSON parser must expect the string
  form.
- The upload routes carry raw bytes rather than JSON. A pattern file's bytes are
  the contract: the file is stored byte for byte, and the reader that claimed it
  is recorded beside it, so no upload is wrapped, encoded or re-serialised.

## The name and the formats are separate promises

The brand tokens (the distribution name, the state directory, the server's own
short name) track the distribution, and would move together if the package were
ever renamed. The format tokens (the `.rex` suffix, the `rxt` header word, the
instrument-profile tag) name versioned contracts, and do not move because a
brand did. A future rename is therefore no format break. A project written
today opens under whatever the package is called when you open it.

## The kernel wheel has its own version

The compiled kernels ship as a second package, `rietx-kernels`, with its own
version ({ref}`the-compiled-kernels`). Its major version is the kernel
interface rietx calls, and rietx pins that major: `rietx-kernels>=1.5,<2`. A
new major is an interface break, and it arrives with a rietx release that moves
the pin. A new kernel is a minor release, and the rietx release that first calls
it raises the floor. 1.1 added the structure figure's two kernels, 1.3 the
dichotomy indexing engine's two, 1.4 the structure-solution engine's three, and
1.5 the structure figure's depth-cued one.

The move from `numba` to the wheel changed no number a fit returns. Up to
1.1.0 the Rust kernels matched the `numba` ones bit for bit on all five
platforms the wheel ships for. From 1.2.0, on x86-64, the kernels for
asymmetric peaks hold `exp` to 1.0 ulp, so a fit there can move within its
esds. Two other things you could observe did change. `numba` is no longer
installed with rietx. An install without the kernels now warns once per
process, where an install without `numba` ran the numpy path in silence.

## What a default promises

One principle decides defaults, and it explains why the same content can
default differently on two surfaces. A library primitive is cheap, and a
delivery surface is complete. `Refinement.fit` is called in loops (suites,
series, parameter sweeps), so anything that costs a multiple of the fit is
opt-in there (`stage_reports=True`). A surface read once per fit by a consumer
that was not watching carries the complete story by default instead: the GUI's
report route builds Layers 1-2 without being asked, and the JSON envelope did
the same until 1.3 retired it. A future addition lands under the same rule, on
whichever side its cost puts it.
