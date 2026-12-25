- An accepted `predict_then_verify` says how to keep the change. It has always tried the action on a
  trial fit and left yours as it was, while its documentation said it kept the improvement. The
  reason now ends in the `ref.run_stage` call that makes the change, at the settings the trial ran
  under. A trial that did not help reads "rejected", where it read "rolled back".
