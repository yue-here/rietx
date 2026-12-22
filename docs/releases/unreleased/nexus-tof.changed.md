- The NeXus/HDF5 reader reads a time-of-flight pattern whose `NXdata` group declares
  its axis in microseconds (or in Mantid's unit word `TOF`), onto `PatternData.tof`;
  it refused one before. The intensity basis comes from the signal's `@units` (a count
  per µs is `'density'`, any other count `'counts'`), as the `.xy` reader takes it from
  the y unit. With no such unit it is `None`, `PATTERN_INTENSITY_BASIS_UNKNOWN` says so,
  and a fit refuses until you set `pattern.intensity_basis`. A flight-time axis with no
  unit or another unit, or one the reader found by search rather than a declaration, is
  still refused. A declared 2θ axis is still the abscissa whatever unit the other axis
  has, so a 2θ reel against a delay in µs reads one pattern per delay as before. A
  delay in µs against any other possible abscissa, such as Q, is still refused.
- Both readers share the unit reading, which now takes more spellings of a count per
  µs: `counts/usec`, `counts per micro-second`, `counts/(us)`, `counts per
  (microsecond)`, `counts microsecond^-1`, `counts µs⁻¹` and `counts.us**-1`. `.xy`
  read some of them as a count before. A y unit with a time word the reading does not
  understand (a µs that is no denominator, such as `counts us`, or a count per another
  unit of time, such as `counts/ms` or `counts/ns`, or `Counts per TOF`) now leaves the basis `None` where
  `.xy` read it as a count, so a fit of such a `.xy` file stops until you set
  `pattern.intensity_basis`.
- A flight-time scan whose signal states a count over µs and nothing else, holds no
  negative value, and has no `errors` dataset (or one with no positive entry, which
  states no weight) gets σ = √max(y·W, 1)/W, the Poisson σ of the channel's count
  y·W, with W the spacing of the file's flight times (the width the
  flight-time model uses). `PATTERN_SIGMA_FROM_DENSITY` (info) says so, gives W, and
  says which of the two the file had. Any other density, such as `counts/us/uAh` or
  `1/us`, or one with a negative value, keeps the `'density'` basis and gets no σ,
  with `PATTERN_INTENSITY_SCALED`.
