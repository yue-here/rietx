# WP-2382 — a background drawn through points the user places

Milestone: gui-overhaul · Status: ⬜
Depends on: —
Priority: P3 2026-12-17 — a feature the open milestone deferred to the port (P2); down a rung, since nothing in it can start before the maintainer picks an option

## Goal

The Background graph offers a background the user shapes by placing points on the pattern, in the
form the maintainer picks below. The GUI does it through a Python call any script can make too.

## Context

### The decision brief

**Source.** Yue, 2026-12-17, reviewing the rebuilt GUI's Background graph (WP-2378's review
page): "We should also offer a manual point-based backgrounding option." The design rounds drew
one in the prototype in November. On 2026-11-07 Yue deferred it: it "needs more UI work, deferred
until the GUI goes into the main repo" (WP-2129, design 5). The gui-overhaul milestone record lists
it as waiting on the maintainer, because a new background kind is a stored-format change. This
file was written by a ghostshift runner (Claude) on 2026-12-17.

**The decision.** What the points a user places should do in the fit. It comes to Yue on three
triggers: one option is a stored-format change, the choice names a new kind on the GUI and the
API, and it rests on how scientists use a background they draw.

**Why it matters.** A user places points where they judge the pattern is background, between the
peaks. A program then does one of four things with them. It holds the curve through them fixed. It
refines the curve's height at each point against the data. It fits its usual function to them once,
as a start. Or it uses them to restrain that function during the fit. rietx today has a Chebyshev,
a P-spline and a held measured curve. None of them takes points. The GUI's Type switch starts a
new background at zero.

