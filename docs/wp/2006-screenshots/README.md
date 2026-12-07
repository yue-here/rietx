# WP-2006: the New project dialog's scan picker

Screenshots of `/next`, taken 2026-12-07 with a real browser (Chrome for Testing,
1280 × 860 at 2×). The file is `tests/data/rigaku_multiscan.ras`, a public MIT
test file holding two scans.

The reader now refuses a file of several scans read with no `scan=` (your ruling of
2026-11-21, WP-2006 § Rulings 23). In the dialog the file is listed and not read.
The Scan control starts on "Choose a scan…", the pattern summary and the
sparkline are hidden, and Create project stays disabled with "Choose which scan to
read." Picking a scan reads that scan and draws it. The control is the dialog's
existing Scan dropdown, with one new first entry.

## What to decide

1. **Is the picker's look right as built?** The options show each scan's label
   only ("Low angle scan"). The refusal in python lists each scan's range, step and
   point count as well.
   - (a) Keep it as built: the label alone in the dropdown.
   - (b) Show the range and step in each option, as "Low angle scan · 10–11°, step 0.5°".
   - (c) A list of the scans with their ranges, in place of the dropdown, shown
     only while no scan is chosen.

   Lean: (b). A file whose scans carry no comment labels each by its axis and range
   already, and (b) costs one line of code. A file of many scans with similar
   labels (a temperature ramp) is where (a) leaves the person guessing.

| No scan chosen | Scan 1 chosen |
| --- | --- |
| ![Pattern row before a scan is chosen](light-pattern-unchosen.png) | ![Pattern row after choosing scan 1](light-pattern-chosen.png) |

<details>
<summary>Whole windows, and the dark theme</summary>

| No scan chosen | Scan 1 chosen |
| --- | --- |
| ![Whole window, no scan chosen](light-window-unchosen.png) | ![Whole window, scan 1 chosen](light-window-chosen.png) |
| ![Dark pattern row, no scan chosen](dark-pattern-unchosen.png) | ![Dark pattern row, scan 1 chosen](dark-pattern-chosen.png) |
| ![Dark whole window, no scan chosen](dark-window-unchosen.png) | ![Dark whole window, scan 1 chosen](dark-window-chosen.png) |

</details>
