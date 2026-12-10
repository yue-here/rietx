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
1. trigonal  a 9.375  c 6.890  V 524 Å³  Z 1.14  indexed 126/130  Pawley Rwp 0.183  low
   caveats: fom_panel_disagrees
2. hexagonal a 9.375  c 6.890  V 524 Å³  Z 1.14  indexed 126/130  Pawley Rwp 0.183  low
   caveats: engines_disagree, fom_panel_disagrees
3. trigonal  a 9.375  c 6.902  V 525 Å³  Z 1.14  indexed 118/130  Pawley Rwp 0.323  low
   caveats: engines_disagree, fom_panel_disagrees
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
The third row is the same cell with c 0.2 % longer.

`Z` is `CellCandidate.formula_units`, the number of formula units the formula's volume estimate fits into the cell.
The true cell holds two and reads 1.14.
An ionic crystal packs tighter than the estimate, and a correct inorganic cell reads 0.4 to 0.9 of its true Z, so do not drop a cell because this number is not a whole one.

`best_or_none()` returns a cell only when exactly one candidate reaches the `high` grade.
Here every candidate grades `low`, so it returns `None`.
That is the usual first answer on laboratory data.
Never take `candidates[0]` because it is ranked first.
Read the caveats instead.

## Read the caveats

[The confidence gate](../reference/indexing.md#the-confidence-gate) sorts caveats into two kinds.
A refuting caveat is evidence against the cell, or evidence that the data cannot choose between cells.
A capping caveat holds the grade below `high` without speaking against the cell.
Act on the refuting ones first.

`engines_disagree` caps.
It says some search engine did not find this lattice, and the first row, which all three engines found, does not carry it.

`fom_panel_disagrees` refutes, and every candidate in the run carries it.
It says the figures of merit, the numbers that score how well a cell matches the peak list, put different candidates first.
For each member, print its value for the first row, its best value over all twelve rows, and the rows that hold that best:

```{literalinclude} ../../../examples/guides/indexing.py
:language: python
:start-after: "# guide: panel start"
:end-before: "# guide: panel end"
```

<!-- output of examples/guides/indexing.py -->
```text
m20                         row 1  18.646  best  32.507  at rows [9, 10]
f_n                         row 1  23.514  best  38.746  at rows [9, 10]
indexed_fraction            row 1   0.969  best   0.977  at rows [11, 12]
indexed_intensity_fraction  row 1   0.993  best   0.993  at rows [1, 2]
predicted_seen_fraction     row 1   0.651  best   0.651  at rows [1, 2]
m_rev                       row 1   8.272  best  10.093  at rows [3]
m_sym                       row 1  95.577  best 240.751  at rows [10]
9. trigonal a 9.381  c 6.888  V 525 Å³  found by trial_error
   caveats: engines_disagree, geometric_ambiguity, fom_panel_disagrees, not_validated
11. trigonal a 9.383  c 13.777  V 1050 Å³  found by dichotomy, trial_error
   caveats: engines_disagree, geometric_ambiguity, fom_panel_disagrees, not_validated, supercell_refuted
```

The members put four different lattices first.
Two members prefer the first lattice.
`m20`, `f_n` and `m_sym` prefer the lattice of rows 9 and 10, a cell within 0.1 % of the first that one engine found.
`m_rev` prefers row 3, the first cell with c 0.2 % longer.
These four members read only the 20 lowest-angle lines.
`indexed_fraction` prefers rows 11 and 12, the first cell with c doubled.
A cell twice the volume predicts more lines, so it can index a larger share of the observed ones.
Its `supercell_refuted` caveat says the extra lines it predicts are seen no more often than chance.
[The figure-of-merit panel](../reference/indexing.md#the-figure-of-merit-panel) gives what each member asks and what it cannot see.

The validation fits hold each candidate's cell fixed, and they side with the first cell.
The third row's fit reaches Rwp 0.323 against the first's 0.183.
Rows 9 and 11 have no validation fit, and their `not_validated` caveat says so.

So the caveat records rivals that are the first cell moved by under 0.2 %, or the first cell doubled with its extra lines refuted.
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
Rwp 0.090
phases.0.cell.a  9.37092(12)
phases.0.cell.c  6.88532(11)
unmatched observed peaks 12, on a drawn peak's flank 10
the others at [129.1, 129.2]
```

This fit refines the cell, which the validation fit held.
Its plan and background differ from the validation's too, so its Rwp of 0.090 does not compare with the validation's 0.183.

`FitReport.unmatched` lists each observed peak that no calculated reflection explains.
Ten of the twelve sit on the flank of a peak the fit draws, where a misfit of peak shape leaves its residual.
The other two are within a degree of the scan's end at 130°.
A wrong cell, or a second phase, would leave whole peaks away from any drawn one.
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
P - c -  ΔBIC  +3576.6  refuted   5 space groups
P - - c  ΔBIC  +4970.6  refuted   5 space groups
P - c c  ΔBIC  +6903.7  refuted   2 space groups
P 31 - - ΔBIC +10632.6  refuted  10 space groups
P 61 - - ΔBIC +10632.6  refuted   4 space groups
best_or_none: None
P 63 - - holds P 63, P 63/m, P 63 2 2
```

The screen fits a Pawley model for every class the lattice admits and compares them by ΔBIC (the change in the Bayesian information criterion against the class with no absences, lower is better).
Five classes are refuted, each by intensity at positions it forbids.
`P 63 - -` leads, with one condition, 00l present only for even l.
It leads `P - - -`, the class with no absences, by 17.3, short of the 19.3 the screen calls decisive, so `best_or_none()` returns `None` and [`EXTINCTION_SYMBOL_AMBIGUOUS`](../reference/diagnostics-indexing.md#extinction_symbol_ambiguous) names the positions where the two classes differ.
They are (0 0 5) at 68° and (0 0 7) at 103°.
Counting longer at those two positions would settle it.

No counting time separates the three members of `P 63 - -`, since they predict the same reflections at the same positions.
Choose among them with chemistry, or carry all three into a structure solution.
Pass the one you choose as `space_group=` to `structure_from_candidate` for the next fit.
Fluorapatite's published group, P 6₃/m, is one of the three.

## See also

- [Peak lists for indexing](../reference/peaks.md) covers `pick_peaks`, `fit_peaks` for lines you name, and whether a list can be indexed.
- [The indexing search and its result](../reference/indexing.md) gives every `index_pattern` argument, the engines, the presets and each candidate's fields.
- [The extinction symbol](../reference/extinction.md) gives what the screen takes and returns.
- Tutorial 03, `examples/tutorials/03_peaks_indexing_pawley.py`, indexes a synthetic aragonite pattern that reaches the `high` grade, and 03b shows the same search abstaining on a shorter scan.
- [The GUI panel by panel](../reference/gui-guide.md#indexing) runs the same steps from the Peaks tab.
