- **The refusal of a reflection list too large to hold says what to do** (WP-2328, #2173). It
  now says that a genuinely large cell meets the limit too, and that a narrower range
  (`PatternData.crop` or `excluded_regions`) clears it. On a time-of-flight bank it no longer
  prints a wavelength and a 2θ limit that nobody set.
