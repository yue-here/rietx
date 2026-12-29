- **`rietx index` exits 0 when it lists any candidate** (WP-2007). It exited 0 only for the one cell
  `best_or_none()` picks, and 1 otherwise, so a script with `rietx index ... &&` now goes on where it
  used to stop. To act only on a single confident cell, call `IndexingResult.best_or_none()` in Python,
  or read each candidate's `confidence` in the `--json` file. The command prints the ranking and no
  `CELL` or `NO CELL` line, and `INDEX_ABSTAINED` comes only with an empty list. `best_or_none()` is
  unchanged.
- The `index_end` event has no `cell` and no `abstained`, and `EVENT_SCHEMA_VERSION` is "5" (WP-2007).
  Read `IndexingResult.best_or_none()` instead.
