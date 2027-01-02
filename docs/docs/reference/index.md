# Reference

Reference pages list names you look up: the API, the parameters, the plans, the diagnostic codes and the files rietx writes.

Most of them are built from the code that owns their facts, so they match the version this manual was built from.

- [API: everyday calls](api.md), [API: running a refinement](api-refinement.md), [API: results and series](api-results.md) and [API: indexing and export](api-indexing-export.md) give the everyday calls with their signatures, their Parameters and their fields.
- [API: series, time of flight and figures](api-techniques.md), [API: other programs' files](api-files.md) and [API: magnetic structures and Fourier maps](api-magnetic.md) give the calls that belong to one technique, in the same form.
- [API: types of a model](api-types.md), [of a result](api-types-results.md), [derived quantities](api-types-quantities.md), [of a series](api-types-series.md), [of a history and a project](api-types-history.md) and [of an indexing result](api-types-indexing.md) give every other exported name with its fields.
- [The command line](cli.md) gives each `rietx` subcommand with its options, its output and its routes.
- [Patterns and structures](data.md) gives the fields of `PatternData`, `Structure`, `Phase`, `Cell`, `Atom` and `Parameter`.
- [The instrument](instrument.md) gives the fields of `Instrument`: its constructors, the X-ray, neutron and time-of-flight sources, the geometry, the peak width, the background and declared extra peaks.
- [Background models](background.md) gives the fields of the four background models: a Chebyshev polynomial, a P-spline, a measured curve plus a polynomial, and a manual background through points you place.
- [Pattern files](pattern-files.md) gives the formats `read_pattern` opens, where each takes its esds, and what each reader repairs, reports or refuses, time-of-flight banks included.
- [Structure files](structure-files.md) gives what a CIF and a magnetic CIF read and write.
- [Instrument files](instrument-files.md) gives the instrument profile, the GSAS-I `.prm` and `.iparm`, the GSAS-II `.instprm` and a TOPAS `TCHZ_Peak_Type` profile, with what each reader converts and refuses.
- [Refinement files from other programs](foreign-files.md) gives what `read_project_model` reads from a GSAS-II, GSAS, TOPAS or FullProf refinement, how it recognises each format, and which TOPAS constructs it carries.
- [Files written for other programs](foreign-writers.md) gives what the TOPAS, FullProf, GSAS and GSAS-II writers put in a file, and what each refuses.
- [Magnetic phases in TOPAS and FullProf files](foreign-magnetic.md) gives how a magnetic phase crosses to and from a TOPAS `.inp` and a FullProf `.pcr`.
- [Models of other programs' files](foreign-models.md) gives the fields of `TopasModel`, `FullProfModel`, `GsasModel` and `Gsas2Model`.
- [Pattern diagnostics](pattern-diagnostics.md) gives each field `diagnose` measures on a pattern before a fit, and the two low-angle checks a fit adds.
- [Parameter map](parameters.md) lists the refinable parameters of the phases and the named variables, grouped by what each does.
- [Instrument parameter map](parameters-instrument.md) lists the refinable parameters of the instrument and the background.
- [The parameter table](parameter-table.md) gives the fields of a `ParameterRow`, why a row cannot be freed, ties and restraints, the bounds a fit runs in, what `set_vary` and `set_values` return and refuse, the rows a result reports, and the profile interval.
- [Stage settings, flags and options](settings.md) lists the other names rietx uses: stage settings, peak flags, peak origins, reader options, instrument preset fields and indexing search settings.
- [Plan presets](plans.md) draws each preset's stages.
- [Stage tolerances](stopping.md) gives when each stage stops: the tolerance on the fall in cost, and the shift test on the last stage.
- [The refinement](refinement.md) gives the calls that run a fit and where each setting goes, the fit modes, the plan and stage objects and their stored form, what each stage records, the guard findings, the event stream, cancellation and the provenance record.
- [Le Bail fits](le-bail.md) gives the passes a Le Bail fit makes, what stops them, and how it compares with Pawley.
- [Magnetic refinement](magnetic.md) gives the satellite test for unexplained intensity, the moment and magnetic space group fields, what the report says about a moment, and `solve_magnetic` with its answer types.
- [Magnetic peak width](magnetic-width.md) gives `Phase.magnetic_lor_size` and `Phase.magnetic_lor_strain`, the `magnetic_width` preset, and the diagnostics that say whether a width is needed and measured.
- [Magnetic solution](magnetic-solution.md) lists what `solve_magnetic` returns: the verdict, one trial per class, and one moment row per site.
- [Modulated phases](modulation.md) gives `Phase.modulation`: a modulation vector whose free components refine with the cell, the satellite orders a Pawley fit carries, and the limits on the vector's esd.
- [Peak lists for indexing](peaks.md) gives what `pick_peaks` and `fit_peaks` return and refuse, the fields of a `PeakList` and an `ObservedPeak`, the peak flags, and whether a list can be indexed, with its systematic-shift screen.
- [The indexing search and its result](indexing.md) gives what `index_pattern` takes and refuses, its engines, presets and search settings, and the fields of an `IndexingResult` and each `CellCandidate`, with the confidence gate and its caveats.
- [Indexing evidence and the route to a phase](indexing-evidence.md) gives the evidence view of an indexing result, the figures drawn from it, and how a candidate cell becomes a phase to refine.
- [The extinction symbol](extinction.md) gives `determine_extinction_symbol`: what it takes and refuses, the ranked extinction classes it returns with their space groups, when it answers, and the prior that declares what the chemistry rules out.
- [Fourier maps](fourier-maps.md) gives `fourier_maps`: the observed and difference maps of a converged Rietveld fit, what the call refuses, and the fields of the maps and of each peak.
- [Sequential refinement](series.md) gives `refine_sequential` and `SequentialRefinement`: the arguments of a series, what crosses from one pattern to the next, the `SeriesResult` with its trajectories, the series diagnostics and the restart ladder.
- [Joint refinement](joint.md) gives `refine_joint` and `JointRefinement`: which parameters the patterns share, two radiations and a refinable wavelength, the per-pattern result, and a report per pattern.
- [Parametric refinement](parametric.md) gives `CoordinateTable` and `ParametricEquation`, what a declaration refuses, the coefficients a fit reports, the test of the declared form and the equation at any coordinate.
- [An equation fitted to a trajectory](trajectory.md) gives `fit_trajectory`: the chain it reads, the points it leaves out, the two esds each coefficient carries, and what the result is a fit to.
- [Parametric conditions and globs](parametric-spellings.md) gives a parametric equation's subset as a condition on the coordinates, and its target as a glob expanded into one declaration per path.
- [Expressions](expressions.md) gives the grammar a parametric equation is written in: its operators, functions and conditions, the spellings it refuses, how it is evaluated and differentiated, and the conformance table every evaluator answers.
- [The refinement result](result.md) gives what a `RefinementResult` carries beside the refined values: the agreement statistics, the structure R-factors, the observation count, the identifiability evidence, the restraint and absorption records, the diagnostics and the printed views.
- [The fit range record](fit-range.md) gives the `FitRange` a result carries: what the file held, what the limits and excluded regions cut, and the spans, with the reflections each one holds.
- [Result fields](result-fields.md) says what each field of a `RefinementResult`, a `StageResult` and the report's residual-peak rows holds, and what it means when it is empty.
- [Series result fields](result-fields-series.md) says the same for each field of a `SeriesResult` and a `SeriesEntry`.
- [Derived quantities](derived.md) gives the distances, angles, cell volumes, crystallite sizes and microstrain a fit computes, with their esds.
- [Phase fractions](qpa.md) gives the weight fractions a Rietveld fit reports, the width profile that tests whether a fraction is determined, and the Brindley microabsorption correction.
- [The fit report](report.md) gives the fields of a `FitReport`: the misfit regions and residual peaks, the attribution and its gates, the trends, texture and strain readings, the suggested actions and the report at each stage.
- [Report evidence](report-evidence.md) gives the report's background, esd and Le Bail gap sections.
- [Model comparison](comparison.md) gives `Refinement.suggest`, `compare_freed`, the cumulative Δχ² and split localisation of two fits, and the rigid-body check.
- [Diagnostic codes](diagnostics.md) lists every code, each linked to the section that explains it.
- [Project and run directories](project.md) shows the files in a `.rex` project and gives the fields of `project.json`, what opening one checks, and the run directories a fit writes.
- [Exports and derived tables](exports.md) gives the three export writers, the calculated pattern and its tick positions, the reflection list, the items a refinement CIF holds, and the value(esd) notation.
- [Figures and structure pictures](figures.md) gives the fit figure's options and `render_structure`, which draws a phase to a PNG and reports what the picture hides.
- [The refinement history](history.md) gives the fields of a history node, the actions that commit one, what a checkout restores, the queries on a tree and the format of the `history.jsonl` log.
- [Names in other programs](foreign-names.md) gives each parameter's name in GSAS-II, GSAS, TOPAS and FullProf.
- [The GUI panel by panel](gui-guide.md) says what each panel of `rietx gui` is for.
- [The GUI's menus and action bar](gui-menus.md) gives the top bar, the File menu, Settings and the action bar.
- [The GUI's workflows](gui-workflows.md) walks the Peaks and indexing and Series workflows step by step.
- [Working with your agent in the window](gui-agent.md) gives notes, proposals, the two modes and the agent's fit.
- [The GUI as a text document and a wire](gui-power.md) gives the `.rxt` grammar, the keyboard, the command palette and the HTTP routes.
- [Calling rietx from a program](programs.md) gives the exceptions and answer types a program meets, an answer's JSON form and each arm of `capabilities()`.
- [The PowderLine recipe](recipe.md) gives what `read_recipe` reads, refuses and converts, and the four tables `write_recipe_tables` writes.
- [For agents](agents.md) says how an agent gets the rietx skill.
- [Compatibility](compatibility.md) says what a version string promises and which parts are declared provisional.

```{toctree}
:hidden:

api
api-refinement
api-results
api-indexing-export
api-techniques
api-files
api-magnetic
api-types
api-types-results
api-types-quantities
api-types-series
api-types-history
api-types-indexing
cli
data
instrument
background
pattern-files
structure-files
instrument-files
foreign-files
foreign-writers
foreign-magnetic
foreign-models
pattern-diagnostics
parameters
parameters-instrument
parameter-table
settings
plans
refinement
stopping
le-bail
magnetic
magnetic-width
magnetic-solution
modulation
peaks
indexing
indexing-evidence
extinction
fourier-maps
series
series-ladder
joint
parametric
trajectory
parametric-spellings
expressions
result
fit-range
result-fields
result-fields-series
derived
qpa
report
report-evidence
comparison
diagnostics
project
exports
figures
history
foreign-names
gui-guide
gui-menus
gui-workflows
gui-agent
gui-power
programs
recipe
agents
compatibility
```
