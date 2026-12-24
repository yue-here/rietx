---
name: rietx
description: >-
  Refine powder diffraction data with the rietx Python package (Rietveld, Le
  Bail, Pawley, phase quantification, indexing an unknown cell, judging a
  FitReport) — read it before the first fit() whenever a task involves a powder
  pattern, a CIF to fit against one, phase fractions, a cell to determine, an
  in-situ series, a batch of candidates or of patterns fitted as separate
  jobs, or an existing rietx result to judge. Read it too before drawing a
  crystal structure from a CIF or a refined model. rx.viz.render_structure
  draws one to a PNG with polyhedra and a view down any axis, without a
  browser.
license: MIT
compatibility: Requires the rietx Python package (pip install rietx) and Python 3.11+. Works offline — this file and its references ship in the wheel; the user manual it names is hosted at https://rietx.org.
metadata:
  version: "1.15.0.dev0"
  homepage: "https://rietx.org"
---

# Refining powder diffraction data with rietx

How to drive `rietx` on real data: the order of work, and the checks before you believe a number. Rwp ranks fits of the same data over the same channels. It certifies nothing else (rule 15).

## Routing

**A name in front of you is its own index.** A `Diagnostic` code, a field or a verb has its row in one of these files, and `grep -rn NAME references/` finds it wherever it lives. Run it from this file's directory. §5, §7, §8 and §9 are reference files, not sections of this body.

| When | Load |
|---|---|
| before any call; § Out CIF and tables | [api](references/api.md) |
| another program's file (`.EXP`, `.prm`, `.gpx`, `.pcr`, `.inp`) to read | [api-io](references/api-io.md) |
| a structure figure or a pattern plot | [api-figure](references/api-figure.md) |
| §5 quoting or comparing a number; Layer 0/1/2 | [numbers](references/numbers.md) |
| §7b-7f unknown phase: peaks, indexing, extinction | [indexing](references/diagnostics-indexing.md) |
| §7j a magnetic code, a satellite, a moment | [magnetic](references/magnetic.md), [api-magnetic](references/api-magnetic.md) |
| §7l neutron data | [neutron](references/neutron.md); TOF: [tof](references/tof.md), [api](references/api-tof.md) |
| a missing atom | [api-fourier](references/api-fourier.md) |
| §4/4b how to read the fields a judging rule names | [judging](references/judging.md) |
| §6 something declined to answer | [abstention](references/abstention.md) |
| §8 a result that makes no sense | [surprises](references/surprises.md) |
| §9 a converged fit whose report suggests nothing, or several branches to choose between | [history](references/history.md) |
| §9b a ramp or a sweep, or several patterns in one joint fit | [series](references/series.md), [api-series](references/api-series.md) |
| §9c a screen, a tray of specimens or a pool of fits, before launch | [batch](references/batch.md), [operating](references/batch-operating.md), [api-batch](references/api-batch.md) |
| §9d a human watching, or with the project open in `rietx gui`, or a finished run on disk | [watching](references/watching.md) |

Read signatures from the package, never from memory: `rx.capabilities()`, `rx.help_for(path)`, `inspect.signature(obj)`.

---

## 1. Preconditions

Rietveld refinement locally fits a model you already believe. Check each row before `fit()`:

| Requirement | How |
|---|---|
| Every crystalline phase is modelled | `rx.Structure.from_cif` per phase, joined as `rx.Structure(phases=[*a.phases, *b.phases])`. |
| The starting cell puts each calculated line on its observed peak | the CIF, or `rx.index_pattern` (§7d). Peak windows are fixed per stage, so a peak further off is out of reach and leaves a residual peak |
| The wavelength is right | the file header, an instrument file (api-io), or `rx.Instrument.bragg_brentano(radiation=...)`: `"CrKa"`, `"FeKa"`, `"CoKa"`, `"CuKa"`, `"MoKa"`, `"AgKa"`, suffix `1` for Kα1 only. No fit detects a wrong one. Never hand-enter a textbook value (§8.11) |
| The geometry is right | `rx.Instrument.bragg_brentano`, or `rx.Instrument.debye_scherrer` for a capillary. Aberrations are per geometry; hand-built: `unstated` |
| Intensities are raw counts | `rx.read_pattern` reads the file's esd column. Wrong weights make every esd wrong |
| The starting width is within ×2 | `W` is the squared Gaussian FWHM at low angle (Γ_G² = U·tan²θ + V·tanθ + W; `rx.help_for("instrument.profile.w")`). Its default, 1e-3 deg², is a 0.03° synchrotron line. Seed `W ≈ (0.6·H)²`, `X ≈ 0.6·H`, with H the median `fwhm` of the strongest `rx.pick_peaks` peaks (§10): Gaussian and Lorentzian halves of 0.6·H combine to about H |
| The fitted range is yours | `fit(two_theta_limits=(lo, hi))`, and the same tuple to `rx.auto_background`. `PatternData.excluded_regions` drops intervals |

