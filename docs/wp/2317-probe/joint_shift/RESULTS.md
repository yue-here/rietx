# What a stop on single shifts leaves behind, and what three stricter readings cost (#2721)

WP-2317, measured 2026-12-31. Windows 11, AMD 12-core shared with other sessions, Python 3.12.16,
rietx 1.16.0.dev0 at `534f4ba3c5`, `[dev]` venv, compiled tier on. All data are development data.
Nothing in `src/` changed: `arms.py` patches the reading onto the shipped driver.

## Arms

| Arm | Stops when | Extra cost of the reading, per iteration |
|---|---|---|
| shipped | the largest single shift over its esd is under 0.1 (R6) | one eigendecomposition |
| joint | √(ΔᵀAΔ/χ²_red) < 0.1 | one matrix-vector product, and no eigendecomposition |
| joint/√p | the same over √p, p the free parameters | as joint |
| fall | shipped holds, and the step's predicted fall in χ² is under 0.1 % of χ² | shipped's, plus one matrix-vector product |
| ref | no shift test, last stage at `ftol` 1e-12 | |

Every arm caps χ²_red at 1, as shipped. All need the undamped step the driver already solves. In ms
at 7 000 points (`cost.py`, best of 7 on a busy machine):

| free parameters | A = JᵀJ | undamped step | shipped's reading | joint | predicted fall |
|---|---|---|---|---|---|
| 18 | 0.20 | 0.26 | 0.11 | 0.004 | 0.006 |
| 40 | 0.57 | 0.54 | 0.25 | 0.004 | 0.005 |
| 117 | 4.6 | 8.9 | 5.5 | 0.004 | 0.006 |

So an arm's cost is the iterations it adds.

The joint shift bounds every single ratio only where every column has a gradient. A shift along a
column with none reads infinite in the shipped test and 0 in the joint one, so a built joint test
would keep the shipped one beside it. No case here met that.

## #2721's own fit (`issue2721.py`)

| start | arm | χ²_red | last stage's iterations | evaluations | esd of the scale |
|---|---|---|---|---|---|
| B = 0.7 | shipped | 1.2067 | 2 | 4 | 0.0449 |
| | joint | 1.0608 | 4 | 6 | 0.0311 |
| | joint/√p | 1.0608 | 3 | 5 | 0.0310 |
| | fall | 1.0608 | 3 | 5 | 0.0310 |
| | ref | 1.0608 | 12 | 14 | 0.0311 |
| the truth | shipped | 1.0624 | 2 | 4 | 0.0310 |
| | the other three | 1.0608 | 3 | 5 | 0.0311 |

## R6's bench (`measure.py`, `results/`)

Evaluations of the whole fit, and in brackets the last-stage solves' iterations.

| Fit | shipped | joint | joint/√p | fall | ref |
|---|---|---|---|---|---|
| SRM 660c | 69 (9) | 69 (9) | 65 (5) | 69 (9) | 78 (18) |
| fluorapatite | 38 (7) | 38 (7) | 36 (5) | 38 (7) | 49 (18) |
| NAC | 47 (8) | 48 (9) | 46 (7) | 47 (8) | 57 (18) |
| cpd-1a | 145 (9) | 146 (10) | 141 (5) | 145 (9) | 171 (35) |
| Nb₁₈W₁₆O₉₃, structural | 104 (1) | 104 (1) | 104 (1) | 104 (1) | 129 (26) |
| Nb₁₈W₁₆O₉₃, Pawley to 90° (not one of the five) | 45 (11) | 45 (11) | 41 (7) | 45 (11) | 57 (23) |
| CuCr₂O₄, 17 patterns | 604 (576) | **724** (696) | 383 (355) | 604 (576) | 1713 (1682) |
| cpd-1, 8 patterns | 457 (243) | 428 (235) | 376 (187) | 457 (243) | 557 (314) |

Counts were the same in every repeat. Wall clock in s, arms interleaved, two or three repeats:

