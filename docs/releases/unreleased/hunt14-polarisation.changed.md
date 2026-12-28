- **An imported file's polarisation reaches you** (WP-1911). `to_structure` now warns when the
  X-ray fit in a TOPAS, FullProf, GSAS or GSAS-II file used another polarisation K than an
  `Instrument` preset sets at its wavelength (0.5 at a tube's Kα line, 0.99 elsewhere). The code is
  `IMPORT_CORRECTION_NOT_CARRIED`, and it gives the K to type. The value stayed on the parsed model
  before, with nothing said. A wrong K moves every B: a published iron antimonide gives B = −0.63(12) Å²
  at the preset's 0.5, and 1.13(11) at its file's K of 1. The authors report 1.12(5). A GSAS
  `IPOLA`, a GSAS-II azimuth and a Jana monochromator are named in the file's own words, because
  how they give a K is not established.
