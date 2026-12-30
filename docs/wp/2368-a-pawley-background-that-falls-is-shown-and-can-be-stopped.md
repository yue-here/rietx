# WP-2368 — a Pawley background that falls is shown, and a caller can stop it

Milestone: unscheduled · Status: ✅ 2026-12-28 — Part A shipped as `y_background_esd`, and the GUI's Background graph draws it (PRs #2577, #2634); Part B, the argument `pawley_intensity_penalty`, was built, measured and not shipped, ruled by Yue (code in PR #2679; record in PR #2688)
Track: What fires, and what stays silent
Depends on: — (2062 soft: Pawley as the structure-free default widens who meets this)

## Goal

**Part A, the check.** A Pawley result carries a number that says whether the data fix its
background at each angle, so that a background that has fallen can be seen without drawing it.
Two candidates are measured below. Neither is proven, and task 1 chooses.

**Part B, the remedy.** A caller can ask for Wright's (2004) penalty on the size of the Pawley
intensities, `pawley_intensity_penalty`, which keeps the background up. It is off unless asked for, and the weight is the
caller's. **Built, measured and not shipped** (Decisions, item 7): `main` has no such argument.

## Context

**Where it comes from.** The maintainer, 2026-12-10: Pawley must work on patterns with many
peaks up to high angle, and "at the very least" a diverging background must be easy to see.

**The mechanism.** A Pawley intensity is free and bounded at zero. Where reflections are dense,
their sum can imitate a smooth curve lying above the background, so the background can fall at
almost no cost in χ². Wright (2004, p.794) describes it: with a hard limit on negative
intensities the program lowers the background to get more flexible peaks, and fits the noise.

**What rietx says today.** `FitReport.background.absorption` is `None` in Pawley, since its
targets are all force-fixed (WP-1465). The GUI's Background tab draws an esd band
(`gui/background.py::band_esd`, WP-2129) that no API result carries. It marginalises the
intensities, but it includes the P-spline's penalty rows, so it reads 3.6 % on a P-spline
background that is 85 % low. `HIGH_CORRELATION` fires on 73 of the 75 crowded fits below and
names pairs.

### What was measured

2026-12-10 at `68512ac12`, macOS arm64, `[dev]`. [`2368-probe/`](2368-probe/) holds the scripts
and their output. `background_band.py` simulates Poisson patterns whose true background is known:
Nb₁₈W₁₆O₉₃ (COD 2107344) for five crowded cases and LaB₆ for a sparse one, λ 0.7 Å, 3-32° 2θ,
five seeds each, for 75 crowded and 15 sparse fits with a free background. **The limit of it:** one crowded
structure, from rietx's own forward model, with the right profile shape. It shows that the
mechanism exists. It cannot set a threshold or a weight. `stress.py` adds harder cases, a second
crowded structure (H-Nb₂O₅, COD 2107337) among them. No real crowded pattern has been run.

**The harm is in the intensities.** Median of five seeds over the last 3°, in % of the truth.
Every fit converged and was `usable`:

| Case | Background error: Chebyshev 4 / Chebyshev 13 / `auto_background` P-spline | Net Bragg intensity error, same three | … with the true background held |
|---|---|---|---|
| crowded | −29 / −33 / −85 | +240 / +272 / +708 | −1 |
| very crowded (3× the strain width) | −112 / −1050 / −91 | +599 / +5607 / +486 | −1 |
| tall peaks (50× background) | −44 / −87 / −72 | +37 / +73 / +59 | 0 |
| low counts (15 a point) | −65 / −120 / −87 | +524 / +948 / +672 | −20 |
| broad hump | −25 / −38 / −87 | +219 / +324 / +755 | 0 |
| few peaks (LaB₆) | −2 / −0.4 / −8 | +6 / −1 / +35 | −3 |

The cell is not harmed: |error|/esd over the crowded cases has median 0.6-1.0 and worst 3.4-6.0
with a free background, against 0.8 and 4.1 with the true one. Rwp does not tell the fits apart
(crowded: 5.73 % with the true background, 5.68-5.79 % with the fallen ones).

### Part A: two candidates

**1. The esd of the background curve, from the data rows alone.** Every other free column is
marginalised, and the smoothness penalty's rows are left out. The probe's version holds the cell
and widths and uses unit χ². The GUI band keeps the penalty rows ("kept" below) and is scaled by
χ² and the Bérar-Lelann factor.

**2. The shift.** Refit once with part B's penalty at a fixed weight w, and read how far the
background moves.

Ranges over the end of the pattern (last 3° simulated, last 10 % real), in % of the true or
Rietveld background. The stress rows have three seeds:

| Fits | Background error | esd, data only | esd, kept | Shift, w = 0.3 |
|---|---|---|---|---|
| 75 crowded | −11 to −1140 | 8.8 to 7600 | 3.6 to 3300 | 4.3 to 1134 |
| Nb₁₈W₁₆O₉₃, Biso + 8, peaks 50×, P-spline | −68 to −76 | 235 to 305 | 3.5 | **2.7 to 3.5** |
| the same, peaks 500×, Chebyshev 4 | −74 to −91 | 31 to 33 | 41 | **−0.2 to +0.05** |
| H-Nb₂O₅, three backgrounds | −82 to −446 | 45 to 2970 | 4.8 to 792 | 24 to 433 |
| fluorapatite (77 lines), P-spline | −26 to −28 | **3.7 to 4.0** | 1.8 to 1.9 | 6.7 to 7.2 |
| fluorapatite, strain width 0.9, Chebyshev 13 | −1 to −8 | **29 to 34** | 11 to 12 | 1.3 to 5.2 |
| LaB₆, strain width 2, Chebyshev 13 | −1 to +2 | 2.9 to 3.0 | 3.4 to 3.6 | **4.5 to 5.3** |
| 15 sparse (LaB₆) | −8 to +0.4 | 0.5 to 1.7 | 0.6 to 1.3 | 0.6 to 1.2 |
| seven real standards, recipe Chebyshev | −14 to +2 | 0.2 to 2.3 | 2.2 to 11 | −0.03 to 0.6 |
| the same, P-spline | −11 to +5 | 0.2 to **20** | 1.4 to 11 | −0.04 to 0.95 |

Bold marks a reading that misleads. The standards are SRM 660c, corundum, zincite, fluorite,
fluorapatite, 11-BM NAC and a LaB₆ capillary. Their "error" is against a Rietveld background, which
is a reference and not a truth.

- **The data-only esd leads.** It is 8.8 % or more on every fallen niobate fit and costs milliseconds
  (3-233 ms on the standards). Its weakness is false alarms: it follows the flexibility of the
  background as well as the data, so a healthy P-spline on corundum reads 20 %. On "crowded", 4
  terms are 29 % low at 12 %, and 13 terms are 33 % low at 388 %.
- **The kept esd fails on a P-spline**, where the penalty's confidence hides the fall.
- **The shift misses a fall where a few reflections hold most of ΣI².** It costs a refit and needs
  a weight of its own, which is a chosen number.
- **Neither sees a background that is too stiff.** The fluorapatite P-spline row is 26-28 % low with
  the net intensity +371 to +418 %, on a pattern that is not crowded.
- **Both need a level to be quoted against.** A user has neither the truth nor a Rietveld fit, and
  a fallen background is a bad denominator. Counts, or the observed intensity, are candidates.

**A level read off the pattern alone is not a reference.** WP-1130 (🛑) measured arPLS +4 to
+57 % high as peaks crowd.

**Kind.** Rule 1's third kind: report the number and stop. A verdict on it would need a
threshold, which is a trigger (`docs/rulings.md`).

### Part B: which remedy

**Form** (Wright 2004, p.794): χ² = χ²_R + w·χ²_R·ΣI²/ΣI₀². The weight w is dimensionless.
As in Wright, the sums that scale it are computed by the program. In the probe I₀ is each stage's
starting intensities and χ²_R comes from a free fit run first. The paper calls the weight λ, which
is rietx's wavelength, so nothing here does. `band.csv` calls the penalty "ridge".

Net intensity error at the end / over 15-29°, median of five seeds, in %, from a 13-term
Chebyshev (`intensities.py`). "Then held" fixes the background the penalised fit found and refits
without the penalty:

| | crowded | very crowded | tall peaks | low counts | hump | few peaks |
|---|---|---|---|---|---|---|
| nothing | +272 / +32 | +5607 / +256 | +73 / +3 | +948 / +151 | +324 / +32 | −1 / −3 |
| w = 0.1, then held | +89 / +9 | +52 / −1 | +58 / +2 | +101 / +33 | +71 / +12 | −2 / −4 |
| w = 0.3, then held | +30 / −4 | −4 / −17 | +34 / 0 | +19 / −8 | +29 / −2 | −4 / −5 |
| w = 1, then held | −15 / −21 | −39 / −31 | +9 / −3 | −35 / −35 | −12 / −21 | −10 / −8 |
| arPLS curve held + a line | +20 / +38 | +33 / +46 | −4 / 0 | +288 / +140 | +25 / +97 | −5 / −1 |

1. **The penalty cannot stay on for the answer.** Kept on at w = 0.3 it moves the cell by a
   median 3.2 and at worst 17.7 of its esds. Held and refitted: 0.9 and 4.5, like the truth.
2. **No one weight serves every case**, and these weights were scored on the patterns they were
   scanned on. Wright gives no rule (p.798). TOPAS's wiki calls its own 0.01 "a little
   arbitrary".
3. **It does little where it is not needed.** On the seven standards, w = 0.3 then held leaves the
   end of the background within 0.6 points of the plain Pawley one and Rwp unchanged.