| Fit | shipped | joint | joint/√p | fall |
|---|---|---|---|---|
| SRM 660c | 1.1-2.5 | 1.1-1.9 | 1.0-1.5 | 1.1-1.2 |
| fluorapatite | 2.4-2.7 | 2.8-4.0 | 2.1-3.7 | 2.3-2.9 |
| NAC | 1.5-3.6 | 1.5-2.6 | 1.4-1.6 | 1.4-1.6 |
| cpd-1a | 3.4-4.9 | 3.8-8.0 | 2.9-4.5 | 3.2-3.4 |
| Nb₁₈W₁₆O₉₃, structural | 13-16 | 16-17 | 17-18 | 14-15 |
| CuCr₂O₄ | 26-29 | 33-35 | 20-22 | 28-42 |
| cpd-1 | 33-36 | 29-29 | 23-25 | 28-34 |

The spread within an arm is as large as most gaps between arms. Only CuCr₂O₄'s separate.

The worst departure from `ref`, in ref's reported esds, then the largest change of an esd and of χ²:

| Fit | shipped (`fall` is bit-identical) | joint | joint/√p |
|---|---|---|---|
| SRM 660c | 0.006; 0.03 %; 6e-7 | the same | 0.028; 0.14 %; 3e-6 |
| fluorapatite | 0.031; 0.27 %; 4e-7 | the same | 0.117; 1.0 %; 5e-6 |
| NAC | 0.003; 0.02 %; 4e-8 | 0.001; 0.01 %; 4e-9 | 0.004; 0.02 %; 3e-8 |
| cpd-1a | 0.030; 1.8 %; 6e-7 | 0.016; 2.0 %; 5e-7 | 0.096; 5.9 %; 3e-5 |
| Nb₁₈W₁₆O₉₃, structural | 0.012; 0.15 %; 6e-8 | the same | the same |
| Nb₁₈W₁₆O₉₃, Pawley | 0.019; 0.22 %; -1e-5 | the same | 0.079; 0.39 %; 1e-5 |

The series, by family (`families.py`), worst value in esds and worst change of an esd:

| Series | Family | shipped = fall | joint | joint/√p |
|---|---|---|---|---|
| CuCr₂O₄ | main phase's cell | 0.022; 0.6 % | 0.007; 0.6 % | 0.065; 0.7 % |
| | weight fractions | 0.16; 4.8 % | 0.16; 4.8 % | 0.08; 2.3 % |
| | CuO's cell | **4.21**; 12 % | **4.21**; 12 % | 2.56; 6.7 % |
| cpd-1 | cells | 0.028; 1.0 % | 0.039; 0.6 % | 0.072; 4.1 % |
| | scales | 0.027; 1.6 % | 0.015; 1.0 % | 0.088; 5.2 % |
| | weight fractions | 0.027; 1.6 % | 0.015; 1.0 % | 0.091; 5.1 % |
| | profile, shifts, background | 0.14; 75 % (V) | 0.17; 296 % (V) | 0.52; 115 % (V) |

- CuO is about 1 wt% and its cell sits on a flat valley. On the last pattern the shipped chain ends
  0.09 % **lower** in χ² than `ref`, so the 4.21 is two routes along the valley. It is no
  arm's error, and the joint test's 120 extra evaluations do not change it.
