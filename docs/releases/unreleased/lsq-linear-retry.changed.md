- A fit or its report no longer stops with `SVD did not converge in Linear Least Squares` when
  the bounded solve behind a step fails to converge. rietx repeats that solve with a second LAPACK
  routine, as it already did for its other decompositions. `StageResult.n_lapack_fallbacks`
  counts a repeat in the stage's own steps, and one in the report is not recorded. A solve that
  converges is unchanged to the bit.