The choice moves numbers a user quotes. Where peaks are broad or crowded, the troughs a person
clicks still hold peak tails. A curve held through those points sits too high under every peak.
The fit then pays for it with the scale and Biso. Rwp rises, but no diagnostic names the
background as the cause. The background-absorption screen, which reports a background able to
imitate peaks, cannot see a held curve. rietx's rules forbid this form for an estimated curve: hold
a measured blank, co-refine an estimate. They cite a held SNIP curve that put La Biso 8.8 esd high
on a synthetic LaB₆ (#1569).
Importance: moderate. It decides whether a common GUI action can bias Biso and phase fractions.

**Aim.** That a scientist who reaches for points, as they would in FullProf or GSAS-II, gets a
background that follows the shape they see and still leaves Biso and the scale unbiased.

**Options.** Five. Dropped: TOPAS's form, penalties pinning the Chebyshev to values read off the
plot. It needs restraint rows on the background and gives the user less control than option B.

- **Do nothing.** Type keeps Chebyshev and P-spline. A user who wants a hand-shaped background
  raises the Chebyshev's terms or uses the P-spline. Free and reversible.
- **A. The points seed the chosen function** (GSAS-II's Fixed Points, EXPGUI's BKGEDIT). The user
  places points, and one action fits the Chebyshev or P-spline to them. The fit then refines that
  function as today. The points are a GUI aid kept in the project's GUI settings (`ProjectDoc.ui`),
  not in the model. Cost: one library function (least squares of the function on the points), a
  points mode and a fit button on the Background graph, a vitest and a browser test. No
  stored-format change. Fully reversible. **Measured: it changes nothing in the answer.** In all 16
  fits below, the seeded Chebyshev landed on the same values as rietx's flat start, to every digit
  printed, in the same number of evaluations. The background enters the model linearly, and its
  start did not move where the fit ended (the mechanism is inferred, the equality measured). A changes what the user sees before the first fit and in a
  stage that holds the background. An 8-term Chebyshev that cannot follow the shape stays wrong:
  on broad peaks over a hump it left B's Biso 0.26 Å² high (3.9 esd).
- **B. A new background kind: a curve through the points with a refined height at each point**
  (FullProf `Nba` ≥ 2 with codewords; the prototype's Points type). Each height is a parameter
  with an esd. A point can be held with the existing hold verb, which is the prototype's "Pinned".
  A pinned point is a held estimate in miniature, so it carries option C's risk where it sits.
  The curve between points is linear or a natural cubic spline, a sub-choice below. Cost: a new
  member of the background union, so a stored-format change and a schema-version line. Sixteen
  modules dispatch on the background kind by name. The TOPAS writer is the one export that carries
  a background; TOPAS has no point background, so it would write the curve as `fit_obj` pieces, as
  it writes the P-spline today. It is a new topic under Rule 4: an equation in the manual, a Jacobian test, and an off state that
  reproduces every earlier number. rietx's FullProf reader already parses a `.pcr`'s background
  points and drops them; this kind would let an import keep them. Reversible only by a migration,
  once projects store it. **Measured: as accurate as holding the true curve.** With 12 points on
  broad peaks, the cubic form left La and B Biso within 0.02 Å² of the truth and the scale within
  0.05 %. The linear form needed more points: with 12 it left B's Biso 0.12 Å² high (1.7 esd), and
  with 30 it was within 0.02 Å². The absorption screen sees this background. It scores 0.60 to
  0.70 on broad peaks, against 0.56 for the 8-term Chebyshev and a guard of 0.25. So the report
  warns about every free background here, and does not single this one out.
- **B2. The same idea on the P-spline rietx already has.** The points become the P-spline's knots,
  unevenly spaced, and its coefficients refine. No new kind and no stored-format change, since the
  knots are already a stored list. Measured as accurate as B's cubic form. The costs are in meaning.
  A coefficient is not the curve's height at a point, so a point cannot be held, has no esd of its
  own, and the prototype's Pinned/Fitted bar cannot be built. The P-spline's stiffness assumes even
  knots. With uneven ones the same λ bends some stretches more than others, so a points P-spline
  would run unpenalised (λ = 0).
- **C. Hold the curve through the points** (FullProf with codewords 0, Jana2006's manual
  background, HighScore's "Use available background"). It costs almost nothing:
  `BackgroundFixedPlusChebyshev` already holds a curve given as points and interpolates linearly.
  One trap: the CIF export calls the curve "measured" whenever its `fixed_source` is set. **Measured:
  harmless on sharp peaks, badly wrong on broad ones.** On broad peaks the clicked points sat 27 %
  above the true background on average, and up to 53 %. La's Biso came out 0.90 Å² against a true
  0.30. B's came out below zero, −0.30 Å² against a true 0.40. The scale fell 6.2 %. Rwp read
  11.0 % against 3.6 % for the truth, so this case is visible. With three refined Chebyshev terms on top, as
  Jana2006 does, the scale was still 2.9 % low. It breaks rietx's rule against holding an estimate.

**Practice.** Surveyed for this WP; the table is `docs/practice.md` § A background drawn through
points the user places. Every program with a GUI except BGMN lets a user place points. GSAS-II and
EXPGUI use them to start a function the fit refines (A). GSAS-II's help says to free the background
"in the final fitting stage", fitted "against the actual data points". FullProf holds the curve or
refines each height, the user's choice per point (C or B), linear or cubic. It warns that many
refined points "may behave similarly to the Fourier filtering technique", which can enter the Bragg
peaks. Jana2006 and HighScore hold it (C), Jana2006 with a refined polynomial on top. TOPAS has no
point background (the dropped form). BGMN refines a polynomial or scales a measured curve. The
practice is settled and has not moved recently. Option A departs from FullProf, Jana2006 and
HighScore. Option B departs from GSAS-II and EXPGUI. Option C departs from rietx's own rule.

**Recommendation.** B, with the cubic form. Confidence: a lean.

The crux is whether the user's points stay in the model through the fit. The ask, the prototype and
FullProf all say they do: the user shapes the curve and sees each point's height move. Where they
stay, they must refine, or option C's bias returns. The measurement shows a refined-height curve is
as accurate as the truth on both cases. A is the safe runner-up and the cheapest. It loses on the
crux: the measurement shows it shapes nothing in the answer, so the user's points do not set the
background they asked to set. B2 is as accurate and avoids the format change. It loses because a
point would have no height of its own to hold or to read an esd from. C is cheapest of all. It
loses on correctness: it put La's Biso at three times its true value. The cubic form is chosen over
the prototype's straight lines by the measurement. Twelve points were enough for cubic and not for
linear. How many points users place is not known; the prototype starts with five.

What would flip it. If a point needs no height of its own (no pin, no esd), B2 does the same job
with no stored-format change. If no stored-format change is wanted before the swap, A or B2 can
ship first and B later. A real pattern whose background has a kink, such as a beam-stop edge, would
favour the linear form. The probe's backgrounds are smooth.

**Sub-decisions inside B, also Yue's:**

1. *Linear or cubic between points.* The prototype draws straight lines, and its handover lists
   that as a design call ("points join by straight lines"). The measurement favours cubic at
   sparse points. FullProf offers both. Lean: cubic.
2. *Names.* The kind's name in the API and in `.rxt` (a candidate: `BackgroundPoints`, kind
   `"points"`), and the Type label, "Points" in the prototype. No field term is standard: FullProf
   says interpolated background points, GSAS-II "lin interpolate" and "fixed points", Jana2006
   "manual background".

### What was measured

`docs/wp/2382-probe/probe.py` (results in `results.jsonl`, tabulated by `summ.py`). rietx
1.15.0.dev0 on this tree, macOS arm64, Python 3.12.10. A synthetic LaB₆ (Poisson counts, λ 0.7 Å,
4-50° 2θ at 0.01°) over a known smooth background with a broad hump. True Biso: La 0.30 Å², B 0.40
Å². Two cases: sharp peaks (FWHM about 0.03°) and broad peaks (about 0.4°). Points are placed as a
person clicks troughs: twelve (or thirty) evenly spaced positions, each moved to the lowest stretch
of a 41-channel running mean nearby, at the mean count of 21 channels there. Each arm refines scale,
cell and both Biso, with the profile held at the truth. Eight seeds per case; mean over seeds.

Broad peaks (the case where points matter):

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

On sharp peaks every arm's mean stayed within 0.17 Å² and 1 esd of the truth, and the clicked points sat
within 6 % of the true curve. The B arms have no rietx kind. The probe ran them by swapping the
P-spline's design matrix for a linear or a natural-cubic one, so the solver and the report are
rietx's own. The reference itself reads La's Biso 0.012 Å² low (1.9 esd) on broad peaks. That is
the floor this probe resolves, and the arms are read against it. One synthetic structure and one
background shape: this measures the mechanism, not how often it bites on real data.

### Where the work lands (option B)

- `src/rietx/schemas/instrument.py`: a new `Background` union member storing the points' 2θ and a
  `Parameter` height each, at least two points spanning the fitted range (a range the points do not
  cover is refused, as `interpolate_fixed` refuses one).
- `params/vector.py` registers the heights (`instrument.background.h0` …, a name for Yue with the
  kind's); `model/forward.py`'s background branch builds the design matrix, which is the exact
  Jacobian, since the curve is linear in the heights.
- The sixteen modules that dispatch on the kind by name (measured by `grep` on this tree): the
  schemas, the background package (`auto`, `estimators`, `select`), `help.py`, `_audit.py`,
  `io/exporters.py`, the pdCIF writer, the TOPAS writer (`io/projects/topas_input.py`),
  `gui/background.py`, `viz/compare.py`, `optimize/statistics.py`, `indexing/extinction.py`,
  `params/vector.py` and `model/forward.py`. The `.rxt` text document (`gui/textdoc.py`) lists
  parameters by path, so the heights reach it as rows; a test checks that they round-trip.
- The GUI: Points as a third Type on the Background graph, built from the prototype (click adds,
  drag moves, Option-click or Delete removes down to two, a bar offering Pinned/Fitted and Delete).
- `docs/docs/theory/background.md`: the equation and its source.
- The FullProf reader builds this background from `Nba` ≥ 2 points instead of dropping them.

### The tier of what this WP adds

No new default and no automatic action, so Rule 1's kinds do not apply. The interpolation is
named practice (FullProf, GSAS-II). Validation: the independent measurement is 11-BM's Si SRM 640c
with its own empty Kapton capillary (`tests/data/11BM_Kapton.xy`, WP-1309). The test would place
points on the specimen pattern and report the refined curve's mismatch against the scaled blank,
and Biso against the fit holding the blank. Until it runs, the topic is not yet validated.

## Non-goals

- Changing what the Chebyshev and P-spline do, or any default.
- TOPAS's penalty pins (the dropped option).
- A points background for time-of-flight or a joint fit. The first build covers one constant-
  wavelength pattern; the others refuse it by name.

## Tasks

Waiting on the maintainer's choice of option, interpolation and names. The tasks are for option B;
another choice rewrites them.

- [ ] **The ruling**, recorded here and in `docs/rulings.md`.
- [ ] **The kind**: the schema member, its validator, the parameter table, the forward branch, the
      schema-version line and `docs/contracts/schema.md`; `help.py` rows.
- [ ] **Verification**: the analytic columns against a 100 % physical-step difference (the model is
      linear in the heights); a row in `tests/test_cross_backend.py`; the off state reproduces the
      goldens; one pinned point stays where it was put.
- [ ] **Readers of the kind**: the sixteen modules above, each a branch or a refusal naming the kind.
- [ ] **The FullProf reader** keeps `Nba` ≥ 2 points as this background.
- [ ] **The manual**: the equation in `theory/background.md`, and the GUI chapter.
- [ ] **The GUI**: Points as a Type, from the prototype, with a vitest and a browser test with real clicks.
- [ ] **Validation** on Si 640c and its Kapton blank, reported in the quantity's units.
- [ ] Tests (unit; the validation row) + obs/calc/diff PNGs to `tests/output/`
- [ ] Skill: a reference row for the new kind, saying that held points bias Biso on broad peaks.

## Acceptance

The three measured claims hold on the built kind, by the probe rerun on the real kind in place of
the design swap: on broad peaks, 12 cubic points leave both Biso within 1 esd of the truth, and the
held arm still shows its bias. The fast suite and the GUI gates pass.

```sh
.venv/bin/python docs/wp/2382-probe/probe.py . /tmp/out.jsonl sharp,broad 8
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
- Held-SNIP Biso bias: #1569, #1657; `rietx.background.snip`'s docstring.

## Handover log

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
