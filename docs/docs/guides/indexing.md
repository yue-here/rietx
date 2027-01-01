(guide-indexing)=
# How to index an unknown cell

Pick the peaks with `rx.pick_peaks`, search for cells with `rx.index_pattern`, test the leading candidate with a Pawley fit, and screen its extinction symbol with `rx.determine_extinction_symbol`.

The example is the fluorapatite pattern that ships with rietx, from the GSAS-II `LabData` tutorial, treated as an unknown.
Its published cell is a = 9.37 Å, c = 6.88 Å in P 6₃/m, and each step below is checked against it.

## Pick the peaks

`pick_peaks` fits every resolvable peak for its position and the esd of that position.
It needs an instrument for the wavelength and a first guess at the widths, and a default copper instrument is enough:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/indexing.py -->
```text
183 peaks, 130 usable
```

A peak is left out of indexing when a flag on it says its position cannot be trusted, such as `duplicate_line` or `fit_failed`.
[The flags](../reference/peaks.md#the-flags) lists them.
Print `peaks` to see the table and the diagnostics that explain it.

## Search for cells

Give the search the pattern as well as the peaks.
With the pattern, `index_pattern` runs a Pawley fit of the leading candidates with each cell held, which sees the lines past the twentieth and any observed peak the cell leaves unexplained.
A formula sets a volume ceiling:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: search start"
:end-before: "# guide: search end"
```

<!-- output of examples/guides/indexing.py -->
```text
volume ceiling 1153 Å³
1. trigonal  a 9.374  c 6.890  V 524 Å³  Z 1.14  indexed 126/130  Pawley Rwp 0.185  medium
2. hexagonal a 9.374  c 6.890  V 524 Å³  Z 1.14  indexed 126/130  Pawley Rwp 0.185  medium
row 1 refuting caveats: none
best_or_none: None
```

`z` is the largest number of formula units you allow in the cell, and the ceiling is {{ VOLUME_RATIO_HIGH }} times that many formula units' estimated volume ([A volume window from the formula](../reference/indexing.md#a-volume-window-from-the-formula)).
`z=2` and the two crystal systems come from knowing the answer, and they keep this search short.
With a real unknown, leave `systems` out and allow a larger `z`.
The default `quick` preset stops the whole run at 120 s, and [`INDEX_BUDGET_EXHAUSTED`](../reference/diagnostics-indexing.md#index_budget_exhausted) names any crystal system it cut short.
A search stopped short cannot rule a cell out, and on a busy machine it adds `search_incomplete` to the caveats.
So this search runs to the end: `preset="full"` removes the whole-run ceiling, and `budget_seconds=600` raises the limit on each engine's search of each crystal system from 30 s.
[Presets, budgets and the three states of a system](../reference/indexing.md#presets-budgets-and-the-three-states-of-a-system) gives both.

The first two rows are one lattice.
A hexagonal and a trigonal P lattice have the same shape, so the search reports it once for each system.
The rows below them hold near-copies of this cell, each moved by under 0.3 %, and larger cells.
Which near-copies the engines return, and in what order, changes with the linear-algebra library numpy uses, so the rows past the second differ between macOS and Linux.
Refer to a candidate by its cell and caveats, never by its row number.

`Z` is `CellCandidate.formula_units`, the number of formula units the formula's volume estimate fits into the cell.
The true cell holds two and reads 1.14.
An ionic crystal packs tighter than the estimate, and a correct inorganic cell reads 0.4 to 0.9 of its true Z, so do not drop a cell because this number is not a whole one.

`best_or_none()` returns a cell only when exactly one candidate reaches the `high` grade.
Here no candidate does, so it returns `None`.
`medium` means that nothing has been found against the cell so far.
Several cells can be `medium`, and the true one may not be listed.
That is the usual first answer on laboratory data.
Never take `candidates[0]` because it is ranked first.
Read the caveats instead.

## Read the caveats

[The confidence gate](../reference/indexing.md#the-confidence-gate) sorts caveats into two kinds.
A refuting caveat is evidence against the cell, or evidence that the data cannot choose between cells.
A capping caveat holds the grade below `high` without speaking against the cell.
Act on the refuting ones first.
`IndexingResult.evidence()` labels each caveat with its kind.
The script prints only the refuting ones, and the first row has none.

`engines_disagree` caps.
It says some search engine did not find this lattice.
`CellCandidate.found_by` names the engines that did.
Which engines find a cell can change between runs of the same script, with the machine's load and its linear-algebra library.

`fom_panel_disagrees` caps too, and every candidate in the run carries it.
It says the figures of merit, the numbers that score how well a cell matches the peak list, put different candidates first.
For each member, print its value for the first row and whether any other candidate scores higher.
Then print the candidates that lead two of the members:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: panel start"
:end-before: "# guide: panel end"
```

<!-- output of examples/guides/indexing.py -->
```text
m20                         row 1  18.609  trails
f_n                         row 1  23.388  trails
indexed_fraction            row 1   0.969  trails
indexed_intensity_fraction  row 1   0.993  leads
predicted_seen_fraction     row 1   0.651  leads
m_rev                       row 1   8.266  trails
m_sym                       row 1  95.318  trails
m20 leads with a cell of 1.0 times row 1's volume
   refuting caveats: none
indexed_fraction leads with a cell of 2.0 times row 1's volume
   refuting caveats: none
```

Two members prefer the first lattice.
`m20`, `f_n`, `m_rev` and `m_sym` prefer near-copies of it, cells within 0.3 % of the first.
These four members read only the 20 lowest-angle lines.
`indexed_fraction` prefers the first cell with c doubled.
A cell twice the volume predicts more lines, so it can index a larger share of the observed ones.
Its capping caveat `predicted_but_absent` says that some lines it predicts among the lowest-angle ones are missing from the pattern.
[The figure-of-merit panel](../reference/indexing.md#the-figure-of-merit-panel) gives what each member asks and what it cannot see.

The validation fits hold each candidate's cell fixed, and they side with the first cell.
Every other lattice with a validation fit reaches a higher Rwp than the first's 0.185, and the doubled cell reaches 0.257.
The cell that leads `m20` has no validation fit, and carries the capping caveat `not_validated`.

So the caveat records rivals that are the first cell moved by under 0.3 %, or the first cell doubled, which predicts lines the pattern lacks.
Taking a cell the gate did not pass is your decision.
The Pawley fit in the next step tests it.

## Test the cell with a Pawley fit

`rietx.indexing.structure_from_candidate` turns a candidate into a phase with one placeholder atom and the space group with no absences that the lattice allows.
A Pawley fit of it then tests the lattice and nothing else:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: pawley start"
:end-before: "# guide: pawley end"
```

<!-- output of examples/guides/indexing.py -->
```text
Rwp 0.091
phases.0.cell.a  9.37228(11)
phases.0.cell.c  6.88633(11)
21 residual peaks above the curve
farthest from a reflection: 49.28°, +6σ, -3.0 FWHM from [3, -1, 3]
```

This fit refines the cell, which the validation fit held.
Its plan and background differ from the validation's too, so its Rwp of 0.091 does not compare with the validation's 0.185.

`FitReport.residual_peaks` lists every peak of the difference curve, with its distance from the nearest reflection in that reflection's drawn widths.
No peak above the curve lies more than three widths from a reflection here, where a misfit of peak shape leaves its residual.
A wrong cell, or a second phase, would leave tall peaks many widths from any reflection.
None is left here, so the lattice indexes the pattern.

## Find the extinction symbol

The lattice says where reflections can appear.
Which of them are systematically absent narrows the space group, and a powder pattern measures that as an extinction symbol: a class of space groups with the same absences.

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: screen start"
:end-before: "# guide: screen end"
```

<!-- output of examples/guides/indexing.py -->
```text
P 63 - - ΔBIC    -17.3  kept      3 space groups
P - - -  ΔBIC     +0.0  kept     16 space groups
P - c -  ΔBIC  +3547.7  refuted   5 space groups
P - - c  ΔBIC  +4901.8  refuted   5 space groups
P - c c  ΔBIC  +6837.7  refuted   2 space groups
P 31 - - ΔBIC +10551.6  refuted  10 space groups
P 61 - - ΔBIC +10551.6  refuted   4 space groups
best_or_none: None
P 63 - - holds P 63, P 63/m, P 63 2 2
```

The screen fits a Pawley model for every class the lattice admits and compares them by ΔBIC (the change in the Bayesian information criterion against the class with no absences, lower is better).
Five classes are refuted, each by intensity at positions it forbids.
`P 63 - -` leads, with one condition, 00l present only for even l.
It leads `P - - -`, the class with no absences, by 17.3, short of the 19.3 the screen calls decisive, so `best_or_none()` returns `None` and [`EXTINCTION_SYMBOL_AMBIGUOUS`](../reference/diagnostics-indexing.md#extinction_symbol_ambiguous) names the positions where the two classes differ.
They are (0 0 5) at 68° and (0 0 7) at 103°.
A line seen at either would refute `P 63 - -`, and an empty position adds no more however long you count.

No counting time separates the three members of `P 63 - -`, since they predict the same reflections at the same positions.
Choose among them with chemistry, or carry all three to the next step.
Pass the one you choose as `space_group=` to `structure_from_candidate` for the next fit.
Fluorapatite's published group, P 6₃/m, is one of the three.

## Go on to a structure

A Rietveld fit needs atoms, and rietx has no public call yet that finds them from intensities.
Two routes lead on from here:

- Start from a known structure of the same type. Search a database by the cell, the space group and the formula. `Structure.from_cif` reads the entry, and a Rietveld fit refines it from your cell.
- Use another program that solves structures. It needs the cell, the space group and |F|² for each reflection.

`Refinement.extracted_phase` gives the |F|² values, from a Pawley fit in the group you chose:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: intensities start"
:end-before: "# guide: intensities end"
```

<!-- output of examples/guides/indexing.py -->
```text
325 reflections
(0, 0, 4)    |F|² 1.00 of the strongest
(0, 0, 2)    |F|² 0.41 of the strongest
(3, 0, 0)    |F|² 0.39 of the strongest
(0, 0, 6)    |F|² 0.30 of the strongest
```

The scale is arbitrary, and the table carries no esd.
Where reflections overlap, the pattern measures only their sum, so their separate values are weak.
Bring the solution back as a CIF, and start its Rietveld fit from `ref.fitted_instrument`, which holds the zero shift and the peak shape this fit found.

## See also

- [Peak lists for indexing](../reference/peaks.md) covers `pick_peaks`, `fit_peaks` for lines you name, and whether a list can be indexed.
- [The indexing search and its result](../reference/indexing.md) gives every `index_pattern` argument, the engines, the presets and each candidate's fields.
- [The extinction symbol](../reference/extinction.md) gives what the screen takes and returns.
- Tutorial 03, `examples/tutorials/03_peaks_indexing_pawley.py`, indexes a synthetic aragonite pattern that reaches the `high` grade, and 03b shows the same search abstaining on a shorter scan.
- [The GUI's workflows](../reference/gui-workflows.md#peaks-and-indexing) runs the same steps in the Peaks and indexing workflow.
