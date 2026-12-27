- **A refusal over tied limits says what to do** (WP-2018). A stage that frees a row whose
  limits leave it one value was refused with scipy's "Each lower bound must be strictly less than
  each upper bound". The message now names the stage, the row, the limits and any fixed row it
  trades with. Two limits that meet no longer raise "cannot be reconciled" from `set_vary` when
  they round past each other. No fit that finished changes.