Never subtract a background: it breaks the weights. Co-refine one: `rx.auto_background(data, kind="chebyshev").background`, or the default P-spline. Hold a measured blank, never a SNIP curve, with `BackgroundFixedPlusChebyshev.from_pattern(blank)` (§8.29).

---

## 2. The turn-on order

**Before you free a parameter, and before you keep it, ask whether it is physically meaningful for this specimen and instrument**: what effect does it describe, and could that effect have this value? `ref.suggest(data)`, a t-ratio and ΔBIC say only whether the data respond to a parameter the model already has; they cannot see a missing phase, a wrong structure or an effect nobody declared. A better fit at an implausible value usually means another error is being absorbed, or that the data do not measure it: hold it at a physical value and look for the cause.

Free parameters in groups, cumulatively, each group converged before the next (McCusker et al. 1999, *J. Appl. Cryst.* **32**, 36). `fit(data)` does this for rows you set: `ref.use_preset(…)`, then `ref.set_vary(globs)`. A second `fit` once converged runs one stage (`staged=True`: all; `False`: at once).

| Preset (`rx.PLAN_INFO`) | When |
|---|---|
| `mccusker_default` | after a held Pawley profile (rule 4), and to reset a fit gone wrong: scale, background, zero, cell, widths |
| `mccusker_structural` | the same, then coordinates, Biso and ADPs, declared PO, extinction, roughness. The worked default (§10) |
| `lab_bragg_brentano` | zero and sample displacement free together (rule 5), with Kα2 ratio and axial S/L. Only where something outside the fit pins one of the two |
| `instrument_calibrate` | `fit(plan=)` only: a standard, its certified cell held; then `rx.save_instrument_profile` |
| `sample_refine` | a specimen after `rx.load_instrument_profile`, the only plan whose size and strain are the sample's |
| `pawley_default` | `mode="pawley"`: cell, zero and widths; one free intensity per reflection |

**Pawley** (`mode="pawley"`) fits the profile without a structure, so a structure error cannot reach the widths. It also gives a cell, or intensities for structure solution. Where reflections crowd, check its cell against a structure (judging.md §2). Prefer it to Le Bail (`mode="lebail"`). On broad Lorentzian lines a Le Bail fit can stop far above the minimum with `usable` True (a lab NIST SRM 660c pattern).

4. **With no instrument profile loaded, fit the profile by Pawley, then fix it for Rietveld**: `ref.use_preset("mccusker_structural")`, `ref.fit(data, mode="pawley")`, `ref.set_vary(["instrument.profile.*", "instrument.zero_shift"], False)`, then `ref.fit(data)`. The held widths include the specimen's broadening, and no later fit warns. Quote no size or strain.

---

## 3. The degeneracies

| Group | Signatures | Action |
|---|---|---|
| zero · displacement · cell | const · cosθ · tanθ | refine zero or displacement, not both, unless a calibration pins one |
| zero · capillary offsets · cell | const · sin2θ · cos2θ · tanθ | the Debye-Scherrer version; needs a wide range (§8.18) |
| size · strain | 1/cosθ · tanθ | one parameter over a short range |
| scale · ADPs · background · absorption · roughness · extinction | smooth in Q | each absorbs the others (rule 14) |
| capillary µR · scale · Biso | exactly | compute µR from the specimen, never refine it (§8.1) |
| flat-plate µt · scale · Biso | mostly | compute µt, never refine it (§8.12) |
| PO · occupancy | specific hkl | correct texture before you refine an occupancy |
| overlapped intensities (Pawley) | identical | quote the sum; the split is undetermined. Between two phases, their widths and cells too (judging.md §2) |
| extra peak · the reflection under it | identical | `EXTRA_PEAK_ON_REFLECTION`; declare one only for a real intruder (§8.23) |