- V's esd on cpd-1 belongs to the Gaussian width's floor (#2556). No arm mends it.
- Bond lengths, angles and torsions (`derived.py`), four fits: the worst is 0.018 esd at the shipped
  stop, the same under `joint` and `fall`, and 0.075 under joint/√p.

## How often it bites on real data (`census.py`, `census_bench.py`, `tally.py`)

Every solve ran as shipped. From each stop of the shift test a second solve then went on, on the same
frozen model, at `ftol` 1e-12. The acceptance suites all ran but the indexing one, which is an
hour's search (201 passed, 1 xfailed, 18 min at `-n 4`), and so did the eight fits above. Simulated
fits inside those suites are counted too.

| | acceptance | bench | both |
|---|---|---|---|
| stops of the shift test | 241 | 36 | 277 |
| predicted fall over 0.1 % of χ² | 1 | 0 | **1** |
| `joint` would go on | 63 | 20 | **83** |
| joint/√p would go on | 1 | 0 | 1 |
| fall found, median, relative to χ² | 2.7e-7 | 8.6e-7 | |
| fall found, largest but the one hit | 1.9e-5 | 1.5e-4 | |

The bench repeats some acceptance fits. The hit's predicted fall is 4.8e-3 of χ² and the next
largest is 1.7e-5, so any limit between those gives the same answer on all 277. At a limit of 1 % none goes on. The largest joint
shift but the hit's is 0.52, or 0.34 with the reported χ²_red. To first order that bounds every
combination of parameters at those stops, a bond length included.

**The one hit is PowderLine's LaB₆ example** (`powderline_lab6.py`). Its recipe frees a broad
background hump, which is degenerate with the background polynomial.

| arm | χ²_red | evaluations | status | esd of the LaB₆ scale |
|---|---|---|---|---|
| shipped | 0.4592 | 46 | converged | 1.81e-8 |
| joint, joint/√p, fall, ref | 0.4557 | 416 | max_iter, `STAGE_MAX_ITER` | 1.77e-8 (2.3 % smaller) |

No scale or profile value moves by over 0.02 of its esd. The hump and the background polynomial trade
places, each with an esd far larger than its value. With the shift test off and `ftol` at 1e-9 the
stage also runs to its cap, so the shift test ended a crawl here.

**Esds are off elsewhere for another reason.** At 103 of the 277 stops some esd differs by over 1 %
from the second solve's. χ² carries under 0.01 % of that at every stop but the hit. 73 of the 103 are
a Gaussian size or strain near zero, where its own column vanishes (#2556's subject).

**Other stops leave more.** Nine last stages of the acceptance suites, some of them one fit run by several tests, ended on another rule
(`exhausted_fp64`, `ftol_runs`, `slow_descent`) with 0.12-0.40 % of χ² still predicted, eight on the
cpd-1 chain and one on Cr₂WO₆. No arm reaches them.

**A limit of 1 %** (`FALL_REL=1e-2`). `fall` still repairs #2721 from B = 0.7, where the predicted fall
is 12 %. From the truth it stops with the shipped test, at 1.0624. LaB₆, cpd-1a and fluorapatite end
bit-identical to shipped (46, 145 and 38 evaluations). The other bench fits were not run: a looser
limit cannot act where 0.1 % did not.

## What a fall left behind does to an esd (`esd_left.py`, 2027-01-01)

Each fit is solved, moved off its answer until the next step would lower χ² by a known fraction, and its
esds are read there. The move is along the best-determined combination of parameters. Widest change of
an esd over the free parameters, the two signs of the move. "Reported" is `stderr`, which carries the
Bérar-Lelann factor for serially correlated residuals, and "plain" is `stderr_uncorrected`.

| χ² left | #2721's fit, reported | plain | the same with 3.2 times the points, reported |
|---|---|---|---|
| 0.5 % | +0.5, +0.6 % | +0.3, +0.2 % | +0.5, +0.6 % |
| 1 % | +1.3, +1.0 % | +0.5, +0.5 % | +1.2, +1.3 % |
| 2 % | +2.6, +3.0 % | +1.1, +1.0 % | +2.6, +4.1 % |
| 5 % | +10.9, +7.8 % | +2.7, +2.6 % | +27, +17 % |
| 12 % | +43, +54 % | +6.7, +6.6 % | +69, +80 % |

- The plain esd follows √χ², half the fraction. The reported one grows faster, because the factor reads
  the leftover misfit as serial correlation. That factor is most of #2721's 45 %.
- Background points that do not see the parameters dilute the fraction and the esd together, so 1 % left
  means the same on the longer pattern. At 5 % the longer pattern reads wider.
- PowderLine's LaB₆ read wider than this fit: 0.8 % of χ² found, an esd 2.3 % too wide.
- On fluorapatite and 11-BM NAC, 1 % left needs a move of 0.99 and 0.62 esd on one parameter. The 0.1-esd
  test does not pass there, so the case cannot arise. SRM 660c gave no usable reading: one esd differs by
  over 100 % at every fraction, so the stage read there is another fit. The cause was not looked into.

## Reading

- The defect is real on #2721's two simulated peaks. Among 277 stops on the package's own fits it
  appears once, on a fit whose recipe is degenerate, and there it costs a user 2 % of an esd.
- `joint` repairs #2721 and costs 20 % more evaluations on the CuCr₂O₄ ramp and
  brings no cell, scale or weight fraction over 0.02 esd closer.
- joint/√p is looser than the shipped test on an ordinary fit, and moves scale esds by 5 %.
- `fall` repairs #2721 and is bit-identical on the bench. On the degenerate LaB₆ it spends 370 more
  evaluations and changes `converged` to `max_iter`.
