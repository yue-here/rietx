- **`gsas2.to_instrument` builds the instrument of a GSAS-II project's histogram** (WP-1911). It reads the
  wavelengths, the polarisation, the zero, the widths, the axial divergence, the specimen displacement, the
  surface roughness and a capillary's µR of one constant-wavelength histogram into an instrument you pass.
  A term it leaves out is named. The sample's size and strain stay on the phase, from `gsas2.to_structure`
  (reference, "Instrument files" § A GSAS-II project).
