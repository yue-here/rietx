# WP-2249 — the Judge step's caveats and engines in words

The rebuilt GUI at `/next`, workflow "Peaks and indexing", on the synthetic LaB₆ pattern the GUI
browser tests use, cubic only, at 1440 × 900. *Before* is `main`'s build, *after* is this branch.
The Judge step used to print a candidate's caveats and engines as code names
("fom panel reduced", "dichotomy, svd, trial_error"). It now prints words from `rietx.help`.

The LaB₆ run raises one caveat, so the pictures show the change of register, and the five
questions are about words this run does not raise. The full list of words is the table in the
WP's § Context.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/q0-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/q0-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/engines-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/engines-after-light.png" width="420"> |

## What to decide

1. **`indexed_fraction_low`: the peaks a cell indexes carry too little of the measured
   intensity.** This caveat refutes a cell. A: "explains too little intensity" (new). B: the
   prototype's "explains too few lines", which is also the words of `indexed_lines_low`, a caveat
   that only caps the grade. Lean: A, because B would hide which of the two fired.

   | A | B |
   |---|---|
   | explains too little intensity | explains too few lines |

2. **`validation_failed`: the whole-pattern check of the cell failed.** A: "whole-pattern check
   failed" (new). B: the prototype's "Le Bail check failed". The check is a Pawley fit by
   default, and the heading above the caveat reads "Pawley check". Lean: A, because B contradicts
   that heading.

   | A | B |
   |---|---|
   | whole-pattern check failed | Le Bail check failed |

3. **`not_validated`: no whole-pattern fit checked the cell.** A: "not checked by a
   whole-pattern fit" (new). B: the prototype's "not checked by a Le Bail fit". Lean: A, for the
   reason in question 2.

   | A | B |
   |---|---|
   | not checked by a whole-pattern fit | not checked by a Le Bail fit |

4. **`shift_allowance_assumed`: the zero shift was not measured, so the line-matching window was
   widened to allow for one.** A: the prototype's "zero shift assumed". A reader may take it to
   mean the shift was assumed to be zero. B: "zero shift not measured". Lean: B, because it says
   what happened.

   | A | B |
   |---|---|
   | zero shift assumed | zero shift not measured |

5. **`volume_unphysical`: the cell volume falls outside a physical floor or Smith's envelope.**
   The test uses neither the data nor the fit. A: the prototype's "volume the data cannot
   support". B: "implausible volume". Lean: B, because A names the data, which the test does not
   read.

   | A | B |
   |---|---|
   | volume the data cannot support | implausible volume |

**Ruled by Yue, 2026-12-03:** 1 A, 2 A, 3 A, 4 B, 5 B. The build carries those picks. The pictures
are unchanged, since the LaB₆ run raises none of the five caveats.

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/before-judge-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/judge-light.png" width="420"> |
| | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/judge-dark.png" width="420"> |
| | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/index-form-light.png" width="420"> |
| | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/index-form-dark.png" width="420"> |
| | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2249-screenshots/q0-after-dark.png" width="420"> |

</details>