4. **Holding an estimated curve is the common defence elsewhere**
   ([practice](../practice.md#the-background-in-a-structure-free-fit)) **and is worse here.** On
   corundum a held arPLS curve ends 48 % above the Rietveld background, and on fluorapatite 20 %
   (Rwp 8.1 → 14.4). The manual already advises against holding an estimate.
5. **It leans on the background underneath.** On the crowded cases at w = 0.3 a P-spline recovers
   5-70 points of a 72-91 point fall (`penalty_shift.txt`, medians).

**Esds are open.** Holding departs from Wright, who reports the penalised intensities with the
*unpenalised* weight matrix (p.795). Esds from a refit at a held background are conditional on
it, so too small where the two trade. The unpenalised matrix belongs to a different estimator.
Coverage over noise seeds decides.

**Two things it does not repair.** With the *true* background held, the cases whose high-angle
peaks are weak still return peaks too narrow: 0.51-0.53 of the true Lorentzian width at 30° on
"crowded", 0.41-0.43 on "very crowded", 0.94-0.97 on "tall peaks", 0.95-1.00 on LaB₆
(`width_at_true_background.py`). Not traced. Wright (p.796) advises taking the cell and peak
shape from low-angle data, which costs no code. And at 15 counts a point the true background
itself gives −20 %, as weights from observed counts would (suspected).

**Seams.** `CompiledModel.build_pawley_restraint` (`model/forward.py`) builds the Pawley rows
every backend assembles through `model/rows.py`. The probe appends a dense n × n identity, which
a 5000-reflection cell cannot afford.

**Data.** Only simulated and public patterns enter the repo.

### Task 1, measured 2026-12-11

At `cdeecfd51`, macOS arm64, `[dev]`. Scripts and output in [`2368-probe/`](2368-probe/):
`real_patterns.py`, `esd_checks.py`, `levels.py`, each with its `.txt`.

**No real crowded pattern is on this machine.** `tests/data`, `rietx-bench` and the local disk
were searched. Three real public patterns the filing did not use were run instead: PbSO₄ from
GSAS-II's CIF tutorial (its lab Cu Kα doublet, 14.5-160°, and its neutron histogram at
1.909 Å, both inside `gsas2_pbso4.gpx`) and Ba₂FeSbSe₅ at 200 K (LLB G4.1, 2.426 Å). The
structure of each is in the repo. "Crowding" below counts the other reflections inside each
reflection's ±2 FWHM interval (Altomare 1995), median over the last 10 % of the range. It is
13 on the probe's "crowded" case, 21 on "very crowded" and 1 on LaB₆. The three real patterns
read 5 to 6, so they are overlapped but not crowded. None is low-count: the background at the
end holds 230 to 2300 counts a point, against 15 in the probe's low-count case.

Pawley, end of the pattern, % of rietx's Rietveld background of the same pattern:

| Pattern, background | Error | esd, data only | esd, kept | Shift, w = 0.3 | w = 0.3, then held |
|---|---|---|---|---|---|
| PbSO₄ X-ray, Chebyshev 6 / 13 / P-spline | −18.7 / −18.5 / −17.1 | 1.6 / 2.4 / 7.5 | 5.5 / 7.8 / 5.8 | +1.0 / +0.7 / +0.6 | −17.7 / −17.8 / −16.5 |
| PbSO₄ neutron, same | −3.2 / −4.4 / −2.4 | 1.7 / 2.7 / 29 | 3.7 / 6.7 / 3.7 | +0.6 / +0.7 / +0.9 | −2.6 / −3.6 / −1.5 |
| Ba₂FeSbSe₅ 200 K, same | −1.2 / −4.6 / +0.4 | 1.4 / 4.6 / 14 | 8.6 / 25 / 6.9 | **+5.4** / +1.7 / +4.5 | **+4.1** / −2.8 / +4.9 |

- **The reference agrees with GSAS-II.** rietx's Rietveld background ends 2.3 % above
  GSAS-II's own converged one on the PbSO₄ X-ray pattern and 2.7 % below on the neutron one,
  with GSAS-II's polarisation (0.7) and Gaussian widths taken from the file. On the X-ray
  pattern every Pawley background ends 17 to 19 % below that reference, while the data-only
  esd reads 1.6 to 7.5 %. An earlier run took the polarisation as 0.5 and divided the widths by
  1e4 alone; its reference sat 8.7 % below GSAS-II's and the Pawley error read 7 to 9 %.
- **The shift fails the acceptance.** On Ba₂FeSbSe₅ with Chebyshev 6 it reads 5.4 %, above
  the 4.3 % of the lowest fallen fit in the filing's table. A false alarm on one real pattern
  already breaks "larger on every crowded fit than on the standards", and no later pattern can
  mend that.
- **Neither check sees the X-ray fall.** On PbSO₄ X-ray the data-only esd reads 1.6 to 7.5 %,
  no higher than on the standards, while the background sits 17 to 19 % low. The shift reads
  under 1 %, and the remedy at w = 0.3, then held, recovers 1 point of the 18. The data fix this
  Pawley background: it is a different answer, not an undetermined one. Drawn, the fall is
  plain: the Pawley curve ends near 180 counts under minima of about 240, and the Rietveld one
  runs along those minima. The kept esd, which marginalises the widths too, reads 5.5 to 7.8 %,
  so a trade with the widths is not what hides it. Not traced further: the peak tails, or
  diffuse scattering under the peaks, which a Rietveld fit leaves in the background.
- **On the crowded mechanism the data-only esd still separates.** With a Chebyshev background
  it reads at most 4.6 % on these patterns and 2.3 % on the standards, against at least 8.8 %
  on every fallen fit in `band.csv`. With a P-spline it reads at most 29 % (PbSO₄ neutron) and
  20 % on the standards, against at least 113 %. A healthy simulated fluorapatite with broad
  peaks and Chebyshev 13 reads 29 to 34 % (filing table), so no threshold separates. The choice
  of the data-only esd was settled and checked blind before the X-ray rerun; the rerun sends it
  to the maintainer (Decisions, item 5).
- **Its level is the observed intensity** (`levels.txt`). A user has neither the truth nor a
  Rietveld fit. As a % of the observed intensity at the end the order holds: at most 3.4 %
  (Chebyshev) and 20.6 % (P-spline) on the real patterns, against at least 11.1 % and 124 % on
  seed 1 of every fallen case. In units of the counting esd it does not hold: "low counts" with
  Chebyshev 4 reads 0.9 σ, Ba₂FeSbSe₅ with a P-spline 5.9 σ. The fitted background is the
  denominator the WP warned against: on "very crowded" it gives 184 to 262 000 %. Settled by
  Claude under the measurement, between the two levels the WP named, should the esd be kept.
- **The remedy can overshoot where nothing fell.** On Ba₂FeSbSe₅ with Chebyshev 6, w = 0.3
  then held puts the background 4.1 % above the Rietveld one (from −1.2 %), and Rwp rises
  4.55 → 4.79 %. With the P-spline it goes from +0.4 % to +4.9 %. On the other seven it moves the
  background 0.6 to 1.8 points towards Rietveld.

**The esd itself** (`esd_checks.txt`):

- Against a brute-force inverse of the data rows' normal matrix: equal to 1e-13 where that
  matrix is well conditioned (LaB₆, condition number 8 to 420). On "crowded" the condition
  number is 1e15, so the matrix has directions the data do not fix. There the esd depends on
  where the pseudo-inverse cuts, and the two disagree by up to 15 %. That regime is the one the
  number exists to flag, and it should read "undetermined" there rather than a value.
- Against the scatter of the fitted background over 40 noise seeds, on LaB₆ where no intensity
  sits on its zero bound: esd/scatter 0.96 to 1.09 in the median, 0.79 to 1.35 between the 5th
  and 95th percentiles of the channels. On "crowded" about 270 of 558 intensities sit on the
  zero bound in every fit, and no seed is free of one. The esd there is 1.3 to 6 times the
  scatter, as the bound cuts the scatter off.
- Cost, on Nb₁₈W₁₆O₉₃ over 5800 points: 0.46 s at 585 intensity columns, 0.78 s at 1151 and
  3.8 s at 2046, against 1.3, 1.6 and 7.8 s for a single solver step. The probe's dense SVD grows
  as the square of the columns. A converged fit at 0.4 Å, with several thousand columns, was
  still running after 25 minutes, so the esd is a small part of any fit that size. A shipped
  version should reuse the factorisation the solver already holds rather than a second SVD.
  On the real patterns above it took 4 to 156 ms.

### Task 2, built 2026-12-12

Part A shipped as `RefinementResult.y_background_esd` (name ruled 2026-12-12, decision 2): the esd
of `y_background` at each fitted channel, in counts, `None` per channel where a direction the
data do not fix reaches it, and `None` whole outside Pawley. `optimize/background_band.py`
holds the one function; the GUI band calls it with every row kept and draws what it drew
(its 23 tests unchanged), and `run_least_squares` calls it with the data rows alone on every
Pawley solve, from the Jacobian the covariance was built from. Manual: equation
`est-background` (`theory/esds.md`) and `reference/derived.md` § The background of a Pawley
fit, with the two blind spots.

**It follows the package's esd convention, not the probe's** (settled, see the handover
entry). The field carries χ²_red and the Bérar-Lelann factor f, as every reported esd and the
GUI band do; the probe used unit χ². Marginalising the cell and widths, which the probe held,
moves nothing: 0.17 % against 0.17 % on NAC, 3.55 against 3.39 on Ba₂FeSbSe₅. The two factors
move a lot on real data and nothing on simulated: f = 8.9 and √χ²_red = 2.85 on NAC, f = 1.07
and 1.09 on "crowded" (`field_check.py`, macOS arm64, `[dev]`).

Over the last tenth of the range, % of the observed intensity (`field_check.py`):

| Fits | Chebyshev | P-spline |
|---|---|---|
| 75 crowded (5 cases × 5 seeds), background 11 to 1160 % low | 11.3 to 11 700 | 163 to 8 250 |
| 15 few peaks (LaB₆) | 0.6 to 2.0 | 1.1 to 1.4 |
| seven standards (recipe background) | 1.4 to 4.9 | 3.3 to 17.2 |
| PbSO₄ X-ray (16-17 % low), PbSO₄ neutron, Ba₂FeSbSe₅ | 4.5 to 18.7 | 18.3 to 64.9 |

Part A's acceptance holds: every crowded fit reads above every standard with the same kind of
background. No real crowded pattern exists to test its second half. No channel came back
undetermined in any of the 114 fits.

**Cost.** One solve pays an eigensolve of its own, since the off-data ridge puts rows below
the data and the data-only matrix differs from the covariance's. On Nb₁₈W₁₆O₉₃ over 5800
points (`field_cost.py`, one LM step): 0.10 s at 585 intensity columns against 0.08 s for the
covariance; 0.71 s against 0.92 s at 1532; 6.0 s against 6.2 s at 2895 (that run overlapped a
test run, so its fit time is not quotable). Computed on every stage it cost 1.1 to 8.9 % of a
standard's Pawley fit, 0.70 s of 7.9 s on the LaB₆ capillary (116 001 points). So `refine`
asks for it on the plan's last stage alone, the solve a result is built from: 0.1 to 1.1 % on
the seven standards, 4.4 % on "crowded" with 13 Chebyshev terms (one run each, macOS arm64).

**Coverage** (`field_coverage.py`, 40 seeds of "few peaks"): the field over the scatter of the
fitted background, per channel, 5th / median / 95th percentile: 1.06 / 1.27 / 1.59 with four
Chebyshev terms (no intensity on its bound), 0.90 / 1.09 / 1.36 with thirteen (18 intensities
on the bound over the 40 fits). The probe's unit-χ² version read 0.96 to 1.09 in the median.
The field carries χ²_red and f, which the probe left out; that they explain the 1.27 is not
measured.

### Part B rows, built 2026-12-20

`CompiledModel.build_pawley_restraint(intensity_penalty=P)` builds Wright's term as rows, P in
χ² units (w·χ²_R, which the caller computes). One row per on-data column c,
√(P/ΣI₀²)·√q_c·I_c, with ΣI₀² over the on-data *reflections* at the stage's start and q_c = Σ
share² over a column's members, so a lattice-merged column (WP-2315) weighs as its reflections
would. At I₀ the rows add exactly P to the sum of squares. Off-data columns keep the ridge and
take no penalty row, as in the probe. The rows sit below the restraint matrix inside the
Pawley-restraint block, so `model/rows.py`'s block order is unchanged and every consumer of the
block's extent follows. They are stored as a diagonal (`PawleyBlock.penalty_cols`,
`penalty_scale`), never as rows of the dense restraint matrix: the probe's n × n identity is
200 MB at 5000 columns, the diagonal 80 kB, and the residual's product drops from n² to n. The
Jacobian writes the diagonal, and `_pawley_tail_pattern` lists it, so the sparse normal
equations above the BVLS cut (WP-2011) see it. No caller: `refine` and `joint` call the builder
with no penalty, so no fit reaches the rows. That stands after Decision 7.

### Part B, the argument, measured 2026-12-28

**None of this code is on `main`** (Decisions, item 7). It is on branch `wp2368-pawley-penalty-argument`, PR #2679,
head `6e1f19db3a`. The six scripts need that branch. `penalty_range.py` asks for no penalty, but it calls `penalty_api.py`, which names the argument.

Windows 11, Python 3.12.16, `[dev,jax]`. Scripts in [`2368-probe/`](2368-probe/), each with its
`.txt`: `penalty_api.py`, `penalty_scale.py`, `penalty_real.py`, `penalty_crowded.py`; and
`penalty_figure.py`, which draws. The weight was 0.3 throughout, fixed before the first run.

`fit(mode="pawley", pawley_intensity_penalty=w)` runs the plan three times: free (χ²_R and ΣI₀²),
penalised (the background), and the answer, with that background held and no penalty.
`strategy/pawley_penalty.py` holds it.

