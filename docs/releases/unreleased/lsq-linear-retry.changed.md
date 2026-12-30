- A fit or its report no longer stops with `SVD did not converge in Linear Least Squares` when
  the bounded solve behind a step fails to converge. rietx repeats that solve with a second LAPACK
  routine, as it already did for its other decompositions, and
  `StageResult.n_lapack_fallbacks` counts it. A solve that converges is unchanged to the bit.
