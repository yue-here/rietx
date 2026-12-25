- **A fit that ends with a tied parameter on its limit keeps its answer** (WP-2018). With
  occupancies tied to fill a site, the tied one could round to -5.6e-17 on a floor of 0, and
  the fit raised `writing … back to the model breaks its own bounds`. Of 35 ordinary fits
  that started on a full site, 10 rounded past the limit. The value is now stored on the
  limit exactly. `tie()` takes a full site the same way, where it refused 40 of 199 splits,
  and so does a formula. A value past its limit by more than rounding is refused as before.
