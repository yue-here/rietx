- **A joint fit leaves out an anisotropic strain esd that an internal floor sets**, as a single fit
  does since 1.14.0. Where a reflection's strain variance ends at zero, a Stephens coefficient's esd
  can be the solver's convention and not the data's. The joint fit printed that number unmarked. It is
  now `None` with `STEPHENS_ESD_UNAVAILABLE`, or keeps its number with
  `STEPHENS_ESD_FACE_DEPENDENT` where the floor sets less than half its variance. No refined value
  moves, and nor does any other esd.
