"""The runs another process records, read again and again as they go (WP-2398).

A window that draws a fit it is not running has the files that fit writes and
nothing else.  :class:`RunReader` looks at the folders runs are recorded in and
answers with the runs to say something about: those begun since the last look and
those that were still going.  It opens no project and writes nothing.

The agent panel reads the fits in an agent's copies with it
(``GuiSession.agent_live``), and a watching window reads the project's own
(``watching.WatchSession``, WP-2391).
"""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from pathlib import Path

from .. import runs


class RunReader:
    """``folders`` is asked at each look for the folders that hold runs."""

    def __init__(self, folders: Callable[[], Iterable[Path]]) -> None:
        self._folders = folders
        #: every run directory met
        self._met: set[Path] = set()
        #: those to read again: still going, or with no status written yet
        self._open: set[Path] = set()

    @property
    def met(self) -> frozenset[Path]:
        """Every run directory met and still there."""
        return frozenset(self._met)

    def look(self) -> list[tuple[runs.Run, runs.Liveness]]:
        """The runs begun since the last look, and those still going then.

        Oldest first.  A run that has ended is answered once more, with the
        state it ended in, and then no more.  A record is read only for these,
        since an agent makes a directory for every fit.
        """
        there: dict[Path, Path] = {}
        for folder in self._folders():
            try:
                with os.scandir(folder) as entries:
                    there.update({Path(e.path): folder for e in entries
                                  if e.is_dir(follow_symlinks=False)})
            except OSError:
                continue
        self._met &= there.keys()
        self._open &= there.keys()
        found = []
        for path in (there.keys() - self._met) | self._open:
            run = runs.read_run(path, root=there[path])
            if run is not None:  # one with no event log yet is met again
                found.append((run, runs.liveness_of(run)))
        self._met |= {run.path for run, _ in found}
        self._open = {run.path for run, says in found
                      if says.state == "running" or run.status is None}
        return sorted(found, key=lambda pair: (pair[0].created, pair[0].path.name))
