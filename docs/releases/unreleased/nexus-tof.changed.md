- The NeXus/HDF5 reader reads a time-of-flight pattern whose `NXdata` group declares
  its axis in microseconds (or in Mantid's unit word `TOF`), onto `PatternData.tof`;
  it refused one before. The intensity basis comes from the signal's `@units` (a count
  per µs is `'density'`, any other count `'counts'`), as the `.xy` reader takes it from
  the y unit. With no such unit it is `None`, `PATTERN_INTENSITY_BASIS_UNKNOWN` says so,
  and a fit refuses until you set `pattern.intensity_basis`. A flight-time axis with no
  unit or another unit, or one the reader found by search rather than a declaration, is
  still refused. Both readers now also take `counts/usec`, `counts per micro-second` and
  `counts us^-1` as a count per µs; `.xy` read them as a count before.
- A flight-time scan whose signal states a count per µs and whose `NXdata` group holds
  no `errors` dataset (or one with no positive entry, which states no weight) now gets σ = √max(y·W, 1)/W, the Poisson σ of the channel's count
  y·W, with W the spacing of the channel centres (the width the flight-time model
  uses). Before, it got the Poisson fallback √y, which is √W too large: twice the
  counting σ on a 4 µs bank, and a factor growing across a logarithmic one.
  `PATTERN_SIGMA_FROM_DENSITY` (info) says so and gives W's range.
