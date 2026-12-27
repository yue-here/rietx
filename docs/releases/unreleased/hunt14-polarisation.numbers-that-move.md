- `rietx.io.projects.topas.to_instrument` now sets the polarisation the file's `LP_Factor` states,
  held, on an X-ray instrument (WP-1911). It kept the K of the instrument you passed before.
- A TOPAS file's `LP_Factor(name, angle)` is read, and `to_structure(scale="rietx")` uses the angle of
  the dataset you build. It used the first dataset's for every one.
