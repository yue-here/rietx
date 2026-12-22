- `rietx.report.compare_freed` and `Refinement.check_rigid_bodies` charge ΔBIC for a
  parameter a stage held (WP-2018). A stage holds a freed parameter the data cannot move,
  such as the cell of a phase too weak to see, and drops it from the solver's count. That
  count was the ΔBIC charge, so a fit that held a parameter looked cheaper by ln N_eff than
  the model you stated. The charge is now `n_charged`, a new field beside `n_added`. Where
  neither fit held anything the two are equal and no number moves. A pair whose fuller fit
  held a parameter the restricted fit refined, or held every parameter it added, used to
  raise "not nested" or "nothing added" and is now priced.
