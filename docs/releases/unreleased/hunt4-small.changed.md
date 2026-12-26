- `rietx html`, `rietx watch`, `rietx compare --data` and `rietx skill --install` refuse a path they
  cannot use in one line and exit with status 2, as `rietx runs` does. They printed a Python
  traceback, and `compare` started its server on a folder that was not there.
- `rietx watch` names each phase in its legend, where it said "phase 0". The names are in the run's
  `snapshot.json`, whose `ticks` are keyed by them.
