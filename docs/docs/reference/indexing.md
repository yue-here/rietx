# The indexing search and its result

This page gives `index_pattern`: what it takes and refuses, the three engines it runs, the presets and budgets that bound it, the `SearchSpecSpec` controls and a volume window from a formula, and the `IndexingResult` it returns, with each candidate's figures of merit, lattice symmetry, ambiguity partners, supercell checks, Pawley validation and confidence grade.

The peak list the search runs on, and the verdict on whether that list can be searched at all, are in [Peak lists for indexing](peaks.md).
What a consumer reads when it weighs the candidates itself, and how a candidate becomes a phase to refine, are in [Indexing evidence and the route to a phase](indexing-evidence.md).
The quadratic form the engines fit, the figures of merit and the lattice ambiguities are in [Indexing](../theory/indexing.md).

:::{admonition} Provisional
:class: warning
Indexing is still being measured against real data, so every name on this page may change in a 1.x release: `index_pattern`, the types in `rietx.schemas.indexing` and the helpers under `rietx.indexing`.
A change is announced in the release notes, and the data contracts a consumer parses do not move with it.
{ref}`provisional-by-declaration` gives the promise in full.
:::

## Running the search

<!-- api-doc: no-exec — a real search runs for up to two minutes -->
```python
import rietx as rx

data = rx.read_pattern("corundum.prn")
ins = rx.Instrument.bragg_brentano(radiation="CuKa")
peaks = rx.pick_peaks(data, ins)
result = rx.index_pattern(peaks, data=data, instrument=ins)
print(result)
```

