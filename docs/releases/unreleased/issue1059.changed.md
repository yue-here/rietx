- **A candidate cell grades `low` for evidence against it, or because fewer than two engines
  found it, and no longer for a question nobody asked** (#1059). Three findings now cap a cell
  at `medium` where they used to refute it. The ambiguity check did not cover the cell, which
  has its own caveat, `ambiguity_unchecked`; `geometric_ambiguity` now means that a partner
  was found. The validation fit stopped with an error, which is `validation_raised`;
  `validation_failed` now means that the fit ran and diverged. The figures of merit put
  different cells first, `fom_panel_disagrees`. `high` still needs no caveat at all, so
  `best_or_none()` returns no cell that it did not return before.
- `medium` means that nothing has been found against the cell so far. Several cells can be
  `medium`, and the true one may not be listed.
- `IndexingResult.validated` is `False` where every validation fit stopped with an error, and
  `INDEX_NOT_VALIDATED` then shows the first error and names what the fits share. `INDEX_BUDGET_EXHAUSTED`
  says how many leading candidates were not checked for another cell that fits as well. A printed
  candidate that fewer than two engines found says so on its row.
- The candidates a running search streams carry their caveats and no grade.
