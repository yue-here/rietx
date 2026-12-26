- **A dispersion override that nothing uses says so.** `Dispersion(overrides={"Ni": ...})` on a
  model with no nickel changed nothing in silence; the fit now warns, naming the element. A key
  typed `"zn"` was accepted and then ignored for a zinc atom; it is read as Zn, so a fit that
  carried one now uses its pair.
