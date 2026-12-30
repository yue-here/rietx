# The extinction symbol

This page gives `determine_extinction_symbol`: what it takes, runs and refuses, the `ExtinctionScreen` it returns with one `ExtinctionCandidate` per extinction class, when `ExtinctionScreen.best_or_none` answers, which forbidden positions count as evidence, and the `ExtinctionPrior` that declares what the chemistry already rules out.

Once a lattice is established, the next question is which reflections are systematically absent.
Only systematic absences reach a powder pattern, so every space group sharing an absence set gives an identical pattern, and the screen answers with a class of space groups rather than one.
The lattice it screens comes from [The indexing search and its result](indexing.md), and the peak list that can seed its widths from [Peak lists for indexing](peaks.md).
How a candidate becomes the phase the screen fits is in [Indexing evidence and the route to a phase](indexing-evidence.md#from-a-candidate-to-a-phase).

:::{admonition} Provisional
:class: warning
Indexing is still being measured against real data, so every name on this page may change in a 1.x release: `determine_extinction_symbol`, the types in `rietx.schemas.indexing` and the helpers under `rietx.indexing.extinction`.
A change is announced in the release notes, and the data contracts a consumer parses do not move with it.
{ref}`provisional-by-declaration` gives the promise in full.
:::

## Running the screen

<!-- api-doc: no-exec — it runs one Pawley fit per extinction class -->
```python
import rietx as rx

screen = rx.determine_extinction_symbol(data, candidate, ins,
                                        two_theta_limits=(15.0, 90.0))
klass = screen.best_or_none()
if klass is not None:
    print(klass.symbol, klass.space_groups)
```

Screening a freshly indexed candidate takes the candidate, the pattern and the peaks it came from in one call.
`IndexingResult.candidates` is the ranked list to choose from:

<!-- api-doc: no-exec — it runs an indexing search and then the screen -->
```python
idx = rx.index_pattern(peaks, data=data, instrument=ins)
screen = rx.determine_extinction_symbol(data, idx.candidates[0], ins, peaks=peaks)
```

| Argument | Default | Does |
|---|---|---|
| `data` | | the `PatternData`, on a 2θ axis |
| `candidate` | | the `CellCandidate` under test; its cell, system, centring and lattice group are used as given |
| `instrument` | | the `Instrument`; the shared profile fit starts from it |
| `peaks` | `None` | a `PeakList`; when the declared Gaussian width disagrees with the list's median FWHM, `W` is seeded from it before the profile fit |
| `two_theta_limits` | `None`, the whole pattern | the range the classes are enumerated over and judged in |
| `k_sigma` | 3.0 (`rietx.indexing.workflow.ABSENT_SIGMA`) | the detection threshold of the absence test, in σ of the intensity integrated over a window of ±½ FWHM |
| `max_classes` | `None` | fit at most this many classes, fewest absences first; a value under 1 still fits one |
| `refine_cell` | `True` | refine the cell first, in a cell-free `pawley_default` Pawley fit that starts again from four more cells when it fits poorly, and screen every class at that cell (`ExtinctionScreen.cell`); `False` holds the candidate's cell |
| `restrict` | `None` | an `ExtinctionPrior`, or its dict, that filters each class's members ([Declaring what the chemistry rules out](#declaring-what-the-chemistry-rules-out)) |
| `cancel` | `None` | a cancel token, read before each class's fit |

Every argument after `instrument` is keyword-only.
Two things raise before anything is fitted: a pattern whose axis is not 2θ, since every step is a whole-pattern fit, and a `restrict` that does not validate as an `ExtinctionPrior`.
A prior declaring none of its three facts is no prior, and the screen records `None`.

Two failures come back as an answer instead of an exception, because every class would inherit them.
When the shared profile fit or the reference fit raises, or the lattice group predicts no reflection in the measured range, the screen returns with `status="failed"`, no candidates, and [`EXTINCTION_SCREEN_FAILED`](diagnostics-indexing.md#extinction_screen_failed) naming the cause.
The `cancel` token is not handed to the profile fit; it is read between class fits, and a cancelled screen returns with `status="cancelled"` and the classes it never reached marked as not screened.

### What the screen runs

Four steps, each on the same pattern and range:

1. One shared profile fit of the absence-free lattice group, as the Pawley validation runs it ([The Pawley validation](indexing.md#the-pawley-validation)): the background, one peak-position parameter, then `W`, then `U`, `V`, `X` and `Y`.
   Every class is then fitted with that instrument frozen, so no class can make up for a missing reflection with a wider neighbour.
2. The reference fit: the absence-free class under the same one-stage protocol as every other class, so all the χ² values compare.
3. One Pawley fit per class, fewest absences first, freeing the background and every declared hump and nothing else, and ending in a closing stage.
   The closing stage computes each peak until 0.1 % of its area is left, where the first pass stops at 2 %, so the tail a neighbour leaves at a forbidden position is in the model step 4 reads.
   A class some of whose forbidden lines cannot be tested gets a second fit: the lattice group less only its testable forbidden lines, which is what the class is scored on.
4. The absence test at each class's testable forbidden positions, read against that class's own calculated pattern: a position carrying intensity the class cannot account for refutes it, with the reflection named.

Each class is scored against the reference by ΔBIC {cite}`schwarz1978` and by Hamilton's ratio test {cite}`hamilton1965`, with the class's testable absences as the parameters removed.
The ranking is a nested comparison and not lowest Rwp, because a class with fewer absences has more reflections and always fits at least as well.
That holds only for fits that minimise χ², so every fit the screen compares is a Pawley fit, and so is the cell-free fit that refines the cell first.
A Le Bail partition hands a weak line in a gap the noise of its whole window, and on a synthetic sweep of 41 space groups at a correct cell the Le Bail screen named a class excluding the true group on 318 of 1082 patterns, against 10 now.
Scoring on the testable lines alone keeps the comparison to the absences the BIC counts: scored on its own fit, a class gained or lost by lines it was never charged for.
[Which parameter to free next](../theory/estimation.md#which-parameter-to-free-next) derives both; the screen takes N as the fitted channel count, `ExtinctionScreen.n_points`.

The candidate's `CellCandidate.system` is taken as given rather than screened again.
When the Bravais screen reported an ambiguity that field is the conservative reading, and classes enumerated in a higher symmetry would be classes the lattice may not have.

### Which classes are enumerated

The classes are derived, never transcribed.
Every space-group setting whose lattice matches the candidate's is enumerated, its absences are computed over the reflections in range, and the settings are grouped by identical absence sets.
Four rules decide which settings take part:

- A hexagonal lattice carries both the hexagonal and the trigonal groups, since the trigonal ones own classes (`P 3 c 1`, `P 31 c`) the hexagonal ones do not; every other system is itself.
- A monoclinic cell's unique axis is read off the cell, the angle furthest from 90°, and `b` when all three are 90°.
- An R lattice is screened in hexagonal axes, so the rhombohedral-axes settings are left out.
- With the axes fixed by indexing, two settings of one group are two hypotheses about this cell, and both are enumerated: `P n m a` and `P m n b` are different classes here.

Two classes differing only outside the fitted range are one class here, which is why `ExtinctionScreen.two_theta_range` is part of the answer rather than a setting.
Each class's representative, the member whose reflections are generated, is the one with the largest Laue group, so the absence-free class's representative is the lattice group itself.

### The cell it is screened at

By default the screen refines the cell before it screens anything: a `pawley_default` Pawley fit of the lattice group with the zero shift and the cell free on every geometry, from a seeded background when the instrument's is the preset's all-zero start (`ExtinctionScreen.prefit_rwp` is its Rwp).
Every class is then screened at that cell, and the classes still differ only in their reflection sets.
The candidate you passed keeps its own cell, so start the next fit from the screened one: `candidate.model_copy(update={"cell": screen.cell})` goes to [`structure_from_candidate`](indexing-evidence.md#from-a-candidate-to-a-phase) in its place.
With `refine_cell=False` a cell error leaves a tan θ position error that the shared fit's one shift cannot absorb, and a line the true class forbids can then show intensity at its position.

How wrong the cell may be before the screen loses the true class depends on the pattern.
The table gives the error up to which the true class still ranked first and was not refuted.
It was measured in December 2026 on three patterns, by scaling a, b and c together in steps of 50 to 250 ppm.
A negative error is a cell too short.
The shift is how far the error at each end moves a line at the top of the fitted range, and the FWHM is the refined peak width there.

| Pattern | True class | FWHM | Cell held | Shift | Cell refined first, one fit | Shift |
|---|---|---|---|---|---|---|
| synthetic P 2₁/c, 15–70° | `P 1 21/c 1` | 0.065° | −550 to +1700 ppm | 0.04°, 0.14° | −2800 to +2600 ppm | 0.22°, 0.21° |
| GSAS-II fluorapatite, 15–90° | `P 63 - -` | 0.11° | −6250 to +3000 ppm | 0.72°, 0.34° | −5750 to +7000 ppm | 0.66°, 0.79° |
| round-robin corundum, 20–90° | `R - c -` | 0.22° | −5100 to +8500 ppm | 0.59°, 0.96° | −5000 to +14250 ppm | 0.58°, 1.60° |

The errors are counted from the cell the pattern was computed with, GSAS's refined cell and the SRM 676a certified cell.
The corundum specimen is not SRM 676a (`tests/data/qarr/corundum.prn`), so that cell is a reference point and not a certified value for this specimen.
The cell-free fit of the default lands 14, 165 and 271 ppm short of those.
On fluorapatite `best_or_none` returns `None` over the whole range, the right cell included, because [one testable line](#on-real-data) is too little evidence.

The last two columns are the range of one cell-free fit.
The default tries four more when the first is poor, and then keeps the true class in front from −1.25 to +1.25 %, −1.5 to +1.5 % and −1.5 to +2.25 %, in steps of 0.25 %.

When the reference fit is [past its bound](#the-reference-fit-is-gated), or a fit raised so that there is none to read, the cell-free fit starts again from four more cells.
They are the given a, b and c times 0.99, 0.995, 1.005 and 1.01, with the angles as given (`rietx.indexing.extinction.PREFIT_RESTART_SCALES`).
The start with the lowest Rwp is the one screened.
`ExtinctionScreen.n_prefit_starts` says how many there were, 1 or 5.
A cell the first fit reads well costs nothing more, and one it reads poorly costs four more fits: typically a minute, and 18 minutes on the slowest pattern measured.
With `refine_cell=False` nothing starts again.

The ranges are three patterns', and no guarantee for another one.
A cell further off can end in a false minimum that fits well enough to pass the bound, and then nothing starts again.
`ExtinctionScreen.relative_cell_change` is the only sign of it: how far the screened a, b and c are from the given ones.
Cells from `index_pattern` were at most 0.18 % off in 31 searches, and the false minima that passed ended 0.6 to 8 % off.

A held cell can pass that bound before the end of its range, and the screen then ranks the true class first and names none.
Corundum does so from about 4500 ppm long, and fluorapatite from about 5000 ppm short.
A held cell past its range can return a wrong class.
On the synthetic pattern a held cell 600 ppm short does so: the shift is 0.05°, three quarters of a peak width, and `best_or_none` returns `P 1 21 1`, which excludes the true group.

On the X-ray pattern of `tests/data/gsas2_pbso4.gpx` at a cell 0.06-0.18 % long, the cell-free fit brings each axis to within 0.014 % of GSAS-II's refined cell.
From an unseeded background it lands on the same cell to 3 parts in 10⁶.
The screen abstains either way: `P c - a` leads the specimen's `P c - n` by ΔBIC 17, under the bar of 2·ln N + d that [When the screen answers](#when-the-screen-answers) sets, and the two differ at only two positions.

### The reference fit is gated

When the absence-free class's own fit has not modelled the allowed lines, every absence test would read that misfit.
`ExtinctionScreen.reference_rwp_net` is that quantity, the weighted misfit over the net signal, taken against the peak picker's background envelope so no fit can move it, and `rietx.indexing.extinction.REFERENCE_NET_RWP_MAX` is the bound, 0.55 on a quantity after Toby {cite}`toby2006`.
The number is measured: right cells that get a class read up to 0.526, and false minima on corundum stop at 0.602.
Above it, at the best of the five starts, the screen still ranks the classes, sets `ExtinctionScreen.status` to `"unreliable"`, says [`EXTINCTION_SCREEN_UNRELIABLE`](diagnostics-indexing.md#extinction_screen_unreliable), and `ExtinctionScreen.best_or_none` returns `None`.
A cell no start can bring back usually lands there rather than on a confident wrong class.
On a synthetic Si pattern at synchrotron resolution the default brings a cell back from 2.5 % short to 2 % long, and a held cell 0.4 % long is already too far.
The cells past those read 0.76 to 0.89 against 0.02 at the true cell.
Real patterns behave the same way.
The round-robin corundum at 1.025 times the SRM 676a certified cell reads 0.70, where the certified cell reads 0.15.
The GSAS-II fluorapatite at 0.98 times its cell reads 0.82, where its own cell reads 0.11.
In both, the best start ends more than 1 % off.
Under the Le Bail pre-fit the screen ran before 1.14, the PbSO₄ X-ray pattern at 0.99 times its index cell was left 0.2 % short and read 0.26, under the bound.
The Pawley pre-fit brings that cell back to within 0.014 %, where it reads 0.12.

`ExtinctionScreen.perfect_fit_rwp_net` is what `reference_rwp_net` would read for a fit that left only the counting noise: √(N/(N+S)), with N the fitted channels and S the weighted net Bragg power, since a background channel's net is that noise.
It is past the bound exactly when S < 2.3 N.
The diagnostic reads the pair: when the perfect-fit value is past the bound too, no cell or model passes it, and the message names two causes it cannot tell apart (weak data, where counting longer helps, or the envelope sitting inside the lines over the range, where it does not); otherwise the reference misfits the data, by the ratio of the two (√(χ²/N)).
On the four real patterns above it is 0.03-0.09, so there S ≫ N and every reading past the bound is misfit.

The envelope has a known weakness where the lines form a continuum, as at high angle in a low-symmetry pattern.
It is a rolling low quantile, and when no window holds a background channel it lands in the tails of the lines, the net shrinks, and a good fit reads worse.
GSAS-II's own Rietveld fit of the PbSO₄ X-ray histogram reads 0.136 against the envelope and 0.128 against its fitted background over 15-60°, but 0.436 and 0.245 over 110-160°.
Over the whole 15-160° range the low-angle lines carry most of the weighted power and the two read 0.155 and 0.138, so the bias matters when the fitted range is high angle or the whole pattern is a continuum.
The perfect-fit value divides by the same envelope and rises with it, so in a continuum a weak-data reading may be the envelope's.
When a reference fit that looks good reads above the bound on a low-symmetry pattern, the envelope is a cause to check beside those the diagnostic lists.

### A container halo

A capillary's amorphous halo is about 1° wide and can sit on a forbidden position, and the screen's background cannot take it: a P-spline is stiff by design.
An undeclared halo there reads as intensity the class forbids, and refutes it.
Declare it as a `HumpComponent` in `Instrument.extra_components` ([How to add a hump to the background](../guides/hump.md)) and fit it in a Pawley fit of the lattice group before the screen, since the screen's own cell-free fit holds it.
The screen refits every declared hump per class, alongside the background, with its width floored at {{ HUMP_MIN_WIDTH_MULT }} instrument widths at its position (`rietx.strategy.staged.HUMP_MIN_WIDTH_MULT`), so a hump cannot narrow onto a forbidden line and explain a real violation away.
A declared peak is not background and stays held.

## The screen

`ExtinctionScreen` has no symbol and no space group of its own, only a ranked list and `ExtinctionScreen.best_or_none`.
Even that returns a class, which lists its space groups, so the type cannot express "the space group is P2₁/c" where the powder can only say "the extinction symbol is `P 1 21/c 1`".

| Field | Holds |
|---|---|
| `ExtinctionScreen.candidates` | the `ExtinctionCandidate` list, ranked as below |
| `ExtinctionScreen.lattice_group` | the absence-free group every class is compared against |
| `ExtinctionScreen.cell` | the cell screened: the refined one by default, the candidate's under `refine_cell=False` |
| `ExtinctionScreen.system`, `ExtinctionScreen.centring` | the candidate's crystal system and centring |
| `ExtinctionScreen.wavelength` | the primary emission line's wavelength, Å |
| `ExtinctionScreen.two_theta_range` | the fitted channels' first and last 2θ, which is part of the answer |
| `ExtinctionScreen.n_classes` | classes enumerated |
| `ExtinctionScreen.n_screened` | classes whose fit ran |
| `ExtinctionScreen.reference_rwp`, `ExtinctionScreen.reference_chi2` | the absence-free class's own fit, the reference model; χ² is the raw sum Σw·Δ², not divided by N − P |
| `ExtinctionScreen.reference_lines` | distinct lines the lattice group predicts in range |
| `ExtinctionScreen.n_points` | channels in the fitted range, the N of every ΔBIC |
| `ExtinctionScreen.profile_rwp` | the shared profile fit every class inherits its instrument from |
| `ExtinctionScreen.prefit_rwp` | the cell-free Pawley fit, the best of its starts; `None` when the cell was held |
| `ExtinctionScreen.n_prefit_starts` | how many cells that fit started from, 1 or 5; `None` when the cell was held |
| `ExtinctionScreen.relative_cell_change` | the screened a, b and c over the given ones, less 1; `None` when the cell was held |
| `ExtinctionScreen.reference_rwp_net` | the reference fit's misfit over the net signal, the gate's quantity |
| `ExtinctionScreen.perfect_fit_rwp_net` | what `reference_rwp_net` would read for a fit leaving only the noise, √(N/(N+S)) |
| `ExtinctionScreen.prior` | the declared `ExtinctionPrior`, or `None` |
| `ExtinctionScreen.z` | the formula units per cell the member filter used, or `None` |
| `ExtinctionScreen.z_from_density` | the Z the declared density gives on `cell`, not rounded, or `None` |
| `ExtinctionScreen.z_candidates` | with a density and no `z`, every whole Z within the density's tolerance; several is an ambiguity, none a contradiction |
| `ExtinctionScreen.status` | `"converged"`, `"failed"` (no class could be screened), `"unreliable"` (ranked, but the reference fit failed its gate) or `"cancelled"` |
| `ExtinctionScreen.thresholds_version` | the indexing thresholds version that produced the ranking |
| `ExtinctionScreen.diagnostics` | findings about the answer |

The ranking puts refuted classes last and classes never fitted after the fitted ones, then orders by `ExtinctionCandidate.delta_bic`, ties going to fewer absences: an absence you cannot see is not one you may claim.

The screen's diagnostics say what the answer is and why it may not be one.
[`EXTINCTION_GROUPS_NOT_SEPARABLE`](diagnostics-indexing.md#extinction_groups_not_separable) fires whenever the leading class holds more than one space group, as a statement about the physics and not about weak data.
[`LAUE_CLASS_NOT_SEPARABLE`](diagnostics-indexing.md#laue_class_not_separable) fires when its members span more than one Laue class.
[`EXTINCTION_SYMBOL_AMBIGUOUS`](diagnostics-indexing.md#extinction_symbol_ambiguous) gives each reason `best_or_none` abstained, and [`EXTINCTION_PRIOR_APPLIED`](diagnostics-indexing.md#extinction_prior_applied) what a declared prior removed.

### When the screen answers

`ExtinctionScreen.best_or_none` returns the leading class only when all of these hold:

- no class that is not refuted was left without a score, since a `max_classes` cap, a cancelled run or a class fit that raised leaves a question unasked, which must not read as a clean answer;
- the class was fitted and is not refuted;
- it rests on at least one absence the data could test, or is the absence-free class itself, whose claim is that there is nothing to see;
- its lead over the next surviving class strictly exceeds max(10, 2·ln N + d) in ΔBIC, with N the fitted points and d the tested positions where the two classes differ (`rietx.indexing.extinction.DECISIVE_DELTA_BIC` and `rietx.indexing.extinction.SILENT_POSITIONS_UNDECIDED`).

Removing one testable line can buy a class ΔBIC ln N at most, about 8 at a few thousand channels, so a position that shows nothing is worth ln N and no more.
Two such positions never decide, and the d positions where the classes differ carry about d of χ² by chance, so the bar is 2·ln N + d, which grows with N where a fixed margin would not.
When the runner-up is inside it, `EXTINCTION_SYMBOL_AMBIGUOUS` gives the bar and names the tested positions the two classes differ at.
A line seen at one of them settles it.
A position that stays empty adds no more than ln N however long you count, and the neighbours' tails rise over the detection threshold with the counts, so a longer count can test fewer positions.
A wider range or narrower peaks test more.

Otherwise it returns `None`, with the reason in `ExtinctionScreen.diagnostics`.
With a declared prior, only classes it leaves a member in can be returned and the margin is taken to the next such class; a class the prior emptied that the data prefer by the decisive margin makes it abstain.
A returned class still lists every space group it admits, and nothing in the package yields one space group from the data alone.

## One class

| Field | Holds |
|---|---|
| `ExtinctionCandidate.symbol` | the IT-style extinction symbol, derived from the members |
| `ExtinctionCandidate.representative` | the H-M symbol whose reflections were generated, which identifies the class |
| `ExtinctionCandidate.space_groups` | every space group in the class, in IT number order; with a declared prior only the members it admits, possibly none |
| `ExtinctionCandidate.excluded_groups` | the members a declared prior removed; empty without one |
| `ExtinctionCandidate.exclusion_reasons` | for each removed member, the declared facts it fails |
| `ExtinctionCandidate.count_notes` | for each kept member whose orbits cannot hold an element's atoms per cell at the declared Z, the failed count; a statement, since a disordered model shares a site |
| `ExtinctionCandidate.special_positions` | for each kept member at which the declared Z′ is not whole, the special positions a formula unit needs |
| `ExtinctionCandidate.laue_classes` | `space_groups` grouped by Laue class |
| `ExtinctionCandidate.conditions` | the derived reflection conditions, such as `00l: l = 2n`, for a person to check |
| `ExtinctionCandidate.conditions_complete` | `False` when the conditions leave some absence unnamed; the absence set is what the screen uses either way |
| `ExtinctionCandidate.n_lines` | distinct lines this class predicts in range |
| `ExtinctionCandidate.n_absent` | lines of the lattice group this class forbids |
| `ExtinctionCandidate.n_testable` | of those, the ones the data can check; `None` when the class was not fitted or its own fit raised |
| `ExtinctionCandidate.n_present` | testable forbidden positions carrying intensity: the refutation |
| `ExtinctionCandidate.forbidden_hkl`, `ExtinctionCandidate.forbidden_two_theta` | which reflections those are, and where, ° 2θ to four decimals |
| `ExtinctionCandidate.tested_hkl`, `ExtinctionCandidate.tested_two_theta` | every testable forbidden position, one reflection each, so a reader can see where two classes differ; empty before the class is fitted |
| `ExtinctionCandidate.filled_residual_sigma` | the largest residual, in σ, over the forbidden windows a neighbour's tail fills; it refutes nothing, and `None` means no window is filled or the class was not fitted |
| `ExtinctionCandidate.rwp`, `ExtinctionCandidate.gof` | the class's own Pawley fit; infinite when it was not fitted or its fit raised |
| `ExtinctionCandidate.chi2` | the raw χ² the class is scored on: the lattice group less only its testable forbidden lines, which is its own fit when every forbidden line is testable and the reference's when none is |
| `ExtinctionCandidate.delta_bic` | BIC of this class minus BIC of the absence-free reference; negative favours this class, and `0.0` for a class never fitted |
| `ExtinctionCandidate.absences_rejected` | `True` when Hamilton's test finds restoring the forbidden reflections justified, so the absences are contradicted |
| `ExtinctionCandidate.screened` | whether this class was scored: `False` when a cap or a stop left it unfitted, or when its own fit or its scoring fit raised |
| `ExtinctionCandidate.refuted`, `ExtinctionCandidate.refuted_reason` | refuted, and why, naming the first refuting reflection |
| `ExtinctionCandidate.diagnostics` | findings about this class |

Two classes' `delta_bic` values compare directly, since both are taken against the same reference, so their difference is itself a ΔBIC.

A class's diagnostics are about that class alone.
[`EXTINCTION_FORBIDDEN_INTENSITY`](diagnostics-indexing.md#extinction_forbidden_intensity) names the reflections that refuted it, [`EXTINCTION_SYMBOL_AMBIGUOUS`](diagnostics-indexing.md#extinction_symbol_ambiguous) fires on a class none of whose absences could be tested, and [`EXTINCTION_CONDITIONS_PARTIAL`](diagnostics-indexing.md#extinction_conditions_partial) on one whose printed conditions are incomplete.

### The symbol and its members

The symbol is derived from the member carrying the fewest absence-generating elements, with every position that extinguishes nothing written `-`: {`P 63`, `P 63/m`, `P 63 2 2`} is `P 63 - -`.
A monoclinic symbol keeps its `1` placeholders, as in `P 1 21/c 1`.
It is a label rather than a key: for an enantiomorphic pair the choice between the two screw axes is arbitrary, so `ExtinctionCandidate.representative` is what identifies the class and `ExtinctionCandidate.space_groups` is the answer.

The members of one class predict the same reflections at the same positions, so choosing among them is chemistry, and any member can be handed to `structure_from_candidate` for the fit that follows.
Members can also differ in Laue class: `P 6/m` and `P -3 1 m` share `P - - -` on a hexagonal lattice.
They then differ in which reflections are equivalent, which moves the intensity partition inside an overlapped multiplet and no position or absence, so a structure solution that follows runs once per Laue class.

### Which forbidden positions count

`ExtinctionCandidate.n_absent` and `ExtinctionCandidate.n_testable` answer different questions, and the gap between them is usually large.
Three kinds of forbidden position are not observations:

- one outside the fitted range, or with no channel within ±½ FWHM of it;
- one overlapping a line the class still allows, in any emission line, so a Kα2 image on a forbidden Kα1 position is not read as forbidden intensity;
- one whose window this class's own fitted pattern already fills: the model must predict less intensity there than the test's own detection threshold.

The third is why `n_testable` waits for the class's fit, and why it is `None` rather than zero before one.
A window carrying a neighbour's tail measures how well that tail is modelled, not whether the absence holds.
Measured on the corundum pattern over 20–90°: at sham positions 1–3 FWHM from an allowed line, where no reflection of any kind is predicted, the same 3σ test fired on 40–50 % of probes and reached 24.7σ, on the low-angle flank only, which is the unmodelled axial tail.
Requiring the model to be quiet means no error in a neighbour's tail, not even a total one, can manufacture a refutation.

A filled window can still hide a real line, so `ExtinctionCandidate.filled_residual_sigma` gives the largest residual left in one.
It is the observed intensity minus the class's own calculated pattern, summed over the window and divided by that sum's σ.
It can be large for the true class: on 35 measured patterns with a known space group, a residual above 3σ stood against it in 9.
A neighbour the model puts slightly off its place is one cause.
Look at the pattern at the class's forbidden positions before you read a large value as a line.

Only testable absences enter the comparison too.
A class whose extra absences all hide under allowed neighbours would otherwise win on parsimony alone, with no measurement behind it.

Refutation is one-sided by construction.
A class asserts absences, so intensity where it forbids one contradicts it; a class claiming too few absences asserts nothing the data can falsify, and is outranked rather than refuted.
A fit that raised refutes nothing, since a solver failure is no evidence about the absences.
It leaves its class without a score (`screened` is `False`), and `EXTINCTION_SYMBOL_AMBIGUOUS` names the error.
A testable position carrying intensity refutes a class whatever its ΔBIC.
A single refuting position can still be an impurity line rather than a violated absence, so check it against the candidate's unmatched observed lines (`PawleyValidation.unmatched_observed_two_theta`) before dropping the class.

## Declaring what the chemistry rules out

The members of one class give identical patterns, and `restrict` is where the chemistry that chooses among them is declared.

```python
import rietx as rx

prior = rx.ExtinctionPrior(sohncke=True)
print(prior.declared())          # {'sohncke': True}
```

| Field | Holds |
|---|---|
| `ExtinctionPrior.sohncke` | `True`: only Sohncke groups, with no inversion, mirror or glide (an enantiopure chiral compound); `False`: only the others |
| `ExtinctionPrior.centrosymmetric` | `True` or `False`: only groups with, or without, an inversion centre (a second-harmonic signal says `False`) |
| `ExtinctionPrior.polar` | `True`: only the polar groups, whose point group leaves a direction fixed (a pyroelectric response); `False`: only the others |
| `ExtinctionPrior.z` | formula units per cell; with `formula` and `ordered`, removes the groups whose orbits cannot hold that content, otherwise names them |
| `ExtinctionPrior.density` | measured density in g/cm³, which fixes Z through the formula weight and the screened cell's volume; needs `formula` |
| `ExtinctionPrior.formula` | the formula unit, written as a chemist writes it (`"Cu12Sb4S13"`); a fractional count declares a shared site, unless `ordered` |
| `ExtinctionPrior.ordered` | `True`: every site is one element at full occupancy, so a group whose orbits cannot hold the declared content is removed; needs `formula` |
| `ExtinctionPrior.declared` | the method returning the facts actually declared, by name |

Each field is `None` by default, which declares nothing, and each is read off the group's own operators.
A contradictory declaration, `sohncke=True` with `centrosymmetric=True` or `polar=True` with `centrosymmetric=True`, is refused when it is built, and so are a `density` without a `formula` and a `formula` with neither `z` nor `density`.

The prior filters members and nothing else.
Every class is still fitted and ranked on the data, `ExtinctionCandidate.excluded_groups` names what it removed, and `EXTINCTION_PRIOR_APPLIED` reports it, as a warning when it emptied the class the data rank first.
A class the prior empties stays in the ranking, so a declaration the data contradict is visible: a P 2₁/c specimen declared enantiopure gets no chiral answer, because `best_or_none` abstains.

<!-- api-doc: no-exec — it runs one Pawley fit per extinction class -->
```python
screen = rx.determine_extinction_symbol(data, candidate, ins,
                                        restrict={"sohncke": True})
```

On a P 2₁ specimen declared enantiopure, the answer is `P 1 21 1` holding `P 1 21 1` alone, where the data alone leave {`P 1 21 1`, `P 1 21/m 1`}.

### The content per cell

With `z` and `formula`, some element's atoms per cell, Z times its count in the formula, may not sit on whole orbits of a group.
The orbits are derived from the group's operators (*International Tables for Crystallography*, Vol. A, 5th ed., 2002, sect. 8.3.2); a Wyckoff position with no free parameter is one orbit and holds its count once.
This is the test of an ordered model, and the group stays: `ExtinctionCandidate.count_notes` states the failed count.
A disordered alloy written with whole counts (`CuAu`, `Cu3Au`) fails it on its true `F m -3 m`, which a refiner of a disordered alloy would not remove.
Declare `ordered=True` and the group is removed instead, with `exclusion_reasons` saying so.
An element written with a fractional count (`Cu0.5Au0.5`) shares a site and is not counted, unless the model is declared `ordered`.
Then no site is shared, so the fraction belongs to the formula unit, as the `0.5` of `CaSO4·0.5H2O` does, and the element is counted whenever its atoms per cell, count × Z, are a whole number.
Where they are not (`Fe0.95O` at Z = 4 is 3.8 Fe per cell), the element is not counted either way.
Where Z is not a whole multiple of a kept member's general multiplicity (Z′ below one, or 3/2), the member stays and `ExtinctionCandidate.special_positions` names the special positions a formula unit then sits on.
A molecule there must carry that site's symmetry, which nothing declared says, so this is a statement and never an exclusion: a P 2₁ salt at Z = 2 keeps P 2₁/m, with each formula unit on an inversion centre or a mirror.
Where no sum of the group's orbit multiplicities makes Z at all (P 2₁/m at Z = 3), the note says that instead of listing positions.
`ExtinctionCandidate.exclusion_reasons` names the fact each removed group fails.
A `z` with no `formula` has no atoms per cell to count, so it removes no group and names only the special positions, and `EXTINCTION_PRIOR_APPLIED` says so.

A `density` gives Z = ρ·V·N_A / M on the screened cell, `ExtinctionScreen.z_from_density`.
It must sit within {{ DENSITY_Z_TOLERANCE_PCT }} % of the declared `z`, the agreement *International Tables* Vol. C asks of a measured density, or, with none declared, of exactly one whole number, and `ExtinctionScreen.z` is the Z the filter used.
When it sits outside that of the declared `z`, or of every whole number, nothing is filtered by Z, `ExtinctionScreen.density_contradicts_z()` is `True`, `EXTINCTION_PRIOR_APPLIED` is a warning and `best_or_none` abstains.
When several whole numbers fit (above Z ≈ {{ DENSITY_Z_AMBIGUOUS_ABOVE }}), nothing is filtered by Z either, `ExtinctionScreen.z_candidates` lists them, and the screen does not abstain: declare `z` to filter.
A screen that never computed a Z (cancelled, failed) does not say the density contradicts it.

## On real data

On the GSAS-II fluorapatite tutorial pattern over 15–90°, the screen enumerates seven classes and fits all seven in a few seconds.
It ranks `P 63 - -` first, whose members are `P 63`, `P 63/m` and `P 63 2 2`, with one condition, `00l: l = 2n`; every other class but `P - - -` is refuted by named reflections.
`best_or_none` returns `None`.
The class rests on one testable absence, (0 0 5) at 68.0°, since (0 0 3) sits in a stronger neighbour's tail, and one line can move ΔBIC by ln N = 8.2 at most, under the bar of 2·ln N + 1 = 17.5.
`EXTINCTION_SYMBOL_AMBIGUOUS` names that position.
The mirror and the twofold axes that separate the three members produce no absences, so no counting time distinguishes them, and both `EXTINCTION_GROUPS_NOT_SEPARABLE` and `LAUE_CLASS_NOT_SEPARABLE` say so, the last because `P 63 2 2` sits in a different Laue class from the other two.
Declared enantiopure, the same screen ranks `P 63 - -` first holding `P 63` and `P 63 2 2`.

α-Al₂O₃ is certified `R -3 c`.
On the round-robin corundum pattern over 20–90°, with the widths seeded from the peak list, the screen returns `R - c -` = {`R 3 c`, `R -3 c`} at ΔBIC −30.7, with four of its ten forbidden lines testable and all four absent: the certified group listed, never chosen, beside the non-centrosymmetric partner no counting time separates from it.
`ExtinctionScreen.profile_rwp` reads 0.134 there.
Over the whole 5–150° range it returns `R - c -` too, at ΔBIC −58.5 on seven testable lines, with `ExtinctionScreen.profile_rwp` 0.129.

Read `ExtinctionScreen.profile_rwp` before believing a refutation anyway.
Every class is fitted with the shared instrument frozen, so a poor shared fit is a poor screen, and the quiet-model rule bounds what a neighbour can do rather than what a wrong profile can.
Before the screen's fits moved to Pawley, the 5–150° range with the round-robin instrument's declared widths refuted the certified class at four positions and returned `R - - -`, whose members exclude `R -3 c`, at a shared-fit Rwp that did not tell it apart from the 20–90° arm.
Give the screen a range and a width law its profile fit can match, and read `ExtinctionScreen.profile_rwp` to check that it did.

What to do with each answer, as a procedure, is the agent skill's §7e ([For agents](agents.md) says how to get it).
