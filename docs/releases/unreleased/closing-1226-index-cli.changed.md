- **`rietx index` refuses in one line what it cannot do, before it searches.** A missing or
  unreadable file, a wavelength of 0 and `bragg_brentano` without `--radius` ended in a traceback
  and exit status 1, which means "no candidate"; they exit 2. `--json` into a folder that does not
  exist lost the result after the search.
- **`rietx index --ceiling` prints the preset's own worst case**, 130 s for the default. It printed
  the 1518 s of a run with no stop.
- **A negative time budget is refused** by `rietx index`, `SearchSpec` and `SolveSpec`. It meant no
  limit, and nothing said so. `SolveSpec` refuses 0 too; in an indexing search 0 still means no limit.
- **A `--port` out of range is one line and exit status 2** in `rietx gui`, `watch` and `compare`,
  and so is one already in use in the last two. Both were tracebacks.
