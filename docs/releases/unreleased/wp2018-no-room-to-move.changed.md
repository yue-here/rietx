- **Two refusals over tied limits say what to do** (WP-2018). `solver="trf"` cannot hold the
  limit of a row that follows several free ones, such as an occupancy tied to fill a site. A fit
  that ends past it is refused as before, and the message now says to refit with `solver="lm"`,
  the default, which holds it. A stage that frees a row whose limits leave it one value was
  refused with scipy's "Each lower bound must be strictly less than each upper bound". The
  message now names the stage, the row, the limits and any fixed row it trades with. Two limits
  that meet no longer raise "cannot be reconciled" from `set_vary` when they round past each
  other. No fit that finished changes.
