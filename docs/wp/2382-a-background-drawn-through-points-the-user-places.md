# WP-2382 — a background drawn through points the user places

Milestone: gui-overhaul · Status: ✅ 2026-12-26 — the FullProf reader builds the points a `.pcr` states, and a joint fit takes them
Depends on: —

## Goal

The Background graph offers a background the user shapes by placing points on the pattern. Each
point is held or refined, as the user chooses. The curve through the points is curved by default,
and other curves are on offer. The GUI does it through a Python call any script can make too.

## Context

### Yue's answer to the first brief (2026-12-17)

The first brief (PR #2336) asked what the points should do in the fit. It recommended a curve
with a refined height at each point (option B). Yue answered on 2026-12-17, verbatim:

> "for the background, The user should have the option of fixed or refinable points. the value
> of the output point doesn't necessarily need ESDs. I don't think that this is a number which
> people want to report. I think the user should also have different options on the curve, but I
> think that it should be curved rather than straight lines. My initial thought was that it
> could pin a polynomial at those positions. Can you also look into the practice outside the
> diffraction field for fitting lines after manually choosing points?"

What it settles:

1. Both held and refined points are offered. So the kind is the first brief's option B: a curve
   through the points, with a height at each point that the user can hold. Option B2 (the points
   as P-spline knots) is out, because its points have no height to hold. Option A (the points
   only start the Chebyshev) is out as the main form, because its points leave the model.
2. A point's esd is no reason for or against an option. The first brief's recommendation had
   leaned on it in part. The second brief below weighs the options without it.
3. Several curves are offered, and the default is curved.
4. His idea, a polynomial pinned at the points, is measured below in its two readings.

This ruling governs this WP only, so it is recorded here (`docs/rulings.md`: a ruling about one
WP's own options stays in that WP).

### Yue's rulings on the second brief (2026-12-17 and 2026-12-18)

On 2026-12-17, verbatim: "The user should have the option of fixed or refinable points. the
value of the output point doesn't necessarily need ESDs ... it should be curved rather than
straight lines"; and, on the brief's four recommendations: "I'm not wedded to the polynomial if
it's not a good idea. you seem to have a some clear calls already."

Yue had proposed a name like "manual" or "user defined", since "points" could be ambiguous. On
2026-12-18, on the names, verbatim: "go with your lean. manual shouldn't be to easily confused
in context?"

What they settle, as built:

1. No polynomial curve and no "fit to points" button.
2. The natural cubic spline is the default curve. Straight lines are offered beside it. The
   monotone cubic stays a non-goal.
3. Each point is held or refined on its own. A held point is the package's existing hold. A new
   point starts refined.
4. The held-point check in the report is the brief's: a warning naming each held point whose
   reading is below −3, the background-absorption screen naming the held heights it left out,
   and exports calling the curve an estimate held at user-placed points.
5. Names. The kind is `BackgroundManual`, `kind: "manual"` in the schema and in `.rxt`. The GUI's
   Type label is "Manual". A point's states read "Held" and "Refined". The curves read "Cubic
   spline" (the default) and "Straight lines", stored as `curve: "cubic"` and `curve: "linear"`.
6. The heights' dot-paths, which the brief flagged as a name to settle with the kind's:
   `instrument.background.h0`, `h1`, …, in the points' 2θ order. *Settled by Claude under the
   2026-12-18 ruling on the kind's name.* The grounds: the other background paths are named for
   what each parameter is (`c<n>` a coefficient, `scale`, `air`), and a height at a point is not
   a coefficient of a function, so it takes its own family and its own help entry rather than
   reading as a Chebyshev coefficient. The alternative was `c<n>`, which every plan glob already
   frees; `instrument.background.*`, which every preset frees, covers `h<n>` too.
7. Prose (Yue, 2026-12-18, relayed by the shift's coordinator): the manual, help text,
   diagnostic messages and the GUI's help always write "manual background" in full, never a
   bare "manual", so that it cannot be read as the documentation. The Type list's label and
   `kind: "manual"` stay as ruled.

### Question for Yue (2026-12-18): the held-point check's two numbers (answered 2026-12-18)

**Source.** This WP's build, by a ghostshift runner (Claude). The generality review at handover
(a fresh judge agent that weighs each threshold the package adds) found that neither number was
ruled. The second brief called −3 "a candidate from one synthetic case" and left the threshold
"for the build". Item 4 above records the check as the brief's, which read more into "you seem
to have some clear calls already" than it says.

**The decision.** Whether to approve the two numbers behind the warning that a held point sits
above the data, as built. The trigger: a warning's threshold goes to you (2026-11-29 ruling), and
tier-3 approval takes your own date.

**Why it matters.** When a user holds a point they placed, the fit can no longer move it. After
the fit the report reads each held point against the data. It averages (obs − calc)/σ over the
21 channels around the point and converts that mean into standard errors (√21 times the mean).
At −3 or below, a warning names the point. It is the only thing that tells a user a held curve
is biasing the answer. On broad peaks, held clicked points put La's Biso 0.6 Å² high (true
0.30) and the scale 6 % low, with Rwp still about 11 %. Moderate.

**Aim.** Your aim that a user who holds what they placed is told when it costs them, without a
warning that cries wolf on a good fit.

**Options.** I dropped a window in degrees: nothing measured favours one width, and the reading
already names its channel count.

- **A. Approve as built**: 21 channels, −3, the reading in raw standard errors. Measured on the
  synthetic LaB₆ (`probe4.py`, 4 seeds, `results4.jsonl`): it names 11 of 12 clicked held points
  on broad peaks and none on sharp ones. Held at the *true* background it stays silent with the
  true profile. With the peaks' Lorentzian width held 30 % too wide it names 7 of 12 correct
  points, because the calculated tails then run above the data. The message now says that
  either cause reads this way and points at the difference curve. Undoable at any time.
- **B. Divide the reading by the fit's goodness of fit**, as an esd is scaled by χ². It names 7
  of 12 clicked points on broad peaks instead of 11, and 2 of 12 correct points under the
  too-wide profile instead of 7. The held curve's own misfit inflates the goodness of fit, so
  the scaling partly hides the case the warning exists for.
- **Do nothing**: ship no warning. A held curve then biases Biso with nothing said.

**Practice.** No program checks a held background point against the data: FullProf and
Jana2006 hold points without a check (`docs/practice.md` § A background drawn through points
the user places). The 3-standard-error cut matches rietx's own unseen-phase test, which is 3σ
of a χ²-scaled esd. Recall plus the project survey, not a fresh search.

**Recommendation.** A, a lean. The crux is which miss is worse. Under B a broad-peak held curve
goes unnamed at 4 of 12 points. Under A a 30 %-wrong peak width fires the warning, and that is a
misfit a refiner should look at anyway. The message now names both causes. A real pattern where
A fires on a good fit would flip this to B. Until you answer, both rows carry the build's date
as a proposal and the PR should not merge.

**Yue's answer (2026-12-18), verbatim:** "held peak: parsimony and never false positive".

**How it was read and built** (the shift's coordinator's reading, implemented by a ghostshift
runner). Parsimony keeps option A's statistic as built: the raw mean of (obs − calc)/σ over the
window, times √n, with no goodness-of-fit scaling. "Never false positive" sets the cut: no
correct held point may fire in any measured case. The window would change only if no cut
separated the cases at 21 channels. A cut chosen from these synthetic runs is a tier-3 number
of ours; both audit rows carry Yue's date, 2026-12-18.

**What was measured.** `docs/wp/2382-probe/probe5.py` (results in `results5.jsonl`, 304 fits,
tabulated by `summ5.py`). rietx 1.15.0.dev0, macOS arm64, Python 3.12. The probe4 data and plan,
16 seeds per case. Correct points are twelve held on the true background, read under the true
profile and under a profile held 30 % wrong four ways: the Lorentzian width too wide or too
narrow, and the Gaussian width too wide or too narrow. Biasing points are the clicked ones. A
partial arm moves each clicked height a fraction of the way from the true background, to
measure what a curve below the cut still does. Means over seeds; "named" counts points at or
below −15.

| Case | Arm | La Biso − true (Å²) | B Biso − true (Å²) | Scale error | Rwp | Lowest reading | Named at −15 (of 12; range over seeds) |
|---|---|---|---|---|---|---|---|
| sharp | clicked | +0.006 | −0.069 | −0.10 % | 4.93 % | −2.1 | 0 |
| sharp | true points | +0.003 | −0.052 | −0.11 % | 4.81 % | −3.2 | 0 |
| sharp | true points, Lorentzian × 1.3 | −0.048 | −0.019 | +3.22 % | 5.60 % | −4.8 | 0 |
| sharp | true points, Lorentzian × 0.7 | +0.046 | −0.074 | −6.10 % | 5.80 % | −3.2 | 0 |
| sharp | true points, Gaussian × 1.3 | −0.039 | −0.016 | +0.28 % | 5.74 % | −3.2 | 0 |
| sharp | true points, Gaussian × 0.7 | +0.028 | −0.086 | −2.93 % | 5.79 % | −3.2 | 0 |
| broad | clicked | +0.625 | +0.192 | −5.86 % | 11.36 % | −27.4 | 5.3 (5-6) |
| broad | true points | −0.011 | +0.022 | +0.36 % | 3.56 % | −2.9 | 0 |
| broad | true points, Lorentzian × 1.3 | −0.006 | +0.054 | +3.02 % | 9.75 % | −12.6 | 0 |
| broad | true points, Lorentzian × 0.7 | −0.028 | −0.039 | −10.19 % | 13.34 % | −1.3 | 0 |
| broad | true points, Gaussian × 1.3 | −0.011 | +0.023 | +0.39 % | 3.56 % | −2.9 | 0 |
| broad | true points, Gaussian × 0.7 | −0.011 | +0.021 | +0.33 % | 3.57 % | −2.9 | 0 |
| broad | partial, 0.3 of the way | +0.149 | +0.029 | −1.69 % | 4.68 % | −9.6 | 0 |
| broad | partial, 0.4 | +0.207 | +0.034 | −2.33 % | 5.46 % | −12.2 | 0 |
| broad | partial, 0.5 | +0.269 | +0.041 | −2.96 % | 6.34 % | −14.7 | 0 |
| broad | partial, 0.6 | +0.333 | +0.053 | −3.58 % | 7.29 % | −17.3 | 1.4 (1-2) |
| broad | partial, 0.8 | +0.472 | +0.102 | −4.76 % | 9.29 % | −22.3 | 4.0 (4) |

The Gaussian width is a small part of the broad peaks, so its misfit barely moves them. The old
cut, −3, fired on correct points: once in 16 seeds with the true profile on sharp peaks (−3.2),
and at 7.6 of 12 points a seed under the too-wide Lorentzian on broad peaks. The worst correct
reading is −12.6. At that point the reading averages −10.3 over seeds with a spread of 1.3, so
the noise is about one standard error, as the statistic says.

**The window.** The same fits read at 11, 21, 41, 81 and 121 channels put the lowest clicked
reading at 2.0 to 2.3 times the lowest correct one. No width separates the cases better, so the
window stays at 21.

**The cut: −15.** It is the worst correct reading less more than two standard errors, rounded.
No correct point fires in any case or seed. On broad peaks it names 5 or 6 of the 12 clicked
points in every seed, so the warning still fires on the case it exists for. What it misses: a
held curve half-way from the true background to the clicked heights fires nowhere in 16 seeds,
and leaves La's Biso up to 0.29 Å² high (true 0.30, mean +0.27) and the scale up to 3.4 % low.
`BACKGROUND_POINTS_HELD` still gives every held point's reading, and its message now says that
a reading well below zero above the cut can still raise Biso. A profile wrong by more than 30 %
was not measured and can fire the warning under a correct point; the message names that cause.

Plots of seed 0 per arm were drawn and looked at: the too-wide Lorentzian over-calculates the
troughs and under-calculates the peak tops. The half-way curve leaves a negative difference
between the peaks, visible in the plot while the check stays silent.

### The decision brief (second round)

**Source.** Yue's answer above, on the first brief in this file. A ghostshift runner (Claude)
wrote both briefs on 2026-12-17.

**The decision.** Two linked choices. First, which curves the points can draw, and which is the
default. Second, how held and refined points sit together, and which a new point starts as. Two
triggers send it to Yue. It names a new choice on the GUI and the API, and the field has no
standard term for it. And the default curve and the new point's state are defaults every user of
the feature gets.

**Why it matters.** The user places points where they judge the pattern is background. Each
point has a height. A held point keeps the height the user gave it. A refined point's height
moves with the fit, like any parameter. The curve joins the points, and its shape between them
is the first choice here. A curve that swings between points puts background where there is
none, and the fit pays with peak intensity. A curve too stiff to bend misses the background
between points. Both move Biso and the scale.

Holding points moves the numbers more than any curve does. On broad peaks the clicked points sit
27 % above the true background on average, because the troughs still hold peak tails. At 12 points, every held
curve puts La's Biso about 0.6 Å² high (true value 0.30 Å²) and the scale 3 to 6 % low. A
different curve cannot cure this. The error is in the heights. Importance: moderate.

**Aim.** A scientist who places points, as in FullProf or Fityk, gets a smooth curve that looks
like the background they see. Refined, the points leave Biso and the scale unbiased. Held, the
points stay where the user put them, and the report says when the data disagree.

**Options for the curve.** Measured on the first round's synthetic LaB₆, broad peaks, 12 points,
8 seeds (the full tables are under § What was measured). "Swing" is how far the curve leaves the
band between its two neighbouring points, as a share of the background's height. The true
curve's own swing at these points is 3.1 %, since the hump's top falls between two points. Three
of the curves pass through every point: the cubic spline, straight lines and the monotone cubic.

- **Natural cubic spline.** Smooth cubic pieces through every point. Moving one point reshapes
  only its neighbourhood. Refined: both Biso within 0.02 Å² of the truth, the scale within
  0.05 %, swing 3.1 % (the truth's own). Held: La's Biso +0.63 Å² high, like every held curve.
  The curve is each height times a fixed shape, summed. rietx's background is built that way: it
  is linear in its parameters, so its derivatives are exact. Practice: FullProf (`Nba` ≤ −4),
  Fityk, Igor Pro; Origin's tutorial picks it.
- **Straight lines.** Refined: B's Biso 0.12 Å² high (1.7 esd) at 12 points, within 0.02 Å² at 30.
  Swing 0 by construction, so it cuts the hump's top off. It follows a sharp kink, such as a
  beam-stop edge, which a smooth curve rounds. Every program surveyed offers it. It is the
  cheapest to build.
- **Monotone cubic (PCHIP).** Smooth, and it never rises above or dips below its two neighbouring
  points. Refined: B's Biso 0.05 Å² high (0.8 esd). Swing 0, so it also cuts the hump's top. Its
  shape depends on the heights themselves, so it is not a sum of fixed shapes. rietx's background
  is linear by construction, so this curve needs a new non-linear background branch with its own
  derivatives. The probe needed three passes to converge it. Practice: Igor Pro, SciPy, MATLAB.
- **Your idea, reading (a): one polynomial through all N points (degree N − 1).** Held at 12
  points, it swings 281 % of the background's height between points, and Rwp reads 37 %. Held at
  30 points, the fit collapses (the scale goes to zero). Refined at 12 points, it is as good as
  the cubic. It is then exactly a 12-term Chebyshev, since both are every polynomial of degree 11.
  Refined at 30 points, it failed on broad peaks (B's Biso 2.0 Å² high, Rwp 11 %), from a start
  that swings wildly. Each height moves the whole curve, so dragging one point reshapes the
  pattern end to end. No tool surveyed offers it.
- **Your idea, reading (b): a smooth polynomial forced through the points, with spare terms.**
  The probe used a polynomial four degrees higher than (a), so four directions stay free to fit
  the data between the points. Held: the pins carry the clicked heights' error, and the spare
  terms bend to compensate. B's Biso came out 2.1 Å² high at 12 points, with a 22 % swing.
  Refined: the pins then constrain nothing, so it is exactly rietx's existing Chebyshev background
  with N + 4 terms. At 12 points (16 terms) it is accurate (B's Biso within 0.05 Å²). At 5 points
  (9 terms) it left B's Biso 0.28 Å² high (4.2 esd), as the 8-term Chebyshev did in the first
  round.
- **Do nothing.** rietx keeps its Chebyshev and P-spline, and adds no point curve. Yue asked for
  one, so this is the baseline only.

What the polynomial readings come to. Refined, a polynomial through the points is the Chebyshev
background rietx already has. Held, it swings between the points or carries their error. The
points can still set a Chebyshev's starting values: the first round's option A, a "fit to points"
button. The first round measured that such a start changes nothing in the answer. It only
changes the curve the user sees before the first fit.

**Options for held and refined points.**

- **Per point.** Each point is held or refined on its own: FullProf's codeword per point, and the
  prototype's Pinned/Fitted bar. A held point is rietx's existing hold on that height. Nothing in
  a plan then frees it, under Yue's ruling of 2026-12-05 ("if something is fixed by a user, a
  human or a machine, they wouldn't expect it to be later freed").
- **One switch for the whole curve.** Simpler to draw. It loses the case FullProf serves: hold a
  point the user trusts and refine the rest.
- **The state of a new point.** Refined or held.

**What held points cost, and how to offer them honestly.** rietx's rule is to hold a measured
blank and to co-refine an estimate (`CLAUDE.md` § Weights, citing #1657). A clicked point is an
estimate. Yue's ruling now lets a user hold one. Under Rule 1 this is the third kind: whether a
point is background depends on facts outside the pattern, which only the user holds. So the
package reports a statistic and does not act. Four parts make that honest:

1. A new point starts refined. Holding is the user's act, never a default.
2. After a fit, the report checks each held point against the data. The statistic is the mean of
   (obs − calc)/σ over the 21 channels around the point, in units of that mean's standard error.
   It was measured on the probe. On broad peaks, 11 of 12 held points read below −3 (median
   −12.5). On sharp peaks, where holding was harmless, none did (median −0.4). Refined points
   read about zero.
3. A warning names each held point below −3, with its 2θ and its reading. It says that a held
   curve above the background lowers the scale and raises Biso, and suggests freeing the point.
   It frees nothing. The statistic sees only the points. A curve wrong between them shows in the
   difference curve and in Rwp. On sharp peaks, five held points missed the hump between them:
   Rwp read 9.7 % against 5.0 % for twelve, and no point read below −3.
4. The background-absorption screen measures how well a refined background could imitate a
   peak. It cannot see a held height, so the report names the heights it left out. Exports call
   the curve an estimate held at user-placed points. The CIF writer today calls any held curve
   "measured" (its `fixed_source` trap), so it needs a branch.

The warning's code, threshold and wording are for the build. The −3 is a candidate from one
synthetic case.

**Practice.** In diffraction (first round, `docs/practice.md` § A background drawn through
points the user places): FullProf draws straight lines or a cubic spline through the points and
holds or refines each height. GSAS-II and EXPGUI use the points to start a function. Jana2006
and HighScore hold the curve. Outside diffraction (§ Outside diffraction there, surveyed for
this round): where a user clicks anchor points, the curve mostly passes through them (Origin,
Igor Pro, Fityk, pybaselines). The commonest curve is a cubic spline, natural in Fityk and Igor.
Straight lines are always offered beside it. Igor, MATLAB and SciPy also offer monotone cubics
against overshoot. HORIBA LabSpec fits a polynomial of a chosen degree to the points, and
astronomy fits a spline or a Chebyshev to marked regions of the trace. No tool found fits one
polynomial exactly through every point. Among the tools read, only Fityk lets a fit move the
heights, and only on its straight-line form. FullProf does it for both forms. The recommended
default matches FullProf, Fityk and Igor. A monotone cubic would come from outside diffraction
alone. Practice is settled; the outside survey read vendors' current online docs.

**Recommendation.**

1. *The default curve: the natural cubic spline.* Confidence: a clear call. Among curved options
   it is the commonest in practice, the most accurate measured, and linear in the heights. The
   runner-up, the monotone cubic, loses on cost: it needs a non-linear background branch, and its
   guarantee against swing bought nothing measured. A refined cubic swung no more than the truth.
2. *The curves on offer: the cubic spline and straight lines.* Confidence: a lean. Straight lines
   are in every program, and they follow a kink. The crux is whether the monotone cubic earns its
   non-linear branch. Here it did not. What would flip it: a real pattern where a refined cubic
   swings visibly between close points, such as a step or a sharp amorphous hump. Then the
   monotone cubic comes in as a third curve.
3. *Your polynomial: the Chebyshev type, with a "fit to points" button if you want it.* Confidence:
   a lean. The crux is that a refined polynomial through the points is the Chebyshev rietx has.
   Held, both readings swing or carry the points' error. A polynomial as a point curve adds a
   curve that one dragged point reshapes end to end, and that fails at 30 points. The button costs
   one library call and no stored-format change. What would flip it: a user who wants a point
   curve that is one global polynomial, for a reason the probe cannot see.
4. *Held and refined: per point, and a new point starts refined.* Confidence: a clear call. Per
   point is FullProf's practice and the prototype's design. Refined first follows rietx's rule for
   an estimate, and the measurement behind it: a held curve put La's Biso at three times its
   true value. The report's held-point check makes the hold visible when it bites.

The number of points matters too, though it is not part of the decision. Five refined points
were too few for this background: Rwp read 4.6 % against 3.6 % for twelve, and the scale fell
0.8 %. The prototype starts with five. The report's existing numbers show it: Rwp, and the
point check, which read below −3 at two of five refined points on sharp peaks.

**Sub-decisions still open from the first brief, also Yue's.**

1. *Names.* The kind's name in the API and in `.rxt` (a candidate: `BackgroundPoints`, kind
   `"points"`) and the Type label ("Points" in the prototype). The curve's names: FullProf says
   "linear interpolation" and "cubic spline interpolation"; Fityk says Polyline and Spline. The
   point states: the prototype says Pinned and Fitted; rietx's verb is hold.

### What was measured

**First round.** `docs/wp/2382-probe/probe.py` (results in `results.jsonl`, tabulated by
`summ.py`). rietx 1.15.0.dev0, macOS arm64, Python 3.12.10. A synthetic LaB₆ (Poisson counts,
λ 0.7 Å, 4-50° 2θ at 0.01°) over a known smooth background with a broad hump. True Biso: La 0.30
Å², B 0.40 Å². Two cases: sharp peaks (FWHM about 0.03°) and broad peaks (about 0.4°). Points are
placed as a person clicks troughs: twelve (or thirty) evenly spaced positions, each moved to the
lowest stretch of a 41-channel running mean nearby, at the mean count of 21 channels there. Each
arm refines scale, cell and both Biso, with the profile held at the truth. Eight seeds per case;
mean over seeds.

Broad peaks:

| Arm | La Biso − true (Å²) | B Biso − true (Å²) | Scale error | Rwp |
|---|---|---|---|---|
| True curve held (reference) | −0.012 | +0.023 | +0.30 % | 3.60 % |
| C: points held | +0.598 | −0.704 | −6.23 % | 10.97 % |
| C plus 3 refined Chebyshev terms | −0.022 | +0.168 | −2.88 % | 5.95 % |
| A: 8-term Chebyshev seeded from the points | +0.015 | +0.261 | +0.32 % | 3.72 % |
| 8-term Chebyshev from rietx's flat start | +0.015 | +0.261 | +0.32 % | 3.72 % |
| B linear, 12 points | −0.014 | +0.115 | −0.18 % | 3.60 % |
| B linear, 30 points | −0.004 | −0.016 | −0.04 % | 3.56 % |
| B cubic, 12 points | −0.001 | −0.019 | +0.05 % | 3.57 % |
| B2: P-spline with knots at 12 points, λ = 0 | −0.002 | −0.022 | +0.03 % | 3.57 % |

On sharp peaks every arm's mean stayed within 0.17 Å² and 1 esd of the truth, and the clicked
points sat within 6 % of the true curve. The reference itself reads La's Biso 0.012 Å² low (1.9
esd) on broad peaks. That is the floor this probe resolves.

**Second round.** `docs/wp/2382-probe/probe2.py` (results in `results2.jsonl`, 256 fits, no
failures; tabulated by `summ2.py`). The same data, points and plan, from the first round's
functions. Each curve is drawn through the clicked points and then held, or refined with a height
at each point. None of these curves is a rietx kind. The probe swaps the P-spline's design matrix
for the curve's own, so the solver and the report are rietx's. The swap is exact for every curve
but the monotone cubic, which is not linear in the heights. It is homogeneous of degree one, so
the probe re-linearised it at the refined heights over three passes. The last pass moved a
height at most 0.2 % of the background, and the linearisation's leftover was 0.04 %. The held
linear arm reproduces the first round's "C: points held" row to every digit, which checks the
swap.

Broad peaks, 12 points unless stated. Swing is the curve's largest excursion outside the band of
its two neighbouring points, as a share of the mean height, worst seed. The truth's own swing is
3.1 % at 12 points and 4.7 % at 5. Absorption is the background-absorption screen's largest R²
(its guard is 0.25). Point check is the median, over points, of the 21-channel mean of
(obs − calc)/σ in its own standard errors; the count is the points below −3, mean over seeds.

| Curve | Mode | La Biso − true (Å²) | B Biso − true (Å²) | Scale error | Rwp | Swing | Absorption | Point check (median; below −3) |
|---|---|---|---|---|---|---|---|---|
| straight lines | held | +0.598 | −0.704 | −6.23 % | 10.97 % | 0 % | — | −12.5; 11 of 12 |
| cubic spline | held | +0.627 | +0.129 | −5.63 % | 11.19 % | 4.3 % | — | −13.7; 11 of 12 |
| monotone cubic | held | +0.593 | −0.402 | −6.29 % | 10.89 % | 0 % | — | −13.0; 11 of 12 |
| polynomial, degree 11 | held | +0.684 | −3.135 | −5.51 % | 37.18 % | 281 % | — | −11.4; 11 of 12 |
| pinned polynomial, degree 15 | held | +0.730 | +2.058 | −2.93 % | 11.37 % | 22 % | 0.09 | −15.0; 11 of 12 |
| cubic spline, 5 points | held | +0.391 | −1.030 | −4.42 % | 10.07 % | 0.4 % | — | −10.1; 4 of 5 |
| pinned polynomial, 5 points, degree 8 | held | +0.169 | −0.825 | −3.92 % | 6.98 % | 19 % | 0.21 | −10.8; 4 of 5 |
| polynomial, 30 points, degree 29 | held | fit collapsed | | −100 % | | | | |
| straight lines | refined | −0.014 | +0.115 | −0.18 % | 3.60 % | 0 % | 0.60 | +0.4; 0.1 |
| cubic spline | refined | −0.001 | −0.019 | +0.05 % | 3.57 % | 3.1 % | 0.60 | −0.1; 0 |
| monotone cubic | refined | −0.008 | +0.053 | −0.10 % | 3.59 % | 0 % | 0.60 | −0.1; 0 |
| polynomial, degree 11 (= 12-term Chebyshev) | refined | −0.005 | +0.040 | +0.08 % | 3.59 % | 4.6 % | 0.60 | −0.4; 0.1 |
| pinned polynomial (= 16-term Chebyshev) | refined | −0.000 | −0.047 | +0.08 % | 3.57 % | 4.6 % | 0.60 | −0.3; 0 |
| cubic spline, 5 points | refined | −0.037 | +0.035 | −0.76 % | 4.55 % | 1.7 % | 0.55 | −0.0; 1.1 |
| pinned polynomial, 5 points (= 9-term Chebyshev) | refined | +0.007 | +0.276 | +0.26 % | 3.70 % | 3.5 % | 0.57 | +0.1; 0.1 |
| polynomial, 30 points (= 30-term Chebyshev) | refined | +1.016 | +1.998 | +1.15 % | 11.21 % | 13 % | 0.65 | −5.4; 17 of 30 |

The pinned polynomial's held arm has free terms, so the absorption screen sees them. In esd
units, the refined arms' B Biso errors are −0.3 (cubic), +0.8 (monotone), +1.7 (lines), +0.7
(degree 11), −0.7 (16-term), +4.2 (9-term). The absorption screen reads 0.55 to 0.65 for every
refined curve on broad peaks, as it did in the first round. It flags every free background here
and singles none out.

Sharp peaks: every held and refined arm at 12 points stayed within 0.06 Å² of the truth for both
Biso, and the held point check read a median of −0.4 with no point below −3. Two arms broke. The
degree-29 polynomial through 30 points collapsed when held, as on broad peaks; refined, it
recovered on sharp peaks (B's Biso within 0.03 Å²). Five cubic points missed the hump: held, Rwp
9.7 % and the scale 1.8 % high; refined, Rwp 7.4 %, with two of five points below −3.

One synthetic structure and one background shape: this measures the mechanisms, not how often
they bite on real data. The background is smooth, so it cannot show a kink's case for straight
lines or a step's case for the monotone cubic.

### Where the work lands

For the recommendation; another choice rewrites it.

- `src/rietx/schemas/instrument.py`: a new `Background` union member storing the points' 2θ, a
  `Parameter` height each, and the curve (`"cubic"` or `"linear"`). At least two points span the
  fitted range; a range the points do not cover is refused, as `interpolate_fixed` refuses one.
- `params/vector.py` registers the heights (`instrument.background.h0` …, a name for Yue with the
  kind's). A held point is the existing hold. `model/forward.py`'s background branch builds the
  design matrix (cardinal splines or hat functions), which is the exact Jacobian, since the curve
  is linear in the heights.
- The sixteen modules that dispatch on the kind by name (measured by `grep` in the first round):
  the schemas, the background package (`auto`, `estimators`, `select`), `help.py`, `_audit.py`,
  `io/exporters.py`, the pdCIF writer, the TOPAS writer (`io/projects/topas_input.py`),
  `gui/background.py`, `viz/compare.py`, `optimize/statistics.py`, `indexing/extinction.py`,
  `params/vector.py` and `model/forward.py`. The `.rxt` text document lists parameters by path,
  so the heights reach it as rows; a test checks that they round-trip.
- The held-point check: a diagnostic in the report, its row in `rietx._audit`, its skill row.
  The absorption screen names the held heights it left out.
- The exporters: a held point curve is written as an estimate, never as a measured curve.
- `CLAUDE.md` § Weights: a clause saying that a user may hold an estimated point and that the
  report checks it.
- The GUI: Points as a third Type on the Background graph, built from the prototype (click adds,
  drag moves, Option-click or Delete removes down to two, a bar offering the point's state and
  Delete), with a curve switch.
- `docs/docs/theory/background.md`: the equations and their sources.
- The FullProf reader builds this background from `Nba` ≥ 2 points (linear) and `Nba` ≤ −4
  (cubic) instead of dropping them, and keeps each point's codeword as held or refined.
- If Yue wants the polynomial button: one library function fitting a Chebyshev to the points,
  least squares, and a button on the Chebyshev Type. No stored-format change.

### The tier of what this WP adds

One default: a new point starts refined. It is not Rule 1's first kind, because competent
refiners hold points by default (FullProf's manual advises fixed points; Jana2006 and HighScore
hold them). It rests on the maintainer's ruling of 2026-12-17 and on rietx's rule for an estimate
(root `CLAUDE.md` § Weights, #1657), and holding a point stays one call. (Corrected at the build
on the generality review's finding; the brief had called it the first kind.) The held-point check reports and does not act (the third kind). The
interpolation is named practice (FullProf, Fityk). Validation: the independent measurement is
11-BM's Si SRM 640c with its own empty Kapton capillary (`tests/data/11BM_Kapton.xy`, WP-1309).
The test would place points on the specimen pattern and report the refined curve's mismatch
against the scaled blank, and Biso against the fit holding the blank. Until it runs, the topic is
not yet validated.

*Superseded in part, 2026-12-19 (the validation run).* The run verifies and does not validate.
The blank's scale (0.84) and the three Chebyshev terms beside it are fitted, so the reference
curve is another result of this package (`tests/validation_matrix.py`'s `own_result` kind), not
an independent measurement. The topic stays not yet validated, and the matrix's GAPS says what
would close it: a blank whose scale is computed rather than fitted. *Settled by Claude under the
matrix's written reference kinds* (`REFERENCE_KINDS`, DESIGN-RULES Rule 2).

## Non-goals

- Changing what the Chebyshev and P-spline do, or any of their defaults.
- TOPAS's penalty pins (dropped in the first brief).
- The monotone cubic, unless a real pattern shows the cubic swinging (§ Recommendation 2).
- A points background for time-of-flight, which refuses it by name. The first build refused it in
  a joint fit too; that refusal was lifted on 2026-12-26 (§ On the built kind, the FullProf
  reader).

## Tasks

- [x] **The ruling, part 1** (Yue, 2026-12-17): held or refinable points; curved by default; no
      esd crux; practice outside diffraction surveyed. Recorded above.
- [x] **The ruling, part 2** (Yue, 2026-12-17 and 2026-12-18): the curves, the default,
      per-point states, a new point's state, the polynomial button, and the names. Recorded
      above.
- [x] **The kind**: the schema member with its curve field, its validator, the parameter table,
      the forward branch, the schema-version line and `docs/contracts/schema.md`; `help.py` rows.
- [x] **Verification**: the analytic columns against a 100 % physical-step difference (the model
      is linear in the heights), for both curves; a row in `tests/test_cross_backend.py`; the off
      state reproduces the goldens; one held point stays where it was put through a plan.
- [x] **The held-point check**: the diagnostic, its audit row, its skill row; the absorption
      screen names held heights; the exporters write the curve as an estimate.
- [x] **Readers of the kind**: the sixteen modules above, each a branch or a refusal naming the
      kind.
- [x] **The hold carry** (the 2026-12-18 code review): `Refinement.edit` reads each hold, tie
      and free path into a manual background's new point numbering, a point told by its 2θ,
      and the same for the other unlabelled lists (extra components, peak equations, emission
      lines); `tests/test_entry_renumbering.py`.
- [x] **The FullProf reader** builds `Nba` ≥ 2 points as this background, with straight lines, in
      `fullprof.to_instrument` and `to_joint`; the analytic kinds are reported.
- [x] **The manual**: the equations in `theory/background.md`, and the GUI chapter.
- [x] **The GUI**: Points as a Type, from the prototype, with a vitest and a browser test with real
      clicks.
- [x] **Validation** on Si 640c and its Kapton blank, reported in the quantity's units. Run
      2026-12-19 (`tests/test_acceptance_si640c.py` § the manual background, four rows in the
      validation matrix). It verifies rather than validates (§ The tier, the dated note), and
      the gap is recorded in the matrix.
- [x] Tests (unit; the validation row) + obs/calc/diff PNGs to `tests/output/`

**On the built kind.** `docs/wp/2382-probe/probe3.py` (results in `results3.jsonl`, 48 fits;
tabulated by `summ3.py`) reruns the probe on `BackgroundManual` itself, with the same data,
points and plan. rietx 1.15.0.dev0, macOS arm64, Python 3.12. Means over 8 seeds:

| Case | Arm | La Biso − true (Å²) | B Biso − true (Å²) | Scale error | Rwp | Held points below −3 |
|---|---|---|---|---|---|---|
| sharp | cubic, refined | −0.003 | +0.002 | | | |
| sharp | straight lines, refined | −0.004 | +0.054 | | | |
| sharp | cubic, held | +0.006 | −0.053 | | | 0 of 12 |
| broad | cubic, refined | −0.001 | −0.019 | +0.05 % | 3.57 % | |
| broad | straight lines, refined | −0.013 | +0.115 | | | |
| broad | cubic, held | +0.628 | +0.129 | −5.63 % | 11.19 % | 11 of 12 |

These reproduce the second round's swap to the digits shown. On broad peaks the refined cubic's
mean error is −0.13 esd for La and −0.3 esd for B; the worst seed is 1.7 esd for La and 1.2 esd
for B. The held arm's warning named 11 of 12 points on every broad seed and stayed silent on
every sharp one, so the acceptance holds on the means.

**The FullProf reader** (a premise found stale at the build). `read_fullprof_pcr` already keeps
every `Nba` point line with its codeword on `FullProfModel.background`, and maps `Nba` −4 and −5
to their named functions. It refuses `Nba` < −5, because the manual's "cubic splines" code is
ambiguous there. No FullProf build step makes an `Instrument`: `to_structure` makes a
`Structure` alone. So there is nowhere for this background to land on read, and the item is left
undone until a FullProf instrument builder exists. The writer carries the points both ways:
`write_fullprof_pcr` writes a manual background as `Nba` = N point lines with each point's
codeword, and a cubic curve adds `FULLPROF_BACKGROUND_STRAIGHTENED`, since FullProf joins the
points with straight lines.

*(2026-12-26)* `fullprof.to_instrument` exists since WP-2058, and it dropped the points without a
word. It now builds them. The July 2001 manual (p. 69) says "linear interpolation between the N
given points", so the curve is `"linear"`. A form with a formula is reported and the caller's
background is kept. A polynomial or a Chebyshev series of n terms spans the same curves as
`BackgroundChebyshev.with_terms(n)`, but its coefficients depend on the fitted range, which the
file does not settle. The manual states no background outside the points, so points that stop
short of what the file fits are reported and not built.

A joint fit refused this kind because its held-point check read one pattern's fit. The check now
runs inside the per-pattern loop. One pattern fitted jointly gives the single fit's heights within
0.01 esd. In a two-pattern fit only the pattern with held points is named.

## Acceptance

The measured claims hold on the built kind, by the probes rerun on it in place of the design
swap. On broad peaks, 12 refined cubic points leave both Biso within 1 esd of the truth. The held
arm still shows its bias, and the held-point check flags it. On sharp peaks the check stays
quiet. The fast suite and the GUI gates pass.

```sh
.venv/bin/python docs/wp/2382-probe/probe.py . /tmp/out.jsonl sharp,broad 8
.venv/bin/python docs/wp/2382-probe/probe2.py . /tmp/out2.jsonl refined sharp,broad 8
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m ruff check src tests examples
```

## References

- FullProf manual (Rodríguez-Carvajal, July 2001), PDF pp. 14, 46, 69, 78; WinPLOTR manual § 5.4.5.
- GSAS-II 5.8.4: `GSASIIpwdGUI.py:1770-1835`, `GSASIIpwd.py:1041-1064`, `help/powderbkg.html`.
- TOPAS Technical Reference (online, dated 2026-12-03) § 20.21.
- Jana2006 Cookbook (RECIPROCS 2015), PDF p. 17.
- HighScore Plus quick-start guide (Malvern Panalytical, April 2020), PDF pp. 24 and 30.
- BGMN manual (2005) § 5.3.
- EXPGUI alumina tutorial, part 4 (Toby).
- Outside diffraction: the docs each row of `docs/practice.md` § Outside diffraction names.
- Fritsch, F. N. & Carlson, R. E. (1980). Monotone piecewise cubic interpolation. SIAM J. Numer.
  Anal. 17, 238-246 (the monotone cubic).
- Held-SNIP Biso bias: #1569, #1657; `rietx.background.snip`'s docstring.

## Handover log

- **2026-12-26 (ghostshift runner, c4aacd-win)** — A FullProf file's background points now reach
  the fit. Before, `to_instrument` dropped them and nothing said so. *Done*: the reader, multi-
  pattern files through `to_joint`, the joint fit's refusal lifted, the manual, the help entry, the
  skill rows and the audit rows; tests in `tests/test_projects_fullprof_instrument.py` and
  `tests/test_background_manual.py`. `write_fullprof_pcr` now states the points' own range in place
  of 5 to 100°, so its files read back.
  *Settled by Claude, each checked blind*: (1) every height arrives left to the plan
  (`vary=None`), under Yue's ruling of 2026-12-07 as `to_structure` applies it until WP-2341's task
  B2 lands. The shift lead's brief asked for the file's codewords, and the first draft did that; the
  blind check found that a held point would then read as the caller's own fix, which no plan frees.
  (2) The joint fit's refusal is lifted, since its one reason was the missing check. (3) Analytic
  forms are reported and none is converted, because the interval is not in the file. (4) Points
  short of the file's range, or two at one 2θ, keep the caller's background with a warning; a raise
  would refuse a file that reads today. (5) The writer's own placeholder is recognised by title,
  points and codewords and read as no background, silently, since the write already said it. The
  alternative, a warning, was close.
  *Audit review*: the suggested Chebyshev now has the terms the file uses, not the 24 slots its
  format has, since a spare term biases Biso; the tie's suggestion keeps both heights.
  *Next*: nothing here. WP-2341 B2 gives the heights the file's flags with the rest.

- **2026-12-20 (ghostshift runner, GUAIGUAI-7194-9db21f)** — A hold now stays on the point the
  user held. Before, adding a manual background point below a held one moved the hold onto the
  neighbouring point, and a tie between two heights onto two other points, with no warning, on
  every route but the GUI's (confirmed on `042981cfa`: the hold on the 30° point landed on the
  15° point after a point went in at 10°). `Refinement.edit` now reads each hold, tie and free
  path into the new numbering, as it already did for atoms (#1264). The same defect sat in every
  other list whose entries have no name (extra components, peak equations, emission lines), and
  they carry the same way. Where one edit both removes or changes an entry and adds another, the
  package cannot tell which entry a hold meant, so it refuses the edit and says to make one
  change per edit, rather than drop the hold and let a plan free what the user fixed.
  *Done*: `twins.item_moves` (the atoms' matcher, now shared by `atom_moves`), `entry_moves`
  with its `unsure` set, and `renumber_entry`; `Refinement._renumber_registers` (was
  `_renumber_atoms`) and `_refuse_unsure_entries`; `edit`'s docstring. Keys: a point by its exact
  2θ, a peak equation (instrument or phase) by its target, line 0 by its role as the primary,
  an extra component or another line by its whole content. The GUI's `_register_arms` reads
  every carried list through the same rule (`_entry_renames`, replacing `_manual_moves`): it
  names a renumbered component in `renamed`, keeps a hold on an entry the rule cannot tell for
  the edit to refuse, and on an old model with no table releases holds in the carried
  numbering. Two manual sentences (`reference/background.md`, `reference/data.md`). WP-2140's
  `### Inherited` gets the atoms' side: atoms still drop a hold on "a rename beside a removal".
  *Tests*: `tests/test_entry_renumbering.py` (12 cases; 6 of the first 7 fail on `042981cfa`,
  the in-place move passes there as a guard) and three in `tests/test_gui_background.py`.
  The fast selection on the final code (win32 x86-64, Python 3.12, `[dev]` venv, `-n 8`, alone
  through `serial.py`): 18 973 passed, 613 skipped, 31 xfailed, exit 0, in about 18 min. The
  branch adds 15 fast cases (14 tests, one parametrised twice), 0.51 s together in that run's
  junit; none joins the slow tail.
  `tests.reader_output`: exit 0, unchanged against `042981cfa`; the printout cap within budget.
  CI's lint steps (ruff, format, the five `tests.*` checks, Vale with relative paths): clean, 0
  Vale errors, no warning on a changed line.
  *Code review* (`/code-review high`, read-only while the suite queued): three findings, all
  fixed in `ad8c2f8e6`. (1) On an old model with no table the GUI unholds after the edit, which
  had already moved the hold, so the release raised; (2) the GUI released holds the engine now
  carries on a shortened component list and never told the client of the renumbering; (3) the
  whole-content key dropped a hold on an entry changed beside a removal (and a primary λ hold on
  a source swap). The fix for (3) is the refusal above, peak equations keyed by target, and line
  0 keyed by role.
  *Generality*: not dispatched; the branch adds no audit row and no threshold. The refusal is a
  kind-1 action under the 2026-12-05 ruling, recorded in the raise.
  *Settled* (each checked blind by a fresh Opus agent following `decision-check.md`, two
  rounds; settled by Claude under the grounds named):
  (a) a point is told by `_matched_atoms` over its 2θ, not the GUI's old "same count, same
  index" rule, under Rule 5 *Convention*: the old rule read a delete-plus-add as moves.
  (b) the carry covers every unlabelled list, under the lead's brief and "a reported defect …
  its siblings are found and fixed" (rulings, 2026-11-22); a component's `label` is a free tag,
  so its key is its content.
  (c) a constraint on an entry the edit clearly removed is dropped with a warning, the atoms'
  convention (#1264).
  (d) an entry the rule cannot tell refuses the edit, under the 2026-12-05 ruling (a fixed
  parameter is never freed later) and WP-2121's restraint refusal; the alternative was the
  atoms' drop.
  (e) the GUI uses the engine's rule for every carried list (one authority).
  (f) emission lines: I first left them out (a line's place is its role); the second check
  found that only line 0 has a role, so a Kβ inserted ahead of a held Kα2 lost the hold, and
  the branch adopted its pick: line 0 by role, the others by content.
  *Next*: the FullProf reader item still waits for a FullProf instrument builder. WP-2140 decides
  whether atoms take the same refusal.
  *PR*: #2426.

- **2026-12-19 (ghostshift runner, GUAIGUAI-7194-9db21f)** — The manual background now has
  real-data rows. On 11-BM's Si SRM 640c, seventeen refined points, six of them clicked across
  the Kapton halo, draw the same curve as the fit that holds the measured empty capillary:
  4.4 % rms apart in 1° bins, and Biso, λ and their esds agree within a fraction of an esd.
  Twelve evenly spaced points leave the halo with no point (the click aimed at 6.36° lands past the Si (111), at 7.81°) and miss its crest by 23 %; Biso's value does not move,
  but its esd grows 4.4× because the misfit is serially correlated. Held clicked points read
  near zero and the warning stays silent, which is the real-data side of "never a false
  positive". The rows verify and do not validate: the blank's level in that fit is itself
  fitted, so the topic stays not yet validated and the matrix now records the gap.
  *Done*: four rows in `tests/test_acceptance_si640c.py` (§ the manual background) with their
  validation-matrix claims (`own_result`, `characterisation`, `ceiling`), a GAPS entry for the
  manual background, `docs/VALIDATION.md` regenerated; the WP's tier paragraph corrected in
  place (dated note); `docs/wp/2382-probe/probe6.py` with `results6.jsonl`.
  *Measured* (win32 x86-64, Python 3.12.16, `[dev]` venv; the fit protocol is the blank arms'
  schedule with the heights where the polynomial was):

  | Arm | Rwp | Biso (Å²) | λ − nominal (ppm) | Bérar-Lelann | Curve vs blank arm, 1° bins |
  |---|---|---|---|---|---|
  | measured blank, scale refined (reference) | 0.0734 | 0.4217(43) | +30.6(11) | 2.98 | — |
  | 17 points, refined, cubic | 0.0703 | 0.4243(44) | +30.7(11) | 3.13 | rms 4.4 %, halo ≤ 8.6 % |
  | 17 points, refined, straight lines | 0.0736 | 0.4233(52) | +30.5(13) | | rms 4.1 % |
  | 12 even points, refined | 0.0828 | 0.4227(194) | +30.4(48) | 11.61 | rms 7.1 %, halo crest −23 % |
  | 24 even points, refined | 0.0720 | 0.4226(85) | +30.2(21) | | rms 5.8 %, halo 10 % |
  | 17 points, held | 0.0807 | 0.4163(132) | +30.8(33) | 8.24 | rms 7.3 %, under the crest |
  | 12 even points, held | 0.0953 | 0.4148(313) | +30.5(78) | | rms 11.0 % |
  | P-spline (the suite's `full` arm) | 0.0823 | 0.4219(190) | +30.4(47) | | |

  Every arm's Biso sits within 0.008 Å² of the reference. On this sharp pattern the background
  moves the esds, through the residual's serial correlation, and not the values. The residual
  between the 17-point curve and the reference swings ±6 % with the points' 5-6° spacing from 14°
  to 40°; the reference there is three Chebyshev terms, so neither curve is the truth. The held
  readings: lowest −0.8 (17 points), −5.7 at 7.81° (12 even points), against the cut of −15.
  The held 17-point curve passes under the halo's crest between two points, which the
  difference curve shows and no reading does, as the info message says.
  *Tests*: the fast selection on this branch, win32 `[dev]`, read 1 failed, 18 853 passed, 607 skipped, 31 xfailed (14 min, alone through `serial.py`); the failure was this branch's own CRLF results file, fixed and `tests/test_portability.py` rerun (21 passed). The new rows are `slow`, so the fast count does not move. `tests/test_acceptance_si640c.py` with `tests/test_validation_matrix.py` on the final tree: 1 382 passed. `tests.reader_output`: exit 0, unchanged; the printout cap is within budget. The four new rows are `slow` (the module is), 61 s for the four on this
  machine. *Code review*: `/code-review high --fix` found one: the even arm's docstrings put a point in the halo where the click lands past the (111); fixed in the docstrings and the matrix row. *Generality*: not dispatched; the branch adds no audit
  row and no heuristic (tests and a matrix row only).
  *PR*: #2384.
  *Settled*: the rows' tier (`own_result`/`characterisation`, not a validating kind), under the
  matrix's written reference kinds; the point placement (the probes' click rule, plus six points
  across the halo, since a person puts points where the background bends).
  *Next*: `Refinement.edit`'s hold carry for a renumbered point (the 2026-12-18 entry's code
  review); the FullProf reader item waits for a FullProf instrument builder.

- **2026-12-20** (ghostshift close-batch, PR #2427) — The 2026-12-18 entry below names no
  PR. Its work is PR #2364, merged on 2026-12-18 as `28425f3ec` (head `a1bb281b5`). The log is
  append-only, so this entry adds the number and leaves that entry as written. It sits here,
  out of date order, because a runner holds this WP on branch `wp2382-hold-carry` and will
  prepend its own entry at the top; two entries there would conflict. Nothing else in the WP
  moved. *Next:* unchanged from the 2026-12-19 entry.

- **2026-12-18 (ghostshift runner, MacBook-Air-9db21f)** — A user can now draw the background
  by hand: place points on the pattern, and the fit refines a height at each one, along a
  natural cubic spline or straight lines. Each height can be held instead, and the report then
  reads every held point against the data and warns where one sits above it. On the synthetic
  LaB₆ the built kind reproduces the probe: twelve refined cubic points leave both Biso within
  a third of an esd of the truth on broad peaks, while held clicked points put La's Biso 0.6 Å²
  high and the warning names 11 of 12 of them. The GUI's Background graph edits the points
  directly. Two things are open: Yue's approval of the warning's two numbers, and validation on
  real data.
  *Done*: `BackgroundManual` (`kind: "manual"`, schema 0.64) with its validator, parameter
  table (`instrument.background.h<n>`), forward branch and exact Jacobian rows; refusals by
  name on a time-of-flight bank and in a joint fit; `BACKGROUND_POINTS_HELD` (now carrying
  every held point's reading) and `BACKGROUND_POINT_ABOVE_DATA`, with audit, help and skill
  rows; the CIF phrase, the TOPAS `fit_obj` pieces and FullProf's `Nba` point lines with
  `FULLPROF_BACKGROUND_STRAIGHTENED`; the Theory section and equation; the background models
  moved to their own reference page (`reference/background.md`), because the instrument page
  passed its 50 000-character cap; the feature row `manual_background`, not yet validated; the
  GUI tab (Type "Manual", click adds, drag moves, Option-click or Delete removes, Held/Refined
  bar, curve row, a server-side seed that keeps the curve still) with vitests, a browser test
  with real clicks and a GUI guide section.
  *Measured*: § What was measured, "On the built kind" (probe3, 48 fits) and the false-alarm
  probe in § Question for Yue (probe4, 32 fits). Counts are in the PR body.
  *Generality*: the judge held the three codes and the default, and found (i) the warning
  cannot tell a held curve above the background from peak tails too wide, (ii) readings under
  the cut left no number, (iii) the suggestion missed a height a plan never freed, (iv) the
  two numbers were not ruled, and (v) the default's kind was mislabelled. (ii), (iii) and (v)
  are fixed; (i) is measured and named in the message; (iv) is the question above.
  *Not done*: the FullProf reader item (stale premise: no FullProf build makes an
  `Instrument`; § What was measured); the Si 640c and Kapton validation; a live curve preview
  during a drag (a visual question for Yue); the magnetic width stage frees `c*` only, so it
  never frees `h*` (Mike's area).
  *Code review* (`/code-review high --fix`): two fixes landed. Held now means the user's hold
  on the height, not "left still by the last stage", so a lone stage freeing the zero shift no
  longer reports every height held (test added); and a failed reload after a point edit no
  longer locks the graph. Two findings are declined here as design calls: the magnetic plans
  free `instrument.background.c*` and so never a manual height (Mike's area; the report then
  names the heights as unrefined, so it is not silent), and `Refinement.edit` keeps holds and
  ties by path, so inserting or deleting a point through the python API moves a hold onto a
  neighbouring point (the GUI carries them itself). The second wants a carry or a refusal in
  `edit`, as atom renumbering has (#1264).
  *Gotchas*: deleting a point or switching kind prints a harmless "restored parameter path(s)
  no longer exist" warning from `refine.py`.
  *Next*: Yue answers the question above; then `Refinement.edit`'s hold carry for a renumbered
  point; then the Si 640c validation row.

- **2026-12-17** — Filed for a decision. A point background has been asked for twice, and the
  question is what the points do in the fit. Practice splits: GSAS-II starts a function from them,
  FullProf and Jana2006 hold or refine a curve through them. A probe on a synthetic LaB₆ showed
  three things. Starting a function from points changes nothing in the answer. Holding the curve
  through clicked points triples La's Biso on broad peaks. Refining a height at each point is as
  accurate as holding the true curve, with a cubic curve at 12 points or a linear one at 30. The
  brief above recommends a new kind with refined heights and a cubic curve, as a lean.
  *Filing*: no open WP owns it. WP-2129 deferred it to the port and closed; WP-2378 builds the
  swap and points here. *Done*: the practice section in `docs/practice.md`; the probe in
  `docs/wp/2382-probe/`; a pointer from WP-2378's tasks and the milestone record. *Settled*: the
  number (2380 and 2381 are taken by PR #2333); the milestone (gui-overhaul, which deferred it);
  P3. *PR*: #2336. *Next*: Yue's ruling on the option, the interpolation and the names.
- **2026-12-17, second round (ghostshift runner, design 2)** — Yue answered the first brief:
  held or refinable points, curved by default, and his idea of a polynomial pinned at the points.
  *Done*: his answer recorded verbatim; practice outside diffraction surveyed (a subagent read
  the docs of a dozen tools; `docs/practice.md` § Outside diffraction); a second probe
  (`probe2.py`, 256 fits) measuring five curves held and refined, with swing, absorption and a
  held-point check; the brief rewritten for the second decision. *Found*: holding points biases
  Biso whatever the curve. A refined polynomial through the points is exactly a Chebyshev of as
  many terms, so the pinned polynomial adds no new refined curve. Held, it swings 19-281 % of the
  background's height between points. The held-point check separates broad from sharp cleanly (11 of 12
  points below −3 against none). *Settled*: the check's window (21 channels, the click's own
  averaging width) and threshold (−3) as candidates for the probe only; the build sets them.
  *PR*: #2346. *Next*: Yue's ruling on the brief's four recommendations and the names.
- **2026-12-18, the held-point cut (ghostshift runner)** — Yue answered the question on the
  check's two numbers: "held peak: parsimony and never false positive". *Done*: the answer
  recorded verbatim under the question; `probe5.py` (304 fits, 16 seeds) adds the Gaussian
  misfit both ways and the too-narrow Lorentzian to probe4's cases, and a partial arm for the
  bias a silent curve leaves; `BACKGROUND_POINT_Z` −3 → −15; the window kept at 21; the info
  message says a reading above the cut can still bias; the theory chapter now quotes both
  numbers through MyST substitutions rather than typing them; the skill row, the tests (one
  new: correct points under the too-wide profile stay silent) and both audit rows, dated
  2026-12-18. *Found*: the old −3 fired on correct points even under the true profile (once in
  16 sharp seeds). At −15 no correct point fires, 5-6 of 12 clicked broad points are named, and
  a curve half-way to the clicked heights stays silent with La's Biso up to 0.29 Å² high.
  *Next*: the Si 640c validation.