5. **Free a group's second member only when something outside the fit pins the first.**
6. **`HIGH_CORRELATION` (info) lists each pair above |ρ| = 0.98.** The data fix the pair better than either value, and each esd already carries it. Widening bounds does not help.
7. **Constrain what chemistry makes one quantity**: `ref.tie_equal([paths])`, `ref.tie(path, source, scale=, offset=)` (`occ₁ = 1 − occ₀` is `scale=-1, offset=1`), `ref.untie`. Tie only values within their combined esds in the free fit, never judged by Rwp (judging.md § rule 7).

`ref.set_vary(globs, False)` fixes a row in every fit (§8.25). It can refuse: read its return.

---

## 4. Judging a fit

Judge in this order. Act on each warning `ref.summary(deliverable=…)` prints in full, then grep its code. The fields: [judging](references/judging.md).

8. **Status and guards first.** `result.usable` is false when the fit did not converge or carries an `"error"` diagnostic: read no value from it. Then `result.diagnostics`, then `result.statistics.max_shift_over_esd`. Above 0.1 under `converged`, a direction is still walking: bound it, or find its correlated partner (rule 6).
9. **Read the difference curve by region**: `report.regions` (local Rwp, χ² share) and `cumulative_chi2_breakpoints`; TOF: `tof_regions` alone.
10. **Read `report.residual_peaks`** (TOF: `tof_residual_peaks`), largest first; `height_over_sigma` is negative where the calculated curve is above. `reflection_offset_fwhm` counts from the nearest reflection (`phase`, `hkl`). Many widths off: a missing phase, a wrong cell or a shift. Within a few: a position, width, shape or intensity misfit, or a foreign line there (`flank`, abstention.md). `result.tick_hkl` names `result.ticks` by index.
11. **Check that the values are possible**: no negative Biso, no occupancy above 1, no cell moved further than its start could have been off, no non-ellipsoid ADP. Read the bonds and angles in `result.geometry` too, which nothing scores. A `None` esd means no covariance or fixed by symmetry, never zero.
12. **Quote each esd with its trio.** Every esd already carries `statistics.esd_inflation`. Pass on `report.identifiability`'s raw χ²_red, the inflation and Durbin-Watson beside it.
13. **Settle an exchange by a swap.** In `report.identifiability.exchanges`, a high `r2` beside a `partner_significance` of many esds says a held parameter may carry the same signal as a free one. `rx.report.compare_rivals(ref, data, finding)` fits each member alone, the other at its null. Its `chi2_ratio` is held over partner, so below 1 the held one fits better. Quote it with both values, and reject an unphysical one (§2). At about equal χ² the data have not chosen: say so, or settle it by protocol. Never free both in one fit: that rides §3's ridge to a better Rwp.
14. **Read the background before Rwp.** In `report.background`, `worst_absorption` and `worst_absorption_path` say how much of a structural parameter the background can mimic. `off_region_chi2_reduced` and `off_region_durbin_watson` catch systematic misfit between the peaks.
15. **Then Rwp and GoF**, beside `background.rwp_background_subtracted`, which separates two fits of the same data.
16. **Read R factors last.** `result.phase_agreement` (`r_bragg`, `r_f`) flatters any model, because I(obs) is partitioned by I(calc). Never cite R_B as evidence a correction helped, nor compare a trace phase's with the major's. Le Bail and Pawley have none.

**Adding a parameter**: §2's question first. Then `rx.report.compare_freed(restricted, full)` says whether the data measure it. **Against another code**: adopt its file's wavelengths, refined set, held parameters and excluded regions, match the channel count, then compare.

---

## 4b. Declare the deliverable

**Stop when the fit is good enough to answer the question the experiment was designed to ask**, at any Rwp. If you do not know the question, ask. The last column says what that takes.

`ref.summary(deliverable=…)` prints these rows. A series has its own (§9b).

| Deliverable | Rows that decide it | Stop when |
|---|---|---|
| Phase ID | positive residual peaks many widths from a reflection (rule 10); `report.lebail_gap.ratio`, Rietveld over Le Bail Rwp: ≫ 1: every line indexed, the intensity model misfits | no strong one is left. An abstention on broad overlapped peaks does not block it |
| QPA | `result.qpa.phases` (`weight_fraction`, `zmv`); `report.background` absorption first, then absorption geometry, then impossible values. A large gap ratio means wrong fractions | fractions stable under a change of background flexibility, `worst_absorption` under its threshold, no unresolved scale or ZMV code, no trace-phase `ref.profile_fraction` finding. The esd is precision, not accuracy ([judging](references/judging.md)) |
| Microstructure | `result.microstructure`: size (Å), Δd/d, `size_agreement`; the report's `separable`; `BOUND_HIT` | `separable` is not `False` and the readings agree. Quote the size as an order of magnitude with its `scherrer_k`. `False` asks for a wider 2θ range |
| Structure | all of §4, plus `report.texture`, `report.strain`, restraint tension, ADP positive-definiteness, `report.identifiability.exchanges` | the three stop conditions (§10), with each exchange swapped (rule 13) |
| Cell | `report.identifiability.exchanges` with zero, displacement | exchanges settled (rule 13); an absolute only against a standard |
| Calibration | instrument terms; the certified cell held | the cell never freed (`instrument_calibrate`, rule 5) |

