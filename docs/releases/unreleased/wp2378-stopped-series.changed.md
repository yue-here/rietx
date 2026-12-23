- **A stopped series reads as stopped in a watching window.** `rietx gui --watch` could say
  "Finished, 2 of 8 converged" of a series somebody had stopped. The run now reads `running` until
  the series has written its answer, and `cancelled` after that.
  A series stopped between two patterns recorded `done`, and `rietx watch` showed that. It records
  `cancelled` too.