**ΣI₀² comes from the free fit, once for every stage.** The first probe read it at each stage's start.
There one weight ended the background at −10 % in three stages and −17 % at once (organic, seed 1).
From the free fit it ends at −17 % both ways, and within 2.3 points on eight more fits
(`penalty_scale.txt`). So the numbers above, § Part B, are at a slightly stronger penalty.

**Simulated, 50 seeds each**, on two structures the WP had not used, COD 1567181 (P2₁/a, 1206 Å³) and
COD 4003235 (C2cb, 4118 Å³). "5×" and "50×" are peak height over background. Medians over the last 3°,
no penalty → penalty; cell errors in esd, root mean square, penalty / true background held:

| | Background | Net intensity | Cell | Overlap-group sums within 2 esd: none / penalty / true |
|---|---|---|---|---|
| organic 5× | −65 → −13 % | +2663 → +517 % | 1.26 / 1.22 | 100 / 97 / 100 % |
| organic 50× | −272 → −94 % | +1117 → +383 % | 0.83 / 0.75 | 100 / **44** / 100 % |
| hybrid 5× | −36 → −10 % | +1241 → +352 % | 0.89 / 0.73 | 100 / 96 / 100 % |
| hybrid 50× | −41 → −34 % | +141 → +119 % | 0.65 / 0.64 | 100 / 84 / 100 % |
| few peaks (LaB₆) | 0 → 0 % | 0 → −2 % | 0.92 / 0.92 | none overlap |

- **Net intensity: the row passes**, on every one of the 200 crowded patterns.
- **Cell no worse than with the true background held: the row fails, by at most 0.16 esd.** The largest
  error is larger with the penalty on 29 to 31 of 50 seeds in each crowded case.
- **The esds of the high-angle intensities are not honest.** They take the held background as exact. The
  worst sum is 9 esd off (organic 50×). The free fit's esds cover: put around the penalised sums, every
  sum both fits group alike (1436 of 2619) lies within 0.8 esd of the truth. That is Wright's own practice.
- One reflection at a time hides it: 99 to 100 % within 2 esd over the last 3°, since neighbours trade. On few peaks
  the intensities read 0.5 to 0.6 esd low, 88 % within 2 esd over the last 3° against 100 %.

- **Lower down the shares fall too**: 87 to 99 % within 2 esd between 3 and 29°, against 96 to 100 % with the
  true background held.

**Without the penalty, the fall is at the end of the range** (`penalty_range.py`, ten seeds, medians):

| | Fitted to 32°: net over the last 3°, / below 25° / below 20° | Fitted to 25°: net over its own end / whole | Fitted to 20°: same |
|---|---|---|---|
| organic 5× | +2789 / +4 / −1 % | +133 / +11 % | +34 / +3 % |
| organic 50× | +897 / +1 / 0 % | +27 / +2 % | +16 / +1 % |
| hybrid 5× | +1484 / +25 / +5 % | +478 / +37 % | +52 / +10 % |
| hybrid 50× | +141 / +2 / 0 % | +39 / +2 % | +3 / +1 % |

Cutting the range moves the fall to the new end. Fitting the whole range and dropping the end's intensities
does better. `DataSupport.shells` did not place the cut: no shell of a median run fell under half its reflections.
`y_background_esd` reads 286 to 1378 % of the counts on the fits to 32°.

**Real patterns**, end of the background against a Rietveld fit's, no penalty → penalty:

| Pattern | Crowding | Background | `y_background_esd` there, % of counts |
|---|---|---|---|
| WO₃, Cu Kα to 150°, Chebyshev 10 | 28 | −283 → −47 % | 637 |
| acridine form IX, 0.70 Å, Chebyshev 10 + hump | 11 | −2.1 → −2.6 % | 37 |
| ZrP₂O₇ + Si + Al₂O₃, median 8 counts | 1 | 0.0 → +1.2 % | 5.0 |
| PbSO₄ X-ray, three backgrounds | 6 | −18.7 / −18.5 / −17.1 → −17.7 / −17.8 / −16.5 % | § Task 2 |
| PbSO₄ neutron, same | 6 | −3.2 / −4.4 / −2.4 → −2.6 / −3.7 / −1.5 % | § Task 2 |
| Ba₂FeSbSe₅ 200 K, same | 5 | −1.2 / −4.6 / +0.4 → +2.0 / −3.0 / +4.7 % | § Task 2 |

- **Towards the Rietveld background: the row holds on 8 of 12 fits and fails on 4** (Ba₂FeSbSe₅ with 6
  terms and with a P-spline, acridine, ZrP₂O₇). Where the background had fallen far, on WO₃, it comes most of the way
  back. The four that moved away started within 2.1 % of it and moved by 0.5 to 4.3 points.
- **The standards stay put.** Fourteen fits move by at most 0.6 points, the cells by at most 0.09 esd.
- **Part A's second half holds.** Both crowded patterns read above every standard with a Chebyshev
  background (1.4 to 4.9 %).

**Not asked for, nothing moves.** Seven standards in Rietveld, Pawley and Le Bail (21 fits) against
`main` at `6390b26e7e`, compared with ==, on the code after the review's fixes: curves, σ, values, esds, Pawley and Le Bail intensities, status, codes and
the printed result are identical. The committed goldens are pinned to macOS and skip here.

## Decisions for the maintainer

Each comes with its measurement, at the task that needs it.

1. **What a user sees without asking.** Settled by Claude 2026-12-11 under the rulings of
   2026-10-23 ("A number is a record field") and 2026-11-16 (a tuned-threshold verdict becomes
   a field), checked blind: a field on every Pawley result, and no printed line. No threshold
   separates healthy from fallen readings (fluorapatite with Chebyshev 13 reads 29-34 %). If the
   cost on a large cell breaks the per-fit budget, the field becomes a method the caller asks.
2. **The public names** of the check and of the penalty (asked 2026-12-12; ruled 2026-12-12, see
   the second entry of that date): the field is `y_background_esd`, the penalty's argument
   `pawley_intensity_penalty`.
3. **The GUI's Background tab**, whose band looks confident on a fallen P-spline: what it draws
   (asked 2026-12-20, the brief in that day's entry; ruled (a) 2026-12-23: on a Pawley fit it draws
   `y_background_esd`, the esd from the data alone, and no second band).
4. **Real crowded data** (asked 2026-12-11; ruled "go" 2026-12-11, fetched, neither crowded: see
   the second 2026-12-11 entry). Two real crowded patterns and one low-count one,
   public, each with a structure. None is on this machine, and fetching one needs the
   maintainer's permission. The handover entry of 2026-12-11 names candidates.
5. **What Part A promises** (asked 2026-12-11; ruled (a) 2026-12-11, see the third entry of that date), after the PbSO₄ X-ray rerun: a number for a
   background the data cannot fix, or for one that is wrong. The handover entry of 2026-12-11
   carries the brief.
6. **The Pawley band where there is none to draw** (asked 2026-12-23, the brief in the third entry
   of that date; ruled by Yue 2026-12-24, all three as recommended: "Go with your lean"). (1) The
   title line says "No band yet" where the next Refine brings a band. (2) A pending hold shows no
   band, as built. (3) A stretch the data do not fix is a gap, as built.