| Argument | Default | Does |
|---|---|---|
| `peaks` | `None` | the `PeakList` to index; leave it out and pass `data` and `instrument` to have `pick_peaks` pick one |
| `data` | `None` | the pattern; passing it is what turns the Pawley validation on |
| `instrument` | `None` | needed with `data`, both to pick peaks and for the validation fits |
| `spec` | `None` | the search bounds, as the frozen `rietx.indexing.SearchSpec` that `SearchSpecSpec.to_spec` builds; `None` takes every default |
| `preset` | `None` | the preset that sets the whole-run ceiling; `None` resolves to `quick` |
| `engines` | `None` | which engines to run; `None` runs every registered one |
| `quality` | `None` | a `DataQualityReport` you already computed; `None` runs `assess_peak_list` |
| `shift_from_pairs` | `True` | measure the shift allowance from harmonic reflection pairs; with `quality` given, only for the repeat search without the weak lines |
| `validate` | `True` | run the Pawley validation when `data` and `instrument` are both given |
| `check_top` | `None` | how many of the top candidates get the expensive checks; `None` is three |
| `two_theta_limits` | `None` | the range the validation fits run over |
| `flag_contamination` | `True` | leaves [Kβ and tungsten lines](peaks.md#kbeta-and-tungsten-lines) out of the search |
| `size_background` | `False` | choose the number of Chebyshev background terms of the validation fits from the data ([when it helps](../guides/indexing.md#size-the-validation-background)) |
| `formula` | `None` | a chemical formula each candidate's implied Z is checked against ([A volume window from the formula](#a-volume-window-from-the-formula)) |
| `temperature` | `298.0` | the measurement temperature in K, for the formula's volume |
| `events` | `None` | an event stream, as `Refinement.fit` takes one |
| `cancel` | `None` | a `CancelToken`; a cancelled search returns what it has rather than raising |

`index_pattern` raises `ValueError` when it gets neither a peak list nor a `data` and `instrument` pair, for a preset it does not know, for a formula Hofmann's table cannot read (before any peak is picked), for an engine name the registry does not hold, and for a time-of-flight pattern.
It also refuses `flag_contamination=False` beside `peaks`, which carries its own flags.
`size_background=True` is refused with no validation fit to run, a background that is not Chebyshev, or every term held.

A list too short to search, with fewer than four usable lines, is not an error.
The answer comes back with no candidates, an empty `IndexingResult.engines_run`, and [`INDEX_DATA_INSUFFICIENT`](diagnostics-indexing.md#index_data_insufficient) from the quality report, before any budget is spent.
A longer list that is short of the twenty lines the classical figures of merit need is searched over the systems it supports, ranked on the reduced panel, and capped ([Enough lines, and precise enough](peaks.md#enough-lines-and-precise-enough)).

The run goes in this order: the quality report, which may end it; a shift template adopted from the screen when it is safe to name ([The systematic shift](peaks.md#the-systematic-shift-and-the-window-it-opens)); the engines, one crystal system at a time; a second pass under the inlier rule when no lattice has two engines behind it; the declared prior cells; the merge, the ranking, the supercell checks and the lattice-symmetry screen; the Pawley validation; the geometrical-ambiguity walk on what the clock leaves; and the confidence gate.

### Three engines, and why the default is all of them

Confidence here is engines agreeing, and the three registered engines fail in different ways.

| Engine | How it searches | What defeats it |
|---|---|---|
| `dichotomy` | exhaustive branch-and-bound over boxes of the reciprocal metric | a domain too wide for its budget |
| `trial_error` | assumes indices for a few base lines, solves the metric exactly, then checks every line | a wrong base line |
| `svd` | proposes metrics at random over a volume ladder and iterates the assignment and the solve until the indices stop changing; seeded by `SearchSpecSpec.seed` | a bad starting basin |

The set is a registry, so ask which engines this build has:

```python
import rietx as rx

caps = rx.capabilities()
engines = {engine.name: engine.description for engine in caps.indexing_engines}
assert set(engines) == {"dichotomy", "svd", "trial_error"}
```

Each row is an `EngineCapability`, quoted from the live registry ([Calling rietx from a program](programs.md#indexing)).

Naming a subset narrows what the answer can say.
Adding an engine raises the bar rather than lowering it, because a candidate is `high` only when every engine that ran found it.
A run of one engine carries [`INDEX_SINGLE_ENGINE`](diagnostics-indexing.md#index_single_engine) and grades every candidate `low`, since one finder is never agreement.

Only the silence of `dichotomy` is evidence that no cell exists, and only where `IndexingResult.search_complete` is true for the system.

### Presets, budgets and the three states of a system

| Preset | Whole-run ceiling | Use it |
|---|---|---|
| `quick` | 120 s, covering search, probe and validation | by default: a first look, and every interactive call |
| `full` | none; only the per-slice budget bounds the search, and validation runs with no budget | for a rerun, when a `quick` run reported systems truncated or not reached and the answer may live there |

`Capabilities.search_presets` quotes the same rows with their measured typical times ([Calling rietx from a program](programs.md#indexing)).
`quick` narrows nothing: no engine, system or search box is dropped.
What a binding ceiling cuts is the trailing low-symmetry systems, and the run says so with [`INDEX_BUDGET_EXHAUSTED`](diagnostics-indexing.md#index_budget_exhausted).
A declared `SearchSpecSpec.total_budget_seconds` is never overridden, and the result then records `IndexingResult.preset` as `"custom"`.

`SearchSpecSpec.budget_seconds` bounds one slice, one engine on one crystal system, and `SearchSpecSpec.total_budget_seconds` bounds the whole run and caps a slice at the search's time over the engines.
The slices run system by system: every engine finishes one system before any engine starts the next, cubic first and triclinic last.
So a completed system holds every engine's answer, which the agreement gate needs.

Under a ceiling, the search stops 15 % of it early when validation is going to run, so the validation fits are not starved.
The fits then run cheapest first, by the number of reflections each refines, and each may use whatever the clock still holds.
`rietx.indexing.engines.estimate_ceiling` is the arithmetic for choosing a value before starting, and [`rietx index --ceiling`](cli.md#the-cost-ceiling) prints it.

After a run, every crystal system is in one of three states:

- in `IndexingResult.systems_searched` with `IndexingResult.search_complete` true: searched to exhaustion;
- in `systems_searched` with `search_complete` false: truncated, so a negative result there means nothing;
- absent from `systems_searched`: never reached.

A system counts as complete only when every engine that ran both entered it and exhausted its domain.
[`INDEX_SEARCH_INCOMPLETE`](diagnostics-indexing.md#index_search_incomplete) says which engine stopped where and why, and [`INDEX_SYSTEMS_NOT_COVERED`](diagnostics-indexing.md#index_systems_not_covered) names the systems never searched.

Measured on the round-robin corundum scan with every default (2026-10-22, Linux, `[dev]`), the run ran to its 120 s ceiling and entered four of the seven systems: cubic, hexagonal and trigonal completed, tetragonal was truncated, and the three lowest were never reached.

### The search specification

`SearchSpecSpec` is the whole control surface.
It is flat and complete, because the engines' agreement only means something when they were given identical bounds.
The same model is the GUI's search form and the project document's `ProjectDoc.indexing.search` ([The indexing controls](project.md#the-indexing-controls)), and [Indexing search settings](settings.md#indexing-search-settings) gives each field's help entry.

| Field | Default | Does |
|---|---|---|
| `SearchSpecSpec.systems` | `None`, all seven | the crystal systems to search; they always run from cubic to triclinic |
| `SearchSpecSpec.centrings` | `None`, the default centrings below | Bravais centrings per system, as a dict from system to letters |
| `SearchSpecSpec.min_d_axis`, `SearchSpecSpec.max_d_axis` | 2 Å, 25 Å | the range of principal d-spacings, a bound on d(100) rather than on a; raising the top costs search volume |
| `SearchSpecSpec.min_volume` | 15 Å³ | the volume floor |
| `SearchSpecSpec.max_volume` | `None` | the volume ceiling, taken verbatim; `None` takes 1.5 times Smith's envelope for each system from the quality report, or 8000 Å³ where the report has none |
| `SearchSpecSpec.n_unindexed` | `None` | driven lines a cell may leave unexplained: `None` is two, with the retries below; `"inliers"` the inlier rule from the start; an integer that count |
| `SearchSpecSpec.n_search_lines` | 20 | how many lines drive the search, the strongest N |
| `SearchSpecSpec.k_sigma` | 3 | the matching window, in multiples of each line's σ with the shift allowance added in quadrature |
| `SearchSpecSpec.shift_allowance_deg` | 0 | a shift amplitude you measured, ° 2θ; 0 lets the run size the window itself |
| `SearchSpecSpec.shift_template` | `None` | `"constant"`, `"cos_theta"` or `"sin_2theta"`: refit each surviving candidate with this shift column |
| `SearchSpecSpec.budget_seconds` | 30 s | the budget of one engine on one system |
| `SearchSpecSpec.total_budget_seconds` | `None` | the whole-run ceiling; `None` leaves it to the preset |
| `SearchSpecSpec.preset` | `None` | the preset, passed to `index_pattern` as `preset=`; `None` resolves to `quick` |
| `SearchSpecSpec.max_candidates` | 12 | how many candidates the answer reports |
| `SearchSpecSpec.seed` | 0 | the seed of the `svd` engine and of the pair screen's null replicates |
| `SearchSpecSpec.prior_cells` | `None` | cells from a structural analogue, (a, b, c, α, β, γ) in Å and degrees |
| `SearchSpecSpec.prior_spacegroups` | `None` | space-group symbols from that analogue |

| System | Centrings searched by default |
|---|---|
| cubic | P, I, F |
| hexagonal | P |
| trigonal | P, R |
| tetragonal | P, I |
| orthorhombic | P, C, I, F |
| monoclinic | P, C |
| triclinic | P |

Monoclinic also takes A and I, and orthorhombic A and B, when you ask: `centrings={"monoclinic": ["I"]}`.
Each is a C lattice on other axes, so the default search finds it as C.
A and B are answered in C, on C's axes, and so is I when C or A is asked for too.

`SearchSpecSpec.to_spec` builds the `SearchSpec` that `index_pattern` takes.
It carries every field but `SearchSpecSpec.preset`, which is an argument of the run.

```python
from rietx.schemas.indexing import SearchSpecSpec

controls = SearchSpecSpec(systems=["trigonal", "hexagonal"],
                          centrings={"trigonal": ["R"]},
                          max_volume=600.0, budget_seconds=60.0, preset="full")
spec = controls.to_spec()
assert spec.systems == ("trigonal", "hexagonal")
assert spec.centrings == {"trigonal": ("R",)}
assert spec.max_volume == 600.0
```

The model refuses, as `SearchSpec` does, rather than narrowing in silence.
It raises a `ValidationError` naming the live vocabulary for an unknown crystal system, centring, shift template, preset or space-group symbol, and for a centring its system does not take.
An empty centring list is refused: leave the key out to keep the default set, and drop a system through `systems`.
A prior cell with an axis at or below zero, or an angle outside (0, 180)°, is refused too, as are a zero or negative time budget (ask `preset="full"` for no ceiling), d-spacing or volume floor, and `n_search_lines` below 2.

`SearchSpecSpec.shift_allowance_deg` takes the shift's amplitude, `ShiftScreen.allowance_deg`, never the scatter `ShiftScreen.sigma_sys_deg`.
An assumed window caps every candidate ([The systematic shift, and the window it opens](peaks.md#the-systematic-shift-and-the-window-it-opens)).
A window does not correct a cell; only a shift template does.

#### Driven lines and the inlier rule

A search is driven by the `n_search_lines` strongest usable lines, chosen from a low-angle pool twice that size, and every candidate is scored against every usable line.
Leave `SearchSpecSpec.n_search_lines` alone: raising it is neither free nor safe.
Under a count, a cell must index all but that many of the driven lines, an absolute budget, so each foreign line admitted can refute the true cell rather than rank it lower.

The default first pass lets a cell leave two driven lines unindexed.
A run with no lattice two engines agree on is searched again under the inlier rule, RANSAC's acceptance {cite}`fischler1981`: a cell must index at least 60 % of the driven lines, the five strongest included, and four more than the metric's degrees of freedom.
That retry only adds candidates, and [`INDEX_INLIER_RETRY`](diagnostics-indexing.md#index_inlier_retry) says so.
Only such a run retries, because the inlier rule changes the pool the panel ranks.
A run still without one searches once more on the lines at or above 5 % of the strongest ([`INDEX_WEAK_LINE_RETRY`](diagnostics-indexing.md#index_weak_line_retry)).
Any declared `n_unindexed` forbids both retries.
A list whose lines all carry one intensity, such as `PeakList.from_positions` without intensities, has no strongest five and keeps the count of two.

Under every rule, what a cell leaves is reported: `CellCandidate.n_search_unindexed` counts the driven lines it left, and `CellCandidate.unindexed_two_theta` lists every usable line it left, the residue a second phase would explain.

#### Priors from a structural analogue

A prior steers the search and never gates it.
Each crystal system a prior names moves to the front of the queue, and a prior cell's metric seeds the `svd` engine's starting basin.
The cell is then checked against the peak list the engines' own way, and if it indexes the driven lines it joins the answer as finder `"prior"`: added to `CellCandidate.found_by` when an engine also found the lattice, and otherwise appended after the ranked list.
`"prior"` is not an engine: it never appears in `IndexingResult.engines_run`, and the confidence gate counts only engines.

No system is dropped and no range changes, so a wrong prior costs time rather than truth.
A prior cell outside the declared axis range is reported as unusable rather than widening the box, and the check refutes a cell it would have to move more than 10 % in volume to fit.
[`INDEX_PRIOR_USED`](diagnostics-indexing.md#index_prior_used) records what was supplied and what it changed.
Two settings of one lattice, such as an acute and an obtuse monoclinic angle, come back as one candidate, because the merge compares reduced cells.

### A volume window from the formula

A formula says roughly how much room one formula unit takes in a crystal.
`rietx.indexing.SearchSpec.from_formula` turns that into a volume ceiling.
One formula unit's volume is the sum of Hofmann's average atomic volumes {cite}`hofmann2002`, from `rietx.crystallography.atomic_volume.formula_unit_volume`.
The ceiling is `z` formula units times {{ VOLUME_RATIO_HIGH }}, the top of Hofmann's {{ VOLUME_RATIO_LOW }}-{{ VOLUME_RATIO_HIGH }} band on observed over estimated volume.
That band is where he starts calling a structure unusual, not a measured error bound: about 1 % of his 182 239 structures lie past it, and the typical scatter is about 4 %.
There is no floor, for any formula: an ionic or inorganic cell comes out far smaller than the estimate.

```python
from rietx.crystallography.atomic_volume import formula_unit_volume
from rietx.indexing import SearchSpec

volume, esd = formula_unit_volume("C7H6O2")      # benzoic acid, at 298 K
assert (round(volume, 2), round(esd, 2)) == (150.35, 0.93)

spec = SearchSpec.from_formula("C7H6O2", z=(2, 8), max_d_axis=32.0)
assert round(spec.max_volume, 2) == 1503.5       # 8 x 150.35 x 1.25
assert spec.min_volume == 15.0                   # the default: no floor
```

`z` counts formula units in the conventional cell: an integer, a `(min, max)` pair or `None`.
Only the largest `z` sets the ceiling; a pair's minimum is ignored.
With `z=None` the window narrows nothing, since a formula does not say how many units the cell holds.
Every other field passes through, `min_volume` included.

A formula is written as a chemist writes it, with brackets, `·` before water of crystallisation (`"CuSO4·5H2O"`) and decimal counts.
A full stop that reads both as a decimal count and as a hydrate's dot is refused: `"CuSO4.5H2O"` could be 4.5 O or CuSO4 with 5 H2O, so `formula_unit_volume` raises `ValueError` naming `·`, whitespace before or inside the molecule included.
That is a decimal count, with no leading zero in its fractional part, followed by a whole solvent molecule that ends the part: H2O, D2O, NH3, H2O2, HCl, CO2, CH3OH, CH4O, C2H5OH, C2H6O, CH3CN, C6H6 or C4H8O.
Every other decimal count is read as written: `"Fe2.95O4"`, `"Ca9.5(PO4)6F2"`, `"Mg0.5SiO3"`.
A molecule outside that list (`"ZnCl2.2C5H5N"`) reads as it did in 1.10.0 (2.2 Cl); write it with `·`.
A spaced sum ending in a listed molecule after a decimal count is refused too (`"Mg1.5 H2 O"`).

`from_formula` raises `ValueError` when `max_volume` is passed beside the formula, for a `z` that is not a whole number of at least 1 with its minimum no larger than its maximum, when the ceiling falls below the floor, and for a formula or temperature `formula_unit_volume` refuses.

It holds every inorganic standard measured (0.38 to 0.87) and organic one (1.00 to 1.04).
A framework whose formula leaves out its pore contents can sit above it, at 2.28 for one measured.

`index_pattern(formula=)` records the formula units each candidate's volume holds, `CellCandidate.formula_units`, and moves no search or rank.
No diagnostic judges it: a correct inorganic cell reads 0.4 to 0.9 of its Z, like a wrong Z.
The true Z is at least `formula_units` / {{ VOLUME_RATIO_HIGH }}.
[Volume from a formula](../theory/indexing.md#volume-from-a-formula) gives the estimate.

## The result object

`IndexingResult` is a ranked list of hypotheses with the evidence behind each, and what the search covered.
It has no `cell` and no `best`: the only route to one cell is `IndexingResult.best_or_none`.

| Field | Holds |
|---|---|
| `IndexingResult.candidates` | the ranked `CellCandidate` list, at most `max_candidates` long |
| `IndexingResult.engines_run` | the engines that ran, the denominator of the agreement gate |
| `IndexingResult.systems_searched` | the systems any engine entered |
| `IndexingResult.search_complete` | per system, whether every engine that ran entered it and exhausted its domain |
| `IndexingResult.engine_stats` | per-engine counters, each key prefixed with the engine's name and a dot; [below](#what-a-size-cap-left-out) |
| `IndexingResult.fom_panel_disagrees` | whether the panel's members put different candidates first |
| `IndexingResult.quality` | the `DataQualityReport` the run used |
| `IndexingResult.validated` | whether a pattern was supplied and validation ran, false when every fit raised; it says nothing about any one candidate |
| `IndexingResult.n_usable_lines` | the usable lines the answer is about |
| `IndexingResult.wavelength` | the primary wavelength, Å |
| `IndexingResult.preset` | the preset that set the ceiling, `"custom"` when your own `total_budget_seconds` did, or `None` on a result recorded before presets |
| `IndexingResult.formula` | the `formula=` each candidate's `formula_units` was read against, or `None` when none was given (and on a result recorded before 1.11) |
| `IndexingResult.temperature` | the temperature in K the volumes were read at, `None` whenever `formula` is |
| `IndexingResult.background_selection` | under `size_background=True`, the one order scan of the run, a [`BackgroundSelection`](background.md) |
| `IndexingResult.provenance` | the package version and time, with every search setting in `Provenance.notes` |
| `IndexingResult.thresholds_version` | which set of gates and vocabularies produced the grades, `rietx.schemas.indexing.INDEXING_THRESHOLDS_VERSION` at the time |
| `IndexingResult.diagnostics` | the run-level findings |

`IndexingResult.best_or_none` returns a candidate only when exactly one is `high` and it has no ambiguity partners.
Everything else returns `None`: nothing found, two cells that both explain the pattern, a search with no validation, an assumed tolerance.
No printout makes this pick for you: each candidate prints its grade and caveats.
[`INDEX_ABSTAINED`](diagnostics-indexing.md#index_abstained) fires on an empty list, `INDEX_MULTIPLE_SOLUTIONS` on more than one `high`.

`IndexingResult.diagnostics` says things about the run, such as a truncated budget or systems not covered, while a statement about one cell lives on that candidate, in `CellCandidate.diagnostics` and `CellCandidate.confidence_caveats`.

Printing a result gives the run line, one block per candidate with its grade and the caveats holding it down, the verdict, and every diagnostic.
`rietx index` prints exactly that ([`rietx index`](cli.md#rietx-index)).

### One candidate

| Field | Holds |
|---|---|
| `CellCandidate.cell`, `CellCandidate.cell_esd` | a, b, c in Å and α, β, γ in degrees, with esds, in the conventional setting. A displaced specimen can move the cell by many esds, and no esd reports it: calibrate on a certified standard, or refine the displacement against an internal one |
| `CellCandidate.a`, `CellCandidate.b`, `CellCandidate.c`, `CellCandidate.alpha`, `CellCandidate.beta`, `CellCandidate.gamma` | the members of `cell` by name |
| `CellCandidate.engine_cell`, `CellCandidate.change_of_basis` | the cell in the setting the engine found, and the integer matrix M taking it to `cell`; `None` on a candidate built some other way |
| `CellCandidate.system`, `CellCandidate.centring` | the crystal system, and the Bravais centring letter |
| `CellCandidate.lattice_group` | the absence-free group of the lattice: its holohedry and centring |
| `CellCandidate.volume`, `CellCandidate.volume_esd` | the cell volume and its esd, Å³ |
| `CellCandidate.af` | the six quadratic-form parameters A to F actually fitted {eq}`idx-af`, in the reported setting |
| `CellCandidate.n_indexed`, `CellCandidate.n_lines` | the usable lines the engine's assignment indexes, of the usable lines it was offered |
| `CellCandidate.n_search_unindexed` | driven lines this cell leaves unindexed; `None` when not computed |
| `CellCandidate.unindexed_two_theta` | 2θ of every usable line this cell leaves unindexed, ascending; `None` when not computed |
| `CellCandidate.chi2_red` | reduced χ² of the metric fit |
| `CellCandidate.shift_template`, `CellCandidate.shift_coefficient`, `CellCandidate.shift_esd` | the shift column refitted with the cell, its amplitude in ° 2θ and its esd; `None`, 0 and 0 when none was |
| `CellCandidate.fom` | the figure-of-merit panel, one `FigureOfMerit` per member |
| `CellCandidate.found_by` | the engines that reached this lattice, sorted, with `"prior"` for a checked prior |
| `CellCandidate.engines_unfinished` | the engines that never finished searching this cell's crystal system, so their absence from `found_by` says nothing; `None` when not recorded |
| `CellCandidate.ambiguity` | the lattices this data cannot tell from this one, as `AmbiguityPartner` entries |
| `CellCandidate.supercell_checks` | one `SupercellCheck` per reported candidate this one is a superlattice of; `[]` when there is none, `None` when never asked |
| `CellCandidate.bravais` | the two opinions on the lattice symmetry, a `BravaisOpinion`, or `None` when gemmi or spglib refused the cell |
| `CellCandidate.pawley` | the Pawley validation, a `PawleyValidation`, or `None` when it did not run on this candidate |
| `CellCandidate.confidence` | `"high"`, `"medium"` or `"low"` |
| `CellCandidate.confidence_caveats` | every reason it is not `"high"`, from a closed vocabulary |
| `CellCandidate.diagnostics` | the findings about this candidate |
| `CellCandidate.formula_units` | the formula units its volume holds by Hofmann's volumes, with `formula=`; otherwise `None` |

`CellCandidate.to_cell` returns `cell` as a `Cell` with every parameter fixed, and the esds stay on `cell_esd`, since a `Parameter` carries none.
`CellCandidate.fom_value` reads one panel member by name and returns `None` rather than raising, because which members exist depends on what the list could support.

A candidate is reported in its conventional setting, whatever setting the engine reached.
A monoclinic lattice has one to choose: b is the unique axis, a and c are the shortest translations normal to it that keep the centring, and β is obtuse.
An engine may arrive at β = 81.78° for a lattice whose conventional β is 98.22°, or at any of a C cell's settings, and `af`, `cell` and `cell_esd` are re-set through one exact map.
The engine's own cell stays in `engine_cell`, and `change_of_basis` is M with (reported axes) = M · (engine axes), the identity where nothing moved.
`centring` and `lattice_group` go with `cell`, not with `engine_cell`.
Two cells are one lattice when `rietx.indexing.same_lattice` says so on their `af`, never when the six numbers match.

`CellCandidate.lattice_group` is never a plausible space group.
A group carrying reflection conditions would hide exactly the reflections whose absence is not yet established, and hiding them is how an oversized cell passes.

### The figure-of-merit panel

The panel ranks candidates and does not score them.
A margin is comparable within one member and not across them, so the members vote by a Borda count instead of being summed, and each carries what it is blind to.

| Field | Holds |
|---|---|
| `FigureOfMerit.name` | which member this is |
| `FigureOfMerit.value` | its value |
| `FigureOfMerit.n_lines`, `FigureOfMerit.n_possible` | the observed lines it read, and the lines the lattice allows over them |
| `FigureOfMerit.k_sigma` | the run's `SearchSpecSpec.k_sigma`; only the three coverage fractions use it |
| `FigureOfMerit.mean_discrepancy` | the mean distance to the nearest line of the other kind, ° for $F_N$ and Å⁻² for M₂₀, `m_rev` and `m_sym`; −1 for the coverage fractions and where there was no line to compare |
| `FigureOfMerit.blind_spot` | what this member cannot see, as a sentence |

On a list of 20 or more usable lines the panel has seven members.

| Member | What it asks | Lines it reads |
|---|---|---|
| `m20` | de Wolff's M₂₀ {eq}`idx-m20` | the 20 lowest-angle lines |
| `f_n` | Smith and Snyder's $F_N$ {eq}`idx-fn`, scored at N = 20 | the 20 lowest-angle lines |
| `indexed_fraction` | the share of observed lines the lattice indexes | every usable line |
| `indexed_intensity_fraction` | the same share, weighted by intensity | every usable line |
| `predicted_seen_fraction` | the share of the lattice's predicted lines that are observed | every usable line |
| `m_rev` | Oishi-Tomiyasu's reversed figure {cite}`oishitomiyasu2013` | the 20 lowest-angle lines |
| `m_sym` | the product of the forward and reversed figures over one window | the 20 lowest-angle lines |

Below 20 usable lines `m20` and `f_n` are left out of every candidate's panel alike, and `DataQualityReport.fom_undefined` names each with its reason.
Coverage is scored in both directions, because a supercell indexes every observed line and wins on that share alone.
The reversed members ask how much of what the cell predicts was seen.
A candidate refitted with a shift column is scored on its own corrected positions.
The two indexed fractions match in the search's window, shift allowance included.
`predicted_seen_fraction` matches within one peak width, or `k_sigma` × σ where that is wider.

Where the search let lines go unindexed, `FigureOfMerit.blind_spot` also says how many lines the mean discrepancy was trimmed by.

The ranking puts corroboration first: every candidate at least two engines found ranks above every candidate fewer found, and the Borda count orders each group.
`IndexingResult.fom_panel_disagrees` is true when the members' first choices differ, which means at least one blind spot is active, and the gate reads it ([The confidence gate](#the-confidence-gate)).
[Figures of merit, in both directions](../theory/indexing.md#figures-of-merit-in-both-directions) gives the formulas.

### The lattice symmetry, and its ambiguities

`CellCandidate.bravais` is a `BravaisOpinion`: two independent readings of the same Niggli-reduced cell, each at its own kind of tolerance.
gemmi's is an obliquity in degrees, swept over 0.5°, 1°, 2° and 3°, and spglib's a distance in Å, the cell's own esd, so a disagreement between them is information about the cell.

| Field | Holds |
|---|---|
| `BravaisOpinion.system` | the symmetry that survives the whole sweep: the lower of gemmi's answer at 0.5° and spglib's |
| `BravaisOpinion.system_loosest` | the highest symmetry either method reported at any tolerance |
| `BravaisOpinion.obliquity_deg` | the smallest obliquity, in degrees, at which gemmi reports that symmetry, or `None` above 3° |
| `BravaisOpinion.system_gemmi`, `BravaisOpinion.system_spglib` | gemmi's answer at 0.5°, and spglib's |
| `BravaisOpinion.ambiguous` | whether `system_loosest` is higher than `system` |
| `BravaisOpinion.methods_disagree` | whether those two differ |
| `BravaisOpinion.reduced_cell` | the Niggli-reduced, primitive cell the symbols refer to |

Either flag raises [`INDEX_BRAVAIS_AMBIGUOUS`](diagnostics-indexing.md#index_bravais_ambiguous) on the candidate.

A powder pattern carries only the length of a reciprocal vector, so distinct lattices can produce the same line positions {eq}`idx-hnf`.
Those are reported, never resolved, as `AmbiguityPartner` entries.
The search walks the derivative lattices of index 2 to 4 (`Provenance.notes["max_ambiguity_index"]`), so an empty list says nothing about a higher index.
A partner counts when it indexes at least as many observed lines with a mean discrepancy no more than 1.5 times worse, and no extra line it predicts inside the measured range is missing from the pattern.

| Field | Holds |
|---|---|
| `AmbiguityPartner.cell` | the partner lattice, a superlattice of this candidate's cell |
| `AmbiguityPartner.system` | always `"triclinic"`, the system its lines are predicted in |
| `AmbiguityPartner.volume` | its volume, Å³ |
| `AmbiguityPartner.transformation` | the integer matrix from this candidate's basis to the partner's |
| `AmbiguityPartner.index` | \|det\| of that matrix, 2 to 4 |
| `AmbiguityPartner.discriminating_reflections` | up to six hkl of the partner, nearest the measured range first, that this cell does not predict |
| `AmbiguityPartner.discriminating_two_theta` | where each would appear, ° 2θ |

A partner that survived has no missing extra line inside the measured range, so its discriminating reflections lie outside it, up to 1.5 times the top of the range or below its bottom.
They say where to measure again.
A partner raises [`INDEX_GEOMETRIC_AMBIGUITY`](diagnostics-indexing.md#index_geometric_ambiguity) on the candidate.
The walk finds only larger cells, so a smaller rival with the same line positions is not reported.

The walk runs only on the checked candidates, after validation, on whatever the clock leaves.
A candidate the walk never reached has an empty `CellCandidate.ambiguity`, which `ambiguity_unchecked` tells from none found ([The confidence gate](#the-confidence-gate)).

### What a size cap left out

A cap that ends a system's search leaves it incomplete, and [`INDEX_SEARCH_INCOMPLETE`](diagnostics-indexing.md#index_search_incomplete) says so.
A cap that drops single trials does not, and `IndexingResult.engine_stats` counts what it dropped, only where the cap was reached.

| Key | Counts |
|---|---|
| `svd.<system>.calls_at_iteration_cap` | random starts that ran out of iterations |
| `svd.<system>.calls_at_box_cap` | random starts whose cell needs too large a table of hkl |
| `<engine>.<system>.cells_over_reflection_cap` | cells that predict too many reflections in the measured range |
| `trial_error.probe.<system>.index_max` | the largest Miller index the dominant-zone check searched to the end |

The dominant-zone check runs where trial and error found nothing, on systems with one or two free cell parameters.
Without an `index_max` it did not finish, and a cell with one very different axis is not ruled out.

### A supercell and the cell inside it

A cell twice as long along one axis explains every line the smaller cell explains, and predicts more, and the panel can rank it first: on the round-robin brucite pattern it ranked a supercell above the certified cell.
So every pair of reported candidates in which one is a superlattice of the other, holding 2 to 4 of its primitive cells, is asked whether the pattern shows the extra lines the larger cell needs.

Missing lines alone cannot answer that, since a correct cell's symmetry can extinguish lines.
But an extinction only ever acts on a line that sits on a mirror plane or a rotation axis of the lattice, so only the extra lines lying on neither are counted.
A line is seen when it falls inside an observed line's window, one FWHM after the cell's own shift, never the search's window, and the count is compared with chance: the share of the measured range those windows cover, which is how often a position with no line at all would still read as seen {eq}`idx-supercell-chance`.

The verdict is one of three, at a significance level of 0.01:

- refuted: the extras are seen no more often than chance, and the test had the power to say otherwise. The larger cell moves to directly below the lowest-ranked smaller cell that refutes it, stays in the list, and carries the `supercell_refuted` caveat and [`INDEX_SUPERCELL_REFUTED`](diagnostics-indexing.md#index_supercell_refuted).
- supported: the extras seen on observed lines the smaller cell cannot index are more than chance gives. The larger cell moves to directly above the highest-ranked smaller cell that supports it, unless another check refutes it.
- undecided: even seeing every extra could not have reached the level (at `p0_power`), or the extras are seen beyond chance only on lines the smaller cell already explains, as on a pseudo-symmetric description of the smaller cell's own lattice. Nothing moves.

Nothing else in the order changes.
A non-significant test does not establish the null, so extras seen above chance but not significantly leave the verdict `"undecided"`.
The check needs only the peak list, so it runs on a bare list too.

Which pairs are asked is a question about the lines, not the volumes.
A cell is asked as the larger one whenever every observed line the smaller cell indexes it indexes too, and its own line set is the denser.
That reaches a sublattice pair, and it reaches pairs that are not: a cubic I cell at √2 the edge of a cubic F truth, whose primitive volume is 5.66 times the truth's, and a trigonal description with the truth's own volume, which outranked it on a synthetic silicon pattern.

| Field | Holds |
|---|---|
| `SupercellCheck.parent_cell`, `SupercellCheck.parent_system`, `SupercellCheck.parent_centring` | the smaller candidate this cell contains |
| `SupercellCheck.index` | how many of the parent's primitive cells one of this cell's holds; 0 when the parent is not a sublattice |
| `SupercellCheck.relation` | `"sublattice"`, or `"containment"` when the smaller cell only indexes a subset of this one's lines |
| `SupercellCheck.n_extra`, `SupercellCheck.n_seen` | the extra lines in range no extinction could remove, and how many sit on an observed line |
| `SupercellCheck.n_seen_unexplained` | of those seen, the ones on an observed line the parent cannot index; `None` in a record from before thresholds version 1.7 |
| `SupercellCheck.p0` | the chance that a position with no line reads as seen |
| `SupercellCheck.p0_power` | the power check's chance rate, at the assumed shift bound |
| `SupercellCheck.p_value` | the binomial chance of seeing at least `n_seen` of `n_extra`, had the extra lines not existed |
| `SupercellCheck.verdict` | `"refuted"`, `"supported"` or `"undecided"` |
| `SupercellCheck.absent_two_theta` | where the extras nothing was seen at would be, on the pattern's own 2θ axis, lowest first and at most six |

On the round-robin corundum scan all three engines find the c/2 subcell of SRM 676a's certified cell, which leaves 10 of the usable lines unexplained, and corroboration ranks it above the certified cell, which fewer engines find.
The certified cell's 18 extras over the subcell are seen 8 times, all on lines the subcell cannot index, where chance gives 2.7, so the check is `supported` and the certified cell moves to first.

A real superstructure whose extra lines are too weak to pick is what this check cannot see.
Before discarding a refuted cell whose chemistry makes it likely, look at the pattern at `SupercellCheck.absent_two_theta`.

(the-whole-profile-test)=
### The Pawley validation

Four of the panel's members read only the first twenty lines, and none of the seven sees intensity.
A Pawley fit against the whole pattern sees three things the panel cannot: lines beyond the twentieth, reflections predicted where there is no intensity, and impurity content.
The middle one is the classic doubled-cell false positive, which is why validation is part of the default run.

| Field | Holds |
|---|---|
| `PawleyValidation.rwp`, `PawleyValidation.gof` | the fit's agreement; both infinite when the fit raised |
| `PawleyValidation.space_group` | the absence-free lattice group the fit used |
| `PawleyValidation.n_reflections` | the primary line's reflections in the fitted range |
| `PawleyValidation.predicted_but_absent` | lines the lattice predicts where the pattern has nothing above the picker's background envelope at the measured width |
| `PawleyValidation.predicted_but_absent_uncancellable` | of those, the lines no space group of the lattice could extinguish |
| `PawleyValidation.predicted_but_absent_uncancellable_in_window` | of those, the lines inside the first twenty observed lines; the caveat reads this one |
| `PawleyValidation.n_lines_screened` | the lines the screen asked about, merged at the resolution; the share `predicted_but_absent` is of |
| `PawleyValidation.absent_source` | `"line_screen"`, or `"fitted_background"` when no peak list was supplied |
| `PawleyValidation.unmatched_observed` | observed peaks with no calculated reflection nearby, each {{ LAYER0_PEAK_SIGMA }} esds above the calculated curve. The fit report's own list, `FitReport.residual_peaks`, holds every residual peak near a reflection or not, and asks each to stand clear of the residual beside it. Nearby is within {{ LAYER0_MATCH_TOL_DEG }}° × λ / 1.5405 Å or half a line's width, whichever is larger, and never over {{ LAYER0_MATCH_TOL_DEG }}°. Compare the count between cells on one pattern: a correct cell reads anything from 0 to tens. A laboratory instrument whose axial divergence is not declared leaves extra peaks beside correct lines, so a difference of a few peaks says nothing |
| `PawleyValidation.predicted_but_absent_two_theta`, `PawleyValidation.unmatched_observed_two_theta` | where each of those is, ° 2θ |
| `PawleyValidation.status` | the fit's status; `"failed"` when the fit raised, which measured nothing |
| `PawleyValidation.n_stages` | the stages the fit ran, of the validation plan's four |
| `PawleyValidation.diagnostics` | findings from the fit; [`INDEX_VALIDATION_FAILED`](diagnostics-indexing.md#index_validation_failed) when it raised |
| `PawleyValidation.mode` | the decomposition the fit ran: `"pawley"` since 1.11, `"lebail"` before it or on request |
| `PawleyValidation.background_terms` | the Chebyshev terms `size_background=True` chose, or `None` for the background as declared |
| `PawleyValidation.background_selection` | the scan that chose them, from a direct `validate_by_pawley`; an `index_pattern` run holds it |

The fit holds the cell.
The candidate is the hypothesis under test, and letting it walk would validate a different cell from the one reported.
It frees the background, then exactly one peak-position parameter chosen from the candidate's own shift template (the zero shift by default, and always on a geometry other than Bragg-Brentano), then `W`, then `U`, `V`, `X` and `Y` together.
When the declared instrument's widths disagree with the picked lines', `W` starts from the lines' median FWHM.
`freeze_profile=True` drops the two width stages and keeps the profile at the peak list's measured width, shared by every candidate, so a wrong cell cannot broaden a neighbour to cover a line it does not explain.
The fit is single-phase, since a candidate is one lattice.
The fit is Pawley unless `mode="lebail"` asks for Le Bail.
One Le Bail pass re-extracts the intensities only between solves, and on the true cells of nine real patterns it left a width on its lower bound for four of them, and up to four times as many observed lines unmatched.
A Pawley fit refines the intensities in the same solve.

The test runs on the checked candidates only: the top `check_top`, plus every candidate every engine found, since those are the only ones the gate could promote.
A candidate outside that set, or one whose fit the clock stopped, keeps `pawley = None`.

The absent count is not this fit's.
A background fitted a few counts too low reads as intensity under every predicted line: on a laboratory magnetite pattern the wrong primitive description's own fit finds 3 of its 163 reflections absent, where the screen finds 54 of 92 lines.
So the count is a line screen's, computed from inputs the candidate cannot change: the peak list's positions, widths and shapes, the picker's background envelope, and the package's own overlap rule.
A predicted line is absent when it is resolved from every picked line, the peak-list model is quiet there, and nothing stands above the envelope at the measured width.

`PawleyValidation.rwp` is not a panel member, since only the checked candidates have one.
A converged fit of a cell that predicts every reflection of another cell fits at least as well as that cell, so `rwp` separates a wrong metric. It cannot separate an oversized cell, or a primitive cell standing in for a centred one.
On a laboratory magnetite pattern the wrong primitive description reads 0.174 against the true cell's 0.180.
Read `predicted_but_absent` as "this cell predicts lines the pattern lacks", never as "this cell is too big".
It counts against the lattice group, so a space-group extinction (a glide plane, a screw axis) shows in the count on a correct cell, and the extinction screen afterwards separates the two ([The extinction symbol](extinction.md)).
The caveat of the same name reads only the absences no extinction could cancel, inside the first twenty lines, and it caps rather than refutes: a correct cell's weak reflections below detection read absent too, over the whole range, so the count keeps `high` out of reach and the supercell check is what refutes.
A nonzero count raises [`INDEX_PREDICTED_BUT_ABSENT`](diagnostics-indexing.md#index_predicted_but_absent).

### The confidence gate

`CellCandidate.confidence` is `high`, `medium` or `low`, written by one rule:

- `low` when fewer than two engines found the candidate, or when any refuting caveat applies;
- `high` when every engine that ran found it and no caveat applies at all;
- `medium` otherwise: at least two engines, and only capping caveats.

`medium` means that nothing has been found against the cell so far.
Several cells can be `medium`, and the true one may not be listed.

Every reason a candidate falls short is a member of a closed vocabulary in `CellCandidate.confidence_caveats`.
Four of the eighteen refute the candidate: evidence against the cell, or that the data cannot choose.
The other fourteen cap it.
The count of caveats decides nothing.

| Caveat | Written when | Effect |
|---|---|---|
| `geometric_ambiguity` | the candidate has an ambiguity partner | refutes |
| `indexed_fraction_low` | the intensity share the cell explains (`indexed_intensity_fraction`, falling back to the `indexed_fraction` line count where there is none) is below 0.9, or missing | refutes |
| `validation_failed` | the validation fit diverged | refutes |
| `supercell_refuted` | a `SupercellCheck` on this candidate reads `"refuted"` | refutes |
| `indexed_lines_low` | the intensity share passes 0.9 but the `indexed_fraction` line count is below 0.9, as a sub-cell missing a superstructure would be | caps |
| `volume_too_small` | the volume is below 15 Å³, whatever `min_volume` you set | caps |
| `volume_too_large` | the volume is above 1.5 times Smith's envelope | caps |
| `predicted_but_absent` | the line screen found lines this lattice predicts, that no extinction could remove, inside the first twenty lines, where the pattern has nothing | caps |
| `engines_disagree` | some engine that ran did not find this lattice | caps |
| `fom_panel_disagrees` | the panel's members put different candidates first; written on every candidate of the run | caps |
| `ambiguity_unchecked` | the ambiguity walk did not check this candidate | caps |
| `not_validated` | this candidate has no validation fit behind it | caps |
| `validation_raised` | the validation fit stopped with an error | caps |
| `search_incomplete` | the candidate's own crystal system was not searched to completion | caps |
| `shift_allowance_assumed` | the matching window was widened by an assumed allowance | caps |
| `fom_panel_reduced` | the list is too short for `m20` and `f_n` | caps |
| `position_precision_low` | a fitted list's median σ(Q)/Q is above 1e-3, the number in [`PEAK_POSITION_PRECISION`](diagnostics-indexing.md#peak_position_precision) | caps |
| `bravais_ambiguous` | `BravaisOpinion.ambiguous` or `BravaisOpinion.methods_disagree`, or no opinion could be formed | caps |

`INDEX_BUDGET_EXHAUSTED` counts the leading candidates that the clock left unchecked.

The volume caveats raise [`INDEX_VOLUME_TOO_SMALL`](diagnostics-indexing.md#index_volume_too_small) and [`INDEX_VOLUME_TOO_LARGE`](diagnostics-indexing.md#index_volume_too_large).

`not_validated` and `validation_raised` are the absence of a test; only `validation_failed` is evidence about the cell.
If every fit raised, read the error, then check the pattern, `two_theta_limits` and the instrument.
`not_validated` has two causes.
Either no pattern was supplied, so no candidate could be validated, and `IndexingResult.validated` is false with [`INDEX_NOT_VALIDATED`](diagnostics-indexing.md#index_not_validated) on the run.
Or a pattern was supplied and this candidate's fit did not run, because it was outside the checked set or the ceiling expired partway down it, which `INDEX_BUDGET_EXHAUSTED` counts.

`shift_allowance_assumed` is why `high` is out of reach on real data with no measured shift: a cell found inside a widened window has absorbed the shift.
Reference positions handed to `assess_peak_list`, a shift the pair screen measured, or a declared `SearchSpecSpec.shift_allowance_deg` clears it.

Never take `candidates[0]` because it is ranked first.

On the default corundum run above, the certified trigonal R lattice comes back first, found by two of the three engines, with a converged Pawley fit.
It grades `medium`, so `best_or_none` returns `None`.
`PawleyValidation.predicted_but_absent` counts the c-glide's reflections.
A space group can extinguish every one of them, so the caveat is silent, and the extinction screen ([The extinction symbol](extinction.md)) names the glide.
`ambiguity_unchecked` is there on every candidate because the ceiling stopped the run before the ambiguity walk, and `fom_panel_disagrees` because the panel's members split.
