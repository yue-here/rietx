# A phase's calculated lines

This page gives `calculated_lines`: the lines a phase would put in a pattern on a given instrument, computed without a pattern and without a fit.
It covers what the call takes and refuses, how reflections are joined into lines, and the fields of the `CalculatedLines` it returns and of each `CalculatedLine`.

A line list answers "where would this phase show up, and how strongly?": overlaying a candidate's ticks on a pattern before deciding to add it, or checking whether an unexplained peak could belong to a phase you suspect.
It is the first part of phase identification (search-match), issue #990; scoring a candidate against observed peaks is not part of this release.

:::{admonition} Provisional
:class: warning
Phase identification is under development, so every name on this page may change in a 1.x release: `calculated_lines`, `CalculatedLines` and `CalculatedLine`.
{ref}`provisional-by-declaration` gives the promise in full.
:::

## The call

```python
import rietx as rx

lab6 = rx.Phase(
    name="LaB6", space_group="P m -3 m", cell=rx.Cell.cubic(4.1566),
    atoms=[rx.Atom(label="La", species="La", x=rx.Parameter(value=0.0),
                   y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0)),
           rx.Atom(label="B", species="B", x=rx.Parameter(value=0.1993),
                   y=rx.Parameter(value=0.5), z=rx.Parameter(value=0.5))])
ins = rx.Instrument.bragg_brentano(radiation="CuKa")
lines = rx.calculated_lines(lab6, ins, (15.0, 90.0))
for line in lines:
    if line.strongest.line == 0:     # the Kα1 lines
        print(f"{line.two_theta:7.3f}  {line.relative_intensity:5.1f}  {line.hkl}")
```

| Argument | Default | Does |
|---|---|---|
| `phase` | | a `Phase`, or a `Structure` holding exactly one, which is what `Structure.from_cif` returns for a one-phase file |
| `instrument` | | the instrument the lines are drawn on: its wavelengths, emission lines, polarisation and geometry |
| `two_theta_limits` | | a (low, high) pair of degrees, 0 < low < high < 180; a line is kept when its 2θ lies inside, ends included |
| `merge_width` | `None` | a resolution in degrees 2θ: lines closer than this are joined, strongest first (below); `None` joins only exact coincidences |

The positions and intensities are the forward model's own, the same rows `Refinement.reflection_table` reports for the phase on that instrument ([Exports and derived tables](exports.md)).
So a line sits at its apparent 2θ, with the instrument's zero shift and specimen displacement included, and its intensity carries the multiplicity, |F|² (with anomalous scattering, or neutron scattering lengths on a neutron source), Lorentz-polarisation, the emission-line weight, and any preferred orientation, extinction or absorption the phase and instrument declare.
A fit has nothing to add to these lines, since no parameter is refined.

### Every emission line gets its own lines

Under a Cu Kα doublet each reflection appears at its Kα1 and its Kα2 position, as the refinement's ticks do, so a Kα2 peak in the data is a line of the phase and not an unexplained one.
`CalculatedLine.strongest` gives the reflection behind a line, and its `line` field is the emission line (0 is the primary).

`calculated_lines` raises `ValueError` before any work for a time-of-flight instrument, a phase whose intensities exist only after a fit (`intensities="pawley"`, or a cell-only phase from `lebail_scaffold`), a `Structure` with more than one phase or none, limits outside (0, 180) or not increasing, and a `merge_width` that is not a positive finite number.
After the compile, it raises for a phase whose every line in the limits has zero intensity, since no line can be scaled to 100, and for a phase holding extracted intensities (`intensities="extracted"`) with no value for some reflection in the limits: ask for limits inside the range the intensities were extracted over.
A phase with no line in the limits returns an empty list.

## Lines, not reflections

A line is the set of reflections an instrument draws at one position.
Two kinds of join make one.

### Exact coincidences are joined

Reflections whose d agree in every cell the space group allows are one line on any instrument: LaB6's 221 and 300 (d² = a²/9 for both), or cubic 511 and 333.
The test is exact, in integers, and has no tolerance, so a near coincidence that a different cell would separate is never joined this way.
A `shift` peak equation on the phase or the instrument is the exception: it may read h, k and l, so it can draw two reflections of one d at two positions, and on such a model no reflections are joined this way.
Each is then its own line at its own drawn 2θ, and `merge_width` still joins them when you pass one.
A magnetic phase's nuclear and magnetic shares of one reflection are always one line.

### `merge_width` joins what a peak search would not separate

The strongest line not yet taken takes every other line not yet taken within `merge_width` of it, ties going to the lower 2θ, across emission lines.
So every member lies within `merge_width` of its group's strongest line, a group spans at most twice the width, and a weak line never starts a group that a strong neighbour would have joined.
That is the order a peak search meets them in: the strong peak is found and its weak neighbour hides inside it.
The width is yours to choose, because it is a fact about your instrument and sample, typically a fraction of the peak width you observe.
A merged line sits at its members' intensity-weighted mean 2θ.

## What the list holds

| Field | Holds |
|---|---|
| `CalculatedLines.lines` | the lines, in ascending 2θ; the list itself iterates over them, has a length and takes an index |
| `CalculatedLines.two_theta` | each line's 2θ in degrees, as an array |
| `CalculatedLines.relative_intensity` | each line's intensity with the strongest at 100, as an array |
| `CalculatedLines.phase` | the phase's name |
| `CalculatedLines.wavelengths` | the instrument's emission-line wavelengths in Å, primary first |
| `CalculatedLines.two_theta_limits` | the limits the lines were kept within |
| `CalculatedLines.merge_width` | the width asked for, or `None` |

| Field | Holds |
|---|---|
| `CalculatedLine.two_theta` | degrees: the members' intensity-weighted mean, or their plain mean when every member has zero intensity |
| `CalculatedLine.intensity` | the members' summed integrated intensity, on the phase's own scale |
| `CalculatedLine.relative_intensity` | 100 × `intensity` over the strongest line's in the limits |
| `CalculatedLine.members` | the reflections, as `ReflectionRow` s in ascending 2θ, each with its emission line, hkl, d, multiplicity and \|F\|² |
| `CalculatedLine.strongest` | the row of the strongest reflection, a magnetic phase's nuclear and magnetic rows summed per reflection |
| `CalculatedLine.d` | the strongest member's d in Å; a line joining two emission lines has no single d |
| `CalculatedLine.hkl` | the strongest member's Miller indices |
