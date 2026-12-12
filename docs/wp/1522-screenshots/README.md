# WP-1522 — the GUI says what reading the project repaired

The rebuilt GUI (`rietx gui --new`, served at `/next`) at 1440 × 900, drawn at 2×.
The project is synthetic: the test suite's LaB6 pattern, written high angle first, with
a history log aged to a release from before parameter ranges were stored. Opening it,
the readers report three things. Two are warnings: the phase scale got its range of 0
to infinity back, and an occupancy stored at −2 was left without a range because −2
lies outside it. The third is a note that the scan was put in ascending order.
"Before" is `main`; "after" is this branch.

Until now these reports reached the browser but nothing drew them. The branch lists
them in the Report tab, the panel that already lists the fit's own diagnostics.

## What to decide

1. **Does the status bar count these warnings on open, before any fit?** The status
   bar's right end shows "N findings", the fit's errors and warnings, and stays empty
   before a fit (your rulings of 2026-11-11). Option A (built): the read's errors and
   warnings join that count, so this project opens showing "2 findings", and a click
   opens the Report tab. Option B: the bar stays empty until a fit, and the warnings
   wait in the Report tab for someone to open it. Option C, not drawn: open the bottom
   panel on the Report tab by itself when the project needed a repair.
   Lean: A, because the WP's goal is that a repair is seen before the next fit, and
   under B nothing on screen says it exists; C moves the layout without a click.

   | B: before (`main`) | A: after |
   |---|---|
   | <img src="before-status-light.png" width="420"> | <img src="after-status-light.png" width="420"> |

2. **What is the section called?** It sits above the fit's own "Fit diagnostics", in
   that section's row shape: level, code (click for its explanation), the parameters it
   names, the message and the suggestion. Every row is open. Built: "Diagnostics on
   open". Alternatives: "Repaired on reading", or "When the project was read".
   Lean: "Diagnostics on open", because it pairs with "Fit diagnostics" below it and
   covers a report that is not a repair (the range left off).

   | Before (`main`), Report tab | After, Report tab |
   |---|---|
   | <img src="before-report-light.png" width="420"> | <img src="after-report-light.png" width="420"> |

<details>
<summary>Dark theme, whole windows, and today's page</summary>

The red box marks the corner the status bar crops are cut from.

| Before (`main`) | After |
|---|---|
| <img src="before-status-dark.png" width="420"> | <img src="after-status-dark.png" width="420"> |
| <img src="before-report-dark.png" width="420"> | <img src="after-report-dark.png" width="420"> |
| <img src="before-window-light.png" width="420"> | <img src="after-window-light.png" width="420"> |

Today's page (plain `rietx gui`) gets the same section in its own Report tab, in that
page's row style, and no count, since it has no status bar:

<img src="today-page-report-light.png" width="640">

</details>
