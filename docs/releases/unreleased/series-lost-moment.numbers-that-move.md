- **A series refined downwards through a magnetic transition no longer loses the moment.** Above the transition
  the noise can drive the modulus far under its floor of 0.001 μ_B, and the chain carried that value on. After
  enough such patterns no fit could leave it: the patterns below the transition read no moment, or stopped at too
  small a one, with every fit "converged". A modulus under the floor is now raised to it before it starts the next
  pattern, as an unsupported one above it always was. `SeriesEntry.floored` names those patterns too, so it lists
  more of them. An unsupported modulus may read a different small number.
  Where a narrow `carry`, a hook or a tie starts the moment elsewhere, `floored` and `SEQUENTIAL_MOMENT_HOLD` no
  longer say that it was reseeded. A moment tied to a named variable can still be lost: leave `vars.*` out of `carry`.
