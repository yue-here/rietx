- `rietx.report.predict_then_verify` says so when an action can free nothing, because you
  fixed every parameter its pattern matches or the model has none. It used to run the trial
  and report "+0.00%; rolled back". No trial runs now, and `VerificationOutcome.reason` gives
  the cause for each pattern.
