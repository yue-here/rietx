# WP-2006: the New project dialog's scan picker

Screenshots of `/next`, taken 2026-12-07 with a real browser (Chrome for Testing,
1280 × 860 at 2×). The file is `tests/data/rigaku_multiscan.ras`, a public MIT
test file holding two scans.

The reader now refuses a file of several scans read with no `scan=` (your ruling of
2026-11-21, WP-2006 § Rulings 23). The dialog follows that ruling: the file is listed
and not read until a scan is chosen. The control is the dialog's existing Scan
dropdown, with one new first entry.

## What to decide

1. **The blocked state.** Until a scan is chosen, the Scan control reads "Choose a
   scan…", the pattern summary and the sparkline are hidden, and Create project stays
   disabled with "Choose which scan to read." Picking a scan reads that scan and draws
   it.
   - (a) Keep it as built: the dropdown, opening on "Choose a scan…".
   - (b) While no scan is chosen, show a list of the scans with their ranges in place of
     the dropdown.

   Lean: (a). The dropdown is the control the dialog already has, and question 2 can
   put each scan's range into it.

   | No scan chosen | Scan 1 chosen |
   | --- | --- |
   | <img src="light-pattern-unchosen.png" width="420"> | <img src="light-pattern-chosen.png" width="420"> |

2. **What each scan's entry says.** As built, an entry shows the scan's label only
   ("Low angle scan"). The refusal in python lists each scan's range, step and point
   count as well. An XRDML file's scans carry no label of their own, so the reader
   builds one from the axis and the 2θ range ("2Theta 10–80°").
   - (a) Keep it as built: the label alone.
   - (b) Add the range and step to every entry, as "Low angle scan · 10–11°, step
     0.5°". An XRDML entry then states its range twice.
   - (c) Add the range and step, but leave the range out where the label already
     states it, as XRDML's does.

   Lean: (b). A file of many scans with similar labels, such as a temperature ramp, is
   where (a) leaves the person guessing, and (b) costs one line of code. Under (c)
   the dropdown would need to know which labels already hold their range.

<details>
<summary>Whole windows, and the dark theme</summary>

| No scan chosen | Scan 1 chosen |
| --- | --- |
| <img src="light-window-unchosen.png" width="420"> | <img src="light-window-chosen.png" width="420"> |
| <img src="dark-pattern-unchosen.png" width="420"> | <img src="dark-pattern-chosen.png" width="420"> |
| <img src="dark-window-unchosen.png" width="420"> | <img src="dark-window-chosen.png" width="420"> |

</details>
