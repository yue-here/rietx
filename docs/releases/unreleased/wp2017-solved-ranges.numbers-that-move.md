- `profile_fraction` solves the ends of its range. On its default widths it used to report the outermost width it had
  tried, up to 1.4 esd inside the true end. It now refits between those widths until χ² reaches the limit, and follows
  each dip in χ² to its bottom. Ranges come out wider, and an axis takes 12 to 20 refits where it took 12. Widths of
  your own (`fwhm=`) are run as given. A dip it now follows can lie away from the fit. In the manual's NAC + CaF₂
  example the CaF₂ range was 1.41 wt % alone and is 1.55 to 1.62 wt %, so the fit's own 1.41 wt % now reads
  `fit_admissible=False` (WP-2017).
- `profile_interval` starts each refit that closes in on an end from the fit, and no longer from the previous refit. An
  end could depend on how far the search had stepped out. The ends measured moved by up to 0.01 esd. A search that runs
  out of refits while χ² is still falling now says `"refits"` and gives no end (WP-2017).
