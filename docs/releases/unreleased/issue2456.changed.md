- **The "re-index or recheck the cell" suggestion no longer prints a fitted offset** (#2456). It quoted
  the largest one as a lower bound, and on a right cell that once read 57032587 peak widths. It now
  says how many misfitting regions have a fitted offset beyond 0.4 peak widths. Each region's
  coefficient and esd stay on `report.attribution`.
