- The NeXus/HDF5 reader reads a time-of-flight pattern whose `NXdata` group declares
  its axis in microseconds (or in Mantid's unit word `TOF`), onto `PatternData.tof`;
  it refused one before. The intensity basis comes from the signal's `@units` (a count
  per µs is `'density'`, any other count `'counts'`), as the `.xy` reader takes it from
  the y unit. With no such unit it is `None`, `PATTERN_INTENSITY_BASIS_UNKNOWN` says so,
  and a fit refuses until you set `pattern.intensity_basis`. A flight-time axis with no
  unit or another unit, or one the reader found by search rather than a declaration, is
  still refused.