Before you execute one of `report.suggested_actions`, verify it with `rx.report.predict_then_verify(ref, data, action)` or on a history branch (§9). Treat a capped confidence as an open question, and never run a vetoed action.

---

## 6. Abstention

17. **Propagate an abstention.** With `report.abstained_reason` set, branch on `report.abstained_kind`; read no region as a cause then, `gates_passed` or not.
18. **Adopt a cell from `IndexingResult.best_or_none()`, not from a rank.** `None` is the usual first outcome: act on each candidate's refuting `confidence_caveats` first (§7c). Adopting an ungated cell is your stated decision, and a refinement checks it (§7d).
19. **A failed gate names no cause.** With `region.gates_passed` false, read `region.gate_failures`; its coefficients are display only.
20. **Report collinear answers as unresolved.** A non-separable trend, `PAWLEY_OVERLAP_UNRESOLVED`, `INDEX_GEOMETRIC_AMBIGUITY`, `EXTINCTION_GROUPS_NOT_SEPARABLE`: extend the range, report both, or carry the list forward. A group's sum is the datum.
21. **Quote no held or unquotable value as measured.** `PHASE_UNCONSTRAINED`, `STEPHENS_STRAIN_NOT_POSITIVE`, `BOUND_HIT`, `FLOOR_HIT`, `HARMONIC_HELD`: the data did not set the number, whatever its esd.

---

## 10. A worked default

A Bragg-Brentano lab pattern and a CIF. Adapt the plan, and keep the checks. To reproduce another program's fit, follow §4 instead.

```python
import numpy as np
import rietx as rx

PATTERN, CIF = "sample.xy", "phase.cif"
data = rx.read_pattern(PATTERN)
structure = rx.Structure.from_cif(CIF)
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
limits = (float(np.min(data.two_theta)), float(np.max(data.two_theta)))  # narrow to what you trust
instrument.background = rx.auto_background(data, kind="chebyshev", two_theta_limits=limits).background

strong = sorted(rx.pick_peaks(data, instrument).peaks, key=lambda p: -p.intensity)[:12]
h = float(np.median([p.fwhm for p in strong]))                           # §1 width seed
instrument.profile.w.value, instrument.profile.x.value = (0.6 * h) ** 2, 0.6 * h

ref = rx.Refinement(structure, instrument)
ref.use_preset("mccusker_structural")                                    # what refines, §2
ref.fit(data, mode="pawley", two_theta_limits=limits)                   # rule 4: profile first
ref.set_vary(["instrument.profile.*", "instrument.zero_shift"], False)
result = ref.fit(data, two_theta_limits=limits)

print(result)                                                            # rule 8
for d in result.diagnostics:
    print(d.level, d.code, d.where, "->", d.suggestion)
report = ref.report(plan="mccusker_structural")
if report.abstained_reason:                                              # rule 17
    print("Layer 1 abstained:", report.abstained_kind, report.abstained_reason)
print(report.residual_peaks[:10])                                        # rule 10
print(ref.summary(deliverable="structure", report=report))               # §4b
```

**Stop when the question is answered (§4b).** For a structure, check three stop conditions; go on only if what is left could change the answer:

22. every diagnostic is resolved, or understood and reported;
23. `report.abstained_reason` is unset and `report.attribution` attributes no remaining region above the significance gate; and
24. the next parameter group has no physical reason to be free (§2), is not measured by the data (§4), or trips a guard.

**Report** the refined values with their esds, the unresolved diagnostics as systematics, the protocol you ran (plan, held parameters, excluded ranges, channel count) and `result.provenance`. Write files with `rx.write_refinement_cif` and `rx.write_qpa_table`.

Manual: <https://rietx.org/docs/>; its pages as markdown: <https://rietx.org/llms.txt>.
