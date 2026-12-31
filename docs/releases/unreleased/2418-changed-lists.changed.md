- A replay of a step, and a fit after a return to it, read each atom by what it is and not by its place in
  the list. An atom or a phase added, removed or reordered in `ref.structure` itself between two fits put the
  wrong site count on an atom that a fit had left on a special position. A step recorded at an Rwp of 7e-10
  was drawn at 0.24. An atom set on its position there, before a single stage, was drawn at 0.67 for 0.0009. A
  rename in the same `edit` as a reordering did the same. Where a phase was added or removed, `report()` after
  a return raised.
