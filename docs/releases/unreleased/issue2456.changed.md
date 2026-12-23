- **The fit report no longer suggests "re-index or recheck the cell" or "more background flexibility"**
  (WP-2004, #2456). The first appeared on 14 of 45 test fits whose cell and zero were right, and on 5 of 10
  whose cell was wrong. The second led the list when only the crystallite size was wrong, since broad peak
  tails leave the same misfit between the peaks as a stiff background. The numbers stay: each region's
  fitted shift, esd and failed checks on `report.attribution`, and `report.background.off_region_*`.
  `reindex_or_recheck_cell` is still named among the alternatives of an impurity suggestion, and
  `increase_background_flexibility` among those of `refine_biso`. An impurity suggestion no longer adds a
  remark about the background. `rietx.report.reindex_action` and `rietx.report.note_background_crosstalk` are gone.