7. **Whether Part B ships** (asked 2026-12-28, the brief in that day's first entry; ruled by Yue 2026-12-28: "Leave it out."). The
   argument is not on `main`. Two smaller answers waited on it and go with it: whether `SeriesEntry` carries the
   penalty's record, and whether the answer's esds take the background's own uncertainty back.
   **What reopens it**, either one: intensity esds that include the background's own uncertainty and
   cover the truth about 95 % of the time; or a wish for the better background curve by itself.

## Non-goals

- A default penalty on the answer, or a weight chosen from the data.
- A change to `auto_background`'s default. That its P-spline ends 85 % low on "crowded" and 26 %
  low on fluorapatite in Pawley is evidence for WP-2339.
- Le Bail. A finding for a Le Bail background left low was ruled out (WP-1542 Q1, 2026-11-03),
  and WP-2352 owns its false minimum.
- Cutting the range where reflections stop being separable (WP-2344 reports that).
- The narrow widths above.

## Tasks

- [x] Run both candidates and both remedies on real public patterns not used above, and choose
      the number or bring the table: brought, since neither sees the PbSO₄ X-ray fall
      (2026-12-11, § Task 1; Decisions, item 5)
- [x] Two real, public, crowded patterns and one low-count one, none used above, each with its
      source and the structure for a Rietveld reference, named before running anything. Run
      `real_patterns.py`'s measurements on them. Run 2026-12-28 (§ Part B, the argument). Named 2026-12-28,
      before any was run, all three already on hand: crowded, acridine form IX (COD 2242872 in
      `tests/data`, synchrotron, 0.70 Å) and WO₃ (the first scan of the TOPAS tutorial's series,
      Cu Kα to 150°, `tests/local_data.py`); low-count, ZrP₂O₇ with Si and Al₂O₃ (the first scan of
      that tutorial's series, a median of 8 counts a point)
- [x] The check, in one place: `band_esd` moves out of the GUI and both surfaces read it. Verified
      against a brute-force inverse, and against the scatter over seeds where no intensity is on its
      bound. Its cost on a large cell. A flat direction is undetermined, never small; `None` where
      nothing was measured. Decisions 1 and 2, then the surface: built 2026-12-12 as
      `RefinementResult.y_background_esd`, its name ruled 2026-12-12 (§ Task 2)
- [x] The penalty rows in a form that scales with the reflections, frozen per stage. Absent, every
      number is bit-identical; each backend has its row in `tests/test_cross_backend.py`: built
      2026-12-20 as `build_pawley_restraint(intensity_penalty=P)`, a diagonal
      (`PawleyBlock.penalty_cols`/`penalty_scale`), row `pawley_penalty` (§ Part B rows)
- [x] ~~The remedy, recorded on the result: that it ran, its weight, what was held.~~ Its esds by
      coverage of cell and intensity over at least 50 seeds: built 2026-12-28 as
      `fit(pawley_intensity_penalty=w)`, PR #2679 (§ Part B, the argument). **Measured and not shipped**
- [x] Decision 7: whether it ships, and in what form. Two acceptance rows fail as measured (cell, real
      patterns). Ruled 2026-12-28: left out
- [x] Decision 3's build (ruled (a) and built 2026-12-23, PR #2577): on a fit with refined Pawley intensities the
      Background graph's band draws the result's `y_background_esd`. Every other fit keeps today's
      band. Serve the field and do not recompute it. Settle first what the graph shows where the
      field is absent: a reopened project before its next Refine, a channel whose element is
      `None`, and a pending hold (Decisions, item 6). [The review page](https://github.com/yue-here/rietx-review/blob/03c9054f136c384a3abb163e2162f2f7119f1bfe/2368/README.md) has the pictures
- [x] Manual: the equation with its source and its limits. `_audit` rows. One skill reference row.
      Part A's half landed 2026-12-12: equation `est-background` in `theory/esds.md`, the field and
      its two blind spots in `reference/derived.md` § The background of a Pawley fit, one row in
      the skill's `judging.md` § 2 rule 4. The field adds no `_audit` row, being a measurement with
      no threshold. ~~Part B's half~~ is on PR #2679's branch only, since the argument did not ship

## Acceptance

- Part A: the chosen number is larger on every crowded probe fit and every new crowded pattern than
  on the standards fitted with the same kind of background. What it misses is stated in the manual,
  the too-stiff background first.
- Part B, simulated, on a structure not used above: the net intensity error is smaller with the
  remedy than without, and the cell's |error|/esd no worse than with the true background held. On
  the real patterns, the background moves towards the Rietveld one, and the standards stay put.
  **Two rows failed**: the cell (by at most 0.16 esd) and the real patterns (4 fits of 12). Not shipped.
- The penalty not asked for: every fitted number is bit-identical.

```sh
.venv/bin/python docs/wp/2368-probe/background_band.py . /tmp/band.csv
.venv/bin/python docs/wp/2368-probe/stress.py .
.venv/bin/python docs/wp/2368-probe/band_like_for_like.py .
.venv/bin/python docs/wp/2368-probe/penalty_shift.py .
.venv/bin/python docs/wp/2368-probe/standards_band.py .
.venv/bin/python docs/wp/2368-probe/intensities.py .
.venv/bin/python docs/wp/2368-probe/real_patterns.py . /tmp/plots
.venv/bin/python docs/wp/2368-probe/esd_checks.py .
.venv/bin/python docs/wp/2368-probe/levels.py .
.venv/bin/python -m pytest tests/test_pawley.py tests/test_cross_backend.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

Part B's, on PR #2679's branch only:

```sh
.venv/bin/python docs/wp/2368-probe/penalty_api.py . /tmp/cov.json "organic crowded,organic tall,hybrid crowded,hybrid tall,few peaks" 50 5
.venv/bin/python docs/wp/2368-probe/penalty_real.py . 1
.venv/bin/python docs/wp/2368-probe/penalty_crowded.py 3
.venv/bin/python -m pytest tests/test_pawley_penalty_argument.py
```

## References

- Wright, J. P. (2004), *Z. Kristallogr.* 219, 791-802, pp.793-798 and Fig. 4.
- Murphy, K. M. & Topel, R. H. (1985), *J. Bus. Econ. Stat.* 3, 370-379 (abstract read): errors of
  a second step that holds a first step's estimate.
- To ask for: Sivia & David (1994), *Acta Cryst.* A50, 703; David & Sivia (2001), *J. Appl.
  Cryst.* 34, 318; Margiolaki & Wright (2008), *Acta Cryst.* A64, 169.
- `docs/practice.md` § The background in a structure-free fit.

## Handover log

### 2026-12-28 (2nd session) — the penalty is left out, and this WP closes

A Pawley fit whose background falls under crowded peaks now says so, through an uncertainty on its background curve.
The option that would have lifted the curve again was built and measured, and rietx does not offer it. It made the picture better,
but the high-angle intensities still came out two to six times the truth and their uncertainties were too small. The measurements are
kept here, so nobody has to repeat them.

*Ruled.* Yue, 2026-12-28, on Decision 7, whether `pawley_intensity_penalty` ships: "Leave it out."

*Done.* This file, the scripts and their results came over from PR #2679's branch. No code, manual, help or skill text did.
`docs/practice.md` already held Wright (2004) and TOPAS's macro. Its rietx row now names `y_background_esd` and this outcome.

*Where the code is.* PR #2679, branch `wp2368-pawley-penalty-argument`, head `6e1f19db3a`. Decision 7 says what would reopen it.

*Left on `main`.* The penalty rows of 2026-12-20 are still there, tested and with no caller:
`build_pawley_restraint(intensity_penalty=…)`, `PawleyBlock.penalty_cols`, the solver's lines for them and
`tests/test_pawley_intensity_penalty.py`. No public call reaches them. This branch changes documents only, so removing
them is a separate change, and it is Yue's to ask for. A reopened Part B would need them.

*Handed on.* The question from WP-2352, whether Le Bail also fails on these crowded patterns, was not measured. It moved to
[WP-2062](2062-pawley-is-the-structure-free-default.md) § Inherited.

*Checks.* No `/code-review`: the only code is six probe scripts, reviewed on PR #2679, and a two-line repair in `real_patterns.py`.
No fast or full suite: nothing under `src/` or `tests/` changed.

*Next.* Nothing in this WP.

### 2026-12-28 — the penalty is built and measured, and Yue decides whether it ships

A caller can now ask a Pawley fit to keep its background up where reflections crowd. It does part of the
job. On simulated crowded patterns the intensities at the high-angle end come closer to the truth every time,
and are still two to six times the truth. Their uncertainties come out too small. So the option improves the picture more
than the numbers, and whether to ship it is Yue's call. PR #2679 is ready for review and should not be merged before that answer.

*The brief (Decision 7).*

1. **Source.** This WP's Part B, filed after Yue's request of 2026-12-10 that Pawley work on patterns with many peaks.
   Claude wrote the WP. Yue ruled the argument's name on 2026-12-12. The measurements are this session's.
2. **The decision.** Ship `pawley_intensity_penalty`, ship it with the intensity esds withheld or marked, or leave it
   unmerged. It is a new argument on the main call, and its value turns on how people use Pawley intensities.
3. **Why it matters.** Moderate. It touches only a user who types the argument. It decides whether rietx hands that user
   high-angle intensities that look better than they are.
4. **What a user would do with it.** They see a Pawley background dive under crowded peaks. They pass a weight, draw the
   curve, and raise or lower the weight until it looks right, as TOPAS users do with a macro. The curve is then usable as a picture or as a
   start for a Rietveld background. The intensities are not usable at the high-angle end. At weight 0.3 they are 119 to
   517 % too high over the last 3° (141 to 2663 % without). In the middle of the range (15-29°) the excess drops from
   7-161 % to 2-52 %. The cell gains little: its typical error goes from 0.66-1.56 to 0.65-1.26 of its uncertainty. The quoted uncertainty
   of an overlapped group holds the truth within two esds for 44 to 97 % of groups, where 95 % is expected.
5. **What a user can do today.**
   - *Read `y_background_esd`.* It already says the end is not fixed by the data: 286 to 1378 % of the counts on these
     fits, 637 % on real WO₃, against 1.4 to 4.9 % on healthy standards.
   - *Fit the whole range and drop the end.* Without the penalty, the total intensity below 20° is within 5 % of the truth, and
     below 25° within 4 % on three cases and 25 % on the fourth. Nothing is recovered beyond that. Cutting the range before the
     fit is worse, since the fall moves to the new end.
   - *Hold a measured background.* With the true curve held, the same end is −2 to +23 % off and the uncertainties
     cover it. This needs a blank measurement. A Rietveld background needs the structure. Holding an estimated curve
     (arPLS) was off by −5 to +288 % on the first probe's cases.
6. **Options.**
   - *Ship as it is.* The manual and the help say that the uncertainties are too small. A reader of a saved series is not told. Removing it
     later is cheap: no project or history file carries it, only a result a user saved.
   - *Ship with the intensity esds withheld or marked.* Withheld means blank, rietx's usual sign for "not measured".
     It is a small change, and it stops a wrong uncertainty travelling into a structure solution. The intensities stay too high.
   - *Leave it unmerged.* Users keep the three routes above. The code stays on the branch.
   - Dropped: tuning the weight until the rows pass, and a weight chosen by the package, which this WP rules out.
7. **Practice.** Wright (2004) is the only paper found that uses this penalty. He reports uncertainties that include the background's, and
   gives no rule for the weight. TOPAS has it as a user's macro, off unless written. GSAS-II and FullProf have none
   (`docs/practice.md`). Holding the background, as this does, departs from Wright: with his penalty left on, cells moved by up to 18 esd.
8. **Recommendation.** Leave it unmerged for now. This is a lean. The use that would justify it is trustworthy
   high-angle intensities, and it does not give them; for the rest of the pattern, dropping the end already gives a few per cent. If it ships
   anyway, withhold the esds. Three things would change the pick: uncertainties that carry the background's own (Wright's way) and
   cover near 95 %; a real pattern where a user, choosing the weight by eye, gets intensities close to a Rietveld fit's;
   or Yue valuing the better curve by itself, as TOPAS users seem to.

*Done.*
- `strategy/pawley_penalty.py` runs the three fits, `RefinementResult.pawley_intensity_penalty` records them, and
  `fit`, `refine`, a series and a project take the argument. Joint fits, and Rietveld fits holding a Pawley phase, do not.
- Manual (equation `fm-pawley-penalty`, `reference/derived.md` § Keeping the background up, `theory/esds.md`), help, skill row,
  `_audit` rows, schema note. No schema version, project or history format changed.
- The two crowded patterns and the low-count one, named before they ran and already on hand.

*Measured.* § Part B, the argument. Two acceptance rows fail and stand as measured.

*Settled by Claude*, checked blind by a `decision-check` agent, which agreed on all eight. Most open first:
- The answer's esds are kept and labelled conditional on the held background, under the convention for any held parameter.
  Alternatives: withhold them, or Wright's matrix (now part of Decision 7).
- ΣI₀² comes from the free fit and not from each stage's start, so one weight means one thing whatever the plan.
- The argument sits on the call, like `staged=`. A stage field would change a stored format.
- Declared humps and variables tied to the curve are held too. Everything not offered is refused before any work; 0 is no penalty.
- The record holds the weight, the scale, the statuses and the held names. `SCHEMA_VERSION` stays 0.64, which no release carries.
  A joint fit does not take the argument.

*Review.* `/code-review high --fix` found eight, all important; seven are fixed: a background row that a later stage fixes was
left out of the hold; a first fit with no intensity divided by zero; a stage starting from no intensity skipped the
penalty; a stop was recorded as a failure; the run's summary was missing; a profile interval freed the held
background; a series' first-rung bound did not see the two preparatory fits. Declined: the record on `SeriesEntry`, a stored field that
waits for Decision 7.

*Generality.* The `generality-review` agent, in its words per item: 1 `Refinement.fit` default **holds**; 2 `refine` default
**holds**; 3 the series default **weak** ("a series that used the option does not say so in what it returns"); 4 the record
in `OTHER_RECORD_FIELDS` **fails** ("the field's own text describes" an action); 5 the hold **weak** ("Taking the penalty out of
the answer is well supported. Holding the curve as exact has a named dissenter"); 6 the scale from the first fit **holds**; 7 no
rows where that scale is zero **weak** ("The result still reads as if the penalty had acted"); 8 the skill row **holds**.
- To 4: moved to an `action` row, tier `caller`. To 7: the record carries `intensity_sum_free`, 0 where no penalty acted, and both
  fits' statuses. To 1: the refusal no longer names 0.3. To 3 and 5: Decision 7.

*Gotchas.*
- The skill's `judging.md` is at its size budget. The next addition there pays with a cut.
- `real_patterns.py` had `vary = False` in its inputs, which since WP-2341 holds a parameter against every plan. It now sets `None`.

- The generated page `reference/result-fields` is within 50 characters of its 50 000 cap. The next result field splits it.

*Checked.* Windows 11, Python 3.12.16, `[dev,jax]`.
- Argument absent: the 21 fits of § Part B equal `main` at `6390b26e7e` with ==. The committed goldens are pinned to macOS and skip here.
  One coverage seed on all five cases reproduces its first run exactly.
- Fast suite on the tree with that `main` merged: 28 846 passed, 400 skipped, 30 xfailed, 4 failed. The four were registries the
  new type and heading had not joined (feature list, field descriptions, page length). All four are fixed and pass; the whole suite was not run again.
- No slow suite. The default path is bit-identical and no slow test passes the argument, so no slow row should move.
- `tests.reader_output`: no printed text changes.
- Open PRs, by a test merge: with #2533 one new conflict, in `theory/forward-model.md`. #2549 conflicts with
  `main` already, in `docs/contracts/schema.md`, `joint.py` and `refine.py`.

*Next.* Yue's answer to Decision 7. Unmerged: close Part B as 🛑 and keep Part A. Shipped with esds withheld: blank
`stderr` on `ReflectionState` and `OverlapGroup` of such a fit, then merge. The esd follow-up and the `SeriesEntry` field start only on Yue's word.

### 2026-12-27 — a narrow window folds a choice into a drop-down menu

In a narrow window the controls above a graph now stay on one row where they can. A choice such as `Type`
becomes one button that shows its value and opens a menu. This replaces the second row that the entry of
2026-12-24 built. Yue asked for a drop-down on 2026-12-26 and ruled it on 2026-12-27, on pictures of
the Background graph ("Drop down looks good"). PR #2634.

*Done.*
- `next/Choice.svelte` draws a choice as buttons or as a menu button. `lib/foldline.ts` measures the line and
  says which. A choice folds only where that saves a row. Type folds before Band, and Map or Waterfall before
  Observed or Difference.
- WP-2378 had meanwhile solved the same cut on `main` with a second row and fixed-width container queries. In the
  merge the ruled menu wins on Background. Three things of WP-2378's stay: a title line keeps its height with no
  words in it, Type stays enabled while an edit is on its way, and Structure's two rows put the title and ⋯ first.
- Structure's two-row layout now follows the measured rule (`data-wraps`, `data-title-first`). At a fixed width it
  came in at 504 px of graph, while the menu still kept one row there, so 1280 px had both.

*Measured*, one pixel at a time at the default density (chromium). Widths are the window's, with the model panel
beside the graphs. Below 852 px the panels stack and the graphs have the whole width again.

| Graph | First choice folds | Second folds | Two rows |
|---|---|---|---|
| Background | 1382 px, Type | 1212 px, Band | none |
| Structure | 1317 px, Balls or Ellipsoids | | 1278 px and below |
| Peaks | 1254 px, Show | | none |
| series Map | 1335 px, Map or Waterfall | 1297 px, Observed or Difference | 1225 px and below |

So Structure takes two rows below 1279 px, and the Map takes two at 1024 px. With no atoms, Structure keeps "No
atoms" readable, so it folds at 1401 px and takes two rows from 1362 px. A line on two rows beside the model panel has
room for the buttons, so nothing there is folded. No line takes a third row in those windows, and no control is cut down to the narrowest window, 382 px. The Background pictures at 1440,
1366, 1280 and 1024 px match the sheet Yue ruled on.

*Checked.* Windows 11, `[dev]`, Python 3.12, on a local build of the merged tree. vitest 1375 passed, `svelte-check`
0 errors, ruff clean, Vale 0 errors. Every `tests/test_gui_*browser.py`, `test_structure3d_browser.py`,
`test_gui_manual.py`, `test_gui_dist.py`, `test_docs_consistency.py`, `test_no_stale_name.py` and
`test_portability.py`: 416 passed, 11 skipped, 3 failed.
- One was the menu's doing: `test_structure3d_browser.py` waited for the buttons on a line that now shows the menu.
  The test takes either form, and its file passes.
- `test_gui_panel_width_browser.py` missed its bar by 2 px with six workers. It passes alone.
- `test_gui_access_browser.py::test_pasting_the_key_opens_the_window_and_the_browser_remembers` found the key box
  without the focus. It failed twice, and then passed 15 of 15 runs alone here and 15 of 15 on `main`. The branch
  does not touch that page, and the test reads the focus once without waiting.

The two failures of 2026-12-24 in `test_gui_agent_browser.py` did not come back. The full fast selection and the
slow suite did not run.

*Left.* Part B stays open: the remedy, its manual text and `_audit` rows, and the crowded public patterns
(§ Tasks).

*Next.* The remedy, the first open task of Part B (2026-12-20, **Next**). Nothing here waits on the maintainer.

### 2026-12-24 (2nd session) — the Band buttons and "No band yet" are whole in a narrow window

In a window 1280 px wide or narrower, the controls above the Background graph were cut off, and at 1024 px
the three buttons that choose the band's width could not be pressed. A control with no room now takes a second
row. "No band yet" stays whole too. The Structure, Peaks and series Map graphs were cut the same way, and
the same change fixes them. PR #2634.

*Done.*
- `gui/src/next/next.css`: a graph's title line (`.ghead`) wraps once its title is at its narrowest. This is
  the action bar's way, and what `gui/STYLE.md` already implied. The guide now says it, marked inferred.
- `Background.svelte`: the line keeps 5.6em for a state at all times, so no click that brings or removes the
  words moves a control. Under `27.8em + 175px` of room, Type takes the first row and the state stands beside
  Band on the second.

*Measured* (chromium, the simulated crowded project, default density; light and dark agree):

| Window | Graph | Rows | Cut before |
|---|---|---|---|
| 1440 px | 655 px | 1 | nothing |
| 1366 px | 581 px | 2 | "No band yet" |
| 1280 px | 495 px | 2 | "esd"; the words were gone |
| 1024 px | 382 px | 2 | all three Band buttons; the words were gone |
| 760 px, stacked | 716 px | 1 | nothing |

- The second row is 24 px taller. A sweep one pixel at a time found nothing cut on this line from 1440 to 380 px,
  at the three densities.
- Siblings, before: Structure lost its View button at 1280 px and Balls and Ellipsoids at 1024. Peaks
  lost "Peak shape alone" at 1024. The Map lost Show all at 1280 px and Cuts at 1024.

*Checked.* Windows 11, `[dev]`, Python 3.12. vitest 1317 passed, `svelte-check` 0 errors, ruff clean. Every
`tests/test_gui*.py` and `test_docs_consistency.py`, without `slow`, on a local build: 1094 passed, 11 skipped, 3
failed. Two are the known pair in `test_gui_agent_browser.py`, which wait for the page to lose focus. The third,
`test_gui_in_use_browser.py::test_go_to_that_window`, passes when its file runs alone. The three new cases and the
Map's added check fail without the fix. `/code-review high --fix` found nothing. `tests.reader_output` is
unchanged. No heuristic was added. The full fast selection and the slow suite did not run.

*Left.* A long title on Structure still ends in an ellipsis, as the guide rules.

*Next.* The remedy, the first open task of Part B (2026-12-20, **Next**). For the maintainer, not blocking: from
1366 px down the words now cost the graph a second row, where before they gave way.

### 2026-12-24 — the three looks ruled: "No band yet" above a Pawley curve without its band

A Pawley background with no uncertainty band now says so. The words "No band yet" stand above the
graph, at the left, until the next Refine measures the band. Before this a reopened project showed a sunken
curve that looked sure. Decision 3 is finished, and PR #2577 is ready.

**Ruled by Yue, 2026-12-24** ("Go with your lean"), on
[the review page](https://github.com/yue-here/rietx-review/blob/de21d519afed1479f3bddd3f45a7e415e0f38b84/2368/absent/README.md):
1. *No band yet.* Add the words. Built here.
2. *A term held but not yet applied.* No band, as built.
3. *A stretch the data do not fix.* A gap, as built.

**When the words show** (`lib/background.ts:noBandYet`): the model has refined Pawley intensities, a
background term is free, and no finished fit describes the curve. That is a reopened project, a step
reopened from History, or a changed value, an applied hold, a new fit range or a cancelled fit.
**When they do not:**
- The band is drawn, gaps included, or the fit is not a Pawley fit.
- The next Refine would bring no band: no background term is free, or the last fit could not measure it.
- A hold is pending. The line keeps "Preview" alone, as look 2 was drawn. The page did not draw a
  reopened project with a pending hold, and it follows the same rule.
- The window only watches. It never gets a band, so "yet" would be false. The page did not draw this one.
- A refusal or "waiting for the run" takes the place.

The line's tooltip gives the reason, in the words of the one on `Band`.

**On a narrow graph the words give way.** They need 77 px. On the crowded project, whose atom table opens the
model panel wide, the title line has 137 px in a 1440 px window. It has 63 px at 1366, so the words end
in an ellipsis. At 1280 and below it has none, and the words are not seen. The `Band` control is itself cut there, before and
after this change. A stacked window (760 px) has 198 px. This follows `gui/STYLE.md` (Yue, 2026-11-09): the
title gives way before the controls do. "Preview" and the two refusals share the limit. The greyed
buttons and the tooltip on `Band` remain. `/code-review high --fix` raised it as its one finding, and changed nothing.

**Checked.** Windows 11, `[dev]`, Python 3.12, `origin/main` at `18f6499fa` merged in.
- `npm --prefix gui test`: 1317 passed, 3 of them new. `svelte-check`: 0 errors. ruff clean. Vale: 0 errors.
- Every `tests/test_gui*.py`, `test_docs_consistency.py` and the two manual files, on a local build, without
  `slow`: 1173 passed, 11 skipped, 4 failed, all four in browser files this change does not touch. Rerun alone, two
  of them pass. The other two fail again, both in `test_gui_agent_browser.py`, where each waits for the page to lose focus
  (`!document.hasFocus()`), which never happens in this machine's headless
  chromium. Another branch met the same two here, and they came with PR #2537.
- `test_gui_background_browser.py`: 2 passed, one new. It opens a reopened project with real clicks, measures the
  words' ink against their room at 1440 px, and sees them go once the fit is there.
- By eye, light and dark, at 1440, 1024 and 760 px, with and without the band on the simulated crowded pattern.
- `tests.reader_output` is unchanged. No heuristic was added. The full fast selection and the slow suite did not run.

*Next.* The remedy, the first open task of Part B (2026-12-20, **Next**). For the maintainer, not blocking:
whether the state words should keep their width on a graph too narrow for the title line's controls.

### 2026-12-23 (3rd session) — decision 3 built: the band shows what the data alone fix

On a Pawley fit, the Background graph now looks as uncertain as the background is. On the simulated
crowded pattern the band opens where the curve starts to sink, and it contains the true background at
every point of the last tenth. On measured corundum it is about 1.8 times as wide
as before. The cost is that the band belongs to a finished fit. A reopened project draws the curve
without one until the next Refine. PR #2577.

**Built.** `GET /api/background` serves `RefinementResult.y_background_esd` where the model has
refined Pawley intensities, and never recomputes it (`gui.background.fitted_band`). Its header says
which band it is (`band_from`: `"fit"` or `"working state"`). `band_absent` gained `"no finished fit"`. Every
other fit takes the old path. The manual's text is in
`reference/derived.md` § Its band in the GUI. `gui-guide.md` holds one linked sentence, since it is at the
50 000-character page cap.

**The field is there only while the fit describes the curve** (`_standing_fit`). It is gone after a
changed value, an applied hold, a tie or a new fit range, at a step reopened from History, in a
window that only watches, and in a reopened project. Ticking a parameter keeps it.
**A cancelled later fit was the trap**: `result_` stays the earlier fit's while the completed stages have
moved the curve, so serving `result_` alone would draw the old band round a new curve. The guard compares
the result's node with `history._fit_behind(head)`. Its test fails without the guard.

**Settled by Claude**, checked by a `decision-check` that agreed on the first two (it had met the code of the
first, so that one was not fully blind; `docs/rulings.md`, step 3):
- No standing fit draws no band, greys the buttons and gives the reason in the tooltip on `Band`.
  Grounds: the shape `band_absent` already has. The alternative, the old band, is what decision 3 dropped.
- The dist is not in this PR. Grounds: `gui/CLAUDE.md`, with `GUI_DIST_PUBLISH` on, so `publish`
  rebuilds `main` after the merge. Until then `main` serves the new route to the old page.
- The tooltip writes sizes in plain digits (±13000), through `plainFigures`.

**For Yue: three looks**, each built in its plainest form. Source: this task's three absent cases, found by
the previous Claude session. They come to Yue because a user sees them. The page with
pictures: https://github.com/yue-here/rietx-review/blob/de21d519afed1479f3bddd3f45a7e415e0f38b84/2368/absent/README.md
1. *No band yet.* Built: grey buttons and a tooltip. Alternative: also the words "No band yet" on the title
   line. Lean: add the words. Without them a reopened crowded fit shows a sunken curve that looks sure, and
   that case is the band's purpose. A longer sentence does not fit at 1440 px.
2. *A term held but not yet applied.* Built: no band, since applying the hold drops the fit it came
   from. Alternative: keep the last fit's band. Lean: as built, because the title line says `Preview` and the
   old band previews nothing.
3. *A stretch the data do not fix at all* (`None` in the field). Built: a gap. Alternative: the band at full
   height. Lean: as built, absent where nothing was measured. No real fit here has such a stretch, so its
   pictures are staged.

**Measured** (Windows 11, `[dev]`, Python 3.12, real clicks in headless chromium). The served band equals the
field exactly on corundum, on corundum with an 8-term Chebyshev, and on "crowded" seed 1. Over the
last tenth ±3 esd is 12.3 counts on a background of 22.7 for corundum, and 6400 on 26 for the crowded fit. Both
pictures match option (a) on the review page.

Gates on this branch, with `origin/main` at `05b436ec1` merged in:
- The touched and named Python test files: 627 passed, 1 skipped, 2 failed. Both failures were the GUI guide
  over its page cap. With the text moved, the manual, docs and background files gave 196 passed, 1 skipped.
- `npm --prefix gui test`: 1293 passed. `svelte-check`: 0 errors. ruff clean. Vale: 0 errors.
- Eight `*_browser.py` files against a fresh local build: 108 passed, 10 skipped, 1 failed. The failure is a
  timing check in `test_gui_refine_browser.py` (a message held 466 ms for 480) with four workers running.
  That file passes alone. The other browser files, the full fast selection and the slow suite did not run.
- `tests/test_gui_background.py` goes from 32 to 40 test functions, and `test_gui_background_browser.py` is new
  with one. CI has no browser, so it skips there.

**Review.** An independent review after the build found no way to draw a stale or misaligned band. It found
two false reasons in the tooltip, both fixed with tests that fail without the fix. Ticking the background
after a fit that held it fixed said no term was free. Setting the project's mode to Pawley after another
fit blamed the data. Both now read `"no finished fit"`. No heuristic
was added and `_audit.py` is untouched, so no generality check is owed. `tests.reader_output` is unchanged.

*Next.* (1) Yue's answers on the three looks; each is a small change to `Background.svelte` or
`lib/background.ts`. (2) The remedy, the first open task of Part B (2026-12-20, **Next**).

### 2026-12-23 (2nd session) — decision 3 ruled: the data-only band

The shaded band on a Pawley fit's Background graph will show only what the data can fix, so a
background that has sunk under crowded peaks looks as uncertain as it is. Yue ruled option (a) on
2026-12-23 ("go with your leans"), after asking what the band measures and why today's is narrow,
and called the warning on the crowded fit useful. Option (c), both bands, is dropped: it keeps the
narrow band that misleads. Nothing is built.

What the answer rested on, for the manual's paragraph: the band is ±3 esd of the curve, a
precision and not a distance from the truth. Today's counts the smoothness penalty as evidence, and
on a crowded pattern the penalty alone holds the curve. The data-only band is wide where the data
do not fix the background. Its width is no estimate of the error, and a narrow one is no proof the
curve is right (PbSO₄: 16-17 % low at an esd of 4.5-6.3 %).

*Next.* Decision 3's build, starting with the three absent cases its task names. A choice among
visible options there goes to Yue with pictures. Then the remedy.

### 2026-12-23 — decision 3 drawn: a review page with today's band, (a) and (c)

The maintainer can now choose the Pawley background band from pictures. **The choice waits on
the maintainer**, and nothing in the product changed. The page is
[2368 in rietx-review](https://github.com/yue-here/rietx-review/blob/03c9054f136c384a3abb163e2162f2f7119f1bfe/2368/README.md). It shows today's band, option (a) and
option (c) on two fits, each refined in the real GUI: measured corundum with an
`auto_background` P-spline, and seed 1 of the probe's "crowded" case. Options (b), (e) and (f)
are in words, and (d) is dropped there in one line.

**Measured, the healthy fit like for like** (`band_like_for_like.py` and its `.txt`, Windows 11,
`[dev]`, Python 3.12). Both esds come from one Pawley fit, on the last solve's own columns, as a %
of the fitted background. This is the number the brief of 2026-12-20 said was missing.

| One esd, median over the channels | Every row (today) | Data alone (a) | Ratio |
|---|---|---|---|
| corundum, whole range | 5.0 % | 9.2 % | 1.8 |
| corundum, last tenth | 7.7 % | 17.6 % | 2.3 |
| seven standards, whole range | 0.6 to 5.0 % | 1.0 to 9.2 % | 1.6 to 1.9 |
| seven standards, last tenth | 1.3 to 7.7 % | 1.8 to 17.6 % | 1.6 to 2.6 |
| "crowded" seeds 1 and 2, last tenth | 25 to 28 % | 7400 to 8100 % | about 290 |

**What the pictures show**, at ±3 esd. On corundum (a) is wider and bumpier, and it leaves the top
of the graph only in the last degree. On the crowded fit the true background over the last tenth
is about 205 counts and the fitted one 26. Today's band there is ±22 counts and contains the true
background at no channel. Under (a) it is ±6400 counts, off the graph from about 24°, and contains it at every
channel. The options differ visibly at the page's size on the crowded case. On corundum the
zoom is needed. The page recommends (a), and the pictures strengthen the lean. (c) wins if
corundum's wider band reads as alarming.

**For whoever builds (a): serve the result's field. Do not recompute it in the route.** The
GUI's working table frees `instrument.profile.u`, `.x` and `.y` on corundum, and the last solve
had held them. Recomputed on the working table, the data-only esd reads 248 % over the last
tenth, against the field's 17.6 %. The same three columns take today's drawn band from 7.7 to
13.2 %, so corundum's drawn band widens by 1.3 there. Two gaps follow from serving the field:
a reopened project has no result until the next Refine, and a pending hold (`?hold=`)
cannot move a stored number. Neither is designed.

**How the pictures were made.** A local patch to `gui/session.py` and `next/Background.svelte`
served and drew the second array. It was never committed. Page, probe script and this file are
the whole change. PR #2530.

*Next.* The maintainer's answer on decision 3, then its build. Part B's remedy does not wait on
it (2026-12-20, **Next**).

### 2026-12-20 — Part B's penalty rows built; the GUI band goes to the maintainer

The package can now add Wright's penalty on the size of the Pawley intensities to a fit's
residual, cheaply enough for a cell with thousands of reflections. Nothing a user calls reaches it
yet: the option a caller passes, the procedure around it (fit with the penalty, hold the
background, refit without it) and its esds are the next task. The GUI band question (decision 3)
was put through the decision funnel and goes to the maintainer, with the brief below. Part B
does not wait on it.

**Done.** `build_pawley_restraint(intensity_penalty=P)` and its rows (§ Part B rows, built
2026-12-20); the Jacobian's diagonal and the sparse tail pattern; `tests/test_pawley_intensity_penalty.py`
(7 tests); the `pawley_penalty` row of `tests/test_cross_backend.py`. Review: `/code-review high
--fix` ran but reviewed another PR's diff (WP-2385's), so a fresh Opus reviewer read this
branch's diff instead. It found no defect. It confirmed every reader of the row block takes its
extent from `model/rows.py`, and that a joint fit gives the rows √w_h like the ridge. On the
mixed Rietveld + Pawley state, the penalty's sum of squares at I₀ was 7.000000000000001 for
P = 7. Its one note was adopted: the rows are now skipped where every on-data intensity sits on
`LEBAIL_INTENSITY_FLOOR`, as the group rows are, instead of on an exact zero. The `### Inherited`
note from WP-2352 stays: Le Bail on the crowded fixtures is still unmeasured, and it is outside
Part B.

**Measured** (Windows 11, worktree `[dev]`, no jax or torch). Fast selection, through
ghostshift's suite queue: 18908 passed, 613 skipped, 31 xfailed in 13.1 min, started once the
queue found no other suite running. The branch adds 15 cases (7 new tests, 8 cross-backend
cases). No baseline was measured here, so CI shows the exact +15. The 7 new tests take 0.12 s
together (this run's junit). The cross-backend row runs `fd`, `numpy+fp32` and the FD-oracle
test here. Its `jax`, `torch`, `jax+fp32` and `torch+fp32` cases skip for want of the backend,
so the traced path (`PawleyBlock.penalty_rows` through a frozen dense map) is checked by CI's
`[dev,jax]` job and the nightly `[torch]` job, not locally. `tests.reader_output`: exit 0, printed text unchanged.

**Settled by Claude** (checked blind; the checker picked the same in each case):
1. The rows sit inside the Pawley-restraint block, below the restraint matrix, and not in a new
   block. Grounds: the off-data ridge is the same kind of row and sits there, and a joint fit
   then weights them per pattern with no new code. Alternative: a `pawley_penalty` block, which
   needs edits at five named sites in `least_squares.py`.
2. ΣI² runs over reflections, so a merged column's row carries √q_c. Grounds: Wright's sum is
   over reflections, and only this form leaves a reflection's penalty the same whether rietx
   merges its column or not. Alternative: per column, as the probe did; it penalises a column
   of n equal members n times Wright's amount. The probe's crowded cases merge nothing, so
   its numbers hold for both.
3. Off-data columns take no penalty row. Grounds: every Part B number was measured that way,
   and the ridge already restrains them. Alternative: penalise every column (unmeasured).
4. The builder takes P = w·χ²_R in χ² units. Grounds: it cannot see the free fit χ²_R comes
   from, and its sibling arguments are final weights. Alternatives: (w, χ²_R), or w alone with
   χ²_R read off the current model, which is wrong on any later penalised stage.
5. The manual equation waits for the remedy. Grounds: this WP's task line defers it, its limits
   are the remedy's, and Wright (2004) is not on this machine to check a bib entry against.
   Alternative: the equation now, cited from memory.

**Gotchas for the remedy.** (a) On a first stage I₀ is the compile's flat start, a median
count, not a measured intensity. The probe built the penalty that way and its numbers stand, but
Wright scales by intensities a fit produced: decide, and measure, which I₀ the caller uses. (b)
The checker's rough estimate: the ridge costs about 1 χ² unit for an off-data intensity as large
as the phase's largest, and the penalty about 100 times more for an on-data one. So the off-data
columns may become where the end of the background hides. Read the last FWHM of channels in the
coverage run. (c) `/code-review` launched from a runner forked onto the wrong diff; check the
target it names.

**Decision 3 for the maintainer: what the GUI's Background band shows on a Pawley fit.**

1. *Source.* This WP's Decisions, item 3, written by your session's agent on 2026-12-10 when
   the WP was filed. The 2026-12-12 entry left it open. A ghostshift runner put it through the
   decision funnel on 2026-12-20.
2. *The decision.* Which esd the band on the GUI's Background graph draws when the fit is a
   Pawley fit. It comes to you on two triggers: it is a question about what a GUI screen
   shows (your visual-design trigger of 2026-11-06); the obvious answer would carry your
   ruling 5a from the result field over to the GUI, which widens a ruling; and it reads into
   your WP-2129 ruling 2 of 2026-11-07, "Background bands show where the curve may change
   when terms are held, and may be exaggerated". Its crux is also a value judgement: false
   confidence on a fallen fit against false alarms on a healthy one.
3. *Why it matters.* The Background graph draws the fitted background curve with a shaded
   band around it, at 3, 15 or 60 esd (the switch on its title line). The band answers "how
   far could this curve move?". Today it computes that esd with every row of the fit kept,
   the P-spline's smoothness penalty included. That penalty is a prior that says the curve is
   smooth, and it is confident. In a Pawley fit on a crowded pattern the background can sink
   under a carpet of free intensities at almost no cost in χ². The band then still looks
   narrow, because the smoothness prior holds it, not the data. Measured: a P-spline
   background 85 % below the truth draws a band of 3.6 % of the background. Since
   2026-12-12 every Pawley result carries `y_background_esd`, the esd from the data rows
   alone, which is what you ruled the number should mean (5a: how firmly the data fix the
   background). On the same fallen fits it reads 160 to 8 250 % of the observed intensity
   with a P-spline. So today a person who looks at the GUI and an agent who reads the result
   are told different things about the same fit. Moderate: Pawley is the structure-free
   method rietx leads with, and the GUI is where a person looks at a background.
4. *Aim.* I read your aim as: a person looking at the Background graph after a Pawley fit
   sees a fallen background as uncertain, as the result already says to an agent.
5. *Options.*
   - (a) On a Pawley fit the band draws `y_background_esd`, the data-only esd. Rietveld and
     Le Bail fits keep today's band. What changes: a fallen Pawley background shows a band
     tens to thousands of percent wide. A healthy Pawley fit with a P-spline shows a wider
     band than today too: the data-only esd reaches 17 % of the observed intensity on seven
     real standards with a P-spline, and 4.9 % with a Chebyshev. Today's band on the same
     standards was measured only against the Rietveld background (1.4 to 11 %), so the
     widening is not measured like for like. Cost: the route serves the field,
     one test changes; reversible. Numbers measured (WP § Task 2 and § Part A tables).
   - (b) Keep the band as it is, and say in the GUI chapter that on a Pawley fit it includes
     the smoothness prior and can look narrow on a fallen background. Cost: a paragraph. The
     screen and the result keep disagreeing.
   - (c) Draw both on a Pawley fit: today's band, and the data-only one in a second shade.
     Cost: a second layer and a legend entry. It shows the gap itself, at the price of
     density on a small graph.
   - (d) The data-only esd in every mode. In a Rietveld fit the intensities come from the
     structure and cannot stand in for the background, so nothing falls there, and the
     smoothness prior is a legitimate part of the P-spline estimator. Changes every mode's
     band for no case measured.
   - (e) Keep today's band, and put the data-only esd at the end of the range as a number
     in the band switch's tooltip. Cost: one line of tooltip. The screen keeps a narrow
     band, and the number is there for whoever hovers.
   - (f) Draw no band on a Pawley fit with a P-spline, where today's band misleads. Cost:
     small. It removes a reading rather than correcting it.
6. *Practice.* No program shows an esd band on the background curve (`docs/practice.md`
   § The background in a structure-free fit, surveyed 2026-12-10: TOPAS, GSAS-II, FullProf,
   RIETAN-FP, MAUD). For a penalised spline outside diffraction, the standard confidence band
   keeps the penalty (Wahba's Bayesian band, recall, not re-checked): that is today's band. So
   practice backs today's band as a band on a smooth curve, and has nothing on a curve that
   free Pawley intensities can push down.
   Your WP-2129 ruling 2 says the band shows "where the curve may change". Today's band,
   smoothness prior included, is a faithful reading of that: in the fitted model the prior
   is part of what holds the curve. The data-only band answers a narrower question, where
   the data alone let it move. Choosing (a) reads ruling 2 as meaning the second.
7. *Recommendation.* (a), a lean. The crux is what the band is for on a Pawley fit: "where
   the data let the curve move" (your 5a reading for the field) or "where the smoothing model
   puts it" (today's). In a Pawley fit the failure this WP was filed for is exactly a curve
   the data do not hold and the prior does, so only the data-only band shows it. (b) loses
   there: it leaves a confident band over the fit most likely to be wrong. (c) is the
   runner-up if you want the gap itself visible. What would flip it: seeing a healthy
   Pawley P-spline fit's wider band read as alarming when it is not. That is a visual
   judgement only you can make; a review page with both bands drawn on corundum and on the
   crowded case would settle it.

**Next.** (1) The remedy as a caller's option, `pawley_intensity_penalty=w` (name ruled
2026-12-12): a free fit for χ²_R, the penalised fit with P = w·χ²_R per stage, then the
background held and the plan refitted without the penalty, recorded on the result (that it ran,
w, what was held). Each step is a design call for the funnel; settle them before building. (2)
Its esds by coverage of cell and intensity over at least 50 seeds. (3) The manual equation with
Wright (2004) in `references.bib` from the paper, `_audit` rows for the option's default, a
skill reference row. Decision 3 can land in any order with these. PR #2414.

### 2026-12-12 (2) — decision 2 ruled: the names

Docs and markers only. **Ruled by Yue, 2026-12-12:** the field stays `y_background_esd`, as
built, and Part B's penalty argument will be `pawley_intensity_penalty`. His reason for the
penalty: "Intensity is good. And including the pawley, that will make it easier for agents
probably." The provisional marking is gone from the schema note, the manual, the field's
docstring and this file. *Next:* Part B, under that argument name.

### 2026-12-12 — Part A built: the background's esd on every Pawley result

Every Pawley result now says how firmly the data fix its background, channel by channel, so a
background that has fallen under crowded peaks shows up as a large number without drawing the
curve. On 75 simulated crowded fits whose background fell, the number at the high-angle end is
at least 11 % of the observed intensity with a Chebyshev background and 160 % with a P-spline.
On seven healthy standards it is at most 4.9 % and 17 %. It cannot tell a healthy imprecise fit
from a fallen one, and it misses a background fixed in the wrong place, as the ruling of
2026-12-11 expected; the manual says both. Part B, the penalty that stops the fall, is not
started.

**Done.** `optimize/background_band.py` (the GUI band's function, moved, with a rows switch);
`RefinementResult.y_background_esd` written from the last stage's solve; schema note under
0.63; help entry; `OTHER_RECORD_FIELDS` row; manual equation `est-background` and
`reference/derived.md` § The background of a Pawley fit; skill `judging.md` § 2 rule 4;
`tests/test_background_esd.py` (8 tests); probes `field_check.py`, `field_cost.py`,
`field_coverage.py` with their numbers in § Task 2.

**Measured** (macOS arm64, `[dev]`): § Task 2's tables. Cost after restricting the field to
the last stage: 0.1-1.1 % of a standard's Pawley fit. Coverage on LaB₆: field over scatter,
median 1.27 (Chebyshev 4) and 1.09 (Chebyshev 13). The GUI's 23 band tests pass unchanged.
`tests.reader_output`: printed text unchanged (exit 0). Fast selection (macOS arm64, worktree
`[dev]` venv): 17803 passed, 536 skipped, 31 xfailed, 3 failed. The three were one omission: the
new Theory heading belonged to no entry in `features.py` (added to `esds`), and the GUI's help-key
fixture lacked the new field (regenerated; vitest 1185 passed). All three pass on rerun. The 8
added tests take 0.84 s together.

**Review.** `/code-review high --fix` found that the field needed an audit-table entry and a
help entry (two tests failed without them), that the GUI's result route should exclude the
array, and that a joint fit's `None` was undocumented; all fixed. I then cleared the field
where a cell reset or a collapse restore moves the values after the solve. Declined: the
first solve of a re-solved last stage still pays the eigensolve (cost only), and the GUI band
keeps its whole-band rule (decision 3). The generality judge held the audit entry, the
convention and the last-stage restriction. It found the skill row's minima check misleading
under crowding and the P-spline reading overstated; both reworded.

**Settled by Claude** (checked blind by the `decision-check` agent, which picked the same in
each case):
1. The field carries χ²_red and the Bérar-Lelann factor, as every rietx esd and the GUI band
   do, not the probe's unit χ². Grounds: DESIGN-RULES Rule 5 *Convention*. The alternative
   reads 3-25× smaller on real data (NAC: f = 8.9, √χ²_red = 2.85) and separates healthy real
   patterns from crowded falls more cleanly (3.4 % against 8.0 %, Chebyshev). Under the
   convention healthy real overlapped patterns read up to 18.7 %, above the lowest fall, 11.3 %.
   No threshold is promised, so nothing reads that overlap.
2. Data rows only: the P-spline penalty and the Pawley restraint rows both left out. Grounds:
   ruling 5a's "data rows alone", the probe that was measured. Alternative: keep the Pawley
   restraint rows (unmeasured; they act on splits inside a group, not on sums).
3. A per-channel list, `None` per undetermined channel. Grounds: ruling 5a, Rule 4.
   Alternative: one scalar over a chosen window.
4. Computed on the plan's last stage alone. Grounds: measured cost, 1.1-8.9 % → 0.1-1.1 %.
5. The provisional name `y_background_esd` while decision 2 is open. It blocks a release.

**Not built.** A joint Pawley fit returns `None` (`joint.py` has its own solve); it can fall the
same way. Part B: the penalty rows, the remedy, its record and coverage.

**Decision 2 for the maintainer: the public names.**

1. *The decision.* What the new background-precision field is called, and what the penalty that
   keeps a Pawley background up will be called. It comes to you because both name things on the
   top-level API where the field has no standard term.
2. *Why it matters.* The field is a list on every Pawley result, one number per channel: the esd
   of the fitted background at that channel, computed from the data alone. A large value says
   the background and the high-angle intensities are not pinned down by the data. The penalty
   (Part B, not built) adds a cost on the size of the intensities, after Wright (2004), so that
   free intensities cannot stand in for the background. A user meets both names in code and in
   the manual. A misleading name would make users read the field as "my background is right",
   which the ruling of 2026-12-11 forbids. Minor: it is a name, renaming is free until a release,
   and no release may carry the provisional one.
3. *Aim.* A name that says what the number is, so that a person or an agent reads it correctly
   without the manual.
4. *Options for the field.*
   - (a) `y_background_esd`, as built. It sits beside `y_background` and reads as "the esd of
     that curve". Like every rietx esd it carries χ²_red and the Bérar-Lelann factor.
   - (b) `background_esd`. Shorter, but it drops the link to the `y_*` curve family.
   - (c) `y_background_su`, "su" the IUCr's term for standard uncertainty. rietx says esd
     everywhere else, so this alone would break the package's convention.
   - (d) A word for precision, such as `background_precision`. It hides that the unit is
     counts, and "precision" names no quantity in the field.
   Dropped: any name with "check", "confidence" or "reliability", which claims the curve is
   right.
5. *Options for the penalty* (an argument a caller passes; its shape is Part B's).
   - (a) `intensity_penalty=w`. It says what is penalised.
   - (b) `ridge=w`. This is the statistics term (Hoerl & Kennard 1970, recall). But
     `build_pawley_restraint` already uses `ridge` for the off-data rows, so the word is taken.
   - (c) `pawley_size_penalty=w`. This is more specific, but longer.
   Wright calls the weight λ, which is rietx's wavelength, so no option uses it.
6. *Practice* (`docs/practice.md` § The background in a structure-free fit, surveyed
   2026-12-10, plus recall). No program shows an esd of the background curve, so the field has
   no standard name. For the penalty, Wright (2004) writes a term in ΣI² with weight λ, and
   TOPAS's wiki macro is `I_Penalty` with `penalties_weighting_K1`. GSAS-II's `Pawley neg wt` and
   RIETAN-FP's `WNEG` penalise negative intensities only, a different penalty.
7. *Recommendation.* Field: (a) `y_background_esd`, a lean. The crux is whether a reader
   expects `*_esd` to mean the package's esd, which it does. The runner-up (b) loses the tie to
   `y_background`. Penalty: (a) `intensity_penalty`, a lean, since `ridge` is taken inside the
   package. What would flip either pick: a name you have seen users of TOPAS or GSAS-II reach
   for.

*Next.* Part B in a new session: (1) the penalty rows as a diagonal block in `model/rows.py`
(one row per on-data intensity, √(w·χ²_R/ΣI₀²)·I_k), frozen per stage, bit-identical when
absent, with a `tests/test_cross_backend.py` row; (2) the remedy as a caller's option, fit with
the penalty, hold the background, refit without it, recorded on the result; (3) its esds by
coverage over 50 seeds; (4) `_audit` rows for its default. The argument is
`pawley_intensity_penalty` (decision 2, ruled 2026-12-12). PR #2191.

### 2026-12-11 (3) — decision 5 ruled: (a)

Recorded by a cloud session, docs only. Yue found "the data pin the background" unclear. Put
again: the data-only esd measures how far the background curve would move over a refit to the
same specimen with fresh counting noise, which is its *precision*, not whether it is right. The
simulated crowded falls are imprecise and read 12-7800 %. PbSO₄ X-ray is precise and wrong:
it reads 1.6-7 % while sitting 16-17 % low. **Ruled by Yue, 2026-12-11: "5a".** Task 2 builds
the data-only esd as a field on every Pawley result, documented as how firmly the data fix the
background and never as a check that it is right. The manual names its two blind spots: a
background fixed in the wrong place (PbSO₄ X-ray, the figure of `decision5_plot.py`) and one
too stiff to follow the data (a P-spline on fluorapatite, 27 % low). It is `None` where nothing
was measured and "undetermined" on a flat direction, and it reuses the solver's factorisation.
*Next:* task 2. Decision 2 (the public names) is still open.

### 2026-12-11 (2) — decision 4 ruled, two patterns fetched; figures for decision 5

Recorded by a cloud session, docs and probe scripts only. **Decision 4 ruled by Yue,
2026-12-11: "go"**, the fetch of the two GSAS-II tutorial patterns. On decision 5 Yue asked
first for the evidence drawn: "I'd like to see figures for each case (different candidates,
different fits and the metric that fit gives." Yue also asked whether "the trough" is still in
discussion. The session read it as the level read off the minima between peaks, closed by
WP-1130, and appearing here only as a reason option (b) is hard. That reading went back to Yue
unconfirmed.

**Fetched**, from `AdvancedPhotonSource/GSAS-II-tutorials` (not committed):
`CWNeutron/data/garnet.raw` (Y₃Fe₂(AlO₄)₃, D1A, 1.909 Å, with `inst_d1a.prm`) and
`MCsimanneal/data/x3lactos.xye` (α-lactose monohydrate, NSLS X3b1). **Neither is crowded.**
Garnet is cubic (I a -3 d, a = 12.179 Å after the fit): one other reflection within ±2 FWHM at
the end, a healthy real control. Its rietx Rietveld fit with a hand-built structure (Y 24c,
Fe 16a, Al 24d, O 96h, from the formula) reaches Rwp 11.3 %. Lactose was dropped. The tutorial
ships no cell or structure, a Pawley fit on Fries, Rao & Sundaralingam's (1971) P 2₁ cell
reached only Rwp 25 % at either of the tutorial's wavelengths, and the quick indexing preset
searched only cubic, hexagonal and trigonal. A real crowded pattern is still missing.

**Figures** (`2368-probe/decision5_fits.py`, `decision5_plot.py`, numbers in `decision5.txt`;
the PNGs were sent to Yue and not committed): seven cases (the three simulated ones at seed 1,
PbSO₄ X-ray and neutron, Ba₂FeSbSe₅, garnet). Each case has three backgrounds, the data-only
esd band, and a table of the error against the reference, the data-only esd (as % of the
reference and of the observed intensity) and the dropped shift. A summary plots the error
against each candidate number. The reference for the real patterns is rietx's Rietveld fit
with Chebyshev 13, not 6 as in task 1, so PbSO₄ X-ray reads −16.0 to −17.4 % here against
−17.1 to −18.7 % there. Garnet adds three healthy real fits: error +0.8 to +2.7 %, data-only
esd 0.7 to 1.3 %. 21 Pawley fits, all converged. The crowded cases dominate the wall clock.
*Next:* Yue's decision 5, then decision 2 (the names).

### 2026-12-11 — task 1 on three real patterns; what the check promises goes to the maintainer

Task 1 ran both checks and both remedies on three real public patterns already in the repo:
PbSO₄ from GSAS-II's tutorial (lab X-ray and neutron) and Ba₂FeSbSe₅. They are overlapped but
not crowded, and none is low-count. The real crowded patterns the task asks for are not on
this machine, and fetching one needs the maintainer's permission. On the PbSO₄ X-ray pattern
every Pawley background ends 17 to 19 % below the one rietx's and GSAS-II's Rietveld fits agree
on, and neither check notices: the data-only esd reads 1.6 to 7.5 %, as on healthy standards.
The shift also gave a false alarm on Ba₂FeSbSe₅, so it is out. The data-only esd still
separates the simulated crowded falls from every healthy fit. Whether that is what Part A
should promise is now the maintainer's call (decision 5, brief below).

**Done.** `real_patterns.py`, `esd_checks.py`, `levels.py` and their output in `2368-probe/`.
§ Task 1 in Context holds the tables. A WP-2339 `### Inherited` note: the P-spline's data-only
esd is 7.5 to 29 % on the three real patterns.

**Measured** (macOS arm64, `[dev]`):
- Crowding, other reflections inside ±2 FWHM at the end: 5 to 6 on the real patterns, 13 on
  the probe's "crowded", 21 on "very crowded", 1 on LaB₆.
- The data-only esd equals a brute-force inverse to 1e-13 where the normal matrix is well
  conditioned. Over 40 noise seeds on LaB₆ it matches the scatter of the fitted background
  (ratio 0.96 to 1.09). On "crowded" half the intensities sit on their zero bound and the esd
  is 1.3 to 6 times the scatter.
- Cost of the probe's esd: 0.46 s at 585 intensity columns, 3.8 s at 2046, against 1.3 and
  7.8 s for one solver step.
- Quoted against the observed intensity, the esd keeps the order between fallen and healthy
  fits. In counting-esd units it does not.
- Fast selection on this branch at `26e99b4bf`: 17681 passed, 501 skipped, 31 xfailed in
  12.6 min, under a load average above 100 from other jobs. No test added. Lint and Vale clean
  as CI runs them (Vale: 0 errors, warnings only on lines this branch did not write).

**Settled by Claude** (checked blind by the `decision-check` agent, which agreed with both
before the X-ray rerun):
- Decision 1, what a user sees: a field, never a printed line. Grounds: rulings 2026-10-23 and
  2026-11-16, and no threshold separates (a healthy broad fluorapatite reads 29 to 34 %).
- The level the esd is quoted against: the observed intensity, not the counting esd.
  Grounds: the measurement above, between the two levels the WP named.
- The shift is dropped. Grounds: a false alarm on a real pattern breaks the acceptance.
- No pattern was fetched. Grounds: a download needs the maintainer's permission.

**Gotchas.** The first run of `real_patterns.py` took GSAS-II's U, V, W as FWHM² and the
polarisation as 0.5. The code review caught both; the X-ray numbers above are the corrected
run. `gsas2.instprm_factor` converts the widths. A converged Pawley fit on several thousand
reflections (Nb₁₈W₁₆O₉₃ at 0.4 Å) was still running after 25 minutes.

**Decision 5 for the maintainer: what the Part A number promises.**

1. *The decision.* Whether the check promises that the data cannot fix the Pawley background,
   or that the background is wrong. It goes to you because it sets what this WP builds, and its
   crux is a value judgement nothing written settles.
2. *Why it matters.* In a Pawley fit every reflection's intensity is free. Where peaks
   overlap, their summed tails can stand in for part of the background, which then sits too low
   while the intensities at high angle come out too large and Rwp does not move. Part A puts a
   number on every Pawley result so this can be seen without drawing the curve. The leading
   candidate is the background curve's esd from the data alone: how far the curve could move,
   given the data and the other free parameters. On simulated crowded patterns whose background
   fell it reads 8.8 to 7600 % of the background, against at most 2.3 % (Chebyshev) on seven
   healthy standards. On GSAS-II's PbSO₄ lab X-ray pattern every Pawley background ends 17 to
   19 % below the background two Rietveld codes agree on, visibly under the minima between
   peaks. The esd reads 1.6 to 7.5 % there, the same as on a healthy fit: the data fix that
   background, in the wrong place. A user who reads a small esd as "my background is right"
   would be misled on such a pattern. Moderate: nothing ships until this is answered.
3. *Aim.* You asked that a diverging background be "at the very least" easy to see. I read it
   as: a Pawley user, person or agent, learns from the result alone that the high-angle
   intensities cannot be trusted.
4. *Options.*
   - (a) Keep the data-only esd and promise what it measures: whether the data fix the
     background. The manual names its two blind spots, a background fixed in the wrong place
     (PbSO₄ X-ray) and one too stiff to follow the data (a P-spline on fluorapatite, 27 % low).
     Cost: a result field and a manual paragraph, next session. Reversible. All numbers
     measured.
   - (b) Promise "wrong", and look for a number that sees the PbSO₄ fall. None is written. One
     that would see it needs a second model, a Rietveld fit a structure-free user may not have,
     or a level read off the minima, which WP-1130 measured 4 to 57 % high as peaks crowd.
     Cost: an open-ended probe round.
   - (c) Do nothing: no number. Part B and the GUI band stay. Users get no signal.
   - Dropped: the shift, which reads under 1 % on PbSO₄ X-ray and 5.4 % on a healthy pattern.
5. *Practice* (`docs/practice.md` § The background in a structure-free fit, surveyed
   2026-12-10 from manuals and source): TOPAS, GSAS-II, FullProf, RIETAN-FP and MAUD show no esd
   of the background curve and no warning of a fallen one. TOPAS's manual says the background
   "can sometimes misbehave" in Pawley and advises pinning it to values read off the plot.
   Wright (2004) propagates the background's correlations into the intensities. A band on one
   smooth component with the others marginalised is ordinary in additive models (Gu & Wahba
   1993). Option (a) goes one step past every program; no program offers (b).
6. *Recommendation.* (a), a lean. The crux is whether a number from one Pawley fit can see a
   background fixed in the wrong place. I think it cannot: with free intensities the data agree
   with the fallen curve as well as with the right one, so only a second model tells them
   apart, and (b) loses there. The esd still flags the mechanism the WP was filed for. Whether
   that meets your "at the very least" is the value judgement. A real crowded pattern that
   falls with a low esd would flip it, which decision 4's data would test.

**Decision 4 for the maintainer: real crowded data.** May a session fetch two candidates from
GSAS-II's public tutorials repository, the licence of files already in `tests/data`:
`MCsimanneal/data/x3lactos.xye` (129 kB) and `CWNeutron/data/garnet.raw` (22 kB)? Neither is
known to be crowded until it is measured. Or will you supply two crowded patterns and one
low-count one, each with a structure? Either unblocks the rest of task 1.

**Next.** Decision 5 first, since it decides whether task 2 builds the esd field. Then
decision 4's data through `real_patterns.py`. Task 2 builds the field only under (a): the esd
in core, `None` where nothing was measured, "undetermined" on a flat direction, reusing the
solver's factorisation. Its name is decision 2, still open. PR #2177.

- **2026-12-10** — created, with both parts in one file at the maintainer's request. No open WP
  owns it: 2074 reads the residual, 2344 the overlap, 2339 the P-spline's stiffness, and 2062's
  remaining tasks are names and constants. Two independent reviews changed the draft. The first
  found that the GUI already draws the kept esd, and that a held arPLS curve, then the proposed
  remedy, fails on real standards. The second broke the shift, then the proposed check, with the
  cases now in `stress.py`. Next: task 1, since nothing here has met a real crowded pattern.
